
from database import get_connection
from datetime import date, timedelta
import sqlite3
from pathlib import Path


# Supplies to use for the demonstration
LOW_STOCK_SUPPLIES = [
    "Bandages",
    "IV Bags"
]

EXPIRING_SUPPLIES = [
    "Surgical Gloves",
    "Surgical Masks"
]


def get_current_stock(connection, supply_id):
    """Calculate current unexpired stock after recorded usage."""

    result = connection.execute("""
        SELECT
            COALESCE((
                SELECT SUM(quantity)
                FROM batches
                WHERE supply_id = ?
                  AND expiration_date >= date('now')
            ), 0)
            -
            COALESCE((
                SELECT SUM(t.quantity)
                FROM transactions t
                JOIN batches b ON t.batch_id = b.batch_id
                WHERE t.supply_id = ?
                  AND t.transaction_type = 'Usage'
                  AND b.expiration_date >= date('now')
            ), 0) AS current_stock
    """, (supply_id, supply_id)).fetchone()

    return max(0, result["current_stock"])


def create_low_stock_test_data(connection):
    print("\nCREATING LOW-STOCK TEST DATA")
    print("----------------------------")

    for supply_name in LOW_STOCK_SUPPLIES:

        supply = connection.execute("""
            SELECT supply_id, name, reorder_point
            FROM supplies
            WHERE name = ?
        """, (supply_name,)).fetchone()

        if supply is None:
            print(f"Skipped {supply_name}: supply not found.")
            continue

        marker = f"TEST-LOW-STOCK-ALERT:{supply['supply_id']}"

        existing_test = connection.execute("""
            SELECT transaction_id
            FROM transactions
            WHERE notes = ?
        """, (marker,)).fetchone()

        if existing_test:
            print(f"{supply_name}: test record already exists.")
            continue

        current_stock = get_current_stock(
            connection,
            supply["supply_id"]
        )

        reorder_point = supply["reorder_point"]

        if reorder_point <= 0:
            print(f"{supply_name}: reorder point is zero; skipped.")
            continue

        # Bring stock below the reorder point.
        target_stock = max(0, reorder_point - 5)

        if current_stock <= target_stock:
            print(
                f"{supply_name}: already at or below "
                f"the test stock level ({current_stock})."
            )
            continue

        usage_quantity = current_stock - target_stock

        batch = connection.execute("""
            SELECT batch_id
            FROM batches
            WHERE supply_id = ?
              AND expiration_date >= date('now')
            ORDER BY expiration_date DESC
            LIMIT 1
        """, (supply["supply_id"],)).fetchone()

        if batch is None:
            print(f"{supply_name}: no usable batch found.")
            continue

        connection.execute("""
            INSERT INTO transactions (
                supply_id,
                batch_id,
                transaction_type,
                quantity,
                notes
            )
            VALUES (?, ?, 'Usage', ?, ?)
        """, (
            supply["supply_id"],
            batch["batch_id"],
            usage_quantity,
            marker
        ))

        print(
            f"{supply_name}: stock adjusted from "
            f"{current_stock} to {target_stock}."
        )


def create_expiration_test_data(connection):
    print("\nCREATING EXPIRATION TEST DATA")
    print("-----------------------------")

    expiration_date = (
        date.today() + timedelta(days=7)
    ).isoformat()

    for supply_name in EXPIRING_SUPPLIES:

        supply = connection.execute("""
            SELECT supply_id, name
            FROM supplies
            WHERE name = ?
        """, (supply_name,)).fetchone()

        if supply is None:
            print(f"Skipped {supply_name}: supply not found.")
            continue

        marker = f"TEST-EXPIRY-{supply['supply_id']}"

        existing_batch = connection.execute("""
            SELECT batch_id
            FROM batches
            WHERE batch_number = ?
        """, (marker,)).fetchone()

        if existing_batch:
            print(f"{supply_name}: test batch already exists.")
            continue

        connection.execute("""
            INSERT INTO batches (
                supply_id,
                batch_number,
                quantity,
                expiration_date
            )
            VALUES (?, ?, ?, ?)
        """, (
            supply["supply_id"],
            marker,
            5,
            expiration_date
        ))

        print(
            f"{supply_name}: added 5 units expiring "
            f"{expiration_date}."
        )


def main():
    database_path = Path("data/inventory.db")

    if not database_path.exists():
        print("Database not found. Run this script from the project root.")
        return

    # Create a consistent SQLite backup before making changes.
    backup_path = database_path.with_name(
        f"inventory_before_alert_test_{date.today().isoformat()}.db"
    )

    source = sqlite3.connect(str(database_path))
    backup = sqlite3.connect(str(backup_path))

    try:
        source.backup(backup)
    finally:
        backup.close()
        source.close()

    print(f"Database backup created: {backup_path}")

    connection = get_connection()

    try:
        create_low_stock_test_data(connection)
        create_expiration_test_data(connection)

        connection.commit()

        print("\nTest data added successfully.")
        print("Refresh your MediStock dashboard to view the alerts.")

    except Exception as error:
        connection.rollback()
        print(f"\nAn error occurred: {error}")
        print("Changes were rolled back.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()

