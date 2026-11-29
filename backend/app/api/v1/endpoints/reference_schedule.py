"""REST-эндпоинты редактирования эталонных расписаний.

Ресурсы опубликованы только под ``/api/v1`` и не требуют учётных данных
контроллера: это собственные таблицы сервиса, а не команды протокола портала.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status

from app.api.deps import ReferenceScheduleServiceDep, SessionDep
from app.importers.reference_schedules import ImportOptions, parse_day_flags
from app.importers.reference_schedules.upload import import_uploaded_files, parse_station_map
from app.schemas.reference_schedule import (
    ImportReportEntity,
    ReferenceScheduleEntry,
    ReferenceScheduleEntryEntity,
    ReferenceScheduleReplace,
    ScheduleVariantCreate,
    ScheduleVariantDetail,
    ScheduleVariantEntity,
    ScheduleVariantUpdate,
    SeasonCreate,
    SeasonEntity,
    SeasonUpdate,
)

rest_router = APIRouter(
    prefix="/reference-schedules",
    tags=["REST API: Reference schedules"],
)

_REST_NOTE = "\n\nУчётные данные контроллера (`t`, `ct`, `reg`) не требуются."


@rest_router.get(
    "/seasons",
    response_model=list[SeasonEntity],
    summary="Список сезонов (REST)",
    description="Возвращает сезоны эталонных расписаний." + _REST_NOTE,
    response_description="Список сезонов.",
)
async def list_seasons(service: ReferenceScheduleServiceDep) -> list[SeasonEntity]:
    """Вернуть все сезоны."""

    return await service.list_seasons()


@rest_router.post(
    "/seasons",
    response_model=SeasonEntity,
    status_code=status.HTTP_201_CREATED,
    summary="Создать сезон (REST)",
    description="Создаёт сезон с названием и периодом действия." + _REST_NOTE,
    response_description="Созданный сезон.",
    responses={409: {"description": "Сезон с таким названием уже существует."}},
)
async def create_season(
    data: SeasonCreate,
    service: ReferenceScheduleServiceDep,
) -> SeasonEntity:
    """Создать сезон."""

    return await service.create_season(data)


@rest_router.get(
    "/seasons/{season_id}",
    response_model=SeasonEntity,
    summary="Получить сезон (REST)",
    description="Возвращает сезон по идентификатору." + _REST_NOTE,
    response_description="Сезон.",
    responses={404: {"description": "Сезон не найден."}},
)
async def get_season(
    season_id: int,
    service: ReferenceScheduleServiceDep,
) -> SeasonEntity:
    """Вернуть сезон по идентификатору."""

    return await service.get_season(season_id)


@rest_router.patch(
    "/seasons/{season_id}",
    response_model=SeasonEntity,
    summary="Изменить сезон (REST)",
    description="Изменяет название или период действия сезона." + _REST_NOTE,
    response_description="Обновлённый сезон.",
    responses={
        404: {"description": "Сезон не найден."},
        409: {"description": "Сезон с таким названием уже существует."},
    },
)
async def update_season(
    season_id: int,
    data: SeasonUpdate,
    service: ReferenceScheduleServiceDep,
) -> SeasonEntity:
    """Изменить сезон."""

    return await service.update_season(season_id, data)


@rest_router.delete(
    "/seasons/{season_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Удалить сезон (REST)",
    description="Удаляет сезон вместе с вариантами рейсов." + _REST_NOTE,
    responses={204: {"description": "Сезон удалён."}, 404: {"description": "Сезон не найден."}},
)
async def delete_season(
    season_id: int,
    service: ReferenceScheduleServiceDep,
) -> Response:
    """Удалить сезон вместе с его вариантами."""

    await service.delete_season(season_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@rest_router.get(
    "/variants",
    response_model=list[ScheduleVariantEntity],
    summary="Список вариантов рейсов (REST)",
    description=("Возвращает варианты с фильтрами по маршруту, сезону и дням." + _REST_NOTE),
    response_description="Список вариантов рейсов.",
)
async def list_variants(
    service: ReferenceScheduleServiceDep,
    route_id: Annotated[
        int | None,
        Query(alias="routeId", description="Идентификатор маршрута."),
    ] = None,
    season_id: Annotated[
        int | None,
        Query(alias="seasonId", description="Идентификатор сезона."),
    ] = None,
    labor: Annotated[bool | None, Query(description="Только будние дни.")] = None,
    saturday: Annotated[bool | None, Query(description="Только суббота.")] = None,
    sunday_holiday: Annotated[
        bool | None,
        Query(alias="sundayHoliday", description="Только воскресенье и праздники."),
    ] = None,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить.")] = 0,
    take: Annotated[
        int | None,
        Query(ge=0, le=1000, description="Сколько записей вернуть."),
    ] = None,
) -> list[ScheduleVariantEntity]:
    """Вернуть варианты рейсов."""

    return await service.list_variants(
        route_id=route_id,
        season_id=season_id,
        labor=labor,
        saturday=saturday,
        sunday_holiday=sunday_holiday,
        skip=skip,
        take=take,
    )


@rest_router.post(
    "/variants",
    response_model=ScheduleVariantEntity,
    status_code=status.HTTP_201_CREATED,
    summary="Создать вариант рейса (REST)",
    description="Создаёт вариант рейса для сезона и набора дней." + _REST_NOTE,
    response_description="Созданный вариант рейса.",
    responses={
        404: {"description": "Маршрут или сезон не найден."},
        409: {"description": "Такой вариант уже существует."},
        422: {"description": "Не выбран ни один тип дня."},
    },
)
async def create_variant(
    data: ScheduleVariantCreate,
    service: ReferenceScheduleServiceDep,
) -> ScheduleVariantEntity:
    """Создать вариант рейса."""

    return await service.create_variant(data)


@rest_router.get(
    "/variants/{variant_id}",
    response_model=ScheduleVariantDetail,
    summary="Получить вариант с остановками (REST)",
    description="Возвращает вариант рейса вместе с расписанием остановок." + _REST_NOTE,
    response_description="Вариант рейса с остановками.",
    responses={404: {"description": "Вариант не найден."}},
)
async def get_variant(
    variant_id: int,
    service: ReferenceScheduleServiceDep,
) -> ScheduleVariantDetail:
    """Вернуть вариант с расписанием остановок."""

    return await service.get_variant(variant_id)


@rest_router.patch(
    "/variants/{variant_id}",
    response_model=ScheduleVariantEntity,
    summary="Изменить вариант рейса (REST)",
    description="Изменяет маршрут, сезон, время или дни действия варианта." + _REST_NOTE,
    response_description="Обновлённый вариант рейса.",
    responses={
        404: {"description": "Вариант, маршрут или сезон не найден."},
        409: {"description": "Такой вариант уже существует."},
    },
)
async def update_variant(
    variant_id: int,
    data: ScheduleVariantUpdate,
    service: ReferenceScheduleServiceDep,
) -> ScheduleVariantEntity:
    """Изменить вариант рейса."""

    return await service.update_variant(variant_id, data)


@rest_router.delete(
    "/variants/{variant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Удалить вариант рейса (REST)",
    description="Удаляет вариант рейса и его расписание." + _REST_NOTE,
    responses={
        204: {"description": "Вариант удалён."},
        404: {"description": "Вариант не найден."},
    },
)
async def delete_variant(
    variant_id: int,
    service: ReferenceScheduleServiceDep,
) -> Response:
    """Удалить вариант и его расписание."""

    await service.delete_variant(variant_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@rest_router.get(
    "/variants/{variant_id}/stops",
    response_model=list[ReferenceScheduleEntryEntity],
    summary="Расписание остановок варианта (REST)",
    description="Возвращает остановки в порядке эксплуатационного дня." + _REST_NOTE,
    response_description="Остановки варианта.",
    responses={404: {"description": "Вариант не найден."}},
)
async def list_stops(
    variant_id: int,
    service: ReferenceScheduleServiceDep,
) -> list[ReferenceScheduleEntryEntity]:
    """Вернуть остановки варианта в порядке эксплуатационного дня."""

    return await service.list_entries(variant_id)


@rest_router.put(
    "/variants/{variant_id}/stops",
    response_model=list[ReferenceScheduleEntryEntity],
    summary="Заменить расписание остановок (REST)",
    description=(
        "Полностью заменяет набор остановок варианта. Времена проверяются по "
        "эксплуатационному дню с началом в 03:00 и сортируются." + _REST_NOTE
    ),
    response_description="Обновлённое расписание остановок.",
    responses={
        404: {"description": "Вариант или остановка не найдены."},
        409: {"description": "Дубликат остановки и времени."},
        422: {"description": "Некорректный порядок времён."},
    },
)
async def replace_stops(
    variant_id: int,
    data: ReferenceScheduleReplace,
    service: ReferenceScheduleServiceDep,
) -> list[ReferenceScheduleEntryEntity]:
    """Заменить все остановки варианта."""

    return await service.replace_entries(variant_id, data)


@rest_router.post(
    "/variants/{variant_id}/stops",
    response_model=ReferenceScheduleEntryEntity,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить остановку (REST)",
    description="Добавляет одну остановку в расписание варианта." + _REST_NOTE,
    response_description="Добавленная остановка.",
    responses={
        404: {"description": "Вариант или остановка не найдены."},
        409: {"description": "Дубликат остановки и времени."},
        422: {"description": "Некорректный порядок времён."},
    },
)
async def add_stop(
    variant_id: int,
    data: ReferenceScheduleEntry,
    service: ReferenceScheduleServiceDep,
) -> ReferenceScheduleEntryEntity:
    """Добавить остановку в расписание варианта."""

    return await service.add_entry(variant_id, data)


@rest_router.delete(
    "/variants/{variant_id}/stops/{station_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Удалить остановку (REST)",
    description="Удаляет одну остановку из расписания варианта." + _REST_NOTE,
    responses={
        204: {"description": "Остановка удалена."},
        404: {"description": "Запись не найдена."},
    },
)
async def delete_stop(
    variant_id: int,
    station_id: int,
    time: Annotated[dt.time, Query(description="Время остановки, например 05:50.")],
    service: ReferenceScheduleServiceDep,
) -> Response:
    """Удалить одну остановку из расписания."""

    await service.delete_entry(variant_id, station_id, time)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@rest_router.post(
    "/import",
    response_model=list[ImportReportEntity],
    summary="Импортировать xlsx-расписания (REST)",
    description=(
        "Загружает один или несколько xlsx-файлов и добавляет недостающие "
        "варианты и времена остановок. Существующие записи не изменяются." + _REST_NOTE
    ),
    response_description="Отчёты по загруженным файлам.",
)
async def import_reference_schedules(
    session: SessionDep,
    files: Annotated[list[UploadFile], File(description="xlsx-файлы расписаний.")],
    season: Annotated[str | None, Form(description="Название сезона.")] = None,
    season_start: Annotated[dt.date | None, Form(description="Начало сезона.")] = None,
    season_end: Annotated[dt.date | None, Form(description="Конец сезона.")] = None,
    days: Annotated[str, Form(description="labor,saturday,sunday")] = "labor",
    route: Annotated[str | None, Form(description="Номер маршрута, если не определяется.")] = None,
    dry_run: Annotated[bool, Form(description="Только разобрать, без записи.")] = False,
    strict: Annotated[bool, Form(description="Предупреждения считать ошибками.")] = False,
    station_map: Annotated[str | None, Form(description="JSON-карта остановок.")] = None,
) -> list[ImportReportEntity]:
    """Импортировать загруженные файлы и вернуть отчёт по каждому."""

    try:
        station_map_value = parse_station_map(station_map)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    options = ImportOptions(
        season_name=season,
        season_start=season_start,
        season_end=season_end,
        route_number=route,
        default_flags=parse_day_flags(days),
        station_map=station_map_value,
        dry_run=dry_run,
        strict=strict,
    )
    payloads = [
        (Path(upload.filename or "upload.xlsx").name, await upload.read()) for upload in files
    ]
    try:
        reports = await import_uploaded_files(session, payloads, options)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return [ImportReportEntity(**report.to_dict()) for report in reports]
