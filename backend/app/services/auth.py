"""Бизнес-логика команд авторизации ``login`` и ``logout``."""

from dataclasses import dataclass

from app.db.models.auth import WebUserSession
from app.repositories.auth import UserSessionRepository, WebUserRepository
from app.schemas.auth import LoginData, LoginResult
from app.utils.security import generate_token, verify_password


@dataclass(slots=True)
class AuthService:
    """Авторизует пользователей и управляет их сессиями."""

    _users: WebUserRepository
    _sessions: UserSessionRepository

    async def login(self, data: LoginData) -> LoginResult | None:
        """Проверить креды и выдать токен сессии.

        Возвращает ``None``, если логин или пароль неверны.
        """

        user = await self._users.get_by_login(data.user)
        if user is None or not verify_password(data.password, user.password_hash):
            return None

        token = generate_token()
        self._sessions.add(WebUserSession(token=token, user_id=user.id))
        await self._sessions.commit()

        return LoginResult(
            token=token,
            user_id=str(user.id),
            user_description=user.description,
        )

    async def logout(self, token: str) -> None:
        """Удалить сессию по токену; повторный вызов безопасен."""

        await self._sessions.delete_by_token(token)
        await self._sessions.commit()
