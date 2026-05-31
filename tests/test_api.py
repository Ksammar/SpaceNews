"""
Тесты API-эндпоинтов SpaceNews.

Используем TestClient от FastAPI для интеграционных тестов.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, engine, SessionLocal, init_db
from app.crud import seed_default_sources


@pytest.fixture(autouse=True)
def setup_db():
    """Создаём таблицы перед каждым тестом (in-memory SQLite)."""
    # Переключаем БД на in-memory
    from app.config import settings
    settings.DATABASE_URL = "sqlite:///./test_spacenews.db"
    
    # Пересоздаём engine
    from app.database import engine as db_engine
    Base.metadata.create_all(bind=db_engine)
    
    db = SessionLocal()
    seed_default_sources(db)
    db.close()
    
    yield
    
    # Чистим после тестов
    Base.metadata.drop_all(bind=db_engine)


@pytest.fixture
def client():
    """TestClient для FastAPI приложения."""
    return TestClient(app)


def test_health_check(client):
    """GET /health — проверка работоспособности."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "SpaceNews" in data["app"]


def test_index_page(client):
    """GET / — главная страница загружается."""
    response = client.get("/")
    assert response.status_code == 200
    assert "SpaceNews" in response.text


def test_category_page_russia(client):
    """GET /category/russia — страница категории."""
    response = client.get("/category/russia")
    assert response.status_code == 200
    assert "Новости России" in response.text


def test_category_page_science(client):
    """GET /category/science — страница категории."""
    response = client.get("/category/science")
    assert response.status_code == 200
    assert "Новости науки" in response.text


def test_category_page_private(client):
    """GET /category/private — страница категории."""
    response = client.get("/category/private")
    assert response.status_code == 200
    assert "Частная космонавтика" in response.text


def test_category_page_invalid(client):
    """GET /category/invalid — редирект на главную."""
    response = client.get("/category/invalid", follow_redirects=False)
    assert response.status_code == 302


def test_api_news_list(client):
    """GET /api/news — список новостей (пока пустой)."""
    response = client.get("/api/news")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] == 0
    assert len(data["items"]) == 0


def test_api_news_list_with_category(client):
    """GET /api/news?category=russia — фильтр по категории."""
    response = client.get("/api/news?category=russia")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0


def test_api_news_stats(client):
    """GET /api/news/stats — статистика."""
    response = client.get("/api/news/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "by_category" in data
    assert data["total"] == 0


def test_api_parse_endpoint(client):
    """POST /api/news/parse — ручной запуск парсера."""
    response = client.post("/api/news/parse")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "started"


def test_api_news_not_found(client):
    """GET /api/news/999 — несуществующая новость."""
    response = client.get("/api/news/999")
    assert response.status_code == 404


def test_index_page_has_parse_button(client):
    """На главной есть кнопка «Собрать новости»."""
    response = client.get("/")
    assert response.status_code == 200
    assert "Собрать новости" in response.text


def test_index_page_shows_stats(client):
    """На главной отображается статистика."""
    response = client.get("/")
    assert response.status_code == 200
    assert "новостей" in response.text


def test_category_page_shows_total(client):
    """На странице категории отображается количество новостей."""
    response = client.get("/category/science")
    assert response.status_code == 200
    assert "Найдено: 0 новостей" in response.text