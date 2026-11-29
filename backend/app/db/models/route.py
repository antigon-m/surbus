"""ORM-модели маршрутов транспортного портала."""

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, BigInteger, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.db.models.reference_schedule import ScheduleVariant


class Route(Base, TimestampMixin):
    """Маршрут городского транспорта.

    Запись возвращается командами ``getRoutes.php``, ``getStationRoutes.php`` и
    ``getRouteById.php``.
    """

    __tablename__ = "routes"
    __table_args__ = (
        Index("ix_routes_name", "name"),
        Index("ix_routes_short_name", "short_name"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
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
    tags: Mapped[list[Any] | dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    subroutes: Mapped[list["RouteSubroute"]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        order_by="RouteSubroute.id",
    )
    schedule_variants: Mapped[list["ScheduleVariant"]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        order_by="ScheduleVariant.id",
    )

    def __repr__(self) -> str:
        return f"Route(id={self.id!r}, name={self.name!r})"


class RouteSubroute(Base, TimestampMixin):
    """Подмаршрут: участок маршрута с точками и остановками."""

    __tablename__ = "route_subroutes"
    __table_args__ = (Index("ix_route_subroutes_route_id", "route_id"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    route: Mapped[Route] = relationship(back_populates="subroutes")
    points: Mapped[list["RoutePoint"]] = relationship(
        back_populates="subroute",
        cascade="all, delete-orphan",
        order_by="RoutePoint.id",
    )
    stations: Mapped[list["RouteStation"]] = relationship(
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

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    subroute_id: Mapped[int] = mapped_column(
        ForeignKey("route_subroutes.id", ondelete="CASCADE"),
        nullable=False,
    )
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)

    subroute: Mapped[RouteSubroute] = relationship(back_populates="points")


class RouteStation(Base, TimestampMixin):
    """Остановка подмаршрута."""

    __tablename__ = "route_stations"
    __table_args__ = (Index("ix_route_stations_subroute_id", "subroute_id"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    subroute_id: Mapped[int] = mapped_column(
        ForeignKey("route_subroutes.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    direction: Mapped[int] = mapped_column(Integer, nullable=False)

    subroute: Mapped[RouteSubroute] = relationship(back_populates="stations")


class StationRoute(Base, TimestampMixin):
    """Связь остановки и проходящего через неё маршрута."""

    __tablename__ = "station_routes"
    __table_args__ = (
        Index("ix_station_routes_station_id", "station_id"),
        Index("ix_station_routes_route_id", "route_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    station_id: Mapped[int] = mapped_column(Integer, nullable=False)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"StationRoute(station_id={self.station_id!r}, route_id={self.route_id!r})"
