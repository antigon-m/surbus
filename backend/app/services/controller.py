"""Проверка учётных данных контроллера в запросах команд."""

import hmac
from dataclasses import dataclass

from app.core.config import ControllerSettings
from app.core.enums import CommandResult


@dataclass(frozen=True, slots=True)
class AuthorizationError:
    """Причина, по которой запрос команды был отклонён."""

    reason: CommandResult
    code: str
    message: str


class ControllerAuthorizer:
    """Проверяет, что запрос принадлежит настроенному контроллеру.

    Приложение обслуживает ровно один контроллер; его учётные данные задаются
    в :class:`app.core.config.ControllerSettings`.
    """

    def __init__(self, controller: ControllerSettings) -> None:
        self._controller = controller

    def authorize(
        self,
        *,
        token: str,
        controller_id: int,
        region_id: int,
    ) -> AuthorizationError | None:
        """Вернуть ошибку при несовпадении учётных данных, иначе ``None``."""

        if not hmac.compare_digest(
            token.encode("utf-8"),
            self._controller.t.encode("utf-8"),
        ):
            return AuthorizationError(
                reason=CommandResult.NO_AUTH,
                code="invalid_token",
                message="Недействительный токен.",
            )
        if controller_id != self._controller.id:
            return AuthorizationError(
                reason=CommandResult.DENIED,
                code="unknown_controller",
                message=f"Контроллер {controller_id} не зарегистрирован.",
            )
        if region_id != self._controller.reg:
            return AuthorizationError(
                reason=CommandResult.DENIED,
                code="unknown_region",
                message=f"Регион {region_id} не обслуживается контроллером.",
            )
        return None
