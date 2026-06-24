from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, date
from pydantic import BaseModel

from database import SessionLocal
from models import Customer,Product, ProductPriceTracking,PurchaseHistory

router = APIRouter(tags=["purchase-history"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class PurchaseHistoryIn(BaseModel):
    customer_id: int
    product_id: int
    quantity: float
    total_price: float
    unit_price: Optional[float] = None
    date: Optional[datetime] = None
    shift:Optional[str] = None

class PurchaseHistoryUpdate(BaseModel):
    customer_id: Optional[int] = None
    product_id: Optional[int] = None
    quantity: Optional[float] = None
    total_price: Optional[float] = None
    date: Optional[datetime] = None

class PurchaseHistoryOut(PurchaseHistoryIn):
    id: int
    customer_name: str
    product_name: str
    product_uom: str
    unit_price: float

    class Config:
        from_attributes = True



@router.post("/Post-purchase-history", response_model=PurchaseHistoryOut, status_code=status.HTTP_201_CREATED)
def create_purchase_history(ph: PurchaseHistoryIn, db: Session = Depends(get_db)):
    # Check if customer exists and is active
    customer = db.query(Customer).filter(
        Customer.id == ph.customer_id,
        Customer.is_deleted == False
    ).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found or has been deleted"
        )

    # Check if product exists and is active
    product = db.query(Product).filter(
        Product.id == ph.product_id,
        Product.is_deleted == False
    ).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or has been deleted"
        )

    # Validate quantity
    if ph.quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity must be greater than 0"
        )

    # Use unit_price from frontend (fallback to product.price if not provided)
    unit_price = getattr(ph, "unit_price", product.price)
    total_price = ph.quantity * unit_price

    purchase_date = ph.date or datetime.utcnow().date()

    # Create purchase history
    db_ph = PurchaseHistory(
        customer_id=ph.customer_id,
        product_id=ph.product_id,
        quantity=ph.quantity,
        unit_price=unit_price,      # stored unit price from frontend
        total_price=total_price,
        date=purchase_date,
        shift=ph.shift
    )
    
    db.add(db_ph)
    db.commit()
    db.refresh(db_ph)
    
    # Return with additional customer and product info
    return {
        "id": db_ph.id,
        "customer_id": db_ph.customer_id,
        "product_id": db_ph.product_id,
        "quantity": db_ph.quantity,
        "total_price": db_ph.total_price,
        "date": db_ph.date,
        "customer_name": customer.name,
        "product_name": product.name,
        "product_uom": product.uom_name,
        "unit_price": db_ph.unit_price
    }



@router.get("/Get-purchase-history/", response_model=List[PurchaseHistoryOut])
def list_purchase_history(
    customer_id: Optional[int] = None,
    product_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db)
):
    query = (
        db.query(
            PurchaseHistory,
            Customer.name.label("customer_name"),
            Product.name.label("product_name"),
            Product.uom_name.label("uom_name")
        )
        .join(Customer, PurchaseHistory.customer_id == Customer.id)
        .join(Product, PurchaseHistory.product_id == Product.id)
        .filter(Customer.is_deleted == False, Product.is_deleted == False)
    )

    if customer_id:
        query = query.filter(PurchaseHistory.customer_id == customer_id)
    if product_id:
        query = query.filter(PurchaseHistory.product_id == product_id)
    if start_date:
        query = query.filter(PurchaseHistory.date >= start_date)
    if end_date:
        query = query.filter(PurchaseHistory.date <= end_date)

    results = query.order_by(PurchaseHistory.date.desc(), PurchaseHistory.id.desc()).all()
    output = []

    for ph, customer_name, product_name, uom_name in results:
        # Use the stored unit_price from PurchaseHistory directly
        output.append({
            "id": ph.id,
            "customer_id": ph.customer_id,
            "product_id": ph.product_id,
            "quantity": ph.quantity,
            "total_price": ph.total_price,
            "date": ph.date,
            "shift":ph.shift,
            "customer_name": customer_name,
            "product_name": product_name,
            "product_uom": uom_name,
            "unit_price": ph.unit_price  # <- stored at purchase time
        })

    return output



