
from database import get_connection
from datetime import date
import json


def initialize_disposal_table():
    """Create the disposal table if it does not exist."""

    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS inventory_disposals (
                disposal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supply_id INTEGER NOT NULL,
                batch_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                disposal_date TEXT NOT NULL,
                reason TEXT NOT NULL,
                notes TEXT,
                user_id INTEGER NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()

    finally:
        connection.close()


def get_expired_inventory():
    """Return expired batches with quantities awaiting disposal."""

    initialize_disposal_table()

    connection = get_connection()

    try:
        batches = connection.execute("""
            SELECT
                b.batch_id,
                b.supply_id,
                s.name AS supply_name,
                s.unit,
                b.batch_number,
                b.expiration_date,
                b.quantity AS original_quantity,

                COALESCE((
                    SELECT SUM(t.quantity)
                    FROM transactions t
                    WHERE t.batch_id = b.batch_id
                      AND t.transaction_type = 'Usage'
                ), 0) AS used_quantity,

                COALESCE((
                    SELECT SUM(d.quantity)
                    FROM inventory_disposals d
                    WHERE d.batch_id = b.batch_id
                ), 0) AS disposed_quantity

            FROM batches b

            JOIN supplies s
                ON b.supply_id = s.supply_id

            WHERE date(b.expiration_date) <= date('now')

            ORDER BY b.expiration_date ASC, s.name
        """).fetchall()

        results = []

        for batch in batches:

            remaining = max(
                0,
                batch["original_quantity"]
                - batch["used_quantity"]
                - batch["disposed_quantity"]
            )

            if remaining > 0:

                results.append({
                    "batch_id": batch["batch_id"],
                    "supply_id": batch["supply_id"],
                    "supply_name": batch["supply_name"],
                    "unit": batch["unit"],
                    "batch_number": batch["batch_number"],
                    "expiration_date": batch["expiration_date"],
                    "original_quantity": batch["original_quantity"],
                    "used_quantity": batch["used_quantity"],
                    "disposed_quantity": batch["disposed_quantity"],
                    "remaining_quantity": remaining
                })

        return results

    finally:
        connection.close()


def record_disposal(
    batch_id,
    quantity,
    reason,
    user_id,
    notes=None
):
    """Record disposal of an expired inventory batch."""

    initialize_disposal_table()

    if quantity <= 0:
        raise ValueError(
            "Disposal quantity must be greater than zero."
        )

    if not reason or not reason.strip():
        raise ValueError("A disposal reason is required.")

    connection = get_connection()

    try:

        batch = connection.execute("""
            SELECT
                b.batch_id,
                b.supply_id,
                b.batch_number,
                b.quantity,
                b.expiration_date,
                s.name AS supply_name,
                s.unit

            FROM batches b

            JOIN supplies s
                ON b.supply_id = s.supply_id

            WHERE b.batch_id = ?
        """, (batch_id,)).fetchone()

        if batch is None:
            raise ValueError("Inventory batch not found.")

        if date.fromisoformat(
            batch["expiration_date"]
        ) > date.today():

            raise ValueError(
                "This batch has not reached its expiration date."
            )

        used_quantity = connection.execute("""
            SELECT COALESCE(SUM(quantity), 0)
            FROM transactions
            WHERE batch_id = ?
              AND transaction_type = 'Usage'
        """, (batch_id,)).fetchone()[0]

        disposed_quantity = connection.execute("""
            SELECT COALESCE(SUM(quantity), 0)
            FROM inventory_disposals
            WHERE batch_id = ?
        """, (batch_id,)).fetchone()[0]

        remaining_quantity = (
            batch["quantity"]
            - used_quantity
            - disposed_quantity
        )

        if quantity > remaining_quantity:
            raise ValueError(
                f"Only {max(0, remaining_quantity)} "
                f"{batch['unit']} remain available for disposal."
            )

        if remaining_quantity <= 0:
            raise ValueError(
                "This batch has already been fully accounted for."
            )

        disposal_date = date.today().isoformat()

        cursor = connection.execute("""
            INSERT INTO inventory_disposals (
                supply_id,
                batch_id,
                quantity,
                disposal_date,
                reason,
                notes,
                user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            batch["supply_id"],
            batch_id,
            quantity,
            disposal_date,
            reason.strip(),
            notes,
            user_id
        ))

        disposal_id = cursor.lastrowid

        audit_details = {
            "supply_name": batch["supply_name"],
            "batch_number": batch["batch_number"],
            "quantity_disposed": quantity,
            "unit": batch["unit"],
            "reason": reason.strip(),
            "disposal_date": disposal_date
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
            user_id,
            "Recorded inventory disposal",
            "Inventory Disposal",
            disposal_id,
            json.dumps(audit_details)
        ))

        connection.commit()

        return {
            "disposal_id": disposal_id,
            "supply_name": batch["supply_name"],
            "batch_number": batch["batch_number"],
            "quantity_disposed": quantity,
            "unit": batch["unit"],
            "disposal_date": disposal_date,
            "reason": reason.strip(),
            "message": "Inventory disposal recorded successfully."
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_disposal_history():
    """Return disposal records for manager review."""

    initialize_disposal_table()

    connection = get_connection()

    try:

        records = connection.execute("""
            SELECT
                d.disposal_id,
                s.name AS supply_name,
                s.unit,
                b.batch_number,
                b.expiration_date,
                d.quantity,
                d.disposal_date,
                d.reason,
                d.notes,
                d.user_id AS recorded_by_user_id,
                d.created_at

            FROM inventory_disposals d

            JOIN supplies s
                ON d.supply_id = s.supply_id

            JOIN batches b
                ON d.batch_id = b.batch_id

            ORDER BY d.created_at DESC
        """).fetchall()

        return [dict(record) for record in records]

    finally:
        connection.close()
