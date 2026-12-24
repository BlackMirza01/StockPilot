from fastapi import APIRouter, HTTPException, status

from app.deps import BuyerUser, CurrentUser, DbDep
from app.models import ProductSupplier, Supplier
from app.schemas import (
    ProductSupplierCreate,
    ProductSupplierOut,
    ProductSupplierUpdate,
    SupplierCreate,
    SupplierOut,
    SupplierUpdate,
)
from app.services.audit import write_audit

router = APIRouter(tags=["suppliers"])


def _term_out(t: ProductSupplier) -> ProductSupplierOut:
    return ProductSupplierOut(
        id=t.id,
        product_id=t.product_id,
        supplier_id=t.supplier_id,
        unit_price=t.unit_price,
        lead_time_days=t.lead_time_days,
        moq=t.moq,
        is_preferred=t.is_preferred,
        product_sku=t.product.sku if t.product else None,
        supplier_name=t.supplier.name if t.supplier else None,
    )


@router.get("/suppliers", response_model=list[SupplierOut])
def list_suppliers(db: DbDep, _user: CurrentUser):
    return db.query(Supplier).order_by(Supplier.code).all()


@router.post("/suppliers", response_model=SupplierOut, status_code=201)
def create_supplier(body: SupplierCreate, db: DbDep, user: BuyerUser):
    if db.query(Supplier).filter(Supplier.code == body.code).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="code already exists")
    supplier = Supplier(**body.model_dump())
    db.add(supplier)
    write_audit(db, user=user, action="create", entity_type="supplier", entity_id=body.code)
    db.commit()
    db.refresh(supplier)
    return supplier


@router.patch("/suppliers/{supplier_id}", response_model=SupplierOut)
def update_supplier(supplier_id: int, body: SupplierUpdate, db: DbDep, user: BuyerUser):
    supplier = db.get(Supplier, supplier_id)
    if not supplier:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(supplier, k, v)
    write_audit(db, user=user, action="update", entity_type="supplier", entity_id=str(supplier.id))
    db.commit()
    db.refresh(supplier)
    return supplier


@router.get("/supplier-terms", response_model=list[ProductSupplierOut])
def list_terms(db: DbDep, _user: CurrentUser, product_id: int | None = None, supplier_id: int | None = None):
    query = db.query(ProductSupplier)
    if product_id:
        query = query.filter(ProductSupplier.product_id == product_id)
    if supplier_id:
        query = query.filter(ProductSupplier.supplier_id == supplier_id)
    return [_term_out(t) for t in query.all()]


@router.post("/supplier-terms", response_model=ProductSupplierOut, status_code=201)
def create_term(body: ProductSupplierCreate, db: DbDep, user: BuyerUser):
    existing = (
        db.query(ProductSupplier)
        .filter(
            ProductSupplier.product_id == body.product_id,
            ProductSupplier.supplier_id == body.supplier_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="term already exists")
    term = ProductSupplier(**body.model_dump())
    db.add(term)
    write_audit(db, user=user, action="create", entity_type="product_supplier", detail=str(body.product_id))
    db.commit()
    db.refresh(term)
    return _term_out(term)


@router.patch("/supplier-terms/{term_id}", response_model=ProductSupplierOut)
def update_term(term_id: int, body: ProductSupplierUpdate, db: DbDep, user: BuyerUser):
    term = db.get(ProductSupplier, term_id)
    if not term:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(term, k, v)
    write_audit(db, user=user, action="update", entity_type="product_supplier", entity_id=str(term.id))
    db.commit()
    db.refresh(term)
    return _term_out(term)
