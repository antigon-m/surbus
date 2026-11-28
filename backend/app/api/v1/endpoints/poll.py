"""Эндпоинты опросов портала.

Модуль реализует команды ``Api10TransportPortalController`` (`ct = 26`):

* ``POST /getPolls.php`` — список опросов;
* ``POST /getPollById.php`` — опрос с вопросами и вариантами ответа;
* ``POST /addPollAnswer.php`` — отправка ответов на опрос;
* ``POST /getPollStatisticsById.php`` — статистика прохождения опроса.

REST-аналоги (``GET /api/v1/polls``, ``GET /api/v1/polls/{poll_id}``,
``GET /api/v1/polls/{poll_id}/statistics`` и
``POST /api/v1/polls/{poll_id}/answers``) опубликованы только под
версионированным префиксом и не требуют передачи учётных данных контроллера.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from app.api.deps import PollServiceDep, TransportPortalAuthorizerDep
from app.core.enums import CommandResult
from app.schemas.poll import (
    AddPollAnswerData,
    AddPollAnswerRequest,
    AddPollAnswerResponse,
    GetPollByIdRequest,
    GetPollByIdResponse,
    GetPollsRequest,
    GetPollsResponse,
    GetPollStatisticsByIdRequest,
    GetPollStatisticsByIdResponse,
    PollAnswerResult,
    PollByIdData,
    PollDetailsEntity,
    PollEntity,
    PollsData,
    PollStatisticsData,
    PollStatisticsEntity,
    RestPollAnswerRequest,
)

router = APIRouter(tags=["Protocol: Polls"])
rest_router = APIRouter(tags=["REST API: Polls"])

_NOT_FOUND_REASON = "not_found"
_NOT_FOUND_MESSAGE = "Опрос не найден."
_NOT_FOUND_DETAIL = "Опрос не найден."


@router.post(
    "/getPolls.php",
    response_model=GetPollsResponse,
    summary="Получить список опросов",
    description=(
        "Возвращает опросы портала с поддержкой постраничной выдачи.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт со списком опросов.",
)
async def get_polls(
    request: GetPollsRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: PollServiceDep,
) -> GetPollsResponse:
    """Выполнить команду ``getPolls.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetPollsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    polls = await service.load(request.data)
    return GetPollsResponse(r=CommandResult.OK, data=polls)


