"""Расчёт статистики движения транспорта по истории GPS-наблюдений.

Портал не отдаёт архив поездок, поэтому статистика строится по собственной
истории ``vehicle_positions``. Норма прибытия для пары «маршрут — остановка»
берётся из эталонного расписания (``reference_schedules``), если оно
импортировано; иначе её роль играет медиана фактических интервалов между
прибытиями за месяц. Отклонение от этой нормы и есть показатель
пунктуальности: ``onTime`` — в пределах допуска, ``late`` и ``early`` — за ним.
Источник нормы по каждому прибытию сохраняется в ``_Sample.source`` и попадает
в ``meta.plan_sources``.

Геозоны остановок строятся по геометрии подмаршрутов (``route_stations``):
прибытие фиксируется, когда отрезок между двумя соседними GPS-метками
проходит ближе радиуса к остановке. Идентификаторы остановок сопоставляются
со справочником ``stations`` по нормализованному имени и координатам — так же,
как это делает фронтенд, поэтому ключи рейтингов и тепловой матрицы совпадают
с идентификаторами остановок на карте.

Дефектные наблюдения не попадают в расчёт: метки с ``big_jump`` отбрасываются
целиком, серии «залипания» координаты и разрывы GPS учитываются отдельно как
диагностика, а движущиеся метки вне коридора маршрута считаются точками «вне
линии».
"""

import bisect
import datetime as dt
import itertools
import math
import re
import statistics
from dataclasses import dataclass, field

from app.core.companies import CompanyProfile, company_for_route
from app.core.config import AnalyticsSettings
from app.repositories.analytics import (
    AnalyticsRepository,
    PositionRow,
    RoutePointRow,
    RouteRow,
    RouteStationRow,
    ScheduleRow,
)
from app.schemas.analytics import (
    AnalyticsCarrier,
    AnalyticsCarriers,
    AnalyticsCells,
    AnalyticsCounts,
    AnalyticsDefects,
    AnalyticsIntervals,
    AnalyticsMeta,
    AnalyticsOverview,
    AnalyticsOverviewData,
    AnalyticsPeriod,
    AnalyticsPoint,
    AnalyticsRanking,
    AnalyticsStatus,
    AnalyticsSummary,
    AnalyticsTail,
    AnalyticsTrip,
    AnalyticsTrips,
    AnalyticsTripsData,
)
from app.services.analytics_cache import TTLCache

_EARTH_RADIUS_M = 6_371_000.0
_METERS_PER_DEGREE_LAT = 111_320.0

_MONTH_LABELS = (
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
)

_DAY_PARTS: dict[str, tuple[int, int]] = {
    "morning": (6, 12),
    "afternoon": (12, 17),
    "evening": (17, 24),
}

_DEPOT_NAMES = frozenset({"спопат (парк)", "стн (парк)"})
_DEPOT_DESCRIPTION = "посадки/высадкинет"

_SCHEDULE_WEEKDAYS = "weekdays"
_SCHEDULE_WEEKENDS = "weekends"

_SOURCE_SCHEDULE = "schedule"
_SOURCE_MEDIAN = "median"


@dataclass(slots=True)
class _Stop:
    """Геозона остановки подмаршрута."""

    station_id: int
    lat: float
    lng: float


@dataclass(slots=True)
class _StopRing:
    """Остановки подмаршрута, отсортированные по широте.

    Параллельный список ``lats`` позволяет отбирать кандидатов по широтному
    диапазону через ``bisect`` вместо перебора всех остановок на каждый
    сегмент GPS-пути.
    """

    lats: list[float]
    stops: list[_Stop]


@dataclass(slots=True)
class _Segment:
    """Сегмент полилинии подмаршрута."""

    lat1: float
    lng1: float
    lat2: float
    lng2: float
    min_lat: float
    max_lat: float


@dataclass(slots=True)
class _RouteLine:
    """Сегменты полилинии подмаршрута для проверки меток «вне линии».

    Сегменты отсортированы по минимальной широте: ``bisect`` по ``min_lats``
    ограничивает перебор кандидатов, не просматривая всю геометрию маршрута.
    ``max_span`` — наибольшая широтная протяжённость сегмента: она расширяет
    окно поиска достаточно, чтобы не пропустить длинный сегмент.
    """

    min_lats: list[float]
    max_span: float
    segments: list[_Segment]


@dataclass(slots=True)
class _Visit:
    """Зафиксированное прибытие транспорта на остановку."""

    device_code: str
    rid: int
    srid: int
    station_id: int
    nav_time: dt.datetime


@dataclass(slots=True)
class _Expectation:
    """Ожидаемый по расписанию рейс, для которого не нашлось прибытия."""

    rid: int
    station_id: int
    month: str
    day: int
    weekday: int
    hour: int
    gps_lost: bool
    trip_id: int


@dataclass(slots=True)
class _Sample:
    """Одно прибытие относительно ожидаемой нормы."""

    rid: int
    srid: int
    station_id: int
    month: str
    day: int
    weekday: int
    hour: int
    plan: int
    deviation: int
    interval_s: int
    status: AnalyticsStatus
    source: str
    expected_interval_s: int | None = None
    trip_id: int | None = None


@dataclass(slots=True)
class _Defects:
    """Накопитель счётчиков дефектных наблюдений."""

    big_jump: int = 0
    stuck: int = 0
    off_route: int = 0
    gps_loss: int = 0

    def to_schema(self) -> AnalyticsDefects:
        """Преобразовать накопитель в модель ответа."""

        return AnalyticsDefects(
            big_jump=self.big_jump,
            stuck=self.stuck,
            off_route=self.off_route,
            gps_loss=self.gps_loss,
        )


@dataclass(slots=True)
class _Analysis:
    """Промежуточный результат обработки GPS-меток."""

    positions: int
    visits: int
    samples: list[_Sample]
    expectations: list[_Expectation]
    expectations_known: bool
    defects: _Defects
    truncated: bool


@dataclass(slots=True)
class _CarrierAccumulator:
    """Накопитель показателей перевозчика."""

    name: str
    profile: CompanyProfile | None
    routes: set[str] = field(default_factory=set)
    samples: list[_Sample] = field(default_factory=list)


