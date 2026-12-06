import io

from PIL import Image

from .conftest import ADMIN


def upload(client, data, name="p.jpg", mime="image/jpeg", receipt=False):
    path = "/uploads/receipt" if receipt else "/uploads"
    return client.post(path, files={"file": (name, data, mime)})


def catalog(client):
    return client.get("/catalog").json()


def test_health(client):
    assert client.get("/health").json() == {"ok": True}


def test_catalog_seeded(client):
    c = catalog(client)
    assert len(c["carabiners"]) >= 1 and len(c["charms"]) >= 1


def test_upload_accepts_jpeg(client, photo_bytes):
    r = upload(client, photo_bytes())
    assert r.status_code == 200
    fid = r.json()["id"]
    assert len(fid) == 32
    assert client.get(f"/uploads/{fid}").status_code == 200


def test_upload_rejects_garbage(client):
    r = upload(client, b"not an image", name="x.jpg")
    assert r.status_code == 400


def test_upload_rejects_too_large(client):
    r = upload(client, b"0" * (15 * 1024 * 1024 + 10))
    assert r.status_code == 413


def test_upload_rejects_empty(client):
    assert upload(client, b"").status_code == 400


def test_upload_rejects_gif(client):
    buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buf, "GIF")
    assert upload(client, buf.getvalue(), name="a.gif", mime="image/gif").status_code == 400


def test_path_traversal_id_rejected(client):
    assert client.get("/uploads/..%2Fetc%2Fpasswd").status_code == 404
    assert client.get("/uploads/abc").status_code == 404


def _kit(carab, charms, fid, copies=1):
    crop = {"file_id": fid, "x": 10, "y": -20, "z": 150, "iw": 1200, "ih": 800}
    return {"name": "К1", "copies": copies, "carabiner_id": carab, "charm_ids": charms,
            "link": "https://t.me/x", "crops": {"rect.front": crop, "circle.1": crop}}


def test_order_price_is_computed_on_server(client, photo_bytes):
    fid = upload(client, photo_bytes()).json()["id"]
    c = catalog(client)
    carab = c["carabiners"][0]
    charm = c["charms"][0]
    body = {"full_name": "Иван Иванов", "post_office": "Алматы, 050000 отд. 12",
            "contact": "@ivan", "kits": [_kit(carab["id"], [charm["id"]], fid, copies=3)],
            # клиент пытается подсунуть свою цену, она должна игнорироваться
            "total": 1}
    r = client.post("/orders", json=body)
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["total"] == (carab["price"] + charm["price"]) * 3
    assert out["status"] == "new"


def test_order_with_receipt_is_paid(client, photo_bytes):
    fid = upload(client, photo_bytes()).json()["id"]
    rid = upload(client, b"%PDF-1.4 fake", name="c.pdf", mime="application/pdf", receipt=True).json()["id"]
    carab = catalog(client)["carabiners"][0]["id"]
    r = client.post("/orders", json={"full_name": "Анна Петрова", "post_office": "Шымкент, 160000",
                                      "contact": "+77001234567", "receipt_file_id": rid,
                                      "kits": [_kit(carab, [], fid)]})
    assert r.status_code == 201
    assert r.json()["status"] == "paid_receipt_attached"


def test_order_rejects_unknown_photo(client):
    carab = catalog(client)["carabiners"][0]["id"]
    r = client.post("/orders", json={"full_name": "Тест Тестов", "post_office": "Алматы 1",
                                      "contact": "@tester", "kits": [_kit(carab, [], "f" * 32)]})
    assert r.status_code == 400


def test_order_rejects_unknown_carabiner(client, photo_bytes):
    fid = upload(client, photo_bytes()).json()["id"]
    r = client.post("/orders", json={"full_name": "Тест Тестов", "post_office": "Алматы 1",
                                      "contact": "@tester", "kits": [_kit(999999, [], fid)]})
    assert r.status_code == 400


def test_order_validation_limits(client):
    carab = catalog(client)["carabiners"][0]["id"]
    bad = {"full_name": "Тест Тестов", "post_office": "Алматы 1", "contact": "@tester",
           "kits": [{"name": "К", "copies": 101, "carabiner_id": carab, "crops": {}}]}
    assert client.post("/orders", json=bad).status_code == 422
    empty = {"full_name": "Тест Тестов", "post_office": "Алматы 1", "contact": "@tester", "kits": []}
    assert client.post("/orders", json=empty).status_code == 422


def test_crop_values_are_clamped(client, photo_bytes):
    fid = upload(client, photo_bytes()).json()["id"]
    carab = catalog(client)["carabiners"][0]["id"]
    kit = _kit(carab, [], fid)
    kit["crops"]["rect.front"].update({"x": 999, "z": 50})
    oid = client.post("/orders", json={"full_name": "Тест Тестов", "post_office": "Алматы 1",
                                        "contact": "@tester", "kits": [kit]}).json()["id"]
    d = client.get(f"/admin/orders/{oid}", headers=ADMIN).json()
    crop = d["kits"][0]["crops"]["rect.front"]
    assert crop["x"] == 100 and crop["z"] == 100


