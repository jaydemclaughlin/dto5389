
import streamlit as st
import requests
import pandas as pd
import html
from datetime import date, timedelta

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="MediStock | Hospital Inventory",
    page_icon="🏥",
    layout="wide"
)

API_URL = "http://127.0.0.1:8000"


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

if "token" not in st.session_state:
    st.session_state.token = None

if "user" not in st.session_state:
    st.session_state.user = None

if "medistock_flash_message" not in st.session_state:
    st.session_state.medistock_flash_message = None


# --------------------------------------------------
# API CONNECTION
# --------------------------------------------------

def api_request(method, endpoint, payload=None, authenticated=True):
    headers = {}

    if authenticated and st.session_state.token:
        headers["Authorization"] = (
            f"Bearer {st.session_state.token}"
        )

    try:
        response = requests.request(
            method,
            f"{API_URL}{endpoint}",
            json=payload,
            headers=headers,
            timeout=10
        )

        response.raise_for_status()

        if response.content:
            return response.json()

        return {"message": "Action completed successfully."}

    except requests.exceptions.HTTPError:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text

        st.error(f"API error ({response.status_code}): {detail}")
        return None

    except requests.exceptions.RequestException as error:
        st.error(f"Unable to connect to backend: {error}")
        return None


def get_api_data(endpoint):
    return api_request(
        "GET",
        endpoint,
        authenticated=True
    )


# --------------------------------------------------
# AUTOMATIC DASHBOARD REFRESH
# --------------------------------------------------

def refresh_after_action(message):
    """
    Refresh the entire Streamlit application after a
    successful action and display a confirmation message.
    """

    st.session_state["medistock_flash_message"] = message
    st.rerun()


def display_table(data, empty_message):
    if isinstance(data, list) and data:
        df = pd.DataFrame(data)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

    elif isinstance(data, list):
        st.info(empty_message)

    elif data is not None:
        st.json(data)

    else:
        st.warning("Data could not be retrieved.")


# --------------------------------------------------
# PURCHASE ORDER CARD
# --------------------------------------------------

