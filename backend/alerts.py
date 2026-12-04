
from database import get_connection


def get_expiration_alerts(days=30):
    """Find expired batches and batches expiring within the selected number of days."""

    connection = get_connection()

    try:
        alerts = connection.execute("""
            SELECT
                b.batch_id,
                b.batch_number,
                s.name AS supply_name,
                b.quantity,
                b.expiration_date,

                CASE
                    WHEN b.expiration_date < date('now')
                        THEN 'Expired'
                    ELSE 'Expiring Soon'
                END AS alert_status

            FROM batches b

            JOIN supplies s
                ON b.supply_id = s.supply_id

            WHERE b.quantity > 0
              AND b.expiration_date <= date('now', ?)

            ORDER BY b.expiration_date
        """, (f"+{days} days",)).fetchall()

        return [dict(alert) for alert in alerts]

    finally:
        connection.close()


if __name__ == "__main__":

    print("\nEXPIRATION ALERTS")
    print("-----------------")

    alerts = get_expiration_alerts(60)

    if not alerts:
        print("No expiration alerts found.")

    for alert in alerts:
        print(
            f'{alert["supply_name"]} | '
            f'Batch: {alert["batch_number"]} | '
            f'Quantity: {alert["quantity"]} | '
            f'Expires: {alert["expiration_date"]} | '
            f'Status: {alert["alert_status"]}'
        )
