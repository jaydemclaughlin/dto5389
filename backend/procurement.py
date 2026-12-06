
from database import get_connection
from forecasting import get_demand_forecast
from math import ceil
from datetime import date, timedelta
from decimal import Decimal
from signatures import sign_order, verify_signature, hash_purchase_order


# --------------------------------------------------
# SUPPLIER MANAGEMENT
# --------------------------------------------------

def get_suppliers():
    """Retrieve all suppliers from the database."""

    connection = get_connection()

    try:
        suppliers = connection.execute("""
            SELECT
                supplier_id,
                supplier_name,
                contact_email,
                phone,
                lead_time_days
            FROM suppliers
            ORDER BY supplier_id
        """).fetchall()

        return [dict(supplier) for supplier in suppliers]

    finally:
        connection.close()


def add_supplier(supplier_name, contact_email, phone, lead_time_days):
    """Add a new supplier to the database."""

    if not supplier_name.strip():
        raise ValueError("Supplier name cannot be empty.")

    if lead_time_days < 0:
        raise ValueError("Lead time cannot be negative.")

    connection = get_connection()

    try:
        cursor = connection.execute("""
            INSERT INTO suppliers
            (supplier_name, contact_email, phone, lead_time_days)
            VALUES (?, ?, ?, ?)
        """, (supplier_name, contact_email, phone, lead_time_days))

        connection.commit()

        return cursor.lastrowid

    finally:
        connection.close()


def update_supplier_contact(supplier_id, contact_email, phone):
    """Update the contact information of an existing supplier."""

    connection = get_connection()

    try:
        cursor = connection.execute("""
            UPDATE suppliers
            SET contact_email = ?, phone = ?
            WHERE supplier_id = ?
        """, (contact_email, phone, supplier_id))

        if cursor.rowcount == 0:
            raise ValueError("Supplier not found.")

        connection.commit()

        return {"message": "Supplier contact updated successfully."}

    finally:
        connection.close()


def get_supplier_lead_time(supplier_id):
    """Retrieve the delivery lead time of a supplier."""

    connection = get_connection()

    try:
        supplier = connection.execute("""
            SELECT supplier_id, supplier_name, lead_time_days
            FROM suppliers
            WHERE supplier_id = ?
        """, (supplier_id,)).fetchone()

        if supplier is None:
            raise ValueError("Supplier not found.")

        return dict(supplier)

    finally:
        connection.close()


def assign_preferred_supplier(supply_id, supplier_id):
    """Associate a medical supply with its preferred supplier."""

    connection = get_connection()

    try:
        supplier = connection.execute("""
            SELECT supplier_id
            FROM suppliers
            WHERE supplier_id = ?
        """, (supplier_id,)).fetchone()

        if supplier is None:
            raise ValueError("Supplier not found.")

        cursor = connection.execute("""
            UPDATE supplies
            SET preferred_supplier_id = ?
            WHERE supply_id = ?
        """, (supplier_id, supply_id))

        if cursor.rowcount == 0:
            raise ValueError("Medical supply not found.")

        connection.commit()

        return {"message": "Preferred supplier assigned successfully."}

    finally:
        connection.close()


# --------------------------------------------------
# OUTSTANDING PURCHASE ORDER QUANTITIES
# --------------------------------------------------

def get_outstanding_order_quantity(supply_id):
    """Calculate quantities already ordered but not yet received."""

    connection = get_connection()

    try:
        result = connection.execute("""
            SELECT COALESCE(SUM(
                poi.quantity_ordered - poi.quantity_received
            ), 0) AS outstanding_quantity

            FROM purchase_order_items poi

            JOIN purchase_orders po
                ON poi.order_id = po.order_id

            WHERE poi.supply_id = ?

            AND po.status IN (
                'Pending Approval',
                'Approved',
                'Ordered',
                'Partially Received'
            )
        """, (supply_id,)).fetchone()

        return result["outstanding_quantity"]

    finally:
        connection.close()


# --------------------------------------------------
# RESTOCKING RECOMMENDATIONS
# --------------------------------------------------

