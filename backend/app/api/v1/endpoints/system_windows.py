"""Эндпоинты получения списка системных окон.

Модуль содержит два варианта API:

* ``POST /loadSystemWindows`` — команда протокола ``Api10CommonController``
  с проверкой токена, номера контроллера и региона;
* ``GET /api/v1/system-windows`` — REST-ресурс для доверенных клиентов
  (например, frontend-приложения), которому не нужно передавать учётные
  данные контроллера: они берутся из настроек сервера.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import ControllerAuthorizerDep, SystemWindowServiceDep
from app.core.enums import CommandResult
from app.schemas.system_window import (
    FilterCondition,
    FilterOperator,
    LoadSystemWindowsData,
    LoadSystemWindowsRequest,
    LoadSystemWindowsResponse,
    SortCondition,
    SortDirection,
    SystemWindowField,
    SystemWindowPage,
)

router = APIRouter(tags=["Protocol: System windows"])
rest_router = APIRouter(tags=["REST API: System windows"])


@router.post(
    "/loadSystemWindows",
    response_model=LoadSystemWindowsResponse,
    summary="Получить список окон",
    description=(
        "Возвращает список системных окон (пунктов меню), сохранённых в базе "
        "данных, с поддержкой фильтрации, сортировки и постраничной выдачи.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def load_system_windows(
    request: LoadSystemWindowsRequest,
    authorizer: ControllerAuthorizerDep,
    service: SystemWindowServiceDep,
) -> LoadSystemWindowsResponse:
    """Выполнить команду ``loadSystemWindows``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return LoadSystemWindowsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    result = await service.load(request.data)
    return LoadSystemWindowsResponse(r=CommandResult.OK, data=result)


@rest_router.get(
    "/system-windows",
    response_model=SystemWindowPage,
    summary="Получить список окон (REST)",
    description=(
        "REST-вариант команды `loadSystemWindows`. Возвращает окна из базы "
        "данных с постраничной выдачей, сортировкой и простой фильтрацией "
        "по названию и пути.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт предназначен для доверенных клиентов и "
        "использует конфигурацию сервера. Для сложной фильтрации и "
        "множественной сортировки используйте `POST /loadSystemWindows`."
    ),
    response_description="Страница окон и общее количество с учётом фильтров.",
)
async def list_system_windows(
    service: SystemWindowServiceDep,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить.")] = 0,
    take: Annotated[
        int | None,
        Query(ge=0, le=1000, description="Сколько записей вернуть (не более 1000)."),
    ] = None,
    sort: Annotated[
        SystemWindowField | None,
        Query(description="Поле сортировки: `id`, `name`, `icon` или `url`."),
    ] = None,
    order: Annotated[
        SortDirection,
        Query(description="Направление сортировки: `asc` или `desc`."),
    ] = SortDirection.ASC,
    name: Annotated[
        str | None,
        Query(description="Фильтр по названию: подстрока без учёта регистра."),
    ] = None,
    url: Annotated[
        str | None,
        Query(description="Фильтр по пути: точное совпадение."),
    ] = None,
) -> SystemWindowPage:
    """Вернуть страницу окон без авторизации по протоколу команд."""

    filters: list[FilterCondition] = []
    if name is not None:
        filters.append(
            FilterCondition(
                field=SystemWindowField.NAME,
                operator=FilterOperator.CONTAINS,
                value=name,
            )
        )
    if url is not None:
        filters.append(
            FilterCondition(
                field=SystemWindowField.URL,
                operator=FilterOperator.EQ,
                value=url,
            )
        )

    sort_conditions: list[SortCondition] = []
    if sort is not None:
        sort_conditions.append(SortCondition(field=sort, direction=order))

    data = LoadSystemWindowsData.model_validate(
        {
            "filter": filters,
            "sort": sort_conditions,
            "skip": skip,
            "take": take,
            "requireTotalCount": True,
        }
    )
    result = await service.load(data)
    return SystemWindowPage(items=result.entities, total=result.total_count or 0)
