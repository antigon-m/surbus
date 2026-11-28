"""ORM-модель системного окна (пункта меню)."""

from sqlalchemy import BigInteger, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class SystemWindow(Base, TimestampMixin):
    """Окно, доступное клиентскому приложению.

    Запись возвращается командой ``loadSystemWindows`` и формирует меню
    приложения на стороне клиента.
    """

    __tablename__ = "system_windows"
    __table_args__ = (Index("ix_system_windows_name", "name"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    icon: Mapped[str | None] = mapped_column(String(255), nullable=True)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)

    def __repr__(self) -> str:
        return f"SystemWindow(id={self.id!r}, name={self.name!r})"
