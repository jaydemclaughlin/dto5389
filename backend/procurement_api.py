
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from authentication import (
    login_user,
    logout_user,
    get_current_user
)

from procurement import (
    get_suppliers,
    get_restocking_recommendations,
    add_supplier,
    update_supplier_contact,
    get_supplier_lead_time,
    assign_preferred_supplier,
    create_purchase_order,
    get_purchase_orders,
    get_purchase_order_details,
    approve_purchase_order,
    reject_purchase_order,
    verify_purchase_order_approval,
    receive_delivery
)

from forecasting import (
    get_inventory_planning,
    update_inventory_planning
)

from disposal import (
    initialize_disposal_table,
    get_expired_inventory,
    record_disposal,
    get_disposal_history
)

router = APIRouter(tags=["Procurement"])

security = HTTPBearer(auto_error=False)

# Ensure the disposal table exists.
initialize_disposal_table()


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str


class SupplierCreateRequest(BaseModel):
    supplier_name: str = Field(min_length=1)
    contact_email: str
    phone: str
    lead_time_days: int = Field(default=5, ge=0)


class SupplierUpdateRequest(BaseModel):
    contact_email: str
    phone: str


class PreferredSupplierRequest(BaseModel):
    supplier_id: int = Field(gt=0)


class PurchaseOrderItemRequest(BaseModel):
    supply_id: int = Field(gt=0)
    quantity: int = Field(gt=0, strict=True)


class PurchaseOrderCreateRequest(BaseModel):
    supplier_id: int = Field(gt=0)
    items: list[PurchaseOrderItemRequest] = Field(min_length=1)


class RejectOrderRequest(BaseModel):
    reason: str = Field(min_length=1)


class DeliveryReceiveRequest(BaseModel):
    supply_id: int = Field(gt=0)
    quantity: int = Field(gt=0, strict=True)
    batch_number: str = Field(min_length=1)
    expiration_date: str = Field(
        pattern=r"^\d{4}-\d{2}-\d{2}$"
    )


class InventoryPlanningUpdateRequest(BaseModel):
    estimated_monthly_demand: float = Field(ge=0)
    reorder_point: int = Field(ge=0, strict=True)
    target_stock: int = Field(ge=0, strict=True)


class InventoryDisposalRequest(BaseModel):
    batch_id: int = Field(gt=0)
    quantity: int = Field(gt=0, strict=True)
    reason: str = Field(min_length=1)
    notes: str | None = None


# --------------------------------------------------
# AUTHENTICATION AND ROLE PERMISSIONS
# --------------------------------------------------

def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = get_current_user(credentials.credentials)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return user


def require_api_role(*allowed_roles):
    def check_role(
        user: dict = Depends(get_authenticated_user)
    ):
        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="You do not have permission."
            )

        return user

    return check_role


# --------------------------------------------------
# LOGIN AND LOGOUT
# --------------------------------------------------

@router.post("/login")
def login(request: LoginRequest):
    try:
        return login_user(
            request.username,
            request.password
        )

    except ValueError as error:
        raise HTTPException(
            status_code=401,
            detail=str(error),
            headers={"WWW-Authenticate": "Bearer"}
        )


@router.get("/me")
def current_user(
    user: dict = Depends(get_authenticated_user)
):
    return user


