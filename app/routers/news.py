"""
Шаг 4: API-эндпоинты (API маршруты).

Эндпоинты:
  - GET  /api/news              — список новостей (с пагинацией)
  - GET  /api/news?category=    — фильтр по категории
  - GET  /api/news/{id}         — конкретная новость по ID
  - POST /api/news/parse        — ручной запуск парсера (для админа)
  - GET  /api/stats             — статистика (количество по категориям)
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.crud import get_articles, get_article_by_id, count_articles
from app.models import CategoryEnum
from app.schemas import ArticleRead, ArticleListResponse
from app.scheduler import trigger_manual_parse

router = APIRouter(prefix="/api/news", tags=["News API"])


@router.get("", response_model=ArticleListResponse)
def list_news(
    category: Optional[CategoryEnum] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
):
    """
    Получить список последних новостей.

    Параметры:
      - category: фильтр по одной из 3 категорий (russia / science / private)
      - page: номер страницы (начинается с 1)
      - page_size: количество новостей на странице
    """
    articles, total = get_articles(db, category=category, page=page, page_size=page_size)
    return ArticleListResponse(
        items=articles,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats")
def news_stats(db: Session = Depends(get_db)):
    """
    Статистика: общее количество новостей + по категориям.
    """
    stats = count_articles(db)
    return stats


@router.get("/{article_id}", response_model=ArticleRead)
def get_news(article_id: int, db: Session = Depends(get_db)):
    """
    Получить конкретную новость по ID.
    """
    article = get_article_by_id(db, article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Новость не найдена")
    return article


@router.post("/parse")
def parse_now(db: Session = Depends(get_db)):
    """
    Ручной запуск агрегации новостей (для админа).
    Запускает парсинг всех источников в фоне.
    """
    result = trigger_manual_parse()
    return result
