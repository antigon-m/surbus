"""Схемы команды ``loadSystemWindows``."""

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import CommandResponse


class SystemWindowField(StrEnum):
    """Поля, доступные для фильтрации и сортировки системных окон."""

    ID = "id"
    NAME = "name"
    ICON = "icon"
    URL = "url"


class FilterOperator(StrEnum):
    """Поддерживаемые операторы фильтрации."""

    EQ = "eq"
    NE = "ne"
    CONTAINS = "contains"
    STARTSWITH = "startswith"
    ENDSWITH = "endswith"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    IN = "in"


class SortDirection(StrEnum):
    """Направление сортировки."""

    ASC = "asc"
    DESC = "desc"


class FilterCondition(BaseModel):
    """Одно условие фильтрации.

    Условия объединяются через ``AND``. Оператор ``in`` ожидает список
    значений; все остальные операторы ожидают скалярное значение.
    """

    model_config = ConfigDict(populate_by_name=True)

    field: SystemWindowField = Field(description="Поле для фильтрации.")
    operator: FilterOperator = Field(
        default=FilterOperator.EQ,
        description="Оператор сравнения.",
    )
    value: Any = Field(description="Значение для сравнения.")

    @model_validator(mode="after")
    def _validate_value(self) -> "FilterCondition":
        if self.value is None:
            raise ValueError("value is required for every filter condition")
        if self.operator is FilterOperator.IN:
            if not isinstance(self.value, list):
                raise ValueError("the 'in' operator requires a list value")
        elif isinstance(self.value, list):
            raise ValueError("a list value is only supported by the 'in' operator")

        string_operators = {
            FilterOperator.CONTAINS,
            FilterOperator.STARTSWITH,
            FilterOperator.ENDSWITH,
        }
        string_fields = {SystemWindowField.NAME, SystemWindowField.ICON, SystemWindowField.URL}
        if self.operator in string_operators and self.field not in string_fields:
            raise ValueError(f"operator {self.operator.value!r} is only supported by string fields")
        return self


class SortCondition(BaseModel):
    """Одно правило сортировки."""

    model_config = ConfigDict(populate_by_name=True)

    field: SystemWindowField = Field(description="Поле для сортировки.")
    direction: SortDirection = Field(
        default=SortDirection.ASC,
        description="Направление сортировки: `asc` или `desc`.",
    )


class LoadSystemWindowsData(BaseModel):
    """Параметры выполнения команды ``loadSystemWindows``."""

    model_config = ConfigDict(populate_by_name=True)

    filter: list[FilterCondition] = Field(
        default_factory=list,
        description="Условия фильтрации, объединяемые логическим `AND`.",
    )
    sort: list[SortCondition] = Field(
        default_factory=list,
        description="Правила сортировки. По умолчанию — по возрастанию `id`.",
    )
    skip: int = Field(
        default=0,
        ge=0,
        description="Сколько записей пропустить.",
    )
    take: int | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="Сколько записей вернуть (не более 1000). Без значения — все записи.",
    )
    require_total_count: bool = Field(
        default=False,
        alias="requireTotalCount",
        description="Вернуть общее количество записей в поле `totalCount`.",
    )


class LoadSystemWindowsRequest(BaseModel):
    """Тело запроса команды ``loadSystemWindows``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "loadSystemWindows",
                    "reg": 86002,
                    "data": {
                        "filter": [],
                        "sort": [{"field": "name", "direction": "asc"}],
                        "skip": 0,
                        "take": 100,
                        "requireTotalCount": True,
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
    cd: Literal["loadSystemWindows"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: LoadSystemWindowsData = Field(
        default_factory=LoadSystemWindowsData,
        description="Настройки для выполнения команды.",
    )


class SystemWindowEntity(BaseModel):
    """Системное окно, возвращаемое командой."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    icon: str | None = Field(default=None, description="Иконка в меню.")
    url: str = Field(description="Путь к окну.")


class LoadSystemWindowsResult(BaseModel):
    """Полезная нагрузка успешного ответа ``loadSystemWindows``."""

    entities: list[SystemWindowEntity] = Field(
        default_factory=list,
        description="Список окон.",
    )
    # ``serialization_alias`` позволяет создавать модель по имени поля
    # ``total_count``, сохраняя в JSON-ответе имя ``totalCount`` из протокола.
    total_count: int | None = Field(
        default=None,
        serialization_alias="totalCount",
        description="Общее количество сущностей (если запрошен `requireTotalCount`).",
    )


class LoadSystemWindowsResponse(CommandResponse[LoadSystemWindowsResult]):
    """Ответ команды ``loadSystemWindows``."""


class SystemWindowPage(BaseModel):
    """Страница системных окон для REST-эндпоинта."""

    items: list[SystemWindowEntity] = Field(description="Окна на текущей странице.")
    total: int = Field(description="Общее количество окон с учётом фильтров.")
