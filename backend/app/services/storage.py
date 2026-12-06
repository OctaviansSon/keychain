import glob
import io
import os
import re
import uuid

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps

from ..config import settings

MAX_BYTES = 15 * 1024 * 1024
IMAGE_EXT = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def valid_id(file_id: str | None) -> bool:
    return bool(file_id and _ID_RE.match(file_id))


def ensure_dir(sub: str) -> str:
    path = os.path.join(settings.media_dir, sub)
    os.makedirs(path, exist_ok=True)
    return path


def find_file(file_id: str, sub: str) -> str | None:
    if not valid_id(file_id):
        return None
    matches = glob.glob(os.path.join(ensure_dir(sub), f"{file_id}.*"))
    return matches[0] if matches else None


async def read_upload(file: UploadFile) -> bytes:
    data = await file.read(MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, "Пустой файл")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Файл больше 15 МБ")
    return data


def _inspect(data: bytes) -> tuple[str, int, int]:
    """Проверяет формат и размер. Возвращает размер с учётом EXIF-поворота,
    так же как его показывает браузер при кадрировании."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format
            if img.width * img.height > settings.max_image_pixels:
                raise HTTPException(413, "Слишком большое изображение")
            oriented = ImageOps.exif_transpose(img)
            w, h = oriented.size
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Повреждённый файл")
    if fmt not in IMAGE_EXT:
        raise HTTPException(400, "Поддерживаются JPG, PNG, WEBP")
    return fmt, w, h


def save_image(data: bytes, sub: str = "originals") -> dict:
    fmt, w, h = _inspect(data)
    file_id = uuid.uuid4().hex
    path = os.path.join(ensure_dir(sub), f"{file_id}.{IMAGE_EXT[fmt]}")
    with open(path, "wb") as f:
        f.write(data)
    return {"id": file_id, "w": w, "h": h}


def save_receipt(data: bytes) -> str:
    if data[:5] == b"%PDF-":
        file_id = uuid.uuid4().hex
        with open(os.path.join(ensure_dir("receipts"), f"{file_id}.pdf"), "wb") as f:
            f.write(data)
        return file_id
    return save_image(data, "receipts")["id"]


def thumbnail(src: str, file_id: str, width: int) -> str:
    """Уменьшенная копия для превью. Кэшируется на диске, пересчёт только один раз."""
    out = os.path.join(ensure_dir("thumbs"), f"{file_id}_{width}.jpg")
    if os.path.exists(out):
        return out
    with Image.open(src) as img:
        small = ImageOps.exif_transpose(img).convert("RGB")
    small.thumbnail((width, width), Image.LANCZOS)
    tmp = out + ".tmp"
    small.save(tmp, "JPEG", quality=85, optimize=True, progressive=True)
    os.replace(tmp, out)
    return out
