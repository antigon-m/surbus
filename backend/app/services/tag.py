"""Бизнес-логика команды ``getTags.php``."""

from dataclasses import dataclass

from app.repositories.tag import TagRepository
from app.schemas.tag import TagEntity, TagsData


@dataclass(slots=True)
class TagService:
    """Загружает тэги из репозитория."""

    _repository: TagRepository

    async def load(self, data: TagsData) -> list[TagEntity]:
        """Вернуть тэги с учётом типа сущности."""

        tags = await self._repository.fetch(for_entity_type_id=data.for_entity_type_id)
        return [TagEntity.model_validate(tag) for tag in tags]
