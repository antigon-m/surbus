"""Бизнес-логика команд ``getNews.php`` и ``getNewsById.php``."""

from dataclasses import dataclass

from app.repositories.news import NewsRepository
from app.schemas.news import NewsByIdData, NewsData, NewsEntity


@dataclass(slots=True)
class NewsService:
    """Загружает новости из репозитория."""

    _repository: NewsRepository

    async def load(self, data: NewsData) -> list[NewsEntity]:
        """Вернуть страницу новостей."""

        news = await self._repository.fetch(
            q=data.q,
            created_on=data.date,
            skip=data.skip,
            take=data.take,
        )
        return [NewsEntity.model_validate(item) for item in news]

    async def get(self, data: NewsByIdData) -> NewsEntity | None:
        """Вернуть новость по идентификатору."""

        news = await self._repository.get(data.nid)
        if news is None:
            return None
        return NewsEntity.model_validate(news)
