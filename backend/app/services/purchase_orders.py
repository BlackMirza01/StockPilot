from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import (
    MovementType,
    POStatus,
    Product,
    PurchaseOrder,
    PurchaseOrderLine,
    StockLevel,
    StockMovement,
    Supplier,
    User,
    Warehouse,
    utcnow,
)
from app.services.audit import write_audit
from app.services.stock import apply_movement, get_or_create_level

# allowed transitions — keep it strict so we don't jump draft→received by accident
TRANSITIONS: dict[POStatus, set[POStatus]] = {
    POStatus.draft: {POStatus.approved, POStatus.cancelled},
    POStatus.approved: {POStatus.sent, POStatus.cancelled},
    POStatus.sent: {POStatus.partially_received, POStatus.received, POStatus.cancelled},
    POStatus.partially_received: {POStatus.received, POStatus.closed, POStatus.cancelled},
    POStatus.received: {POStatus.closed},
    POStatus.closed: set(),
    POStatus.cancelled: set(),
}

RECEIVABLE = {POStatus.sent, POStatus.partially_received}


def _next_po_number(db: Session) -> str:
    count = db.query(PurchaseOrder).count() + 1
    return f"PO-{count:05d}"


def create_po(
    db: Session,
    *,
    supplier_id: int,
    warehouse_id: int,
    lines: list[dict],
    notes: str = "",
    user: User | None = None,
) -> PurchaseOrder:
    if not db.get(Supplier, supplier_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    if not db.get(Warehouse, warehouse_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Warehouse not found")

    po = PurchaseOrder(
        po_number=_next_po_number(db),
        supplier_id=supplier_id,
        warehouse_id=warehouse_id,
        status=POStatus.draft,
        notes=notes,
        created_by_id=user.id if user else None,
    )
    db.add(po)
    db.flush()

    for line in lines:
        if not db.get(Product, line["product_id"]):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Product {line['product_id']} not found")
        db.add(
            PurchaseOrderLine(
                purchase_order_id=po.id,
                product_id=line["product_id"],
                quantity_ordered=line["quantity_ordered"],
                unit_price=line["unit_price"],
            )
        )

    write_audit(db, user=user, action="po_create", entity_type="purchase_order", entity_id=str(po.id))
    db.flush()
    return po


def _bump_on_order(db: Session, po: PurchaseOrder, sign: int) -> None:
    """When PO is sent, bump on_order; reverse on cancel after sent."""
    for line in po.lines:
        remaining = line.quantity_ordered - line.quantity_received
        if remaining <= 0:
            continue
        level = get_or_create_level(db, line.product_id, po.warehouse_id)
        level.on_order = max(0, level.on_order + sign * remaining)
        level.updated_at = utcnow()


def transition_po(db: Session, po_id: int, new_status: POStatus, user: User | None = None) -> PurchaseOrder:
    po = db.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="PO not found")
    if new_status not in TRANSITIONS.get(po.status, set()):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Cannot go from {po.status.value} to {new_status.value}",
        )

    old = po.status
    if new_status == POStatus.sent and old == POStatus.approved:
        _bump_on_order(db, po, +1)
    if new_status == POStatus.cancelled and old in {POStatus.sent, POStatus.partially_received}:
        _bump_on_order(db, po, -1)

    po.status = new_status
    po.updated_at = utcnow()
    write_audit(
        db,
        user=user,
        action="po_status",
        entity_type="purchase_order",
        entity_id=str(po.id),
        detail=f"{old.value}->{new_status.value}",
    )
    db.flush()
    return po


def receive_po(
    db: Session,
    po_id: int,
    receipts: list[dict],
    user: User | None = None,
    idempotency_key: str | None = None,
) -> PurchaseOrder:
    po = db.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="PO not found")
    if idempotency_key:
        replayed = (
            db.query(StockMovement.id)
            .filter(StockMovement.idempotency_key.startswith(f"{idempotency_key}:line:", autoescape=True))
            .first()
        )
        if replayed:
            # Retried request: it was already applied, so return the current state untouched.
            return po
    if po.status not in RECEIVABLE:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"PO status {po.status.value} is not receivable")

    line_map = {line.id: line for line in po.lines}

    for receipt in receipts:
        line = line_map.get(receipt["line_id"])
        if not line:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Line {receipt['line_id']} not on PO")
        qty = receipt["quantity"]

        key = f"{idempotency_key}:line:{line.id}" if idempotency_key else None
        remaining = line.quantity_ordered - line.quantity_received
        if qty > remaining:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail=f"Line {line.id}: only {remaining} remaining",
            )

        apply_movement(
            db,
            product_id=line.product_id,
            warehouse_id=po.warehouse_id,
            movement_type=MovementType.receipt,
            quantity=qty,
            reference=po.po_number,
            notes=f"PO receive line {line.id}",
            user=user,
            idempotency_key=key,
        )
        line.quantity_received += qty

        level = (
            db.query(StockLevel)
            .filter(StockLevel.product_id == line.product_id, StockLevel.warehouse_id == po.warehouse_id)
            .first()
        )
        if level:
            level.on_order = max(0, level.on_order - qty)

    all_done = all(ln.quantity_received >= ln.quantity_ordered for ln in po.lines)
    any_recv = any(ln.quantity_received > 0 for ln in po.lines)
    if all_done:
        po.status = POStatus.received
    elif any_recv:
        po.status = POStatus.partially_received

    po.updated_at = utcnow()
    write_audit(db, user=user, action="po_receive", entity_type="purchase_order", entity_id=str(po.id))
    db.flush()
    return po
