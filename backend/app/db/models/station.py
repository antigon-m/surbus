"""ORM-модель остановки."""

from typing import Any

from sqlalchemy import JSON, BigInteger, Float, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class Station(Base, TimestampMixin):
    """Остановка общественного транспорта.

    Запись возвращается командой ``getStations.php``. Поле ``address``
    отдаётся клиенту как ``adress`` — так оно названо в ответе портала.
    """

    __tablename__ = "stations"
    __table_args__ = (Index("ix_stations_name", "name"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    direction: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    short_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tags: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)

    def __repr__(self) -> str:
        return f"Station(id={self.id!r}, name={self.name!r})"