def render_purchase_order_card(order, heading=None):
    """Render a purchase order as a styled HTML card."""

    if not isinstance(order, dict):
        st.info("Purchase order details are unavailable.")
        return

    def safe(value):
        if value is None or value == "":
            return "—"
        return html.escape(str(value))

    status = str(order.get("status", "Purchase Order")).strip()
    status_lower = status.lower()

    if (
        "approved" in status_lower
        or "received" in status_lower
        or "valid" in status_lower
    ):
        status_class = "success"

    elif (
        "reject" in status_lower
        or "invalid" in status_lower
    ):
        status_class = "danger"

    else:
        status_class = "pending"

    order_number = order.get("order_id", "—")
    title_text = heading or f"Purchase Order #{order_number}"

    details = []

    fields = [
        ("Supplier", order.get("supplier_name")),
        (
            "Order date",
            order.get("order_date") or order.get("created_at")
        ),
        ("Expected delivery", order.get("expected_delivery")),
        ("Approved by", order.get("approved_by")),
        (
            "Total cost",
            (
                f'${float(order["total_cost"]):,.2f}'
                if isinstance(order.get("total_cost"), (int, float))
                else order.get("total_cost")
            )
        ),
    ]

    for label, value in fields:
        if value is not None:
            details.append(
                f'<div class="medistock-detail">'
                f'<span>{safe(label)}</span>'
                f'<strong>{safe(value)}</strong>'
                f'</div>'
            )

    # Purchase order items
    item_rows = []

    for item in order.get("items", []) or []:
        if not isinstance(item, dict):
            continue

        item_name = (
            item.get("supply_name")
            or item.get("name")
            or "Supply"
        )

        quantity = item.get(
            "quantity",
            item.get("ordered_quantity", "—")
        )

        unit = item.get("unit", "")
        outstanding = item.get("outstanding_quantity")

        quantity_text = f"{quantity} {unit}".strip()

        if outstanding is not None:
            quantity_text += f" ({outstanding} outstanding)"

        item_rows.append(
            "<tr>"
            f"<td>{safe(item_name)}</td>"
            f"<td>{safe(quantity_text)}</td>"
            "</tr>"
        )

    items_html = ""

    if item_rows:
        items_html = (
            '<div class="medistock-section-label">ORDER ITEMS</div>'
            '<table class="medistock-items">'
            '<thead><tr>'
            '<th>Supply</th>'
            '<th>Quantity</th>'
            '</tr></thead><tbody>'
            + "".join(item_rows)
            + "</tbody></table>"
        )

    # Success or action message
    message_html = ""

    if order.get("message"):
        message_html = (
            f'<p class="medistock-message">'
            f'{safe(order["message"])}'
            f'</p>'
        )

    # Digital approval hash
    hash_html = ""

    if order.get("order_hash"):
        hash_html = (
            '<div class="medistock-hash">'
            '<span>Digital approval hash</span>'
            f'<code>{safe(order["order_hash"])}</code>'
            '</div>'
        )

    # Digital signature verification
    signature_html = ""

    if "signature_valid" in order:
        signature_text = (
            "Valid"
            if order["signature_valid"]
            else "Not valid"
        )

        signature_html = (
            '<div class="medistock-detail">'
            '<span>Digital signature</span>'
            f'<strong>{safe(signature_text)}</strong>'
            '</div>'
        )

    html_card = f"""
    <style>
      .medistock-po {{
        border: 1px solid #d9e2ec;
        border-radius: 12px;
        padding: 20px;
        margin: 10px 0 18px 0;
        background: var(--secondary-background-color);
      }}

      .medistock-po-top {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
        flex-wrap: wrap;
        margin-bottom: 10px;
      }}

      .medistock-po-brand {{
        color: var(--text-color);
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 1.2px;
      }}

      .medistock-po-title {{
        color: var(--text-color);
        font-size: 21px;
        font-weight: 700;
        margin: 4px 0 16px 0;
      }}

      .medistock-status {{
        border-radius: 20px;
        padding: 5px 11px;
        font-size: 12px;
        font-weight: 700;
        display: inline-block;
      }}

      .medistock-status.success {{
        background: #dcfce7;
        color: #166534;
      }}

      .medistock-status.pending {{
        background: #fef3c7;
        color: #92400e;
      }}

      .medistock-status.danger {{
        background: #fee2e2;
        color: #991b1b;
      }}

      .medistock-details {{
        display: grid;
        grid-template-columns: repeat(
            auto-fit,
            minmax(150px, 1fr)
        );
        gap: 12px;
        border-top: 1px solid #d9e2ec;
        border-bottom: 1px solid #d9e2ec;
        padding: 14px 0;
        margin-bottom: 14px;
      }}

      .medistock-detail {{
        display: flex;
        flex-direction: column;
        gap: 4px;
      }}

      .medistock-detail span,
      .medistock-section-label,
      .medistock-hash span {{
        color: var(--text-color);
        opacity: .68;
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: .6px;
      }}

      .medistock-detail strong {{
        color: var(--text-color);
        font-size: 14px;
      }}

      .medistock-items {{
        width: 100%;
        border-collapse: collapse;
        margin-top: 8px;
      }}

      .medistock-items th,
      .medistock-items td {{
        text-align: left;
        padding: 9px;
        border-bottom: 1px solid #d9e2ec;
        color: var(--text-color);
        font-size: 13px;
      }}

      .medistock-items th {{
        font-size: 11px;
        text-transform: uppercase;
        opacity: .7;
      }}

      .medistock-message {{
        color: var(--text-color);
        font-size: 13px;
        margin: 12px 0 0;
      }}

      .medistock-hash {{
        display: flex;
        flex-direction: column;
        gap: 5px;
        margin-top: 14px;
      }}

      .medistock-hash code {{
        font-size: 11px;
        overflow-wrap: anywhere;
        color: var(--text-color);
      }}
    </style>

    <div class="medistock-po">

      <div class="medistock-po-top">
        <span class="medistock-po-brand">
          MEDISTOCK · HOSPITAL PROCUREMENT
        </span>

        <span class="medistock-status {status_class}">
          {safe(status)}
        </span>
      </div>

      <div class="medistock-po-title">
        {safe(title_text)}
      </div>

      <div class="medistock-details">
        {''.join(details)}
        {signature_html}
      </div>

      {items_html}
      {message_html}
      {hash_html}

    </div>
    """

    st.html(html_card)


