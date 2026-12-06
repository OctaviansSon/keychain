from pydantic_settings import BaseSettings

WEAK_TOKENS = {"", "123", "change_me", "change_me_admin_token"}


class Settings(BaseSettings):
    database_url: str
    admin_token: str = "123"
    media_dir: str = "/data/media"
    env: str = "development"  # development | production
    rate_limit_enabled: bool = True
    max_image_pixels: int = 60_000_000  # ~60 МП, защита от «бомб»
    orphan_ttl_hours: int = 24  # сколько хранить неиспользованные загрузки
    public_url: str = "http://localhost:8080"
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    google_sheet_id: str = ""
    google_sa_file: str = ""  # путь к JSON сервисного аккаунта
    outbox_max_attempts: int = 8

    @property
    def is_production(self) -> bool:
        return self.env == "production"


def check_production_config(s: Settings) -> None:
    """В production не даём стартовать с дефолтными секретами."""
    if not s.is_production:
        return
    if s.admin_token in WEAK_TOKENS or len(s.admin_token) < 16:
        raise RuntimeError("ADMIN_TOKEN в production: минимум 16 символов, не «123»")
    if ":123@" in s.database_url or "change_me" in s.database_url:
        raise RuntimeError("DATABASE_URL в production содержит дефолтный пароль")


settings = Settings()
