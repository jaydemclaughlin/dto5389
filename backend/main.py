
from fastapi import FastAPI

from inventory import get_inventory, get_low_stock
from alerts import get_expiration_alerts
from forecasting import get_demand_forecast

app = FastAPI(
    title="Smart Hospital Inventory Management",
    description="API for managing hospital medical supplies",
    version="1.0"
)


@app.get("/")
def home():
    return {
        "message": "Smart Hospital Inventory API is running!"
    }


@app.get("/inventory")
def inventory():
    return get_inventory()


@app.get("/inventory/low-stock")
def low_stock():
    return get_low_stock()


@app.get("/inventory/expiration-alerts")
def expiration_alerts():
    return get_expiration_alerts(60)


@app.get("/inventory/forecast")
def forecast():
    return get_demand_forecast()

