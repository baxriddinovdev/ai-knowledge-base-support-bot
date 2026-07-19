"""
database/db.py — Ma'lumotlar bazasi ulanishi va sessiya boshqaruvi.

SQLite: connect_args={"check_same_thread": False} — threading cheklovi olib tashlanadi.
PostgreSQL: faqat DATABASE_URL ni o'zgartirish yetarli, kod o'zgarmaydi.

Audit tuzatishi: `text` unused import olib tashlandi.
"""

import logging
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from config import DATABASE_URL
from database.models import Base

logger = logging.getLogger(__name__)


def _get_engine():
    """
    Database engine yaratadi.
    SQLite va PostgreSQL uchun turli sozlamalar ishlatiladi.
    """
    if DATABASE_URL.startswith("sqlite"):
        # data/ papkasini yaratish (Railway'da /app/data/ Volume)
        db_path_str = DATABASE_URL.replace("sqlite:///", "")
        if db_path_str and not db_path_str.startswith(":"):
            db_dir = Path(db_path_str).parent
            db_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"SQLite data directory: {db_dir.resolve()}")

        engine = create_engine(
            DATABASE_URL,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool if ":memory:" in DATABASE_URL else None,
            echo=False,
        )

        # SQLite WAL mode — concurrent read/write uchun
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_conn, connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    else:
        # PostgreSQL
        engine = create_engine(
            DATABASE_URL,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            echo=False,
        )

    return engine


engine = _get_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def create_tables() -> None:
    """Barcha jadvallarni yaratadi (agar mavjud bo'lmasa)."""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Ma'lumotlar bazasi jadvallari muvaffaqiyatli yaratildi.")
        # Migratsiya: mavjud jadvallarga yangi ustunlar qo'shish
        _run_migrations()
    except Exception as e:
        logger.error(f"Jadval yaratishda xato: {e}")
        raise


def _run_migrations() -> None:
    """Mavjud bazaga yangi ustunlarni qo'shish (Alembic o'rniga)."""
    from sqlalchemy import inspect, text
    try:
        insp = inspect(engine)
        # orders jadvaliga phone_number ustuni
        if "orders" in insp.get_table_names():
            columns = [c["name"] for c in insp.get_columns("orders")]
            if "phone_number" not in columns:
                with engine.begin() as conn:
                    conn.execute(text("ALTER TABLE orders ADD COLUMN phone_number VARCHAR(20)"))
                logger.info("Migratsiya: orders.phone_number ustuni qo'shildi.")
    except Exception as e:
        logger.warning(f"Migratsiya xatosi (kritik emas): {e}")


def get_db():
    """FastAPI dependency injection uchun DB sessiyasi."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class get_sync_session:
    """
    Aiogram handler'lar uchun context manager sessiya.

    Ishlatilishi:
        with get_sync_session() as db:
            result = db.query(...)
    """

    def __enter__(self) -> Session:
        self.db = SessionLocal()
        return self.db

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is not None:
                self.db.rollback()
        finally:
            self.db.close()
