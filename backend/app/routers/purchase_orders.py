from fastapi import APIRouter, Header, HTTPException, status

from app.deps import BuyerUser, CurrentUser, DbDep, WriteStockUser
from app.models import PurchaseOrder
from app.schemas import (
    PurchaseOrderCreate,
    PurchaseOrderOut,
    PurchaseOrderReceive,
    POLineOut,
    StatusUpdate,
)
from app.services.purchase_orders import create_po, receive_po, transition_po

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])


def _out(po: PurchaseOrder) -> PurchaseOrderOut:
    return PurchaseOrderOut(
        id=po.id,
        po_number=po.po_number,
        supplier_id=po.supplier_id,
        warehouse_id=po.warehouse_id,
        status=po.status,
        notes=po.notes,
        created_at=po.created_at,
        updated_at=po.updated_at,
        supplier_name=po.supplier.name if po.supplier else None,
        warehouse_code=po.warehouse.code if po.warehouse else None,
        lines=[
            POLineOut(
                id=ln.id,
                product_id=ln.product_id,
                quantity_ordered=ln.quantity_ordered,
                quantity_received=ln.quantity_received,
                unit_price=ln.unit_price,
                product_sku=ln.product.sku if ln.product else None,
            )
            for ln in po.lines
        ],
    )


@router.get("", response_model=list[PurchaseOrderOut])
def list_pos(db: DbDep, _user: CurrentUser):
    return [_out(po) for po in db.query(PurchaseOrder).order_by(PurchaseOrder.id.desc()).all()]


@router.get("/{po_id}", response_model=PurchaseOrderOut)
def get_po(po_id: int, db: DbDep, _user: CurrentUser):
    po = db.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return _out(po)


@router.post("", response_model=PurchaseOrderOut, status_code=201)
def create(body: PurchaseOrderCreate, db: DbDep, user: BuyerUser):
    po = create_po(
        db,
        supplier_id=body.supplier_id,
        warehouse_id=body.warehouse_id,
        lines=[ln.model_dump() for ln in body.lines],
        notes=body.notes,
        user=user,
    )
    db.commit()
    db.refresh(po)
    return _out(po)


@router.post("/{po_id}/status", response_model=PurchaseOrderOut)
def update_status(po_id: int, body: StatusUpdate, db: DbDep, user: BuyerUser):
    po = transition_po(db, po_id, body.status, user=user)
    db.commit()
    db.refresh(po)
    return _out(po)


@router.post("/{po_id}/receive", response_model=PurchaseOrderOut)
def receive(
    po_id: int,
    body: PurchaseOrderReceive,
    db: DbDep,
    user: WriteStockUser,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    # operators receive; buyers approve/send
    po = receive_po(
        db,
        po_id,
        [{"line_id": ln.line_id, "quantity": ln.quantity} for ln in body.lines],
        user=user,
        idempotency_key=idempotency_key,
    )
    db.commit()
    db.refresh(po)
    return _out(po)
