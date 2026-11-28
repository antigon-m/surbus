from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Station(Base):
    __tablename__ = "stations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    position_latitude: Mapped[float] = mapped_column(nullable=False)
    position_longitude: Mapped[float] = mapped_column(nullable=False)
    direction_to: Mapped[str | None] = mapped_column(String(255))
    opposite_station_id: Mapped[int | None] = mapped_column(ForeignKey("stations.id"))

    opposite_station: Mapped[Station | None] = relationship(
        remote_side="Station.id",
    )
    route_elements: Mapped[list[RouteElement]] = relationship(back_populates="station")
    reference_schedule_entries: Mapped[list[ReferenceSchedule]] = relationship(
        back_populates="station"
    )


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[str] = mapped_column(String(6), primary_key=True)
    start_station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)

    start_station: Mapped[Station] = relationship()
    routes: Mapped[list[RouteElement]] = relationship(back_populates="route")
    trips: Mapped[list[TripVariant]] = relationship(back_populates="route")


class RouteElement(Base):
    __tablename__ = "route_elements"

    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id"), primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"), primary_key=True)

    route: Mapped[Route] = relationship(back_populates="routes")
    station: Mapped[Station] = relationship(back_populates="route_elements")


class DayType(Base):
    __tablename__ = "day_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)

    variants: Mapped[list[TripVariant]] = relationship(back_populates="day_type")


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    variants: Mapped[list[TripVariant]] = relationship(back_populates="trip")


class TripVariant(Base):
    __tablename__ = "trip_variants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), nullable=False)
    day_type_id: Mapped[int] = mapped_column(ForeignKey("day_types.id"), nullable=False)

    route: Mapped[Route] = relationship(back_populates="trips")
    day_type: Mapped[DayType] = relationship(back_populates="variants")
    reference_schedule_entries: Mapped[list[ReferenceSchedule]] = relationship(
        back_populates="trip"
    )
    trip: Mapped[Trip] = relationship(back_populates="variants")


class ReferenceSchedule(Base):
    __tablename__ = "reference_schedules"

    trip_id: Mapped[int] = mapped_column(ForeignKey("trip_variants.id"), primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"), primary_key=True)
    time: Mapped[datetime] = mapped_column(DateTime, primary_key=True)

    trip: Mapped[TripVariant] = relationship(back_populates="reference_schedule_entries")
    station: Mapped[Station] = relationship(back_populates="reference_schedule_entries")
