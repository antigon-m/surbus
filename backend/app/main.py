"""Точка входа приложения FastAPI."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router, command_router
from app.core.config import settings
from app.services.forecast_collector import ForecastCollector
from app.services.reference_schedule import (
    ReferenceScheduleConflict,
    ReferenceScheduleNotFound,
    ReferenceScheduleValidation,
)
from app.services.vehicle_collector import VehicleCollector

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
            "REST-ресурсы транспортного портала: прогнозы, расписания (включая полное "
            "расписание остановки), маршруты, анимация движения и история GPS-наблюдений "
            "без учётных данных контроллера."
        ),
    },
    {
        "name": "REST API: Reference data",
        "description": (
            "REST-ресурсы справочников: регионы, остановки и тэги без учётных данных контроллера."
        ),
    },
    {
        "name": "REST API: Reference schedules",
        "description": (
            "REST-ресурсы редактирования эталонных расписаний: сезоны, варианты "
            "рейсов, остановки и импорт xlsx без учётных данных контроллера."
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
        "name": "REST API: Analytics",
        "description": (
            "REST-ресурсы статистики движения: отчёт пунктуальности за месяц по "
            "истории GPS-наблюдений и детализация прибытий по ячейке матрицы."
        ),
    },
    {
        "name": "Health",
        "description": "Проверка работоспособности сервиса.",
    },
]


@asynccontextmanager
async def lifespan(_application: FastAPI) -> AsyncIterator[None]:
    """Запускать и останавливать фоновые задачи сбора данных."""

    tasks: list[asyncio.Task[None]] = []
    if settings.COLLECTOR.enabled:
        collector = VehicleCollector(settings.PORTAL, settings.COLLECTOR)
        tasks.append(asyncio.create_task(collector.run(), name="vehicle-collector"))
    if settings.COLLECTOR.forecast_enabled:
        forecasts = ForecastCollector(settings.PORTAL, settings.COLLECTOR)
        tasks.append(asyncio.create_task(forecasts.run(), name="forecast-collector"))

    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task


async def _reference_schedule_not_found(
    _request: Request,
    exc: Exception,
) -> JSONResponse:
    """Преобразовать отсутствие записи расписания в HTTP 404."""

    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
    )


async def _reference_schedule_conflict(
    _request: Request,
    exc: Exception,
) -> JSONResponse:
    """Преобразовать конфликт расписания в HTTP 409."""

    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
    )


async def _reference_schedule_validation(
    _request: Request,
    exc: Exception,
) -> JSONResponse:
    """Преобразовать ошибку данных расписания в HTTP 422."""

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": str(exc)},
    )


def create_application() -> FastAPI:
    """Создать и настроить приложение FastAPI."""

    application = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description=settings.DESCRIPTION,
        debug=settings.DEBUG,
        openapi_tags=OPENAPI_TAGS,
        lifespan=lifespan,
    )
    application.add_exception_handler(
        ReferenceScheduleNotFound,
        _reference_schedule_not_found,
    )
    application.add_exception_handler(
        ReferenceScheduleConflict,
        _reference_schedule_conflict,
    )
    application.add_exception_handler(
        ReferenceScheduleValidation,
        _reference_schedule_validation,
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
