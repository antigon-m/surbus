"""ORM-модели новостей и их связи с тэгами."""

import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin
from app.db.models.tag import Tag

news_tags = Table(
    "news_tags",
    Base.metadata,
    Column(
        "news_id",
        BigInteger().with_variant(Integer(), "sqlite"),
        ForeignKey("news.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tag_id",
        BigInteger().with_variant(Integer(), "sqlite"),
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class News(Base, TimestampMixin):
    """Новость портала.

    Запись возвращается командами ``getNews.php`` и ``getNewsById.php``.
    """

    __tablename__ = "news"
    __table_args__ = (Index("ix_news_start_show_time_utc", "start_show_time_utc"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_html: Mapped[str] = mapped_column(Text, nullable=False)
    start_show_time_utc: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    tags: Mapped[list[Tag]] = relationship(
        secondary=news_tags,
        order_by="Tag.id",
    )

    def __repr__(self) -> str:
        return f"News(id={self.id!r}, title={self.title!r})"
