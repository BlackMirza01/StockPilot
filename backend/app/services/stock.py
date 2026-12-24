"""Stock movements + transfers. Balance updates happen in the same transaction."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import (
    MovementType,
    Product,
    StockLevel,
    StockMovement,
    Transfer,
    TransferLine,
    TransferStatus,
    User,
    Warehouse,
    utcnow,
)
from app.services.audit import write_audit

# types that decrease on_hand
OUTBOUND = {MovementType.issue, MovementType.transfer_out}
INBOUND = {MovementType.receipt, MovementType.transfer_in}


def get_or_create_level(db: Session, product_id: int, warehouse_id: int) -> StockLevel:
    level = (
        db.query(StockLevel)
        .filter(StockLevel.product_id == product_id, StockLevel.warehouse_id == warehouse_id)
        .with_for_update()
        .first()
    )
    if level is None:
        level = StockLevel(product_id=product_id, warehouse_id=warehouse_id)
        db.add(level)
        db.flush()
        # re-lock after insert — SQLite ignores FOR UPDATE but keeps the pattern honest
        level = (
            db.query(StockLevel)
            .filter(StockLevel.product_id == product_id, StockLevel.warehouse_id == warehouse_id)
            .with_for_update()
            .first()
        )
    return level


def _signed_qty(movement_type: MovementType, quantity: int) -> int:
    if quantity <= 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="quantity must be > 0")
    if movement_type == MovementType.adjustment:
        # adjustment.quantity is the delta; caller passes absolute positive and we need signed
        # For adjustments we accept signed via a convention: use notes? Nah —
        # MovementCreate always sends positive qty. For adjustments the API uses a
        # separate signed_quantity field... Actually let's treat adjustment quantity
        # as the delta magnitude and require movement_type + a sign flag.
        # Simpler: for adjustments, quantity in create is absolute delta and we
        # look at a direction. Easiest path used below: callers pass signed via
        # the service's adjustment_delta param.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="use apply_adjustment for adjustments")
    if movement_type in OUTBOUND:
        return -quantity
    if movement_type in INBOUND:
        return quantity
    raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"unsupported type {movement_type}")


def apply_movement(
    db: Session,
    *,
    product_id: int,
    warehouse_id: int,
    movement_type: MovementType,
    quantity: int,
    reference: str = "",
    notes: str = "",
    idempotency_key: str | None = None,
    user: User | None = None,
    signed_delta: int | None = None,
) -> StockMovement:
    """Create a ledger row and bump the cached level. Rejects negative stock with 409."""
    if idempotency_key:
        existing = db.query(StockMovement).filter(StockMovement.idempotency_key == idempotency_key).first()
        if existing:
            return existing

    if not db.get(Product, product_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Product not found")
    if not db.get(Warehouse, warehouse_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Warehouse not found")

    if movement_type == MovementType.adjustment:
        if signed_delta is None or signed_delta == 0:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="adjustment needs non-zero delta")
        delta = signed_delta
        qty_stored = signed_delta  # keep the sign on the ledger for adjustments
    else:
        delta = _signed_qty(movement_type, quantity)
        qty_stored = delta

    level = get_or_create_level(db, product_id, warehouse_id)
    new_on_hand = level.on_hand + delta
    if new_on_hand < 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Insufficient stock: on_hand={level.on_hand}, requested_delta={delta}",
        )

    level.on_hand = new_on_hand
    level.updated_at = utcnow()

    movement = StockMovement(
        product_id=product_id,
        warehouse_id=warehouse_id,
        movement_type=movement_type,
        quantity=qty_stored,
        balance_after=new_on_hand,
        reference=reference,
        notes=notes,
        idempotency_key=idempotency_key,
        created_by_id=user.id if user else None,
    )
    db.add(movement)
    write_audit(
        db,
        user=user,
        action="stock_movement",
        entity_type="stock_movement",
        entity_id="",
        detail=f"{movement_type.value} qty={qty_stored} product={product_id} wh={warehouse_id}",
    )
    db.flush()
    return movement


def create_transfer(
    db: Session,
    *,
    from_warehouse_id: int,
    to_warehouse_id: int,
    lines: list[dict],
    notes: str = "",
    user: User | None = None,
    idempotency_key: str | None = None,
) -> Transfer:
    if from_warehouse_id == to_warehouse_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="from/to warehouses must differ")
    if not db.get(Warehouse, from_warehouse_id) or not db.get(Warehouse, to_warehouse_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Warehouse not found")

    transfer = Transfer(
        from_warehouse_id=from_warehouse_id,
        to_warehouse_id=to_warehouse_id,
        status=TransferStatus.in_transit,
        notes=notes,
        created_by_id=user.id if user else None,
    )
    db.add(transfer)
    db.flush()

    for line in lines:
        product_id = line["product_id"]
        qty = line["quantity"]
        db.add(TransferLine(transfer_id=transfer.id, product_id=product_id, quantity=qty))
        # ship out immediately — stock leaves source, sits in transit until confirm
        apply_movement(
            db,
            product_id=product_id,
            warehouse_id=from_warehouse_id,
            movement_type=MovementType.transfer_out,
            quantity=qty,
            reference=f"TRF-{transfer.id}",
            notes="transfer out",
            user=user,
            idempotency_key=f"{idempotency_key}:out:{product_id}" if idempotency_key else None,
        )

    write_audit(
        db,
        user=user,
        action="transfer_create",
        entity_type="transfer",
        entity_id=str(transfer.id),
        detail=f"{from_warehouse_id}->{to_warehouse_id}",
    )
    db.flush()
    return transfer


def confirm_transfer(db: Session, transfer_id: int, user: User | None = None) -> Transfer:
    transfer = db.get(Transfer, transfer_id)
    if not transfer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Transfer not found")
    if transfer.status != TransferStatus.in_transit:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Transfer is {transfer.status.value}")

    for line in transfer.lines:
        apply_movement(
            db,
            product_id=line.product_id,
            warehouse_id=transfer.to_warehouse_id,
            movement_type=MovementType.transfer_in,
            quantity=line.quantity,
            reference=f"TRF-{transfer.id}",
            notes="transfer in",
            user=user,
        )

    transfer.status = TransferStatus.completed
    transfer.completed_at = utcnow()
    write_audit(
        db,
        user=user,
        action="transfer_confirm",
        entity_type="transfer",
        entity_id=str(transfer.id),
    )
    db.flush()
    return transfer
