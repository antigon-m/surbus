"""Схемы истории GPS-наблюдений транспорта."""

import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VehiclePositionOrder(StrEnum):
    """Порядок выдачи истории GPS по времени наблюдения."""

    ASC = "asc"
    DESC = "desc"


class VehiclePositionsData(BaseModel):
    """Параметры выборки истории GPS-наблюдений."""

    model_config = ConfigDict(populate_by_name=True)

    device_code: str | None = Field(
        default=None,
        alias="deviceCode",
        description="Код навигационного устройства.",
    )
    rid: int | None = Field(
        default=None,
        description="Идентификатор маршрута.",
    )
    rnum: str | None = Field(
        default=None,
        description="Номер маршрута.",
    )
    since: dt.datetime | None = Field(
        default=None,
        description="Начало периода (UTC, ISO 8601).",
    )
    until: dt.datetime | None = Field(
        default=None,
        description="Конец периода (UTC, ISO 8601).",
    )
    order: VehiclePositionOrder = Field(
        default=VehiclePositionOrder.DESC,
        description="Порядок по времени наблюдения.",
    )
    skip: int = Field(default=0, ge=0, description="Сколько записей пропустить.")
    take: int | None = Field(
        default=None,
        ge=0,
        le=10_000,
        description="Сколько записей вернуть (не более 10 000). Без значения — все записи.",
    )

    @field_validator("since", "until")
    @classmethod
    def _assume_utc(cls, value: dt.datetime | None) -> dt.datetime | None:
        """Считать время без часового пояса как UTC.

        Колонка ``nav_time`` хранится с часовым поясом; наивное значение из
        строки запроса иначе сравнивалось бы в часовом поясе сервера БД.
        """

        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=dt.UTC)
        return value


class VehiclePositionEntity(BaseModel):
    """Одно GPS-наблюдение транспортного средства."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор записи.")
    key: int = Field(description="Номер анимации, к которой относится наблюдение.")
    device_code: str = Field(
        serialization_alias="deviceCode",
        description="Код навигационного устройства.",
    )
    gos_num: str | None = Field(
        default=None,
        serialization_alias="gosNum",
        description="Гос. номер транспортного средства.",
    )
    garage_num: str | None = Field(
        default=None,
        serialization_alias="garageNum",
        description="Гаражный номер транспортного средства.",
    )
    nav_time: dt.datetime = Field(
        serialization_alias="navTime",
        description="Время GPS-отметки (UTC).",
    )
    lat: float = Field(description="Широта.")
    lng: float = Field(description="Долгота.")
    speed: int = Field(description="Скорость.")
    dir: int = Field(description="Направление (азимут).")
    rid: int = Field(description="Идентификатор маршрута.")
    srid: int = Field(description="Идентификатор подмаршрута.")
    rtype: str | None = Field(default=None, description="Тип маршрута.")
    rnum: str | None = Field(default=None, description="Номер маршрута.")
    state_id: int = Field(
        serialization_alias="stateId",
        description="Статус транспортного средства.",
    )
    low_floor: bool = Field(serialization_alias="lowFloor", description="Низкопольность.")
    wifi: bool = Field(description="Наличие Wi-Fi.")
    flags: int = Field(description="Флаги.")
    big_jump: bool = Field(
        serialization_alias="bigJump",
        description="Признак резкой смены координаты.",
    )