# Get Single Purchase History by ID
@router.get("/Get-purchase-history/{purchase_id}", response_model=PurchaseHistoryOut)
def get_purchase_history(purchase_id: int, db: Session = Depends(get_db)):
    result = db.query(
        PurchaseHistory,
        Customer.name,
        Product.name,
        Product.uom_name,
        Product.price
    ).join(
        Customer, PurchaseHistory.customer_id == Customer.id
    ).join(
        Product, PurchaseHistory.product_id == Product.id
    ).filter(
        PurchaseHistory.id == purchase_id,
        Customer.is_deleted == False,
        Product.is_deleted == False
    ).first()

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase history not found"
        )

    ph, customer_name, product_name, uom_name, price = result
    
    return {
        "id": ph.id,
        "customer_id": ph.customer_id,
        "product_id": ph.product_id,
        "quantity": ph.quantity,
        "total_price": ph.total_price,
        "date": ph.date,
        "customer_name": customer_name,
        "product_name": product_name,
        "product_uom": uom_name,
        "unit_price": price
    }

# Update Purchase History
@router.put("/Update-purchase-history/{purchase_id}", response_model=PurchaseHistoryOut)
def update_purchase_history(purchase_id: int, ph_update: PurchaseHistoryUpdate, db: Session = Depends(get_db)):
    # Get existing purchase history
    db_ph = db.query(PurchaseHistory).filter(PurchaseHistory.id == purchase_id).first()
    if not db_ph:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase history not found"
        )

    # Validate customer if provided
    if ph_update.customer_id is not None:
        customer = db.query(Customer).filter(
            Customer.id == ph_update.customer_id,
            Customer.is_deleted == False
        ).first()
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer not found or has been deleted"
            )

    # Validate product if provided
    if ph_update.product_id is not None:
        product = db.query(Product).filter(
            Product.id == ph_update.product_id,
            Product.is_deleted == False
        ).first()
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found or has been deleted"
            )

    # Validate quantity if provided
    if ph_update.quantity is not None and ph_update.quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity must be greater than 0"
        )

    # Validate total price if provided
    if ph_update.total_price is not None and ph_update.total_price <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Total price must be greater than 0"
        )

    # Update fields
    update_data = ph_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_ph, field, value)

    db.commit()
    db.refresh(db_ph)

    # Get updated customer and product info
    customer = db.query(Customer).filter(Customer.id == db_ph.customer_id).first()
    product = db.query(Product).filter(Product.id == db_ph.product_id).first()

    return {
        **db_ph.__dict__,
        "customer_name": customer.name,
        "product_name": product.name,
        "product_uom": product.uom_name,
        "unit_price": product.price
    }

# Delete Purchase History
@router.delete("/Delete-purchase-history/{purchase_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_purchase_history(purchase_id: int, db: Session = Depends(get_db)):
    db_ph = db.query(PurchaseHistory).filter(PurchaseHistory.id == purchase_id).first()
    if not db_ph:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase history not found"
        )

    db.delete(db_ph)
    db.commit()
    return

# Get Customer Purchase Summary
@router.get("/customer/{customer_id}/summary")
def get_customer_purchase_summary(customer_id: int, db: Session = Depends(get_db)):
    # Check if customer exists
    customer = db.query(Customer).filter(
        Customer.id == customer_id,
        Customer.is_deleted == False
    ).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )

    # Get total purchases
    total_purchases = db.query(PurchaseHistory).filter(
        PurchaseHistory.customer_id == customer_id
    ).count()

    # Get total amount spent
    total_amount = db.query(PurchaseHistory.total_price).filter(
        PurchaseHistory.customer_id == customer_id
    ).scalar() or 0

    # Get recent purchases
    recent_purchases = db.query(
        PurchaseHistory,
        Product.name
    ).join(
        Product, PurchaseHistory.product_id == Product.id
    ).filter(
        PurchaseHistory.customer_id == customer_id
    ).order_by(
        PurchaseHistory.date.desc()
    ).limit(5).all()

    return {
        "customer_id": customer_id,
        "customer_name": customer.name,
        "total_purchases": total_purchases,
        "total_amount": total_amount,
        "recent_purchases": [
            {
                "id": ph.id,
                "product_name": product_name,
                "quantity": ph.quantity,
                "total_price": ph.total_price,
                "date": ph.date
            }
            for ph, product_name in recent_purchases
        ]
    }

