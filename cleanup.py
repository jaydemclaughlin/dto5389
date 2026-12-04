
import sqlite3
import shutil
from pathlib import Path
from datetime import datetime

DB_PATH = Path("data/inventory.db")

# 1. Create a backup before making changes
backup_path = Path(
    f"data/inventory_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
)
shutil.copy2(DB_PATH, backup_path)
print(f"Backup created: {backup_path}")

connection = sqlite3.connect(DB_PATH)
cursor = connection.cursor()

try:
    # 2. Check the current records
    print("Supplies before cleanup:",
          cursor.execute("SELECT COUNT(*) FROM supplies").fetchone()[0])

    # 3. Remove duplicate transactions.
    # Keep the first seven original transactions.
    cursor.execute("DELETE FROM transactions WHERE transaction_id > 7")

    # 4. Remove duplicate batches.
    # Keep the first seven original batches.
    cursor.execute("DELETE FROM batches WHERE batch_id > 7")

    # 5. Remove duplicate supplies.
    # Keep the original six supplies.
    cursor.execute("DELETE FROM supplies WHERE supply_id > 6")

    # 6. Remove duplicate suppliers.
    # Keep the original three suppliers.
    cursor.execute("DELETE FROM suppliers WHERE supplier_id > 3")

    # 7. Confirm the final counts
    supplies = cursor.execute(
        "SELECT COUNT(*) FROM supplies"
    ).fetchone()[0]

    batches = cursor.execute(
        "SELECT COUNT(*) FROM batches"
    ).fetchone()[0]

    transactions = cursor.execute(
        "SELECT COUNT(*) FROM transactions"
    ).fetchone()[0]

    suppliers = cursor.execute(
        "SELECT COUNT(*) FROM suppliers"
    ).fetchone()[0]

    # 8. Safety checks before committing
    assert supplies == 6, f"Expected 6 supplies, found {supplies}"
    assert batches == 7, f"Expected 7 batches, found {batches}"
    assert transactions == 7, f"Expected 7 transactions, found {transactions}"
    assert suppliers == 3, f"Expected 3 suppliers, found {suppliers}"

    connection.commit()

    print("\nCleanup successful!")
    print(f"Suppliers: {suppliers}")
    print(f"Supplies: {supplies}")
    print(f"Batches: {batches}")
    print(f"Transactions: {transactions}")

except Exception:
    connection.rollback()
    print("Cleanup failed. Changes rolled back.")
    raise

finally:
    connection.close()

