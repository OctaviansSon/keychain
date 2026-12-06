from PIL import Image, ImageDraw, ImageOps

PX_PER_MM = 300 / 25.4  # печать 300 dpi
TARGETS_MM = {"square": (40, 40), "rect": (96, 36), "circle": (38, 38)}


def slot_kind(slot: str) -> str:
    # "square.front.1" -> "square", "circle.2" -> "circle"
    return slot.split(".")[0]


def target_px(kind: str) -> tuple[int, int]:
    w, h = TARGETS_MM[kind]
    return round(w * PX_PER_MM), round(h * PX_PER_MM)


def crop_for_print(src_path: str, kind: str, x: float, y: float, z: float) -> Image.Image:
    """Cover-обрезка: X/Y в диапазоне -100..100, Z в 100..300 %.
    Та же логика, что и в превью фронта (lib/crop.ts), поэтому кадр совпадает."""
    img = ImageOps.exif_transpose(Image.open(src_path)).convert("RGB")
    tw, th = target_px(kind)
    scale = max(tw / img.width, th / img.height) * (z / 100)
    rw, rh = img.width * scale, img.height * scale
    max_dx = max(0.0, (rw - tw) / 2)
    max_dy = max(0.0, (rh - th) / 2)
    cx = rw / 2 - (x / 100) * max_dx - tw / 2
    cy = rh / 2 - (y / 100) * max_dy - th / 2
    resized = img.resize((round(rw), round(rh)), Image.LANCZOS)
    return resized.crop((round(cx), round(cy), round(cx) + tw, round(cy) + th))


def circle_mask(img: Image.Image) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, img.size[0] - 1, img.size[1] - 1), fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out
