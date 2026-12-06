import io

from PIL import Image

from .conftest import ADMIN


def _photo(client):
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (120, 60, 200)).save(buf, "JPEG")
    return client.post("/uploads", files={"file": ("p.jpg", buf.getvalue(), "image/jpeg")}).json()["id"]


def _order(client, fid, carab, ref=None, receipt=None):
    body = {"full_name": "Тест Тестов", "post_office": "Алматы 1", "contact": "@tester",
            "ref": ref, "receipt_file_id": receipt,
            "kits": [{"name": "К", "copies": 1, "carabiner_id": carab, "charm_ids": [],
                      "crops": {"rect.front": {"file_id": fid, "x": 0, "y": 0, "z": 100, "iw": 400, "ih": 300}}}]}
    return client.post("/orders", json=body)


def _receipt(client):
    return client.post("/uploads/receipt", files={"file": ("c.pdf", b"%PDF-1.4 x", "application/pdf")}).json()["id"]


def _carab(client):
    return client.get("/catalog").json()["carabiners"][0]


def _stats(client, code):
    rows = client.get("/admin/referrers", headers=ADMIN).json()
    return next(r for r in rows if r["code"] == code)


def test_referrer_create_and_duplicate(client):
    assert client.post("/admin/referrers", headers=ADMIN,
                       json={"code": "blogger_ann", "name": "Анна"}).status_code == 201
    assert client.post("/admin/referrers", headers=ADMIN,
                       json={"code": "blogger_ann", "name": "Другая"}).status_code == 409


def test_referrer_code_format_validated(client):
    for bad in ["A B", "UPPER", "ab", "x" * 41, "с-кириллицей"]:
        assert client.post("/admin/referrers", headers=ADMIN,
                           json={"code": bad, "name": "x"}).status_code == 422


def test_order_is_attributed(client):
    client.post("/admin/referrers", headers=ADMIN, json={"code": "attr_one", "name": "A"})
    fid, carab = _photo(client), _carab(client)["id"]
    oid = _order(client, fid, carab, ref="attr_one").json()["id"]
    orders = client.get("/admin/orders", headers=ADMIN).json()
    assert next(o for o in orders if o["id"] == oid)["referrer_code"] == "attr_one"


def test_ref_is_case_insensitive(client):
    client.post("/admin/referrers", headers=ADMIN, json={"code": "case_ref", "name": "C"})
    fid, carab = _photo(client), _carab(client)["id"]
    oid = _order(client, fid, carab, ref="CASE_REF").json()["id"]
    orders = client.get("/admin/orders", headers=ADMIN).json()
    assert next(o for o in orders if o["id"] == oid)["referrer_code"] == "case_ref"


def test_unknown_ref_is_ignored_not_rejected(client):
    fid, carab = _photo(client), _carab(client)["id"]
    r = _order(client, fid, carab, ref="nobody_here")
    assert r.status_code == 201
    orders = client.get("/admin/orders", headers=ADMIN).json()
    assert next(o for o in orders if o["id"] == r.json()["id"])["referrer_code"] is None


def test_inactive_referrer_not_attributed(client):
    client.post("/admin/referrers", headers=ADMIN, json={"code": "off_ref", "name": "O"})
    rid = next(r for r in client.get("/admin/referrers", headers=ADMIN).json() if r["code"] == "off_ref")["id"]
    client.patch(f"/admin/referrers/{rid}", headers=ADMIN, json={"is_active": False})
    fid, carab = _photo(client), _carab(client)["id"]
    r = _order(client, fid, carab, ref="off_ref")
    orders = client.get("/admin/orders", headers=ADMIN).json()
    assert next(o for o in orders if o["id"] == r.json()["id"])["referrer_code"] is None


def test_stats_count_orders_paid_and_revenue(client):
    client.post("/admin/referrers", headers=ADMIN, json={"code": "stat_ref", "name": "S"})
    fid, carab_obj = _photo(client), _carab(client)
    carab = carab_obj["id"]
    _order(client, fid, carab, ref="stat_ref")                         # без чека
    paid = _order(client, fid, carab, ref="stat_ref", receipt=_receipt(client))  # с чеком
    _order(client, fid, carab)                                         # без реферала
    s = _stats(client, "stat_ref")
    assert s["orders"] == 2
    assert s["paid"] == 1
    assert s["revenue"] == paid.json()["total"]
    assert s["link"] == "/?ref=stat_ref"


def test_stats_for_referrer_without_orders_are_zero(client):
    client.post("/admin/referrers", headers=ADMIN, json={"code": "zero_ref", "name": "Z"})
    assert _stats(client, "zero_ref")["orders"] == 0
