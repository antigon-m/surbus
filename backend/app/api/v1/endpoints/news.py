"""Эндпоинты новостей портала.

Модуль реализует команды ``Api10TransportPortalController``:

* ``POST /getNews.php`` — список новостей;
* ``POST /getNewsById.php`` — новость по идентификатору.

REST-аналоги (``GET /api/v1/news``, ``GET /api/v1/news/{news_id}``)
опубликованы только под версионированным префиксом и не требуют передачи
учётных данных контроллера.
"""

import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from app.api.deps import NewsServiceDep, TransportPortalAuthorizerDep
from app.core.enums import CommandResult
from app.schemas.news import (
    GetNewsByIdRequest,
    GetNewsByIdResponse,
    GetNewsRequest,
    GetNewsResponse,
    NewsByIdData,
    NewsData,
    NewsEntity,
)

router = APIRouter(tags=["Protocol: News"])
rest_router = APIRouter(tags=["REST API: News"])


@router.post(
    "/getNews.php",
    response_model=GetNewsResponse,
    summary="Получить список новостей",
    description=(
        "Возвращает новости портала с тэгами. Строка `q` ищется по заголовку и "
        "содержанию, `date` ограничивает выдачу одним днём (UTC), "
        "поддерживается постраничная выдача.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт со списком новостей.",
)
async def get_news(
    request: GetNewsRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: NewsServiceDep,
) -> GetNewsResponse:
    """Выполнить команду ``getNews.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetNewsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    news = await service.load(request.data)
    return GetNewsResponse(r=CommandResult.OK, data=news)


@router.post(
    "/getNewsById.php",
    response_model=GetNewsByIdResponse,
    summary="Получить новость",
    description=(
        "Возвращает новость с тэгами по идентификатору `nid`. Если новость не "
        'найдена, возвращается `r = "ok"` без данных.\n\n'
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с новостью.",
)
async def get_news_by_id(
    request: GetNewsByIdRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: NewsServiceDep,
) -> GetNewsByIdResponse:
    """Выполнить команду ``getNewsById.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetNewsByIdResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    news = await service.get(request.data)
    return GetNewsByIdResponse(r=CommandResult.OK, data=news)


@rest_router.get(
    "/news",
    response_model=list[NewsEntity],
    summary="Получить список новостей (REST)",
    description=(
        "REST-вариант команды `getNews.php`. Возвращает новости с поиском по "
        "строке `q`, фильтром по дате `date` и постраничной выдачей.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список новостей.",
)
async def list_news(
    service: NewsServiceDep,
    q: Annotated[
        str | None,
        Query(description="Поисковая строка по заголовку и содержанию."),
    ] = None,
    date: Annotated[
        datetime.date | None,
        Query(description="Дата публикации в формате ISO 8601 (YYYY-MM-DD)."),
    ] = None,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить.")] = 0,
    take: Annotated[
        int | None,
        Query(ge=0, le=1000, description="Сколько записей вернуть (не более 1000)."),
    ] = None,
) -> list[NewsEntity]:
    """Вернуть новости без авторизации по протоколу."""

    data = NewsData(q=q, date=date, skip=skip, take=take)
    return await service.load(data)


@rest_router.get(
    "/news/{news_id}",
    response_model=NewsEntity,
    summary="Получить новость (REST)",
    description=(
        "REST-вариант команды `getNewsById.php`. Возвращает новость с тэгами "
        "по идентификатору.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Новость.",
    responses={404: {"description": "Новость не найдена."}},
)
async def get_news_item(
    service: NewsServiceDep,
    news_id: Annotated[int, Path(description="Идентификатор новости.")],
) -> NewsEntity:
    """Вернуть новость без авторизации по протоколу."""

    news = await service.get(NewsByIdData(nid=news_id))
    if news is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Новость не найдена.",
        )
    return news
