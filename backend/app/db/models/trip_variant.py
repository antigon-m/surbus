from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.day_type import DayType
    from app.db.models.reference_schedule import ReferenceSchedule
    from app.db.models.route import Route
    from app.db.models.trip import Trip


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
