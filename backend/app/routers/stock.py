import csv
import io
from decimal import Decimal

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.deps import CurrentUser, DbDep
from app.models import Product, StockLevel
from app.schemas import StockLevelOut

router = APIRouter(prefix="/stock", tags=["stock"])


def _enrich(level: StockLevel) -> StockLevelOut:
    product = level.product
    warehouse = level.warehouse
    unit_cost = product.unit_cost if product else Decimal("0")
    return StockLevelOut(
        id=level.id,
        product_id=level.product_id,
        warehouse_id=level.warehouse_id,
        on_hand=level.on_hand,
        reserved=level.reserved,
        on_order=level.on_order,
        available=level.available,
        value=Decimal(level.on_hand) * unit_cost,
        product_sku=product.sku if product else None,
        product_name=product.name if product else None,
        warehouse_code=warehouse.code if warehouse else None,
        unit_cost=unit_cost,
    )


@router.get("", response_model=list[StockLevelOut])
def list_stock(
    db: DbDep,
    _user: CurrentUser,
    warehouse_id: int | None = None,
    product_id: int | None = None,
    q: str | None = None,
):
    query = db.query(StockLevel)
    if warehouse_id:
        query = query.filter(StockLevel.warehouse_id == warehouse_id)
    if product_id:
        query = query.filter(StockLevel.product_id == product_id)
    if q:
        like = f"%{q}%"
        query = query.join(Product).filter((Product.sku.ilike(like)) | (Product.name.ilike(like)))
    levels = query.all()
    return [_enrich(level) for level in levels]


@router.get("/export.csv")
def export_stock_csv(
    db: DbDep,
    _user: CurrentUser,
    warehouse_id: int | None = Query(None),
):
    query = db.query(StockLevel)
    if warehouse_id:
        query = query.filter(StockLevel.warehouse_id == warehouse_id)
    levels = query.all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["sku", "product", "warehouse", "on_hand", "reserved", "available", "on_order", "unit_cost", "value"]
    )
    for level in levels:
        row = _enrich(level)
        writer.writerow(
            [
                row.product_sku,
                row.product_name,
                row.warehouse_code,
                row.on_hand,
                row.reserved,
                row.available,
                row.on_order,
                row.unit_cost,
                row.value,
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=stock_levels.csv"},
    )
