"""Схемы REST-статистики движения транспорта.

Эндпоинты ``/api/v1/analytics`` не являются командами протокола портала: это
собственные ресурсы сервиса, которые считают показатели по накопленной
истории GPS-наблюдений. Поэтому их поля описывают не конверт команды, а
готовый отчёт для карты и панели аналитики.

Норма прибытия берётся из эталонного расписания, если оно импортировано для
пары «маршрут — остановка»; иначе используется медиана фактических интервалов.
Источник плана перечислен в ``meta.plan_sources``.
"""

import datetime as dt
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AnalyticsStatus(StrEnum):
    """Статус прибытия относительно ожидаемого интервала."""

    ON_TIME = "onTime"
    LATE = "late"
    EARLY = "early"


class AnalyticsOverviewData(BaseModel):
    """Параметры расчёта статистики за месяц."""

    model_config = ConfigDict(populate_by_name=True)

    month: str | None = Field(
        default=None,
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Месяц в формате `YYYY-MM`. Без значения — текущий месяц.",
    )
    day_type: Literal["", "weekdays", "weekends"] = Field(
        default="",
        alias="dayType",
        description="Тип дней: все, будни или выходные.",
    )
    part_id: Literal["", "morning", "afternoon", "evening"] = Field(
        default="",
        alias="partId",
        description="Часть дня: утро (06–12), день (12–17), вечер (17–24).",
    )
    route_id: int | None = Field(
        default=None,
        alias="routeId",
        description="Идентификатор маршрута.",
    )
    stop_id: int | None = Field(
        default=None,
        alias="stopId",
        description="Идентификатор остановки.",
    )
    subroute_id: int | None = Field(
        default=None,
        alias="subrouteId",
        description=(
            "Идентификатор подмаршрута (направления). Ограничивает расчёт "
            "прибытиями в этом направлении."
        ),
    )
    lookback: int | None = Field(
        default=None,
        ge=1,
        le=24,
        description="Сколько месяцев назад показывать в динамике.",
    )


class AnalyticsTripsData(BaseModel):
    """Параметры детализации рейсов по ячейке тепловой матрицы."""

    model_config = ConfigDict(populate_by_name=True)

    month: str = Field(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Месяц в формате `YYYY-MM`.",
    )
    day: int = Field(ge=1, le=31, description="День месяца.")
    group: Literal["route", "stop"] = Field(
        description="Группировка ячейки: маршрут или остановка.",
    )
    id: int = Field(ge=1, description="Идентификатор маршрута или остановки.")
    day_type: Literal["", "weekdays", "weekends"] = Field(
        default="",
        alias="dayType",
        description="Тип дней.",
    )
    part_id: Literal["", "morning", "afternoon", "evening"] = Field(
        default="",
        alias="partId",
        description="Часть дня.",
    )
    route_id: int | None = Field(
        default=None,
        alias="routeId",
        description="Фильтр по маршруту, совпадающий с фильтром отчёта.",
    )
    stop_id: int | None = Field(
        default=None,
        alias="stopId",
        description="Фильтр по остановке, совпадающий с фильтром отчёта.",
    )
    subroute_id: int | None = Field(
        default=None,
        alias="subrouteId",
        description="Фильтр по направлению, совпадающий с фильтром отчёта.",
    )


class AnalyticsCounts(BaseModel):
    """Агрегат по маршруту, остановке, дню или часу."""

    count: int = Field(description="Сколько прибытий учтено.")
    rate: int | None = Field(
        default=None,
        description="Доля прибытий в допуске, проценты.",
    )
    score: int | None = Field(
        default=None,
        description="Индекс: доля в допуске за вычетом половины доли опозданий >10 мин.",
    )
    average: float | None = Field(
        default=None,
        description=(
            "Среднее отклонение от нормы, минуты (со знаком). Модуль используется "
            "для сортировки матрицы и рейтинга по величине отклонения."
        ),
    )


class AnalyticsTail(BaseModel):
    """Доля опозданий сверх порога."""

    threshold: int = Field(description="Порог опоздания, минуты.")
    rate: float | None = Field(default=None, description="Доля от всех прибытий, проценты.")


