"""Тесты настроек приложения."""

import pytest
from sqlalchemy import create_engine, event, text

from app.core.config import BACKEND_DIR, Settings
from app.db.session import _enable_sqlite_foreign_keys


def test_controller_settings_can_be_overridden_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SURBUS_CONTROLLER__ID", "77")
    monkeypatch.setenv("SURBUS_CONTROLLER__REG", "86003")
    monkeypatch.setenv("SURBUS_CONTROLLER__T", "custom-token")

    settings = Settings()

    assert settings.CONTROLLER.id == 77
    assert settings.CONTROLLER.reg == 86003
    assert settings.CONTROLLER.t == "custom-token"
    assert settings.CONTROLLER.type == "Api10CommonController"


def test_relative_sqlite_url_is_resolved_from_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Относительный путь SQLite не зависит от текущего каталога процесса."""

    monkeypatch.setenv("SURBUS_DATABASE_URL", "sqlite+aiosqlite:///./relative.db")
    monkeypatch.chdir("/")

    settings = Settings()

    expected = f"sqlite+aiosqlite:///{BACKEND_DIR / 'relative.db'}"
    assert expected == settings.DATABASE_URL


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://user:pass@host:5432/surbus",
        "sqlite+aiosqlite://",
        "sqlite+aiosqlite:///:memory:",
        "sqlite+aiosqlite:////tmp/absolute.db",
        "sqlite+aiosqlite:///file:memdb1?mode=memory&cache=shared",
    ],
)
def test_non_relative_database_urls_are_kept(
    monkeypatch: pytest.MonkeyPatch,
    url: str,
) -> None:
    monkeypatch.setenv("SURBUS_DATABASE_URL", url)

    resolved = Settings().DATABASE_URL
    assert resolved == url


def test_sqlite_foreign_keys_are_enabled() -> None:
    """PRAGMA включается на уровне соединения, иначе каскады не работают."""

    engine = create_engine("sqlite://")
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    try:
        with engine.connect() as connection:
            assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
    finally:
        engine.dispose()
