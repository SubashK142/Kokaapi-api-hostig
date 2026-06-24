import os
from sqlite3 import OperationalError
import time
from typing import List, Dict
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func
import datetime

import requests 

from database import SessionLocal
from models import Customer, Product, PurchaseHistory, SMSHistory

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()



class SMSEntry(BaseModel):
    customer_id: int
    customer_name: str
    purchase_message: str
    total_price: float

class SMSPayload(BaseModel):
    date: str
    entries: List[SMSEntry]

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID")

# ✅ WhatsApp Message Sender
def send_whatsapp_message(phone: str, message: str):
    """
    Send a WhatsApp text message using Meta Cloud API.
    :param phone: Recipient phone number in international format (e.g., '919876543210')
    :param message: Text message body
    :return: Tuple(status_code, json_response)
    """
    url = f"https://graph.facebook.com/v20.0/{WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": str(phone),
        "type": "text",
        "text": {"body": message}
    }

    response = requests.post(url, json=payload, headers=headers)
    return response.status_code, response.json()


# ✅ WhatsApp Message API Endpoint
@router.post("/store-whatsapp-history/")
def send_whatsapp_to_customers(payload: SMSPayload, db: Session = Depends(get_db)):
    """
    Send WhatsApp messages to multiple customers and log results.
    """
    results = []

    for entry in payload.entries:
        # 🔹 Fetch customer from DB
        customer = db.query(Customer).filter(Customer.id == entry.customer_id).first()

        if not customer or not customer.phone:
            results.append({
                "customer_id": entry.customer_id,
                "status": "failed - no phone number"
            })
            continue
        status_code, response_json = send_whatsapp_message(customer.phone, entry.purchase_message)

        results.append({
            "customer_id": entry.customer_id,
            "customer_name": customer.name,
            "phone": customer.phone,
            "status_code": status_code,
            "response": response_json
        })

        print(f"Sent to {customer.name} ({customer.phone}) → {status_code}")

    return {"status": "completed", "results": results}


@router.get("/aggregate-purchases/", response_model=List[Dict])
def aggregate_purchases(date: datetime.date = Query(...), db: Session = Depends(get_db)):
    """
    Aggregate all purchases for a given date, grouped by customer, shift, and product.
    """
    # Subquery to aggregate by customer + product + shift
    subquery = (
        db.query(
            PurchaseHistory.customer_id.label("customer_id"),
            Customer.name.label("customer_name"),
            PurchaseHistory.shift.label("shift"),
            Product.name.label("product_name"),
            Product.uom_name.label("uom_name"),
            func.sum(PurchaseHistory.quantity).label("total_qty"),
            func.sum(PurchaseHistory.total_price).label("product_total_price")
        )
        .join(Customer, Customer.id == PurchaseHistory.customer_id)
        .join(Product, Product.id == PurchaseHistory.product_id)
        .filter(PurchaseHistory.date == date,
                Customer.is_deleted == False,  # Exclude deleted customers
                Product.is_deleted == False)
        .group_by(
            PurchaseHistory.customer_id,
            Customer.name,
            PurchaseHistory.shift,
            Product.name,
            Product.uom_name
        )
        .subquery()
    )

    # Aggregate per customer + shift
    results = (
        db.query(
            subquery.c.customer_id,
            subquery.c.customer_name,
            subquery.c.shift,
            func.group_concat(
                func.format(
                    '%s - %.1f %s - ₹%.2f',
                    subquery.c.product_name,
                    subquery.c.total_qty,
                    subquery.c.uom_name,
                    subquery.c.product_total_price
                ),
                '\n'
            ).label("purchase_message"),
            func.sum(subquery.c.product_total_price).label("total_price")
        )
        .group_by(subquery.c.customer_id, subquery.c.customer_name, subquery.c.shift)
        .all()
    )

# Existing output (each row = one customer + shift)
    raw_output = []
    for r in results:
        product_details = (
            db.query(
                Product.name.label("product_name"),
                func.sum(PurchaseHistory.quantity).label("quantity"),
                Product.uom_name.label("uom"),
                func.sum(PurchaseHistory.total_price).label("price")
            )
            .join(Product, Product.id == PurchaseHistory.product_id)
            .filter(
                PurchaseHistory.customer_id == r.customer_id,
                PurchaseHistory.date == date,
                PurchaseHistory.shift == r.shift
            )
            .group_by(Product.name, Product.uom_name)
            .all()
        )

        products_list = [
            {
                "product_name": pd.product_name,
                "quantity": float(pd.quantity),
                "uom": pd.uom,
                "price": float(pd.price)
            }
            for pd in product_details
        ]

        raw_output.append({
            "customer_id": r.customer_id,
            "customer_name": r.customer_name,
            "shift": r.shift,
            "purchase_message": r.purchase_message,
            "total_price": float(r.total_price),
            "products": products_list
        })

    # ✅ Now merge by customer_id
    merged_output = {}
    for entry in raw_output:
        cid = entry["customer_id"]
        if cid not in merged_output:
            customer = db.query(Customer).filter(
                Customer.id == cid, 
                Customer.is_deleted == False
            ).first()
            if not customer:
                continue
            
            merged_output[cid] = {
                "customer_id": cid,
                "customer_name": entry["customer_name"],
                "total_price": 0.0,
                "shifts": []
            }

        merged_output[cid]["total_price"] += entry["total_price"]
        merged_output[cid]["shifts"].append({
            "shift": entry["shift"],
            "total_price": entry["total_price"],
            "products": entry["products"]
        })


    shift_order = {"Morning": 1, "Evening": 2}

    for customer in merged_output.values():
        customer["shifts"].sort(key=lambda s: shift_order.get(s["shift"], 99))
    

    return list(merged_output.values())
    


