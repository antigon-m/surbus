"""ORM-модель региона."""

from sqlalchemy import BigInteger, Float, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class Region(Base, TimestampMixin):
    """Регион, обслуживаемый транспортным порталом.

    Запись возвращается командой ``getRegions.php``.
    """

    __tablename__ = "regions"
    __table_args__ = (Index("ix_regions_name", "name"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    zoom: Mapped[int | None] = mapped_column(Integer, nullable=True)

    def __repr__(self) -> str:
        return f"Region(id={self.id!r}, name={self.name!r})"
