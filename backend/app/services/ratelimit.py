import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from ..config import settings

# Скользящее окно в памяти процесса. Для нескольких воркеров лимит на каждый,
# поэтому внешний барьер дополнительно стоит в nginx (limit_req).
_hits: dict[tuple[str, str], deque] = defaultdict(deque)
_lock = threading.Lock()
_MAX_KEYS = 50_000


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def limit(bucket: str, max_hits: int, window: int):
    def dependency(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return
        key = (bucket, client_ip(request))
        now = time.monotonic()
        with _lock:
            if len(_hits) > _MAX_KEYS:
                _hits.clear()  # грубая защита памяти от распыления по IP
            q = _hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= max_hits:
                raise HTTPException(429, "Слишком много запросов, попробуйте позже")
            q.append(now)
    return dependency
