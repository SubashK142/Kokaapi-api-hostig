from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from database import SessionLocal
from models import Customer
from pydantic import BaseModel

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class CustomerIn(BaseModel):
    name: str
    phone: Optional[str] = None
    address: Optional[str] = None

class CustomerOut(CustomerIn):
    id: int
    is_deleted: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True  # for Pydantic v2


@router.post("/Post-Customers", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(c: CustomerIn, db: Session = Depends(get_db)):
    db_c = Customer(
        name=c.name,
        phone=c.phone,
        address=c.address,
        is_deleted=False,
        created_at=datetime.utcnow()
    )
    db.add(db_c)
    db.commit()
    db.refresh(db_c)
    return db_c

@router.get("/Get-Customers", response_model=List[CustomerOut])
def list_customers(q: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Customer).filter(Customer.is_deleted == False)
    if q:
        query = query.filter(
            Customer.name.contains(q) |
            Customer.phone.contains(q)
        )
    return query.all()

@router.get("/Get-Customers/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(
        Customer.id == customer_id,
        Customer.is_deleted == False
    ).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer

@router.put("/Update-Customers/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, c: CustomerIn, db: Session = Depends(get_db)):
    db_c = db.query(Customer).filter(
        Customer.id == customer_id,
        Customer.is_deleted == False
    ).first()
    if not db_c:
        raise HTTPException(status_code=404, detail="Customer not found")

    db_c.name = c.name
    db_c.phone = c.phone
    db_c.address = c.address
    db_c.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(db_c)
    return db_c

@router.delete("/Delete-Customers/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    db_c = db.query(Customer).filter(
        Customer.id == customer_id,
        Customer.is_deleted == False
    ).first()
    if not db_c:
        raise HTTPException(status_code=404, detail="Customer not found")

    db_c.is_deleted = True
    db_c.updated_at = datetime.utcnow()
    db.commit()
    return {"detail": "Customer soft-deleted successfully"}
