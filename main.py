
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import engine, Base
from routes import customers, products,purchasehistory,SMSTrigger,DefaultCustomerPurchase


app = FastAPI(title="Ko-Kaapi API")
Base.metadata.create_all(bind=engine)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(customers.router)
app.include_router(products.router)
app.include_router(purchasehistory.router)
app.include_router(SMSTrigger.router)
app.include_router(DefaultCustomerPurchase.router)

if __name__ == "__main__":
    import uvicorn
    from main import app  # safe inside script or .exe
    uvicorn.run(app, host="127.0.0.1", port=8000)