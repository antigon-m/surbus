"""ORM-модели дорожных событий и их справочников."""

from sqlalchemy import BigInteger, Boolean, Float, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class RoadEventType(Base, TimestampMixin):
    """Тип дорожного события.

    Справочник возвращается командой ``getRoadEventTypes.php`` и вложенным
    объектом ``type`` в команде ``getRoadEvents.php``.
    """

    __tablename__ = "road_event_types"
    __table_args__ = (UniqueConstraint("name", name="uq_road_event_types_name"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    icon_name: Mapped[str | None] = mapped_column(String(64), nullable=True)

    def __repr__(self) -> str:
        return f"RoadEventType(id={self.id!r}, name={self.name!r})"


class RoadEventStatus(Base, TimestampMixin):
    """Статус дорожного события.

    Справочник возвращается вложенным объектом ``status`` в команде
    ``getRoadEvents.php``.
    """

    __tablename__ = "road_event_statuses"
    __table_args__ = (UniqueConstraint("name", name="uq_road_event_statuses_name"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_hidden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    def __repr__(self) -> str:
        return f"RoadEventStatus(id={self.id!r}, name={self.name!r})"


class RoadEvent(Base, TimestampMixin):
    """Дорожное событие, добавленное пользователем.

    Запись создаётся командой ``addRoadEvent.php`` и возвращается командой
    ``getRoadEvents.php``. ``created_at`` из :class:`TimestampMixin` отдаётся
    клиенту как ``creationTimeUtc``.
    """

    __tablename__ = "road_events"
    __table_args__ = (
        Index("ix_road_events_type_id", "type_id"),
        Index("ix_road_events_status_id", "status_id"),
        Index("ix_road_events_web_user_id", "web_user_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    status_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    web_user_id: Mapped[int] = mapped_column(Integer, nullable=False)

    # Справочники не связаны внешними ключами: тип и статус задаются
    # идентификаторами из ответов портала, поэтому связь объявлена через
    # ``foreign()`` и только для чтения.
    type: Mapped[RoadEventType | None] = relationship(
        primaryjoin="foreign(RoadEvent.type_id) == RoadEventType.id",
        viewonly=True,
    )
    status: Mapped[RoadEventStatus | None] = relationship(
        primaryjoin="foreign(RoadEvent.status_id) == RoadEventStatus.id",
        viewonly=True,
    )

    def __repr__(self) -> str:
        return f"RoadEvent(id={self.id!r}, title={self.title!r})"
