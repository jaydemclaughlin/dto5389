
import streamlit as st
import requests
import pandas as pd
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

        api_request("POST", "/logout")

        st.session_state.token = None
        st.session_state.user = None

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
# EMPLOYEE: CREATE PURCHASE ORDERS
# --------------------------------------------------

if user_role == "Inventory Employee":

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

                    st.success(
                        f'Purchase Order #{result["order_id"]} '
                        "created successfully!"
                    )

                    st.json(result)

        elif not order_options:

            st.success(
                "No additional orders are currently required."
            )

    st.subheader("📦 Purchase Orders")

    orders = api_request(
        "GET",
        "/purchase-orders"
    )

    if isinstance(orders, list):

        display_table(
            orders,
            "No purchase orders found."
        )


# --------------------------------------------------
# MANAGER: APPROVE OR REJECT ORDERS
# --------------------------------------------------

elif user_role == "Department Manager":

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

                st.json(order_details)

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

                            st.success(
                                "Purchase order approved!"
                            )

                            st.json(result)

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

                                st.success(
                                    "Purchase order rejected."
                                )

                                st.json(result)

                if st.button(
                    "🔏 Verify Digital Signature",
                    use_container_width=True
                ):

                    result = api_request(
                        "GET",
                        f"/purchase-orders/{selected_order_id}/verify"
                    )

                    if result:

                        st.write(
                            "Signature verification result:"
                        )

                        st.json(result)

        else:

            st.success(
                "There are no orders awaiting approval."
            )

        st.subheader("All Purchase Orders")

        display_table(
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

                st.json(order_details)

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

                                st.success(
                                    "Delivery recorded successfully!"
                                )

                                st.json(result)

                                st.info(
                                    "Refresh the dashboard to see "
                                    "the updated inventory."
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

        display_table(
            orders,
            "No purchase orders found."
        )


# --------------------------------------------------
# REFRESH DASHBOARD
# --------------------------------------------------

st.divider()

if st.button("🔄 Refresh Dashboard"):
    st.rerun()

st.caption(
    "MediStock | Hospital Inventory Management "
    "and Procurement System"
)