_Schedules = dict[tuple[int, int], dict[str, list[tuple[int, int]]]]
_StationsBySubroute = dict[int, frozenset[int]]
_VisitsKey = tuple[str, str, int | None]
_VisitsValue = tuple[
    int,
    list[_Visit],
    _Schedules,
    _Defects,
    _StationsBySubroute,
    bool,
]
_OverviewKey = tuple[
    str,
    str,
    str,
    str,
    str,
    str,
    int | None,
    int | None,
    int | None,
    int,
]
_TripsKey = tuple[
    str,
    str,
    str,
    str,
    int,
    str,
    int,
    str,
    str,
    int | None,
    int | None,
    int | None,
]

# Посещения и готовые ответы кэшируются в памяти процесса: это основная
# оптимизация повторных запросов статистики. Размер кэша ограничен, чтобы
# история за несколько месяцев не занимала неограниченно много памяти.
_VISITS_CACHE: TTLCache[_VisitsKey, _VisitsValue] = TTLCache(8)
_OVERVIEW_CACHE: TTLCache[_OverviewKey, AnalyticsOverview] = TTLCache(16)
_TRIPS_CACHE: TTLCache[_TripsKey, AnalyticsTrips] = TTLCache(16)


def clear_caches() -> None:
    """Очистить кэши расчётов (используется в тестах)."""

    _VISITS_CACHE.clear()
    _OVERVIEW_CACHE.clear()
    _TRIPS_CACHE.clear()


