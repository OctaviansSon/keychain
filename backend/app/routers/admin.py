import io
import os
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import CatalogItem, Order, OrderStatus
from ..services.images import circle_mask, crop_for_print, slot_kind
from ..services.ratelimit import limit
from ..services.storage import find_file

router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(
    x_admin_token: str = Header(...),
    _: None = Depends(limit("admin", 120, 60)),
):
    # compare_digest не даёт подобрать токен по времени ответа
    if not secrets.compare_digest(x_admin_token.encode(), settings.admin_token.encode()):
        raise HTTPException(401, "Нет доступа")


@router.get("/orders", dependencies=[Depends(require_admin)])
def list_orders(
    limit_: int = Query(50, ge=1, le=200, alias="limit"),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    orders = db.scalars(select(Order).order_by(Order.id.desc()).limit(limit_).offset(offset)).all()
    return [
        {"id": o.id, "full_name": o.full_name, "status": o.status,
         "total": o.total, "created_at": o.created_at, "referrer_code": o.referrer_code}
        for o in orders
    ]


@router.get("/orders/{order_id}", dependencies=[Depends(require_admin)])
def get_order(order_id: int, db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(404)
    return {
        "id": o.id, "full_name": o.full_name, "post_office": o.post_office,
        "contact": o.contact, "comment": o.comment, "status": o.status, "total": o.total,
        "has_receipt": bool(o.receipt_path),
        "kits": [
            {"name": k.name, "copies": k.copies, "carabiner_id": k.carabiner_id,
             "charm_ids": k.charm_ids, "link": k.link, "crops": k.crops}
            for k in o.kits
        ],
    }


@router.get("/orders/{order_id}/receipt", dependencies=[Depends(require_admin)])
def download_receipt(order_id: int, db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o or not o.receipt_path or not os.path.exists(o.receipt_path):
        raise HTTPException(404, "Чека нет")
    ext = os.path.splitext(o.receipt_path)[1]
    return FileResponse(o.receipt_path, filename=f"order{o.id}_receipt{ext}",
                        headers={"X-Content-Type-Options": "nosniff"})


@router.get("/orders/{order_id}/files/{kit_index}/{slot}", dependencies=[Depends(require_admin)])
def download_slot(
    order_id: int,
    kit_index: int,
    slot: str,
    mode: str = Query("print", pattern="^(original|print)$"),
    db: Session = Depends(get_db),
):
    o = db.get(Order, order_id)
    if not o or not 0 <= kit_index < len(o.kits):
        raise HTTPException(404)
    crop = o.kits[kit_index].crops.get(slot)
    if not crop:
        raise HTTPException(404, "Фото не загружено")
    src = find_file(crop.get("file_id", ""), "originals")
    if not src:
        raise HTTPException(404, "Файл не найден")

    name = f"order{order_id}_kit{kit_index + 1}_{slot}"
    if mode == "original":
        return FileResponse(src, filename=name + os.path.splitext(src)[1])

    kind = slot_kind(slot)
    img = crop_for_print(src, kind, crop["x"], crop["y"], crop["z"])
    if kind == "circle":
        img = circle_mask(img)
    buf = io.BytesIO()
    img.save(buf, "PNG", dpi=(300, 300))
    return Response(
        buf.getvalue(),
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{name}_print.png"'},
    )


@router.patch("/orders/{order_id}/status", dependencies=[Depends(require_admin)])
def set_status(
    order_id: int,
    status: OrderStatus = Query(...),  # Enum: неизвестный статус даст 422
    db: Session = Depends(get_db),
):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(404)
    o.status = status.value
    db.commit()
    return {"id": o.id, "status": o.status}


@router.delete("/catalog/{item_id}", dependencies=[Depends(require_admin)])
def delete_item(item_id: int, db: Session = Depends(get_db)):
    item = db.get(CatalogItem, item_id)
    if not item:
        raise HTTPException(404)
    # Позиция может стоять в уже созданных заказах, поэтому скрываем, а не удаляем
    item.is_visible = False
    db.commit()
    return {"ok": True, "hidden": True}
