"""Точка входа приложения FastAPI."""

from fastapi import FastAPI

from app.api.v1.router import api_router, command_router
from app.core.config import settings

OPENAPI_TAGS = [
    # Протокольные команды: пути повторяют спецификацию контроллеров и
    # доступны как без префикса, так и под ``/api/v1``.
    {
        "name": "Protocol: System windows",
        "description": "Команды протокола: получение системных окон (пунктов меню).",
    },
    {
        "name": "Protocol: Address",
        "description": "Команды протокола: определение адреса по координатам.",
    },
    {
        "name": "Protocol: Transport portal",
        "description": (
            "Команды протокола контроллера транспортного портала: прогнозы "
            "прибытия, расписания остановок, маршруты и анимация движения "
            "транспорта."
        ),
    },
    {
        "name": "Protocol: Reference data",
        "description": ("Команды протокола: справочники регионов, остановок и тэгов."),
    },
    {
        "name": "Protocol: News",
        "description": "Команды протокола: новости портала.",
    },
    {
        "name": "Protocol: Polls",
        "description": "Команды протокола: опросы портала и статистика прохождения.",
    },
    {
        "name": "Protocol: Authorization",
        "description": (
            "Команды контроллера авторизации (`ct = 0`): вход и выход "
            "пользователя. Контроллер доступен всегда и не требует настройки."
        ),
    },
    {
        "name": "Protocol: Web claims",
        "description": "Команды протокола: обращения пользователей и их оценки.",
    },
    {
        "name": "Protocol: Road events",
        "description": "Команды протокола: добавление дорожных событий.",
    },
    # Собственные REST-ресурсы: опубликованы только под ``/api/v1`` и не
    # требуют передачи учётных данных контроллера.
    {
        "name": "REST API: System windows",
        "description": "REST-ресурс: список системных окон без учётных данных контроллера.",
    },
    {
        "name": "REST API: Address",
        "description": "REST-ресурс: адрес по координатам без учётных данных контроллера.",
    },
    {
        "name": "REST API: Transport portal",
        "description": (
            "REST-ресурсы транспортного портала: прогнозы, расписания (включая "
            "полное расписание остановки) и маршруты без учётных данных "
            "контроллера."
        ),
    },
    {
        "name": "REST API: Reference data",
        "description": (
            "REST-ресурсы справочников: регионы, остановки и тэги без учётных данных контроллера."
        ),
    },
    {
        "name": "REST API: News",
        "description": "REST-ресурсы новостей портала без учётных данных контроллера.",
    },
    {
        "name": "REST API: Polls",
        "description": "REST-ресурсы опросов и их статистики без учётных данных контроллера.",
    },
    {
        "name": "REST API: Web claims",
        "description": (
            "REST-ресурсы обращений пользователей: список, создание, картинки, "
            "оценки и справочник типов."
        ),
    },
    {
        "name": "REST API: Road events",
        "description": "REST-ресурсы дорожных событий и их типов.",
    },
    {
        "name": "REST API: Authorization",
        "description": ("REST-ресурсы авторизации: вход и выход без конверта команды."),
    },
    {
        "name": "Health",
        "description": "Проверка работоспособности сервиса.",
    },
]


def create_application() -> FastAPI:
    """Создать и настроить приложение FastAPI."""

    application = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description=settings.DESCRIPTION,
        debug=settings.DEBUG,
        openapi_tags=OPENAPI_TAGS,
    )

    # Команды протокола доступны как по исходным путям, так и под
    # версионированным префиксом; первые сохраняют совместимость с
    # существующими клиентами.
    application.include_router(command_router)
    application.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @application.get(
        "/health",
        tags=["Health"],
        summary="Проверить доступность сервиса",
        response_model=dict[str, str],
    )
    async def health_check() -> dict[str, str]:
        """Вернуть статический статус работоспособности."""

        return {"status": "ok"}

    return application


app = create_application()
