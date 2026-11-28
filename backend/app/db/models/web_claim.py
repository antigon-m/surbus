"""ORM-модель оценок обращений пользователей."""

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Index,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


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
