from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from database import SessionLocal
from models import DefaultCustomerProduct

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        
class DefaultCustomerProductIn(BaseModel):
    customer_id: int
    product_id: int
    quantity: float

class DefaultCustomerProductOut(DefaultCustomerProductIn):
    id: int
    is_deleted: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True 
        


@router.post("/Post-DefaultProducts", response_model=DefaultCustomerProductOut, status_code=status.HTTP_201_CREATED)
def create_default_product(p: DefaultCustomerProductIn, db: Session = Depends(get_db)):
    db_p = DefaultCustomerProduct(
        customer_id=p.customer_id,
        product_id=p.product_id,
        quantity=p.quantity,
        is_deleted=False,
        created_at=datetime.utcnow()
    )
    db.add(db_p)
    db.commit()
    db.refresh(db_p)
    return db_p

@router.get("/Get-DefaultProducts", response_model=List[DefaultCustomerProductOut])
def list_default_products(customer_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(DefaultCustomerProduct).filter(DefaultCustomerProduct.is_deleted == False)
    if customer_id:
        query = query.filter(DefaultCustomerProduct.customer_id == customer_id)
    return query.all()

@router.get("/Get-DefaultProducts/{id}", response_model=DefaultCustomerProductOut)
def get_default_product(id: int, db: Session = Depends(get_db)):
    db_p = db.query(DefaultCustomerProduct).filter(
        DefaultCustomerProduct.id == id,
        DefaultCustomerProduct.is_deleted == False
    ).first()
    if not db_p:
        raise HTTPException(status_code=404, detail="Default product not found")
    return db_p

@router.put("/Update-DefaultProducts/{id}", response_model=DefaultCustomerProductOut)
def update_default_product(id: int, p: DefaultCustomerProductIn, db: Session = Depends(get_db)):
    db_p = db.query(DefaultCustomerProduct).filter(
        DefaultCustomerProduct.id == id,
        DefaultCustomerProduct.is_deleted == False
    ).first()
    if not db_p:
        raise HTTPException(status_code=404, detail="Default product not found")

    db_p.customer_id = p.customer_id
    db_p.product_id = p.product_id
    db_p.quantity = p.quantity
    db_p.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(db_p)
    return db_p

@router.delete("/Delete-DefaultProducts/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_default_product(id: int, db: Session = Depends(get_db)):
    db_p = db.query(DefaultCustomerProduct).filter(
        DefaultCustomerProduct.id == id,
        DefaultCustomerProduct.is_deleted == False
    ).first()
    if not db_p:
        raise HTTPException(status_code=404, detail="Default product not found")

    db_p.is_deleted = True
    db_p.updated_at = datetime.utcnow()
    db.commit()
    return {"detail": "Default product soft-deleted successfully"}
