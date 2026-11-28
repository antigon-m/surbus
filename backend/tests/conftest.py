"""Общие фикстуры pytest и конфигурация приложения для тестов."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.services.analytics import clear_caches
from app.services.route import clear_geometry_cache


@pytest.fixture(autouse=True)
def _clear_analytics_cache() -> None:
    """Сбрасывать кэши статистики и геометрии маршрутов перед каждым тестом.

    Кэши живут в памяти процесса, а тесты используют разные базы SQLite с
    одинаковыми ключами. Без сброса тест мог бы получить результат,
    посчитанный по данным другого теста.
    """

    clear_caches()
    clear_geometry_cache()


@pytest.fixture
def anyio_backend() -> str:
    """Использовать asyncio для всех асинхронных тестов."""

    return "asyncio"


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    """Предоставить изолированную сессию БД в памяти для каждого теста.

    ``StaticPool`` сохраняет единственное соединение SQLite открытым, поэтому
    схема и данные видны каждой сессии, созданной для этого движка.
    """

    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as db_session:
        yield db_session

    await engine.dispose()


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """Предоставить HTTP-клиент, привязанный к приложению.

    Зависимость сессии уровня запроса заменяется тестовой сессией, чтобы
    данные, добавленные тестом, были видны эндпоинтам.
    """

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client

    app.dependency_overrides.pop(get_session, None)
