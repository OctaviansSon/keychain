from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CatalogItem
from ..schemas import CatalogItemIn, CatalogItemPatch
from ..services.storage import find_file, read_upload, save_image
from .admin import require_admin

router = APIRouter(prefix="/admin/catalog", tags=["admin-catalog"], dependencies=[Depends(require_admin)])
public = APIRouter(prefix="/catalog", tags=["catalog"])


def _dump(i: CatalogItem) -> dict:
    return {
        "id": i.id, "kind": i.kind, "name": i.name, "price": i.price,
        "photo_url": i.photo_url, "sort_order": i.sort_order, "is_visible": i.is_visible,
    }


def _get(db: Session, item_id: int) -> CatalogItem:
    item = db.get(CatalogItem, item_id)
    if not item:
        raise HTTPException(404, "Позиция не найдена")
    return item


@router.get("")
def list_all(db: Session = Depends(get_db)):
    items = db.scalars(select(CatalogItem).order_by(CatalogItem.kind, CatalogItem.sort_order)).all()
    return [_dump(i) for i in items]


@router.post("", status_code=201)
def create(payload: CatalogItemIn, db: Session = Depends(get_db)):
    item = CatalogItem(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return _dump(item)


@router.patch("/{item_id}")
def update(item_id: int, payload: CatalogItemPatch, db: Session = Depends(get_db)):
    item = _get(db, item_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    db.commit()
    return _dump(item)


@router.post("/{item_id}/photo")
async def set_photo(item_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    item = _get(db, item_id)
    file_id = save_image(await read_upload(file), "catalog")["id"]
    item.photo_url = f"/api/catalog/photo/{file_id}"
    db.commit()
    return _dump(item)


@public.get("/photo/{file_id}")
def get_photo(file_id: str):
    path = find_file(file_id, "catalog")
    if not path:
        raise HTTPException(404)
    return FileResponse(path)
