from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Order, OrderStatus, Referrer
from ..schemas import ReferrerIn, ReferrerPatch
from .admin import require_admin

router = APIRouter(prefix="/admin/referrers", tags=["admin-referrers"], dependencies=[Depends(require_admin)])

# Оплаченными считаем заказы с чеком и выполненные
PAID = (OrderStatus.paid_receipt_attached.value, OrderStatus.done.value)


@router.get("")
def list_referrers(db: Session = Depends(get_db)):
    refs = db.scalars(select(Referrer).order_by(Referrer.created_at.desc())).all()
    rows = db.execute(
        select(
            Order.referrer_code,
            func.count(Order.id),
            func.sum(case((Order.status.in_(PAID), 1), else_=0)),
            func.sum(case((Order.status.in_(PAID), Order.total), else_=0)),
        )
        .where(Order.referrer_code.isnot(None))
        .group_by(Order.referrer_code)
    ).all()
    stats = {code: {"orders": int(n), "paid": int(p or 0), "revenue": int(rev or 0)}
             for code, n, p, rev in rows}
    empty = {"orders": 0, "paid": 0, "revenue": 0}
    return [
        {"id": r.id, "code": r.code, "name": r.name, "is_active": r.is_active,
         "link": f"/?ref={r.code}", **stats.get(r.code, empty)}
        for r in refs
    ]


@router.post("", status_code=201)
def create_referrer(payload: ReferrerIn, db: Session = Depends(get_db)):
    if db.scalar(select(Referrer).where(Referrer.code == payload.code)):
        raise HTTPException(409, "Такой код уже есть")
    ref = Referrer(code=payload.code, name=payload.name.strip())
    db.add(ref)
    db.commit()
    return {"id": ref.id, "code": ref.code}


@router.patch("/{ref_id}")
def update_referrer(ref_id: int, payload: ReferrerPatch, db: Session = Depends(get_db)):
    ref = db.get(Referrer, ref_id)
    if not ref:
        raise HTTPException(404)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(ref, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    return {"id": ref.id, "code": ref.code, "name": ref.name, "is_active": ref.is_active}
