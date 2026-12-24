from fastapi import APIRouter, Header

from app.deps import CurrentUser, DbDep, WriteStockUser
from app.models import Transfer
from app.schemas import TransferCreate, TransferLineOut, TransferOut
from app.services.stock import confirm_transfer, create_transfer

router = APIRouter(prefix="/transfers", tags=["transfers"])


def _out(t: Transfer) -> TransferOut:
    return TransferOut(
        id=t.id,
        from_warehouse_id=t.from_warehouse_id,
        to_warehouse_id=t.to_warehouse_id,
        status=t.status,
        notes=t.notes,
        created_at=t.created_at,
        completed_at=t.completed_at,
        from_warehouse_code=t.from_warehouse.code if t.from_warehouse else None,
        to_warehouse_code=t.to_warehouse.code if t.to_warehouse else None,
        lines=[
            TransferLineOut(
                id=ln.id,
                product_id=ln.product_id,
                quantity=ln.quantity,
                product_sku=ln.product.sku if ln.product else None,
            )
            for ln in t.lines
        ],
    )


@router.get("", response_model=list[TransferOut])
def list_transfers(db: DbDep, _user: CurrentUser):
    return [_out(t) for t in db.query(Transfer).order_by(Transfer.id.desc()).all()]


@router.get("/{transfer_id}", response_model=TransferOut)
def get_transfer(transfer_id: int, db: DbDep, _user: CurrentUser):
    t = db.get(Transfer, transfer_id)
    if not t:
        from fastapi import HTTPException, status

        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return _out(t)


@router.post("", response_model=TransferOut, status_code=201)
def start_transfer(
    body: TransferCreate,
    db: DbDep,
    user: WriteStockUser,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    transfer = create_transfer(
        db,
        from_warehouse_id=body.from_warehouse_id,
        to_warehouse_id=body.to_warehouse_id,
        lines=[ln.model_dump() for ln in body.lines],
        notes=body.notes,
        user=user,
        idempotency_key=idempotency_key,
    )
    db.commit()
    db.refresh(transfer)
    return _out(transfer)


@router.post("/{transfer_id}/confirm", response_model=TransferOut)
def confirm(transfer_id: int, db: DbDep, user: WriteStockUser):
    transfer = confirm_transfer(db, transfer_id, user=user)
    db.commit()
    db.refresh(transfer)
    return _out(transfer)
