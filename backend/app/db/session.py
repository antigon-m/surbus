"""Асинхронный движок SQLAlchemy и управление сессиями."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.SQL_ECHO,
    pool_pre_ping=True,
)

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
