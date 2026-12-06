
from database import get_connection


def get_inventory():
    """Return all supplies and their usable remaining stock.

    Expired batches are excluded from usable inventory.
    A batch is considered expired on its expiration date.
    """

    connection = get_connection()

    try:
        inventory = connection.execute("""
            SELECT
                s.supply_id,
                s.name,
                s.category,
                s.unit,
                s.reorder_point,
                s.target_stock,
                s.unit_price,
                s.preferred_supplier_id,

                COALESCE(SUM(
                    CASE
                        WHEN date(b.expiration_date) > date('now')
                        THEN b.quantity
                        ELSE 0
                    END
                ), 0)
                -
                COALESCE((
                    SELECT SUM(t.quantity)
                    FROM transactions t
                    JOIN batches tb
                        ON t.batch_id = tb.batch_id
                    WHERE tb.supply_id = s.supply_id
                      AND date(tb.expiration_date) > date('now')
                      AND t.transaction_type = 'Usage'
                ), 0) AS current_stock

            FROM supplies s

            LEFT JOIN batches b
                ON s.supply_id = b.supply_id

            GROUP BY s.supply_id

            ORDER BY s.name
        """).fetchall()

        return [dict(item) for item in inventory]

    finally:
        connection.close()


def get_low_stock():
    """Return supplies that have reached their reorder point."""

    inventory = get_inventory()

    low_stock = []

    for item in inventory:
        if item["current_stock"] <= item["reorder_point"]:
            low_stock.append(item)

    return low_stock


if __name__ == "__main__":

    print("\nHOSPITAL INVENTORY")
    print("------------------")

    for item in get_inventory():
        print(
            f'{item["name"]}: '
            f'{item["current_stock"]} {item["unit"]}'
        )

    print("\nLOW STOCK ALERTS")
    print("----------------")

    for item in get_low_stock():
        print(
            f'{item["name"]}: '
            f'{item["current_stock"]} remaining '
            f'(Reorder point: {item["reorder_point"]})'
        )
