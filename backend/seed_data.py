
from database import get_connection, create_tables


def add_sample_data():
    create_tables()

    connection = get_connection()
    cursor = connection.cursor()

    try:
        # SAFETY CHECK:
        # Do not insert sample data if supplies already exist.
        existing_data = cursor.execute(
            "SELECT COUNT(*) FROM supplies"
        ).fetchone()[0]

        if existing_data > 0:
            print("Sample data already exists. Skipping seed.")
            return

        # 1. ADD SUPPLIERS
        suppliers = [
            ("MedSupply Canada", "orders@medsupply.example", "613-555-0101", 5),
            ("Hospital Essentials", "sales@essentials.example", "613-555-0102", 7),
            ("Clinical Products Ltd.", "info@clinical.example", "613-555-0103", 3)
        ]

        cursor.executemany("""
            INSERT INTO suppliers
            (supplier_name, contact_email, phone, lead_time_days)
            VALUES (?, ?, ?, ?)
        """, suppliers)

        # Retrieve supplier IDs instead of assuming their IDs
        supplier_ids = {
            name: supplier_id
            for supplier_id, name in cursor.execute(
                "SELECT supplier_id, supplier_name FROM suppliers"
            ).fetchall()
        }

        # 2. ADD MEDICAL SUPPLIES
        supplies = [
            ("Surgical Gloves", "PPE", "boxes", 100, 300, 12.50, "MedSupply Canada"),
            ("Surgical Masks", "PPE", "boxes", 80, 250, 8.00, "MedSupply Canada"),
            ("IV Bags", "IV Supplies", "units", 130, 300, 2.50, "Hospital Essentials"),
            ("Syringes", "Medical Equipment", "boxes", 60, 200, 15.00, "Clinical Products Ltd."),
            ("Bandages", "Wound Care", "boxes", 50, 150, 9.50, "Hospital Essentials"),
            ("Hand Sanitizer", "Cleaning", "bottles", 40, 120, 5.00, "MedSupply Canada")
        ]

        for name, category, unit, reorder, target, price, supplier in supplies:
            cursor.execute("""
                INSERT INTO supplies
                (name, category, unit, reorder_point, target_stock,
                 unit_price, preferred_supplier_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                name, category, unit, reorder, target, price,
                supplier_ids[supplier]
            ))

        # Retrieve actual supply IDs
        supply_ids = {
            name: supply_id
            for supply_id, name in cursor.execute(
                "SELECT supply_id, name FROM supplies"
            ).fetchall()
        }

        # 3. ADD INVENTORY BATCHES
        batches = [
            ("Surgical Gloves", "GLV-001", 75, "2027-06-30"),
            ("Surgical Gloves", "GLV-002", 80, "2028-01-31"),
            ("Surgical Masks", "MSK-001", 200, "2027-08-15"),
            ("IV Bags", "IV-001", 75, "2027-03-31"),
            ("Syringes", "SYR-001", 150, "2027-12-31"),
            ("Bandages", "BAN-001", 40, "2027-05-31"),
            ("Hand Sanitizer", "SAN-001", 100, "2027-09-30")
        ]

        batch_ids = {}

        for supply, number, quantity, expiration in batches:
            cursor.execute("""
                INSERT INTO batches
                (supply_id, batch_number, quantity, expiration_date)
                VALUES (?, ?, ?, ?)
            """, (supply_ids[supply], number, quantity, expiration))

            batch_ids[number] = cursor.lastrowid

        # 4. ADD HISTORICAL INVENTORY USAGE
        transactions = [
            ("Surgical Gloves", "GLV-001", 25, "Weekly glove usage"),
            ("Surgical Gloves", "GLV-001", 20, "Weekly glove usage"),
            ("Surgical Masks", "MSK-001", 30, "Weekly mask usage"),
            ("IV Bags", "IV-001", 25, "Weekly IV bag usage"),
            ("Syringes", "SYR-001", 50, "Weekly syringe usage"),
            ("Bandages", "BAN-001", 10, "Weekly bandage usage"),
            ("Hand Sanitizer", "SAN-001", 20, "Weekly sanitizer usage")
        ]

        for supply, batch, quantity, notes in transactions:
            cursor.execute("""
                INSERT INTO transactions
                (supply_id, batch_id, transaction_type, quantity, notes)
                VALUES (?, ?, ?, ?, ?)
            """, (
                supply_ids[supply],
                batch_ids[batch],
                "Usage",
                quantity,
                notes
            ))

        connection.commit()
        print("Sample hospital inventory data added successfully!")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    add_sample_data()

