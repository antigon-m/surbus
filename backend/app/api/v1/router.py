"""Версионированный роутер API.

``command_router`` повторяет пути протокола без изменений
(``/loadSystemWindows``, ``/getAddressByPosition``, ``/getVehicleForecasts.php``).
Те же маршруты доступны под ``settings.API_V1_PREFIX`` для клиентов,
предпочитающих версионированные URL.

``rest_router`` содержит REST-ресурсы (``GET /system-windows``,
``GET /addresses/nearest``, ``GET /vehicle-forecasts``). Они доступны только
под ``settings.API_V1_PREFIX`` и не требуют передачи учётных данных
контроллера — те берутся из настроек сервера. Исключение — REST-эндпоинты
авторизации (``POST /auth/login``, ``POST /auth/logout``): они вынесены в тот
же префикс, но работают с телом REST-запроса, а не с конвертом команды.

В Swagger UI протокольные команды и REST-ресурсы разделены на разные
категории (теги ``Protocol: …`` и ``REST API: …``).
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    address,
    analytics,
    auth,
    news,
    poll,
    reference_data,
    reference_schedule,
    road_event,
    system_windows,
    transport_portal,
    vehicle_animation,
    vehicle_info,
    vehicle_position,
    web_claim,
)

command_router = APIRouter()
command_router.include_router(system_windows.router)
command_router.include_router(address.router)
command_router.include_router(transport_portal.router)
command_router.include_router(vehicle_animation.router)
command_router.include_router(vehicle_info.router)
command_router.include_router(reference_data.router)
command_router.include_router(news.router)
command_router.include_router(poll.router)
command_router.include_router(web_claim.router)
command_router.include_router(road_event.router)
command_router.include_router(auth.router)

rest_router = APIRouter()
rest_router.include_router(system_windows.rest_router)
rest_router.include_router(address.rest_router)
rest_router.include_router(transport_portal.rest_router)
rest_router.include_router(vehicle_animation.rest_router)
rest_router.include_router(vehicle_info.rest_router)
rest_router.include_router(vehicle_position.rest_router)
rest_router.include_router(reference_data.rest_router)
rest_router.include_router(reference_schedule.rest_router)
rest_router.include_router(news.rest_router)
rest_router.include_router(poll.rest_router)
rest_router.include_router(web_claim.rest_router)
rest_router.include_router(road_event.rest_router)
rest_router.include_router(auth.rest_router)
rest_router.include_router(analytics.rest_router)

api_router = APIRouter()
api_router.include_router(command_router)
api_router.include_router(rest_router)
