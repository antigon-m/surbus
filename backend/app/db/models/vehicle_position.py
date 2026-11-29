"""ORM-модель истории GPS-наблюдений транспорта."""

import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class VehiclePosition(Base, TimestampMixin):
    """Одно наблюдение местоположения транспортного средства.

    Строка добавляется на каждом опросе портала (``getVehiclesAnimation.php``)
    и образует временной ряд GPS-меток для статистики: пробег, скорость,
    отклонения от расписания и покрытие маршрута. Пара ``device_code`` и
    ``nav_time`` уникальна, поэтому повторный опрос не создаёт дубликатов.

    Время ``nav_time`` хранится в UTC: портал отдаёт его без часового пояса,
    такое значение трактуется как UTC — так же, как это делает фронтенд.
    """

    __tablename__ = "vehicle_positions"
    __table_args__ = (
        UniqueConstraint(
            "device_code",
            "nav_time",
            name="uq_vehicle_positions_device_code_nav_time",
        ),
        Index("ix_vehicle_positions_rid", "rid"),
        Index("ix_vehicle_positions_nav_time", "nav_time"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    key: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        nullable=False,
    )
    device_code: Mapped[str] = mapped_column(String(128), nullable=False)
    gos_num: Mapped[str | None] = mapped_column(String(64), nullable=True)
    garage_num: Mapped[str | None] = mapped_column(String(64), nullable=True)
    nav_time: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    speed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dir: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rid: Mapped[int] = mapped_column(Integer, nullable=False)
    srid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rtype: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rnum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    state_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    low_floor: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wifi: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    flags: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    big_jump: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    def __repr__(self) -> str:
        return (
            f"VehiclePosition(id={self.id!r}, device_code={self.device_code!r}, "
            f"nav_time={self.nav_time!r})"
        )
