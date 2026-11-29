"""REST-эндпоинты статистики движения транспорта.

Ресурсы публикуются только под версионированным префиксом и не требуют учётных
данных контроллера: показатели считаются по истории GPS-наблюдений, которую
собирает фоновый коллектор сервиса.

Кроме отчёта за месяц модуль публикует его выгрузку в CSV/XLSX и сверку живых
прогнозов прибытия с плановым расписанием. Выгрузка повторяет фильтры панели,
а сверка отвечает на вопрос «насколько сейчас отстаёт транспорт», пока
архивных GPS-наблюдений за сегодня ещё нет.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import AnalyticsServiceDep, RealtimeServiceDep
from app.schemas.analytics import (
    AnalyticsOverview,
    AnalyticsOverviewData,
    AnalyticsRealtime,
    AnalyticsTrips,
    AnalyticsTripsData,
)
from app.services.analytics_export import build_csv, build_xlsx

rest_router = APIRouter(tags=["REST API: Analytics"])

_MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
_XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

DayType = Literal["", "weekdays", "weekends"]
PartId = Literal["", "morning", "afternoon", "evening"]


async def overview_query(
    month: Annotated[
        str | None,
        Query(
            pattern=_MONTH_PATTERN,
            description="Месяц в формате `YYYY-MM`. Без значения — текущий месяц.",
        ),
    ] = None,
    day_type: Annotated[
        DayType,
        Query(alias="dayType", description="Тип дней: все, будни или выходные."),
    ] = "",
    part_id: Annotated[
        PartId,
        Query(
            alias="partId",
            description="Часть дня: утро (06–12), день (12–17), вечер (17–24).",
        ),
    ] = "",
    route_id: Annotated[
        int | None,
        Query(alias="routeId", description="Идентификатор маршрута."),
    ] = None,
    stop_id: Annotated[
        int | None,
        Query(alias="stopId", description="Идентификатор остановки."),
    ] = None,
    subroute_id: Annotated[
        int | None,
        Query(
            alias="subrouteId",
            description=(
                "Идентификатор подмаршрута (направления). Ограничивает расчёт "
                "прибытиями этого направления."
            ),
        ),
    ] = None,
    lookback: Annotated[
        int | None,
        Query(
            ge=1,
            le=24,
            description="Сколько месяцев назад показывать в динамике.",
        ),
    ] = None,
) -> AnalyticsOverviewData:
    """Собрать параметры отчёта из строки запроса."""

    return AnalyticsOverviewData.model_validate(
        {
            "month": month,
            "dayType": day_type,
            "partId": part_id,
            "routeId": route_id,
            "stopId": stop_id,
            "subrouteId": subroute_id,
            "lookback": lookback,
        }
    )


OverviewQueryDep = Annotated[AnalyticsOverviewData, Depends(overview_query)]


@rest_router.get(
    "/analytics/overview",
    response_model=AnalyticsOverview,
    summary="Получить статистику движения за месяц (REST)",
    description=(
        "Считает пунктуальность и регулярность движения по накопленной истории "
        "GPS-наблюдений (`vehicle_positions`). Норма прибытия для пары "
        "«маршрут — остановка» — эталонное расписание, если оно импортировано; "
        "иначе медиана фактических интервалов за месяц.\n\n"
        "Результат содержит сводные показатели, рейтинги маршрутов и остановок, "
        "тепловую матрицу по дням, распределение по часам, рейтинг перевозчиков "
        "и динамику по месяцам. Если истории за период нет, возвращается пустой "
        "отчёт с нулями и `rate = null`.\n\n"
        "Фильтр `subrouteId` ограничивает расчёт прибытиями выбранного "
        "направления. Плановое расписание портала задано для маршрута целиком и "
        "не различает направления, поэтому в этом режиме выпавшие рейсы "
        "(`missed`, `missing`, `cancelled`) не считаются и равны `null`.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не передаются: "
        "это собственный ресурс сервиса, а не команда протокола портала."
    ),
    response_description="Отчёт статистики за месяц.",
)
async def get_analytics_overview(
    data: OverviewQueryDep,
    service: AnalyticsServiceDep,
) -> AnalyticsOverview:
    """Вернуть статистику движения за месяц."""

    return await service.overview(data)


@rest_router.get(
    "/analytics/export.csv",
    response_class=Response,
    summary="Выгрузить статистику за месяц в CSV (REST)",
    description=(
        "Возвращает отчёт статистики в CSV с теми же фильтрами, что и "
        "`GET /analytics/overview`. Разделитель — точка с запятой, десятичная "
        "запятая, кодировка UTF-8 с BOM: файл открывается в русской локали "
        "табличных редакторов без настроек импорта.\n\n"
        "Выгрузка повторяет текущие фильтры панели: месяц, тип дней, часть дня, "
        "маршрут, остановку и направление. Строки маршрутов и остановок "
        "упорядочены по модулю среднего отклонения — первыми идут самые "
        "отклоняющиеся от нормы."
    ),
    responses={
        200: {
            "content": {"text/csv": {"schema": {"type": "string", "format": "binary"}}},
            "description": "CSV-выгрузка отчёта.",
        }
    },
)
async def export_analytics_csv(
    data: OverviewQueryDep,
    service: AnalyticsServiceDep,
) -> Response:
    """Выгрузить отчёт за месяц в CSV."""

    report = await service.overview(data)
    routes, stops = await service.labels()
    payload = build_csv(report, routes=routes, stops=stops)
    return Response(
        content=payload,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": _attachment(f"surbus-analytics-{report.period.month}.csv")},
    )


@rest_router.get(
    "/analytics/export.xlsx",
    response_class=Response,
    summary="Выгрузить статистику за месяц в XLSX (REST)",
    description=(
        "Возвращает отчёт статистики в книге XLSX с теми же фильтрами, что и "
        "`GET /analytics/overview`. Каждая таблица отчёта — отдельный лист: "
        "параметры, сводка, маршруты, остановки, перевозчики, часы и дефекты."
    ),
    responses={
        200: {
            "content": {_XLSX_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}}},
            "description": "Книга XLSX с таблицами отчёта.",
        }
    },
)
async def export_analytics_xlsx(
    data: OverviewQueryDep,
    service: AnalyticsServiceDep,
) -> Response:
    """Выгрузить отчёт за месяц в XLSX."""

    report = await service.overview(data)
    routes, stops = await service.labels()
    payload = build_xlsx(report, routes=routes, stops=stops)
    return Response(
        content=payload,
        media_type=_XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": _attachment(f"surbus-analytics-{report.period.month}.xlsx")
        },
    )


@rest_router.get(
    "/analytics/trips",
    response_model=AnalyticsTrips,
    summary="Получить детализацию прибытий по ячейке матрицы (REST)",
    description=(
        "Возвращает наблюдённые прибытия для конкретного дня и маршрута или "
        "остановки — для раскрытия ячейки тепловой матрицы отчёта.\n\n"
        "Фильтры `dayType`, `partId`, `routeId`, `stopId` и `subrouteId` должны "
        "совпадать с фильтрами запроса статистики, иначе детализация не совпадёт "
        "с матрицей."
    ),
    response_description="Список наблюдённых прибытий за день.",
)
async def get_analytics_trips(
    service: AnalyticsServiceDep,
    month: Annotated[
        str,
        Query(pattern=_MONTH_PATTERN, description="Месяц в формате `YYYY-MM`."),
    ],
    day: Annotated[int, Query(ge=1, le=31, description="День месяца.")],
    group: Annotated[
        Literal["route", "stop"],
        Query(description="Группировка ячейки: маршрут или остановка."),
    ],
    id: Annotated[int, Query(ge=1, description="Идентификатор маршрута или остановки.")],
    day_type: Annotated[
        DayType,
        Query(alias="dayType", description="Тип дней."),
    ] = "",
    part_id: Annotated[
        PartId,
        Query(alias="partId", description="Часть дня."),
    ] = "",
    route_id: Annotated[
        int | None,
        Query(alias="routeId", description="Фильтр по маршруту, как в отчёте."),
    ] = None,
    stop_id: Annotated[
        int | None,
        Query(alias="stopId", description="Фильтр по остановке, как в отчёте."),
    ] = None,
    subroute_id: Annotated[
        int | None,
        Query(alias="subrouteId", description="Фильтр по направлению, как в отчёте."),
    ] = None,
) -> AnalyticsTrips:
    """Вернуть детализацию прибытий выбранной ячейки."""

    data = AnalyticsTripsData.model_validate(
        {
            "month": month,
            "day": day,
            "group": group,
            "id": id,
            "dayType": day_type,
            "partId": part_id,
            "routeId": route_id,
            "stopId": stop_id,
            "subrouteId": subroute_id,
        }
    )
    return await service.trips(data)


@rest_router.get(
    "/analytics/realtime",
    response_model=AnalyticsRealtime,
    summary="Сверить прогнозы прибытия с расписанием (REST)",
    description=(
        "Сопоставляет свежие прогнозы портала (`station_forecasts`) с плановым "
        "временем эталонного расписания и возвращает отклонение в минутах.\n\n"
        "Прогноз считается свежим, если портал отдал его не раньше "
        "`windowMinutes` назад. Ожидаемый момент прибытия восстанавливается как "
        "время получения прогноза плюс `arrival_time_in_sec` и переводится в "
        "местное время. Если для пары «маршрут — остановка» расписание не "
        "импортировано или прогноз выходит за окно сопоставления, `plan` и "
        "`deviation` равны `null`.\n\n"
        "Ресурс не заменяет архивную статистику: он показывает текущее "
        "отставание до появления GPS-наблюдений за сегодня."
    ),
    response_description="Сверка прогнозов, худшие отклонения первыми.",
)
async def get_analytics_realtime(
    service: RealtimeServiceDep,
    route_id: Annotated[
        int | None,
        Query(alias="routeId", description="Фильтр по маршруту."),
    ] = None,
    window_minutes: Annotated[
        int,
        Query(
            alias="windowMinutes",
            ge=1,
            le=240,
            description="Сколько минут назад принят прогноз, чтобы считаться свежим.",
        ),
    ] = 30,
    limit: Annotated[
        int,
        Query(ge=1, le=500, description="Сколько сверок вернуть."),
    ] = 50,
) -> AnalyticsRealtime:
    """Вернуть сверку прогнозов с расписанием."""

    return await service.check(
        route_id=route_id,
        window_minutes=window_minutes,
        limit=limit,
    )


def _attachment(filename: str) -> str:
    """Значение заголовка скачивания файла."""

    return f'attachment; filename="{filename}"'
