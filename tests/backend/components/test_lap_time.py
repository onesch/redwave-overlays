import pytest

from backend.components.lap_time import LapTimeComponent


@pytest.mark.parametrize(
    "lap_time,expected",
    [
        (80.0, True),
        (1, True),
        (0, False),
        (-1, False),
        (None, False),
        ("80", False),
    ],
)
def test_is_valid_lap_time(lap_time, expected):
    assert LapTimeComponent.is_valid_lap_time(lap_time) is expected


def test_fastest_lap_ignores_invalid_values():
    VALUES = [0, None, 81.2, "80", 79]
    assert LapTimeComponent.fastest_lap(VALUES) == pytest.approx(79.0)


def test_fastest_lap_returns_none_without_valid_values():
    VALUES = [0, None, "80", -1]
    assert LapTimeComponent.fastest_lap(VALUES) is None


def test_class_fastest_lap_takes_best_laps_of_the_class():
    best_lap_times = [82.0, 79.5, 90.0, 0]
    drivers = [
        {"CarClassID": 1},
        {"CarClassID": 1},
        {"CarClassID": 2},
        {"CarClassID": 2},
    ]

    assert LapTimeComponent.class_fastest_lap(best_lap_times, drivers, 1) == pytest.approx(79.5)
    assert LapTimeComponent.class_fastest_lap(best_lap_times, drivers, 2) == pytest.approx(90.0)
    assert LapTimeComponent.class_fastest_lap(best_lap_times, drivers, 3) is None


def test_class_fastest_lap_skips_cars_without_a_best_lap_value():
    drivers = [{"CarClassID": 1}, {"CarClassID": 1}]

    assert LapTimeComponent.class_fastest_lap([81.0], drivers, 1) == pytest.approx(81.0)


@pytest.mark.parametrize(
    "best_lap,est_lap_time,expected",
    [
        (79.5, 82.0, 79.5),
        # No completed lap yet: the reference lap of the car model.
        (0, 83.0, 83.0),
        (None, 83.0, 83.0),
        (None, "invalid", None),
        (-1, 0, None),
    ],
)
def test_reference_lap_time_returns_best_or_reference_lap(
    best_lap, est_lap_time, expected
):
    assert LapTimeComponent.reference_lap_time(best_lap, est_lap_time) == expected
