from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CatalogItem, Kit, Order, OrderStatus, Referrer
from ..schemas import OrderIn
from ..services.outbox import enqueue
from ..services.ratelimit import limit
from ..services.storage import find_file

router = APIRouter(prefix="/orders", tags=["orders"])


def _num(v, default: float, lo: float, hi: float) -> float:
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = default
    return min(hi, max(lo, v))


def _normalize_crops(crops: dict) -> dict:
    out = {}
    for slot, c in crops.items():
        fid = c.get("file_id")
        if not find_file(fid or "", "originals"):
            raise HTTPException(400, f"Фото для «{slot}» не найдено, загрузите его заново")
        out[slot] = {
            "file_id": fid,
            "x": _num(c.get("x"), 0, -100, 100),
            "y": _num(c.get("y"), 0, -100, 100),
            "z": _num(c.get("z"), 100, 100, 300),
            "iw": int(_num(c.get("iw"), 0, 0, 100000)),
            "ih": int(_num(c.get("ih"), 0, 0, 100000)),
        }
    return out


@router.post("", status_code=201, dependencies=[Depends(limit("orders", 10, 60))])
def create_order(payload: OrderIn, db: Session = Depends(get_db)):
    ids = {k.carabiner_id for k in payload.kits if k.carabiner_id} | {
        c for k in payload.kits for c in k.charm_ids
    }
    # Цены берём из БД, а не с клиента
    prices = (
        {i.id: i.price for i in db.scalars(select(CatalogItem).where(CatalogItem.id.in_(ids))).all()}
        if ids else {}
    )
    for k in payload.kits:
        if k.carabiner_id and k.carabiner_id not in prices:
            raise HTTPException(400, "Неизвестный карабин")
        if any(c not in prices for c in k.charm_ids):
            raise HTTPException(400, "Неизвестный подвес")

    receipt_path = None
    status = OrderStatus.new
    if payload.receipt_file_id:
        receipt_path = find_file(payload.receipt_file_id, "receipts")
        if not receipt_path:
            raise HTTPException(400, "Чек не найден, загрузите его заново")
        status = OrderStatus.paid_receipt_attached

    order = Order(
        full_name=payload.full_name.strip(),
        post_office=payload.post_office.strip(),
        contact=payload.contact.strip(),
        comment=payload.comment,
        status=status,
        receipt_path=receipt_path,
    )
    total = 0
    for k in payload.kits:
        base = prices.get(k.carabiner_id, 0) + sum(prices.get(c, 0) for c in k.charm_ids)
        total += base * k.copies
        order.kits.append(
            Kit(name=k.name, copies=k.copies, carabiner_id=k.carabiner_id,
                charm_ids=k.charm_ids, link=k.link, crops=_normalize_crops(k.crops))
        )
    order.total = total
    if payload.ref:
        ref = db.scalar(select(Referrer).where(
            Referrer.code == payload.ref.lower(), Referrer.is_active.is_(True)))
        if ref:
            order.referrer_code = ref.code
    db.add(order)
    db.flush()  # получаем order.id до постановки в очередь
    enqueue(db, order)
    db.commit()
    db.refresh(order)
    return {"id": order.id, "status": order.status, "total": order.total}
