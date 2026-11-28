"""Бизнес-логика редактирования эталонных расписаний."""

from __future__ import annotations

import datetime as dt
import itertools
from dataclasses import dataclass

from app.core.schedule_time import service_minute
from app.db.models.reference_schedule import ReferenceSchedule, ScheduleVariant, Season
from app.repositories.reference_schedule import ReferenceScheduleRepository
from app.schemas.reference_schedule import (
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


class ReferenceScheduleError(Exception):
    """Базовая ошибка редактирования расписания."""


class ReferenceScheduleNotFound(ReferenceScheduleError):
    """Запись не найдена."""


class ReferenceScheduleConflict(ReferenceScheduleError):
    """Конфликт уникальности."""


class ReferenceScheduleValidation(ReferenceScheduleError):
    """Некорректные данные."""


@dataclass(slots=True)
class ReferenceScheduleService:
    """CRUD сезонов, вариантов и остановок эталонного расписания."""

    _repository: ReferenceScheduleRepository

    # ------------------------------------------------------------------
    # Сезоны
    # ------------------------------------------------------------------
    async def list_seasons(self) -> list[SeasonEntity]:
        """Вернуть все сезоны."""

        seasons = await self._repository.fetch_seasons()
        return [SeasonEntity.model_validate(season) for season in seasons]

    async def get_season(self, season_id: int) -> SeasonEntity:
        """Вернуть сезон."""

        season = await self._require_season(season_id)
        return SeasonEntity.model_validate(season)

    async def create_season(self, data: SeasonCreate) -> SeasonEntity:
        """Создать сезон."""

        await self._ensure_season_name_free(data.name)
        season = Season(
            name=data.name,
            start_date=data.start_date,
            end_date=data.end_date,
        )
        self._repository.add(season)
        await self._repository.commit()
        return SeasonEntity.model_validate(season)

    async def update_season(self, season_id: int, data: SeasonUpdate) -> SeasonEntity:
        """Изменить сезон."""

        season = await self._require_season(season_id)
        if data.name is not None and data.name != season.name:
            await self._ensure_season_name_free(data.name, exclude_id=season.id)
            season.name = data.name
        if data.start_date is not None:
            season.start_date = data.start_date
        if data.end_date is not None:
            season.end_date = data.end_date
        if season.start_date > season.end_date:
            raise ReferenceScheduleValidation("start_date не может быть позже end_date")
        await self._repository.commit()
        return SeasonEntity.model_validate(season)

    async def delete_season(self, season_id: int) -> None:
        """Удалить сезон вместе с его вариантами."""

        season = await self._require_season(season_id)
        await self._repository.delete(season)
        await self._repository.commit()

    # ------------------------------------------------------------------
    # Варианты рейсов
    # ------------------------------------------------------------------
    async def list_variants(
        self,
        *,
        route_id: int | None = None,
        season_id: int | None = None,
        labor: bool | None = None,
        saturday: bool | None = None,
        sunday_holiday: bool | None = None,
        skip: int = 0,
        take: int | None = None,
    ) -> list[ScheduleVariantEntity]:
        """Вернуть варианты, упорядоченные по эксплуатационному времени."""

        variants = await self._repository.fetch_variants(
            route_id=route_id,
            season_id=season_id,
            labor=labor,
            saturday=saturday,
            sunday_holiday=sunday_holiday,
        )
        variants.sort(key=lambda item: (service_minute(item.start_time), item.id))
        if skip:
            variants = variants[skip:]
        if take is not None:
            variants = variants[:take]
        return [ScheduleVariantEntity.model_validate(item) for item in variants]

    async def get_variant(self, variant_id: int) -> ScheduleVariantDetail:
        """Вернуть вариант с расписанием остановок."""

        variant = await self._require_variant(variant_id, with_entries=True)
        return self._detail(variant)

    async def create_variant(self, data: ScheduleVariantCreate) -> ScheduleVariantEntity:
        """Создать вариант рейса."""

        await self._validate_variant_refs(data.route_id, data.season_id)
        self._validate_flags(
            data.is_for_labor_days,
            data.is_for_saturdays,
            data.is_for_sundays_holydays,
        )
        duplicate = await self._repository.find_variant(
            route_id=data.route_id,
            season_id=data.season_id,
            start_time=data.start_time,
            labor=data.is_for_labor_days,
            saturday=data.is_for_saturdays,
            sunday_holiday=data.is_for_sundays_holydays,
        )
        if duplicate is not None:
            raise ReferenceScheduleConflict("Такой вариант рейса уже существует")
        variant = ScheduleVariant(
            route_id=data.route_id,
            season_id=data.season_id,
            start_time=data.start_time,
            is_for_labor_days=data.is_for_labor_days,
            is_for_saturdays=data.is_for_saturdays,
            is_for_sundays_holydays=data.is_for_sundays_holydays,
        )
        self._repository.add(variant)
        await self._repository.commit()
        return ScheduleVariantEntity.model_validate(variant)

    async def update_variant(
        self,
        variant_id: int,
        data: ScheduleVariantUpdate,
    ) -> ScheduleVariantEntity:
        """Изменить вариант рейса."""

        variant = await self._require_variant(variant_id)
        route_id = data.route_id if data.route_id is not None else variant.route_id
        season_id = data.season_id if data.season_id is not None else variant.season_id
        start_time = data.start_time if data.start_time is not None else variant.start_time
        labor = (
            data.is_for_labor_days
            if data.is_for_labor_days is not None
            else variant.is_for_labor_days
        )
        saturday = (
            data.is_for_saturdays if data.is_for_saturdays is not None else variant.is_for_saturdays
        )
        sunday_holiday = (
            data.is_for_sundays_holydays
            if data.is_for_sundays_holydays is not None
            else variant.is_for_sundays_holydays
        )
        await self._validate_variant_refs(route_id, season_id)
        self._validate_flags(labor, saturday, sunday_holiday)
        duplicate = await self._repository.find_variant(
            route_id=route_id,
            season_id=season_id,
            start_time=start_time,
            labor=labor,
            saturday=saturday,
            sunday_holiday=sunday_holiday,
            exclude_id=variant.id,
        )
        if duplicate is not None:
            raise ReferenceScheduleConflict("Такой вариант рейса уже существует")
        variant.route_id = route_id
        variant.season_id = season_id
        variant.start_time = start_time
        variant.is_for_labor_days = labor
        variant.is_for_saturdays = saturday
        variant.is_for_sundays_holydays = sunday_holiday
        await self._repository.commit()
        return ScheduleVariantEntity.model_validate(variant)

    async def delete_variant(self, variant_id: int) -> None:
        """Удалить вариант и его расписание."""

        variant = await self._require_variant(variant_id)
        await self._repository.delete(variant)
        await self._repository.commit()

    # ------------------------------------------------------------------
    # Остановки варианта
    # ------------------------------------------------------------------
    async def list_entries(self, variant_id: int) -> list[ReferenceScheduleEntryEntity]:
        """Вернуть остановки варианта."""

        await self._require_variant(variant_id)
        entries = await self._repository.fetch_entries(variant_id)
        entries.sort(key=lambda item: (service_minute(item.time), item.station_id))
        return [self._entry_entity(item) for item in entries]

    async def replace_entries(
        self,
        variant_id: int,
        data: ReferenceScheduleReplace,
    ) -> list[ReferenceScheduleEntryEntity]:
        """Полностью заменить расписание варианта."""

        await self._require_variant(variant_id)
        entries = await self._validate_entries(data.entries)
        await self._repository.replace_entries(
            variant_id,
            [
                ReferenceSchedule(
                    trip_id=variant_id,
                    station_id=entry.station_id,
                    time=entry.time,
                )
                for entry in entries
            ],
        )
        await self._repository.commit()
        return await self.list_entries(variant_id)

    async def add_entry(
        self,
        variant_id: int,
        data: ReferenceScheduleEntry,
    ) -> ReferenceScheduleEntryEntity:
        """Добавить остановку в расписание варианта."""

        await self._require_variant(variant_id)
        existing = await self._repository.fetch_entries(variant_id)
        combined = [
            ReferenceScheduleEntry(station_id=item.station_id, time=item.time) for item in existing
        ]
        combined.append(data)
        await self._validate_entries(combined)
        self._repository.add(
            ReferenceSchedule(
                trip_id=variant_id,
                station_id=data.station_id,
                time=data.time,
            )
        )
        await self._repository.commit()
        station = await self._repository.get_station(data.station_id)
        return ReferenceScheduleEntryEntity(
            variant_id=variant_id,
            station_id=data.station_id,
            time=data.time,
            station_name=station.name if station is not None else None,
        )

    async def delete_entry(
        self,
        variant_id: int,
        station_id: int,
        time: dt.time,
    ) -> None:
        """Удалить остановку из расписания варианта."""

        await self._require_variant(variant_id)
        entry = await self._repository.get_entry(variant_id, station_id, time)
        if entry is None:
            raise ReferenceScheduleNotFound("Запись расписания не найдена")
        await self._repository.delete(entry)
        await self._repository.commit()

    # ------------------------------------------------------------------
    # Внутренние проверки
    # ------------------------------------------------------------------
    async def _require_season(self, season_id: int) -> Season:
        season = await self._repository.get_season(season_id)
        if season is None:
            raise ReferenceScheduleNotFound("Сезон не найден")
        return season

    async def _require_variant(
        self,
        variant_id: int,
        *,
        with_entries: bool = False,
    ) -> ScheduleVariant:
        variant = await self._repository.get_variant(variant_id, with_entries=with_entries)
        if variant is None:
            raise ReferenceScheduleNotFound("Вариант рейса не найден")
        return variant

    async def _ensure_season_name_free(self, name: str, *, exclude_id: int | None = None) -> None:
        season = await self._repository.get_season_by_name(name)
        if season is not None and season.id != exclude_id:
            raise ReferenceScheduleConflict("Сезон с таким названием уже существует")

    async def _validate_variant_refs(self, route_id: int, season_id: int) -> None:
        if await self._repository.get_route(route_id) is None:
            raise ReferenceScheduleNotFound("Маршрут не найден")
        if await self._repository.get_season(season_id) is None:
            raise ReferenceScheduleNotFound("Сезон не найден")

    @staticmethod
    def _validate_flags(labor: bool, saturday: bool, sunday_holiday: bool) -> None:
        if not (labor or saturday or sunday_holiday):
            raise ReferenceScheduleValidation("нужно выбрать хотя бы один тип дня")

    async def _validate_entries(
        self,
        entries: list[ReferenceScheduleEntry],
    ) -> list[ReferenceScheduleEntry]:
        seen: set[tuple[int, dt.time]] = set()
        for entry in entries:
            key = (entry.station_id, entry.time)
            if key in seen:
                raise ReferenceScheduleConflict(
                    f"Остановка {entry.station_id} уже есть в {entry.time:%H:%M}"
                )
            seen.add(key)
        station_ids = {entry.station_id for entry in entries}
        existing_ids = await self._repository.fetch_station_ids(station_ids)
        missing = station_ids - existing_ids
        if missing:
            raise ReferenceScheduleNotFound(
                f"Остановки не найдены: {', '.join(map(str, sorted(missing)))}"
            )
        ordered = sorted(entries, key=lambda item: (service_minute(item.time), item.station_id))
        for previous, current in itertools.pairwise(ordered):
            if service_minute(current.time) <= service_minute(previous.time):
                raise ReferenceScheduleValidation(
                    f"Время {current.time:%H:%M} не позже {previous.time:%H:%M}"
                )
        return ordered

    @staticmethod
    def _entry_entity(entry: ReferenceSchedule) -> ReferenceScheduleEntryEntity:
        return ReferenceScheduleEntryEntity(
            variant_id=entry.trip_id,
            station_id=entry.station_id,
            time=entry.time,
            station_name=entry.station.name if entry.station is not None else None,
        )

    def _detail(self, variant: ScheduleVariant) -> ScheduleVariantDetail:
        entries = sorted(
            variant.reference_schedule_entries,
            key=lambda item: (service_minute(item.time), item.station_id),
        )
        base = ScheduleVariantEntity.model_validate(variant)
        return ScheduleVariantDetail(
            **base.model_dump(),
            stops=[self._entry_entity(entry) for entry in entries],
        )
