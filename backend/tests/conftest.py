# ruff: noqa: E402
import os

os.environ.setdefault("STOCKPILOT_SECRET_KEY", "test-only-key-0123456789abcdef0123456789")

import pytest
from app.auth import create_access_token, hash_password
from app.db import Base, get_db
from app.main import create_app
from app.models import Product, Role, User, Warehouse
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture()
def db_engine():
    # StaticPool so every connection shares the same in-memory db
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db(db_engine):
    Session = sessionmaker(bind=db_engine, autoflush=False, autocommit=False)
    session = Session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_engine, db):
    Session = sessionmaker(bind=db_engine, autoflush=False, autocommit=False)

    def _override():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def users(db):
    rows = {}
    for role in Role:
        u = User(
            email=f"{role.value}@test.local",
            full_name=role.value.title(),
            hashed_password=hash_password("password123"),
            role=role,
        )
        db.add(u)
        rows[role.value] = u
    db.commit()
    for u in rows.values():
        db.refresh(u)
    return rows


@pytest.fixture()
def auth_headers(users):
    def _headers(role: str = "admin") -> dict[str, str]:
        user = users[role]
        token = create_access_token(user.email, user.role.value)
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture()
def catalog(db):
    wh_a = Warehouse(code="A", name="Alpha", location="X")
    wh_b = Warehouse(code="B", name="Beta", location="Y")
    db.add_all([wh_a, wh_b])
    p1 = Product(sku="SKU-1", name="Widget", unit_cost=10, reorder_point=5)
    p2 = Product(sku="SKU-2", name="Gadget", unit_cost=5, reorder_point=5)
    db.add_all([p1, p2])
    db.commit()
    for obj in (wh_a, wh_b, p1, p2):
        db.refresh(obj)
    return {"wh_a": wh_a, "wh_b": wh_b, "p1": p1, "p2": p2}
