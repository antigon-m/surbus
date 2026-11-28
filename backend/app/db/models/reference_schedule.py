"""ORM-модели эталонных расписаний.

Модели описывают плановые расписания транспортного портала как единый
агрегат: рейс (``Trip``) содержит варианты (``TripVariant``), каждый вариант
привязан к маршруту и типу дня (``DayType``), а времена прохождения остановок
хранятся в ``ReferenceSchedule``.

Модели собраны в одном модуле намеренно: они ссылаются друг на друга через
двусторонние связи, и разделение по файлам создавало бы циклы импортов.
"""

import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.db.models.route import Route
    from app.db.models.station import Station


class DayType(Base, TimestampMixin):
    """Тип дня, к которому относится вариант рейса.

    Различает будни, выходные и другие календарные режимы расписания.
    Идентификатор приходит из справочника транспортного портала.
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

    Варианты рейса различаются маршрутом, типом дня и временем отправления.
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
    """Вариант рейса: маршрут, тип дня и время отправления.

    К варианту привязываются записи эталонного расписания — времена
    прохождения остановок маршрута.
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
    reference_schedule_entries: Mapped[list["ReferenceSchedule"]] = relationship(
        back_populates="trip_variant",
        cascade="all, delete-orphan",
        order_by="ReferenceSchedule.time",
    )

    def __repr__(self) -> str:
        return f"TripVariant(id={self.id!r}, route_id={self.route_id!r})"


class ReferenceSchedule(Base, TimestampMixin):
    """Плановое время прохождения остановки вариантом рейса.

    Ключ составной: расписание однозначно определяется вариантом рейса,
    остановкой и временем. Используется для расчёта пунктуальности.
    """

    __tablename__ = "reference_schedules"
    __table_args__ = (Index("ix_reference_schedules_station_id", "station_id"),)

    trip_id: Mapped[int] = mapped_column(
        ForeignKey("trip_variants.id", ondelete="CASCADE"),
        primary_key=True,
    )
    station_id: Mapped[int] = mapped_column(
        ForeignKey("stations.id", ondelete="CASCADE"),
        primary_key=True,
    )
    time: Mapped[datetime.datetime] = mapped_column(DateTime, primary_key=True)

    trip_variant: Mapped["TripVariant"] = relationship(
        back_populates="reference_schedule_entries",
    )
    station: Mapped["Station"] = relationship()

    def __repr__(self) -> str:
        return (
            f"ReferenceSchedule(trip_id={self.trip_id!r}, "
            f"station_id={self.station_id!r}, time={self.time!r})"
        )
