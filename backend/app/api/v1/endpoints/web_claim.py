"""Эндпоинты оценки обращений пользователей.

Модуль содержит два варианта API:

* ``POST /likeWebClaim.php`` и ``POST /dislikeWebClaim.php`` — команды
  протокола ``Api10CommonController`` с проверкой токена, номера контроллера и
  региона;
* ``POST /api/v1/web-claims/{web_claim_id}/like`` и
  ``POST /api/v1/web-claims/{web_claim_id}/dislike`` — REST-ресурсы для
  доверенных клиентов, которым не нужно передавать учётные данные
  контроллера: они берутся из настроек сервера. Идентификатор пользователя
  передаётся параметром запроса ``wuid``.
"""

from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.deps import ControllerAuthorizerDep, WebClaimVoteServiceDep
from app.core.enums import CommandResult
from app.schemas.web_claim import (
    DislikeWebClaimRequest,
    DislikeWebClaimResponse,
    LikeWebClaimRequest,
    LikeWebClaimResponse,
    WebClaimVoteData,
    WebClaimVoteResult,
)

router = APIRouter(tags=["Protocol: Web claims"])
rest_router = APIRouter(tags=["REST API: Web claims"])


@router.post(
    "/likeWebClaim.php",
    response_model=LikeWebClaimResponse,
    summary="Добавить оценку «за» для обращения",
    description=(
        "Выставляет обращению оценку «за» от имени пользователя `wuid`. "
        "Пользователь может голосовать за обращение только один раз: повторный "
        "голос заменяет предыдущую оценку.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с итогом голосования по обращению.",
)
async def like_web_claim(
    request: LikeWebClaimRequest,
    authorizer: ControllerAuthorizerDep,
    service: WebClaimVoteServiceDep,
) -> LikeWebClaimResponse:
    """Выполнить команду ``likeWebClaim.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return LikeWebClaimResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    result = await service.cast_vote(request.data, value=1)
    return LikeWebClaimResponse(r=CommandResult.OK, data=result)


@router.post(
    "/dislikeWebClaim.php",
    response_model=DislikeWebClaimResponse,
    summary="Добавить оценку «против» для обращения",
    description=(
        "Выставляет обращению оценку «против» от имени пользователя `wuid`. "
        "Пользователь может голосовать за обращение только один раз: повторный "
        "голос заменяет предыдущую оценку.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с итогом голосования по обращению.",
)
async def dislike_web_claim(
    request: DislikeWebClaimRequest,
    authorizer: ControllerAuthorizerDep,
    service: WebClaimVoteServiceDep,
) -> DislikeWebClaimResponse:
    """Выполнить команду ``dislikeWebClaim.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return DislikeWebClaimResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    result = await service.cast_vote(request.data, value=-1)
    return DislikeWebClaimResponse(r=CommandResult.OK, data=result)


@rest_router.post(
    "/web-claims/{web_claim_id}/like",
    response_model=WebClaimVoteResult,
    summary="Добавить оценку «за» для обращения (REST)",
    description=(
        "REST-вариант команды `likeWebClaim.php`. Выставляет обращению оценку "
        "«за» от имени пользователя `wuid`.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не передаются: "
        "REST-эндпоинт использует конфигурацию сервера. Идентификатор "
        "пользователя передаётся параметром запроса `wuid`."
    ),
    response_description="Итог голосования по обращению.",
)
async def like_web_claim_rest(
    service: WebClaimVoteServiceDep,
    web_claim_id: Annotated[int, Path(description="Идентификатор обращения.")],
    wuid: Annotated[int, Query(description="Идентификатор пользователя.")],
) -> WebClaimVoteResult:
    """Поставить оценку «за» без авторизации по протоколу команд."""

    data = WebClaimVoteData.model_validate({"wuid": wuid, "webClaimId": web_claim_id})
    return await service.cast_vote(data, value=1)


@rest_router.post(
    "/web-claims/{web_claim_id}/dislike",
    response_model=WebClaimVoteResult,
    summary="Добавить оценку «против» для обращения (REST)",
    description=(
        "REST-вариант команды `dislikeWebClaim.php`. Выставляет обращению "
        "оценку «против» от имени пользователя `wuid`.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не передаются: "
        "REST-эндпоинт использует конфигурацию сервера. Идентификатор "
        "пользователя передаётся параметром запроса `wuid`."
    ),
    response_description="Итог голосования по обращению.",
)
async def dislike_web_claim_rest(
    service: WebClaimVoteServiceDep,
    web_claim_id: Annotated[int, Path(description="Идентификатор обращения.")],
    wuid: Annotated[int, Query(description="Идентификатор пользователя.")],
) -> WebClaimVoteResult:
    """Поставить оценку «против» без авторизации по протоколу команд."""

    data = WebClaimVoteData.model_validate({"wuid": wuid, "webClaimId": web_claim_id})
    return await service.cast_vote(data, value=-1)
