import pytest
from irsdk import CarLeftRight

from backend.components.proximity import (
    DANGER_M,
    MAX_SHOW_DIST,
    WARNING_M,
    ProximityComponent,
)


# --- is_nearby ---


@pytest.mark.parametrize(
    "dist,expected",
    [
        (0.0, True),
        (5.0, True),
        (MAX_SHOW_DIST, True),
        (MAX_SHOW_DIST + 0.1, False),
        (-1.0, False),
        (None, False),
    ],
)
def test_is_nearby(dist, expected):
    assert ProximityComponent.is_nearby(dist) is expected


# --- severity ---


@pytest.mark.parametrize(
    "dist,expected",
    [
        (0.0, "danger"),
        (DANGER_M, "danger"),
        (5.0, "warning"),
        (WARNING_M, "warning"),
        (10.0, "clear"),
        (MAX_SHOW_DIST, "clear"),
    ],
)
def test_severity(dist, expected):
    assert ProximityComponent.severity(dist) == expected


@pytest.mark.parametrize("dist", [MAX_SHOW_DIST + 0.1, -1.0, None])
def test_severity_is_none_when_the_car_is_not_nearby(dist):
    assert ProximityComponent.severity(dist) is None


# --- is_car_left, is_car_right ---


@pytest.mark.parametrize(
    "car_left_right,left,right",
    [
        (CarLeftRight.off, False, False),
        (CarLeftRight.clear, False, False),
        (CarLeftRight.car_left, True, False),
        (CarLeftRight.car_right, False, True),
        (CarLeftRight.car_left_right, True, True),
        (CarLeftRight.two_cars_left, True, False),
        (CarLeftRight.two_cars_right, False, True),
    ],
)
def test_cars_on_the_sides(car_left_right, left, right):
    assert ProximityComponent.is_car_left(car_left_right) is left
    assert ProximityComponent.is_car_right(car_left_right) is right
