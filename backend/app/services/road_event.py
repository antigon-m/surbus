"""Бизнес-логика команд дорожных событий."""

from dataclasses import dataclass

from app.db.models.road_event import RoadEvent
from app.repositories.road_event import RoadEventRepository
from app.schemas.road_event import (
    RoadEventData,
    RoadEventEntity,
    RoadEventsData,
    RoadEventStatusEntity,
    RoadEventTypeEntity,
    RoadEventTypesData,
)


@dataclass(slots=True)
class RoadEventService:
    """Создаёт дорожные события и отдаёт их список."""

    _repository: RoadEventRepository

    async def create(self, data: RoadEventData) -> int:
        """Создать дорожное событие и вернуть его идентификатор."""

        event = RoadEvent(
            title=data.title,
            type_id=data.type_id,
            lat=data.lat,
            lng=data.lng,
            web_user_id=data.web_user_id,
        )
        self._repository.add(event)
        await self._repository.flush()
        event_id = event.id
        await self._repository.commit()
        return event_id

    async def get(self, event_id: int) -> RoadEventEntity | None:
        """Вернуть дорожное событие по идентификатору."""

        event = await self._repository.get(event_id)
        return None if event is None else self._to_entity(event)

    async def load(self, data: RoadEventsData) -> list[RoadEventEntity]:
        """Вернуть дорожные события вместе с типами и статусами."""

        events = await self._repository.fetch()
        return [self._to_entity(event) for event in events]

    async def load_types(self, data: RoadEventTypesData) -> list[RoadEventTypeEntity]:
        """Вернуть справочник типов дорожных событий."""

        types = await self._repository.fetch_types()
        return [RoadEventTypeEntity.model_validate(item) for item in types]

    @staticmethod
    def _to_entity(event: RoadEvent) -> RoadEventEntity:
        return RoadEventEntity(
            id=event.id,
            title=event.title,
            creation_time_utc=event.created_at,
            lat=event.lat,
            lng=event.lng,
            type=(
                RoadEventTypeEntity.model_validate(event.type) if event.type is not None else None
            ),
            status=(
                RoadEventStatusEntity.model_validate(event.status)
                if event.status is not None
                else None
            ),
        )