@router.post("/logout")
def logout(
    user: dict = Depends(get_authenticated_user),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    return logout_user(credentials.credentials)


# --------------------------------------------------
# SUPPLIERS
# --------------------------------------------------

@router.get("/suppliers")
def suppliers(
    user: dict = Depends(get_authenticated_user)
):
    return get_suppliers()


@router.post("/suppliers", status_code=201)
def create_supplier(
    request: SupplierCreateRequest,
    user: dict = Depends(
        require_api_role("Inventory Employee")
    )
):
    try:
        supplier_id = add_supplier(
            request.supplier_name,
            request.contact_email,
            request.phone,
            request.lead_time_days
        )

        return {
            "supplier_id": supplier_id,
            "message": "Supplier created successfully."
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.patch("/suppliers/{supplier_id}")
def update_supplier(
    supplier_id: int,
    request: SupplierUpdateRequest,
    user: dict = Depends(
        require_api_role("Inventory Employee")
    )
):
    try:
        return update_supplier_contact(
            supplier_id,
            request.contact_email,
            request.phone
        )

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


@router.get("/suppliers/{supplier_id}/lead-time")
def supplier_lead_time(
    supplier_id: int,
    user: dict = Depends(get_authenticated_user)
):
    try:
        return get_supplier_lead_time(supplier_id)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


@router.patch("/supplies/{supply_id}/preferred-supplier")
def set_preferred_supplier(
    supply_id: int,
    request: PreferredSupplierRequest,
    user: dict = Depends(
        require_api_role("Inventory Employee")
    )
):
    try:
        return assign_preferred_supplier(
            supply_id,
            request.supplier_id
        )

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


# --------------------------------------------------
# RESTOCKING RECOMMENDATIONS
# --------------------------------------------------

@router.get("/restocking-recommendations")
def restocking_recommendations(
    user: dict = Depends(get_authenticated_user)
):
    return get_restocking_recommendations()


# --------------------------------------------------
# MANAGER-ONLY INVENTORY PLANNING
# --------------------------------------------------

@router.get("/management/inventory-planning")
def inventory_planning(
    user: dict = Depends(
        require_api_role("Department Manager")
    )
):
    return get_inventory_planning()


@router.patch("/management/inventory-planning/{supply_id}")
def update_planning(
    supply_id: int,
    request: InventoryPlanningUpdateRequest,
    user: dict = Depends(
        require_api_role("Department Manager")
    )
):
    try:
        return update_inventory_planning(
            supply_id=supply_id,
            estimated_monthly_demand=request.estimated_monthly_demand,
            reorder_point=request.reorder_point,
            target_stock=request.target_stock,
            manager_id=user["user_id"]
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# --------------------------------------------------
# EXPIRED INVENTORY AND DISPOSAL
# --------------------------------------------------

@router.get("/inventory/expired")
def expired_inventory(
    user: dict = Depends(
        require_api_role(
            "Inventory Employee",
            "Department Manager"
        )
    )
):
    return get_expired_inventory()


@router.post("/inventory/disposals", status_code=201)
def create_inventory_disposal(
    request: InventoryDisposalRequest,
    user: dict = Depends(
        require_api_role("Inventory Employee")
    )
):
    try:
        return record_disposal(
            batch_id=request.batch_id,
            quantity=request.quantity,
            reason=request.reason,
            user_id=user["user_id"],
            notes=request.notes
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error)
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/management/disposal-history")
def disposal_history(
    user: dict = Depends(
        require_api_role("Department Manager")
    )
):
    return get_disposal_history()


# --------------------------------------------------
# PURCHASE ORDERS
# --------------------------------------------------

@router.get("/purchase-orders")
def purchase_orders(
    user: dict = Depends(get_authenticated_user)
):
    return get_purchase_orders()


@router.post("/purchase-orders", status_code=201)
def create_order(
    request: PurchaseOrderCreateRequest,
    user: dict = Depends(
        require_api_role("Inventory Employee")
    )
):
    try:
        items = [
            item.model_dump()
            for item in request.items
        ]

        return create_purchase_order(
            supplier_id=request.supplier_id,
            created_by=user["user_id"],
            items=items
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error)
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/purchase-orders/{order_id}")
def purchase_order_details(
    order_id: int,
    user: dict = Depends(get_authenticated_user)
):
    try:
        return get_purchase_order_details(order_id)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


@router.post("/purchase-orders/{order_id}/approve")
def approve_order(
    order_id: int,
    user: dict = Depends(
        require_api_role("Department Manager")
    )
):
    try:
        return approve_purchase_order(
            order_id=order_id,
            manager_id=user["user_id"]
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error)
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.post("/purchase-orders/{order_id}/reject")
def reject_order(
    order_id: int,
    request: RejectOrderRequest,
    user: dict = Depends(
        require_api_role("Department Manager")
    )
):
    try:
        return reject_purchase_order(
            order_id=order_id,
            manager_id=user["user_id"],
            reason=request.reason
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error)
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/purchase-orders/{order_id}/verify")
def verify_order_signature(
    order_id: int,
    user: dict = Depends(get_authenticated_user)
):
    try:
        get_purchase_order_details(order_id)

        return verify_purchase_order_approval(order_id)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


# --------------------------------------------------
# RECEIVE DELIVERIES
# --------------------------------------------------

@router.post("/purchase-orders/{order_id}/receive")
def receive_order(
    order_id: int,
    request: DeliveryReceiveRequest,
    user: dict = Depends(
        require_api_role("Inventory Receiver")
    )
):
    try:
        return receive_delivery(
            order_id=order_id,
            receiver_id=user["user_id"],
            supply_id=request.supply_id,
            quantity=request.quantity,
            batch_number=request.batch_number,
            expiration_date=request.expiration_date
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error)
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
