import httpx

from ..config import settings


class SendError(Exception):
    pass


def send_telegram(payload: dict) -> str:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        return "skipped"
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    r = httpx.post(url, json={"chat_id": settings.telegram_chat_id, "text": payload["text"]}, timeout=10)
    if r.status_code == 429:
        raise SendError(f"telegram rate limit: {r.text[:200]}")
    if r.status_code != 200 or not r.json().get("ok"):
        raise SendError(f"telegram {r.status_code}: {r.text[:200]}")
    return "ok"


def send_sheets(payload: dict) -> str:
    if not settings.google_sheet_id or not settings.google_sa_file:
        return "skipped"
    import gspread  # импорт здесь, чтобы API не зависел от Google-библиотек

    try:
        gc = gspread.service_account(filename=settings.google_sa_file)
        ws = gc.open_by_key(settings.google_sheet_id).sheet1
        # RAW: Google не должен интерпретировать значения как формулы
        ws.append_rows(payload["rows"], value_input_option="RAW")
    except Exception as e:  # сетевые и API-ошибки считаем повторяемыми
        raise SendError(f"sheets: {e}") from e
    return "ok"


SENDERS = {"telegram": send_telegram, "sheets": send_sheets}
