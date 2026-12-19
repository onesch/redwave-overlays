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
    VALUES = [-1, 81.2, 79]
    assert LapTimeComponent.fastest_lap(VALUES) == pytest.approx(79.0)


def test_fastest_lap_returns_none_without_valid_values():
    VALUES = [-1, -1]
    assert LapTimeComponent.fastest_lap(VALUES) is None


def test_class_fastest_lap_takes_best_laps_of_the_class():
    best_lap_times = [82.0, 79.5, 90.0, -1]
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
        (-1, 83.0, 83.0),
    ],
)
def test_reference_lap_time_returns_best_or_reference_lap(
    best_lap, est_lap_time, expected
):
    assert LapTimeComponent.reference_lap_time(best_lap, est_lap_time) == expected


def test_update_best_laps_returns_the_known_best_laps():
    lap_times = LapTimeComponent()

    assert lap_times.update_best_laps([79.5, -1]) == [79.5, -1]


def test_update_best_laps_keeps_the_best_lap_of_a_car_that_left():
    lap_times = LapTimeComponent()
    lap_times.update_best_laps([79.5, 82.0])

    # Car 0 is not in the session world: iRacing sends -1.
    assert lap_times.update_best_laps([-1, 82.0]) == [79.5, 82.0]


def test_update_best_laps_takes_a_new_best_lap():
    lap_times = LapTimeComponent()
    lap_times.update_best_laps([79.5])

    assert lap_times.update_best_laps([79.0]) == [79.0]


def test_clear_forgets_the_best_laps():
    lap_times = LapTimeComponent()
    lap_times.update_best_laps([79.5])
    # session changed.
    lap_times.clear()

    assert lap_times.update_best_laps([-1]) == [-1]
