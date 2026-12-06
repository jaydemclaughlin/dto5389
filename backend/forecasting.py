
from database import get_connection
from math import ceil
import json


def get_demand_forecast():
    """Forecast demand using manager estimates or usage history."""

    connection = get_connection()

    try:
        forecasts = connection.execute("""
            SELECT
                s.supply_id,
                s.name AS supply_name,
                s.unit,
                s.reorder_point,
                s.target_stock,
                s.estimated_monthly_demand,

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

        current_stock = max(0, item["current_stock"] or 0)
        average_usage = item["average_usage"] or 0

        # Use the manager's estimate when one exists.
        # Otherwise, use the existing usage-based calculation.
        if item["estimated_monthly_demand"] is not None:

            monthly_demand = item["estimated_monthly_demand"]
            demand_source = "Manager estimate"

        else:

            monthly_demand = average_usage * 4
            demand_source = "Usage-based estimate"

        reorder_needed = (
            current_stock <= item["reorder_point"]
            or current_stock < monthly_demand
        )

        if reorder_needed:

            suggested_order = max(
                0,
                item["target_stock"] - current_stock,
                ceil(monthly_demand - current_stock)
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
            "demand_source": demand_source,
            "reorder_point": item["reorder_point"],
            "target_stock": item["target_stock"],
            "reorder_needed": reorder_needed,
            "suggested_order_quantity": suggested_order
        })

    return results


def get_inventory_planning():
    """Retrieve planning information for all supplies."""

    return get_demand_forecast()


def update_inventory_planning(
    supply_id,
    estimated_monthly_demand,
    reorder_point,
    target_stock,
    manager_id
):
    """Update supply planning values and record the change."""

    if estimated_monthly_demand < 0:
        raise ValueError("Monthly demand cannot be negative.")

    if reorder_point < 0 or target_stock < 0:
        raise ValueError("Stock planning values cannot be negative.")

    if target_stock < reorder_point:
        raise ValueError(
            "Target stock must be greater than or equal to the reorder point."
        )

    connection = get_connection()

    try:

        supply = connection.execute("""
            SELECT
                supply_id,
                name,
                estimated_monthly_demand,
                reorder_point,
                target_stock
            FROM supplies
            WHERE supply_id = ?
        """, (supply_id,)).fetchone()

        if supply is None:
            raise ValueError("Supply not found.")

        old_values = {
            "estimated_monthly_demand": supply["estimated_monthly_demand"],
            "reorder_point": supply["reorder_point"],
            "target_stock": supply["target_stock"]
        }

        new_values = {
            "estimated_monthly_demand": estimated_monthly_demand,
            "reorder_point": reorder_point,
            "target_stock": target_stock
        }

        connection.execute("""
            UPDATE supplies
            SET
                estimated_monthly_demand = ?,
                reorder_point = ?,
                target_stock = ?
            WHERE supply_id = ?
        """, (
            estimated_monthly_demand,
            reorder_point,
            target_stock,
            supply_id
        ))

        # Record the change in the existing audit log.
        audit_details = {
            "supply_name": supply["name"],
            "previous_values": old_values,
            "new_values": new_values
        }

        connection.execute("""
            INSERT INTO audit_logs (
                user_id,
                action,
                entity_type,
                entity_id,
                details
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            manager_id,
            "Updated inventory planning",
            "Supply",
            supply_id,
            json.dumps(audit_details)
        ))

        connection.commit()

        return {
            "supply_id": supply_id,
            "supply_name": supply["name"],
            **new_values,
            "message": "Inventory planning updated successfully."
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":

    print("\nHOSPITAL DEMAND AND RESTOCKING FORECAST")
    print("---------------------------------------")

    for item in get_demand_forecast():

        print(f'\n{item["supply_name"]}')
        print(f'Current stock: {item["current_stock"]} {item["unit"]}')
        print(f'Monthly demand: {item["estimated_monthly_demand"]}')
        print(f'Demand source: {item["demand_source"]}')
        print(f'Reorder required: {item["reorder_needed"]}')
        print(f'Suggested order: {item["suggested_order_quantity"]}')