def display_purchase_orders(
    orders,
    empty_message="No purchase orders found."
):
    """Display purchase order history as individual styled cards."""

    if isinstance(orders, list) and orders:
        for order in orders:
            render_purchase_order_card(order)

    elif isinstance(orders, list):
        st.info(empty_message)

    else:
        st.warning(
            "Purchase order information could not be retrieved."
        )


# --------------------------------------------------
# LOGIN / LOGOUT
# --------------------------------------------------

st.sidebar.title("🔐 MediStock Login")

if st.session_state.user is None:

    with st.sidebar.form("login_form"):
        username = st.text_input("Username")

        password = st.text_input(
            "Password",
            type="password"
        )

        login_clicked = st.form_submit_button(
            "Log In",
            use_container_width=True
        )

    if login_clicked:
        result = api_request(
            "POST",
            "/login",
            {
                "username": username,
                "password": password
            },
            authenticated=False
        )

        if result and result.get("access_token"):
            st.session_state.token = result["access_token"]
            st.session_state.user = result["user"]

            st.session_state["medistock_flash_message"] = (
                "Successfully logged in to MediStock."
            )

            st.rerun()

else:

    st.sidebar.success(
        f"Logged in as: {st.session_state.user['username']}"
    )

    st.sidebar.write(
        f"Role: {st.session_state.user['role']}"
    )

    if st.sidebar.button(
        "Log Out",
        use_container_width=True
    ):
        result = api_request("POST", "/logout")

        if result is not None:
            st.session_state.token = None
            st.session_state.user = None

            st.session_state["medistock_flash_message"] = (
                "You have successfully logged out."
            )

            st.rerun()


# --------------------------------------------------
# LOGIN GATE
# --------------------------------------------------

if st.session_state.user is None:

    st.title("🏥 MediStock")

    st.subheader(
        "Smart Hospital Inventory Management System"
    )

    st.write(
        "Welcome to MediStock, the hospital inventory "
        "management and procurement system."
    )

    st.divider()

    st.header("🔒 Secure Hospital Access")

    st.info(
        "Please log in using your authorized hospital "
        "account to access the system."
    )

    st.warning(
        "Login required to view hospital inventory, "
        "stock levels, expiration alerts and forecasts."
    )

    st.subheader("Available System Features")

    col1, col2 = st.columns(2)

    with col1:
        st.write("📦 Inventory Management")
        st.write("⚠️ Low-Stock Alerts")
        st.write("📅 Expiration Monitoring")

    with col2:
        st.write("📊 Demand Forecasting")
        st.write("🛒 Procurement Management")
        st.write("✍️ Digital Purchase Approvals")

    st.divider()

    st.caption(
        "MediStock | Authorized Hospital Personnel Only"
    )

    st.stop()


# --------------------------------------------------
# AUTHENTICATED DASHBOARD HEADER
# --------------------------------------------------

st.title("🏥 MediStock")

st.subheader(
    "Smart Hospital Inventory Management System"
)

st.write(
    "Monitor medical supplies, stock levels, "
    "expiration dates and demand forecasts."
)

st.success(
    f"Welcome, {st.session_state.user['username']}!"
)

if st.session_state.get("medistock_flash_message"):
    st.success(
        st.session_state.pop("medistock_flash_message")
    )

st.divider()


# --------------------------------------------------
# LOAD INVENTORY DATA
# --------------------------------------------------

inventory = get_api_data("/inventory")

low_stock = get_api_data("/inventory/low-stock")

expiration_alerts = get_api_data(
    "/inventory/expiration-alerts"
)

forecast = get_api_data("/inventory/forecast")


# --------------------------------------------------
# INVENTORY OVERVIEW
# --------------------------------------------------

st.header("Inventory Overview")

