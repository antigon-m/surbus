"""Схемы команды ``getTags.php``."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class TagsData(BaseModel):
    """Параметры выполнения команды ``getTags.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    for_entity_type_id: int | None = Field(
        default=None,
        alias="forEntityTypeId",
        description="Тип сущности, для которого запрашиваются тэги (например, `63` — новости).",
    )


class GetTagsRequest(BaseModel):
    """Тело запроса команды ``getTags.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getTags.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "forEntityTypeId": 63},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getTags.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: TagsData = Field(
        default_factory=TagsData,
        description="Настройки для выполнения команды.",
    )


class TagEntity(BaseModel):
    """Тэг сущности портала."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    symbols: str | None = Field(default=None, description="Символьное обозначение.")


class TagsResponse(CommandResponse[list[TagEntity]]):
    """Ответ команды ``getTags.php``."""
