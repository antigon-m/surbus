"""ORM-модели обращений пользователей и оценок."""

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class WebClaimType(Base, TimestampMixin):
    """Тип обращения.

    Справочник возвращается вложенным объектом ``type`` в команде
    ``getWebClaims.php`` и указывается при добавлении обращения.
    """

    __tablename__ = "web_claim_types"
    __table_args__ = (UniqueConstraint("name", name="uq_web_claim_types_name"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    def __repr__(self) -> str:
        return f"WebClaimType(id={self.id!r}, name={self.name!r})"


class WebClaimStatus(Base, TimestampMixin):
    """Статус обращения.

    Справочник возвращается вложенным объектом ``status`` в команде
    ``getWebClaims.php``.
    """

    __tablename__ = "web_claim_statuses"
    __table_args__ = (UniqueConstraint("name", name="uq_web_claim_statuses_name"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    def __repr__(self) -> str:
        return f"WebClaimStatus(id={self.id!r}, name={self.name!r})"


class WebClaim(Base, TimestampMixin):
    """Обращение пользователя.

    Запись создаётся командой ``addWebClaim.php`` и возвращается командой
    ``getWebClaims.php``. ``created_at`` из :class:`TimestampMixin` отдаётся
    клиенту как ``creationTimeUtc``.
    """

    __tablename__ = "web_claims"
    __table_args__ = (
        Index("ix_web_claims_wuid", "wuid"),
        Index("ix_web_claims_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    wuid: Mapped[int] = mapped_column(Integer, nullable=False)
    type_id: Mapped[int] = mapped_column(
        ForeignKey("web_claim_types.id"),
        nullable=False,
    )
    status_id: Mapped[int | None] = mapped_column(
        ForeignKey("web_claim_statuses.id"),
        nullable=True,
    )
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    response: Mapped[str | None] = mapped_column(Text, nullable=True)

    type: Mapped[WebClaimType | None] = relationship()
    status: Mapped[WebClaimStatus | None] = relationship()
    images: Mapped[list["WebClaimImage"]] = relationship(
        back_populates="claim",
        cascade="all, delete-orphan",
        order_by="WebClaimImage.id",
    )

    def __repr__(self) -> str:
        return f"WebClaim(id={self.id!r}, title={self.title!r})"


class WebClaimImage(Base, TimestampMixin):
    """Изображение, приложенное к обращению."""

    __tablename__ = "web_claim_images"
    __table_args__ = (Index("ix_web_claim_images_claim_id", "claim_id"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    claim_id: Mapped[int] = mapped_column(
        ForeignKey("web_claims.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_type: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="image/png",
    )
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    claim: Mapped[WebClaim] = relationship(back_populates="images")

    def __repr__(self) -> str:
        return f"WebClaimImage(id={self.id!r}, claim_id={self.claim_id!r})"


class WebClaimVote(Base, TimestampMixin):
    """Оценка «за» или «против», выставленная пользователем обращению.

    Запись создаётся и обновляется командами ``likeWebClaim.php`` и
    ``dislikeWebClaim.php``. Пользователь может голосовать за обращение только
    один раз: повторный голос заменяет предыдущую оценку.
    """

    __tablename__ = "web_claim_votes"
    __table_args__ = (
        UniqueConstraint("wuid", "web_claim_id", name="uq_web_claim_votes_wuid"),
        CheckConstraint("value IN (-1, 1)", name="value"),
        Index("ix_web_claim_votes_web_claim_id", "web_claim_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    wuid: Mapped[int] = mapped_column(Integer, nullable=False)
    web_claim_id: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[int] = mapped_column(Integer, nullable=False)

    def __repr__(self) -> str:
        return (
            f"WebClaimVote(wuid={self.wuid!r}, "
            f"web_claim_id={self.web_claim_id!r}, value={self.value!r})"
        )
