import re

from pydantic import BaseModel, Field, field_validator

_URL = re.compile(r"^https?://\S+$", re.IGNORECASE)


class KitIn(BaseModel):
    name: str = Field("Комплект №1", max_length=200)
    copies: int = Field(1, ge=1, le=100)
    carabiner_id: int | None = None
    charm_ids: list[int] = Field(default_factory=list, max_length=20)
    link: str | None = Field(None, max_length=500)
    crops: dict[str, dict] = Field(default_factory=dict)

    @field_validator("link")
    @classmethod
    def check_link(cls, v: str | None) -> str | None:
        # Ссылка попадает в админку как href, поэтому только http(s)
        if not v or not v.strip():
            return None
        v = v.strip()
        if not _URL.match(v):
            raise ValueError("Ссылка должна начинаться с http:// или https:// и не содержать пробелов")
        return v


class OrderIn(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    post_office: str = Field(..., min_length=2, max_length=300)
    contact: str = Field(..., min_length=3, max_length=200)
    comment: str | None = Field(None, max_length=2000)
    receipt_file_id: str | None = None
    ref: str | None = Field(None, max_length=40)
    kits: list[KitIn] = Field(..., min_length=1, max_length=20)


class CatalogItemIn(BaseModel):
    kind: str = Field(..., pattern="^(carabiner|charm)$")
    name: str = Field(..., max_length=200)
    price: int = Field(0, ge=0)
    photo_url: str | None = None
    sort_order: int = 0
    is_visible: bool = True


class CatalogItemPatch(BaseModel):
    kind: str | None = Field(None, pattern="^(carabiner|charm)$")
    name: str | None = Field(None, max_length=200)
    price: int | None = Field(None, ge=0)
    sort_order: int | None = None
    is_visible: bool | None = None


class ReferrerIn(BaseModel):
    code: str = Field(..., pattern=r"^[a-z0-9_-]{3,40}$")
    name: str = Field(..., min_length=1, max_length=200)


class ReferrerPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    is_active: bool | None = None
