
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import SessionLocal
from .. import models
from pydantic import BaseModel
from typing import List, Optional
from datetime import date

router = APIRouter(prefix="/payments", tags=["payments"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class PaymentIn(BaseModel):
    customer_id: int
    amount: float
    date: Optional[date] = None
    note: Optional[str] = None

class PaymentOut(PaymentIn):
    id: int
    class Config:
        orm_mode = True

@router.post("/", response_model=PaymentOut)
def add_payment(p: PaymentIn, db: Session = Depends(get_db)):
    cust = db.query(models.Customer).filter(models.Customer.id==p.customer_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found")
    db_p = models.Payment(customer_id=p.customer_id, amount=p.amount, date=p.date or date.today(), note=p.note)
    db.add(db_p); db.commit(); db.refresh(db_p)
    return db_p

@router.get("/", response_model=List[PaymentOut])
def list_payments(db: Session = Depends(get_db)):
    return db.query(models.Payment).all()
