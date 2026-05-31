"""
CRUD-операции с базой данных.
Создание, чтение, проверка на дубликаты.
"""
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Article, Source, CategoryEnum


# ── Источники ───────────────────────────────────────────────────
def get_source_by_name(db: Session, name: str) -> Optional[Source]:
    """Найти источник по имени."""
    return db.query(Source).filter(Source.name == name).first()


def get_source_by_id(db: Session, source_id: int) -> Optional[Source]:
    """Найти источник по ID."""
    return db.query(Source).filter(Source.id == source_id).first()


def get_active_sources(db: Session) -> list[Source]:
    """Получить все активные источники."""
    return db.query(Source).filter(Source.is_active == True).all()


def create_source(db: Session, source_data: dict) -> Source:
    """Создать новый источник."""
    source = Source(**source_data)
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def seed_default_sources(db: Session):
    """Заполнение БД начальными источниками (если таблица пуста)."""
    if db.query(Source).count() > 0:
        return  # уже есть данные

    defaults = [
        {
            "name": "N+1 — Космос",
            "url": "https://nplus1.ru/rss/news/science",
            "source_type": "rss",
            "default_category": CategoryEnum.SCIENCE,
        },
        {
            "name": "РИА Новости — Космос",
            "url": "https://ria.ru/rss/space/",
            "source_type": "rss",
            "default_category": CategoryEnum.RUSSIA,
        },
        {
            "name": "Space.com",
            "url": "https://www.space.com/feeds/all",
            "source_type": "rss",
            "default_category": CategoryEnum.PRIVATE,
        },
        {
            "name": "Роскосмос",
            "url": "https://www.roscosmos.ru/press/",
            "source_type": "html",
            "default_category": CategoryEnum.RUSSIA,
        },
        {
            "name": "SpaceX — Blog",
            "url": "https://www.spacex.com/updates/",
            "source_type": "html",
            "default_category": CategoryEnum.PRIVATE,
        },
        {
            "name": "Phys.org — Space",
            "url": "https://phys.org/rss-feed/space-news/",
            "source_type": "rss",
            "default_category": CategoryEnum.SCIENCE,
        },
        {
            "name": "Inosmi — Космос",
            "url": "https://inosmi.ru/tag_kosmos/",
            "source_type": "html",
            "default_category": CategoryEnum.SCIENCE,
        },
    ]

    for s in defaults:
        db.add(Source(**s))
    db.commit()
    print(f"[Seed] Добавлено {len(defaults)} источников по умолчанию.")


# ── Статьи ──────────────────────────────────────────────────────
def article_exists(db: Session, url: str) -> bool:
    """Проверить, существует ли статья с таким URL (дедупликация)."""
    return db.query(Article).filter(Article.url == url).first() is not None


def create_article(db: Session, article_data: dict) -> Optional[Article]:
    """
    Создать статью. Если URL уже есть в БД — вернуть None (дедупликация).
    """
    if article_exists(db, article_data["url"]):
        return None

    article = Article(**article_data)
    db.add(article)
    db.commit()
    db.refresh(article)
    return article


def get_articles(
    db: Session,
    category: Optional[CategoryEnum] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Article], int]:
    """
    Получить список статей с фильтрацией и пагинацией.
    Возвращает (список статей, общее количество).
    """
    query = db.query(Article)

    if category:
        query = query.filter(Article.category == category)

    total = query.count()

    articles = (
        query
        .order_by(Article.published_at.desc().nullslast(), Article.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return articles, total


def get_article_by_id(db: Session, article_id: int) -> Optional[Article]:
    """Получить статью по ID."""
    return db.query(Article).filter(Article.id == article_id).first()


def get_latest_by_category(db: Session, category: CategoryEnum, limit: int = 5) -> list[Article]:
    """Получить последние N статей по категории (для фронтенда — 3 колонки)."""
    return (
        db.query(Article)
        .filter(Article.category == category)
        .order_by(Article.published_at.desc().nullslast(), Article.created_at.desc())
        .limit(limit)
        .all()
    )


def count_articles(db: Session) -> dict:
    """Статистика: общее количество + по категориям."""
    total = db.query(func.count(Article.id)).scalar()
    counts = {}
    for cat in CategoryEnum:
        counts[cat.value] = (
            db.query(func.count(Article.id))
            .filter(Article.category == cat)
            .scalar()
        )
    return {"total": total, "by_category": counts}


# ── Полнотекстовый поиск ────────────────────────────────────────
def search_articles(
    db: Session,
    query: str,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Article], int]:
    """
    Полнотекстовый поиск по статьям через FTS5.
    Возвращает (список статей, общее количество).
    """
    from sqlalchemy import text

    # Поиск через FTS5
    search_sql = text(
        "SELECT rowid FROM articles_fts WHERE articles_fts MATCH :query "
        "ORDER BY rank LIMIT :limit OFFSET :offset"
    )
    count_sql = text(
        "SELECT COUNT(*) FROM articles_fts WHERE articles_fts MATCH :query"
    )

    fts_query = " OR ".join(f'"{w}"' for w in query.split() if w.strip())

    total = db.execute(count_sql, {"query": fts_query}).scalar() or 0

    rows = db.execute(
        search_sql,
        {
            "query": fts_query,
            "limit": page_size,
            "offset": (page - 1) * page_size,
        },
    ).fetchall()

    article_ids = [row[0] for row in rows]

    if not article_ids:
        return [], 0

    # Загружаем статьи по найденным ID
    from sqlalchemy import case
    ordering = case(
        {id: idx for idx, id in enumerate(article_ids)},
        value=Article.id,
    )
    articles = (
        db.query(Article)
        .filter(Article.id.in_(article_ids))
        .order_by(ordering)
        .all()
    )

    return articles, total
