"""Импорт прогнозов прибытия с транспортного портала.

Портал отдаёт прогнозы только на текущий момент двумя командами:

* ``getStationForecasts.php`` (``data.sid``) — для остановки список
  приближающихся ТС с маршрутом, подмаршрутом и временем прибытия. Это
  источник таблицы ``station_forecasts``, по которой работают REST-ресурс
  ``GET /api/v1/station-forecasts`` и сверка
  ``GET /api/v1/analytics/realtime``;
* ``getVehicleForecasts.php`` (``data.deviceCode``) — для ТС последовательность
  ближайших остановок с временем прибытия. Источник ``vehicle_forecasts``
  (``GET /api/v1/vehicle-forecasts``).

Прогнозы описывают только текущий момент, поэтому таблицы не копят историю:
каждая синхронизация заменяет строки выбранных остановок (устройств). Если
запрос по конкретной остановке завершился ошибкой, её прежние строки
сохраняются — так частичный сбой портала не обнуляет свежие данные.

Импорт выполняют ``python -m app.cli sync-portal --what forecasts`` и фоновый
``ForecastCollector`` (настройка ``SURBUS_COLLECTOR__FORECAST_ENABLED``).
"""

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.station import Station
from app.db.models.station_forecast import StationForecast
from app.db.models.vehicle_animation import VehicleAnimation
from app.db.models.vehicle_forecast import VehicleForecast
from app.services.portal import PortalClient, PortalError

logger = logging.getLogger(__name__)

_STATION_COMMAND = "getStationForecasts.php"
_VEHICLE_COMMAND = "getVehicleForecasts.php"


@dataclass(slots=True)
class ForecastStats:
    """Счётчики импорта прогнозов."""

    stations: int = 0
    forecasts: int = 0
    vehicles: int = 0
    vehicle_forecasts: int = 0
    failed: int = 0

    def lines(self) -> list[str]:
        """Человекочитаемый отчёт для CLI и журнала."""

        labels = (
            ("stations", "остановок с прогнозами"),
            ("forecasts", "прогнозов по остановкам"),
            ("vehicles", "ТС с прогнозами"),
            ("vehicle_forecasts", "прогнозов по ТС"),
            ("failed", "неудачных запросов"),
        )
        return [f"{label}: {value}" for field, label in labels if (value := getattr(self, field))]


def _as_int(value: Any) -> int | None:
    """Привести значение портала к целому числу."""

    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_str(value: Any) -> str:
    """Привести значение портала к строке (``None`` → пустая строка)."""

    return "" if value is None else str(value)


def _as_optional_str(value: Any) -> str | None:
    """Привести значение портала к строке, сохранив ``None``."""

    if value is None:
        return None
    text = str(value)
    return text or None


def _tag_ids(value: Any) -> list[int]:
    """Разобрать список идентификаторов меток транспортного средства."""

    if not isinstance(value, list):
        return []
    tags: list[int] = []
    for item in value:
        tag_id = _as_int(item)
        if tag_id is not None:
            tags.append(tag_id)
    return tags


def _items(payload: Any) -> list[dict[str, Any]]:
    """Оставить в ответе портала только объекты."""

    if not isinstance(payload, list):
        return []
    return [item for item in payload if isinstance(item, dict)]


def _station_forecast(item: dict[str, Any], station_id: int) -> StationForecast | None:
    """Собрать строку прогноза остановки; ``None`` — если не хватает ключевых полей."""

    route_id = _as_int(item.get("routeId"))
    device_code = _as_optional_str(item.get("deviceCode"))
    if route_id is None or device_code is None:
        return None
    return StationForecast(
        station_id=station_id,
        device_code=device_code,
        route_id=route_id,
        route_short_name=_as_str(item.get("routeShortName")),
        route_name=_as_str(item.get("routeName")),
        route_number=_as_str(item.get("routeNumber")),
        route_type_id=_as_int(item.get("routeTypeId")) or 0,
        subroute_id=_as_int(item.get("subrouteId")) or 0,
        last_station=_as_str(item.get("lastStation")),
        where_go=_as_str(item.get("whereGo")),
        arrival_time_in_sec=_as_int(item.get("arrivalTimeInSec")) or 0,
        type_id=_as_int(item.get("typeId")) or 1,
        vehicle_tag_ids=_tag_ids(item.get("vehicleTagIds")),
    )


