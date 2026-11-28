"""ORM-модель анимации движения транспорта."""

from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, Float, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class VehicleAnimation(Base, TimestampMixin):
    """Состояние и траектория транспортного средства для анимации.

    Запись возвращается командой ``getVehiclesAnimation.php``. Ключ ``key``
    назначает источник данных (номер анимации), поэтому автоинкремент отключён.
    Траектория ``anim_points`` хранится JSON-массивом, как и прочие вложенные
    структуры протокола.
    """

    __tablename__ = "vehicle_animations"
    __table_args__ = (
        Index("ix_vehicle_animations_rid", "rid"),
        Index("ix_vehicle_animations_device_code", "device_code"),
    )

    key: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=False,
    )
    big_jump: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    anim_points: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    gos_num: Mapped[str | None] = mapped_column(String(64), nullable=True)
    garage_num: Mapped[str | None] = mapped_column(String(64), nullable=True)
    nav_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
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
    device_code: Mapped[str | None] = mapped_column(String(128), nullable=True)

    def __repr__(self) -> str:
        return f"VehicleAnimation(key={self.key!r}, device_code={self.device_code!r})"
