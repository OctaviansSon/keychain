import io
import os
import sys
import tempfile

# Тесты идут на SQLite и временную папку, Postgres не нужен
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["MEDIA_DIR"] = os.path.join(_tmp, "media")
os.environ["ADMIN_TOKEN"] = "123"
os.environ["RATE_LIMIT_ENABLED"] = "false"  # в тестах лимиты выключаем, включаем точечно
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def photo_bytes():
    def make(size=(1200, 800), fmt="JPEG"):
        img = Image.new("RGB", size)
        px = img.load()
        for x in range(size[0]):
            for y in range(0, size[1]):
                px[x, y] = (x % 256, y % 256, 128)
        buf = io.BytesIO()
        img.save(buf, fmt)
        return buf.getvalue()
    return make


ADMIN = {"X-Admin-Token": "123"}