if isinstance(inventory, list) and isinstance(low_stock, list):

    total_supply_types = len(inventory)

    total_stock = sum(
        item.get("current_stock", 0)
        for item in inventory
    )

    expiration_count = (
        len(expiration_alerts)
        if isinstance(expiration_alerts, list)
        else 0
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Supply Types",
        total_supply_types
    )

    col2.metric(
        "Total Units in Stock",
        f"{total_stock:,}"
    )

    col3.metric(
        "Low-Stock Items",
        len(low_stock)
    )

    col4.metric(
        "Expiration Alerts",
        expiration_count
    )

else:
    st.warning(
        "Inventory overview is unavailable."
    )

st.divider()


# --------------------------------------------------
# CURRENT INVENTORY
# --------------------------------------------------

st.header("📦 Current Inventory")

display_table(
    inventory,
    "No inventory records are currently available."
)

st.divider()


# --------------------------------------------------
# LOW-STOCK ALERTS
# --------------------------------------------------

st.header("⚠️ Low-Stock Alerts")

if isinstance(low_stock, list) and low_stock:
    st.warning(
        f"{len(low_stock)} supply type(s) require attention."
    )

display_table(
    low_stock,
    "No low-stock items found."
)

st.divider()


# --------------------------------------------------
# EXPIRATION MONITORING
# --------------------------------------------------

st.header("📅 Expiration Monitoring")

display_table(
    expiration_alerts,
    "No expiration alerts available."
)

st.divider()


# --------------------------------------------------
# DEMAND FORECAST
# --------------------------------------------------

st.header(
    "📊 Demand Forecast & Restocking Recommendations"
)

if isinstance(forecast, list) and forecast:

    st.write(
        "Estimated monthly demand and suggested "
        "replenishment quantities based on historical "
        "usage and current stock."
    )

    for item in forecast:

        st.divider()

        col1, col2 = st.columns([3, 1])

        with col1:
            st.subheader(item["supply_name"])

        with col2:
            if item["reorder_needed"]:
                st.error("Reorder required")
            else:
                st.success("Stock sufficient")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Current Stock",
            f'{item["current_stock"]} {item["unit"]}'
        )

        col2.metric(
            "Monthly Demand",
            f'{item["estimated_monthly_demand"]} {item["unit"]}'
        )

        col3.metric(
            "Suggested Order",
            f'{item["suggested_order_quantity"]} {item["unit"]}'
        )

        if item.get("demand_source"):
            st.caption(
                f'Demand calculation: {item["demand_source"]}'
            )

else:
    st.info("No demand forecast data available.")


# --------------------------------------------------
# PROCUREMENT SECTION
# --------------------------------------------------

st.divider()

st.title("🛒 Procurement & Ordering")

user_role = st.session_state.user["role"]

st.write(
    f"Logged in as {st.session_state.user['username']} "
    f"({user_role})"
)


# --------------------------------------------------
# EMPLOYEE: EXPIRED INVENTORY AND DISPOSAL
# --------------------------------------------------

