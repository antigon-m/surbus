from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.reference_schedule import ReferenceSchedule
    from app.db.models.route import Route, RouteStation, RouteSubroute


class Station(Base):
    """Остановка городского транспорта."""

    __tablename__ = "stations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    position_latitude: Mapped[float] = mapped_column(nullable=False)
    position_longitude: Mapped[float] = mapped_column(nullable=False)
    direction_to: Mapped[str | None] = mapped_column(String(255))
    opposite_station_id: Mapped[int | None] = mapped_column(ForeignKey("stations.id"))

    opposite_station: Mapped[Station | None] = relationship(
        remote_side="Station.id",
    )
    start_routes: Mapped[list[Route]] = relationship(back_populates="start_station")
    reference_schedule_entries: Mapped[list[ReferenceSchedule]] = relationship(
        back_populates="station"
    )
    subroutes: Mapped[list[RouteSubroute]] = relationship(
        secondary="route_stations",
        back_populates="stations",
        order_by="RouteSubroute.id",
        viewonly=True,
    )
    route_stations: Mapped[list[RouteStation]] = relationship(back_populates="station")
