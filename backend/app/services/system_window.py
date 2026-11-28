"""Бизнес-логика команды ``loadSystemWindows``."""

from dataclasses import dataclass

from app.repositories.system_window import SystemWindowRepository
from app.schemas.system_window import (
    LoadSystemWindowsData,
    LoadSystemWindowsResult,
    SystemWindowEntity,
)


@dataclass(slots=True)
class SystemWindowService:
    """Загружает список системных окон из репозитория."""

    _repository: SystemWindowRepository

    async def load(self, data: LoadSystemWindowsData) -> LoadSystemWindowsResult:
        windows, total_count = await self._repository.fetch(
            filters=data.filter,
            sort=data.sort,
            skip=data.skip,
            take=data.take,
            require_total_count=data.require_total_count,
        )
        return LoadSystemWindowsResult(
            entities=[SystemWindowEntity.model_validate(window) for window in windows],
            total_count=total_count,
        )