def test_admin_requires_token(client):
    assert client.get("/admin/orders").status_code == 422  # заголовок обязателен
    assert client.get("/admin/orders", headers={"X-Admin-Token": "wrong"}).status_code == 401


def test_admin_lists_orders(client):
    r = client.get("/admin/orders", headers=ADMIN)
    assert r.status_code == 200 and isinstance(r.json(), list)


def test_admin_print_download_rect_spread(client, photo_bytes):
    fid = upload(client, photo_bytes()).json()["id"]
    carab = catalog(client)["carabiners"][0]["id"]
    oid = client.post("/orders", json={"full_name": "Тест Тестов", "post_office": "Алматы 1",
                                        "contact": "@tester", "kits": [_kit(carab, [], fid)]}).json()["id"]
    r = client.get(f"/admin/orders/{oid}/files/0/rect.front?mode=print", headers=ADMIN)
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    img = Image.open(io.BytesIO(r.content))
    # развёртка 96x36 мм при 300 dpi
    assert img.size == (1134, 425)


def test_admin_print_download_circle_has_alpha(client, photo_bytes):
    fid = upload(client, photo_bytes()).json()["id"]
    carab = catalog(client)["carabiners"][0]["id"]
    oid = client.post("/orders", json={"full_name": "Тест Тестов", "post_office": "Алматы 1",
                                        "contact": "@tester", "kits": [_kit(carab, [], fid)]}).json()["id"]
    r = client.get(f"/admin/orders/{oid}/files/0/circle.1?mode=print", headers=ADMIN)
    img = Image.open(io.BytesIO(r.content))
    assert img.mode == "RGBA"
    assert img.getpixel((0, 0))[3] == 0          # угол прозрачный
    assert img.getpixel((img.width // 2, img.height // 2))[3] == 255


def test_admin_original_download(client, photo_bytes):
    data = photo_bytes()
    fid = upload(client, data).json()["id"]
    carab = catalog(client)["carabiners"][0]["id"]
    oid = client.post("/orders", json={"full_name": "Тест Тестов", "post_office": "Алматы 1",
                                        "contact": "@tester", "kits": [_kit(carab, [], fid)]}).json()["id"]
    r = client.get(f"/admin/orders/{oid}/files/0/rect.front?mode=original", headers=ADMIN)
    assert r.status_code == 200
    assert Image.open(io.BytesIO(r.content)).size == (1200, 800)


def test_admin_download_missing_slot_404(client, photo_bytes):
    fid = upload(client, photo_bytes()).json()["id"]
    carab = catalog(client)["carabiners"][0]["id"]
    oid = client.post("/orders", json={"full_name": "Тест Тестов", "post_office": "Алматы 1",
                                        "contact": "@tester", "kits": [_kit(carab, [], fid)]}).json()["id"]
    assert client.get(f"/admin/orders/{oid}/files/0/circle.2?mode=print", headers=ADMIN).status_code == 404


def test_status_change_and_validation(client, photo_bytes):
    fid = upload(client, photo_bytes()).json()["id"]
    carab = catalog(client)["carabiners"][0]["id"]
    oid = client.post("/orders", json={"full_name": "Тест Тестов", "post_office": "Алматы 1",
                                        "contact": "@tester", "kits": [_kit(carab, [], fid)]}).json()["id"]
    assert client.patch(f"/admin/orders/{oid}/status?status=done", headers=ADMIN).json()["status"] == "done"
    # неизвестный статус не должен записываться в БД
    assert client.patch(f"/admin/orders/{oid}/status?status=bogus", headers=ADMIN).status_code == 422


def test_catalog_admin_crud_and_photo(client, photo_bytes):
    r = client.post("/admin/catalog", headers=ADMIN,
                    json={"kind": "charm", "name": "Тест-подвес", "price": 700})
    assert r.status_code == 201
    iid = r.json()["id"]
    r = client.patch(f"/admin/catalog/{iid}", headers=ADMIN, json={"price": 750})
    assert r.json()["price"] == 750
    r = client.post(f"/admin/catalog/{iid}/photo", headers=ADMIN,
                    files={"file": ("p.jpg", photo_bytes(), "image/jpeg")})
    assert r.status_code == 200
    url = r.json()["photo_url"]
    assert client.get(url.replace("/api", "")).status_code == 200
    # скрытие, а не удаление
    client.delete(f"/admin/catalog/{iid}", headers=ADMIN)
    assert all(i["id"] != iid for i in catalog(client)["charms"])
    assert any(i["id"] == iid for i in client.get("/admin/catalog", headers=ADMIN).json())
