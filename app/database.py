"""
Подключение к базе данных через SQLAlchemy 2.0.
"""
import logging

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False}  # нужно только для SQLite
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Базовый класс для всех ORM-моделей."""
    pass


def get_db():
    """Зависимость (dependency) для FastAPI — отдаёт сессию и закрывает после запроса."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Создание всех таблиц (вызывается при старте приложения)."""
    # Сначала создаём обычные таблицы
    Base.metadata.create_all(bind=engine)

    # Затем создаём FTS5 индекс для полнотекстового поиска (только SQLite)
    _init_fts_index(engine)


def _init_fts_index(engine):
    """Создаёт FTS5 виртуальную таблицу + триггеры для синхронизации."""
    try:
        with engine.connect() as conn:
            # Проверяем, существует ли уже FTS-таблица
            result = conn.execute(
                text("SELECT name FROM sqlite_master WHERE type='table' AND name='articles_fts'")
            )
            if result.fetchone():
                return  # уже создана

            # Создаём FTS5 виртуальную таблицу
            conn.execute(text(
                "CREATE VIRTUAL TABLE articles_fts USING fts5("
                "  title, summary, body,"
                "  content='articles',"
                "  content_rowid='id',"
                "  tokenize='porter unicode61'"
                ")"
            ))

            # Триггер на INSERT
            conn.execute(text(
                "CREATE TRIGGER articles_ai AFTER INSERT ON articles BEGIN "
                "  INSERT INTO articles_fts(rowid, title, summary, body) "
                "  VALUES (new.id, new.title, new.summary, new.body); "
                "END"
            ))

            # Триггер на DELETE
            conn.execute(text(
                "CREATE TRIGGER articles_ad AFTER DELETE ON articles BEGIN "
                "  INSERT INTO articles_fts(articles_fts, rowid, title, summary, body) "
                "  VALUES ('delete', old.id, old.title, old.summary, old.body); "
                "END"
            ))

            # Триггер на UPDATE
            conn.execute(text(
                "CREATE TRIGGER articles_au AFTER UPDATE ON articles BEGIN "
                "  INSERT INTO articles_fts(articles_fts, rowid, title, summary, body) "
                "  VALUES ('delete', old.id, old.title, old.summary, old.body); "
                "  INSERT INTO articles_fts(rowid, title, summary, body) "
                "  VALUES (new.id, new.title, new.summary, new.body); "
                "END"
            ))

            # Заполняем FTS уже существующими данными (если есть)
            conn.execute(text(
                "INSERT INTO articles_fts(rowid, title, summary, body) "
                "SELECT id, title, summary, body FROM articles"
            ))

            conn.commit()
            logger.info("✅ FTS5 индекс создан и заполнен.")

    except Exception as e:
        logger.warning(f"[FTS5] Не удалось создать FTS индекс (возможно, не SQLite): {e}")
