"""Построители тел запросов для тестов протокола команд."""

from typing import Any

TOKEN = "11111111-50b3-4fec-b922-8a50a1d38366"
AUTHORIZATION_CONTROLLER_ID = 0
CONTROLLER_ID = 23
TRANSPORT_PORTAL_CONTROLLER_ID = 26
REGION_ID = 86002


def build_command(
    command: str,
    data: dict[str, Any] | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    """Построить корректное тело запроса команды и применить переопределения."""

    payload: dict[str, Any] = {
        "t": TOKEN,
        "ct": CONTROLLER_ID,
        "cd": command,
        "reg": REGION_ID,
    }
    if data is not None:
        payload["data"] = data
    payload.update(overrides)
    return payload


def build_transport_command(
    command: str,
    data: dict[str, Any] | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    """Построить тело запроса команды контроллера транспортного портала."""

    payload_overrides: dict[str, Any] = {"ct": TRANSPORT_PORTAL_CONTROLLER_ID}
    payload_overrides.update(overrides)
    return build_command(command, data, **payload_overrides)
