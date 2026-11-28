"""Юнит-тесты геопространственных утилит."""

import pytest

from app.core.geo import bounding_box, haversine_distance_m

pytestmark = pytest.mark.anyio


def test_haversine_is_zero_for_same_point() -> None:
    assert haversine_distance_m(61.0, 69.0, 61.0, 69.0) == pytest.approx(0.0)


def test_haversine_one_degree_of_latitude() -> None:
    distance = haversine_distance_m(0.0, 0.0, 1.0, 0.0)
    assert distance == pytest.approx(111_194.9, rel=1e-4)


def test_bounding_box_contains_the_origin() -> None:
    box = bounding_box(61.00417, 69.00194, 500.0)

    assert box.lat_min < 61.00417 < box.lat_max
    assert len(box.longitude_ranges) == 1
    lng_min, lng_max = box.longitude_ranges[0]
    assert lng_min < 69.00194 < lng_max


def test_bounding_box_splits_at_antimeridian() -> None:
    box = bounding_box(0.0, 179.999, 50_000.0)

    assert len(box.longitude_ranges) == 2
    assert box.longitude_ranges[0][1] == pytest.approx(180.0)
    assert box.longitude_ranges[1][0] == pytest.approx(-180.0)
