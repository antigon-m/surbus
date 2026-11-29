"""Схемы REST-API эталонных расписаний."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SeasonEntity(BaseModel):
    """Сезон действия расписания."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int = Field(description="Идентификатор сезона.")
    name: str = Field(description="Название сезона.")
    start_date: dt.date = Field(serialization_alias="startDate", description="Начало сезона.")
    end_date: dt.date = Field(serialization_alias="endDate", description="Конец сезона.")


class SeasonCreate(BaseModel):
    """Создание сезона."""

    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1, max_length=50, description="Название сезона.")
    start_date: dt.date = Field(alias="startDate", description="Начало сезона.")
    end_date: dt.date = Field(alias="endDate", description="Конец сезона.")

    @model_validator(mode="after")
    def _check_dates(self) -> SeasonCreate:
        if self.start_date > self.end_date:
            raise ValueError("start_date не может быть позже end_date")
        return self


class SeasonUpdate(BaseModel):
    """Изменение сезона."""

    model_config = ConfigDict(populate_by_name=True)

    name: str | None = Field(default=None, min_length=1, max_length=50)
    start_date: dt.date | None = Field(default=None, alias="startDate")
    end_date: dt.date | None = Field(default=None, alias="endDate")

    @model_validator(mode="after")
    def _check_dates(self) -> SeasonUpdate:
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.start_date > self.end_date
        ):
            raise ValueError("start_date не может быть позже end_date")
        return self


class ScheduleVariantEntity(BaseModel):
    """Вариант рейса для сезона и набора дней."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int = Field(description="Идентификатор варианта.")
    route_id: int = Field(serialization_alias="routeId", description="Идентификатор маршрута.")
    start_time: dt.time = Field(serialization_alias="startTime", description="Время отправления.")
    season_id: int = Field(serialization_alias="seasonId", description="Идентификатор сезона.")
    is_for_labor_days: bool = Field(
        serialization_alias="isForLaborDays",
        description="Действует в будние дни.",
    )
    is_for_saturdays: bool = Field(
        serialization_alias="isForSaturdays",
        description="Действует в субботу.",
    )
    is_for_sundays_holydays: bool = Field(
        serialization_alias="isForSundaysHolydays",
        description="Действует в воскресенье и праздничные дни.",
    )


class ScheduleVariantCreate(BaseModel):
    """Создание варианта рейса."""

    model_config = ConfigDict(populate_by_name=True)

    route_id: int = Field(alias="routeId", description="Идентификатор маршрута.")
    season_id: int = Field(alias="seasonId", description="Идентификатор сезона.")
    start_time: dt.time = Field(alias="startTime", description="Время отправления.")
    is_for_labor_days: bool = Field(
        default=False,
        alias="isForLaborDays",
        description="Будние дни.",
    )
    is_for_saturdays: bool = Field(default=False, alias="isForSaturdays", description="Суббота.")
    is_for_sundays_holydays: bool = Field(
        default=False,
        alias="isForSundaysHolydays",
        description="Воскресенье и праздники.",
    )


class ScheduleVariantUpdate(BaseModel):
    """Изменение варианта рейса."""

    model_config = ConfigDict(populate_by_name=True)

    route_id: int | None = Field(default=None, alias="routeId")
    season_id: int | None = Field(default=None, alias="seasonId")
    start_time: dt.time | None = Field(default=None, alias="startTime")
    is_for_labor_days: bool | None = Field(default=None, alias="isForLaborDays")
    is_for_saturdays: bool | None = Field(default=None, alias="isForSaturdays")
    is_for_sundays_holydays: bool | None = Field(default=None, alias="isForSundaysHolydays")


class ReferenceScheduleEntry(BaseModel):
    """Остановка и время прохождения."""

    model_config = ConfigDict(populate_by_name=True)

    station_id: int = Field(alias="stationId", description="Идентификатор остановки.")
    time: dt.time = Field(description="Плановое время.")


class ReferenceScheduleEntryEntity(ReferenceScheduleEntry):
    """Запись эталонного расписания с названием остановки."""

    variant_id: int = Field(
        serialization_alias="variantId",
        description="Идентификатор варианта рейса.",
    )
    station_name: str | None = Field(
        default=None,
        serialization_alias="stationName",
        description="Название остановки.",
    )


class ReferenceScheduleReplace(BaseModel):
    """Полная замена расписания варианта."""

    entries: list[ReferenceScheduleEntry] = Field(
        default_factory=list,
        description="Новый набор остановок и времён.",
    )


class ScheduleVariantDetail(ScheduleVariantEntity):
    """Вариант рейса с остановками."""

    stops: list[ReferenceScheduleEntryEntity] = Field(
        default_factory=list,
        description="Остановки варианта в порядке эксплуатационного дня.",
    )


class ImportReportEntity(BaseModel):
    """Отчёт импорта одного xlsx-файла."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    path: str = Field(description="Имя загруженного файла.")
    route_number: str | None = Field(
        default=None,
        serialization_alias="routeNumber",
        description="Номер маршрута.",
    )
    plate: str | None = Field(default=None, description="Госномер автобуса.")
    season_name: str | None = Field(
        default=None,
        serialization_alias="seasonName",
        description="Сезон.",
    )
    trips: int = Field(default=0, description="Сколько рейсов разобрано.")
    variants_created: int = Field(
        default=0,
        serialization_alias="variantsCreated",
        description="Создано вариантов.",
    )
    variants_reused: int = Field(
        default=0,
        serialization_alias="variantsReused",
        description="Использовано существующих вариантов.",
    )
    reference_inserted: int = Field(
        default=0,
        serialization_alias="referenceInserted",
        description="Добавлено времён.",
    )
    reference_skipped: int = Field(
        default=0,
        serialization_alias="referenceSkipped",
        description="Пропущено существующих времён.",
    )
    errors: list[str] = Field(default_factory=list, description="Ошибки.")
    warnings: list[str] = Field(default_factory=list, description="Предупреждения.")
