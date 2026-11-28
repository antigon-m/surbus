"""Схемы команд авторизации ``login`` и ``logout``.

Контроллер авторизации имеет номер ``0`` и доступен всегда. Команды не
используют общие правила проверки контроллера: ``login`` не требует
действующего токена, а ``logout`` принимает любой токен и просто удаляет
соответствующую сессию, если она существует.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class LoginData(BaseModel):
    """Параметры выполнения команды ``login``."""

    model_config = ConfigDict(populate_by_name=True)

    user: str = Field(min_length=1, description="Логин пользователя.")
    # ``pass`` — ключевое слово Python, поэтому поле называется ``password``,
    # а в JSON оно остаётся ``pass``.
    password: str = Field(alias="pass", min_length=1, description="Пароль пользователя.")


class LoginRequest(BaseModel):
    """Тело запроса команды ``login``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 0,
                    "cd": "login",
                    "reg": 86002,
                    "data": {"user": "demo", "pass": "demo"},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера авторизации — `0`.")
    cd: Literal["login"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: LoginData = Field(description="Логин и пароль пользователя.")


class LoginResult(BaseModel):
    """Результат успешной авторизации."""

    model_config = ConfigDict(populate_by_name=True)

    token: str = Field(description="Токен сессии.")
    user_id: str = Field(serialization_alias="userId", description="Идентификатор пользователя.")
    user_description: str = Field(
        serialization_alias="userDescription",
        description="Описание пользователя.",
    )


class LoginResponse(CommandResponse[LoginResult]):
    """Ответ команды ``login``."""


class LogoutRequest(BaseModel):
    """Тело запроса команды ``logout`` (без объекта ``data``)."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 0,
                    "cd": "logout",
                    "reg": 86002,
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера авторизации — `0`.")
    cd: Literal["logout"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")


class LogoutResponse(CommandResponse[None]):
    """Ответ команды ``logout`` (данные не возвращаются)."""


class RestLoginRequest(BaseModel):
    """Тело REST-запроса авторизации."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {"user": "demo", "pass": "demo"},
            ]
        },
    )

    user: str = Field(min_length=1, description="Логин пользователя.")
    # В REST-запросе поле называется ``pass``, как и в протоколе команд.
    password: str = Field(alias="pass", min_length=1, description="Пароль пользователя.")


class RestLogoutRequest(BaseModel):
    """Тело REST-запроса деавторизации."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={"examples": [{"token": "<токен сессии>"}]},
    )

    token: str = Field(min_length=1, description="Токен сессии, выданный при входе.")


class PrecaptchaRequest(BaseModel):
    """Тело запроса команды ``precaptchaRequest.php``.

    Команда не требует ``t``/``ct``/``reg``: клиент передаёт только название
    команды и необязательный токен капчи ``tk``.
    """

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={"examples": [{"cd": "precaptchaRequest.php", "tk": ""}]},
    )

    cd: Literal["precaptchaRequest.php"] = Field(description="Название команды.")
    tk: str | None = Field(default=None, description="Токен капчи.")


class PrecaptchaResult(BaseModel):
    """Результат проверки необходимости капчи."""

    precaptcha: bool = Field(description="Признак необходимости предварительной капчи.")


class PrecaptchaResponse(CommandResponse[PrecaptchaResult]):
    """Ответ команды ``precaptchaRequest.php``."""