@router.post(
    "/getPollById.php",
    response_model=GetPollByIdResponse,
    summary="Получить опрос",
    description=(
        "Возвращает опрос с вопросами и вариантами ответа. Если опрос не "
        'найден, возвращается `r = "ok"` без данных.\n\n'
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с опросом.",
)
async def get_poll_by_id(
    request: GetPollByIdRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: PollServiceDep,
) -> GetPollByIdResponse:
    """Выполнить команду ``getPollById.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetPollByIdResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    poll = await service.get(request.data)
    return GetPollByIdResponse(r=CommandResult.OK, data=poll)


@router.post(
    "/addPollAnswer.php",
    response_model=AddPollAnswerResponse,
    summary="Ответить на опрос",
    description=(
        "Сохраняет ответы пользователя на вопросы опроса и возвращает "
        "обновлённую статистику. Повторный ответ возвращает `result = "
        '"already answered"` без изменения данных.\n\n'
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом отправки ответов.",
)
async def add_poll_answer(
    request: AddPollAnswerRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: PollServiceDep,
) -> AddPollAnswerResponse:
    """Выполнить команду ``addPollAnswer.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return AddPollAnswerResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    result = await service.answer(request.data)
    if result is None:
        return AddPollAnswerResponse(
            r=CommandResult.FAIL,
            reason=_NOT_FOUND_REASON,
            message=_NOT_FOUND_MESSAGE,
        )
    return AddPollAnswerResponse(r=CommandResult.OK, data=result)


@router.post(
    "/getPollStatisticsById.php",
    response_model=GetPollStatisticsByIdResponse,
    summary="Получить статистику опроса",
    description=(
        "Возвращает число прошедших опрос пользователей и распределение "
        "ответов по вопросам.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт со статистикой опроса.",
)
async def get_poll_statistics_by_id(
    request: GetPollStatisticsByIdRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: PollServiceDep,
) -> GetPollStatisticsByIdResponse:
    """Выполнить команду ``getPollStatisticsById.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetPollStatisticsByIdResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    statistics = await service.statistics(request.data)
    if statistics is None:
        return GetPollStatisticsByIdResponse(
            r=CommandResult.FAIL,
            reason=_NOT_FOUND_REASON,
            message=_NOT_FOUND_MESSAGE,
        )
    return GetPollStatisticsByIdResponse(r=CommandResult.OK, data=statistics)


@rest_router.get(
    "/polls",
    response_model=list[PollEntity],
    summary="Получить список опросов (REST)",
    description=(
        "REST-вариант команды `getPolls.php`. Возвращает опросы с постраничной "
        "выдачей.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список опросов.",
)
async def list_polls(
    service: PollServiceDep,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить.")] = 0,
    take: Annotated[
        int | None,
        Query(ge=0, le=1000, description="Сколько записей вернуть (не более 1000)."),
    ] = None,
) -> list[PollEntity]:
    """Вернуть опросы без авторизации по протоколу."""

    return await service.load(PollsData(skip=skip, take=take))


@rest_router.get(
    "/polls/{poll_id}",
    response_model=PollDetailsEntity,
    summary="Получить опрос (REST)",
    description=(
        "REST-вариант команды `getPollById.php`. Возвращает опрос с вопросами "
        "и вариантами ответа.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Опрос с вопросами.",
    responses={404: {"description": "Опрос не найден."}},
)
async def get_poll_item(
    service: PollServiceDep,
    poll_id: Annotated[int, Path(description="Идентификатор опроса.")],
) -> PollDetailsEntity:
    """Вернуть опрос без авторизации по протоколу."""

    poll = await service.get(PollByIdData.model_validate({"pollId": poll_id}))
    if poll is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=_NOT_FOUND_DETAIL,
        )
    return poll


@rest_router.get(
    "/polls/{poll_id}/statistics",
    response_model=PollStatisticsEntity,
    summary="Получить статистику опроса (REST)",
    description=(
        "REST-вариант команды `getPollStatisticsById.php`. Возвращает число "
        "прошедших опрос пользователей и распределение ответов по вопросам.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Статистика опроса.",
    responses={404: {"description": "Опрос не найден."}},
)
async def get_poll_statistics(
    service: PollServiceDep,
    poll_id: Annotated[int, Path(description="Идентификатор опроса.")],
    wuid: Annotated[
        int | None,
        Query(description="Идентификатор пользователя, от имени которого выполняется команда."),
    ] = None,
) -> PollStatisticsEntity:
    """Вернуть статистику опроса без авторизации по протоколу."""

    statistics = await service.statistics(
        PollStatisticsData.model_validate({"pollId": poll_id, "wuid": wuid})
    )
    if statistics is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=_NOT_FOUND_DETAIL,
        )
    return statistics


@rest_router.post(
    "/polls/{poll_id}/answers",
    response_model=PollAnswerResult,
    summary="Ответить на опрос (REST)",
    description=(
        "REST-вариант команды `addPollAnswer.php`. Сохраняет ответы "
        "пользователя и возвращает обновлённую статистику. Повторный ответ "
        'возвращает `result = "already answered"` без изменения данных.\n\n'
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Результат отправки ответов и статистика опроса.",
    responses={404: {"description": "Опрос не найден."}},
)
async def create_poll_answer(
    service: PollServiceDep,
    request: RestPollAnswerRequest,
    poll_id: Annotated[int, Path(description="Идентификатор опроса.")],
) -> PollAnswerResult:
    """Сохранить ответы на опрос без авторизации по протоколу."""

    data = AddPollAnswerData.model_validate(
        {
            "pollId": poll_id,
            "wuid": request.wuid,
            "answers": [item.model_dump(by_alias=True) for item in request.answers],
        }
    )
    result = await service.answer(data)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=_NOT_FOUND_DETAIL,
        )
    return result
