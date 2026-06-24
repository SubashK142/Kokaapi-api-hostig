from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime,date

from database import SessionLocal
from models import Product, ProductPriceTracking
from pydantic import BaseModel

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class ProductIn(BaseModel):
    name: str
    price: float
    uom_name: str  # Enum value as string

class ProductOut(ProductIn):
    id: int
    is_deleted: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True  # for Pydantic v2


@router.post("/Post-Product", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(p: ProductIn, db: Session = Depends(get_db)):
    db_p = Product(
        name=p.name,
        price=p.price,
        uom_name=p.uom_name,
        is_deleted=False,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )
    db.add(db_p)
    db.commit()
    db.refresh(db_p)
    return db_p


@router.get("/Get-Product", response_model=List[ProductOut])
def list_products(q: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Product).filter(Product.is_deleted == False)
    if q:
        query = query.filter(Product.name.contains(q))
    return query.all()

@router.get("/Get-Product/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(
        Product.id == product_id,
        Product.is_deleted == False
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@router.put("/Update-Product/{product_id}", response_model=ProductOut)
def update_product(product_id: int, p: ProductIn, db: Session = Depends(get_db)):
    db_p = db.query(Product).filter(
        Product.id == product_id,
        Product.is_deleted == False
    ).first()

    if not db_p:
        raise HTTPException(status_code=404, detail="Product not found")

    # Track price change only if it differs
    if db_p.price != p.price:
        tracking_entry = ProductPriceTracking(
            product_id=product_id,
            old_price=db_p.price,
            new_price=p.price,
            effective_date=date.today()
        )
        db.add(tracking_entry)

    db_p.name = p.name
    db_p.price = p.price
    db_p.uom_name = p.uom_name
    db_p.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(db_p)
    return db_p


@router.delete("/Delete-Product/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    db_p = db.query(Product).filter(
        Product.id == product_id,
        Product.is_deleted == False
    ).first()
    if not db_p:
        raise HTTPException(status_code=404, detail="Product not found")

    db_p.is_deleted = True
    db_p.updated_at = datetime.utcnow()
    db.commit()
    return {"detail": "Product deleted successfully"}
