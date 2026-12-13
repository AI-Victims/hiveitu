"""Haversine mesafesi ve yarıçap kararı (ADR-0010 §3.1, Consequences: saf fonksiyon)."""

import math

import pytest

from app.modules.badges.distance import distance_m, rounded_distance_m, within_radius

EARTH_RADIUS_M = 6_371_000


def test_same_point_is_zero() -> None:
    assert distance_m(41.103665, 29.021151, 41.103665, 29.021151) == 0


def test_one_degree_along_the_equator() -> None:
    assert distance_m(0, 0, 0, 1) == pytest.approx(EARTH_RADIUS_M * math.pi / 180, abs=0.01)


def test_one_degree_along_a_meridian() -> None:
    assert distance_m(41, 29, 42, 29) == pytest.approx(EARTH_RADIUS_M * math.pi / 180, abs=0.01)


def test_longitude_shrinks_with_latitude() -> None:
    """60° enleminde bir derece boylam, ekvatordakinin yarısıdır."""
    assert distance_m(60, 10, 60, 11) == pytest.approx(EARTH_RADIUS_M * math.pi / 180 / 2, rel=1e-3)


def test_is_symmetric() -> None:
    there = distance_m(41.103665, 29.021151, 41.101483, 29.023341)
    back = distance_m(41.101483, 29.023341, 41.103665, 29.021151)
    assert there == pytest.approx(back)


def test_known_campus_pair() -> None:
    """İki Ayazağa noktası arası yaklaşık 300 m (Δφ ≈ 242.6 m, Δλ ≈ 183.7 m)."""
    assert distance_m(41.103665, 29.021151, 41.101483, 29.023341) == pytest.approx(304.3, abs=1)


def test_antipodes() -> None:
    assert distance_m(0, 0, 0, 180) == pytest.approx(EARTH_RADIUS_M * math.pi, abs=0.01)


@pytest.mark.parametrize(
    ("distance", "radius", "inside"),
    [(0, 50, True), (49.9, 50, True), (50, 50, True), (50.01, 50, False), (500, 50, False)],
)
def test_radius_boundary_is_inclusive(distance: float, radius: int, inside: bool) -> None:
    assert within_radius(distance, radius) is inside


@pytest.mark.parametrize(
    ("distance", "shown"),
    [(50.01, 60), (54.9, 60), (55, 60), (60, 60), (60.5, 70), (1231, 1240), (1240, 1240)],
)
def test_distance_is_rounded_up_to_ten_metres(distance: float, shown: int) -> None:
    """Yukarı yuvarlanır: reddedilen check-in'de gösterilen mesafe yarıçaptan küçük olmaz."""
    assert rounded_distance_m(distance) == shown


@pytest.mark.parametrize("radius", [40, 45, 60, 120])
def test_shown_distance_of_a_refused_check_in_exceeds_the_radius(radius: int) -> None:
    for extra in (0.001, 0.5, 4.9, 5, 9.99):
        distance = radius + extra
        assert not within_radius(distance, radius)
        assert rounded_distance_m(distance) > radius