class AnalyticsSummary(BaseModel):
    """Сводные показатели отчёта.

    ``average`` и ``median`` считаются по **всем** прибытиям, включая ранние и
    своевременные. Показатели только по опоздавшим вынесены в ``late_average``
    и ``late_median``. ``missed``, ``missing`` и ``cancelled`` определяются
    только при наличии эталонного расписания: иначе равны ``None``.
    """

    count: int = Field(description="Сколько прибытий учтено.")
    rate: int | None = Field(default=None, description="Доля прибытий в допуске, проценты.")
    score: int | None = Field(default=None, description="Индекс пунктуальности, 0–100.")
    average: float | None = Field(
        default=None,
        description="Среднее отклонение по всем прибытиям, минуты.",
    )
    median: float | None = Field(
        default=None,
        description="Медиана отклонения по всем прибытиям, минуты.",
    )
    late_average: float | None = Field(
        default=None,
        serialization_alias="lateAverage",
        description="Среднее опоздание среди опоздавших прибытий, минуты.",
    )
    late_median: float | None = Field(
        default=None,
        serialization_alias="lateMedian",
        description="Медиана опозданий среди опоздавших прибытий, минуты.",
    )
    early: int | None = Field(
        default=None,
        description="Сколько прибытий раньше графика (выбежали вперёд).",
    )
    early_rate: float | None = Field(
        default=None,
        serialization_alias="earlyRate",
        description="Доля прибытий раньше графика, проценты.",
    )
    missed: int | None = Field(
        default=None,
        description=("Ожидаемые по расписанию рейсы без прибытия. ``None`` — расписания нет."),
    )
    missing: int | None = Field(
        default=None,
        description=(
            "Рейсы без наблюдения GPS: ожидаемые, но на маршруте не было меток. "
            "``None`` — расписания нет."
        ),
    )
    cancelled: int | None = Field(
        default=None,
        description=(
            "Пропущенные рейсы при работающем маршруте (выпавшие без потери GPS). "
            "``None`` — расписания нет."
        ),
    )
    p90: int | None = Field(default=None, description="90-й перцентиль опозданий, минуты.")
    p95: int | None = Field(default=None, description="95-й перцентиль опозданий, минуты.")
    tails: list[AnalyticsTail] = Field(
        default_factory=list,
        description="Доли опозданий сверх порогов.",
    )


class AnalyticsIntervals(BaseModel):
    """Регулярность интервалов движения."""

    samples: int = Field(description="Сколько интервалов между прибытиями учтено.")
    rate: int | None = Field(
        default=None,
        description="Доля интервалов в допуске от ожидаемого, проценты.",
    )
    paired: int | None = Field(default=None, description="Сколько прибытий сдвоено.")


class AnalyticsRanking(BaseModel):
    """Рейтинги по маршрутам и остановкам."""

    route: dict[int, AnalyticsCounts] = Field(
        default_factory=dict,
        description="Показатели по маршрутам.",
    )
    stop: dict[int, AnalyticsCounts] = Field(
        default_factory=dict,
        description="Показатели по остановкам.",
    )


class AnalyticsCarrier(BaseModel):
    """Показатели перевозчика и его контактные данные.

    Перевозчик определяется по номеру маршрута, потому что портал не отдаёт
    поле ``companyName``. Сортировка панели — по доле опозданий
    (``late_share``) по убыванию: первыми идут компании, чьи автобусы чаще
    отстают от графика.
    """

    name: str = Field(description="Полное название перевозчика.")
    short: str | None = Field(default=None, description="Краткое название.")
    routes: int = Field(description="Сколько маршрутов в расчёте.")
    route_numbers: list[str] = Field(
        default_factory=list,
        serialization_alias="routeNumbers",
        description="Номера маршрутов в расчёте.",
    )
    count: int = Field(description="Сколько прибытий учтено.")
    rate: int | None = Field(default=None, description="Доля прибытий в допуске, проценты.")
    score: int | None = Field(default=None, description="Индекс пунктуальности, 0–100.")
    late: int = Field(default=0, description="Сколько прибытий с опозданием.")
    early: int = Field(default=0, description="Сколько прибытий раньше графика.")
    late_share: float | None = Field(
        default=None,
        serialization_alias="lateShare",
        description="Доля опозданий от всех прибытий, проценты.",
    )
    average_delay: float | None = Field(
        default=None,
        serialization_alias="averageDelay",
        description="Среднее отклонение по всем прибытиям, минуты.",
    )
    median_delay: float | None = Field(
        default=None,
        serialization_alias="medianDelay",
        description="Медиана отклонения по всем прибытиям, минуты.",
    )
    director: str | None = Field(default=None, description="Руководитель.")
    address: str | None = Field(default=None, description="Адрес местонахождения.")
    phone: str | None = Field(default=None, description="Телефон.")
    email: str | None = Field(default=None, description="Адрес электронной почты.")


class AnalyticsCarriers(BaseModel):
    """Рейтинг перевозчиков."""

    entries: list[AnalyticsCarrier] = Field(
        default_factory=list,
        description="Перевозчики по убыванию доли опозданий.",
    )
    unassigned: int = Field(
        default=0,
        description="Маршруты без сведений о перевозчике, исключённые из рейтинга.",
    )


