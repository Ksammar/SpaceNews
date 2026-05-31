"""
ORM-модели базы данных.

Таблицы:
  - Source: информационный источник (RSS-лента, сайт и т.д.)
  - Article: новостная статья, привязанная к источнику и категории
"""
import enum
from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Enum, ForeignKey, Boolean,
)
from sqlalchemy.orm import relationship

from app.database import Base


# ── Перечисление категорий ──────────────────────────────────────
class CategoryEnum(str, enum.Enum):
    """Три фиксированные категории новостей."""
    RUSSIA = "russia"          # Новости России
    SCIENCE = "science"        # Новости науки
    PRIVATE = "private"        # Частная космонавтика


# ── Источник ────────────────────────────────────────────────────
class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, unique=True)  # «Название»
    url = Column(String(500), nullable=False)                 # URL ленты / сайта
    source_type = Column(
        String(20), nullable=False, default="rss"
    )  # rss / html / api
    default_category = Column(
        Enum(CategoryEnum), nullable=True
    )  # основная категория источника (если есть)
    is_active = Column(Boolean, default=True)  # включён ли сбор

    # Связь «один ко многим»
    articles = relationship("Article", back_populates="source", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Source(id={self.id}, name='{self.name}')>"


# ── Новость ─────────────────────────────────────────────────────
class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)                # Заголовок
    url = Column(String(1000), nullable=False, unique=True)    # Ссылка на оригинал (дедупликация)
    summary = Column(Text, nullable=True)                       # Краткое описание
    body = Column(Text, nullable=True)                          # Полный текст (если удастся извлечь)
    image_url = Column(String(1000), nullable=True)             # URL изображения

    category = Column(
        Enum(CategoryEnum), nullable=False, index=True
    )  # Категория новости

    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    source = relationship("Source", back_populates="articles")

    published_at = Column(DateTime, nullable=True)   # Дата публикации в источнике
    created_at = Column(DateTime, default=datetime.utcnow)  # Дата добавления в БД

    def __repr__(self) -> str:
        return f"<Article(id={self.id}, title='{self.title[:40]}...')>"
