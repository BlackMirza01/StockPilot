from fastapi import APIRouter, HTTPException, status

from app.deps import CurrentUser, DbDep, MutatingUser
from app.models import Warehouse
from app.schemas import WarehouseCreate, WarehouseOut, WarehouseUpdate
from app.services.audit import write_audit

router = APIRouter(prefix="/warehouses", tags=["warehouses"])


@router.get("", response_model=list[WarehouseOut])
def list_warehouses(db: DbDep, _user: CurrentUser):
    return db.query(Warehouse).order_by(Warehouse.code).all()


@router.post("", response_model=WarehouseOut, status_code=201)
def create_warehouse(body: WarehouseCreate, db: DbDep, user: MutatingUser):
    if db.query(Warehouse).filter(Warehouse.code == body.code).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="code already exists")
    wh = Warehouse(**body.model_dump())
    db.add(wh)
    write_audit(db, user=user, action="create", entity_type="warehouse", entity_id=body.code)
    db.commit()
    db.refresh(wh)
    return wh


@router.get("/{warehouse_id}", response_model=WarehouseOut)
def get_warehouse(warehouse_id: int, db: DbDep, _user: CurrentUser):
    wh = db.get(Warehouse, warehouse_id)
    if not wh:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return wh


@router.patch("/{warehouse_id}", response_model=WarehouseOut)
def update_warehouse(warehouse_id: int, body: WarehouseUpdate, db: DbDep, user: MutatingUser):
    wh = db.get(Warehouse, warehouse_id)
    if not wh:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(wh, k, v)
    write_audit(db, user=user, action="update", entity_type="warehouse", entity_id=str(wh.id))
    db.commit()
    db.refresh(wh)
    return wh
