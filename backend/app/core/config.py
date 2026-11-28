"""Конфигурация приложения.

Все значения можно переопределить переменными окружения с префиксом
``SURBUS_`` (например, ``SURBUS_DATABASE_URL``). Для вложенных параметров
используется разделитель из двух подчёркиваний (например,
``SURBUS_CONTROLLER__T``).
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Каталог ``backend`` (родитель ``app``): от него отсчитываются относительный
# путь SQLite и файл ``.env``, чтобы результат не зависел от текущего каталога
# процесса. ``parents[0]`` — ``core``, ``parents[1]`` — ``app``.
# Пакет может быть установлен вне дерева проекта (``pip install .`` в образе):
# тогда каталога ``backend`` рядом с кодом нет и опираемся на текущий каталог,
# где лежат ``alembic.ini`` и база.
_package_dir = Path(__file__).resolve().parents[2]
BACKEND_DIR = _package_dir if (_package_dir / "alembic.ini").is_file() else Path.cwd()


def _absolutize_sqlite_url(url: str) -> str:
    """Сделать относительный путь SQLite-базы абсолютным от ``backend/``.

    В ``sqlite+aiosqlite:///./surbus.db`` путь привязан к текущему каталогу
    процесса: запуск приложения и Alembic из разных каталогов приводил бы к
    разным файлам, в том числе к пустой базе без таблиц. Фиксируем путь
    относительно каталога ``backend``.
    """

    if not url.startswith("sqlite"):
        return url

    scheme, separator, path = url.partition(":///")
    if not separator or not path:
        return url
    if path == ":memory:" or path.startswith("file:"):
        return url

    candidate = Path(path)
    if candidate.is_absolute():
        return url

    resolved = (BACKEND_DIR / candidate).resolve()
    return f"{scheme}{separator}{resolved}"


class ControllerSettings(BaseModel):
    """Описание контроллера, которому разрешено вызывать API команд.

    Значения повторяют серверный элемент ``<controller .../>`` конфигурации
    транспортной платформы. Каждый запрос команды должен передавать те же
    ``ct`` (номер контроллера), ``reg`` (идентификатор региона) и ``t``
    (токен), чтобы приложение могло отклонять запросы, выданные не для этого
    контроллера. Приложение обслуживает общий контроллер и контроллер
    транспортного портала.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    type: Literal[
        "Api10CommonController",
        "Api10TransportPortalController",
    ] = "Api10CommonController"
    id: int = 23
    reg: int = 86002
    t: str = "11111111-50b3-4fec-b922-8a50a1d38366"


class PortalSettings(BaseModel):
    """Параметры источника данных — транспортного портала.

    Портал (``bus.admsurgut.ru``) принимает те же команды Api10, что и это
    приложение, по адресу ``/php/apiRequest.php?<команда>``. Значения по
    умолчанию повторяют ``localConfig.js`` портала: токен там публичный,
    поэтому чтение справочников доступно без авторизации. Настройки читаются
    из переменных ``SURBUS_PORTAL__*``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    base_url: str = "https://bus.admsurgut.ru/php/apiRequest.php"
    ct: int = 26
    reg: int = 86002
    t: str = "11111111-50b3-4fec-b922-8a50a1d38366"
    timeout_s: float = Field(default=30.0, gt=0, le=300)
    animation_batch: int = Field(
        default=100,
        ge=1,
        le=500,
        description="Сколько id маршрутов передавать за один запрос анимации.",
    )


class Settings(BaseSettings):
    """Настройки процесса, загружаемые из окружения и файла ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="SURBUS_",
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
        case_sensitive=False,
    )

    PROJECT_NAME: str = "Surbus"
    VERSION: str = "0.1.0"
    DESCRIPTION: str = (
        "Surbus — сервис аналитики пунктуальности городского транспорта. "
        "Публичный API реализует протокол команд контроллеров "
        "Api10CommonController и Api10TransportPortalController."
    )
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    # ``sqlite+aiosqlite`` используется для локальной разработки. Чтобы
    # перейти на PostgreSQL, задайте, например,
    # ``SURBUS_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/surbus``.
    # Относительный путь SQLite автоматически приводится к ``backend/surbus.db``.
    DATABASE_URL: str = "sqlite+aiosqlite:///./surbus.db"
    SQL_ECHO: bool = False

    @field_validator("DATABASE_URL")
    @classmethod
    def _resolve_sqlite_path(cls, value: str) -> str:
        """Привести относительный путь SQLite к абсолютному внутри ``backend``."""

        return _absolutize_sqlite_url(value)

    ADDRESS_SEARCH_RADIUS_M: float = Field(
        default=500.0,
        gt=0,
        le=50_000,
        description="Максимальное расстояние поиска адреса по координатам, метры.",
    )
    ADDRESS_SEARCH_LIMIT: int = Field(
        default=500,
        ge=1,
        le=10_000,
        description="Максимальное число кандидатов, проверяемых при поиске адреса.",
    )

    CONTROLLER: ControllerSettings = Field(default_factory=ControllerSettings)
    # Контроллер транспортного портала обслуживает команды прогнозов и
    # расписаний (``ct = 26``). Тип и номер контроллера заданы по умолчанию;
    # токен и регион наследуют значения ``ControllerSettings`` и могут быть
    # переопределены переменными ``SURBUS_TRANSPORT_PORTAL_CONTROLLER__*``.
    TRANSPORT_PORTAL_CONTROLLER: ControllerSettings = Field(
        default_factory=lambda: ControllerSettings(
            type="Api10TransportPortalController",
            id=26,
        )
    )
    # Источник данных для ``python -m app.cli sync-portal``.
    PORTAL: PortalSettings = Field(default_factory=PortalSettings)


settings = Settings()
