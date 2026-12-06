import io
import os
import time

import pytest
from PIL import Image

from app.config import Settings, check_production_config, settings
from app.db import SessionLocal
from app.services import ratelimit
from app.services.maintenance import cleanup_orphans
from app.services.storage import find_file

from .conftest import ADMIN


def png(size=(4, 4)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 40, 90)).save(buf, "PNG")
    return buf.getvalue()


def upload(client, data=None, size=(4, 4)):
    r = client.post("/uploads", files={"file": ("p.png", data or png(size), "image/png")})
    return r


def carab(client):
    return client.get("/catalog").json()["carabiners"][0]["id"]


def order_with(client, fid, link=None, receipt=None):
    kit = {"name": "К", "copies": 1, "carabiner_id": carab(client), "charm_ids": [], "link": link,
           "crops": {"rect.front": {"file_id": fid, "x": 0, "y": 0, "z": 100, "iw": 4, "ih": 4}}}
    body = {"full_name": "Тест Тестов", "post_office": "Алматы 1", "contact": "@tester",
            "receipt_file_id": receipt, "kits": [kit]}
    return client.post("/orders", json=body)


# --- production-конфиг ---

def test_prod_rejects_default_token():
    with pytest.raises(RuntimeError):
        check_production_config(Settings(database_url="sqlite://", env="production", admin_token="123"))


def test_prod_rejects_default_db_password():
    with pytest.raises(RuntimeError):
        check_production_config(Settings(database_url="postgresql+psycopg://keychain:123@db/x",
                                         env="production", admin_token="a" * 20))


def test_prod_accepts_strong_secrets():
    check_production_config(Settings(database_url="postgresql+psycopg://keychain:Str0ng-pass-99@db/x",
                                     env="production", admin_token="a" * 20))


def test_dev_allows_defaults():
    check_production_config(Settings(database_url="sqlite://", env="development", admin_token="123"))


# --- валидация ссылок (защита от javascript: в админке) ---

@pytest.mark.parametrize("bad", ["javascript:alert(1)", "ftp://x.kz", "https://x y", "data:text/html,x"])
def test_link_scheme_rejected(client, bad):
    fid = upload(client).json()["id"]
    assert order_with(client, fid, link=bad).status_code == 422


def test_https_link_accepted(client):
    fid = upload(client).json()["id"]
    assert order_with(client, fid, link="https://open.spotify.com/track/abc").status_code == 201


# --- rate limit ---

def test_upload_rate_limited(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    ratelimit._hits.clear()
    try:
        codes = [upload(client).status_code for _ in range(31)]
    finally:
        monkeypatch.setattr(settings, "rate_limit_enabled", False)
    assert codes[0] == 200
    assert codes[-1] == 429


def test_order_rate_limited(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    ratelimit._hits.clear()
    fid = upload(client).json()["id"]
    try:
        codes = [order_with(client, fid).status_code for _ in range(11)]
    finally:
        monkeypatch.setattr(settings, "rate_limit_enabled", False)
    assert codes[9] == 201
    assert codes[10] == 429


# --- изображения ---

def test_pixel_bomb_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "max_image_pixels", 100)
    try:
        assert upload(client, size=(20, 20)).status_code == 413
    finally:
        monkeypatch.setattr(settings, "max_image_pixels", 60_000_000)


def test_upload_returns_dimensions(client, photo_bytes):
    r = client.post("/uploads", files={"file": ("p.jpg", photo_bytes((300, 200)), "image/jpeg")})
    assert r.json()["w"] == 300 and r.json()["h"] == 200


def test_exif_rotation_is_applied_to_dimensions(client):
    img = Image.new("RGB", (300, 200), (1, 2, 3))
    exif = img.getexif()
    exif[0x0112] = 6  # повернуто на 90°
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif.tobytes())
    r = client.post("/uploads", files={"file": ("r.jpg", buf.getvalue(), "image/jpeg")})
    assert (r.json()["w"], r.json()["h"]) == (200, 300)


def test_thumbnail_is_smaller_and_cached(client, photo_bytes):
    fid = client.post("/uploads", files={"file": ("p.jpg", photo_bytes(), "image/jpeg")}).json()["id"]
    r = client.get(f"/uploads/{fid}?w=300")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert max(Image.open(io.BytesIO(r.content)).size) <= 300
    path = os.path.join(settings.media_dir, "thumbs", f"{fid}_300.jpg")
    assert os.path.exists(path)


def test_thumbnail_width_validated(client):
    fid = upload(client).json()["id"]
    assert client.get(f"/uploads/{fid}?w=5").status_code == 422
    assert client.get(f"/uploads/{fid}?w=99999").status_code == 422


# --- очистка сирот ---

def test_orphan_upload_is_removed(client):
    fid = upload(client).json()["id"]
    path = find_file(fid, "originals")
    old = time.time() - 3 * 86400
    os.utime(path, (old, old))
    with SessionLocal() as db:
        removed = cleanup_orphans(db)
    assert removed >= 1
    assert not os.path.exists(path)


def test_referenced_upload_is_kept_even_if_old(client):
    fid = upload(client).json()["id"]
    assert order_with(client, fid).status_code == 201
    path = find_file(fid, "originals")
    old = time.time() - 3 * 86400
    os.utime(path, (old, old))
    with SessionLocal() as db:
        cleanup_orphans(db)
    assert os.path.exists(path)


def test_fresh_orphan_is_kept(client):
    fid = upload(client).json()["id"]
    with SessionLocal() as db:
        cleanup_orphans(db)
    assert find_file(fid, "originals") is not None


# --- админка ---

def test_receipt_download_for_admin(client):
    rid = client.post("/uploads/receipt", files={"file": ("c.pdf", b"%PDF-1.4 x", "application/pdf")}).json()["id"]
    fid = upload(client).json()["id"]
    oid = order_with(client, fid, receipt=rid).json()["id"]
    r = client.get(f"/admin/orders/{oid}/receipt", headers=ADMIN)
    assert r.status_code == 200 and r.content.startswith(b"%PDF-")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/admin/orders/{oid}/receipt").status_code == 422  # без токена


def test_receipt_404_when_absent(client):
    fid = upload(client).json()["id"]
    oid = order_with(client, fid).json()["id"]
    assert client.get(f"/admin/orders/{oid}/receipt", headers=ADMIN).status_code == 404


def test_admin_list_pagination(client):
    r = client.get("/admin/orders?limit=1&offset=0", headers=ADMIN)
    assert r.status_code == 200 and len(r.json()) <= 1
    assert client.get("/admin/orders?limit=0", headers=ADMIN).status_code == 422


def test_health_checks_database(client):
    assert client.get("/health").json() == {"ok": True}
