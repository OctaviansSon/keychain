from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import CatalogItem, Order, OutboxMessage
from .clock import utcnow


def _safe(value) -> str:
    """Защита от CSV/формул: ячейка, начинающаяся с = + - @, превращается в текст."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def _names(db: Session, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.scalars(select(CatalogItem).where(CatalogItem.id.in_(ids))).all()
    return {i.id: i.name for i in rows}


def build_payloads(db: Session, order: Order) -> dict[str, dict]:
    ids = {k.carabiner_id for k in order.kits if k.carabiner_id}
    ids |= {c for k in order.kits for c in k.charm_ids}
    names = _names(db, ids)
    created = utcnow().strftime("%Y-%m-%d %H:%M")
    admin_link = f"{settings.public_url}/admin"
    receipt = "есть" if order.receipt_path else "нет"

    lines = [
        f"Новый заказ #{order.id}",
        f"Статус: {order.status}, чек: {receipt}",
        f"Получатель: {order.full_name}",
        f"Отделение: {order.post_office}",
        f"Контакт: {order.contact}",
    ]
    if order.comment:
        lines.append(f"Комментарий: {order.comment}")
    lines.append(f"Сумма: {order.total} ₸")
    for i, k in enumerate(order.kits, 1):
        carab = names.get(k.carabiner_id, "не выбран")
        charms = ", ".join(names.get(c, str(c)) for c in k.charm_ids) or "без подвесов"
        lines.append(f"Комплект {i}: {k.name} x{k.copies}, карабин: {carab}, подвесы: {charms}")
        if k.link:
            lines.append(f"  ссылка: {k.link}")
    lines.append(f"Админка: {admin_link}")

    rows = []
    for k in order.kits:
        carab = names.get(k.carabiner_id, "")
        charms = ", ".join(names.get(c, str(c)) for c in k.charm_ids)
        rows.append([
            _safe(order.id), _safe(created), _safe(order.status), _safe(receipt),
            _safe(order.full_name), _safe(order.post_office), _safe(order.contact),
            _safe(order.comment or ""), _safe(k.name), _safe(k.copies), _safe(carab),
            _safe(charms), _safe(k.link or ""), _safe(order.total),
        ])

    return {
        "telegram": {"text": "\n".join(lines)},
        "sheets": {"rows": rows},
    }


def enqueue(db: Session, order: Order) -> None:
    """Вызывать внутри транзакции заказа, до commit."""
    payloads = build_payloads(db, order)
    now = utcnow()
    for channel, payload in payloads.items():
        db.add(OutboxMessage(order_id=order.id, channel=channel, payload=payload,
                             status="pending", attempts=0, next_attempt_at=now))


def backoff(attempts: int) -> timedelta:
    return timedelta(seconds=min(3600, 30 * (2 ** attempts)))