@dataclass(slots=True)
class AnalyticsService:
    """Считает отчёт пунктуальности и детализацию прибытий."""

    _repository: AnalyticsRepository
    _settings: AnalyticsSettings

    async def overview(self, data: AnalyticsOverviewData) -> AnalyticsOverview:
        """Собрать отчёт за месяц по накопленным GPS-наблюдениям."""

        year, month = self._parse_month(data.month)
        lookback = data.lookback or self._settings.lookback_months
        months = self._month_sequence(year, month, lookback)
        since, _ = self._month_bounds(*months[0])
        _, until = self._month_bounds(*months[-1])
        month_key = f"{year:04d}-{month:02d}"

        key = (
            "overview",
            since.isoformat(),
            until.isoformat(),
            month_key,
            data.day_type,
            data.part_id,
            data.route_id,
            data.stop_id,
            data.subroute_id,
            lookback,
        )
        cached = _OVERVIEW_CACHE.get(key)
        if cached is not None:
            # ``generated_at`` описывает момент актуального ответа, поэтому у
            # кэшированной копии обновляем его на время выдачи.
            return cached.model_copy(update={"generated_at": dt.datetime.now(dt.UTC)})

        analysis = await self._analyze(
            since=since,
            until=until,
            route_id=data.route_id,
            subroute_id=data.subroute_id,
            day_type=data.day_type,
            part_id=data.part_id,
        )

        selected = [
            sample
            for sample in analysis.samples
            if sample.month == month_key
            and (data.route_id is None or sample.rid == data.route_id)
            and (data.stop_id is None or sample.station_id == data.stop_id)
            and (data.subroute_id is None or sample.srid == data.subroute_id)
        ]
        expectations = [
            expectation
            for expectation in analysis.expectations
            if expectation.month == month_key
            and (data.route_id is None or expectation.rid == data.route_id)
            and (data.stop_id is None or expectation.station_id == data.stop_id)
        ]
        routes = await self._repository.fetch_routes()
        period_since, period_until = self._month_bounds(year, month)
        plan_sources = sorted({sample.source for sample in selected})

        result = AnalyticsOverview(
            generated_at=dt.datetime.now(dt.UTC),
            period=AnalyticsPeriod(
                month=month_key,
                since=period_since,
                until=period_until,
                day_type=data.day_type,
                part_id=data.part_id,
                route_id=data.route_id,
                stop_id=data.stop_id,
                subroute_id=data.subroute_id,
            ),
            meta=AnalyticsMeta(
                positions=analysis.positions,
                visits=analysis.visits,
                samples=len(selected),
                truncated=analysis.truncated,
                utc_offset_hours=self._settings.utc_offset_hours,
                stop_radius_m=self._settings.stop_radius_m,
                max_positions=self._settings.max_positions,
                defects=analysis.defects.to_schema(),
                plan_sources=plan_sources,
            ),
            points=self._points(analysis.samples, months, month_key),
            summary=self._summary(selected, expectations, analysis.expectations_known),
            intervals=self._intervals(selected),
            ranking=self._ranking(selected),
            carriers=self._carriers(selected, routes),
            cells=self._cells(selected),
            hours=self._hours(selected),
        )
        _OVERVIEW_CACHE.put(key, result, self._settings.cache_ttl_s)
        return result

    async def trips(self, data: AnalyticsTripsData) -> AnalyticsTrips:
        """Вернуть наблюдённые прибытия выбранной ячейки матрицы."""

        year, month = self._parse_month(data.month)
        since, until = self._month_bounds(year, month)
        month_key = f"{year:04d}-{month:02d}"

        key = (
            "trips",
            since.isoformat(),
            until.isoformat(),
            month_key,
            data.day,
            data.group,
            data.id,
            data.day_type,
            data.part_id,
            data.route_id,
            data.stop_id,
            data.subroute_id,
        )
        cached = _TRIPS_CACHE.get(key)
        if cached is not None:
            return cached

        analysis = await self._analyze(
            since=since,
            until=until,
            route_id=data.route_id,
            subroute_id=data.subroute_id,
            day_type=data.day_type,
            part_id=data.part_id,
        )
        selected = [
            sample
            for sample in analysis.samples
            if sample.month == month_key
            and sample.day == data.day
            and (data.route_id is None or sample.rid == data.route_id)
            and (data.stop_id is None or sample.station_id == data.stop_id)
            and (data.subroute_id is None or sample.srid == data.subroute_id)
            and (sample.rid == data.id if data.group == "route" else sample.station_id == data.id)
        ]
        selected.sort(key=lambda sample: (sample.plan, sample.station_id, sample.rid))

        trips = [
            AnalyticsTrip(
                id=f"{month_key}-{data.day}-{sample.rid}-{sample.station_id}-{index}",
                run_id=f"{month_key}-{data.day}-{sample.rid}-{sample.station_id}",
                day=sample.day,
                route=sample.rid,
                stop=sample.station_id,
                plan=sample.plan,
                deviation=sample.deviation,
                status=sample.status,
            )
            for index, sample in enumerate(selected)
        ]

        result = AnalyticsTrips(
            month=month_key,
            day=data.day,
            group=data.group,
            id=data.id,
            trips=trips,
        )
        _TRIPS_CACHE.put(key, result, self._settings.cache_ttl_s)
        return result

    async def labels(self) -> tuple[dict[int, str], dict[int, str]]:
        """Подписи маршрутов и остановок для выгрузки отчёта."""

        routes = await self._repository.fetch_routes()
        stations = await self._repository.fetch_stations()
        return (
            {route.id: self._route_label(route) for route in routes},
            {station.id: station.name for station in stations},
        )

    @staticmethod
    def _route_label(route: RouteRow) -> str:
        """Подпись маршрута: номер и название без повторов."""

        number = f"№{route.number}"
        name = " ".join(route.name.split())
        if name and name.casefold() not in {
            route.number.casefold(),
            number.casefold(),
        }:
            return f"{number} · {name}"
        return number

    async def _analyze(
        self,
        *,
        since: dt.datetime,
        until: dt.datetime,
        route_id: int | None,
        subroute_id: int | None,
        day_type: str,
        part_id: str,
    ) -> _Analysis:
        """Построить посещения, норму прибытия и счётчики дефектов.

        При выборе направления посещения ограничиваются метками этого
        подмаршрута. Плановое расписание портала задано для маршрута целиком и
        не различает направления, поэтому выпавшие рейсы в режиме направления
        не считаются: их число было бы завышено вдвое.
        """

        (
            positions,
            visits,
            schedules,
            defects,
            stations_by_subroute,
            truncated,
        ) = await self._load_visits(
            since=since,
            until=until,
            route_id=route_id,
        )
        allowed: frozenset[int] | None = None
        expectations_known = True
        if subroute_id is not None:
            visits = [visit for visit in visits if visit.srid == subroute_id]
            allowed = stations_by_subroute.get(subroute_id, frozenset())
            expectations_known = False

        samples, expectations = self._build_samples(
            visits, schedules, since, until, allowed_stations=allowed
        )
        return _Analysis(
            positions=positions,
            visits=len(visits),
            samples=[
                sample for sample in samples if self._matches_sample(sample, day_type, part_id)
            ],
            expectations=[]
            if not expectations_known
            else [
                expectation
                for expectation in expectations
                if self._matches_expectation(expectation, day_type, part_id)
            ],
            expectations_known=expectations_known,
            defects=defects,
            truncated=truncated,
        )

    async def _load_visits(
        self,
        *,
        since: dt.datetime,
        until: dt.datetime,
        route_id: int | None,
    ) -> _VisitsValue:
        """Загрузить посещения периода, переиспользуя кэш.

        Посещения и эталонные расписания зависят только от окна времени и
        фильтра по маршруту, но не от типа дня и части дня: это позволяет
        отдать смену фильтров интерфейса без повторного чтения истории и
        детекции геозон.
        """

        key = (since.isoformat(), until.isoformat(), route_id)
        cached = _VISITS_CACHE.get(key)
        if cached is not None:
            return cached

        rows, truncated = await self._repository.fetch_positions(
            since=since,
            until=until,
            route_id=route_id,
            limit=self._settings.max_positions,
        )
        stops = await self._stop_index({row.srid for row in rows})
        lines = await self._route_lines({row.srid for row in rows})
        visits, defects = self._detect_visits(rows, stops, lines)
        schedules = await self._schedule_index({row.rid for row in rows})
        stations_by_subroute = {
            srid: frozenset(stop.station_id for stop in ring.stops) for srid, ring in stops.items()
        }
        value: _VisitsValue = (
            len(rows),
            visits,
            schedules,
            defects,
            stations_by_subroute,
            truncated,
        )
        _VISITS_CACHE.put(key, value, self._settings.cache_ttl_s)
        return value

    async def _schedule_index(self, route_ids: set[int]) -> _Schedules:
        """Собрать эталонные расписания по парам «маршрут — остановка».

        Пара считается обеспеченной расписанием только если для неё есть и
        будничный, и выходной набор — иначе дни второго типа потеряли бы норму.
        Такие пары остаются на медиане фактических интервалов.
        """

        rows: list[ScheduleRow] = await self._repository.fetch_schedules(sorted(route_ids))
        index: dict[tuple[int, int], dict[str, set[tuple[int, int]]]] = {}
        for row in rows:
            index.setdefault((row.route_id, row.station_id), {}).setdefault(
                row.day_type, set()
            ).add((row.minutes, row.trip_id))

        schedules: _Schedules = {}
        for pair, day_sets in index.items():
            weekdays = day_sets.get(_SCHEDULE_WEEKDAYS)
            weekends = day_sets.get(_SCHEDULE_WEEKENDS)
            if not weekdays or not weekends:
                continue
            schedules[pair] = {
                _SCHEDULE_WEEKDAYS: sorted(weekdays),
                _SCHEDULE_WEEKENDS: sorted(weekends),
            }
        return schedules

    async def _stop_index(self, subroute_ids: set[int]) -> dict[int, _StopRing]:
        """Сопоставить остановки подмаршрутов с идентификаторами справочника."""

        route_stations = await self._repository.fetch_route_stations(sorted(subroute_ids))
        stations = await self._repository.fetch_stations()
        catalog = {
            self._catalog_key(station.name, station.lat, station.lng): station.id
            for station in stations
        }

        index: dict[int, list[_Stop]] = {}
        for item in route_stations:
            if self._is_depot(item):
                continue
            key = self._catalog_key(item.name, item.lat, item.lng)
            station_id = catalog.get(key)
            if station_id is None:
                station_id = self._uncatalogued_id(key)
            index.setdefault(item.subroute_id, []).append(
                _Stop(station_id=station_id, lat=item.lat, lng=item.lng)
            )

        rings: dict[int, _StopRing] = {}
        for srid, stops in index.items():
            ordered = sorted(stops, key=lambda stop: stop.lat)
            rings[srid] = _StopRing(lats=[stop.lat for stop in ordered], stops=ordered)
        return rings

    async def _route_lines(
        self,
        subroute_ids: set[int],
    ) -> dict[int, _RouteLine]:
        """Собрать полилинии подмаршрутов для проверки «вне линии».

        Порядок точек берётся из ``route_points.id`` и соответствует порядку
        следования, поэтому соседние точки образуют сегменты маршрута.
        """

        points = await self._repository.fetch_route_points(sorted(subroute_ids))
        grouped: dict[int, list[RoutePointRow]] = {}
        for point in points:
            grouped.setdefault(point.subroute_id, []).append(point)

        lines: dict[int, _RouteLine] = {}
        for srid, vertices in grouped.items():
            if len(vertices) < 2:
                continue
            segments = [
                _Segment(
                    lat1=first.lat,
                    lng1=first.lng,
                    lat2=second.lat,
                    lng2=second.lng,
                    min_lat=min(first.lat, second.lat),
                    max_lat=max(first.lat, second.lat),
                )
                for first, second in itertools.pairwise(vertices)
            ]
            segments.sort(key=lambda segment: segment.min_lat)
            lines[srid] = _RouteLine(
                min_lats=[segment.min_lat for segment in segments],
                max_span=max(segment.max_lat - segment.min_lat for segment in segments),
                segments=segments,
            )
        return lines

    def _detect_visits(
        self,
        rows: list[PositionRow],
        stops: dict[int, _StopRing],
        lines: dict[int, _RouteLine],
    ) -> tuple[list[_Visit], _Defects]:
        """Найти прибытия транспорта на остановки и дефекты наблюдений."""

        radius = self._settings.stop_radius_m
        gap = float(self._settings.max_segment_gap_s)
        dedupe = self._settings.visit_dedupe_s
        defects = _Defects()

        grouped: dict[tuple[str, int], list[PositionRow]] = {}
        for row in rows:
            grouped.setdefault((row.device_code, row.srid), []).append(row)

        visits: list[_Visit] = []
        last_seen: dict[tuple[str, int], dt.datetime] = {}
        for (device_code, srid), group in grouped.items():
            group.sort(key=lambda row: (row.nav_time, row.lat, row.lng))

            usable: list[PositionRow] = []
            for row in group:
                if row.big_jump:
                    defects.big_jump += 1
                    continue
                usable.append(row)

            defects.stuck += self._count_stuck(usable)
            defects.gps_loss += self._count_gps_loss(usable)

            route_stops = stops.get(srid)
            line = lines.get(srid)
            if route_stops is not None or line is not None:
                defects.off_route += self._count_off_route(usable, line, route_stops)
            if route_stops is None:
                continue

            previous: PositionRow | None = None
            for current in usable:
                hit = self._segment_hit(previous, current, route_stops, radius=radius, gap=gap)
                previous = current
                if hit is None:
                    continue
                station_id, observed_at = hit
                marker = (device_code, station_id)
                last = last_seen.get(marker)
                if last is not None and (observed_at - last).total_seconds() < dedupe:
                    continue
                last_seen[marker] = observed_at
                visits.append(
                    _Visit(
                        device_code=device_code,
                        rid=current.rid,
                        srid=srid,
                        station_id=station_id,
                        nav_time=observed_at,
                    )
                )
        return visits, defects

    def _count_stuck(self, rows: list[PositionRow]) -> int:
        """Посчитать серии одинаковых координат длиной не меньше порога."""

        threshold = self._settings.stuck_points
        events = 0
        run = 0
        previous: tuple[float, float] | None = None
        for row in rows:
            key = (round(row.lat, 6), round(row.lng, 6))
            if key == previous:
                run += 1
            else:
                if run >= threshold:
                    events += 1
                run = 1
                previous = key
        if run >= threshold:
            events += 1
        return events

    def _count_gps_loss(self, rows: list[PositionRow]) -> int:
        """Посчитать разрывы между метками сверх допустимого."""

        gap = self._settings.max_segment_gap_s
        return sum(
            1
            for previous, current in itertools.pairwise(rows)
            if (current.nav_time - previous.nav_time).total_seconds() > gap
        )

    def _count_off_route(
        self,
        rows: list[PositionRow],
        line: _RouteLine | None,
        ring: _StopRing | None,
    ) -> int:
        """Посчитать движущиеся метки дальше коридора от линии подмаршрута.

        Основной критерий — расстояние до полилинии подмаршрута. Если
        полилиния не импортирована, используется приближение по ближайшей
        остановке: на участках с редкими остановками оно завышает показатель,
        поэтому служит только резервным вариантом.
        """

        tolerance = self._settings.off_route_tolerance_m
        if line is None and ring is None:
            return 0
        margin = tolerance / _METERS_PER_DEGREE_LAT
        total = 0
        for row in rows:
            if row.speed <= 0:
                continue
            if line is not None:
                distance = self._line_distance(row, line, tolerance, margin)
            elif ring is not None:
                distance = self._nearest_stop_distance(row, ring, tolerance)
            else:
                continue
            if distance > tolerance:
                total += 1
        return total

    def _line_distance(
        self,
        row: PositionRow,
        line: _RouteLine,
        tolerance: float,
        margin: float,
    ) -> float:
        """Расстояние от метки до ближайшего сегмента полилинии, метры."""

        # Сегменты вне этого широтного окна заведомо дальше допуска.
        low = row.lat - margin - line.max_span
        high = row.lat + margin
        start = bisect.bisect_left(line.min_lats, low)
        end = bisect.bisect_right(line.min_lats, high)
        best = math.inf
        for segment in line.segments[start:end]:
            if segment.max_lat < row.lat - margin or segment.min_lat > row.lat + margin:
                continue
            distance = self._point_segment_distance(row.lat, row.lng, segment)
            if distance < best:
                best = distance
                if best <= tolerance:
                    break
        return best

    @staticmethod
    def _point_segment_distance(lat: float, lng: float, segment: _Segment) -> float:
        """Расстояние от точки до отрезка в локальной метрике, метры."""

        kx = math.cos(math.radians(lat)) * _METERS_PER_DEGREE_LAT
        ax = (segment.lng1 - lng) * kx
        ay = (segment.lat1 - lat) * _METERS_PER_DEGREE_LAT
        bx = (segment.lng2 - lng) * kx
        by = (segment.lat2 - lat) * _METERS_PER_DEGREE_LAT
        dx = bx - ax
        dy = by - ay
        if dx == 0 and dy == 0:
            return math.hypot(ax, ay)
        ratio = -(ax * dx + ay * dy) / (dx * dx + dy * dy)
        ratio = min(max(ratio, 0.0), 1.0)
        return math.hypot(ax + ratio * dx, ay + ratio * dy)

    def _nearest_stop_distance(self, row: PositionRow, ring: _StopRing, bound: float) -> float:
        """Расстояние до ближайшей остановки подмаршрута в пределах широтного окна."""

        margin = bound / _METERS_PER_DEGREE_LAT
        start = bisect.bisect_left(ring.lats, row.lat - margin)
        end = bisect.bisect_right(ring.lats, row.lat + margin)
        best = math.inf
        for stop in ring.stops[start:end]:
            distance = self._haversine(row.lat, row.lng, stop.lat, stop.lng)
            if distance < best:
                best = distance
        return best

    def _segment_hit(
        self,
        previous: PositionRow | None,
        current: PositionRow,
        ring: _StopRing,
        *,
        radius: float,
        gap: float,
    ) -> tuple[int, dt.datetime] | None:
        """Найти самое раннее прибытие на отрезке между двумя метками."""

        if previous is None:
            return self._point_hit(current, ring, radius)
        if (current.nav_time - previous.nav_time).total_seconds() > gap:
            return self._point_hit(current, ring, radius)

        margin = radius / _METERS_PER_DEGREE_LAT
        low = min(previous.lat, current.lat) - margin
        high = max(previous.lat, current.lat) + margin
        start = bisect.bisect_left(ring.lats, low)
        end = bisect.bisect_right(ring.lats, high)

        best: tuple[int, dt.datetime] | None = None
        for stop in ring.stops[start:end]:
            ratio = self._distance_ratio(previous, current, stop, radius)
            if ratio is None:
                continue
            observed_at = previous.nav_time + (current.nav_time - previous.nav_time) * ratio
            if best is None or observed_at < best[1]:
                best = (stop.station_id, observed_at)
        return best

    @staticmethod
    def _point_hit(
        current: PositionRow,
        ring: _StopRing,
        radius: float,
    ) -> tuple[int, dt.datetime] | None:
        """Проверить попадание одиночной метки в геозону остановки."""

        margin = radius / _METERS_PER_DEGREE_LAT
        start = bisect.bisect_left(ring.lats, current.lat - margin)
        end = bisect.bisect_right(ring.lats, current.lat + margin)

        best: tuple[int, dt.datetime] | None = None
        for stop in ring.stops[start:end]:
            distance = AnalyticsService._haversine(current.lat, current.lng, stop.lat, stop.lng)
            if distance <= radius and (best is None or current.nav_time < best[1]):
                best = (stop.station_id, current.nav_time)
        return best

    @classmethod
    def _distance_ratio(
        cls,
        previous: PositionRow,
        current: PositionRow,
        stop: _Stop,
        radius: float,
    ) -> float | None:
        """Вернуть долю проекции остановки на отрезок или ``None``.

        Используется локальная равнопромежуточная проекция с широтой остановки
        в качестве опорной: на масштабе одного сегмента маршрута ошибка
        пренебрежимо мала и не требует тяжёлых геодезических выкладок.
        """

        lat0 = stop.lat
        start_x, start_y = cls._project(previous.lat, previous.lng, lat0)
        end_x, end_y = cls._project(current.lat, current.lng, lat0)
        point_x, point_y = cls._project(stop.lat, stop.lng, lat0)

        delta_x = end_x - start_x
        delta_y = end_y - start_y
        length_sq = delta_x * delta_x + delta_y * delta_y
        if length_sq == 0:
            ratio = 0.0
        else:
            ratio = ((point_x - start_x) * delta_x + (point_y - start_y) * delta_y) / length_sq
            ratio = min(1.0, max(0.0, ratio))

        closest_x = start_x + delta_x * ratio
        closest_y = start_y + delta_y * ratio
        distance = math.hypot(point_x - closest_x, point_y - closest_y)
        return ratio if distance <= radius else None

    @staticmethod
    def _project(lat: float, lng: float, lat0: float) -> tuple[float, float]:
        """Спроецировать координату в метры относительно опорной широты."""

        x = math.radians(lng) * math.cos(math.radians(lat0)) * _EARTH_RADIUS_M
        y = math.radians(lat) * _EARTH_RADIUS_M
        return x, y

    @staticmethod
    def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Расстояние между координатами по сфере, метры."""

        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = phi2 - phi1
        delta_lambda = math.radians(lng2 - lng1)
        value = (
            math.sin(delta_phi / 2) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
        )
        return 2 * _EARTH_RADIUS_M * math.asin(math.sqrt(value))

    def _build_samples(
        self,
        visits: list[_Visit],
        schedules: _Schedules,
        since: dt.datetime,
        until: dt.datetime,
        *,
        allowed_stations: frozenset[int] | None = None,
    ) -> tuple[list[_Sample], list[_Expectation]]:
        """Построить отклонения от нормы и перечень пропущенных рейсов.

        ``allowed_stations`` ограничивает плановые пары остановками выбранного
        направления, чтобы в режиме фильтра по подмаршруту не подмешивались
        нормы с чужих участков маршрута.
        """

        if allowed_stations is not None:
            schedules = {
                pair: value for pair, value in schedules.items() if pair[1] in allowed_stations
            }

        days = self._window_dates(since, until)
        by_pair: dict[tuple[int, int], dict[dt.date, list[tuple[dt.datetime, int]]]] = {}
        grouped: dict[tuple[int, int, int, str], dict[int, list[dt.datetime]]] = {}
        route_days: set[tuple[int, dt.date]] = set()

        for visit in visits:
            local = self._local(visit.nav_time)
            by_pair.setdefault((visit.rid, visit.station_id), {}).setdefault(
                local.date(), []
            ).append((local, visit.srid))
            route_days.add((visit.rid, local.date()))
            month = f"{local.year:04d}-{local.month:02d}"
            grouped.setdefault((visit.rid, visit.station_id, visit.srid, month), {}).setdefault(
                local.day, []
            ).append(local)

        samples = self._median_samples(grouped, set(schedules))
        expectations: list[_Expectation] = []
        samples.extend(
            self._schedule_samples(
                schedules,
                by_pair,
                route_days,
                days,
                expectations,
            )
        )
        return samples, expectations

    def _median_samples(
        self,
        grouped: dict[tuple[int, int, int, str], dict[int, list[dt.datetime]]],
        scheduled_pairs: set[tuple[int, int]],
    ) -> list[_Sample]:
        """Посчитать отклонения от медианного интервала по месяцам.

        Группировка включает подмаршрут: два направления одного маршрута на
        общей остановке не должны размывать медиану фактических интервалов.
        """

        settings = self._settings
        samples: list[_Sample] = []
        for (rid, station_id, srid, month), days in grouped.items():
            if (rid, station_id) in scheduled_pairs:
                continue
            pairs: list[tuple[dt.datetime, dt.datetime, int]] = []
            for times in days.values():
                times.sort()
                for previous, current in itertools.pairwise(times):
                    seconds = int((current - previous).total_seconds())
                    if seconds < settings.min_interval_s or seconds > settings.max_interval_s:
                        continue
                    pairs.append((previous, current, seconds))
            if not pairs:
                continue

            baseline = statistics.median(pair[2] for pair in pairs)
            offset = dt.timedelta(seconds=baseline)
            for previous, current, seconds in pairs:
                plan_at = previous + offset
                if plan_at.date() != current.date():
                    continue
                deviation = round((current - plan_at).total_seconds() / 60)
                samples.append(
                    _Sample(
                        rid=rid,
                        srid=srid,
                        station_id=station_id,
                        month=month,
                        day=current.day,
                        weekday=current.weekday(),
                        hour=plan_at.hour,
                        plan=plan_at.hour * 60 + plan_at.minute,
                        deviation=deviation,
                        interval_s=seconds,
                        status=self._status(deviation),
                        source=_SOURCE_MEDIAN,
                    )
                )
        return samples

    def _schedule_samples(
        self,
        schedules: _Schedules,
        by_pair: dict[tuple[int, int], dict[dt.date, list[tuple[dt.datetime, int]]]],
        route_days: set[tuple[int, dt.date]],
        days: list[dt.date],
        expectations: list[_Expectation],
    ) -> list[_Sample]:
        """Сопоставить наблюдённые прибытия с плановым расписанием."""

        settings = self._settings
        match = settings.schedule_match_minutes
        samples: list[_Sample] = []
        for (rid, station_id), day_schedules in schedules.items():
            observed_by_day = by_pair.get((rid, station_id), {})
            for date in days:
                plans = day_schedules.get(
                    _SCHEDULE_WEEKENDS if date.weekday() >= 5 else _SCHEDULE_WEEKDAYS
                )
                if not plans:
                    continue
                observed = sorted(
                    (moment.hour * 60 + moment.minute, srid)
                    for moment, srid in observed_by_day.get(date, [])
                )
                used = [False] * len(observed)
                month = f"{date.year:04d}-{date.month:02d}"
                matched: list[tuple[int, int, int, int]] = []
                for plan, trip_id in plans:
                    best = -1
                    best_diff = 0
                    for index, (minute, _srid) in enumerate(observed):
                        if used[index]:
                            continue
                        diff = minute - plan
                        if abs(diff) > match:
                            continue
                        if best < 0 or abs(diff) < abs(best_diff):
                            best = index
                            best_diff = diff
                    if best < 0:
                        expectations.append(
                            _Expectation(
                                rid=rid,
                                station_id=station_id,
                                month=month,
                                day=date.day,
                                weekday=date.weekday(),
                                hour=plan // 60,
                                gps_lost=(rid, date) not in route_days,
                                trip_id=trip_id,
                            )
                        )
                        continue
                    used[best] = True
                    minute, srid = observed[best]
                    matched.append((plan, minute, srid, trip_id))

                matched.sort()
                previous_minute: int | None = None
                previous_plan: int | None = None
                for plan, minute, srid, trip_id in matched:
                    interval_s = (
                        (minute - previous_minute) * 60
                        if previous_minute is not None
                        else settings.max_interval_s + 1
                    )
                    expected_interval_s = (
                        (plan - previous_plan) * 60 if previous_plan is not None else None
                    )
                    previous_minute = minute
                    previous_plan = plan
                    deviation = minute - plan
                    samples.append(
                        _Sample(
                            rid=rid,
                            srid=srid,
                            station_id=station_id,
                            month=month,
                            day=date.day,
                            weekday=date.weekday(),
                            hour=plan // 60,
                            plan=plan,
                            deviation=deviation,
                            interval_s=interval_s,
                            status=self._status(deviation),
                            source=_SOURCE_SCHEDULE,
                            expected_interval_s=expected_interval_s,
                            trip_id=trip_id,
                        )
                    )
        return samples

    def _status(self, deviation: int) -> AnalyticsStatus:
        """Определить статус прибытия по отклонению."""

        if deviation > self._settings.tolerance_minutes:
            return AnalyticsStatus.LATE
        if deviation < -self._settings.tolerance_minutes:
            return AnalyticsStatus.EARLY
        return AnalyticsStatus.ON_TIME

    def _points(
        self,
        samples: list[_Sample],
        months: list[tuple[int, int]],
        requested: str,
    ) -> list[AnalyticsPoint]:
        """Собрать динамику по месяцам окна расчёта."""

        grouped: dict[str, list[_Sample]] = {}
        for sample in samples:
            grouped.setdefault(sample.month, []).append(sample)

        points: list[AnalyticsPoint] = []
        for year, month in months:
            key = f"{year:04d}-{month:02d}"
            counts = self._aggregate(grouped.get(key, []))
            if counts.count == 0 and key != requested:
                continue
            points.append(
                AnalyticsPoint(
                    month=key,
                    label=_MONTH_LABELS[month - 1],
                    rate=counts.rate,
                )
            )
        return points

    def _summary(
        self,
        samples: list[_Sample],
        expectations: list[_Expectation],
        expectations_known: bool = True,
    ) -> AnalyticsSummary:
        """Свести показатели отчёта по выбранному периоду.

        ``expectations_known`` выключается в режиме фильтра по направлению:
        расписание задано для маршрута целиком, и посчитать выпавшие рейсы
        одного направления по нему нельзя.
        """

        count = len(samples)
        tails = [
            AnalyticsTail(
                threshold=threshold,
                rate=self._tail_rate(samples, count, threshold),
            )
            for threshold in (15, 20, 30)
        ]
        scheduled = expectations_known and (
            bool(expectations) or any(sample.source == _SOURCE_SCHEDULE for sample in samples)
        )
        missed: int | None = None
        missing: int | None = None
        cancelled: int | None = None
        if scheduled:
            # Один рейс проходит много остановок: без дедупликации пропуск на
            # каждой остановке считался бы отдельным выпавшим рейсом. Рейс
            # считается наблюдённым, если нашлось прибытие с тем же ``trip_id``.
            observed_runs = {
                (sample.rid, sample.day, sample.trip_id)
                for sample in samples
                if sample.trip_id is not None
            }
            missed_runs: dict[tuple[int, int, int], _Expectation] = {}
            for expectation in expectations:
                run = (expectation.rid, expectation.day, expectation.trip_id)
                if run in observed_runs:
                    continue
                missed_runs.setdefault(run, expectation)
            missed = len(missed_runs)
            missing = sum(1 for expectation in missed_runs.values() if expectation.gps_lost)
            cancelled = missed - missing

        if count == 0:
            return AnalyticsSummary(
                count=0,
                tails=tails,
                missed=missed,
                missing=missing,
                cancelled=cancelled,
            )

        on_time = sum(1 for sample in samples if sample.status is AnalyticsStatus.ON_TIME)
        early = sum(1 for sample in samples if sample.status is AnalyticsStatus.EARLY)
        over_ten = sum(
            1
            for sample in samples
            if sample.status is AnalyticsStatus.LATE and sample.deviation > 10
        )
        rate = round(on_time / count * 100)
        score = max(0, round(rate - over_ten / count * 50))
        deviations = sorted(sample.deviation for sample in samples)
        late = sorted(
            sample.deviation for sample in samples if sample.status is AnalyticsStatus.LATE
        )

        return AnalyticsSummary(
            count=count,
            rate=rate,
            score=score,
            average=round(statistics.fmean(deviations), 1),
            median=float(statistics.median(deviations)),
            late_average=round(statistics.fmean(late), 1) if late else None,
            late_median=float(statistics.median(late)) if late else None,
            early=early,
            early_rate=round(early / count * 100, 1),
            missed=missed,
            missing=missing,
            cancelled=cancelled,
            p90=late[math.ceil(len(late) * 0.9) - 1] if late else None,
            p95=late[math.ceil(len(late) * 0.95) - 1] if late else None,
            tails=tails,
        )

    @staticmethod
    def _tail_rate(samples: list[_Sample], count: int, threshold: int) -> float | None:
        """Доля опозданий сверх порога от всех прибытий."""

        if count == 0:
            return None
        over = sum(
            1
            for sample in samples
            if sample.status is AnalyticsStatus.LATE and sample.deviation > threshold
        )
        return round(over / count * 100, 1)

    def _intervals(self, samples: list[_Sample]) -> AnalyticsIntervals:
        """Свести регулярность интервалов движения.

        Сравнивается фактический интервал между последовательными прибытиями с
        ожидаемым: плановым интервалом расписания, а при его отсутствии —
        медианным интервалом фактических прибытий. Отклонение прибытия от
        плана — это пунктуальность, а не регулярность, поэтому в режиме
        расписания оно здесь не используется.
        """

        count = len(samples)
        if count == 0:
            return AnalyticsIntervals(samples=0, rate=None, paired=None)

        tolerance_s = self._settings.interval_tolerance_minutes * 60
        max_interval_s = self._settings.max_interval_s
        comparable = [sample for sample in samples if sample.interval_s <= max_interval_s]
        within = 0
        for sample in comparable:
            expected = sample.expected_interval_s
            if expected is None:
                # Медианная норма — интервал, от которого отсчитано отклонение.
                expected = sample.interval_s - sample.deviation * 60
            if abs(sample.interval_s - expected) <= tolerance_s:
                within += 1

        paired_gap = self._settings.paired_gap_minutes * 60
        paired = sum(1 for sample in samples if sample.interval_s <= paired_gap)
        return AnalyticsIntervals(
            samples=len(comparable),
            rate=round(within / len(comparable) * 100) if comparable else None,
            paired=paired if samples else None,
        )

    def _ranking(self, samples: list[_Sample]) -> AnalyticsRanking:
        """Построить рейтинги по маршрутам и остановкам."""

        by_route: dict[int, list[_Sample]] = {}
        by_stop: dict[int, list[_Sample]] = {}
        for sample in samples:
            by_route.setdefault(sample.rid, []).append(sample)
            by_stop.setdefault(sample.station_id, []).append(sample)

        return AnalyticsRanking(
            route={key: self._aggregate(group) for key, group in by_route.items()},
            stop={key: self._aggregate(group) for key, group in by_stop.items()},
        )

    def _cells(self, samples: list[_Sample]) -> AnalyticsCells:
        """Построить тепловую матрицу «маршрут/остановка × день»."""

        by_route: dict[int, list[_Sample]] = {}
        by_stop: dict[int, list[_Sample]] = {}
        for sample in samples:
            by_route.setdefault(sample.rid * 32 + sample.day, []).append(sample)
            by_stop.setdefault(sample.station_id * 32 + sample.day, []).append(sample)

        return AnalyticsCells(
            route={key: self._aggregate(group) for key, group in by_route.items()},
            stop={key: self._aggregate(group) for key, group in by_stop.items()},
        )

    def _hours(self, samples: list[_Sample]) -> dict[int, AnalyticsCounts]:
        """Свести показатели по часам ожидаемого прибытия."""

        by_hour: dict[int, list[_Sample]] = {}
        for sample in samples:
            by_hour.setdefault(sample.hour, []).append(sample)
        return {hour: self._aggregate(by_hour[hour]) for hour in sorted(by_hour)}

    def _carriers(
        self,
        samples: list[_Sample],
        routes: list[RouteRow],
    ) -> AnalyticsCarriers:
        """Построить рейтинг перевозчиков по их маршрутам.

        Перевозчик определяется по номеру маршрута, потому что портал не
        отдаёт ``companyName``. Сортировка — по доле опозданий по убыванию.
        """

        profiles: dict[int, tuple[str, CompanyProfile | None, str]] = {}
        for route in routes:
            profile = company_for_route(route.number, route.company_name)
            if profile is not None:
                profiles[route.id] = (profile.key, profile, profile.name)
            elif route.company_name:
                name = " ".join(route.company_name.split())
                profiles[route.id] = (f"db:{name.casefold()}", None, name)

        number_by_route = {route.id: route.number for route in routes}
        grouped: dict[str, _CarrierAccumulator] = {}
        unassigned_routes: set[int] = set()

        for sample in samples:
            entry_info = profiles.get(sample.rid)
            if entry_info is None:
                unassigned_routes.add(sample.rid)
                continue
            key, profile, name = entry_info
            entry = grouped.get(key)
            if entry is None:
                entry = _CarrierAccumulator(name=name, profile=profile)
                grouped[key] = entry
            number = number_by_route.get(sample.rid)
            if number:
                entry.routes.add(number)
            entry.samples.append(sample)

        entries = [self._carrier_entry(entry) for entry in grouped.values()]
        entries.sort(
            key=lambda carrier: (
                -(carrier.late_share or 0.0),
                -(carrier.late or 0),
                carrier.name,
            )
        )
        return AnalyticsCarriers(entries=entries, unassigned=len(unassigned_routes))

    def _carrier_entry(self, accumulator: _CarrierAccumulator) -> AnalyticsCarrier:
        """Свести карточку перевозчика."""

        samples = accumulator.samples
        count = len(samples)
        profile = accumulator.profile
        on_time = sum(1 for sample in samples if sample.status is AnalyticsStatus.ON_TIME)
        late = sum(1 for sample in samples if sample.status is AnalyticsStatus.LATE)
        early = sum(1 for sample in samples if sample.status is AnalyticsStatus.EARLY)
        over_ten = sum(
            1
            for sample in samples
            if sample.status is AnalyticsStatus.LATE and sample.deviation > 10
        )
        deviations = sorted(sample.deviation for sample in samples)
        rate = round(on_time / count * 100) if count else None
        score = max(0, round((rate or 0) - over_ten / count * 50)) if count else None

        return AnalyticsCarrier(
            name=accumulator.name,
            short=profile.short if profile else None,
            routes=len(accumulator.routes),
            route_numbers=sorted(accumulator.routes, key=_route_number_key),
            count=count,
            rate=rate,
            score=score,
            late=late,
            early=early,
            late_share=round(late / count * 100, 1) if count else None,
            average_delay=round(statistics.fmean(deviations), 1) if deviations else None,
            median_delay=float(statistics.median(deviations)) if deviations else None,
            director=profile.director if profile else None,
            address=profile.address if profile else None,
            phone=profile.phone if profile else None,
            email=profile.email if profile else None,
        )

    @staticmethod
    def _aggregate(samples: list[_Sample]) -> AnalyticsCounts:
        """Свести долю прибытий в допуске, индекс и среднее отклонение."""

        count = len(samples)
        if count == 0:
            return AnalyticsCounts(count=0)

        on_time = sum(1 for sample in samples if sample.status is AnalyticsStatus.ON_TIME)
        over_ten = sum(
            1
            for sample in samples
            if sample.status is AnalyticsStatus.LATE and sample.deviation > 10
        )
        rate = round(on_time / count * 100)
        return AnalyticsCounts(
            count=count,
            rate=rate,
            score=max(0, round(rate - over_ten / count * 50)),
            average=round(statistics.fmean(sample.deviation for sample in samples), 1),
        )

    def _matches_sample(self, sample: _Sample, day_type: str, part_id: str) -> bool:
        """Проверить, попадает ли прибытие в фильтры типа дня и части дня."""

        return self._matches_day(sample.weekday, sample.hour, day_type, part_id)

    def _matches_expectation(
        self,
        expectation: _Expectation,
        day_type: str,
        part_id: str,
    ) -> bool:
        """Проверить, попадает ли ожидаемый рейс в фильтры отчёта."""

        return self._matches_day(expectation.weekday, expectation.hour, day_type, part_id)

    @staticmethod
    def _matches_day(weekday: int, hour: int, day_type: str, part_id: str) -> bool:
        """Проверить тип дня и часть дня по дню недели и часу."""

        if day_type == "weekdays" and weekday >= 5:
            return False
        if day_type == "weekends" and weekday < 5:
            return False
        if part_id:
            start, end = _DAY_PARTS[part_id]
            if not start <= hour < end:
                return False
        return True

    def _local(self, nav_time: dt.datetime) -> dt.datetime:
        """Перевести время наблюдения в местное время без часового пояса."""

        if nav_time.tzinfo is None:
            utc = nav_time.replace(tzinfo=dt.UTC)
        else:
            utc = nav_time.astimezone(dt.UTC)
        shifted = utc + dt.timedelta(hours=self._settings.utc_offset_hours)
        return shifted.replace(tzinfo=None)

    def _window_dates(self, since: dt.datetime, until: dt.datetime) -> list[dt.date]:
        """Перечислить местные даты окна расчёта."""

        offset = dt.timedelta(hours=self._settings.utc_offset_hours)
        cursor = (since + offset).date()
        end = (until + offset).date()
        days: list[dt.date] = []
        while cursor < end:
            days.append(cursor)
            cursor += dt.timedelta(days=1)
        return days

    def _parse_month(self, value: str | None) -> tuple[int, int]:
        """Разобрать месяц ``YYYY-MM`` или взять текущий местный месяц."""

        if value:
            year, month = value.split("-")
            return int(year), int(month)
        local = dt.datetime.now(dt.UTC) + dt.timedelta(hours=self._settings.utc_offset_hours)
        return local.year, local.month

    def _month_sequence(
        self,
        year: int,
        month: int,
        count: int,
    ) -> list[tuple[int, int]]:
        """Построить окно месяцев по возрастанию, заканчивая заданным."""

        months: list[tuple[int, int]] = []
        cursor_year, cursor_month = year, month
        for _ in range(count):
            months.append((cursor_year, cursor_month))
            cursor_month -= 1
            if cursor_month == 0:
                cursor_month = 12
                cursor_year -= 1
        months.reverse()
        return months

    def _month_bounds(self, year: int, month: int) -> tuple[dt.datetime, dt.datetime]:
        """Границы местного месяца в UTC."""

        offset = dt.timedelta(hours=self._settings.utc_offset_hours)
        start_local = dt.datetime(year, month, 1)
        end_local = dt.datetime(year + 1, 1, 1) if month == 12 else dt.datetime(year, month + 1, 1)
        since = (start_local - offset).replace(tzinfo=dt.UTC)
        until = (end_local - offset).replace(tzinfo=dt.UTC)
        return since, until

    @classmethod
    def _catalog_key(cls, name: str, lat: float, lng: float) -> str:
        """Ключ сопоставления остановки: нормализованное имя и координаты."""

        normalized = " ".join(name.strip().lower().split())
        return f"{normalized}:{cls._js_number(lat)},{cls._js_number(lng)}"

    @staticmethod
    def _js_number(value: float) -> str:
        """Отформатировать число так же, как это делает JavaScript."""

        if value.is_integer():
            return str(int(value))
        return repr(value)

    @staticmethod
    def _uncatalogued_id(key: str) -> int:
        """Идентификатор остановки, отсутствующей в справочнике (FNV-1a)."""

        result = 2166136261
        for char in key:
            result = ((result ^ ord(char)) * 16777619) & 0xFFFFFFFF
        return -(1 + result)

    @staticmethod
    def _is_depot(item: RouteStationRow) -> bool:
        """Исключить депо: на них не садятся и не выходят пассажиры."""

        description = re.sub(r"\s+", "", item.description or "").lower()
        if description == _DEPOT_DESCRIPTION:
            return True
        return item.name.strip().lower() in _DEPOT_NAMES


def _route_number_key(value: str) -> tuple[float, str]:
    """Ключ сортировки номеров маршрутов: числовая часть, затем суффикс."""

    match = re.match(r"^(\d+)(.*)$", value)
    if match is None:
        return (math.inf, value)
    return (int(match.group(1)), match.group(2))
