from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CatalogItem

router = APIRouter(prefix="/catalog", tags=["catalog"])


def _dump(i: CatalogItem) -> dict:
    return {"id": i.id, "name": i.name, "price": i.price, "photo_url": i.photo_url}


@router.get("")
def public_catalog(db: Session = Depends(get_db)):
    items = db.scalars(
        select(CatalogItem).where(CatalogItem.is_visible).order_by(CatalogItem.sort_order)
    ).all()
    return {
        "carabiners": [_dump(i) for i in items if i.kind == "carabiner"],
        "charms": [_dump(i) for i in items if i.kind == "charm"],
    }
