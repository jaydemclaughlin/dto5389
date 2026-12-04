
from database import get_connection


def get_demand_forecast():
    """Forecast demand and calculate suggested replenishment quantities."""

    connection = get_connection()

    try:
        forecasts = connection.execute("""
            SELECT
                s.supply_id,
                s.name AS supply_name,
                s.unit,
                s.reorder_point,
                s.target_stock,

                COALESCE((
                    SELECT SUM(b.quantity)
                    FROM batches b
                    WHERE b.supply_id = s.supply_id
                      AND b.expiration_date >= date('now')
                ), 0)
                -
                COALESCE((
                    SELECT SUM(t.quantity)
                    FROM transactions t
                    JOIN batches tb
                        ON t.batch_id = tb.batch_id
                    WHERE t.supply_id = s.supply_id
                      AND t.transaction_type = 'Usage'
                      AND tb.expiration_date >= date('now')
                ), 0) AS current_stock,

                COALESCE((
                    SELECT AVG(t.quantity)
                    FROM transactions t
                    WHERE t.supply_id = s.supply_id
                      AND t.transaction_type = 'Usage'
                ), 0) AS average_usage

            FROM supplies s
            ORDER BY s.name
        """).fetchall()

    finally:
        connection.close()

    results = []

    for item in forecasts:

        current_stock = max(0, item["current_stock"])
        average_usage = item["average_usage"]
        monthly_demand = average_usage * 4

        reorder_needed = (
            current_stock <= item["reorder_point"]
            or current_stock < monthly_demand
        )

        if reorder_needed:
            suggested_order = max(
                0,
                item["target_stock"] - current_stock,
                monthly_demand - current_stock
            )
        else:
            suggested_order = 0

        results.append({
            "supply_id": item["supply_id"],
            "supply_name": item["supply_name"],
            "unit": item["unit"],
            "current_stock": current_stock,
            "average_usage": round(average_usage, 2),
            "estimated_monthly_demand": round(monthly_demand, 2),
            "reorder_point": item["reorder_point"],
            "target_stock": item["target_stock"],
            "reorder_needed": reorder_needed,
            "suggested_order_quantity": suggested_order
        })

    return results


if __name__ == "__main__":

    print("\nHOSPITAL DEMAND AND RESTOCKING FORECAST")
    print("---------------------------------------")

    for item in get_demand_forecast():

        print(f'\n{item["supply_name"]}')
        print(f'Current stock: {item["current_stock"]} {item["unit"]}')
        print(f'Monthly demand: {item["estimated_monthly_demand"]}')
        print(f'Reorder required: {item["reorder_needed"]}')
        print(f'Suggested order: {item["suggested_order_quantity"]}')
