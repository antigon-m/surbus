"""Бизнес-логика команды ``getAddressByPosition``."""

import math
from dataclasses import dataclass

from app.core.geo import bounding_box, haversine_distance_m
from app.db.models.address_point import AddressPoint
from app.repositories.address_point import AddressPointRepository
from app.schemas.address import Address


@dataclass(slots=True)
class AddressService:
    """Определяет ближайший известный адрес для пары координат."""

    _repository: AddressPointRepository
    search_radius_m: float
    search_limit: int

    async def resolve(self, *, lat: float, lng: float) -> Address:
        """Вернуть ближайший адрес или пустой адрес, если рядом ничего нет.

        Кандидаты отбираются запросом по ограничивающему прямоугольнику, а
        затем ранжируются по точному расстоянию по большой окружности, что
        сохраняет переносимость SQL между SQLite и PostgreSQL.
        """

        box = bounding_box(lat, lng, self.search_radius_m)
        candidates = await self._repository.find_within_box(
            box,
            limit=self.search_limit,
        )

        nearest: AddressPoint | None = None
        nearest_distance = math.inf
        for candidate in candidates:
            distance = haversine_distance_m(lat, lng, candidate.lat, candidate.lng)
            if distance < nearest_distance:
                nearest = candidate
                nearest_distance = distance

        if nearest is None or nearest_distance > self.search_radius_m:
            return Address()
        return self._to_address(nearest)

    @staticmethod
    def _to_address(point: AddressPoint) -> Address:
        return Address(
            house_number=point.house_number,
            road=point.road,
            city_district=point.city_district,
            city=point.city,
            village=point.village,
            state=point.state,
            region=point.region,
            postcode=point.postcode,
            country=point.country,
        )