def _vehicle_forecast(item: dict[str, Any], device_code: str) -> VehicleForecast | None:
    """Собрать строку прогноза ТС; ``None`` — если нет идентификатора остановки."""

    stid = item.get("stid")
    if stid is None:
        return None
    return VehicleForecast(
        device_code=device_code,
        arrt=_as_int(item.get("arrt")) or 0,
        stid=str(stid),
        stname=_as_str(item.get("stname")),
        stdescr=_as_optional_str(item.get("stdescr")),
        lat=_as_str(item.get("lat")),
        lng=_as_str(item.get("lng")),
        dir=_as_int(item.get("dir")) or 0,
    )


async def _fetch_many(
    client: PortalClient,
    command: str,
    field: str,
    values: Sequence[int | str],
    concurrency: int,
) -> list[tuple[int | str, list[dict[str, Any]] | None]]:
    """Выполнить команду портала для набора значений с ограничением параллельности.

    Возвращается ``None`` вместо списка, если конкретный запрос завершился
    ошибкой: такие значения вызывающий код не трогает и считает в ``failed``.

    Обход идёт батчами. Если целый батч не дал ни одного успешного ответа, портал
    считается недоступным и обход прерывается: иначе каждая из сотен остановок
    ждала бы своего тайм-аута, а цикл сбора растянулся бы на десятки минут.
    Прерванные значения в результат не попадают — вызывающий код считает их
    неудачными.
    """

    semaphore = asyncio.Semaphore(max(1, concurrency))
    batch_size = max(1, concurrency) * 4

    async def one(value: int | str) -> tuple[int | str, list[dict[str, Any]] | None]:
        async with semaphore:
            try:
                payload = await client.call(command, {field: value})
            except (PortalError, httpx.HTTPError) as exc:
                logger.debug("Портал не отдал %s для %s=%s: %s", command, field, value, exc)
                return value, None
            return value, _items(payload)

    results: list[tuple[int | str, list[dict[str, Any]] | None]] = []
    for start in range(0, len(values), batch_size):
        batch = values[start : start + batch_size]
        fetched = await asyncio.gather(*(one(value) for value in batch))
        results.extend(fetched)

        successes = sum(1 for _, items in fetched if items is not None)
        failures = len(fetched) - successes
        if successes == 0 and failures >= max(1, concurrency):
            remaining = len(values) - (start + len(batch))
            logger.warning(
                "Портал недоступен (%s): не удался ни один из %d запросов по «%s», "
                "обход прерван, пропущено значений: %d.",
                command,
                failures,
                field,
                remaining,
            )
            break

    return results


async def _station_ids(
    session: AsyncSession,
    explicit: Sequence[int] | None,
    limit: int | None,
) -> list[int]:
    """Выбрать идентификаторы остановок для запроса прогнозов."""

    statement = select(Station.id).order_by(Station.id.asc())
    if explicit is not None:
        statement = statement.where(Station.id.in_(explicit))
    elif limit is not None:
        statement = statement.limit(limit)
    return [int(value) for value in await session.scalars(statement)]


async def _device_codes(
    session: AsyncSession,
    explicit: Sequence[str] | None,
    limit: int | None,
) -> list[str]:
    """Выбрать коды устройств, по которым есть актуальная анимация."""

    statement = (
        select(VehicleAnimation.device_code)
        .where(VehicleAnimation.device_code.is_not(None))
        .distinct()
        .order_by(VehicleAnimation.device_code.asc())
    )
    if explicit is not None:
        statement = statement.where(VehicleAnimation.device_code.in_(explicit))
    if limit is not None:
        statement = statement.limit(limit)
    return [str(code) for code in await session.scalars(statement) if code]


