
import sqlite3
from pathlib import Path

# Find the main project folder
PROJECT_FOLDER = Path(__file__).resolve().parent.parent

# Store the database inside the data folder
DATABASE_PATH = PROJECT_FOLDER / "data" / "inventory.db"


def get_connection():
    """Connect to the SQLite database."""

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def create_tables():
    """Create all required tables and update existing database schema."""

    connection = get_connection()

    try:
        connection.executescript("""

        CREATE TABLE IF NOT EXISTS suppliers (
            supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_name TEXT NOT NULL,
            contact_email TEXT,
            phone TEXT,
            lead_time_days INTEGER NOT NULL DEFAULT 5,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS supplies (
            supply_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT,
            unit TEXT NOT NULL,
            reorder_point INTEGER NOT NULL DEFAULT 0,
            target_stock INTEGER NOT NULL DEFAULT 0,
            unit_price REAL DEFAULT 0,
            preferred_supplier_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (preferred_supplier_id)
                REFERENCES suppliers(supplier_id)
        );

        CREATE TABLE IF NOT EXISTS batches (
            batch_id INTEGER PRIMARY KEY AUTOINCREMENT,
            supply_id INTEGER NOT NULL,
            batch_number TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            expiration_date TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (supply_id)
                REFERENCES supplies(supply_id)
        );

        CREATE TABLE IF NOT EXISTS transactions (
            transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            supply_id INTEGER NOT NULL,
            batch_id INTEGER,
            transaction_type TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            notes TEXT,
            user_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (supply_id)
                REFERENCES supplies(supply_id),
            FOREIGN KEY (batch_id)
                REFERENCES batches(batch_id)
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            CHECK (role IN (
                'Inventory Employee',
                'Department Manager',
                'Inventory Receiver'
            ))
        );

        CREATE TABLE IF NOT EXISTS purchase_orders (
            order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER NOT NULL,
            created_by INTEGER NOT NULL,
            order_date TEXT DEFAULT CURRENT_TIMESTAMP,
            expected_delivery TEXT,
            status TEXT NOT NULL DEFAULT 'Pending Approval',
            total_cost REAL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (supplier_id)
                REFERENCES suppliers(supplier_id),
            FOREIGN KEY (created_by)
                REFERENCES users(user_id),
            CHECK (status IN (
                'Pending Approval',
                'Approved',
                'Ordered',
                'Partially Received',
                'Received',
                'Rejected',
                'Cancelled'
            ))
        );

        CREATE TABLE IF NOT EXISTS purchase_order_items (
            item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            supply_id INTEGER NOT NULL,
            quantity_ordered INTEGER NOT NULL,
            quantity_received INTEGER NOT NULL DEFAULT 0,
            unit_price REAL NOT NULL DEFAULT 0,
            FOREIGN KEY (order_id)
                REFERENCES purchase_orders(order_id),
            FOREIGN KEY (supply_id)
                REFERENCES supplies(supply_id),
            CHECK (quantity_ordered > 0),
            CHECK (quantity_received >= 0)
        );

        CREATE TABLE IF NOT EXISTS approvals (
            approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            decision TEXT NOT NULL,
            signed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            order_hash TEXT,
            signature TEXT,
            FOREIGN KEY (order_id)
                REFERENCES purchase_orders(order_id),
            FOREIGN KEY (user_id)
                REFERENCES users(user_id),
            CHECK (decision IN ('Approved', 'Rejected'))
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id INTEGER,
            details TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id)
                REFERENCES users(user_id)
        );

        """)

        # Migration: add manager-controlled monthly demand
        # to existing databases without deleting existing data.
        columns = connection.execute(
            "PRAGMA table_info(supplies)"
        ).fetchall()

        column_names = [column["name"] for column in columns]

        if "estimated_monthly_demand" not in column_names:
            connection.execute("""
                ALTER TABLE supplies
                ADD COLUMN estimated_monthly_demand REAL
            """)

        connection.commit()

        print("Database and tables created successfully!")

    finally:
        connection.close()


if __name__ == "__main__":
    create_tables()
