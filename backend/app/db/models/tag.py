"""ORM-модель тэга."""

from sqlalchemy import BigInteger, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class Tag(Base, TimestampMixin):
    """Тэг, привязанный к типу сущности.

    Запись возвращается командой ``getTags.php``. Поле
    ``for_entity_type_id`` определяет, к какому типу сущностей относится тэг
    (например, ``63`` — новости).
    """

    __tablename__ = "tags"
    __table_args__ = (Index("ix_tags_for_entity_type_id", "for_entity_type_id"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    symbols: Mapped[str | None] = mapped_column(String(64), nullable=True)
    for_entity_type_id: Mapped[int] = mapped_column(Integer, nullable=False)

    def __repr__(self) -> str:
        return f"Tag(id={self.id!r}, name={self.name!r})"