if user_role == "Inventory Employee":

    st.header("🗑️ Expired Inventory & Disposal")

    st.write(
        "Review expired hospital supplies and record their "
        "disposal to maintain accurate inventory and safety records."
    )

    expired_inventory = api_request(
        "GET",
        "/inventory/expired"
    )

    if isinstance(expired_inventory, list) and expired_inventory:

        st.warning(
            f"{len(expired_inventory)} expired batch(es) "
            "require review."
        )

        st.subheader("Expired Batches")

        display_table(
            expired_inventory,
            "No expired batches found."
        )

        st.divider()

        st.subheader("Record Supply Disposal")

        st.write(
            "Select an expired batch and record how many units "
            "have been physically disposed of."
        )

        def expired_batch_label(batch):
            supply_name = batch.get(
                "supply_name",
                "Unknown Supply"
            )

            batch_number = batch.get(
                "batch_number",
                "Unknown Batch"
            )

            remaining = batch.get(
                "remaining_quantity",
                0
            )

            unit = batch.get("unit", "units")

            expiration = batch.get(
                "expiration_date",
                "Unknown date"
            )

            return (
                f"{supply_name} | Batch: {batch_number} | "
                f"{remaining} {unit} remaining | "
                f"Expired: {expiration}"
            )

        # Only batches with remaining quantity can be disposed.
        disposable_batches = [
            batch for batch in expired_inventory
            if int(batch.get("remaining_quantity", 0) or 0) > 0
        ]

        if disposable_batches:

            with st.form("record_disposal_form"):

                selected_batch = st.selectbox(
                    "Select expired batch",
                    disposable_batches,
                    format_func=expired_batch_label
                )

                remaining_quantity = int(
                    selected_batch.get("remaining_quantity", 0)
                )

                unit = selected_batch.get("unit", "units")

                disposal_quantity = st.number_input(
                    f"Quantity to dispose ({unit})",
                    min_value=1,
                    max_value=remaining_quantity,
                    value=remaining_quantity,
                    step=1
                )

                disposal_reason = st.selectbox(
                    "Reason for disposal",
                    [
                        "Expired",
                        "Damaged",
                        "Contaminated",
                        "Recalled",
                        "Other"
                    ]
                )

                disposal_notes = st.text_area(
                    "Additional notes (optional)",
                    placeholder=(
                        "Enter any additional information "
                        "about the disposal."
                    )
                )

                disposal_submitted = st.form_submit_button(
                    "🗑️ Record Disposal",
                    use_container_width=True
                )

            if disposal_submitted:

                disposal_payload = {
                    "batch_id": selected_batch["batch_id"],
                    "quantity": int(disposal_quantity),
                    "reason": disposal_reason,
                    "notes": disposal_notes.strip() or None
                }

                result = api_request(
                    "POST",
                    "/inventory/disposals",
                    disposal_payload
                )

                if result:
                    refresh_after_action(
                        "Disposal recorded successfully. "
                        "The disposal history and inventory have been refreshed."
                    )

        else:

            st.info(
                "There are no remaining quantities available "
                "to dispose of in the listed expired batches."
            )

    elif isinstance(expired_inventory, list):

        st.success(
            "No expired inventory currently requires disposal."
        )

    else:

        st.warning(
            "Expired inventory could not be retrieved."
        )

    st.divider()

    # --------------------------------------------------
    # EMPLOYEE: CREATE PURCHASE ORDERS
    # --------------------------------------------------

    st.header("📋 Restocking Recommendations")

    recommendations = api_request(
        "GET",
        "/restocking-recommendations"
    )

    suppliers = api_request(
        "GET",
        "/suppliers"
    )

    if isinstance(recommendations, list):

        display_table(
            recommendations,
            "No restocking recommendations available."
        )

        order_options = [
            item for item in recommendations
            if item.get("suggested_quantity", 0) > 0
        ]

        if order_options and isinstance(suppliers, list):

            st.subheader("Create a Purchase Order")

            supplier_lookup = {
                supplier["supplier_id"]: supplier["supplier_name"]
                for supplier in suppliers
            }

            with st.form("create_order_form"):

                selected_item = st.selectbox(
                    "Select supply",
                    order_options,
                    format_func=lambda item: (
                        f'{item["supply_name"]} '
                        f'({item["suggested_quantity"]} '
                        f'{item["unit"]} recommended)'
                    )
                )

                preferred_supplier_id = (
                    selected_item["preferred_supplier_id"]
                )

                st.write(
                    "Preferred supplier: "
                    + supplier_lookup.get(
                        preferred_supplier_id,
                        "Unknown supplier"
                    )
                )

                quantity = st.number_input(
                    "Order quantity",
                    min_value=1,
                    value=max(
                        1,
                        selected_item["suggested_quantity"]
                    ),
                    step=1
                )

                submitted = st.form_submit_button(
                    "Submit Purchase Order"
                )

            if submitted:

                result = api_request(
                    "POST",
                    "/purchase-orders",
                    {
                        "supplier_id": preferred_supplier_id,
                        "items": [
                            {
                                "supply_id": selected_item["supply_id"],
                                "quantity": int(quantity)
                            }
                        ]
                    }
                )

                if result:
                    refresh_after_action(
                        f'Purchase Order #{result["order_id"]} '
                        "created successfully! Dashboard refreshed."
                    )

        elif not order_options:

            st.success(
                "No additional orders are currently required."
            )

    # --------------------------------------------------
    # MANUAL PURCHASE ORDER FOR ANY INVENTORY ITEM
    # --------------------------------------------------

    st.subheader("🛒 Create a Manual Purchase Order")

    all_inventory = api_request(
        "GET",
        "/inventory"
    )

    if isinstance(all_inventory, list) and all_inventory:

        if isinstance(suppliers, list) and suppliers:

            def get_supply_name(item):
                return (
                    item.get("supply_name")
                    or item.get("name")
                    or item.get("item_name")
                    or item.get("supply")
                    or "Unknown Supply"
                )

            def get_supply_id(item):
                return (
                    item.get("supply_id")
                    or item.get("id")
                )

            def get_supply_unit(item):
                return item.get("unit") or "units"

            with st.form("manual_create_order_form"):

                selected_supply = st.selectbox(
                    "Select any hospital supply",
                    all_inventory,
                    format_func=lambda item: get_supply_name(item)
                )

                selected_supplier = st.selectbox(
                    "Select supplier",
                    suppliers,
                    format_func=lambda supplier: (
                        supplier["supplier_name"]
                    )
                )

                default_quantity = 1

                if selected_supply.get("suggested_quantity"):
                    default_quantity = max(
                        1,
                        int(selected_supply["suggested_quantity"])
                    )

                quantity = st.number_input(
                    f"Order quantity ({get_supply_unit(selected_supply)})",
                    min_value=1,
                    value=default_quantity,
                    step=1
                )

                manual_submitted = st.form_submit_button(
                    "Create Purchase Order"
                )

            if manual_submitted:

                selected_supply_id = get_supply_id(
                    selected_supply
                )

                if selected_supply_id is None:

                    st.error(
                        "Could not identify the selected supply."
                    )

                else:

                    payload = {
                        "supplier_id": selected_supplier["supplier_id"],
                        "items": [
                            {
                                "supply_id": selected_supply_id,
                                "quantity": int(quantity)
                            }
                        ]
                    }

                    result = api_request(
                        "POST",
                        "/purchase-orders",
                        payload
                    )

                    if result:
                        refresh_after_action(
                            f'Purchase Order #{result["order_id"]} '
                            "created successfully! Dashboard refreshed."
                        )

        else:

            st.warning(
                "Supplier information is unavailable."
            )

    else:

        st.info(
            "Inventory information is unavailable for manual ordering."
        )

    # --------------------------------------------------
    # EMPLOYEE PURCHASE ORDER HISTORY
    # --------------------------------------------------

    st.subheader("📦 Purchase Orders")

    orders = api_request(
        "GET",
        "/purchase-orders"
    )

    if isinstance(orders, list):
        display_purchase_orders(
            orders,
            "No purchase orders found."
        )


