"""Схемы команд ``likeWebClaim.php`` и ``dislikeWebClaim.php``.

Обе команды принимают одинаковые параметры и различаются только оценкой,
которую выставляет пользователь: «за» (`likeWebClaim.php`) или «против»
(`dislikeWebClaim.php`). В спецификации состав объекта ``data`` в ответе не
описан, поэтому возвращается итоговое состояние голосования по обращению.
"""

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
