"""ORM-модель прогноза прибытия транспортного средства."""

from sqlalchemy import BigInteger, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class VehicleForecast(Base, TimestampMixin):
    """Прогноз прибытия транспортного средства, сохранённый для устройства.

    Запись возвращается командой ``getVehicleForecasts.php``.
    """

    __tablename__ = "vehicle_forecasts"
    __table_args__ = (Index("ix_vehicle_forecasts_device_code", "device_code"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    device_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    arrt: Mapped[int] = mapped_column(Integer, nullable=False)
    stid: Mapped[str] = mapped_column(String(64), nullable=False)
    stname: Mapped[str] = mapped_column(String(255), nullable=False)
    stdescr: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lat: Mapped[str] = mapped_column(String(32), nullable=False)
    lng: Mapped[str] = mapped_column(String(32), nullable=False)
    dir: Mapped[int] = mapped_column(Integer, nullable=False)

    def __repr__(self) -> str:
        return f"VehicleForecast(id={self.id!r}, device_code={self.device_code!r})"
