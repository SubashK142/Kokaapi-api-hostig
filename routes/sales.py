
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import SessionLocal
from .. import models
from pydantic import BaseModel
from typing import List, Optional
from datetime import date

router = APIRouter(prefix="/sales", tags=["sales"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class SaleIn(BaseModel):
    customer_id: int
    product_id: int
    litres: float
    date: Optional[date] = None

class SaleOut(SaleIn):
    id: int
    total_price: float
    class Config:
        orm_mode = True

@router.post("/", response_model=SaleOut)
def create_sale(s: SaleIn, db: Session = Depends(get_db)):
    cust = db.query(models.Customer).filter(models.Customer.id==s.customer_id).first()
    prod = db.query(models.Product).filter(models.Product.id==s.product_id).first()
    if not cust or not prod:
        raise HTTPException(status_code=404, detail="Customer or product not found")
    total = round(s.litres * prod.price_per_litre, 2)
    db_s = models.Sale(customer_id=s.customer_id, product_id=s.product_id, litres=s.litres, total_price=total, date=s.date or date.today())
    db.add(db_s); db.commit(); db.refresh(db_s)
    return db_s

@router.get("/", response_model=List[SaleOut])
def list_sales(db: Session = Depends(get_db)):
    return db.query(models.Sale).all()
