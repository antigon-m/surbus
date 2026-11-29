"""Репозиторий эталонных расписаний."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.reference_schedule import ReferenceSchedule, ScheduleVariant, Season
from app.db.models.route import Route
from app.db.models.station import Station


class ReferenceScheduleRepository:
    """Доступ к сезонам, вариантам рейсов и временам остановок."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch_seasons(self) -> list[Season]:
        """Вернуть все сезоны."""

        result = await self._session.scalars(
            select(Season).order_by(Season.start_date.desc(), Season.name.asc())
        )
        return list(result.all())

    async def get_season(self, season_id: int) -> Season | None:
        """Вернуть сезон по идентификатору."""

        return await self._session.get(Season, season_id)

    async def get_season_by_name(self, name: str) -> Season | None:
        """Вернуть сезон по точному названию."""

        return await self._session.scalar(select(Season).where(Season.name == name))

    async def fetch_variants(
        self,
        *,
        route_id: int | None = None,
        season_id: int | None = None,
        labor: bool | None = None,
        saturday: bool | None = None,
        sunday_holiday: bool | None = None,
    ) -> list[ScheduleVariant]:
        """Вернуть варианты с фильтрами."""

        statement = select(ScheduleVariant)
        if route_id is not None:
            statement = statement.where(ScheduleVariant.route_id == route_id)
        if season_id is not None:
            statement = statement.where(ScheduleVariant.season_id == season_id)
        if labor is not None:
            statement = statement.where(ScheduleVariant.is_for_labor_days.is_(labor))
        if saturday is not None:
            statement = statement.where(ScheduleVariant.is_for_saturdays.is_(saturday))
        if sunday_holiday is not None:
            statement = statement.where(ScheduleVariant.is_for_sundays_holydays.is_(sunday_holiday))
        statement = statement.order_by(ScheduleVariant.id.asc())
        result = await self._session.scalars(statement)
        return list(result.all())

    async def get_variant(
        self,
        variant_id: int,
        *,
        with_entries: bool = False,
    ) -> ScheduleVariant | None:
        """Вернуть вариант, при необходимости — с остановками."""

        statement = select(ScheduleVariant).where(ScheduleVariant.id == variant_id)
        if with_entries:
            statement = statement.options(
                selectinload(ScheduleVariant.reference_schedule_entries).selectinload(
                    ReferenceSchedule.station
                )
            )
        return await self._session.scalar(statement)

    async def find_variant(
        self,
        *,
        route_id: int,
        season_id: int,
        start_time: dt.time,
        labor: bool,
        saturday: bool,
        sunday_holiday: bool,
        exclude_id: int | None = None,
    ) -> ScheduleVariant | None:
        """Найти вариант по полному ключу."""

        statement = select(ScheduleVariant).where(
            ScheduleVariant.route_id == route_id,
            ScheduleVariant.season_id == season_id,
            ScheduleVariant.start_time == start_time,
            ScheduleVariant.is_for_labor_days.is_(labor),
            ScheduleVariant.is_for_saturdays.is_(saturday),
            ScheduleVariant.is_for_sundays_holydays.is_(sunday_holiday),
        )
        if exclude_id is not None:
            statement = statement.where(ScheduleVariant.id != exclude_id)
        return await self._session.scalar(statement)

    async def fetch_entries(self, variant_id: int) -> list[ReferenceSchedule]:
        """Вернуть времена остановок варианта."""

        result = await self._session.scalars(
            select(ReferenceSchedule)
            .where(ReferenceSchedule.trip_id == variant_id)
            .options(selectinload(ReferenceSchedule.station))
            .order_by(ReferenceSchedule.time.asc(), ReferenceSchedule.station_id.asc())
        )
        return list(result.all())

    async def replace_entries(
        self,
        variant_id: int,
        entries: list[ReferenceSchedule],
    ) -> None:
        """Заменить все времена остановок варианта."""

        await self._session.execute(
            delete(ReferenceSchedule).where(ReferenceSchedule.trip_id == variant_id)
        )
        self._session.add_all(entries)
        await self._session.flush()

    async def get_entry(
        self,
        variant_id: int,
        station_id: int,
        time: dt.time,
    ) -> ReferenceSchedule | None:
        """Вернуть одну запись расписания."""

        # В legacy-БД время хранится как timestamp, поэтому сравниваем
        # time-of-day в Python, а не полагаемся на равенство дат.
        result = await self._session.scalars(
            select(ReferenceSchedule).where(
                ReferenceSchedule.trip_id == variant_id,
                ReferenceSchedule.station_id == station_id,
            )
        )
        for entry in result:
            if entry.time == time:
                return entry
        return None

    async def fetch_station_ids(self, station_ids: set[int]) -> set[int]:
        """Вернуть существующие идентификаторы остановок."""

        if not station_ids:
            return set()
        result = await self._session.scalars(select(Station.id).where(Station.id.in_(station_ids)))
        return {int(station_id) for station_id in result}

    async def get_station(self, station_id: int) -> Station | None:
        """Вернуть остановку."""

        return await self._session.get(Station, station_id)

    async def get_route(self, route_id: int) -> Route | None:
        """Вернуть маршрут."""

        return await self._session.get(Route, route_id)

    def add(
        self,
        instance: Season | ScheduleVariant | ReferenceSchedule,
    ) -> None:
        """Добавить сезон, вариант или запись расписания в сессию."""

        self._session.add(instance)

    async def flush(self) -> None:
        """Сбросить изменения в БД."""

        await self._session.flush()

    async def commit(self) -> None:
        """Зафиксировать транзакцию."""

        await self._session.commit()

    async def delete(
        self,
        instance: Season | ScheduleVariant | ReferenceSchedule,
    ) -> None:
        """Удалить сезон, вариант или запись расписания."""

        await self._session.delete(instance)
        await self._session.flush()
