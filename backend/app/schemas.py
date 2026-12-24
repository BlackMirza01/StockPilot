from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models import MovementType, POStatus, Role, TransferStatus


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- auth ---


class LoginRequest(BaseModel):
    # plain str — demo addresses use .local which EmailStr rejects
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role
    email: str
    full_name: str


class UserOut(ORMModel):
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool


# --- warehouses / products ---


class WarehouseCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    location: str = ""


class WarehouseUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    is_active: bool | None = None


class WarehouseOut(ORMModel):
    id: int
    code: str
    name: str
    location: str
    is_active: bool


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    unit: str = "ea"
    unit_cost: Decimal = Decimal("0")
    reorder_point: int = 0


class ProductUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    unit: str | None = None
    unit_cost: Decimal | None = None
    reorder_point: int | None = None
    is_active: bool | None = None


class ProductOut(ORMModel):
    id: int
    sku: str
    name: str
    description: str
    unit: str
    unit_cost: Decimal
    reorder_point: int
    is_active: bool


# --- stock / movements ---


class StockLevelOut(ORMModel):
    id: int
    product_id: int
    warehouse_id: int
    on_hand: int
    reserved: int
    on_order: int
    available: int
    value: Decimal = Decimal("0")
    product_sku: str | None = None
    product_name: str | None = None
    warehouse_code: str | None = None
    unit_cost: Decimal | None = None


class MovementCreate(BaseModel):
    product_id: int
    warehouse_id: int
    movement_type: MovementType
    # receipt/issue: positive magnitude. adjustment: signed delta (can be negative).
    quantity: int
    reference: str = ""
    notes: str = ""


class MovementOut(ORMModel):
    id: int
    product_id: int
    warehouse_id: int
    movement_type: MovementType
    quantity: int
    balance_after: int
    reference: str
    notes: str
    idempotency_key: str | None
    created_at: datetime
    product_sku: str | None = None
    warehouse_code: str | None = None


# --- transfers ---


class TransferLineIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class TransferCreate(BaseModel):
    from_warehouse_id: int
    to_warehouse_id: int
    lines: list[TransferLineIn] = Field(min_length=1)
    notes: str = ""


class TransferLineOut(ORMModel):
    id: int
    product_id: int
    quantity: int
    product_sku: str | None = None


class TransferOut(ORMModel):
    id: int
    from_warehouse_id: int
    to_warehouse_id: int
    status: TransferStatus
    notes: str
    created_at: datetime
    completed_at: datetime | None
    lines: list[TransferLineOut] = []
    from_warehouse_code: str | None = None
    to_warehouse_code: str | None = None


# --- suppliers ---


class SupplierCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=200)
    email: str = ""
    phone: str = ""
    notes: str = ""


class SupplierUpdate(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    notes: str | None = None
    is_active: bool | None = None


class SupplierOut(ORMModel):
    id: int
    code: str
    name: str
    email: str
    phone: str
    notes: str
    is_active: bool


class ProductSupplierCreate(BaseModel):
    product_id: int
    supplier_id: int
    unit_price: Decimal
    lead_time_days: int = 7
    moq: int = 1
    is_preferred: bool = False


class ProductSupplierUpdate(BaseModel):
    unit_price: Decimal | None = None
    lead_time_days: int | None = None
    moq: int | None = None
    is_preferred: bool | None = None


class ProductSupplierOut(ORMModel):
    id: int
    product_id: int
    supplier_id: int
    unit_price: Decimal
    lead_time_days: int
    moq: int
    is_preferred: bool
    product_sku: str | None = None
    supplier_name: str | None = None


# --- purchase orders ---


class POLineIn(BaseModel):
    product_id: int
    quantity_ordered: int = Field(gt=0)
    unit_price: Decimal


class PurchaseOrderCreate(BaseModel):
    supplier_id: int
    warehouse_id: int
    lines: list[POLineIn] = Field(min_length=1)
    notes: str = ""


class POLineReceive(BaseModel):
    line_id: int
    quantity: int = Field(gt=0)


class PurchaseOrderReceive(BaseModel):
    lines: list[POLineReceive] = Field(min_length=1)


class POLineOut(ORMModel):
    id: int
    product_id: int
    quantity_ordered: int
    quantity_received: int
    unit_price: Decimal
    product_sku: str | None = None


class PurchaseOrderOut(ORMModel):
    id: int
    po_number: str
    supplier_id: int
    warehouse_id: int
    status: POStatus
    notes: str
    created_at: datetime
    updated_at: datetime
    lines: list[POLineOut] = []
    supplier_name: str | None = None
    warehouse_code: str | None = None


class StatusUpdate(BaseModel):
    status: POStatus


# --- forecast ---


class ReorderSuggestion(BaseModel):
    product_id: int
    product_sku: str
    product_name: str
    warehouse_id: int
    warehouse_code: str
    on_hand: int
    available: int
    on_order: int
    reorder_point: int
    avg_weekly_usage: float
    suggested_qty: int
    preferred_supplier_id: int | None = None
    preferred_supplier_name: str | None = None
    unit_price: Decimal | None = None
