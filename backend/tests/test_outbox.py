from datetime import timedelta

from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models import OutboxMessage
from app.services.clock import utcnow
from app.services.outbox import _safe
from app.services.senders import send_telegram
from app.worker import process_batch

from .conftest import ADMIN
from .test_hardening import order_with, upload


def _order(client, **kw):
    fid = upload(client).json()["id"]
    return order_with(client, fid, **kw).json()["id"]


def _msgs(oid):
    with SessionLocal() as db:
        return {m.channel: (m.status, m.attempts) for m in db.scalars(
            select(OutboxMessage).where(OutboxMessage.order_id == oid))}


def test_order_enqueues_both_channels(client):
    oid = _order(client)
    assert _msgs(oid) == {"telegram": ("pending", 0), "sheets": ("pending", 0)}


def test_success_marks_sent(client):
    oid = _order(client)
    with SessionLocal() as db:
        process_batch(db, batch=10000, senders={"telegram": lambda p: "ok", "sheets": lambda p: "ok"})
    assert _msgs(oid) == {"telegram": ("sent", 0), "sheets": ("sent", 0)}


def test_failure_schedules_retry_with_backoff(client):
    oid = _order(client)
    now = utcnow()

    def boom(p):
        raise RuntimeError("telegram down")

    with SessionLocal() as db:
        process_batch(db, batch=10000, senders={"telegram": boom, "sheets": lambda p: "ok"}, now=now)
    assert _msgs(oid)["telegram"] == ("pending", 1)
    with SessionLocal() as db:
        m = db.scalar(select(OutboxMessage).where(OutboxMessage.order_id == oid,
                                                  OutboxMessage.channel == "telegram"))
        assert m.next_attempt_at > now
        assert "telegram down" in m.last_error


def test_gives_up_after_max_attempts(client, monkeypatch):
    monkeypatch.setattr(settings, "outbox_max_attempts", 3)
    oid = _order(client)
    now = utcnow()

    def boom(p):
        raise RuntimeError("nope")

    for step in range(5):
        with SessionLocal() as db:
            process_batch(db, batch=10000, senders={"telegram": boom, "sheets": lambda p: "ok"},
                          now=now + timedelta(days=step))
    assert _msgs(oid)["telegram"] == ("failed", 3)


def test_not_retried_before_due_time(client):
    oid = _order(client)
    calls = []

    def track(p):
        calls.append(1)
        raise RuntimeError("x")

    with SessionLocal() as db:
        process_batch(db, batch=10000, senders={"telegram": track, "sheets": lambda p: "ok"}, now=utcnow())
    with SessionLocal() as db:
        process_batch(db, batch=10000, senders={"telegram": track, "sheets": lambda p: "ok"}, now=utcnow())
    assert len(calls) == 1  # второй проход раньше срока ретрая


def test_unconfigured_channel_is_skipped(client):
    oid = _order(client)
    with SessionLocal() as db:
        process_batch(db, batch=10000, senders={"telegram": send_telegram, "sheets": lambda p: "ok"})
    assert _msgs(oid)["telegram"] == ("skipped", 0)


def test_formula_injection_is_neutralized():
    assert _safe("=HYPERLINK(\"http://evil\")") == "'=HYPERLINK(\"http://evil\")"
    assert _safe("+79001234567") == "'+79001234567"
    assert _safe("Анна") == "Анна"


def test_admin_outbox_list_and_retry(client):
    oid = _order(client)
    with SessionLocal() as db:
        process_batch(db, batch=10000, senders={"telegram": lambda p: (_ for _ in ()).throw(RuntimeError("e")),
                                   "sheets": lambda p: "ok"})
    rows = client.get("/admin/outbox?status=pending", headers=ADMIN).json()
    failed = next(r for r in rows if r["order_id"] == oid and r["channel"] == "telegram")
    r = client.post(f"/admin/outbox/{failed['id']}/retry", headers=ADMIN)
    assert r.json()["status"] == "pending"
    assert client.get("/admin/outbox?status=bogus", headers=ADMIN).status_code == 422
