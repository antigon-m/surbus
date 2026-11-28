"""Схемы команд ``likeWebClaim.php`` и ``dislikeWebClaim.php``.

Обе команды принимают одинаковые параметры и различаются только оценкой,
которую выставляет пользователь: «за» (`likeWebClaim.php`) или «против»
(`dislikeWebClaim.php`). В спецификации состав объекта ``data`` в ответе не
описан, поэтому возвращается итоговое состояние голосования по обращению.
"""

import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class WebClaimVoteData(BaseModel):
    """Параметры выполнения команд оценки обращения."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int = Field(description="Идентификатор пользователя.")
    web_claim_id: int = Field(
        alias="webClaimId",
        description="Идентификатор обращения.",
    )


class WebClaimVoteRequestBase(BaseModel):
    """Общие поля тела запроса команд оценки обращения."""

    model_config = ConfigDict(populate_by_name=True)

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    reg: int = Field(description="Идентификатор региона.")
    data: WebClaimVoteData = Field(description="Настройки для выполнения команды.")


class LikeWebClaimRequest(WebClaimVoteRequestBase):
    """Тело запроса команды ``likeWebClaim.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "likeWebClaim.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "webClaimId": 10},
                }
            ]
        },
    )

    cd: Literal["likeWebClaim.php"] = Field(description="Название команды.")


class DislikeWebClaimRequest(WebClaimVoteRequestBase):
    """Тело запроса команды ``dislikeWebClaim.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "dislikeWebClaim.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "webClaimId": 10},
                }
            ]
        },
    )

    cd: Literal["dislikeWebClaim.php"] = Field(description="Название команды.")


class WebClaimVoteResult(BaseModel):
    """Итог голосования по обращению после выполнения команды."""

    model_config = ConfigDict(populate_by_name=True)

    web_claim_id: int = Field(
        serialization_alias="webClaimId",
        description="Идентификатор обращения.",
    )
    likes: int = Field(description="Количество оценок «за».")
    dislikes: int = Field(description="Количество оценок «против».")
    value: int = Field(
        description=(
            "Текущая оценка пользователя: `1` — «за», `-1` — «против». "
            "Повторный голос заменяет предыдущий."
        ),
    )


class LikeWebClaimResponse(CommandResponse[WebClaimVoteResult]):
    """Ответ команды ``likeWebClaim.php``."""


class DislikeWebClaimResponse(CommandResponse[WebClaimVoteResult]):
    """Ответ команды ``dislikeWebClaim.php``."""


class WebClaimTypeEntity(BaseModel):
    """Тип обращения (вложенный объект ответа)."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    name: str = Field(description="Название.")


class WebClaimStatusEntity(BaseModel):
    """Статус обращения (вложенный объект ответа)."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    name: str = Field(description="Название.")


class WebClaimEntity(BaseModel):
    """Обращение пользователя."""

    id: int = Field(description="Идентификатор.")
    title: str = Field(description="Заголовок.")
    content: str | None = Field(default=None, description="Содержание.")
    creation_time_utc: datetime.datetime = Field(
        serialization_alias="creationTimeUtc",
        description="Дата создания, UTC.",
    )
    response: str | None = Field(default=None, description="Ответ на обращение.")
    lat: float = Field(description="Широта.")
    lng: float = Field(description="Долгота.")
    type: WebClaimTypeEntity | None = Field(default=None, description="Тип обращения.")
    status: WebClaimStatusEntity | None = Field(default=None, description="Статус обращения.")
    like: bool = Field(description="Оценка «за» текущего пользователя.")
    total_likes: int = Field(
        serialization_alias="totalLikes",
        description="Всего оценок «за».",
    )
    total_dislikes: int = Field(
        serialization_alias="totalDislikes",
        description="Всего оценок «против».",
    )
    image_ids: list[int] = Field(
        default_factory=list,
        serialization_alias="imageIds",
        description="Идентификаторы приложенных картинок.",
    )


class WebClaimsData(BaseModel):
    """Параметры выполнения команды ``getWebClaims.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int = Field(
        description="Идентификатор пользователя: определяет его оценку в поле `like`.",
    )
    q: str | None = Field(
        default=None,
        description="Поисковая строка по заголовку и содержанию обращения.",
    )
    date: datetime.date | None = Field(
        default=None,
        description="Дата создания обращения в формате ISO 8601 (YYYY-MM-DD).",
    )


class GetWebClaimsRequest(BaseModel):
    """Тело запроса команды ``getWebClaims.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "getWebClaims.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "q": "дорога", "date": "2026-11-28"},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getWebClaims.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: WebClaimsData = Field(description="Настройки для выполнения команды.")


class GetWebClaimsResponse(CommandResponse[list[WebClaimEntity]]):
    """Ответ команды ``getWebClaims.php``."""


class AddWebClaimResponse(CommandResponse[int]):
    """Ответ команды ``addWebClaim.php``: ``data`` — идентификатор обращения."""


class GetWebClaimImageData(BaseModel):
    """Параметры выполнения команды ``getWebClaimImage.php``."""

    model_config = ConfigDict(populate_by_name=True)

    image_id: int = Field(
        alias="imageId",
        description="Идентификатор картинки.",
    )


class GetWebClaimImageRequest(BaseModel):
    """Тело запроса команды ``getWebClaimImage.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "getWebClaimImage.php",
                    "reg": 86002,
                    "data": {"imageId": 1},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getWebClaimImage.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: GetWebClaimImageData = Field(description="Настройки для выполнения команды.")


class WebClaimTypesData(BaseModel):
    """Параметры выполнения команды ``getWebClaimTypes.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )


class GetWebClaimTypesRequest(BaseModel):
    """Тело запроса команды ``getWebClaimTypes.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "getWebClaimTypes.php",
                    "reg": 86002,
                    "data": {"wuid": 1},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getWebClaimTypes.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: WebClaimTypesData = Field(
        default_factory=WebClaimTypesData,
        description="Настройки для выполнения команды.",
    )


class GetWebClaimTypesResponse(CommandResponse[list[WebClaimTypeEntity]]):
    """Ответ команды ``getWebClaimTypes.php``."""
