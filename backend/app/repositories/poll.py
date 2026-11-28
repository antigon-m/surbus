"""Репозиторий опросов портала."""

from collections.abc import Sequence

from sqlalchemy import distinct, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.poll import Poll, PollAnswer, PollQuestion


class PollRepository:
    """Доступ на чтение и запись к таблицам опросов."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(self, *, skip: int = 0, take: int | None = None) -> list[Poll]:
        """Вернуть страницу опросов."""

        statement = select(Poll).order_by(Poll.id.asc())
        if skip:
            statement = statement.offset(skip)
        if take is not None:
            statement = statement.limit(take)

        result = await self._session.scalars(statement)
        return list(result.all())

    async def get(self, poll_id: int) -> Poll | None:
        """Вернуть опрос с вопросами и вариантами ответа."""

        statement = (
            select(Poll)
            .options(
                selectinload(Poll.questions).selectinload(PollQuestion.options),
            )
            .where(Poll.id == poll_id)
        )
        return await self._session.scalar(statement)

    async def has_answer(self, *, poll_id: int, wuid: int) -> bool:
        """Проверить, отвечал ли пользователь на опрос."""

        statement = select(
            exists().where(
                PollAnswer.poll_id == poll_id,
                PollAnswer.wuid == wuid,
            )
        )
        return bool(await self._session.scalar(statement))

    def add_answers(self, answers: Sequence[PollAnswer]) -> None:
        """Добавить ответы пользователя в сессию."""

        self._session.add_all(answers)

    async def statistics(self, poll_id: int) -> tuple[int, list[tuple[int, int | None, int]]]:
        """Вернуть число прошедших опрос и распределение ответов.

        Результат — пара ``(total_users, rows)``, где ``rows`` содержит кортежи
        ``(question_id, option_id, count)``; для собственных ответов
        ``option_id`` равен ``None``.
        """

        total_statement = select(func.count(distinct(PollAnswer.wuid))).where(
            PollAnswer.poll_id == poll_id,
            PollAnswer.wuid.is_not(None),
        )
        total_users = int(await self._session.scalar(total_statement) or 0)

        rows_statement = (
            select(
                PollAnswer.question_id,
                PollAnswer.option_id,
                func.count(),
            )
            .where(PollAnswer.poll_id == poll_id)
            .group_by(PollAnswer.question_id, PollAnswer.option_id)
            .order_by(PollAnswer.question_id, PollAnswer.option_id)
        )
        rows = (await self._session.execute(rows_statement)).all()
        return total_users, [(int(q), opt, int(count)) for q, opt, count in rows]

    async def flush(self) -> None:
        """Отправить накопленные изменения в БД, не завершая транзакцию."""

        await self._session.flush()

    async def commit(self) -> None:
        """Зафиксировать транзакцию."""

        await self._session.commit()
