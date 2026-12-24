from fastapi import APIRouter, Header, HTTPException, status

from app.deps import CurrentUser, DbDep, WriteStockUser
from app.models import MovementType, StockMovement
from app.schemas import MovementCreate, MovementOut
from app.services.stock import apply_movement

router = APIRouter(prefix="/movements", tags=["movements"])


def _out(m: StockMovement) -> MovementOut:
    return MovementOut(
        id=m.id,
        product_id=m.product_id,
        warehouse_id=m.warehouse_id,
        movement_type=m.movement_type,
        quantity=m.quantity,
        balance_after=m.balance_after,
        reference=m.reference,
        notes=m.notes,
        idempotency_key=m.idempotency_key,
        created_at=m.created_at,
        product_sku=m.product.sku if m.product else None,
        warehouse_code=m.warehouse.code if m.warehouse else None,
    )


@router.get("", response_model=list[MovementOut])
def list_movements(
    db: DbDep,
    _user: CurrentUser,
    warehouse_id: int | None = None,
    product_id: int | None = None,
    limit: int = 100,
):
    query = db.query(StockMovement).order_by(StockMovement.id.desc())
    if warehouse_id:
        query = query.filter(StockMovement.warehouse_id == warehouse_id)
    if product_id:
        query = query.filter(StockMovement.product_id == product_id)
    return [_out(m) for m in query.limit(min(limit, 500)).all()]


@router.post("", response_model=MovementOut, status_code=201)
def create_movement(
    body: MovementCreate,
    db: DbDep,
    user: WriteStockUser,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    if body.movement_type not in {MovementType.receipt, MovementType.issue, MovementType.adjustment}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Use /transfers for transfer movements")

    if body.movement_type == MovementType.adjustment:
        if body.quantity == 0:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="adjustment quantity cannot be 0")
        movement = apply_movement(
            db,
            product_id=body.product_id,
            warehouse_id=body.warehouse_id,
            movement_type=MovementType.adjustment,
            quantity=abs(body.quantity),
            reference=body.reference,
            notes=body.notes,
            idempotency_key=idempotency_key,
            user=user,
            signed_delta=body.quantity,
        )
    else:
        if body.quantity <= 0:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="quantity must be > 0")
        movement = apply_movement(
            db,
            product_id=body.product_id,
            warehouse_id=body.warehouse_id,
            movement_type=body.movement_type,
            quantity=body.quantity,
            reference=body.reference,
            notes=body.notes,
            idempotency_key=idempotency_key,
            user=user,
        )

    db.commit()
    db.refresh(movement)
    return _out(movement)
