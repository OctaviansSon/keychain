import logging
import threading
import time

from fastapi import Depends, FastAPI
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from . import models  # noqa: F401  регистрирует модели
from .config import check_production_config, settings
from .db import Base, engine, get_db
from .models import CatalogItem
from .routers import admin, admin_catalog, admin_outbox, admin_referrers, catalog, orders, uploads
from .services.maintenance import cleanup_orphans

check_production_config(settings)
log = logging.getLogger("keychain")

app = FastAPI(
    title="Photo Keychain API",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)


def seed_catalog():
    # Тестовые позиции, чтобы конструктор было чем показать. Меняются в админке.
    with Session(engine) as s:
        if s.scalar(select(func.count()).select_from(CatalogItem)) == 0:
            s.add_all([
                CatalogItem(kind="carabiner", name="Овальный карабин", price=1500, sort_order=1),
                CatalogItem(kind="carabiner", name="Карабин D-типа", price=1800, sort_order=2),
                CatalogItem(kind="charm", name="Подвес «Звезда»", price=900, sort_order=1),
                CatalogItem(kind="charm", name="Подвес «Сердце»", price=900, sort_order=2),
            ])
            s.commit()


def _janitor():
    while True:
        try:
            with Session(engine) as s:
                n = cleanup_orphans(s)
            if n:
                log.info("removed %d orphan files", n)
        except Exception:
            log.exception("cleanup failed")
        time.sleep(6 * 3600)


@app.on_event("startup")
def startup():
    # Для MVP создаём таблицы сами. Позже заменить на Alembic-миграции.
    Base.metadata.create_all(engine)
    if engine.dialect.name == "postgresql":
        # create_all не добавляет колонки в уже созданные таблицы
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS referrer_code VARCHAR(40)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_orders_referrer_code ON orders (referrer_code)"))
    seed_catalog()
    threading.Thread(target=_janitor, daemon=True).start()


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))  # проверка, что БД отвечает
    return {"ok": True}


app.include_router(catalog.router)
app.include_router(uploads.router)
app.include_router(orders.router)
app.include_router(admin.router)
app.include_router(admin_catalog.router)
app.include_router(admin_catalog.public)
app.include_router(admin_referrers.router)
app.include_router(admin_outbox.router)
