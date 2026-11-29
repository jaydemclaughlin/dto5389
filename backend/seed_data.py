from database import get_connection, create_tables

def add_sample_data():
    create_tables()
    connection = get_connection()
    cursor = connection.cursor()
    # --------------------------------
    # 1. ADD SUPPLIERS
    # --------------------------------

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

    # --------------------------------
    # 2. ADD MEDICAL SUPPLIES
    # --------------------------------

    supplies = [
        ("Surgical Gloves", "PPE", "boxes", 100, 300, 12.50, 1),
        ("Surgical Masks", "PPE", "boxes", 80, 250, 8.00, 1),
        ("IV Bags", "IV Supplies", "units", 130, 300, 2.50, 2),
        ("Syringes", "Medical Equipment", "boxes", 60, 200, 15.00, 3),
        ("Bandages", "Wound Care", "boxes", 50, 150, 9.50, 2),
        ("Hand Sanitizer", "Cleaning", "bottles", 40, 120, 5.00, 1)
    ]

    cursor.executemany("""
        INSERT INTO supplies
        (name, category, unit, reorder_point, target_stock,
         unit_price, preferred_supplier_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, supplies)

    # --------------------------------
    # 3. ADD INVENTORY BATCHES
    # --------------------------------

    batches = [
        (1, "GLV-001", 75, "2027-06-30"),
        (1, "GLV-002", 80, "2028-01-31"),
        (2, "MSK-001", 200, "2027-08-15"),
        (3, "IV-001", 75, "2027-03-31"),
        (4, "SYR-001", 150, "2027-12-31"),
        (5, "BAN-001", 40, "2027-05-31"),
        (6, "SAN-001", 100, "2027-09-30")
    ]

    cursor.executemany("""
        INSERT INTO batches
        (supply_id, batch_number, quantity, expiration_date)
        VALUES (?, ?, ?, ?)
    """, batches)

    # --------------------------------
    # 4. ADD HISTORICAL INVENTORY USAGE
    # --------------------------------

    transactions = [
        (1, 1, "Usage", 25, "Weekly glove usage"),
        (1, 1, "Usage", 20, "Weekly glove usage"),
        (2, 3, "Usage", 30, "Weekly mask usage"),
        (3, 4, "Usage", 25, "Weekly IV bag usage"),
        (4, 5, "Usage", 50, "Weekly syringe usage"),
        (5, 6, "Usage", 10, "Weekly bandage usage"),
        (6, 7, "Usage", 20, "Weekly sanitizer usage")
    ]

    cursor.executemany("""
        INSERT INTO transactions
        (supply_id, batch_id, transaction_type, quantity, notes)
        VALUES (?, ?, ?, ?, ?)
    """, transactions)

    connection.commit()
    connection.close()

    print("Sample hospital inventory data added successfully!")


if __name__ == "__main__":
    add_sample_data()

