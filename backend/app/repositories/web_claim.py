"""Репозиторий оценок обращений пользователей."""

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.web_claim import WebClaimVote


class WebClaimVoteRepository:
    """Доступ на чтение и запись к таблице ``web_claim_votes``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, *, wuid: int, web_claim_id: int) -> WebClaimVote | None:
        """Вернуть оценку пользователя для обращения, если она уже есть."""

        statement = select(WebClaimVote).where(
            WebClaimVote.wuid == wuid,
            WebClaimVote.web_claim_id == web_claim_id,
        )
        return await self._session.scalar(statement)

    def add(self, vote: WebClaimVote) -> None:
        """Добавить новую оценку в сессию."""

        self._session.add(vote)

    async def count_votes(self, web_claim_id: int) -> tuple[int, int]:
        """Вернуть количество оценок «за» и «против» для обращения."""

        statement = select(
            func.coalesce(func.sum(case((WebClaimVote.value == 1, 1), else_=0)), 0),
            func.coalesce(func.sum(case((WebClaimVote.value == -1, 1), else_=0)), 0),
        ).where(WebClaimVote.web_claim_id == web_claim_id)

        row = (await self._session.execute(statement)).one()
        return int(row[0]), int(row[1])

    async def flush(self) -> None:
        """Отправить накопленные изменения в БД, не завершая транзакцию."""

        await self._session.flush()

    async def commit(self) -> None:
        """Зафиксировать транзакцию."""

        await self._session.commit()
