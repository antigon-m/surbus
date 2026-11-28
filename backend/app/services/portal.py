"""HTTP-клиент транспортного портала.

Портал принимает команды протокола Api10 по адресу
``/php/apiRequest.php?<команда>``: тело запроса — JSON с полями ``t``, ``ct``,
``cd``, ``reg`` и ``data``, ответ — объект с ``r``, ``reason``, ``message`` и
``data``. Клиент используется утилитой ``python -m app.cli sync-portal``, чтобы
наполнять локальную БД реальными данными портала.
"""

from types import TracebackType
from typing import Any
from urllib.parse import urlsplit

import httpx


class PortalError(RuntimeError):
    """Портал ответил отличным от ``ok`` результатом."""

    def __init__(self, command: str, reason: str | None, message: str | None) -> None:
        self.command = command
        self.reason = reason
        self.message = message
        details = message or reason or "неизвестная ошибка"
        super().__init__(f"{command}: {details}")


class PortalClient:
    """Минимальный клиент команд портала.

    ``transport`` позволяет подменить сетевой слой в тестах (``httpx.MockTransport``).
    """

    def __init__(
        self,
        *,
        url: str,
        token: str,
        ct: int,
        reg: int,
        timeout_s: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url = url
        self._token = token
        self._ct = ct
        self._reg = reg

        headers = {"User-Agent": "surbus-sync/0.1"}
        parts = urlsplit(url)
        if parts.scheme and parts.netloc:
            origin = f"{parts.scheme}://{parts.netloc}"
            headers["Origin"] = origin
            headers["Referer"] = f"{origin}/"

        self._client = httpx.AsyncClient(
            timeout=timeout_s,
            transport=transport,
            headers=headers,
        )

    async def __aenter__(self) -> "PortalClient":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Закрыть нижележащий HTTP-клиент."""

        await self._client.aclose()

    async def call(
        self,
        command: str,
        data: dict[str, Any] | None = None,
        *,
        extra: dict[str, Any] | None = None,
    ) -> Any:
        """Выполнить команду портала и вернуть её ``data``.

        ``extra`` добавляет поля верхнего уровня конверта (например, ``w``
        для запросов расписаний).

        :raises PortalError: если портал вернул ``r != "ok"``.
        """

        payload = {
            "t": self._token,
            "ct": self._ct,
            "cd": command,
            "reg": self._reg,
            "data": data or {},
            **(extra or {}),
        }
        response = await self._client.post(f"{self._url}?{command}", json=payload)
        response.raise_for_status()

        body = response.json()
        if not isinstance(body, dict):
            raise PortalError(command, None, "неожиданный формат ответа")
        if body.get("r") != "ok":
            raise PortalError(command, body.get("reason"), body.get("message"))
        return body.get("data")
