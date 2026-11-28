from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.db.models.station import Station
    from app.db.models.trip_variant import TripVariant


class Route(Base, TimestampMixin):
    """Маршрут городского транспорта.

    Запись возвращается командами ``getRoutes.php``, ``getStationRoutes.php`` и
    ``getRouteById.php``.

    Остановки маршрута доступны только через подмаршруты:
    ``Route <- RouteSubroute <- RouteStation -> Station``.
    """

    __tablename__ = "routes"
    __table_args__ = (
        Index("ix_routes_name", "name"),
        Index("ix_routes_short_name", "short_name"),
    )

    id: Mapped[str] = mapped_column(String(6), primary_key=True)
    start_station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    number: Mapped[str] = mapped_column(String(64), nullable=False)
    route_type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    short_name: Mapped[str] = mapped_column(String(64), nullable=False)
    from_station: Mapped[str] = mapped_column(String(255), nullable=False)
    to_station: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    route_regular_type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[int] = mapped_column(Integer, nullable=False)
    length: Mapped[float] = mapped_column(Float, nullable=False)
    duration: Mapped[float] = mapped_column(Float, nullable=False)
    note: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    tags: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    start_station: Mapped[Station] = relationship(
        back_populates="start_routes",
        foreign_keys=[start_station_id],
    )
    trips: Mapped[list[TripVariant]] = relationship(back_populates="route")
    subroutes: Mapped[list[RouteSubroute]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        order_by="RouteSubroute.id",
    )

    def __repr__(self) -> str:
        return f"Route(id={self.id!r}, name={self.name!r})"


class RouteSubroute(Base, TimestampMixin):
    """Подмаршрут: участок маршрута с точками и остановками."""

    __tablename__ = "route_subroutes"
    __table_args__ = (Index("ix_route_subroutes_route_id", "route_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[str] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    route: Mapped[Route] = relationship(back_populates="subroutes")
    points: Mapped[list[RoutePoint]] = relationship(
        back_populates="subroute",
        cascade="all, delete-orphan",
        order_by="RoutePoint.id",
    )
    stations: Mapped[list[Station]] = relationship(
        secondary="route_stations",
        back_populates="subroutes",
        order_by="RouteStation.id",
        viewonly=True,
    )
    route_stations: Mapped[list[RouteStation]] = relationship(
        back_populates="subroute",
        cascade="all, delete-orphan",
        order_by="RouteStation.id",
    )

    def __repr__(self) -> str:
        return f"RouteSubroute(id={self.id!r}, name={self.name!r})"


class RoutePoint(Base, TimestampMixin):
    """Точка подмаршрута."""

    __tablename__ = "route_points"
    __table_args__ = (Index("ix_route_points_subroute_id", "subroute_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subroute_id: Mapped[int] = mapped_column(
        ForeignKey("route_subroutes.id", ondelete="CASCADE"),
        nullable=False,
    )
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)

    subroute: Mapped[RouteSubroute] = relationship(back_populates="points")


class RouteStation(Base, TimestampMixin):
    """Остановка в составе подмаршрута.

    Ассоциация ``RouteSubroute`` — ``Station`` с порядком следования и
    направлением движения ``direction``.
    """

    __tablename__ = "route_stations"
    __table_args__ = (
        Index("ix_route_stations_subroute_id", "subroute_id"),
        Index("ix_route_stations_station_id", "station_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subroute_id: Mapped[int] = mapped_column(
        ForeignKey("route_subroutes.id", ondelete="CASCADE"),
        nullable=False,
    )
    station_id: Mapped[int] = mapped_column(
        ForeignKey("stations.id", ondelete="CASCADE"),
        nullable=False,
    )
    direction: Mapped[int] = mapped_column(Integer, nullable=False)

    subroute: Mapped[RouteSubroute] = relationship(back_populates="route_stations")
    station: Mapped[Station] = relationship(back_populates="route_stations")

    def __repr__(self) -> str:
        return f"RouteStation(subroute_id={self.subroute_id!r}, station_id={self.station_id!r})"
