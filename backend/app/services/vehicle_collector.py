"""Фоновый сбор GPS-наблюдений транспорта с транспортного портала.

Коллектор периодически опрашивает портал командой
``getVehiclesAnimation.php`` и наполняет БД двумя наборами данных:

* ``vehicle_animations`` — актуальное состояние транспорта, которое отдаёт
  REST-эндпоинт ``/api/v1/vehicles-animation`` (его использует фронтенд);
* ``vehicle_positions`` — история GPS-меток для расчёта статистики.

Сбор запускается фоновой задачей при старте приложения, если включена
настройка ``SURBUS_COLLECTOR__ENABLED``. Ту же логику можно выполнить один раз
из CLI: ``python -m app.cli collect --once``.
"""

import asyncio
import logging

import httpx

from app.core.config import CollectorSettings, PortalSettings
from app.db.session import async_session_factory
from app.services.portal import PortalClient, PortalError, describe_error
from app.services.portal_sync import CollectionStats, collect_vehicle_positions

logger = logging.getLogger(__name__)


class VehicleCollector:
    """Периодический опрос портала и сохранение данных о транспорте."""

    def __init__(self, portal: PortalSettings, collector: CollectorSettings) -> None:
        self._portal = portal
        self._settings = collector

    async def poll_once(self) -> CollectionStats | None:
        """Выполнить один такт сбора.

        Ошибки портала и сети перехватываются: фоновый сбор не должен
        останавливаться из-за одного неудачного запроса. Возвращается ``None``,
        если такт завершился ошибкой.
        """

        try:
            async with (
                self._client() as client,
                async_session_factory() as session,
            ):
                stats = await collect_vehicle_positions(
                    session,
                    client,
                    batch_size=self._settings.route_batch,
                    store_history=self._settings.store_history,
                    animation_retention_minutes=self._settings.animation_retention_minutes,
                    positions_retention_days=self._settings.positions_retention_days,
                )
        except PortalError as exc:
            logger.warning("Портал отклонил запрос при сборе GPS: %s", exc)
            return None
        except httpx.HTTPError as exc:
            logger.warning("Ошибка сети при сборе GPS: %s", describe_error(exc))
            return None
        except Exception:
            # Непредвиденная ошибка (например, нарушение ограничения БД) не
            # должна завершать фоновую задачу: логируем и продолжаем сбор.
            logger.exception("Неожиданная ошибка при сборе GPS")
            return None

        logger.info("Сбор GPS: %s", "; ".join(stats.lines()) or "нет данных")
        return stats

    async def run(self) -> None:
        """Крутить сбор до отмены задачи.

        Задача отменяется при остановке приложения; ``asyncio.CancelledError``
        не перехватывается, поэтому завершение происходит сразу.
        """

        while True:
            _ = await self.poll_once()
            await asyncio.sleep(self._settings.interval_s)

    def _client(self) -> PortalClient:
        return PortalClient(
            url=self._portal.base_url,
            token=self._portal.t,
            ct=self._portal.ct,
            reg=self._portal.reg,
            timeout_s=self._portal.timeout_s,
            connect_timeout_s=self._portal.connect_timeout_s,
        )