# @router.post("/store-sms-history/", status_code=201)
# def store_sms_history(payload: SMSPayload, db: Session = Depends(get_db)):
#     """
#     Sends SMS to customers, then stores successful ones.
#     Prevents SQLite 'database is locked' errors using per-entry commit.
#     """

#     results = []
#     sent_date = datetime.now().date()

#     for entry in payload.entries:
#         customer = db.query(Customer).filter(Customer.id == entry.customer_id).first()
#         if not customer or not customer.phone:
#             results.append({
#                 "customer_id": entry.customer_id,
#                 "customer_name": entry.customer_name,
#                 "status": "failed - no phone number"
#             })
#             continue

#         # 1️⃣ Send SMS
#         status_code, response_json = send_sms(customer.phone, entry.purchase_message)
#         time.sleep(0.2)  # small delay to avoid API & DB lock issues

#         # 2️⃣ Store SMS only if sent
#         if status_code == 200:
#             try:
#                 sms = SMSHistory(
#                     customer_id=entry.customer_id,
#                     customer_name=entry.customer_name,
#                     purchase_message=entry.purchase_message,
#                     total_price=entry.total_price,
#                     sent_date=sent_date
#                 )
#                 db.add(sms)
#                 db.commit()  # ✅ Commit individually
#                 db.refresh(sms)
#                 results.append({
#                     "customer_id": entry.customer_id,
#                     "customer_name": entry.customer_name,
#                     "status": "sent",
#                     "phone": customer.phone
#                 })
#             except OperationalError:
#                 db.rollback()
#                 time.sleep(0.5)  # short wait before retry
#                 results.append({
#                     "customer_id": entry.customer_id,
#                     "customer_name": entry.customer_name,
#                     "status": "failed - db locked"
#                 })
#         else:
#             results.append({
#                 "customer_id": entry.customer_id,
#                 "customer_name": entry.customer_name,
#                 "status": "failed - sms error",
#                 "response": response_json
#             })

#     return {
#         "status": "completed",
#         "results": results
#     }

# @router.get("/aggregate-purchases/", response_model=List[Dict])
# def aggregate_purchases(date: datetime.date = Query(...), db: Session = Depends(get_db)):
#     """
#     Aggregate all purchases for a given date, grouped by customer and product.
#     """
#     # Aggregate per customer + per product first
#     subquery = (
#         db.query(
#             PurchaseHistory.customer_id.label("customer_id"),
#             Customer.name.label("customer_name"),
#             Product.name.label("product_name"),
#             Product.uom_name.label("uom_name"),
#             func.sum(PurchaseHistory.quantity).label("total_qty"),
#             func.sum(PurchaseHistory.total_price).label("product_total_price")
#         )
#         .join(Customer, Customer.id == PurchaseHistory.customer_id)
#         .join(Product, Product.id == PurchaseHistory.product_id)
#         .filter(PurchaseHistory.date == date)
#         .group_by(PurchaseHistory.customer_id, Customer.name, Product.name, Product.uom_name)
#         .subquery()
#     )

#     # For SQLite compatibility, we'll create the purchase message and get basic data
#     results = (
#         db.query(
#             subquery.c.customer_id,
#             subquery.c.customer_name,
#             func.group_concat(
#                 func.format(
#                     '%s - %.1f %s - ₹%.2f',
#                     subquery.c.product_name,
#                     subquery.c.total_qty,
#                     subquery.c.uom_name,
#                     subquery.c.product_total_price
#                 ),
#                 '\n'
#             ).label("purchase_message"),
#             func.sum(subquery.c.product_total_price).label("total_price")
#         )
#         .group_by(subquery.c.customer_id, subquery.c.customer_name)
#         .all()
#     )

#     # Get individual products for each customer (separate query for SQLite compatibility)
#     output = []
#     for r in results:
#         # Query individual products for this customer
#         product_details = (
#             db.query(
#                 Product.name.label("product_name"),
#                 func.sum(PurchaseHistory.quantity).label("quantity"),
#                 Product.uom_name.label("uom"),
#                 func.sum(PurchaseHistory.total_price).label("price")
#             )
#             .join(Product, Product.id == PurchaseHistory.product_id)
#             .filter(
#                 PurchaseHistory.customer_id == r.customer_id,
#                 PurchaseHistory.date == date
#             )
#             .group_by(Product.name, Product.uom_name)
#             .all()
#         )
        
#         # Convert to list of dictionaries
#         products_list = [
#             {
#                 "product_name": pd.product_name,
#                 "quantity": float(pd.quantity),
#                 "uom": pd.uom,
#                 "price": float(pd.price)
#             }
#             for pd in product_details
#         ]
        
#         output.append({
#             "customer_id": r.customer_id,
#             "customer_name": r.customer_name,
#             "purchase_message": r.purchase_message,
#             "total_price": float(r.total_price),
#             "products": products_list
#         })

#     return output