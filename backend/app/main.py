from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import init_db
from app.routers import (
    auth_router,
    forecast,
    movements,
    products,
    purchase_orders,
    stock,
    suppliers,
    transfers,
    warehouses,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="StockPilot", version="0.1.0", lifespan=lifespan)
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    if not origins:
        raise RuntimeError("STOCKPILOT_CORS_ORIGINS must list at least one origin")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    )
    for r in (
        auth_router.router,
        warehouses.router,
        products.router,
        stock.router,
        movements.router,
        transfers.router,
        suppliers.router,
        purchase_orders.router,
        forecast.router,
    ):
        app.include_router(r, prefix="/api")
    return app


app = create_app()