class AnalyticsCells(BaseModel):
    """Тепловая матрица по дням месяца."""

    route: dict[int, AnalyticsCounts] = Field(
        default_factory=dict,
        description="Ячейки по маршрутам, ключ — `route_id * 32 + day`.",
    )
    stop: dict[int, AnalyticsCounts] = Field(
        default_factory=dict,
        description="Ячейки по остановкам, ключ — `stop_id * 32 + day`.",
    )


class AnalyticsPoint(BaseModel):
    """Точка динамики по месяцу."""

    month: str = Field(description="Месяц в формате `YYYY-MM`.")
    label: str = Field(description="Название месяца.")
    rate: int | None = Field(default=None, description="Доля прибытий в допуске, проценты.")


class AnalyticsPeriod(BaseModel):
    """Период и фильтры, к которым относится отчёт."""

    month: str = Field(description="Месяц отчёта.")
    since: dt.datetime = Field(serialization_alias="since", description="Начало периода (UTC).")
    until: dt.datetime = Field(serialization_alias="until", description="Конец периода (UTC).")
    day_type: str = Field(default="", serialization_alias="dayType", description="Тип дней.")
    part_id: str = Field(default="", serialization_alias="partId", description="Часть дня.")
    route_id: int | None = Field(
        default=None,
        serialization_alias="routeId",
        description="Фильтр по маршруту.",
    )
    stop_id: int | None = Field(
        default=None,
        serialization_alias="stopId",
        description="Фильтр по остановке.",
    )
    subroute_id: int | None = Field(
        default=None,
        serialization_alias="subrouteId",
        description="Фильтр по направлению (подмаршруту).",
    )


class AnalyticsDefects(BaseModel):
    """Счётчики дефектных GPS-наблюдений.

    Используются для контроля качества данных: резкие скачки координат и
    «залипание» приёмника исключаются из расчёта, поэтому их количество важно
    видеть отдельно. ``off_route`` — число движущихся меток дальше
    ``off_route_tolerance_m`` от ближайшей остановки подмаршрута.
    """

    model_config = ConfigDict(populate_by_name=True)

    big_jump: int = Field(
        default=0,
        serialization_alias="bigJump",
        description="Сколько меток исключено как резкий скачок координаты.",
    )
    stuck: int = Field(default=0, description="Сколько серий залипания координаты.")
    off_route: int = Field(
        default=0,
        serialization_alias="offRoute",
        description="Сколько движущихся меток вне линии маршрута.",
    )
    gps_loss: int = Field(
        default=0,
        serialization_alias="gpsLoss",
        description="Сколько разрывов в наблюдениях GPS сверх допустимого.",
    )


class AnalyticsMeta(BaseModel):
    """Диагностика расчёта."""

    positions: int = Field(description="Сколько GPS-меток обработано.")
    visits: int = Field(description="Сколько посещений остановок распознано.")
    samples: int = Field(description="Сколько интервалов прибытия учтено.")
    truncated: bool = Field(
        default=False,
        description="Обработка ограничена лимитом меток; данные неполные.",
    )
    utc_offset_hours: int = Field(
        default=5,
        serialization_alias="utcOffsetHours",
        description="Смещение местного времени, часы.",
    )
    stop_radius_m: float = Field(
        default=45.0,
        serialization_alias="stopRadiusM",
        description="Радиус геозоны остановки, метры.",
    )
    max_positions: int = Field(
        default=500_000,
        serialization_alias="maxPositions",
        description="Предел обработанных GPS-меток.",
    )
    defects: AnalyticsDefects = Field(
        default_factory=AnalyticsDefects,
        description="Счётчики дефектных наблюдений.",
    )
    plan_sources: list[str] = Field(
        default_factory=list,
        serialization_alias="planSources",
        description="Источники нормы прибытия в отчёте: `schedule` и/или `median`.",
    )


class AnalyticsOverview(BaseModel):
    """Отчёт статистики движения за месяц по GPS-наблюдениям."""

    source: Literal["vehicle_positions"] = Field(
        default="vehicle_positions",
        description="Источник данных: история GPS-наблюдений.",
    )
    generated_at: dt.datetime = Field(
        serialization_alias="generatedAt",
        description="Время расчёта (UTC).",
    )
    period: AnalyticsPeriod = Field(description="Период и фильтры отчёта.")
    meta: AnalyticsMeta = Field(description="Диагностика расчёта.")
    points: list[AnalyticsPoint] = Field(
        default_factory=list,
        description="Динамика по месяцам окна расчёта.",
    )
    summary: AnalyticsSummary = Field(description="Сводные показатели.")
    intervals: AnalyticsIntervals = Field(description="Регулярность интервалов.")
    ranking: AnalyticsRanking = Field(description="Рейтинги.")
    carriers: AnalyticsCarriers = Field(description="Рейтинг перевозчиков.")
    cells: AnalyticsCells = Field(description="Тепловая матрица.")
    hours: dict[int, AnalyticsCounts] = Field(
        default_factory=dict,
        description="Показатели по часам ожидаемого прибытия.",
    )


