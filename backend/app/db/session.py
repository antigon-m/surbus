"""Асинхронный движок SQLAlchemy и управление сессиями."""

from collections.abc import AsyncIterator

from sqlalchemy import event
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import ConnectionPoolEntry

from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.SQL_ECHO,
    pool_pre_ping=True,
)


def _enable_sqlite_foreign_keys(
    dbapi_connection: DBAPIConnection,
    _connection_record: ConnectionPoolEntry,
) -> None:
    """Включить проверку внешних ключей для каждого соединения SQLite.

    SQLite игнорирует ``ON DELETE CASCADE`` и прочие внешние ключи, пока не
    выполнена команда ``PRAGMA foreign_keys=ON``, причём настройка действует
    только в рамках соединения. Без неё удаление родительской записи оставляло
    бы «осиротевшие» строки.
    """

    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


if engine.dialect.name == "sqlite":
    event.listen(engine.sync_engine, "connect", _enable_sqlite_foreign_keys)

async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Предоставить сессию БД на время запроса.

    Используется как зависимость FastAPI. Сессия автоматически закрывается по
    завершении запроса; за фиксацию изменений отвечает сервисный слой.
    """

    async with async_session_factory() as session:
        yield session
