from datetime import datetime, timezone


def utcnow() -> datetime:
    # Наивное UTC: одинаково работает в Postgres и SQLite (тесты)
    return datetime.now(timezone.utc).replace(tzinfo=None)