# Get Sales Report
@router.get("/reports/sales")
def get_sales_report(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db)
):
    query = db.query(
        PurchaseHistory,
        Customer.name,
        Product.name,
        Product.uom_name
    ).join(
        Customer, PurchaseHistory.customer_id == Customer.id
    ).join(
        Product, PurchaseHistory.product_id == Product.id
    ).filter(
        Customer.is_deleted == False,
        Product.is_deleted == False
    )

    if start_date:
        query = query.filter(PurchaseHistory.date >= start_date)
    if end_date:
        query = query.filter(PurchaseHistory.date <= end_date)

    results = query.order_by(PurchaseHistory.date.desc()).all()

    total_sales = sum(ph.total_price for ph, _, _, _ in results)
    total_quantity = sum(ph.quantity for ph, _, _, _ in results)

    return {
        "period": {
            "start_date": start_date,
            "end_date": end_date
        },
        "summary": {
            "total_sales": total_sales,
            "total_quantity": total_quantity,
            "total_transactions": len(results)
        },
        "sales": [
            {
                "id": ph.id,
                "date": ph.date,
                "customer_name": customer_name,
                "product_name": product_name,
                "quantity": ph.quantity,
                "unit": uom_name,
                "total_price": ph.total_price
            }
            for ph, customer_name, product_name, uom_name in results
        ]
    }



    # # Create Purchase History
# @router.post("/Post-purchase-history/", response_model=PurchaseHistoryOut, status_code=status.HTTP_201_CREATED)
# def create_purchase_history(ph: PurchaseHistoryIn, db: Session = Depends(get_db)):
#     # Check if customer exists and is active
#     customer = db.query(Customer).filter(
#         Customer.id == ph.customer_id,
#         Customer.is_deleted == False
#     ).first()
#     if not customer:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Customer not found or has been deleted"
#         )

#     # Check if product exists and is active
#     product = db.query(Product).filter(
#         Product.id == ph.product_id,
#         Product.is_deleted == False
#     ).first()
#     if not product:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Product not found or has been deleted"
#         )

#     # Validate quantity
#     if ph.quantity <= 0:
#         raise HTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             detail="Quantity must be greater than 0"
#         )

#     # Validate total price
#     if ph.total_price <= 0:
#         raise HTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             detail="Total price must be greater than 0"
#         )

#     db_ph = PurchaseHistory(
#         customer_id=ph.customer_id,
#         product_id=ph.product_id,
#         quantity=ph.quantity,
#         total_price=ph.total_price,
#         date=ph.date or datetime.utcnow().date()
#     )
    
#     db.add(db_ph)
#     db.commit()
#     db.refresh(db_ph)
    
#     # Return with additional customer and product info
#     return {
#         **db_ph.__dict__,
#         "customer_name": customer.name,
#         "product_name": product.name,
#         "product_uom": product.uom_name,
#         "unit_price": product.price
#     }

# Get All Purchase History
# @router.get("/Get-purchase-history/", response_model=List[PurchaseHistoryOut])
# def list_purchase_history(
#     customer_id: Optional[int] = None,
#     product_id: Optional[int] = None,
#     start_date: Optional[date] = None,
#     end_date: Optional[date] = None,
#     db: Session = Depends(get_db)
# ):
#     query = db.query(
#         PurchaseHistory,
#         Customer.name,
#         Product.name,
#         Product.uom_name,
#         Product.price
#     ).join(
#         Customer, PurchaseHistory.customer_id == Customer.id
#     ).join(
#         Product, PurchaseHistory.product_id == Product.id
#     ).filter(
#         Customer.is_deleted == False,
#         Product.is_deleted == False
#     )

#     # Apply filters
#     if customer_id:
#         query = query.filter(PurchaseHistory.customer_id == customer_id)
    
#     if product_id:
#         query = query.filter(PurchaseHistory.product_id == product_id)
    
#     if start_date:
#         query = query.filter(PurchaseHistory.date >= start_date)
    
#     if end_date:
#         query = query.filter(PurchaseHistory.date <= end_date)

#     results = query.order_by(PurchaseHistory.date.desc(), PurchaseHistory.id.desc()).all()
    
#     # Format response
#     return [{
#         "id": ph.id,
#         "customer_id": ph.customer_id,
#         "product_id": ph.product_id,
#         "quantity": ph.quantity,
#         "total_price": ph.total_price,
#         "date": ph.date,
#         "customer_name": customer_name,
#         "product_name": product_name,
#         "product_uom": uom_name,
#         "unit_price": price
#     } for ph, customer_name, product_name, uom_name, price in results]