class AnalyticsTrip(BaseModel):
    """Одно наблюдённое прибытие для детализации."""

    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(description="Идентификатор записи.")
    run_id: str = Field(serialization_alias="runId", description="Идентификатор серии.")
    day: int = Field(description="День месяца.")
    route: int = Field(description="Идентификатор маршрута.")
    stop: int = Field(description="Идентификатор остановки.")
    plan: int = Field(description="Ожидаемое прибытие, минуты от начала суток.")
    deviation: int | None = Field(
        default=None,
        description="Отклонение от ожидаемого времени, минуты.",
    )
    status: AnalyticsStatus = Field(description="Статус прибытия.")


class AnalyticsTrips(BaseModel):
    """Детализация рейсов по выбранной ячейке матрицы."""

    month: str = Field(description="Месяц.")
    day: int = Field(description="День месяца.")
    group: Literal["route", "stop"] = Field(description="Группировка ячейки.")
    id: int = Field(description="Идентификатор маршрута или остановки.")
    trips: list[AnalyticsTrip] = Field(
        default_factory=list,
        description="Наблюдённые прибытия.",
    )


class AnalyticsRealtimeItem(BaseModel):
    """Сверка прогноза портала с плановым временем расписания.

    Прогноз берётся из таблицы ``station_forecasts`` — её наполняет коллектор
    командой ``getStationForecasts.php``. Момент прибытия восстанавливается как
    ``updated_at`` строки плюс ``arrival_time_in_sec``, затем переводится в
    местное время. ``plan`` — ближайшее плановое время того же маршрута на этой
    остановке для соответствующего типа дня; ``None``, если расписание для пары
    не импортировано или прогноз выходит за окно сопоставления.
    """

    model_config = ConfigDict(populate_by_name=True)

    station_id: int = Field(serialization_alias="stationId", description="Остановка.")
    route_id: int = Field(serialization_alias="routeId", description="Маршрут.")
    route_number: str = Field(
        serialization_alias="routeNumber",
        description="Номер маршрута.",
    )
    subroute_id: int | None = Field(
        default=None,
        serialization_alias="subrouteId",
        description="Подмаршрут (направление).",
    )
    device_code: str = Field(
        serialization_alias="deviceCode",
        description="Код навигационного устройства.",
    )
    where_go: str = Field(
        default="",
        serialization_alias="whereGo",
        description="Направление движения по данным портала.",
    )
    predicted_at: dt.datetime | None = Field(
        default=None,
        serialization_alias="predictedAt",
        description="Ожидаемое прибытие, местное время без часового пояса.",
    )
    arrival_in_sec: int = Field(
        serialization_alias="arrivalInSec",
        description="Сколько секунд оставалось до прибытия на момент прогноза.",
    )
    plan: int | None = Field(
        default=None,
        description="Плановое прибытие, минуты от начала суток.",
    )
    deviation: int | None = Field(
        default=None,
        description="Отклонение прогноза от плана, минуты (со знаком).",
    )
    status: AnalyticsStatus | None = Field(
        default=None,
        description="Статус прогноза; ``None`` без планового времени.",
    )
    updated_at: dt.datetime = Field(
        serialization_alias="updatedAt",
        description="Когда портал отдал прогноз (UTC).",
    )


class AnalyticsRealtime(BaseModel):
    """Сверка прогнозов портала с расписанием в реальном времени.

    Ресурс не строит архивных метрик: он только сопоставляет свежие прогнозы
    прибытия с плановым временем и показывает отклонение, чтобы дежурный видел
    отставание транспорта до того, как появятся GPS-наблюдения.
    """

    source: Literal["station_forecasts"] = Field(
        default="station_forecasts",
        description="Источник прогнозов.",
    )
    available: bool = Field(
        description="Есть ли свежие прогнозы в выбранном окне.",
    )
    generated_at: dt.datetime = Field(
        serialization_alias="generatedAt",
        description="Время расчёта (UTC).",
    )
    window_minutes: int = Field(
        serialization_alias="windowMinutes",
        description="Сколько минут назад принят прогноз, чтобы считаться свежим.",
    )
    forecasts: int = Field(description="Сколько свежих прогнозов учтено.")
    stale: int = Field(description="Сколько прогнозов устарело и исключено.")
    items: list[AnalyticsRealtimeItem] = Field(
        default_factory=list,
        description="Сверки по убыванию модуля отклонения.",
    )
