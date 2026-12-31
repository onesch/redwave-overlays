import pytest

from backend.components.lap_time import LapTimeComponent
from car_factory import make_car, make_cars


# --- is_valid_lap_time ---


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
    is_valid = LapTimeComponent.is_valid_lap_time(lap_time)

    assert is_valid is expected


# --- fastest_lap ---


def test_fastest_lap_ignores_unknown_laps():
    lap_times = [-1, 81.2, 79.0]

    fastest_lap = LapTimeComponent.fastest_lap(lap_times)

    assert fastest_lap == 79.0


def test_fastest_lap_is_none_if_all_laps_are_unknown():
    lap_times = [-1, -1]

    fastest_lap = LapTimeComponent.fastest_lap(lap_times)

    assert fastest_lap is None


# --- class_fastest_lap ---


@pytest.mark.parametrize(
    "class_id,expected",
    [
        (1, 79.5),
        (2, 90.0),
        (3, None),    # no such class
    ],
)
def test_class_fastest_lap_takes_the_best_laps_of_the_class(class_id, expected):
    best_lap_times = [82.0, 79.5, 90.0, -1]
    cars = make_cars(
        make_car(0, class_id=1),
        make_car(1, class_id=1),
        make_car(2, class_id=2),
        make_car(3, class_id=2),
    )

    fastest_lap = LapTimeComponent.class_fastest_lap(best_lap_times, cars, class_id)

    assert fastest_lap == expected


# --- pace_lap_time ---


def test_pace_lap_time_is_the_best_lap():
    lap_time = LapTimeComponent.pace_lap_time(best_lap=79.5, est_lap_time=82.0)

    assert lap_time == 79.5


def test_pace_lap_time_is_the_reference_lap_without_a_best_lap():
    lap_time = LapTimeComponent.pace_lap_time(best_lap=-1, est_lap_time=83.0)

    assert lap_time == 83.0


# --- update_best_laps, clear ---


def test_update_best_laps_returns_the_known_best_laps():
    lap_times = LapTimeComponent()

    best_laps = lap_times.update_best_laps([79.5, -1])

    assert best_laps == [79.5, -1]


def test_update_best_laps_keeps_the_best_lap_of_a_car_that_left():
    lap_times = LapTimeComponent()
    lap_times.update_best_laps([79.5, 82.0])

    # Car 0 is not in the session world: iRacing sends -1.
    best_laps = lap_times.update_best_laps([-1, 82.0])

    assert best_laps == [79.5, 82.0]


def test_update_best_laps_takes_a_new_best_lap():
    lap_times = LapTimeComponent()
    lap_times.update_best_laps([79.5])

    best_laps = lap_times.update_best_laps([79.0])

    assert best_laps == [79.0]


def test_clear_forgets_the_best_laps():
    lap_times = LapTimeComponent()
    lap_times.update_best_laps([79.5])
    lap_times.clear()

    best_laps = lap_times.update_best_laps([-1])

    assert best_laps == [-1]
