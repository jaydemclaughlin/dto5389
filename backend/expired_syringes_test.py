
import sqlite3
from pathlib import Path
from datetime import date, datetime

from database import get_connection
from disposal import initialize_disposal_table


DATABASE_PATH = Path("data/inventory.db")
TEST_BATCH_NUMBER = "TEST-EXPIRED-SYRINGES"


def main():

    if not DATABASE_PATH.exists():
        print("Database not found. Run this from the project root.")
        return

    # Back up the existing database.
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = DATABASE_PATH.with_name(
        f"inventory_before_disposal_test_{timestamp}.db"
    )

    source = sqlite3.connect(str(DATABASE_PATH))
    backup = sqlite3.connect(str(backup_path))

    try:
        source.backup(backup)
    finally:
        backup.close()
        source.close()

    print(f"Database backup created: {backup_path}")

    # Create the disposal records table.
    initialize_disposal_table()

    connection = get_connection()

    try:
        syringe = connection.execute("""
            SELECT supply_id, name, unit
            FROM supplies
            WHERE name = 'Syringes'
        """).fetchone()

        if syringe is None:
            print("Syringes were not found in the supplies table.")
            return

        existing_batch = connection.execute("""
            SELECT batch_id
            FROM batches
            WHERE batch_number = ?
        """, (TEST_BATCH_NUMBER,)).fetchone()

        if existing_batch:
            print("The expired Syringes test batch already exists.")
            return

        expiration_date = date.today().isoformat()

        connection.execute("""
            INSERT INTO batches (
                supply_id,
                batch_number,
                quantity,
                expiration_date
            )
            VALUES (?, ?, ?, ?)
        """, (
            syringe["supply_id"],
            TEST_BATCH_NUMBER,
            20,
            expiration_date
        ))

        connection.commit()

        print("\nExpired Syringes test batch created successfully.")
        print(f"Supply: {syringe['name']}")
        print(f"Batch: {TEST_BATCH_NUMBER}")
        print(f"Quantity: 20 {syringe['unit']}")
        print(f"Expiration date: {expiration_date}")
        print("\nRefresh MediStock to view the expired batch.")

    except Exception as error:
        connection.rollback()
        print(f"Error creating test data: {error}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()

