import csv
import io

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.deps import CurrentUser, DbDep, MutatingUser
from app.models import Product
from app.schemas import ProductCreate, ProductOut, ProductUpdate
from app.services.audit import write_audit

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[ProductOut])
def list_products(db: DbDep, _user: CurrentUser, q: str | None = None):
    query = db.query(Product)
    if q:
        like = f"%{q}%"
        query = query.filter((Product.sku.ilike(like)) | (Product.name.ilike(like)))
    return query.order_by(Product.sku).all()


@router.post("", response_model=ProductOut, status_code=201)
def create_product(body: ProductCreate, db: DbDep, user: MutatingUser):
    if db.query(Product).filter(Product.sku == body.sku).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="sku already exists")
    product = Product(**body.model_dump())
    db.add(product)
    write_audit(db, user=user, action="create", entity_type="product", entity_id=body.sku)
    db.commit()
    db.refresh(product)
    return product


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: DbDep, _user: CurrentUser):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return product


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, body: ProductUpdate, db: DbDep, user: MutatingUser):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(product, k, v)
    write_audit(db, user=user, action="update", entity_type="product", entity_id=str(product.id))
    db.commit()
    db.refresh(product)
    return product


@router.post("/import/csv")
async def import_products_csv(db: DbDep, user: MutatingUser, file: UploadFile = File(...)):
    """Expects headers: sku,name,description,unit,unit_cost,reorder_point"""
    raw = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(raw))
    created = 0
    skipped = 0
    for row in reader:
        sku = (row.get("sku") or "").strip()
        name = (row.get("name") or "").strip()
        if not sku or not name:
            skipped += 1
            continue
        if db.query(Product).filter(Product.sku == sku).first():
            skipped += 1
            continue
        db.add(
            Product(
                sku=sku,
                name=name,
                description=(row.get("description") or "").strip(),
                unit=(row.get("unit") or "ea").strip(),
                unit_cost=row.get("unit_cost") or 0,
                reorder_point=int(row.get("reorder_point") or 0),
            )
        )
        created += 1
    write_audit(
        db,
        user=user,
        action="csv_import",
        entity_type="product",
        detail=f"created={created} skipped={skipped}",
    )
    db.commit()
    return {"created": created, "skipped": skipped}
