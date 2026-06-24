
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Float, Date, ForeignKey,Enum, Text, func
from sqlalchemy.orm import relationship
from database import Base
import datetime
import enum

class UOMType(enum.Enum):
    litres = "litres"
    kg = "kg"
    nos = "nos"


class Admin(Base):
    __tablename__ = "admins"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)

class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    phone = Column(String, nullable=True)
    address = Column(String, nullable=True)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now())
    purchases = relationship("PurchaseHistory", back_populates="customer")
    payments = relationship("Payment", back_populates="customer")
    default_products = relationship("DefaultCustomerProduct", back_populates="customer")

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    price = Column(Float, nullable=False)
    uom_name = Column(Enum(UOMType), nullable=False)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime, nullable=True)

class DefaultCustomerProduct(Base):
    __tablename__ = "default_customer_products"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Float, nullable=False, default=1)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    customer = relationship("Customer", back_populates="default_products")
    product = relationship("Product")


class PurchaseHistory(Base):
    __tablename__ = "purchasehistory"
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    quantity = Column(Float, nullable=False)  # Fixed casing to lowercase
    unit_price = Column(Float, nullable=False)
    total_price = Column(Float, nullable=False)
    date = Column(Date, default=datetime.date.today)
    shift = Column(String(20), nullable=False, default="Morning")
    customer = relationship("Customer", back_populates="purchases")
    product = relationship("Product")
    
class ProductPriceTracking(Base):
    __tablename__ = "product_price_tracking"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    old_price = Column(Float, nullable=False)
    new_price = Column(Float, nullable=False)
    effective_date = Column(Date, nullable=False, default=datetime.date.today)
    updated_at = Column(DateTime(timezone=True), server_default=func.now())

    product = relationship("Product", backref="price_changes")

class SMSHistory(Base):
    __tablename__ = "sms_history"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    customer_name = Column(String, nullable=False)
    purchase_message = Column(Text, nullable=False)
    total_price = Column(Float, nullable=False)
    sent_date = Column(Date, default=datetime.date.today)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    customer = relationship("Customer", backref="sms_history")


class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    amount = Column(Float, nullable=False)
    date = Column(Date, default=datetime.date.today)
    note = Column(String, nullable=True)
    customer = relationship("Customer", back_populates="payments")

class Config:
    from_attributes = True

