# 🛰️ SpaceNews — Агрегатор космических новостей

Автоматический агрегатор новостей о космонавтике, распределённый по трём категориям:
- 🚀 **Новости России** — Роскосмос, Байконур, Восточный, Ангара
- 🔬 **Новости науки** — астрофизика, телескопы, исследования планет
- 🏢 **Частная космонавтика** — SpaceX, Rocket Lab, SR Space и др.

## Технологический стек

| Компонент | Технология |
|-----------|-----------|
| Бэкенд | FastAPI (Python) |
| БД | SQLite (разработка) / PostgreSQL (продакшен) |
| ORM | SQLAlchemy 2.0 |
| Парсеры | feedparser + httpx + BeautifulSoup4 |
| Классификатор | Rule-based + OpenAI (опционально) |
| Планировщик | APScheduler |
| Фронтенд | Jinja2 + TailwindCSS (CDN) |
| API Docs | Swagger / ReDoc (`/docs`) |

## Быстрый старт

### 1. Установка зависимостей

```bash
# Создать виртуальное окружение
python -m venv venv

# Активировать (Windows)
venv\Scripts\activate

# Активировать (macOS/Linux)
source venv/bin/activate

# Установить зависимости
pip install -r requirements.txt
```

### 2. Запуск

```bash
# Запуск приложения
python -m app.main

# Или через uvicorn
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Открыть в браузере

- **Главная страница:** http://127.0.0.1:8000
- **API Docs (Swagger):** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc
- **Health check:** http://127.0.0.1:8000/health

### 4. Сбор новостей

- **Автоматически:** каждые 2 часа (настраивается в `.env`)
- **Вручную:** кнопка «Собрать новости» на главной или `POST /api/news/parse`

## API эндпоинты

| Метод | Путь | Описание |
|-------|------|----------|
| `GET` | `/api/news` | Список новостей (пагинация: `?page=1&page_size=20`) |
| `GET` | `/api/news?category=russia` | Фильтр по категории (`russia`/`science`/`private`) |
| `GET` | `/api/news/{id}` | Конкретная новость по ID |
| `POST` | `/api/news/parse` | Ручной запуск агрегации |
| `GET` | `/health` | Проверка работоспособности |

## Настройка (файл `.env`)

```env
# База данных (SQLite по умолчанию)
DATABASE_URL=sqlite:///./spacenews.db

# Интервал сбора новостей (в минутах)
PARSE_INTERVAL_MINUTES=120

# OpenAI (опционально — для AI-классификации и суммаризации)
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
```

## Структура проекта

```
SpaceNews/
├── app/
│   ├── main.py            # Точка входа FastAPI
│   ├── config.py          # Настройки
│   ├── database.py        # SQLAlchemy engine + сессии
│   ├── models.py          # ORM-модели: Article, Source, CategoryEnum
│   ├── schemas.py         # Pydantic-схемы для API
│   ├── crud.py            # Операции с БД
│   ├── classifier.py      # Классификатор новостей (rule-based + OpenAI)
│   ├── scheduler.py       # APScheduler (автозапуск парсера)
│   ├── parsers/
│   │   ├── rss_parser.py  # Парсер RSS-лент
│   │   └── html_parser.py # Парсер HTML-страниц
│   ├── services/
│   │   └── aggregator.py  # Агрегатор: парсинг → классификация → сохранение
│   ├── routers/
│   │   ├── news.py        # API: /api/news
│   │   └── pages.py       # HTML: /, /category/{name}
│   └── templates/
│       ├── base.html           # Базовый шаблон (TailwindCSS)
│       ├── index.html          # Главная: 3 колонки
│       ├── category.html       # Страница категории
│       └── partials/
│           └── _article_card.html  # Карточка новости
├── requirements.txt
├── .gitignore
└── README.md
```

## Источники (по умолчанию)

| Источник | Тип | Категория |
|----------|-----|-----------|
| N+1 — Космос | RSS | Наука |
| РИА Новости — Космос | RSS | Россия |
| Space.com | RSS | Частный |
| Роскосмос | HTML | Россия |
| SpaceX — Blog | HTML | Частный |
| Phys.org — Space | RSS | Наука |

## AI-функции (опционально)

Для включения AI-классификации и суммаризации добавьте в `.env`:

```env
OPENAI_API_KEY=sk-your-openai-api-key
```

Без ключа работают rule-based классификатор и парсеры — все основные функции доступны.
