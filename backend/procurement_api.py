
from fastapi import APIRouter, FastAPI, Depends, HTTPException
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
    get_purchase_order_details
)

router = APIRouter(tags=["Procurement"])

security = HTTPBearer(auto_error=False)


# Login request model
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

# Verify authentication token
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


# Restrict access according to user role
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


# Login endpoint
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


# Retrieve authenticated user
@router.get("/me")
def current_user(
    user: dict = Depends(get_authenticated_user)
):

    return user


# Logout endpoint
@router.post("/logout")
def logout(
    user: dict = Depends(get_authenticated_user),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    return logout_user(credentials.credentials)


# Retrieve suppliers
@router.get("/suppliers")
def suppliers(
    user: dict = Depends(get_authenticated_user)
):

    return get_suppliers()


# Retrieve restocking recommendations
@router.get("/restocking-recommendations")
def restocking_recommendations(
    user: dict = Depends(get_authenticated_user)
):

    return get_restocking_recommendations()


# Add a new supplier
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

# Update supplier contact information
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


# Retrieve supplier delivery lead time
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

# Assign a preferred supplier to a medical supply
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

# Retrieve all purchase orders
@router.get("/purchase-orders")
def purchase_orders(
    user: dict = Depends(get_authenticated_user)
):

    return get_purchase_orders()

# Create a purchase order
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

# Retrieve individual purchase order details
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


# Temporary application for independent testing
app = FastAPI(
    title="Hospital Procurement API",
    version="1.0"
)

app.include_router(router)
