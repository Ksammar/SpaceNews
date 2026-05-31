"""
Шаг 5: HTML-страницы (фронтенд).

Рендеринг страниц через Jinja2 + TailwindCSS.
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from jinja2 import Environment, FileSystemLoader

from app.database import get_db
from app.crud import get_latest_by_category, get_articles, count_articles
from app.models import CategoryEnum

# Загружаем шаблоны напрямую — без Starlette TemplateResponse (Jinja2 LRUCache issue)
_loader = FileSystemLoader("app/templates")
_templates = Environment(loader=_loader, auto_reload=True)

router = APIRouter(tags=["Pages"])


def _render(name: str, **context) -> HTMLResponse:
    """Рендеринг HTML-шаблона без LRU-кэша (fix для Python 3.14)."""
    template = _templates.get_template(name)
    html = template.render(**context)
    return HTMLResponse(content=html)


@router.get("/")
def index(request: Request, db: Session = Depends(get_db)):
    """Главная страница: 3 колонки (Россия, Наука, Частный космос)."""
    russia_news = get_latest_by_category(db, CategoryEnum.RUSSIA, limit=5)
    science_news = get_latest_by_category(db, CategoryEnum.SCIENCE, limit=5)
    private_news = get_latest_by_category(db, CategoryEnum.PRIVATE, limit=5)
    stats = count_articles(db)

    return _render(
        "index.html",
        request=request,
        russia_news=russia_news,
        science_news=science_news,
        private_news=private_news,
        stats=stats,
        active_category=None,
    )


@router.get("/category/{category_name}")
def category_page(
    request: Request,
    category_name: str,
    db: Session = Depends(get_db),
):
    """Страница одной категории — все новости конкретной категории."""
    try:
        category = CategoryEnum(category_name)
    except ValueError:
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/", status_code=302)

    articles, total = get_articles(db, category=category, page=1, page_size=50)

    category_labels = {
        "russia": "🚀 Новости России",
        "science": "🔬 Новости науки",
        "private": "🏢 Частная космонавтика",
    }

    return _render(
        "category.html",
        request=request,
        articles=articles,
        total=total,
        category=category,
        category_name=category_name,
        category_label=category_labels.get(category_name, category_name),
        stats=count_articles(db),
    )