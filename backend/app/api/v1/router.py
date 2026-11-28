"""Версионированный роутер API.

``command_router`` повторяет пути протокола без изменений
(``/loadSystemWindows``, ``/getAddressByPosition``, ``/getVehicleForecasts.php``).
Те же маршруты доступны под ``settings.API_V1_PREFIX`` для клиентов,
предпочитающих версионированные URL.

``rest_router`` содержит REST-ресурсы (``GET /system-windows``,
``GET /addresses/nearest``, ``GET /vehicle-forecasts``). Они доступны только
под ``settings.API_V1_PREFIX`` и не требуют передачи учётных данных
контроллера — те берутся из настроек сервера.

В Swagger UI протокольные команды и REST-ресурсы разделены на разные
категории (теги ``Protocol: …`` и ``REST API: …``).
"""

from fastapi import APIRouter

from app.api.v1.endpoints import address, system_windows, transport_portal, web_claim

command_router = APIRouter()
command_router.include_router(system_windows.router)
command_router.include_router(address.router)
command_router.include_router(transport_portal.router)
command_router.include_router(web_claim.router)

rest_router = APIRouter()
rest_router.include_router(system_windows.rest_router)
rest_router.include_router(address.rest_router)
rest_router.include_router(transport_portal.rest_router)
rest_router.include_router(web_claim.rest_router)

api_router = APIRouter()
api_router.include_router(command_router)
api_router.include_router(rest_router)
