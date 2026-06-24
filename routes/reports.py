
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..database import SessionLocal
from .. import models
from datetime import date, timedelta
from sqlalchemy import func

router = APIRouter(prefix="/reports", tags=["reports"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/daily")
def daily_report(target_date: date | None = None, db: Session = Depends(get_db)):
    target_date = target_date or date.today()
    qs = db.query(models.Sale).filter(models.Sale.date == target_date).all()
    total_litres = sum([s.litres for s in qs])
    total_amount = sum([s.total_price for s in qs])
    return {"date": str(target_date), "total_litres": total_litres, "total_amount": total_amount, "entries": [{"id":s.id,"customer_id":s.customer_id,"litres":s.litres,"total_price":s.total_price} for s in qs]}

@router.get("/weekly")
def weekly_report(weeks_ago: int = 0, db: Session = Depends(get_db)):
    today = date.today()
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks_ago)
    end = start + timedelta(days=6)
    qs = db.query(models.Sale).filter(models.Sale.date >= start, models.Sale.date <= end).all()
    total_litres = sum([s.litres for s in qs])
    total_amount = sum([s.total_price for s in qs])
    return {"start": str(start), "end": str(end), "total_litres": total_litres, "total_amount": total_amount}

@router.get("/monthly")
def monthly_report(year: int | None = None, month: int | None = None, db: Session = Depends(get_db)):
    from sqlalchemy import extract
    today = date.today()
    year = year or today.year
    month = month or today.month
    qs = db.query(models.Sale).filter(extract('year', models.Sale.date) == year, extract('month', models.Sale.date) == month).all()
    total_litres = sum([s.litres for s in qs])
    total_amount = sum([s.total_price for s in qs])
    return {"year": year, "month": month, "total_litres": total_litres, "total_amount": total_amount}
