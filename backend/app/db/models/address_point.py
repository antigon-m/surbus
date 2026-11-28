"""ORM-модель адресной точки для обратного геокодирования."""

from sqlalchemy import BigInteger, Float, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class AddressPoint(Base, TimestampMixin):
    """Геокодированный адрес с координатами.

    Команда ``getAddressByPosition`` ищет ближайшую точку в заданном радиусе и
    возвращает компоненты её адреса.
    """

    __tablename__ = "address_points"
    __table_args__ = (
        # Составной индекс для предварительной фильтрации по прямоугольнику.
        Index("ix_address_points_coordinates", "lat", "lng"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)

    house_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    road: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city_district: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(255), nullable=True)
    village: Mapped[str | None] = mapped_column(String(255), nullable=True)
    state: Mapped[str | None] = mapped_column(String(255), nullable=True)
    region: Mapped[str | None] = mapped_column(String(255), nullable=True)
    postcode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    country: Mapped[str | None] = mapped_column(String(255), nullable=True)

    def __repr__(self) -> str:
        return f"AddressPoint(id={self.id!r}, lat={self.lat!r}, lng={self.lng!r})"
