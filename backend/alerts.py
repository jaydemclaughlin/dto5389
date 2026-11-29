
from database import get_connection


def get_expiration_alerts(days=30):
    """Find batches that are expired or expiring soon."""

    connection = get_connection()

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
                WHEN b.expiration_date <= date('now', ?)
                    THEN 'Expiring Soon'
                ELSE 'Safe'
            END AS alert_status

        FROM batches b

        JOIN supplies s
            ON b.supply_id = s.supply_id

        WHERE b.expiration_date <= date('now', ?)

        ORDER BY b.expiration_date
    """, (f"+{days} days", f"+{days} days")).fetchall()

    connection.close()

    return [dict(alert) for alert in alerts]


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

