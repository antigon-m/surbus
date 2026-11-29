"""Фоновое обновление прогнозов прибытия с транспортного портала.

Прогнозы портала описывают только текущий момент, поэтому, в отличие от
истории GPS, их нужно регулярно перезапрашивать, а не накапливать. Коллектор
обновляет ``station_forecasts`` (и ``vehicle_forecasts`` для транспорта,
который сейчас на линии) с собственным интервалом, независимым от частого
опроса анимации.

Запускается фоновой задачей при старте приложения, если включена настройка
``SURBUS_COLLECTOR__FORECAST_ENABLED``. Ту же синхронизацию можно выполнить
один раз из CLI: ``python -m app.cli sync-portal --what forecasts``.
"""

import asyncio
import logging

import httpx

from app.core.config import CollectorSettings, PortalSettings
from app.db.session import async_session_factory
from app.services.forecast_sync import ForecastStats, sync_forecasts
from app.services.portal import PortalClient, PortalError, describe_error

logger = logging.getLogger(__name__)


class ForecastCollector:
    """Периодическое обновление прогнозов прибытия."""

    def __init__(self, portal: PortalSettings, collector: CollectorSettings) -> None:
        self._portal = portal
        self._settings = collector

    async def poll_once(self) -> ForecastStats | None:
        """Выполнить один такт обновления прогнозов.

        Ошибки портала и сети перехватываются: фоновое обновление не должно
        останавливаться из-за одного неудачного запроса. ``None`` возвращается,
        если такт завершился ошибкой целиком.
        """

        try:
            async with (
                self._client() as client,
                async_session_factory() as session,
            ):
                stats = await sync_forecasts(
                    session,
                    client,
                    concurrency=self._settings.forecast_concurrency,
                    vehicles=True,
                )
        except PortalError as exc:
            logger.warning("Портал отклонил запрос прогнозов: %s", exc)
            return None
        except httpx.HTTPError as exc:
            logger.warning("Ошибка сети при обновлении прогнозов: %s", describe_error(exc))
            return None
        except Exception:
            logger.exception("Неожиданная ошибка при обновлении прогнозов")
            return None

        logger.info("Прогнозы: %s", "; ".join(stats.lines()) or "нет данных")
        return stats

    async def run(self) -> None:
        """Крутить обновление до отмены задачи."""

        while True:
            _ = await self.poll_once()
            await asyncio.sleep(self._settings.forecast_interval_s)

    def _client(self) -> PortalClient:
        return PortalClient(
            url=self._portal.base_url,
            token=self._portal.t,
            ct=self._portal.ct,
            reg=self._portal.reg,
            timeout_s=self._portal.timeout_s,
            connect_timeout_s=self._portal.connect_timeout_s,
        )
