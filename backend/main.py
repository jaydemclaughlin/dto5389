
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends

from database import create_tables
from inventory import get_inventory, get_low_stock
from alerts import get_expiration_alerts
from forecasting import get_demand_forecast

from procurement_api import (
    router as procurement_router,
    get_authenticated_user
)

from seed_data import add_sample_data
from authentication import create_demo_users


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Initializing MediStock database...")

    # Create tables and apply database migrations first.
    create_tables()

    # Load sample data and demo accounts.
    add_sample_data()
    create_demo_users()

    print("MediStock database is ready!")

    yield


app = FastAPI(
    title="Smart Hospital Inventory Management",
    description="API for managing hospital medical supplies",
    version="1.0",
    lifespan=lifespan
)

app.include_router(procurement_router)


@app.get("/")
def home():
    return {
        "message": "Smart Hospital Inventory API is running!"
    }


@app.get("/inventory")
def inventory(
    user: dict = Depends(get_authenticated_user)
):
    return get_inventory()


@app.get("/inventory/low-stock")
def low_stock(
    user: dict = Depends(get_authenticated_user)
):
    return get_low_stock()


@app.get("/inventory/expiration-alerts")
def expiration_alerts(
    user: dict = Depends(get_authenticated_user)
):
    return get_expiration_alerts(120)


@app.get("/inventory/forecast")
def forecast(
    user: dict = Depends(get_authenticated_user)
):
    return get_demand_forecast()
