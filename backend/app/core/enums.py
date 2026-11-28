"""Перечисления, общие для схем API и сервисного слоя."""

from enum import StrEnum


class CommandResult(StrEnum):
    """Допустимые значения поля ``r`` в ответе команды."""

    OK = "ok"
    FAIL = "fail"
    DENIED = "denied"
    NO_AUTH = "no auth"