# --------------------------------------------------
# MANAGER: INVENTORY PLANNING, DISPOSAL HISTORY
# AND ORDER APPROVALS
# --------------------------------------------------

elif user_role == "Department Manager":

    # --------------------------------------------------
    # INVENTORY PLANNING & DEMAND MANAGEMENT
    # --------------------------------------------------

    st.header("📊 Inventory Planning & Demand Management")

    st.write(
        "Department managers can update estimated monthly demand, "
        "reorder points and target stock levels as hospital needs change. "
        "These settings influence demand forecasts and restocking recommendations."
    )

    planning = api_request(
        "GET",
        "/management/inventory-planning"
    )

    if isinstance(planning, list) and planning:

        st.subheader("Current Inventory Planning")

        planning_display = []

        for item in planning:
            planning_display.append({
                "Supply": item.get("supply_name"),
                "Current Stock": item.get("current_stock"),
                "Estimated Monthly Demand": item.get(
                    "estimated_monthly_demand"
                ),
                "Demand Source": item.get("demand_source"),
                "Reorder Point": item.get("reorder_point"),
                "Target Stock": item.get("target_stock")
            })

        st.dataframe(
            pd.DataFrame(planning_display),
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        st.subheader("Update Supply Planning")

        selected_supply = st.selectbox(
            "Select a supply to update",
            planning,
            format_func=lambda item: item["supply_name"]
        )

        with st.form("update_inventory_planning_form"):

            st.write(
                f'**Updating: {selected_supply["supply_name"]}**'
            )

            st.caption(
                "These are planning estimates, not actual stock counts. "
                "Actual stock changes when supplies are used or deliveries "
                "are received."
            )

            estimated_demand = st.number_input(
                "Estimated monthly demand",
                min_value=0.0,
                value=float(
                    selected_supply.get(
                        "estimated_monthly_demand",
                        0
                    ) or 0
                ),
                step=1.0,
                help=(
                    "Expected quantity of this supply used each month."
                )
            )

            reorder_point = st.number_input(
                "Reorder point",
                min_value=0,
                value=int(
                    selected_supply.get("reorder_point", 0) or 0
                ),
                step=1,
                help=(
                    "When stock reaches this level, the system "
                    "flags the supply for replenishment."
                )
            )

            target_stock = st.number_input(
                "Target stock level",
                min_value=0,
                value=int(
                    selected_supply.get("target_stock", 0) or 0
                ),
                step=1,
                help=(
                    "The desired stock level after replenishment."
                )
            )

            save_planning = st.form_submit_button(
                "💾 Save Planning Changes",
                use_container_width=True
            )

        if save_planning:

            if target_stock < reorder_point:

                st.error(
                    "Target stock must be greater than or equal "
                    "to the reorder point."
                )

            else:

                result = api_request(
                    "PATCH",
                    (
                        "/management/inventory-planning/"
                        f'{selected_supply["supply_id"]}'
                    ),
                    {
                        "estimated_monthly_demand": float(
                            estimated_demand
                        ),
                        "reorder_point": int(reorder_point),
                        "target_stock": int(target_stock)
                    }
                )

                if result:
                    refresh_after_action(
                        "Inventory planning updated successfully. "
                        "Forecasts and restocking recommendations refreshed."
                    )

    elif planning == []:

        st.info(
            "There are no supplies available to configure."
        )

    st.caption(
        "Planning changes are restricted to Department Managers "
        "and recorded in the system audit log."
    )

    st.divider()

    # --------------------------------------------------
    # MANAGER: DISPOSAL HISTORY
    # --------------------------------------------------

    st.header("🗑️ Expired Inventory Disposal History")

    st.write(
        "Review expired supplies that have been removed from "
        "hospital inventory. This provides management with an "
        "auditable record of disposal activity."
    )

    disposal_history = api_request(
        "GET",
        "/management/disposal-history"
    )

    if isinstance(disposal_history, list) and disposal_history:

        total_disposed = sum(
            int(item.get("quantity", 0) or 0)
            for item in disposal_history
        )

        col1, col2 = st.columns(2)

        col1.metric(
            "Disposal Records",
            len(disposal_history)
        )

        col2.metric(
            "Total Quantity Disposed",
            f"{total_disposed:,}"
        )

        st.subheader("Disposal Records")

        display_table(
            disposal_history,
            "No disposal records found."
        )

    elif isinstance(disposal_history, list):

        st.success(
            "No supply disposal records have been recorded yet."
        )

    else:

        st.warning(
            "Disposal history could not be retrieved."
        )

    st.divider()

    # --------------------------------------------------
    # PURCHASE ORDER APPROVALS
    # --------------------------------------------------

    st.header("📝 Purchase Order Approval")

    orders = api_request(
        "GET",
        "/purchase-orders"
    )

    if isinstance(orders, list):

        pending_orders = [
            order for order in orders
            if order.get("status") == "Pending Approval"
        ]

        if pending_orders:

            order_ids = [
                order["order_id"]
                for order in pending_orders
            ]

            selected_order_id = st.selectbox(
                "Select pending purchase order",
                order_ids
            )

            order_details = api_request(
                "GET",
                f"/purchase-orders/{selected_order_id}"
            )

            if order_details:

                render_purchase_order_card(order_details)

                col1, col2 = st.columns(2)

                with col1:

                    if st.button(
                        "✅ Approve Order",
                        use_container_width=True
                    ):

                        result = api_request(
                            "POST",
                            f"/purchase-orders/{selected_order_id}/approve"
                        )

                        if result:
                            refresh_after_action(
                                "Purchase order approved successfully! "
                                "Dashboard refreshed."
                            )

                with col2:

                    with st.form("reject_order_form"):

                        reason = st.text_input(
                            "Reason for rejection"
                        )

                        reject_clicked = st.form_submit_button(
                            "Reject Order"
                        )

                    if reject_clicked:

                        if not reason.strip():

                            st.warning(
                                "Please enter a rejection reason."
                            )

                        else:

                            result = api_request(
                                "POST",
                                f"/purchase-orders/{selected_order_id}/reject",
                                {"reason": reason}
                            )

                            if result:
                                refresh_after_action(
                                    "Purchase order rejected successfully. "
                                    "Dashboard refreshed."
                                )

                if st.button(
                    "🔏 Verify Digital Signature",
                    use_container_width=True
                ):

                    result = api_request(
                        "GET",
                        f"/purchase-orders/{selected_order_id}/verify"
                    )

                    if result:
                        render_purchase_order_card(
                            result,
                            heading=(
                                "Digital Signature Verification "
                                f"· Order #{selected_order_id}"
                            )
                        )

        else:

            st.success(
                "There are no orders awaiting approval."
            )

        st.subheader("All Purchase Orders")

        display_purchase_orders(
            orders,
            "No purchase orders found."
        )


# --------------------------------------------------
# RECEIVER: RECORD DELIVERIES
# --------------------------------------------------

elif user_role == "Inventory Receiver":

    st.header("🚚 Receive Hospital Supplies")

    orders = api_request(
        "GET",
        "/purchase-orders"
    )

    if isinstance(orders, list):

        approved_orders = [
            order for order in orders
            if order.get("status") == "Approved"
        ]

        if approved_orders:

            order_ids = [
                order["order_id"]
                for order in approved_orders
            ]

            selected_order_id = st.selectbox(
                "Select approved purchase order",
                order_ids
            )

            order_details = api_request(
                "GET",
                f"/purchase-orders/{selected_order_id}"
            )

            if order_details:

                render_purchase_order_card(order_details)

                outstanding_items = [
                    item for item in order_details.get("items", [])
                    if item.get("outstanding_quantity", 0) > 0
                ]

                if outstanding_items:

                    selected_item = st.selectbox(
                        "Select delivered supply",
                        outstanding_items,
                        format_func=lambda item: (
                            f'{item["supply_name"]} '
                            f'({item["outstanding_quantity"]} '
                            f'{item["unit"]} outstanding)'
                        )
                    )

                    with st.form("receive_delivery_form"):

                        quantity = st.number_input(
                            "Quantity received",
                            min_value=1,
                            max_value=int(
                                selected_item["outstanding_quantity"]
                            ),
                            value=int(
                                selected_item["outstanding_quantity"]
                            ),
                            step=1
                        )

                        batch_number = st.text_input(
                            "Batch number"
                        )

                        expiration_date = st.date_input(
                            "Expiration date",
                            value=date.today() + timedelta(days=365),
                            min_value=date.today()
                        )

                        receive_clicked = st.form_submit_button(
                            "Record Delivery"
                        )

                    if receive_clicked:

                        if not batch_number.strip():

                            st.warning(
                                "Please enter a batch number."
                            )

                        else:

                            result = api_request(
                                "POST",
                                f"/purchase-orders/{selected_order_id}/receive",
                                {
                                    "supply_id": selected_item["supply_id"],
                                    "quantity": int(quantity),
                                    "batch_number": batch_number,
                                    "expiration_date": (
                                        expiration_date.isoformat()
                                    )
                                }
                            )

                            if result:
                                refresh_after_action(
                                    "Delivery recorded successfully. "
                                    "Inventory, expiration alerts and "
                                    "purchase order details have been refreshed."
                                )

                else:

                    st.success(
                        "All items in this purchase order "
                        "have been received."
                    )

        else:

            st.info(
                "There are no approved orders awaiting delivery."
            )

        st.subheader("All Purchase Orders")

        display_purchase_orders(
            orders,
            "No purchase orders found."
        )


# --------------------------------------------------
# MANUAL DASHBOARD REFRESH
# --------------------------------------------------

st.divider()

if st.button("🔄 Refresh Dashboard"):

    refresh_after_action(
        "Dashboard refreshed successfully."
    )

st.caption(
    "MediStock | Hospital Inventory Management "
    "and Procurement System"
)
