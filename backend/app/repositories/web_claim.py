"""Репозитории обращений пользователей и оценок."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.web_claim import WebClaim, WebClaimImage, WebClaimType, WebClaimVote


def _escape_like(value: str) -> str:
    """Экранировать спецсимволы LIKE, чтобы ввод сравнивался буквально."""

    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _search_expression(query: str) -> ColumnElement[bool]:
    """Собрать условие поиска по заголовку и содержанию обращения."""

    pattern = f"%{_escape_like(query)}%"
    return or_(
        WebClaim.title.ilike(pattern, escape="\\"),
        WebClaim.content.ilike(pattern, escape="\\"),
    )


class WebClaimRepository:
    """Доступ на чтение и запись к таблицам обращений."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        q: str | None = None,
        created_on: date | None = None,
    ) -> list[WebClaim]:
        """Вернуть обращения с типами, статусами и картинками.

        ``created_on`` ограничивает выдачу одним днём (UTC).
        """

        statement = (
            select(WebClaim)
            .options(
                selectinload(WebClaim.type),
                selectinload(WebClaim.status),
                selectinload(WebClaim.images),
            )
            .order_by(WebClaim.created_at.desc(), WebClaim.id.desc())
        )
        if q:
            statement = statement.where(_search_expression(q))
        if created_on is not None:
            start = datetime.combine(created_on, time.min, tzinfo=UTC)
            statement = statement.where(
                WebClaim.created_at >= start,
                WebClaim.created_at < start + timedelta(days=1),
            )

        result = await self._session.scalars(statement)
        return list(result.all())

    async def get(self, claim_id: int) -> WebClaim | None:
        """Вернуть обращение с типом, статусом и картинками."""

        statement = (
            select(WebClaim)
            .options(
                selectinload(WebClaim.type),
                selectinload(WebClaim.status),
                selectinload(WebClaim.images),
            )
            .where(WebClaim.id == claim_id)
        )
        return await self._session.scalar(statement)

    def add(self, claim: WebClaim) -> None:
        """Добавить новое обращение в сессию."""

        self._session.add(claim)

    async def get_image(self, image_id: int) -> WebClaimImage | None:
        """Вернуть картинку обращения по её идентификатору."""

        statement = select(WebClaimImage).where(WebClaimImage.id == image_id)
        return await self._session.scalar(statement)

    async def fetch_types(self) -> list[WebClaimType]:
        """Вернуть справочник типов обращений."""

        statement = select(WebClaimType).order_by(
            WebClaimType.name.asc(),
            WebClaimType.id.asc(),
        )
        result = await self._session.scalars(statement)
        return list(result.all())

    async def flush(self) -> None:
        """Отправить накопленные изменения в БД, не завершая транзакцию."""

        await self._session.flush()

    async def commit(self) -> None:
        """Зафиксировать транзакцию."""

        await self._session.commit()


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

        counts = await self.counts_by_claim_ids([web_claim_id])
        return counts.get(web_claim_id, (0, 0))

    async def counts_by_claim_ids(
        self,
        claim_ids: Sequence[int],
    ) -> dict[int, tuple[int, int]]:
        """Вернуть количество оценок «за» и «против» для набора обращений."""

        if not claim_ids:
            return {}

        statement = (
            select(
                WebClaimVote.web_claim_id,
                WebClaimVote.value,
                func.count(),
            )
            .where(WebClaimVote.web_claim_id.in_(claim_ids))
            .group_by(WebClaimVote.web_claim_id, WebClaimVote.value)
        )

        counts: dict[int, list[int]] = {}
        for claim_id, value, count in (await self._session.execute(statement)).all():
            pair = counts.setdefault(claim_id, [0, 0])
            if value == 1:
                pair[0] += count
            else:
                pair[1] += count

        return {claim_id: (pair[0], pair[1]) for claim_id, pair in counts.items()}

    async def liked_claim_ids(self, wuid: int, claim_ids: Sequence[int]) -> set[int]:
        """Вернуть обращения, которым пользователь поставил оценку «за»."""

        if not claim_ids:
            return set()

        statement = select(WebClaimVote.web_claim_id).where(
            WebClaimVote.wuid == wuid,
            WebClaimVote.web_claim_id.in_(claim_ids),
            WebClaimVote.value == 1,
        )
        return set((await self._session.scalars(statement)).all())

    async def flush(self) -> None:
        """Отправить накопленные изменения в БД, не завершая транзакцию."""

        await self._session.flush()

    async def commit(self) -> None:
        """Зафиксировать транзакцию."""

        await self._session.commit()
