from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import OutboxMessage
from ..services.clock import utcnow
from .admin import require_admin

router = APIRouter(prefix="/admin/outbox", tags=["admin-outbox"], dependencies=[Depends(require_admin)])


@router.get("")
def list_outbox(
    status: str | None = Query(None, pattern="^(pending|sent|skipped|failed)$"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = select(OutboxMessage).order_by(OutboxMessage.id.desc()).limit(limit)
    if status:
        q = q.where(OutboxMessage.status == status)
    return [
        {"id": m.id, "order_id": m.order_id, "channel": m.channel, "status": m.status,
         "attempts": m.attempts, "last_error": m.last_error,
         "next_attempt_at": m.next_attempt_at, "sent_at": m.sent_at}
        for m in db.scalars(q).all()
    ]


@router.post("/{msg_id}/retry")
def retry(msg_id: int, db: Session = Depends(get_db)):
    m = db.get(OutboxMessage, msg_id)
    if not m:
        raise HTTPException(404)
    m.status = "pending"
    m.attempts = 0
    m.next_attempt_at = utcnow()
    db.commit()
    return {"id": m.id, "status": m.status}
