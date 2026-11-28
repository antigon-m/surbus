"""Геопространственные утилиты для обратного геокодирования.

Функции не зависят от фреймворка и являются чистыми, поэтому их можно
покрывать юнит-тестами и переиспользовать в сервисном и репозиторном слоях.
"""

import math
from dataclasses import dataclass

EARTH_RADIUS_M = 6_371_008.8


@dataclass(frozen=True, slots=True)
class BoundingBox:
    """Прямоугольник широты/долготы, при необходимости разбитый на антимеридиане."""

    lat_min: float
    lat_max: float
    longitude_ranges: tuple[tuple[float, float], ...]


def haversine_distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Вернуть расстояние по большой окружности между двумя точками в метрах."""

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = lat2_rad - lat1_rad
    delta_lng = math.radians(lng2 - lng1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    )
    # ``min`` защищает от ошибок округления, когда значение чуть превышает 1.
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def bounding_box(lat: float, lng: float, radius_m: float) -> BoundingBox:
    """Построить ограничивающий прямоугольник вокруг ``lat``/``lng``.

    Прямоугольник намеренно чуть больше заданного радиуса: точное расстояние
    проверяется позже с помощью :func:`haversine_distance_m`. Диапазоны
    долготы разбиваются, если прямоугольник пересекает антимеридиан.
    """

    lat_delta = math.degrees(radius_m / EARTH_RADIUS_M)
    lat_min = max(-90.0, lat - lat_delta)
    lat_max = min(90.0, lat + lat_delta)

    # Вблизи полюсов малый радиус может охватывать все долготы; чтобы
    # избежать деления на ноль, косинус ограничивается снизу.
    cos_lat = max(math.cos(math.radians(lat)), 1e-6)
    lng_delta = math.degrees(radius_m / (EARTH_RADIUS_M * cos_lat))

    longitude_ranges: tuple[tuple[float, float], ...]
    if lng_delta >= 180.0:
        longitude_ranges = ((-180.0, 180.0),)
    else:
        lng_min = lng - lng_delta
        lng_max = lng + lng_delta
        if lng_min < -180.0:
            longitude_ranges = ((lng_min + 360.0, 180.0), (-180.0, lng_max))
        elif lng_max > 180.0:
            longitude_ranges = ((lng_min, 180.0), (-180.0, lng_max - 360.0))
        else:
            longitude_ranges = ((lng_min, lng_max),)

    return BoundingBox(
        lat_min=lat_min,
        lat_max=lat_max,
        longitude_ranges=longitude_ranges,
    )
