"""Схемы команд ``getNews.php`` и ``getNewsById.php``."""

import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse
from app.schemas.tag import TagEntity


class NewsData(BaseModel):
    """Параметры выполнения команды ``getNews.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    q: str | None = Field(
        default=None,
        description="Поисковая строка по заголовку и содержанию новости.",
    )
    date: datetime.date | None = Field(
        default=None,
        description="Дата публикации в формате ISO 8601 (YYYY-MM-DD).",
    )
    skip: int = Field(default=0, ge=0, description="Сколько записей пропустить.")
    take: int | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="Сколько записей вернуть (не более 1000). Без значения — все записи.",
    )


class GetNewsRequest(BaseModel):
    """Тело запроса команды ``getNews.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getNews.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "skip": 0, "take": 20},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getNews.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: NewsData = Field(
        default_factory=NewsData,
        description="Настройки для выполнения команды.",
    )


class NewsByIdData(BaseModel):
    """Параметры выполнения команды ``getNewsById.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    nid: int = Field(description="Идентификатор новости.")


class GetNewsByIdRequest(BaseModel):
    """Тело запроса команды ``getNewsById.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getNewsById.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "nid": 1},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getNewsById.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: NewsByIdData = Field(description="Настройки для выполнения команды.")


class NewsEntity(BaseModel):
    """Новость портала."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    title: str = Field(description="Заголовок.")
    content_html: str = Field(
        serialization_alias="contentHtml",
        description="Содержание новости в HTML.",
    )
    start_show_time_utc: datetime.datetime | None = Field(
        default=None,
        serialization_alias="startShowTimeUtc",
        description="Время начала показа, UTC.",
    )
    tags: list[TagEntity] = Field(default_factory=list, description="Тэги новости.")


class GetNewsResponse(CommandResponse[list[NewsEntity]]):
    """Ответ команды ``getNews.php``."""


class GetNewsByIdResponse(CommandResponse[NewsEntity]):
    """Ответ команды ``getNewsById.php``."""
