import sqlite3
from pathlib import Path

# Find the main project folder
PROJECT_FOLDER = Path(__file__).resolve().parent.parent

# Store the database inside the data folder
DATABASE_PATH = PROJECT_FOLDER / "data" / "inventory.db"


def get_connection():
    """Connect to the SQLite database."""

    # Make sure the data folder exists
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)

    # Allow us to access database columns by name
    connection.row_factory = sqlite3.Row

    # Make SQLite enforce foreign key relationships
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def create_tables():
    """Create all the tables needed for the project."""

    connection = get_connection()

    connection.executescript("""

    -- 1. SUPPLIERS
    CREATE TABLE IF NOT EXISTS suppliers (
        supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
        supplier_name TEXT NOT NULL,
        contact_email TEXT,
        phone TEXT,
        lead_time_days INTEGER NOT NULL DEFAULT 5,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    -- 2. SUPPLIES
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

    -- 3. BATCHES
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

    -- 4. INVENTORY TRANSACTIONS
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

    -- 5. USERS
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

    -- 6. PURCHASE ORDERS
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

    -- 7. PURCHASE ORDER ITEMS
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

    -- 8. APPROVALS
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

    -- 9. AUDIT LOGS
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

    connection.commit()
    connection.close()

    print("Database and tables created successfully!")


if __name__ == "__main__":
    create_tables()
