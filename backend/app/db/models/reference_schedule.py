"""ORM-модели эталонных расписаний.

Актуальная схема эталонного расписания:

* ``Season`` — сезон действия расписания (лето/зима и т. п.);
* ``ScheduleVariant`` — вариант рейса: маршрут, время отправления, сезон и
  набор флагов дней, к которым применяется расписание;
* ``ReferenceSchedule`` — времена прохождения остановок вариантом рейса.

``Trip`` и ``TripVariant`` сохранены в схеме для обратной совместимости, но
больше не используются: ``ReferenceSchedule`` ссылается на
``ScheduleVariant``.
"""

import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    TypeDecorator,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.db.models.route import Route
    from app.db.models.station import Station

_REFERENCE_TIME_DATE = datetime.date(2000, 1, 1)


class ReferenceTime(TypeDecorator[datetime.time]):
    """Время эталонного расписания поверх legacy-колонки ``timestamp``.

    В старых миграциях ``reference_schedules.time`` была создана как
    ``timestamp without time zone``. Импорт передаёт в неё ``datetime.time``,
    из-за чего PostgreSQL отклоняет вставку. Тип хранит время на фиксированной
    дате, а наружу возвращает обычное ``datetime.time``. Это сохраняет
    совместимость с уже существующей базой без изменения её схемы.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(
        self,
        value: datetime.time | datetime.datetime | None,
        dialect: object,
    ) -> datetime.datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime.datetime):
            return value.replace(tzinfo=None)
        return datetime.datetime.combine(
            _REFERENCE_TIME_DATE,
            value.replace(tzinfo=None),
        )

    def process_result_value(
        self,
        value: datetime.datetime | datetime.time | None,
        dialect: object,
    ) -> datetime.time | None:
        if value is None:
            return None
        if isinstance(value, datetime.datetime):
            return value.time().replace(tzinfo=None)
        return value.replace(tzinfo=None)


class Season(Base, TimestampMixin):
    """Сезон действия эталонного расписания."""

    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    start_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    end_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)

    variants: Mapped[list["ScheduleVariant"]] = relationship(
        back_populates="season",
        cascade="all, delete-orphan",
        order_by="ScheduleVariant.id",
    )

    def __repr__(self) -> str:
        return f"Season(id={self.id!r}, name={self.name!r})"


class DayType(Base, TimestampMixin):
    """Тип дня, к которому относится вариант рейса.

    Оставлен для обратной совместимости со старыми таблицами ``trip_variants``.
    Новые расписания используют флаги ``ScheduleVariant``.
    """

    __tablename__ = "day_types"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)

    variants: Mapped[list["TripVariant"]] = relationship(
        back_populates="day_type",
        order_by="TripVariant.id",
    )

    def __repr__(self) -> str:
        return f"DayType(id={self.id!r}, name={self.name!r})"


class Trip(Base, TimestampMixin):
    """Рейс: отправление, для которого задано одно или несколько расписаний.

    Оставлен для обратной совместимости со старыми таблицами ``trip_variants``.
    """

    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )

    variants: Mapped[list["TripVariant"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        order_by="TripVariant.id",
    )

    def __repr__(self) -> str:
        return f"Trip(id={self.id!r})"


class TripVariant(Base, TimestampMixin):
    """Устаревший вариант рейса: маршрут, тип дня и время отправления.

    Не используется новым кодом. Модель сохранена, чтобы не ломать уже
    существующую БД и её данные.
    """

    __tablename__ = "trip_variants"
    __table_args__ = (
        Index("ix_trip_variants_route_id", "route_id"),
        Index("ix_trip_variants_trip_id", "trip_id"),
        Index("ix_trip_variants_day_type_id", "day_type_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"),
        nullable=False,
    )
    trip_id: Mapped[int] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"),
        nullable=False,
    )
    day_type_id: Mapped[int] = mapped_column(
        ForeignKey("day_types.id"),
        nullable=False,
    )
    start_time: Mapped[datetime.datetime] = mapped_column(DateTime, nullable=False)

    route: Mapped["Route"] = relationship()
    trip: Mapped["Trip"] = relationship(back_populates="variants")
    day_type: Mapped["DayType"] = relationship(back_populates="variants")

    def __repr__(self) -> str:
        return f"TripVariant(id={self.id!r}, route_id={self.route_id!r})"


class ScheduleVariant(Base, TimestampMixin):
    """Вариант рейса для сезона и набора дней недели.

    Один и тот же маршрут может иметь несколько вариантов: например, летний
    будничный, летний субботний и зимний будничный. Признаки дней задаются
    независимыми флагами, потому что один вариант может действовать сразу в
    несколько типов дней.
    """

    __tablename__ = "schedule_variants"
    __table_args__ = (
        Index("ix_schedule_variants_route_id", "route_id"),
        Index("ix_schedule_variants_season_id", "season_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"),
        nullable=False,
    )
    start_time: Mapped[datetime.time] = mapped_column(Time, nullable=False)
    season_id: Mapped[int] = mapped_column(
        ForeignKey("seasons.id", ondelete="CASCADE"),
        nullable=False,
    )
    is_for_labor_days: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    is_for_saturdays: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    is_for_sundays_holydays: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    route: Mapped["Route"] = relationship(back_populates="schedule_variants")
    season: Mapped["Season"] = relationship(back_populates="variants")
    reference_schedule_entries: Mapped[list["ReferenceSchedule"]] = relationship(
        back_populates="schedule_variant",
        cascade="all, delete-orphan",
        order_by="ReferenceSchedule.time",
    )

    def __repr__(self) -> str:
        return (
            f"ScheduleVariant(id={self.id!r}, route_id={self.route_id!r}, "
            f"start_time={self.start_time!r})"
        )


class ReferenceSchedule(Base, TimestampMixin):
    """Плановое время прохождения остановки вариантом рейса.

    Ключ составной: расписание однозначно определяется вариантом рейса,
    остановкой и временем. Используется для расчёта пунктуальности.
    """

    __tablename__ = "reference_schedules"
    __table_args__ = (Index("ix_reference_schedules_station_id", "station_id"),)

    trip_id: Mapped[int] = mapped_column(
        ForeignKey("schedule_variants.id", ondelete="CASCADE"),
        primary_key=True,
    )
    station_id: Mapped[int] = mapped_column(
        ForeignKey("stations.id", ondelete="CASCADE"),
        primary_key=True,
    )
    time: Mapped[datetime.time] = mapped_column(ReferenceTime(), primary_key=True)

    schedule_variant: Mapped["ScheduleVariant"] = relationship(
        back_populates="reference_schedule_entries",
    )
    station: Mapped["Station"] = relationship()

    def __repr__(self) -> str:
        return (
            f"ReferenceSchedule(trip_id={self.trip_id!r}, "
            f"station_id={self.station_id!r}, time={self.time!r})"
        )
