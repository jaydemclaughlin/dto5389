
import pandas as pd
from database import get_connection


def get_demand_forecast():
    """Estimate future demand using average historical usage."""

    connection = get_connection()

    transactions = connection.execute("""
        SELECT
            s.supply_id,
            s.name AS supply_name,
            s.unit,
            t.quantity,
            t.created_at

        FROM transactions t

        JOIN supplies s
            ON t.supply_id = s.supply_id

        WHERE t.transaction_type = 'Usage'
    """).fetchall()

    connection.close()

    if not transactions:
        return []

    df = pd.DataFrame([dict(row) for row in transactions])

    # Calculate average usage per recorded transaction
    forecasts = df.groupby(
        ["supply_id", "supply_name", "unit"]
    )["quantity"].mean().reset_index()

    results = []

    for _, item in forecasts.iterrows():

        average_usage = item["quantity"]

        results.append({
            "supply_id": int(item["supply_id"]),
            "supply_name": item["supply_name"],
            "unit": item["unit"],
            "average_usage": round(float(average_usage), 2),
            "estimated_monthly_demand": round(
                float(average_usage) * 4, 2
            )
        })

    return results


if __name__ == "__main__":

    print("\nHOSPITAL DEMAND FORECAST")
    print("-----------------------")

    forecasts = get_demand_forecast()

    if not forecasts:
        print("No historical usage data available.")

    for item in forecasts:
        print(
            f'{item["supply_name"]}: '
            f'Average usage = {item["average_usage"]} '
            f'{item["unit"]} per recorded transaction | '
            f'Estimated demand = '
            f'{item["estimated_monthly_demand"]} '
            f'{item["unit"]} per month'
        )

