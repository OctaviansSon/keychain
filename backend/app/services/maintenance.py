import os
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import CatalogItem, Kit, Order

SUBDIRS = ["originals", "receipts", "catalog", "thumbs"]


def referenced_ids(db: Session) -> set[str]:
    ids: set[str] = set()
    for (crops,) in db.execute(select(Kit.crops)):
        for crop in (crops or {}).values():
            if crop.get("file_id"):
                ids.add(crop["file_id"])
    for (path,) in db.execute(select(Order.receipt_path)):
        if path:
            ids.add(os.path.basename(path).split(".")[0])
    for (url,) in db.execute(select(CatalogItem.photo_url)):
        if url:
            ids.add(url.rsplit("/", 1)[-1].split(".")[0])
    return ids


def cleanup_orphans(db: Session) -> int:
    """Удаляет загруженные, но не использованные файлы старше TTL, и кэш миниатюр без владельца."""
    keep = referenced_ids(db)
    cutoff = time.time() - settings.orphan_ttl_hours * 3600
    removed = 0
    for sub in SUBDIRS:
        folder = os.path.join(settings.media_dir, sub)
        if not os.path.isdir(folder):
            continue
        for name in os.listdir(folder):
            file_id = name.split(".")[0].split("_")[0]
            path = os.path.join(folder, name)
            if file_id in keep or os.path.getmtime(path) > cutoff:
                continue
            os.remove(path)
            removed += 1
    return removed
