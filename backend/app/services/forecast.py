"""Naive 4-week moving average + reorder suggestions. Sync is fine at this scale."""

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    MovementType,
    Product,
    ProductSupplier,
    StockLevel,
    StockMovement,
    Warehouse,
    utcnow,
)
from app.schemas import ReorderSuggestion

OUT_TYPES = (MovementType.issue, MovementType.transfer_out)


def weekly_usage(db: Session, product_id: int, warehouse_id: int, weeks: int = 4) -> float:
    since = utcnow() - timedelta(weeks=weeks)
    total = (
        db.query(func.coalesce(func.sum(func.abs(StockMovement.quantity)), 0))
        .filter(
            StockMovement.product_id == product_id,
            StockMovement.warehouse_id == warehouse_id,
            StockMovement.movement_type.in_(OUT_TYPES),
            StockMovement.created_at >= since,
        )
        .scalar()
    )
    return float(total or 0) / weeks


def reorder_suggestions(db: Session) -> list[ReorderSuggestion]:
    suggestions: list[ReorderSuggestion] = []
    levels = db.query(StockLevel).all()
    for level in levels:
        product = db.get(Product, level.product_id)
        warehouse = db.get(Warehouse, level.warehouse_id)
        if not product or not product.is_active or not warehouse:
            continue

        avg = weekly_usage(db, product.id, warehouse.id)
        # cover ~4 weeks of demand, or at least hit reorder_point
        cover = max(int(avg * 4), product.reorder_point)
        available = level.on_hand - level.reserved
        needed = cover - available - level.on_order
        if needed <= 0 and available > product.reorder_point:
            continue
        if needed <= 0:
            continue

        term = (
            db.query(ProductSupplier)
            .filter(ProductSupplier.product_id == product.id)
            .order_by(ProductSupplier.is_preferred.desc(), ProductSupplier.unit_price.asc())
            .first()
        )
        qty = needed
        if term and qty < term.moq:
            qty = term.moq

        suggestions.append(
            ReorderSuggestion(
                product_id=product.id,
                product_sku=product.sku,
                product_name=product.name,
                warehouse_id=warehouse.id,
                warehouse_code=warehouse.code,
                on_hand=level.on_hand,
                available=available,
                on_order=level.on_order,
                reorder_point=product.reorder_point,
                avg_weekly_usage=round(avg, 2),
                suggested_qty=qty,
                preferred_supplier_id=term.supplier_id if term else None,
                preferred_supplier_name=term.supplier.name if term else None,
                unit_price=term.unit_price if term else None,
            )
        )

    suggestions.sort(key=lambda s: s.suggested_qty, reverse=True)
    return suggestions
