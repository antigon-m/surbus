"""Репозитории пользователей и их сессий."""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.auth import WebUser, WebUserSession


class WebUserRepository:
    """Доступ на чтение к таблице ``web_users``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_login(self, login: str) -> WebUser | None:
        """Вернуть пользователя по логину."""

        statement = select(WebUser).where(WebUser.login == login)
        return await self._session.scalar(statement)


class UserSessionRepository:
    """Доступ на чтение и запись к таблице ``web_user_sessions``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, session: WebUserSession) -> None:
        """Добавить новую сессию в сессию БД."""

        self._session.add(session)

    async def delete_by_token(self, token: str) -> None:
        """Удалить сессию по токену, если она существует."""

        await self._session.execute(delete(WebUserSession).where(WebUserSession.token == token))

    async def commit(self) -> None:
        """Зафиксировать транзакцию."""

        await self._session.commit()
