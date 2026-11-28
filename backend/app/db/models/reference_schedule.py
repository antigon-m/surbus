from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.station import Station
    from app.db.models.trip_variant import TripVariant


class ReferenceSchedule(Base):
    __tablename__ = "reference_schedules"

    trip_id: Mapped[int] = mapped_column(ForeignKey("trip_variants.id"), primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"), primary_key=True)
    time: Mapped[datetime] = mapped_column(DateTime, primary_key=True)

    trip: Mapped[TripVariant] = relationship(back_populates="reference_schedule_entries")
    station: Mapped[Station] = relationship(back_populates="reference_schedule_entries")
