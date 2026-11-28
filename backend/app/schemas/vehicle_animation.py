"""Схемы команды ``getVehiclesAnimation.php``."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import CommandResponse


class VehicleAnimationSortField(StrEnum):
    """Поля анимации транспорта, доступные для сортировки."""

    KEY = "key"
    NAV_TIME = "navTime"
    LAT = "lat"
    LNG = "lng"
    SPEED = "speed"
    DIR = "dir"
    RID = "rid"
    SRID = "srid"
    STATE_ID = "stateId"
    GOS_NUM = "gosNum"
    RNUM = "rnum"
    RTYPE = "rtype"
    DEVICE_CODE = "deviceCode"
    FLAGS = "flags"


class VehicleAnimationSortDirection(StrEnum):
    """Направление сортировки для REST-варианта."""

    ASC = "asc"
    DESC = "desc"


class VehicleAnimationSortCondition(BaseModel):
    """Одно правило сортировки списка анимаций."""

    model_config = ConfigDict(populate_by_name=True)

    field_name: VehicleAnimationSortField = Field(
        alias="fieldName",
        description="Поле сортировки.",
    )
    is_desc: bool = Field(
        default=False,
        alias="isDesc",
        description="Сортировать по убыванию.",
    )


def ensure_route_ids(value: str | None) -> str | None:
    """Проверить, что строка ``rids`` — список целых чисел через запятую."""

    if value is None:
        return None
    for token in value.split(","):
        token = token.strip()
        if not token:
            continue
        try:
            _ = int(token)
        except ValueError as exc:
            raise ValueError(
                "Список идентификаторов маршрутов должен содержать числа через запятую."
            ) from exc
    return value


class VehicleAnimationData(BaseModel):
    """Параметры выполнения команды ``getVehiclesAnimation.php``."""

    model_config = ConfigDict(populate_by_name=True)

    curk: int | None = Field(
        default=None,
        description="Порог номера анимации: в выдачу попадают записи с `key > curk`.",
    )
    rids: str | None = Field(
        default=None,
        description="Список идентификаторов маршрутов через запятую. Без значения — все маршруты.",
    )
    sort: list[VehicleAnimationSortCondition] = Field(
        default_factory=list,
        description="Правила сортировки. По умолчанию — по возрастанию `key`.",
    )
    skip: int = Field(default=0, ge=0, description="Сколько записей пропустить.")
    take: int | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="Сколько записей вернуть (не более 1000). Без значения — все записи.",
    )

    @field_validator("rids")
    @classmethod
    def _validate_rids(cls, value: str | None) -> str | None:
        return ensure_route_ids(value)

    def route_ids(self) -> list[int]:
        """Вернуть разобранные идентификаторы маршрутов."""

        if not self.rids:
            return []
        return [int(token) for token in self.rids.split(",") if token.strip()]


class GetVehiclesAnimationRequest(BaseModel):
    """Тело запроса команды ``getVehiclesAnimation.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getVehiclesAnimation.php",
                    "reg": 86002,
                    "data": {
                        "curk": 0,
                        "rids": "1,2,3",
                        "sort": [{"fieldName": "key", "isDesc": False}],
                        "skip": 0,
                        "take": 50,
                    },
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getVehiclesAnimation.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: VehicleAnimationData = Field(
        default_factory=VehicleAnimationData,
        description="Настройки для выполнения команды.",
    )


class VehicleAnimationPointEntity(BaseModel):
    """Точка траектории транспортного средства."""

    model_config = ConfigDict(from_attributes=True)

    percent: int = Field(description="Процент от общей длины анимации.")
    dir: int = Field(description="Направление.")
    lat: float = Field(description="Широта.")
    lng: float = Field(description="Долгота.")
    index: str = Field(description="Номер по порядку.")


class VehicleAnimationEntity(BaseModel):
    """Состояние и траектория транспортного средства для анимации."""

    model_config = ConfigDict(from_attributes=True)

    key: int = Field(description="Уникальный идентификатор.")
    big_jump: bool = Field(
        serialization_alias="bigJump",
        description="Признак резкой смены координаты ТС.",
    )
    anim_points: list[VehicleAnimationPointEntity] = Field(
        default_factory=list,
        serialization_alias="animPoints",
        description="Точки траектории.",
    )
    gos_num: str = Field(serialization_alias="gosNum", description="Гос. номер ТС.")
    garage_num: str | None = Field(
        default=None,
        serialization_alias="garageNum",
        description="Гаражный номер ТС.",
    )
    nav_time: str = Field(serialization_alias="navTime", description="Время.")
    lat: float = Field(description="Широта.")
    lng: float = Field(description="Долгота.")
    speed: int = Field(description="Скорость.")
    dir: int = Field(description="Направление.")
    rid: int = Field(description="Идентификатор маршрута.")
    srid: int = Field(description="Идентификатор подмаршрута.")
    rtype: str = Field(description="Тип маршрута.")
    rnum: str = Field(description="Номер маршрута.")
    state_id: int = Field(serialization_alias="stateId", description="Статус.")
    low_floor: bool = Field(serialization_alias="lowFloor", description="Низкопольность.")
    wifi: bool = Field(description="Наличие Wi-Fi.")
    flags: int = Field(description="Флаги.")
    device_code: str = Field(
        serialization_alias="deviceCode",
        description="Код навигационного устройства.",
    )


class VehicleAnimationsEntity(BaseModel):
    """Результат команды: номер анимации и состояния транспортных средств."""

    model_config = ConfigDict(populate_by_name=True)

    maxkey: int = Field(
        description=(
            "Наибольший номер анимации: используется клиентом как `curk` в следующем запросе."
        ),
    )
    anims: list[VehicleAnimationEntity] = Field(
        default_factory=list,
        description="Состояния и траектории транспортных средств.",
    )


class GetVehiclesAnimationResponse(CommandResponse[VehicleAnimationsEntity]):
    """Ответ команды ``getVehiclesAnimation.php``."""
