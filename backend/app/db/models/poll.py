"""ORM-модели опросов портала.

Опросы возвращаются командами ``getPolls.php``, ``getPollById.php`` и
``getPollStatisticsById.php``, а ответы принимает ``addPollAnswer.php``.
Вопросы и варианты ответа хранятся отдельными таблицами, ответы пользователей
— в ``poll_answers``.
"""

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin


class Poll(Base, TimestampMixin):
    """Опрос портала.

    Запись возвращается списком в ``getPolls.php`` и подробно (с вопросами)
    в ``getPollById.php``.
    """

    __tablename__ = "polls"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")

    questions: Mapped[list["PollQuestion"]] = relationship(
        back_populates="poll",
        cascade="all, delete-orphan",
        order_by="PollQuestion.order",
    )

    def __repr__(self) -> str:
        return f"Poll(id={self.id!r}, title={self.title!r})"


class PollQuestion(Base, TimestampMixin):
    """Вопрос опроса."""

    __tablename__ = "poll_questions"
    __table_args__ = (Index("ix_poll_questions_poll_id", "poll_id"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    poll_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        ForeignKey("polls.id", ondelete="CASCADE"),
        nullable=False,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # В ответе портала поле называется ``order``; колонка — ``ord``, чтобы не
    # конфликтовать с зарезервированным словом SQL.
    order: Mapped[int] = mapped_column("ord", Integer, nullable=False, default=0)

    poll: Mapped[Poll] = relationship(back_populates="questions")
    options: Mapped[list["PollOption"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="PollOption.order",
    )

    def __repr__(self) -> str:
        return f"PollQuestion(id={self.id!r}, poll_id={self.poll_id!r})"


class PollOption(Base, TimestampMixin):
    """Вариант ответа на вопрос опроса."""

    __tablename__ = "poll_options"
    __table_args__ = (Index("ix_poll_options_question_id", "question_id"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    question_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        ForeignKey("poll_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    text: Mapped[str] = mapped_column(String(255), nullable=False)
    order: Mapped[int] = mapped_column("ord", Integer, nullable=False, default=0)

    question: Mapped[PollQuestion] = relationship(back_populates="options")

    def __repr__(self) -> str:
        return f"PollOption(id={self.id!r}, question_id={self.question_id!r})"


class PollAnswer(Base, TimestampMixin):
    """Ответ пользователя на вопрос опроса.

    Ответ выбирает вариант ``option_id`` либо содержит собственный текст
    ``own_answer_text``. Пара записей пользователя ограничена одним ответом на
    вопрос в рамках опроса, поэтому ``(poll_id, question_id, wuid)``
    индексируется.
    """

    __tablename__ = "poll_answers"
    __table_args__ = (
        Index("ix_poll_answers_poll_id", "poll_id"),
        Index("ix_poll_answers_poll_question_wuid", "poll_id", "question_id", "wuid"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    poll_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        ForeignKey("polls.id", ondelete="CASCADE"),
        nullable=False,
    )
    question_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        ForeignKey("poll_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    option_id: Mapped[int | None] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        ForeignKey("poll_options.id", ondelete="CASCADE"),
        nullable=True,
    )
    own_answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    wuid: Mapped[int | None] = mapped_column(Integer, nullable=True)

    def __repr__(self) -> str:
        return f"PollAnswer(id={self.id!r}, poll_id={self.poll_id!r})"