def get_restocking_recommendations():
    """Generate purchase recommendations using demand forecasts."""

    forecasts = get_demand_forecast()

    connection = get_connection()

    try:
        supplies = connection.execute("""
            SELECT
                supply_id,
                name,
                unit,
                reorder_point,
                target_stock,
                preferred_supplier_id,
                unit_price
            FROM supplies
        """).fetchall()

        supply_lookup = {
            item["supply_id"]: dict(item)
            for item in supplies
        }

    finally:
        connection.close()

    recommendations = []

    for item in forecasts:

        if not item["reorder_needed"]:
            continue

        supply_id = item["supply_id"]
        supply = supply_lookup.get(supply_id)

        if supply is None:
            continue

        outstanding_quantity = get_outstanding_order_quantity(
            supply_id
        )

        suggested_quantity = max(
            0,
            ceil(
                item["suggested_order_quantity"] - outstanding_quantity
            )
        )

        if suggested_quantity == 0:
            continue

        supplier_id = supply["preferred_supplier_id"]

        supplier = (
            get_supplier_lead_time(supplier_id)
            if supplier_id is not None
            else None
        )

        unit_price = supply["unit_price"] or 0

        estimated_cost = round(
            suggested_quantity * unit_price, 2
        )

        recommendations.append({
            "supply_id": supply_id,
            "supply_name": supply["name"],
            "unit": supply["unit"],
            "current_stock": item["current_stock"],
            "reorder_point": item["reorder_point"],
            "target_stock": item["target_stock"],
            "monthly_demand": item["estimated_monthly_demand"],
            "suggested_quantity": suggested_quantity,
            "preferred_supplier_id": supplier_id,
            "supplier_name": (
                supplier["supplier_name"]
                if supplier else None
            ),
            "lead_time_days": (
                supplier["lead_time_days"]
                if supplier else None
            ),
            "unit_price": unit_price,
            "estimated_cost": estimated_cost
        })

    return recommendations


# --------------------------------------------------
# CREATE PURCHASE ORDERS
# --------------------------------------------------

