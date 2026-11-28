"""ORM-модель прогноза прибытия к остановке."""

from sqlalchemy import JSON, BigInteger, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class StationForecast(Base, TimestampMixin):
    """Прогноз прибытия транспортного средства к остановке.

    Запись возвращается командой ``getStationForecasts.php``.
    """

    __tablename__ = "station_forecasts"
    __table_args__ = (Index("ix_station_forecasts_station_id", "station_id"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    station_id: Mapped[int] = mapped_column(Integer, nullable=False)
    device_code: Mapped[str] = mapped_column(String(128), nullable=False)
    route_id: Mapped[int] = mapped_column(Integer, nullable=False)
    route_short_name: Mapped[str] = mapped_column(String(64), nullable=False)
    route_name: Mapped[str] = mapped_column(String(255), nullable=False)
    route_number: Mapped[str] = mapped_column(String(64), nullable=False)
    route_type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    subroute_id: Mapped[int] = mapped_column(Integer, nullable=False)
    last_station: Mapped[str] = mapped_column(String(255), nullable=False)
    where_go: Mapped[str] = mapped_column(String(255), nullable=False)
    arrival_time_in_sec: Mapped[int] = mapped_column(Integer, nullable=False)
    type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    vehicle_tag_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)

    def __repr__(self) -> str:
        return f"StationForecast(id={self.id!r}, station_id={self.station_id!r})"
