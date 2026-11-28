"""Схемы команды ``getVehicleInfo.php``.

Команда не описана в предоставленной документации портала, но используется
клиентом для карточки транспортного средства. Контракт восстановлен по
клиентскому приложению: передаётся ``deviceCode`` (код навигационного
устройства, он же идентификатор ТС на карте), в ответ возвращается снимок
состояния ТС из анимации и сведения о его маршруте.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class VehicleInfoData(BaseModel):
    """Параметры выполнения команды ``getVehicleInfo.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    device_code: str = Field(
        min_length=1,
        alias="deviceCode",
        description="Код навигационного устройства (идентификатор ТС).",
    )
    srid: int | None = Field(
        default=None,
        description="Идентификатор подмаршрута (необязательный).",
    )


class GetVehicleInfoRequest(BaseModel):
    """Тело запроса команды ``getVehicleInfo.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getVehicleInfo.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "deviceCode": "A1"},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getVehicleInfo.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: VehicleInfoData = Field(description="Настройки для выполнения команды.")


class VehicleRouteEntity(BaseModel):
    """Маршрут транспортного средства."""

    id: int = Field(description="Идентификатор маршрута.")
    name: str = Field(description="Название маршрута.")
    short_name: str = Field(serialization_alias="shortName", description="Короткое название.")
    number: str = Field(description="Номер маршрута.")
    type: str = Field(description="Тип маршрута.")
    from_station: str = Field(serialization_alias="fromStation", description="Начальная остановка.")
    to_station: str = Field(serialization_alias="toStation", description="Конечная остановка.")


class VehicleInfoEntity(BaseModel):
    """Снимок состояния транспортного средства."""

    device_code: str = Field(
        serialization_alias="deviceCode",
        description="Код навигационного устройства.",
    )
    gos_num: str = Field(serialization_alias="gosNum", description="Гос. номер ТС.")
    garage_num: str | None = Field(
        default=None,
        serialization_alias="garageNum",
        description="Гаражный номер ТС.",
    )
    rid: int = Field(description="Идентификатор маршрута.")
    srid: int = Field(description="Идентификатор подмаршрута.")
    rtype: str = Field(description="Тип маршрута.")
    rnum: str = Field(description="Номер маршрута.")
    state_id: int = Field(serialization_alias="stateId", description="Статус.")
    low_floor: bool = Field(serialization_alias="lowFloor", description="Низкопольность.")
    wifi: bool = Field(description="Наличие Wi-Fi.")
    nav_time: str = Field(serialization_alias="navTime", description="Время последнего замера.")
    lat: float = Field(description="Широта.")
    lng: float = Field(description="Долгота.")
    speed: int = Field(description="Скорость.")
    dir: int = Field(description="Направление.")
    route: VehicleRouteEntity | None = Field(
        default=None,
        description="Сведения о маршруте, если он найден в справочнике.",
    )


class GetVehicleInfoResponse(CommandResponse[VehicleInfoEntity]):
    """Ответ команды ``getVehicleInfo.php``."""
