"""ORM-модели пользователей и их сессий."""

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class WebUser(Base, TimestampMixin):
    """Пользователь веб-портала.

    Запись используется командами ``login`` и ``logout``. Пароль хранится
    только в виде хеша (см. :mod:`app.utils.security`).
    """

    __tablename__ = "web_users"
    __table_args__ = (UniqueConstraint("login", name="uq_web_users_login"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    login: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    sessions: Mapped[list["WebUserSession"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"WebUser(id={self.id!r}, login={self.login!r})"


class WebUserSession(Base, TimestampMixin):
    """Активная сессия пользователя, выданная командой ``login``."""

    __tablename__ = "web_user_sessions"
    __table_args__ = (
        UniqueConstraint("token", name="uq_web_user_sessions_token"),
        Index("ix_web_user_sessions_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    token: Mapped[str] = mapped_column(String(255), nullable=False)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("web_users.id", ondelete="CASCADE"),
        nullable=False,
    )

    user: Mapped[WebUser] = relationship(back_populates="sessions")

    def __repr__(self) -> str:
        return f"WebUserSession(id={self.id!r}, user_id={self.user_id!r})"
