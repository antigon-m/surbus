"""ORM-модель расписания остановки."""

import datetime

from sqlalchemy import BigInteger, Date, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin


class StationSchedule(Base, TimestampMixin):
    """Элемент расписания остановки для маршрута и даты.

    Запись возвращается командой ``getStationSchedules.php``.
    """

    __tablename__ = "station_schedules"
    __table_args__ = (Index("ix_station_schedules_lookup", "station_id", "route_id", "date"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    schedule_element_id: Mapped[int] = mapped_column(Integer, nullable=False)
    station_id: Mapped[int] = mapped_column(Integer, nullable=False)
    route_id: Mapped[int] = mapped_column(Integer, nullable=False)
    date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    time: Mapped[str] = mapped_column(String(32), nullable=False)
    ord: Mapped[int] = mapped_column(Integer, nullable=False)

    def __repr__(self) -> str:
        return (
            f"StationSchedule(id={self.id!r}, station_id={self.station_id!r}, date={self.date!r})"
        )
