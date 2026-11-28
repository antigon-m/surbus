"""Схемы команды ``getStationSchedules.php``."""

import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class StationSchedulesData(BaseModel):
    """Параметры выполнения команды ``getStationSchedules.php``."""

    model_config = ConfigDict(populate_by_name=True)

    sid: int = Field(description="Идентификатор остановки.")
    date: datetime.date = Field(description="Дата расписания в формате ISO 8601 (YYYY-MM-DD).")
    rid: int = Field(description="Идентификатор маршрута.")


class StationSchedulesRequest(BaseModel):
    """Тело запроса команды ``getStationSchedules.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getStationSchedules.php",
                    "reg": 86002,
                    "data": {"sid": 10, "date": "2026-11-28", "rid": 5},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getStationSchedules.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: StationSchedulesData = Field(description="Настройки для выполнения команды.")


class StationScheduleEntity(BaseModel):
    """Элемент расписания остановки."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    schedule_element_id: int = Field(
        serialization_alias="scheduleElementId",
        description="Идентификатор элемента расписания.",
    )
    station_id: int = Field(
        serialization_alias="stationId",
        description="Идентификатор остановки.",
    )
    # В спецификации поле описано как вложенный объект без состава полей;
    # хранится и возвращается строкой времени, например "08:15".
    time: str = Field(description="Время.")
    ord: int = Field(description="Номер по порядку.")


class StationSchedulesResponse(CommandResponse[list[StationScheduleEntity]]):
    """Ответ команды ``getStationSchedules.php``."""
