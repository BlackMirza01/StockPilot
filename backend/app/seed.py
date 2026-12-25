"""Load demo data. Safe to re-run — bails if admin already exists."""

import secrets
from decimal import Decimal

from app.auth import hash_password
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.models import (
    MovementType,
    POStatus,
    Product,
    ProductSupplier,
    PurchaseOrder,
    PurchaseOrderLine,
    Role,
    Supplier,
    User,
    Warehouse,
)
from app.services.purchase_orders import _bump_on_order
from app.services.stock import apply_movement

PRODUCTS = [
    ("BOLT-M6", "Hex Bolt M6x20", "ea", "0.12", 100),
    ("BOLT-M8", "Hex Bolt M8x30", "ea", "0.18", 80),
    ("NUT-M6", "Hex Nut M6", "ea", "0.05", 150),
    ("NUT-M8", "Hex Nut M8", "ea", "0.07", 120),
    ("WASH-M6", "Washer M6", "ea", "0.02", 200),
    ("WASH-M8", "Washer M8", "ea", "0.03", 180),
    ("BRNG-6201", "Bearing 6201", "ea", "3.40", 20),
    ("BRNG-6202", "Bearing 6202", "ea", "3.90", 20),
    ("BRNG-6204", "Bearing 6204", "ea", "5.10", 15),
    ("BELT-A36", "V-Belt A36", "ea", "8.50", 10),
    ("BELT-B48", "V-Belt B48", "ea", "12.00", 8),
    ("SEAL-25", "Oil Seal 25mm", "ea", "1.25", 40),
    ("SEAL-30", "Oil Seal 30mm", "ea", "1.40", 40),
    ("FILTER-OIL", "Oil Filter OF-210", "ea", "6.75", 25),
    ("FILTER-AIR", "Air Filter AF-88", "ea", "9.20", 20),
    ("GREASE-1KG", "Lithium Grease 1kg", "tub", "11.00", 12),
    ("CHAIN-40", "Roller Chain #40", "m", "4.50", 30),
    ("SPROCKET-40", "Sprocket 40B15", "ea", "18.00", 6),
    ("COUPLING-L", "Jaw Coupling L095", "ea", "22.50", 5),
    ("MOTOR-0.5", "AC Motor 0.5HP", "ea", "145.00", 3),
    ("MOTOR-1.0", "AC Motor 1HP", "ea", "210.00", 2),
    ("SWITCH-ESTOP", "E-Stop Switch", "ea", "28.00", 8),
    ("CABLE-3C", "3-Core Cable 2.5mm", "m", "1.80", 50),
    ("GLUE-RTV", "RTV Silicone 310ml", "tube", "7.40", 15),
    ("TAPE-PTFE", "PTFE Tape", "roll", "0.90", 40),
    ("GASKET-SET", "Pump Gasket Set", "set", "14.00", 10),
    ("HOSE-1IN", "Hydraulic Hose 1in", "m", "9.80", 20),
    ("CLAMP-32", "Hose Clamp 32mm", "ea", "0.55", 60),
    ("PAINT-RAL", "Touch-up Paint RAL7035", "can", "16.00", 8),
    ("GLOVE-L", "Work Gloves L", "pair", "3.20", 40),
]


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == "admin@stockpilot.local").first():
            print("already seeded, skipping")
            return

        demo_password = get_settings().demo_password or secrets.token_urlsafe(12)
        pw_hash = hash_password(demo_password)
        users = [
            User(
                email="admin@stockpilot.local",
                full_name="Admin User",
                hashed_password=pw_hash,
                role=Role.admin,
            ),
            User(
                email="buyer@stockpilot.local",
                full_name="Bea Buyer",
                hashed_password=pw_hash,
                role=Role.buyer,
            ),
            User(
                email="ops@stockpilot.local",
                full_name="Ollie Operator",
                hashed_password=pw_hash,
                role=Role.operator,
            ),
            User(
                email="viewer@stockpilot.local",
                full_name="Vera Viewer",
                hashed_password=pw_hash,
                role=Role.viewer,
            ),
        ]
        db.add_all(users)
        db.flush()
        admin = users[0]

        warehouses = [
            Warehouse(code="WH-EAST", name="East Depot", location="Brooklyn, NY"),
            Warehouse(code="WH-WEST", name="West Depot", location="Oakland, CA"),
            Warehouse(code="WH-CENT", name="Central Hub", location="Chicago, IL"),
        ]
        db.add_all(warehouses)
        db.flush()

        products: list[Product] = []
        for sku, name, unit, cost, reorder in PRODUCTS:
            p = Product(
                sku=sku,
                name=name,
                unit=unit,
                unit_cost=Decimal(cost),
                reorder_point=reorder,
                description=f"{name} stock item",
            )
            products.append(p)
            db.add(p)
        db.flush()

        suppliers = [
            Supplier(code="ACME", name="Acme Industrial Supply", email="orders@acme.example", phone="555-0100"),
            Supplier(code="NORTH", name="Northern Parts Co", email="sales@northern.example", phone="555-0200"),
        ]
        db.add_all(suppliers)
        db.flush()

        # alternate preferred supplier across the catalog
        for i, product in enumerate(products):
            preferred = suppliers[i % 2]
            other = suppliers[(i + 1) % 2]
            db.add(
                ProductSupplier(
                    product_id=product.id,
                    supplier_id=preferred.id,
                    unit_price=product.unit_cost * Decimal("1.15"),
                    lead_time_days=5 + (i % 5),
                    moq=10 if i % 3 else 1,
                    is_preferred=True,
                )
            )
            db.add(
                ProductSupplier(
                    product_id=product.id,
                    supplier_id=other.id,
                    unit_price=product.unit_cost * Decimal("1.25"),
                    lead_time_days=8,
                    moq=5,
                    is_preferred=False,
                )
            )
        db.flush()

        # put some stock in each warehouse for the first ~20 SKUs
        for wi, wh in enumerate(warehouses):
            for pi, product in enumerate(products[:20]):
                qty = 20 + (pi * 3) + (wi * 5)
                apply_movement(
                    db,
                    product_id=product.id,
                    warehouse_id=wh.id,
                    movement_type=MovementType.receipt,
                    quantity=qty,
                    reference="SEED",
                    notes="initial stock",
                    user=admin,
                )
            # leave a couple SKUs intentionally low at East for reorder demos
            if wi == 0:
                for product in products[20:24]:
                    apply_movement(
                        db,
                        product_id=product.id,
                        warehouse_id=wh.id,
                        movement_type=MovementType.receipt,
                        quantity=2,
                        reference="SEED",
                        notes="low stock seed",
                        user=admin,
                    )
        db.flush()

        # sample POs: one draft, one sent with on_order
        po_draft = PurchaseOrder(
            po_number="PO-00001",
            supplier_id=suppliers[0].id,
            warehouse_id=warehouses[0].id,
            status=POStatus.draft,
            notes="Restock bearings",
            created_by_id=admin.id,
        )
        db.add(po_draft)
        db.flush()
        db.add_all(
            [
                PurchaseOrderLine(
                    purchase_order_id=po_draft.id,
                    product_id=products[6].id,
                    quantity_ordered=50,
                    unit_price=Decimal("3.90"),
                ),
                PurchaseOrderLine(
                    purchase_order_id=po_draft.id,
                    product_id=products[7].id,
                    quantity_ordered=40,
                    unit_price=Decimal("4.40"),
                ),
            ]
        )

        po_sent = PurchaseOrder(
            po_number="PO-00002",
            supplier_id=suppliers[1].id,
            warehouse_id=warehouses[1].id,
            status=POStatus.sent,
            notes="Filters + grease",
            created_by_id=admin.id,
        )
        db.add(po_sent)
        db.flush()
        db.add_all(
            [
                PurchaseOrderLine(
                    purchase_order_id=po_sent.id,
                    product_id=products[13].id,
                    quantity_ordered=30,
                    unit_price=Decimal("7.50"),
                ),
                PurchaseOrderLine(
                    purchase_order_id=po_sent.id,
                    product_id=products[15].id,
                    quantity_ordered=20,
                    unit_price=Decimal("12.00"),
                ),
            ]
        )
        db.flush()
        _bump_on_order(db, po_sent, +1)

        db.commit()
        print(f"seeded {len(products)} products, {len(warehouses)} warehouses, {len(users)} users")
        print(f"demo users: admin@, buyer@, ops@, viewer@stockpilot.local / {demo_password}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
