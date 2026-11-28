"""Конфигурация приложения.

Все значения можно переопределить переменными окружения с префиксом
``SURBUS_`` (например, ``SURBUS_DATABASE_URL``). Для вложенных параметров
используется разделитель из двух подчёркиваний (например,
``SURBUS_CONTROLLER__T``).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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


class Settings(BaseSettings):
    """Настройки процесса, загружаемые из окружения и файла ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="SURBUS_",
        env_file=".env",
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
    DATABASE_URL: str = "sqlite+aiosqlite:///./surbus.db"
    SQL_ECHO: bool = False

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


settings = Settings()