def create_purchase_order(supplier_id, created_by, items):
    """Create a purchase order with one or more supplies."""

    if not items:
        raise ValueError("Purchase order must contain at least one item.")

    connection = get_connection()

    try:
        # Verify the employee
        user = connection.execute("""
            SELECT user_id, role
            FROM users
            WHERE user_id = ?
        """, (created_by,)).fetchone()

        if user is None:
            raise ValueError("User not found.")

        if user["role"] != "Inventory Employee":
            raise PermissionError(
                "Only inventory employees can create purchase orders."
            )

        # Verify the selected supplier
        supplier = connection.execute("""
            SELECT supplier_id, lead_time_days
            FROM suppliers
            WHERE supplier_id = ?
        """, (supplier_id,)).fetchone()

        if supplier is None:
            raise ValueError("Supplier not found.")

        total_cost = Decimal("0.00")
        validated_items = []
        seen_supplies = set()

        # Validate each requested supply
        for item in items:

            supply_id = item["supply_id"]
            quantity = item["quantity"]

            if type(quantity) is not int or quantity <= 0:
                raise ValueError(
                    "Order quantity must be a positive integer."
                )

            if supply_id in seen_supplies:
                raise ValueError("Duplicate supply in purchase order.")

            seen_supplies.add(supply_id)

            supply = connection.execute("""
                SELECT
                    supply_id,
                    name,
                    unit_price,
                    preferred_supplier_id
                FROM supplies
                WHERE supply_id = ?
            """, (supply_id,)).fetchone()

            if supply is None:
                raise ValueError("Medical supply not found.")

            # Employees can now select any valid supplier.
            # The preferred supplier remains a recommendation only.

            if supply["unit_price"] is None or supply["unit_price"] < 0:
                raise ValueError("Invalid unit price.")

            unit_price = Decimal(str(supply["unit_price"]))
            total_cost += unit_price * quantity

            validated_items.append((
                supply_id,
                quantity,
                float(unit_price)
            ))

        # Calculate expected delivery date
        expected_delivery = (
            date.today()
            + timedelta(days=supplier["lead_time_days"])
        ).isoformat()

        total_cost = total_cost.quantize(Decimal("0.01"))

        # Create the purchase order
        cursor = connection.execute("""
            INSERT INTO purchase_orders
            (
                supplier_id,
                created_by,
                expected_delivery,
                status,
                total_cost
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            supplier_id,
            created_by,
            expected_delivery,
            "Pending Approval",
            float(total_cost)
        ))

        order_id = cursor.lastrowid

        # Save the individual purchase order items
        for supply_id, quantity, unit_price in validated_items:

            connection.execute("""
                INSERT INTO purchase_order_items
                (
                    order_id,
                    supply_id,
                    quantity_ordered,
                    quantity_received,
                    unit_price
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                order_id,
                supply_id,
                quantity,
                0,
                unit_price
            ))

        # Record the action in the audit log
        connection.execute("""
            INSERT INTO audit_logs
            (user_id, action, entity_type, entity_id, details)
            VALUES (?, ?, ?, ?, ?)
        """, (
            created_by,
            "Create Purchase Order",
            "Purchase Order",
            order_id,
            f"Purchase order created. Total: ${total_cost:.2f}"
        ))

        connection.commit()

        return {
            "order_id": order_id,
            "status": "Pending Approval",
            "total_cost": float(total_cost),
            "expected_delivery": expected_delivery,
            "message": "Purchase order created successfully."
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# --------------------------------------------------
# PURCHASE ORDER HISTORY
# --------------------------------------------------

def get_purchase_orders():
    """Retrieve all purchase orders with supplier and employee details."""

    connection = get_connection()

    try:
        orders = connection.execute("""
            SELECT
                po.order_id,
                po.supplier_id,
                s.supplier_name,
                u.username AS created_by,
                po.order_date,
                po.expected_delivery,
                po.status,
                po.total_cost

            FROM purchase_orders po

            JOIN suppliers s
                ON po.supplier_id = s.supplier_id

            JOIN users u
                ON po.created_by = u.user_id

            ORDER BY po.order_id DESC
        """).fetchall()

        return [dict(order) for order in orders]

    finally:
        connection.close()


def get_purchase_order_details(order_id):
    """Retrieve a purchase order and its individual items."""

    connection = get_connection()

    try:
        order = connection.execute("""
            SELECT
                po.*,
                s.supplier_name,
                u.username AS employee_name

            FROM purchase_orders po

            JOIN suppliers s
                ON po.supplier_id = s.supplier_id

            JOIN users u
                ON po.created_by = u.user_id

            WHERE po.order_id = ?
        """, (order_id,)).fetchone()

        if order is None:
            raise ValueError("Purchase order not found.")

        items = connection.execute("""
            SELECT
                poi.item_id,
                poi.supply_id,
                s.name AS supply_name,
                s.unit,
                poi.quantity_ordered,
                poi.quantity_received,
                poi.unit_price,

                (poi.quantity_ordered -
                 poi.quantity_received) AS outstanding_quantity,

                ROUND(
                    poi.quantity_ordered * poi.unit_price, 2
                ) AS line_total

            FROM purchase_order_items poi

            JOIN supplies s
                ON poi.supply_id = s.supply_id

            WHERE poi.order_id = ?

            ORDER BY poi.item_id
        """, (order_id,)).fetchall()

        result = dict(order)
        result["items"] = [dict(item) for item in items]

        return result

    finally:
        connection.close()


# --------------------------------------------------
# MANAGER APPROVAL AND DIGITAL SIGNATURES
# --------------------------------------------------

def approve_purchase_order(order_id, manager_id):
    """Approve and digitally sign a purchase order."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        # Verify manager's role
        manager = connection.execute("""
            SELECT user_id, username, role
            FROM users
            WHERE user_id = ?
        """, (manager_id,)).fetchone()

        if manager is None:
            raise ValueError("User not found.")

        if manager["role"] != "Department Manager":
            raise PermissionError(
                "Only department managers can approve purchase orders."
            )

        # Retrieve the purchase order
        order = get_purchase_order_details(order_id)

        if order["status"] != "Pending Approval":
            raise ValueError(
                "Only pending purchase orders can be approved."
            )

        # Generate cryptographic signature
        signed_order = sign_order(order)

        # Verify signature before storing it
        if not verify_signature(
            order, signed_order["signature"]
        ):
            raise ValueError("Signature verification failed.")

        # Store approval details
        connection.execute("""
            INSERT INTO approvals
            (
                order_id,
                user_id,
                decision,
                order_hash,
                signature
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            order_id,
            manager_id,
            "Approved",
            signed_order["order_hash"],
            signed_order["signature"]
        ))

        # Update purchase order status
        connection.execute("""
            UPDATE purchase_orders
            SET status = 'Approved'
            WHERE order_id = ?
        """, (order_id,))

        # Record approval in audit logs
        connection.execute("""
            INSERT INTO audit_logs
            (
                user_id,
                action,
                entity_type,
                entity_id,
                details
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            manager_id,
            "Approve Purchase Order",
            "Purchase Order",
            order_id,
            "Purchase order digitally signed and approved."
        ))

        connection.commit()

        return {
            "order_id": order_id,
            "status": "Approved",
            "approved_by": manager["username"],
            "order_hash": signed_order["order_hash"],
            "signature_valid": True,
            "message": "Purchase order approved successfully."
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def reject_purchase_order(order_id, manager_id, reason):
    """Reject a pending purchase order."""

    if not reason.strip():
        raise ValueError("Rejection reason is required.")

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        manager = connection.execute("""
            SELECT user_id, username, role
            FROM users
            WHERE user_id = ?
        """, (manager_id,)).fetchone()

        if manager is None:
            raise ValueError("User not found.")

        if manager["role"] != "Department Manager":
            raise PermissionError(
                "Only department managers can reject purchase orders."
            )

        order = connection.execute("""
            SELECT status
            FROM purchase_orders
            WHERE order_id = ?
        """, (order_id,)).fetchone()

        if order is None:
            raise ValueError("Purchase order not found.")

        if order["status"] != "Pending Approval":
            raise ValueError(
                "Only pending purchase orders can be rejected."
            )

        # Record the rejection
        connection.execute("""
            INSERT INTO approvals
            (order_id, user_id, decision)
            VALUES (?, ?, ?)
        """, (
            order_id,
            manager_id,
            "Rejected"
        ))

        # Update order status
        connection.execute("""
            UPDATE purchase_orders
            SET status = 'Rejected'
            WHERE order_id = ?
        """, (order_id,))

        # Save the rejection reason in audit logs
        connection.execute("""
            INSERT INTO audit_logs
            (
                user_id,
                action,
                entity_type,
                entity_id,
                details
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            manager_id,
            "Reject Purchase Order",
            "Purchase Order",
            order_id,
            reason
        ))

        connection.commit()

        return {
            "order_id": order_id,
            "status": "Rejected",
            "rejected_by": manager["username"],
            "reason": reason
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def verify_purchase_order_approval(order_id):
    """Verify the stored digital signature of an approved order."""

    connection = get_connection()

    try:
        approval = connection.execute("""
            SELECT
                approval_id,
                user_id,
                signed_at,
                order_hash,
                signature
            FROM approvals
            WHERE order_id = ?
            AND decision = 'Approved'
            ORDER BY approval_id DESC
            LIMIT 1
        """, (order_id,)).fetchone()

        if approval is None:
            return {
                "order_id": order_id,
                "signature_valid": False,
                "message": "No signed approval found."
            }

        order = get_purchase_order_details(order_id)

        valid = (
            hash_purchase_order(order) == approval["order_hash"]
            and verify_signature(
                order, approval["signature"]
            )
        )

        return {
            "order_id": order_id,
            "approved_by_user_id": approval["user_id"],
            "signed_at": approval["signed_at"],
            "signature_valid": valid
        }

    finally:
        connection.close()


# --------------------------------------------------
# DELIVERY RECEIVING AND INVENTORY UPDATES
# --------------------------------------------------

def receive_delivery(
    order_id,
    receiver_id,
    supply_id,
    quantity,
    batch_number,
    expiration_date
):
    """Record a delivery and automatically update inventory."""

    # Validate delivery information
    if type(quantity) is not int or quantity <= 0:
        raise ValueError(
            "Received quantity must be a positive integer."
        )

    if not batch_number.strip():
        raise ValueError("Batch number is required.")

    try:
        expiry = date.fromisoformat(expiration_date)
    except ValueError:
        raise ValueError(
            "Expiration date must use YYYY-MM-DD format."
        )

    if expiry <= date.today():
        raise ValueError(
            "Cannot receive expired medical supplies."
        )

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        # Verify receiver's role
        receiver = connection.execute("""
            SELECT user_id, username, role
            FROM users
            WHERE user_id = ?
        """, (receiver_id,)).fetchone()

        if receiver is None:
            raise ValueError("User not found.")

        if receiver["role"] != "Inventory Receiver":
            raise PermissionError(
                "Only inventory receivers can record deliveries."
            )

        # Check purchase order status
        order = get_purchase_order_details(order_id)

        if order["status"] not in (
            "Approved",
            "Ordered",
            "Partially Received"
        ):
            raise ValueError(
                "Purchase order is not eligible for receiving."
            )

        # Verify the digital signature
        approval = verify_purchase_order_approval(order_id)

        if not approval["signature_valid"]:
            raise ValueError(
                "Purchase order signature is invalid."
            )

        # Retrieve the purchase order item
        item = connection.execute("""
            SELECT
                item_id,
                quantity_ordered,
                quantity_received
            FROM purchase_order_items
            WHERE order_id = ?
            AND supply_id = ?
        """, (order_id, supply_id)).fetchone()

        if item is None:
            raise ValueError(
                "Supply is not part of this purchase order."
            )

        outstanding = (
            item["quantity_ordered"]
            - item["quantity_received"]
        )

        if quantity > outstanding:
            raise ValueError(
                f"Cannot receive more than "
                f"{outstanding} outstanding units."
            )

        # Check if the batch already exists
        batch = connection.execute("""
            SELECT batch_id, expiration_date
            FROM batches
            WHERE supply_id = ?
            AND batch_number = ?
        """, (supply_id, batch_number)).fetchone()

        if batch is None:

            # Create a new inventory batch
            cursor = connection.execute("""
                INSERT INTO batches
                (
                    supply_id,
                    batch_number,
                    quantity,
                    expiration_date
                )
                VALUES (?, ?, ?, ?)
            """, (
                supply_id,
                batch_number,
                quantity,
                expiry.isoformat()
            ))

            batch_id = cursor.lastrowid

        else:

            if batch["expiration_date"] != expiry.isoformat():
                raise ValueError(
                    "Expiration date does not match existing batch."
                )

            batch_id = batch["batch_id"]

            # Increase existing batch quantity
            connection.execute("""
                UPDATE batches
                SET quantity = quantity + ?
                WHERE batch_id = ?
            """, (quantity, batch_id))

        # Record the incoming inventory transaction
        connection.execute("""
            INSERT INTO transactions
            (
                supply_id,
                batch_id,
                transaction_type,
                quantity,
                notes,
                user_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            supply_id,
            batch_id,
            "Received",
            quantity,
            f"Delivery for Purchase Order #{order_id}",
            receiver_id
        ))

        # Update purchase order item quantity
        connection.execute("""
            UPDATE purchase_order_items
            SET quantity_received = quantity_received + ?
            WHERE item_id = ?
        """, (
            quantity,
            item["item_id"]
        ))

        # Check whether the entire order is complete
        remaining = connection.execute("""
            SELECT COALESCE(SUM(
                quantity_ordered - quantity_received
            ), 0) AS outstanding
            FROM purchase_order_items
            WHERE order_id = ?
        """, (order_id,)).fetchone()["outstanding"]

        if remaining == 0:
            new_status = "Received"
        else:
            new_status = "Partially Received"

        # Update purchase order status
        connection.execute("""
            UPDATE purchase_orders
            SET status = ?
            WHERE order_id = ?
        """, (
            new_status,
            order_id
        ))

        # Record action in audit logs
        connection.execute("""
            INSERT INTO audit_logs
            (
                user_id,
                action,
                entity_type,
                entity_id,
                details
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            receiver_id,
            "Receive Delivery",
            "Purchase Order",
            order_id,
            f"Received {quantity} of supply {supply_id}. "
            f"Batch: {batch_number}"
        ))

        connection.commit()

        return {
            "order_id": order_id,
            "supply_id": supply_id,
            "batch_id": batch_id,
            "batch_number": batch_number,
            "quantity_received": quantity,
            "item_outstanding": outstanding - quantity,
            "status": new_status,
            "received_by": receiver["username"],
            "message": "Delivery recorded successfully."
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# --------------------------------------------------
# BASIC TESTING
# --------------------------------------------------

if __name__ == "__main__":

    print("\nHOSPITAL SUPPLIERS")
    print("------------------")

    for supplier in get_suppliers():
        print(
            f'{supplier["supplier_id"]} | '
            f'{supplier["supplier_name"]} | '
            f'Lead time: {supplier["lead_time_days"]} days'
        )

    print("\nSUPPLIER LEAD TIME")
    print("------------------")
    print(get_supplier_lead_time(2))

    print("\nRESTOCKING RECOMMENDATIONS")
    print("--------------------------")

    for item in get_restocking_recommendations():
        print(
            f'{item["supply_name"]} | '
            f'Current stock: {item["current_stock"]} | '
            f'Suggested order: {item["suggested_quantity"]} '
            f'{item["unit"]} | '
            f'Supplier: {item["supplier_name"]} | '
            f'Estimated cost: ${item["estimated_cost"]:.2f}'
        )

    print("\nCREATE PURCHASE ORDER")
    print("---------------------")

    if not get_purchase_orders():

        order = create_purchase_order(
            supplier_id=2,
            created_by=1,
            items=[
                {"supply_id": 5, "quantity": 110},
                {"supply_id": 3, "quantity": 225}
            ]
        )

        print(order)

    else:
        print("Purchase orders already exist. Skipping demo creation.")

    print("\nALL PURCHASE ORDERS")
    print("-------------------")

    for order in get_purchase_orders():
        print(order)

    print("\nPURCHASE ORDER DETAILS")
    print("----------------------")

    orders = get_purchase_orders()

    if orders:
        print(get_purchase_order_details(
            orders[0]["order_id"]
        ))

    print("\nTEST UNAUTHORIZED APPROVAL")
    print("--------------------------")

    try:
        print(approve_purchase_order(1, 1))
    except PermissionError as error:
        print("Access denied:", error)

    print("\nTEST MANAGER APPROVAL")
    print("---------------------")

    order = get_purchase_order_details(1)

    if order["status"] == "Pending Approval":
        print(approve_purchase_order(1, 2))
    else:
        print("Current order status:", order["status"])

    print("\nVERIFY STORED DIGITAL SIGNATURE")
    print("-------------------------------")

    print(verify_purchase_order_approval(1))

    print("\nUPDATED PURCHASE ORDER STATUS")
    print("-----------------------------")

    print(get_purchase_order_details(1)["status"])

    print("\nTEST UNAUTHORIZED RECEIVING")
    print("----------------------------")

    try:
        receive_delivery(
            order_id=1,
            receiver_id=1,
            supply_id=3,
            quantity=200,
            batch_number="IV-NEW-001",
            expiration_date="2028-12-31"
        )

    except PermissionError as error:
        print("Access denied:", error)

    print("\nTEST PARTIAL DELIVERY")
    print("---------------------")

    order = get_purchase_order_details(1)

    if order["status"] == "Approved":

        result = receive_delivery(
            order_id=1,
            receiver_id=3,
            supply_id=3,
            quantity=200,
            batch_number="IV-NEW-001",
            expiration_date="2028-12-31"
        )

        print(result)

    else:
        print("Current order status:", order["status"])

    print("\nUPDATED PURCHASE ORDER DETAILS")
    print("------------------------------")

    print(get_purchase_order_details(1))

    print("\nVERIFY SIGNATURE AFTER DELIVERY")
    print("-------------------------------")

    print(verify_purchase_order_approval(1))

    print("\nTEST EXCESSIVE DELIVERY")
    print("-----------------------")

    if get_purchase_order_details(1)["status"] == "Partially Received":

        try:
            receive_delivery(
                order_id=1,
                receiver_id=3,
                supply_id=3,
                quantity=50,
                batch_number="IV-NEW-002",
                expiration_date="2028-12-31"
            )

        except ValueError as error:
            print("Delivery rejected:", error)

    print("\nCOMPLETE REMAINING DELIVERIES")
    print("-----------------------------")

    order = get_purchase_order_details(1)

    if order["status"] == "Partially Received":

        for item in order["items"]:

            outstanding = item["outstanding_quantity"]

            if outstanding > 0:

                result = receive_delivery(
                    order_id=1,
                    receiver_id=3,
                    supply_id=item["supply_id"],
                    quantity=outstanding,
                    batch_number=f'FINAL-PO1-{item["supply_id"]}',
                    expiration_date="2028-12-31"
                )

                print(result)

    else:
        print("Current order status:", order["status"])

    print("\nFINAL PURCHASE ORDER DETAILS")
    print("----------------------------")

    print(get_purchase_order_details(1))

    print("\nFINAL SIGNATURE VERIFICATION")
    print("----------------------------")

    print(verify_purchase_order_approval(1))