async def sync_station_forecasts(
    session: AsyncSession,
    client: PortalClient,
    *,
    station_ids: Sequence[int] | None = None,
    limit: int | None = None,
    concurrency: int = 8,
) -> ForecastStats:
    """Заменить прогнозы остановок (``getStationForecasts.php``).

    :param station_ids: ограничить набор остановок (по умолчанию все из БД).
    :param limit: ограничить число остановок (для отладки).
    :param concurrency: сколько запросов выполнять одновременно.
    """

    stats = ForecastStats()
    ids = await _station_ids(session, station_ids, limit)
    # Обход сотен остановок занимает минуты и не должен удерживать соединение
    # из пула БД: завершаем фазу чтения до сетевых запросов.
    await session.commit()
    if not ids:
        return stats

    fetched = await _fetch_many(client, _STATION_COMMAND, "sid", ids, concurrency)
    # Запросы, которые не выполнялись из-за прерывания обхода, тоже неудачные.
    stats.failed += max(0, len(ids) - len(fetched))

    succeeded: list[int] = []
    rows: list[StationForecast] = []
    for station_id, items in fetched:
        if items is None:
            stats.failed += 1
            continue
        sid = int(station_id)
        succeeded.append(sid)
        for item in items:
            row = _station_forecast(item, sid)
            if row is not None:
                rows.append(row)

    if succeeded:
        await session.execute(
            delete(StationForecast).where(StationForecast.station_id.in_(succeeded))
        )
        session.add_all(rows)
        await session.commit()

    stats.stations = len(succeeded)
    stats.forecasts = len(rows)
    return stats


async def sync_vehicle_forecasts(
    session: AsyncSession,
    client: PortalClient,
    *,
    device_codes: Sequence[str] | None = None,
    limit: int | None = None,
    concurrency: int = 8,
) -> ForecastStats:
    """Заменить прогнозы транспортных средств (``getVehicleForecasts.php``).

    По умолчанию используются коды устройств из ``vehicle_animations``: это
    транспорт, который портал показывает прямо сейчас.

    :param device_codes: ограничить набор устройств.
    :param limit: ограничить число устройств (для отладки).
    :param concurrency: сколько запросов выполнять одновременно.
    """

    stats = ForecastStats()
    codes = await _device_codes(session, device_codes, limit)
    # Аналогично прогнозам остановок: не держим соединение во время обхода.
    await session.commit()
    if not codes:
        return stats

    fetched = await _fetch_many(client, _VEHICLE_COMMAND, "deviceCode", codes, concurrency)
    # Запросы, которые не выполнялись из-за прерывания обхода, тоже неудачные.
    stats.failed += max(0, len(codes) - len(fetched))

    succeeded: list[str] = []
    rows: list[VehicleForecast] = []
    for device_code, items in fetched:
        if items is None:
            stats.failed += 1
            continue
        code = str(device_code)
        succeeded.append(code)
        for item in items:
            row = _vehicle_forecast(item, code)
            if row is not None:
                rows.append(row)

    if succeeded:
        await session.execute(
            delete(VehicleForecast).where(VehicleForecast.device_code.in_(succeeded))
        )
        session.add_all(rows)
        await session.commit()

    stats.vehicles = len(succeeded)
    stats.vehicle_forecasts = len(rows)
    return stats


async def sync_forecasts(
    session: AsyncSession,
    client: PortalClient,
    *,
    station_ids: Sequence[int] | None = None,
    limit: int | None = None,
    concurrency: int = 8,
    vehicles: bool = True,
) -> ForecastStats:
    """Импортировать прогнозы остановок и, если нужно, транспортных средств."""

    stats = await sync_station_forecasts(
        session,
        client,
        station_ids=station_ids,
        limit=limit,
        concurrency=concurrency,
    )
    if not vehicles:
        return stats

    vehicle_stats = await sync_vehicle_forecasts(
        session,
        client,
        limit=limit,
        concurrency=concurrency,
    )
    stats.vehicles = vehicle_stats.vehicles
    stats.vehicle_forecasts = vehicle_stats.vehicle_forecasts
    stats.failed += vehicle_stats.failed
    return stats
