import logging
import time
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models  # noqa: F401  регистрирует таблицы
from .config import settings
from .db import Base, SessionLocal, engine
from .models import OutboxMessage
from .services.clock import utcnow
from .services.outbox import backoff
from .services.senders import SENDERS

log = logging.getLogger("keychain.worker")


def process_batch(db: Session, senders=None, now: datetime | None = None, batch: int = 20) -> int:
    senders = senders or SENDERS
    now = now or utcnow()
    q = (select(OutboxMessage)
         .where(OutboxMessage.status == "pending", OutboxMessage.next_attempt_at <= now)
         .order_by(OutboxMessage.id)
         .limit(batch))
    if db.get_bind().dialect.name == "postgresql":
        # Несколько воркеров не возьмут одно и то же сообщение
        q = q.with_for_update(skip_locked=True)
    msgs = db.scalars(q).all()
    for m in msgs:
        try:
            result = senders[m.channel](m.payload)
            m.status = "skipped" if result == "skipped" else "sent"
            m.sent_at = now
            m.last_error = None
        except Exception as e:
            m.attempts += 1
            m.last_error = str(e)[:1000]
            if m.attempts >= settings.outbox_max_attempts:
                m.status = "failed"
                log.error("outbox %s/%s failed for good: %s", m.channel, m.order_id, m.last_error)
            else:
                m.next_attempt_at = now + backoff(m.attempts)
        db.commit()
    return len(msgs)


def run_forever() -> None:
    logging.basicConfig(level=logging.INFO)
    Base.metadata.create_all(engine)
    log.info("worker started")
    while True:
        with SessionLocal() as db:
            done = process_batch(db)
        if done == 0:
            time.sleep(5)


if __name__ == "__main__":
    run_forever()
