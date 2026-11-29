"""Сверка прогнозов прибытия портала с плановым расписанием.

Портал отдаёт прогноз командами ``getStationForecasts.php`` и
``getVehicleForecasts.php``; коллектор складывает их в ``station_forecasts``
вместе со временем получения (``updated_at``). Сервис восстанавливает ожидаемый
момент прибытия, сопоставляет его с ближайшим плановым временем эталонного
расписания и показывает отклонение — это позволяет увидеть отставание
транспорта до того, как появятся GPS-наблюдения для архивной статистики.

Прогноз считается свежим, если портал отдал его не раньше ``window_minutes``
назад. Плановое время не различает направления подмаршрута, поэтому для пары
«маршрут — остановка» берётся ближайший план соответствующего типа дня.
"""

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence

from app.core.config import AnalyticsSettings
from app.db.models.station_forecast import StationForecast
from app.repositories.analytics import AnalyticsRepository
from app.repositories.station_forecast import StationForecastRepository
from app.schemas.analytics import (
    AnalyticsRealtime,
    AnalyticsRealtimeItem,
    AnalyticsStatus,
)

_SCHEDULE_WEEKDAYS = "weekdays"
_SCHEDULE_WEEKENDS = "weekends"

# Прогноз на остановку обычно не дальше часа; более далёкий план считается
# несопоставимым, чтобы не выдавать случайное совпадение за отклонение.
_PLAN_MATCH_MINUTES = 120


class RealtimeForecastService:
    """Сопоставляет свежие прогнозы остановок с плановым временем."""

    def __init__(
        self,
        forecasts: StationForecastRepository,
        analytics: AnalyticsRepository,
        settings: AnalyticsSettings,
    ) -> None:
        self._forecasts = forecasts
        self._analytics = analytics
        self._settings = settings

    async def check(
        self,
        *,
        route_id: int | None,
        window_minutes: int,
        limit: int,
    ) -> AnalyticsRealtime:
        """Сверить прогнозы с расписанием и вернуть отклонения."""

        now = dt.datetime.now(dt.UTC)
        threshold = now - dt.timedelta(minutes=window_minutes)

        rows = await self._forecasts.fetch(route_id=route_id)
        fresh: list[tuple[StationForecast, dt.datetime]] = []
        stale = 0
        for row in rows:
            updated = _as_utc(row.updated_at)
            if updated < threshold:
                stale += 1
                continue
            fresh.append((row, updated))

        plans = await self._plan_index({row.route_id for row, _ in fresh})
        items = [
            self._item(row, updated, plans.get((row.route_id, row.station_id), {}))
            for row, updated in fresh
        ]
        items.sort(
            key=lambda item: (
                item.deviation is None,
                -abs(item.deviation or 0),
                item.station_id,
            )
        )
        return AnalyticsRealtime(
            available=bool(items),
            generated_at=now,
            window_minutes=window_minutes,
            forecasts=len(items),
            stale=stale,
            items=items[:limit],
        )

    def _item(
        self,
        row: StationForecast,
        updated: dt.datetime,
        day_plans: Mapping[str, Sequence[int]],
    ) -> AnalyticsRealtimeItem:
        """Собрать сверку одной строки прогноза."""

        predicted = _local(updated, self._settings.utc_offset_hours) + dt.timedelta(
            seconds=row.arrival_time_in_sec
        )
        minute = predicted.hour * 60 + predicted.minute
        plans = day_plans.get(_day_type(predicted), ())
        plan = _nearest(plans, minute)
        deviation = None if plan is None else minute - plan
        return AnalyticsRealtimeItem(
            station_id=row.station_id,
            route_id=row.route_id,
            route_number=row.route_number,
            subroute_id=row.subroute_id,
            device_code=row.device_code,
            where_go=row.where_go,
            predicted_at=predicted,
            arrival_in_sec=row.arrival_time_in_sec,
            plan=plan,
            deviation=deviation,
            status=self._status(deviation),
            updated_at=updated,
        )

    async def _plan_index(
        self,
        route_ids: set[int],
    ) -> dict[tuple[int, int], dict[str, list[int]]]:
        """Собрать плановые минуты по парам «маршрут — остановка»."""

        rows = await self._analytics.fetch_schedules(sorted(route_ids))
        index: dict[tuple[int, int], dict[str, set[int]]] = {}
        for row in rows:
            index.setdefault((row.route_id, row.station_id), {}).setdefault(
                row.day_type, set()
            ).add(row.minutes)
        return {
            pair: {day_type: sorted(minutes) for day_type, minutes in day_sets.items()}
            for pair, day_sets in index.items()
        }

    def _status(self, deviation: int | None) -> AnalyticsStatus | None:
        """Определить статус прогноза относительно плана."""

        if deviation is None:
            return None
        if deviation > self._settings.tolerance_minutes:
            return AnalyticsStatus.LATE
        if deviation < -self._settings.tolerance_minutes:
            return AnalyticsStatus.EARLY
        return AnalyticsStatus.ON_TIME


def _nearest(plans: Iterable[int], minute: int) -> int | None:
    """Ближайшее плановое время в пределах окна сопоставления."""

    best: int | None = None
    best_diff = _PLAN_MATCH_MINUTES + 1
    for plan in plans:
        diff = abs(plan - minute)
        if diff < best_diff:
            best = plan
            best_diff = diff
    return best if best_diff <= _PLAN_MATCH_MINUTES else None


def _day_type(value: dt.datetime) -> str:
    """Тип дня расписания для местной даты."""

    return _SCHEDULE_WEEKENDS if value.weekday() >= 5 else _SCHEDULE_WEEKDAYS


def _as_utc(value: dt.datetime) -> dt.datetime:
    """Привести метку БД к UTC: SQLite отдаёт время без часового пояса."""

    if value.tzinfo is None:
        return value.replace(tzinfo=dt.UTC)
    return value.astimezone(dt.UTC)


def _local(value: dt.datetime, offset_hours: int) -> dt.datetime:
    """Перевести UTC-метку в местное время без часового пояса."""

    shifted = value + dt.timedelta(hours=offset_hours)
    return shifted.replace(tzinfo=None)
