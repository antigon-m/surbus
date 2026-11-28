"""Точка входа приложения FastAPI."""

from fastapi import FastAPI

from app.api.v1.router import api_router, command_router
from app.core.config import settings

OPENAPI_TAGS = [
    {
        "name": "System windows",
        "description": "Команды получения системных окон (пунктов меню).",
    },
    {
        "name": "Address",
        "description": "Команды определения адреса по координатам.",
    },
    {
        "name": "Transport portal",
        "description": (
            "Команды контроллера транспортного портала: прогнозы прибытия и расписания остановок."
        ),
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
