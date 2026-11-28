"""Эндпоинты авторизации.

Контроллер авторизации имеет номер ``0`` и доступен всегда: его не нужно
настраивать в конфигурации сервера, а общие проверки ``ControllerAuthorizer``
к этим командам не применяются. ``login`` проверяет только номер контроллера,
``logout`` принимает любой токен и удаляет соответствующую сессию, если она
есть.

Команды доступны как по исходным путям (``/login``, ``/logout``), так и под
``settings.API_V1_PREFIX`` (``/api/v1/login``, ``/api/v1/logout``).

Для доверенных клиентов дополнительно опубликованы REST-ресурсы
``POST /api/v1/auth/login`` и ``POST /api/v1/auth/logout``: они принимают
тело обычного REST-запроса (без конверта команды) и не требуют передачи
``ct`` и ``reg``.
"""

from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import AuthServiceDep
from app.core.enums import CommandResult
from app.schemas.auth import (
    LoginData,
    LoginRequest,
    LoginResponse,
    LoginResult,
    LogoutRequest,
    LogoutResponse,
    PrecaptchaRequest,
    PrecaptchaResponse,
    PrecaptchaResult,
    RestLoginRequest,
    RestLogoutRequest,
)

router = APIRouter(tags=["Protocol: Authorization"])
rest_router = APIRouter(tags=["REST API: Authorization"])

AUTHORIZATION_CONTROLLER_ID = 0
_INVALID_CREDENTIALS_REASON = "invalid_credentials"
_INVALID_CREDENTIALS_MESSAGE = "Неверный логин или пароль."
_PRECAPTCHA_SUCCESS_REASON = "precaptcha success"


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Авторизоваться",
    description=(
        "Проверяет логин и пароль пользователя и возвращает токен сессии. "
        "Контроллер авторизации (`ct = 0`) доступен всегда и не требует "
        "предварительной настройки.\n\n"
        "Если логин или пароль неверны, возвращается HTTP 200 с "
        '`r = "fail"` и `reason = "invalid_credentials"`. Если `ct` не равен '
        '`0`, возвращается `r = "denied"`.'
    ),
    response_description="Конверт с токеном и данными пользователя.",
)
async def login(request: LoginRequest, service: AuthServiceDep) -> LoginResponse:
    """Выполнить команду ``login``."""

    if request.ct != AUTHORIZATION_CONTROLLER_ID:
        return LoginResponse(
            r=CommandResult.DENIED,
            reason="unknown_controller",
            message=f"Контроллер {request.ct} не зарегистрирован.",
        )

    result = await service.login(request.data)
    if result is None:
        return LoginResponse(
            r=CommandResult.FAIL,
            reason=_INVALID_CREDENTIALS_REASON,
            message=_INVALID_CREDENTIALS_MESSAGE,
        )
    return LoginResponse(r=CommandResult.OK, data=result)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Деавторизоваться",
    description=(
        "Удаляет сессию, выданную командой `login`. Команда идемпотентна: "
        "если сессии с переданным токеном нет, всё равно возвращается "
        '`r = "ok"`. Контроллер авторизации (`ct = 0`) доступен всегда.\n\n'
        'Если `ct` не равен `0`, возвращается `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def logout(request: LogoutRequest, service: AuthServiceDep) -> LogoutResponse:
    """Выполнить команду ``logout``."""

    if request.ct != AUTHORIZATION_CONTROLLER_ID:
        return LogoutResponse(
            r=CommandResult.DENIED,
            reason="unknown_controller",
            message=f"Контроллер {request.ct} не зарегистрирован.",
        )

    await service.logout(request.t)
    return LogoutResponse(r=CommandResult.OK)


@rest_router.post(
    "/auth/login",
    response_model=LoginResult,
    summary="Авторизоваться (REST)",
    description=(
        "REST-вариант команды `login`. Принимает логин и пароль в теле запроса "
        "и возвращает токен сессии; `ct` и `reg` не передаются."
    ),
    response_description="Токен сессии и данные пользователя.",
    responses={401: {"description": "Неверный логин или пароль."}},
)
async def login_rest(request: RestLoginRequest, service: AuthServiceDep) -> LoginResult:
    """Выполнить REST-вход без конверта команды."""

    data = LoginData.model_validate({"user": request.user, "pass": request.password})
    result = await service.login(data)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=_INVALID_CREDENTIALS_MESSAGE,
        )
    return result


@rest_router.post(
    "/auth/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Деавторизоваться (REST)",
    description=(
        "REST-вариант команды `logout`. Удаляет сессию по токену и всегда "
        "возвращает `204 No Content`, даже если сессии уже нет."
    ),
    responses={204: {"description": "Сессия удалена."}},
)
async def logout_rest(request: RestLogoutRequest, service: AuthServiceDep) -> Response:
    """Выполнить REST-выход без конверта команды."""

    await service.logout(request.token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/precaptchaRequest.php",
    response_model=PrecaptchaResponse,
    summary="Проверить необходимость капчи",
    description=(
        "Подготовительный запрос к капче при входе. Команда доступна без "
        "`t`/`ct`/`reg`: клиент передаёт только название команды и токен капчи "
        "`tk`. На данном сервере капча не настроена, поэтому возвращается "
        '`precaptcha = true` и `reason = "precaptcha success"`.'
    ),
    response_description="Конверт с признаком необходимости капчи.",
)
async def precaptcha_request(request: PrecaptchaRequest) -> PrecaptchaResponse:
    """Выполнить команду ``precaptchaRequest.php``."""

    return PrecaptchaResponse(
        r=CommandResult.OK,
        reason=_PRECAPTCHA_SUCCESS_REASON,
        data=PrecaptchaResult(precaptcha=True),
    )


@rest_router.post(
    "/auth/precaptcha",
    response_model=PrecaptchaResult,
    summary="Проверить необходимость капчи (REST)",
    description=(
        "REST-вариант команды `precaptchaRequest.php`. Возвращает признак "
        "необходимости предварительной капчи; учётные данные контроллера не "
        "передаются."
    ),
    response_description="Признак необходимости капчи.",
)
async def precaptcha_rest() -> PrecaptchaResult:
    """Вернуть признак необходимости капчи без конверта команды."""

    return PrecaptchaResult(precaptcha=True)
