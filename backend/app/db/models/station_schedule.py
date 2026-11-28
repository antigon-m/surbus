"""ORM-модели расписаний остановки."""

import datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, Date, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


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


class StationSchedulesFull(Base, TimestampMixin):
    """Полное расписание остановки.

    Запись возвращается командой ``getStationSchedulesFull.php``. Полезная
    нагрузка хранится JSON-объектом: состав элементов ``points`` и
    ``intervals`` в спецификации не описан, поэтому структура передаётся
    клиенту без изменений.
    """

    __tablename__ = "station_schedules_full"
    __table_args__ = (
        Index(
            "ix_station_schedules_full_lookup",
            "station_id",
            "route_type",
            "route_number",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    station_id: Mapped[int] = mapped_column(Integer, nullable=False)
    route_type: Mapped[str] = mapped_column(String(64), nullable=False)
    route_number: Mapped[str] = mapped_column(String(64), nullable=False)
    date: Mapped[datetime.date | None] = mapped_column(Date, nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    def __repr__(self) -> str:
        return (
            f"StationSchedulesFull(id={self.id!r}, station_id={self.station_id!r}, "
            f"route_number={self.route_number!r})"
        )
