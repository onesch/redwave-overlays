import pytest

from backend.components.lap_time import LapTimeComponent
from car_factory import make_car, make_cars


@pytest.mark.parametrize(
    "lap_time,expected",
    [
        (80.0, True),
        (1, True),
        (0, False),
        (-1, False),
    ],
)
def test_is_valid_lap_time(lap_time, expected):
    assert LapTimeComponent.is_valid_lap_time(lap_time) is expected


def test_fastest_lap_ignores_invalid_values():
    VALUES = [0, 81.2, 79]
    assert LapTimeComponent.fastest_lap(VALUES) == pytest.approx(79.0)


def test_fastest_lap_returns_none_without_valid_values():
    VALUES = [0, -1]
    assert LapTimeComponent.fastest_lap(VALUES) is None


def test_class_fastest_lap_takes_best_laps_of_the_class():
    best_lap_times = [82.0, 79.5, 90.0, 0]
    cars = make_cars(
        make_car(0, class_id=1),
        make_car(1, class_id=1),
        make_car(2, class_id=2),
        make_car(3, class_id=2),
    )

    assert LapTimeComponent.class_fastest_lap(best_lap_times, cars, 1) == pytest.approx(79.5)
    assert LapTimeComponent.class_fastest_lap(best_lap_times, cars, 2) == pytest.approx(90.0)
    assert LapTimeComponent.class_fastest_lap(best_lap_times, cars, 3) is None


@pytest.mark.parametrize(
    "best_lap,est_lap_time,expected",
    [
        (79.5, 82.0, 79.5),
        # No completed lap yet: the reference lap of the car model.
        (0, 83.0, 83.0),
        (-1, 0, None),
    ],
)
def test_reference_lap_time_returns_best_or_reference_lap(
    best_lap, est_lap_time, expected
):
    assert LapTimeComponent.reference_lap_time(best_lap, est_lap_time) == expected
