"""
Pydantic-схемы для API.
Определяют форму входящих/исходящих данных и валидацию.
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl

from app.models import CategoryEnum


# ── Источник ────────────────────────────────────────────────────
class SourceBase(BaseModel):
    name: str
    url: str
    source_type: str = "rss"
    default_category: Optional[CategoryEnum] = None
    is_active: bool = True


class SourceCreate(SourceBase):
    pass


class SourceRead(SourceBase):
    id: int

    model_config = {"from_attributes": True}


# ── Новость ─────────────────────────────────────────────────────
class ArticleBase(BaseModel):
    title: str
    url: str
    summary: Optional[str] = None
    body: Optional[str] = None
    image_url: Optional[str] = None
    category: CategoryEnum
    source_id: int
    published_at: Optional[datetime] = None


class ArticleCreate(ArticleBase):
    pass


class ArticleRead(ArticleBase):
    id: int
    created_at: datetime
    source: Optional[SourceRead] = None

    model_config = {"from_attributes": True}


class ArticleListResponse(BaseModel):
    """Пагинированный ответ для списка статей."""
    items: list[ArticleRead]
    total: int
    page: int
    page_size: int