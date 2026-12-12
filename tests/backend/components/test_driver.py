import pytest

from backend.components.driver import DriverComponent


# --- race_drivers ---


def test_race_drivers_are_keyed_by_car_index_without_the_pace_car():
    drivers = [
        {"CarIdx": 0, "UserName": "Driver1"},
        # Car index 1 is skipped: the list position is not the car index.
        {"CarIdx": 2, "UserName": "Driver3"},
        {"CarIdx": 64, "UserName": "Pace Car", "CarIsPaceCar": 1},
    ]

    assert DriverComponent.race_drivers(drivers) == {
        0: {"CarIdx": 0, "UserName": "Driver1"},
        2: {"CarIdx": 2, "UserName": "Driver3"},
    }


def test_race_drivers_of_an_empty_session():
    assert DriverComponent.race_drivers([]) == {}


# --- is_pace_car ---


@pytest.mark.parametrize(
    "driver,expected",
    [
        ({"UserName": "PACE CAR"}, True),
        ({"UserName": "pace car"}, True),
        ({"UserName": "Safety Car", "CarIsPaceCar": 1}, True),
        ({"UserName": "Pace Car", "CarIsPaceCar": 0}, True),
        ({"UserName": "Driver1", "CarIsPaceCar": 0}, False),
        ({"UserName": ""}, False),
        ({}, False),
    ],
)
def test_is_pace_car_by_flag_or_name(driver, expected):
    assert DriverComponent.is_pace_car(driver) is expected


# --- first_name ---


@pytest.mark.parametrize(
    "user_name,expected",
    [
        ("Name Lastname", "Name"),
        (" SingleName ", "SingleName"),
        ("", ""),
        ("   ", ""),
    ],
)
def test_first_name(user_name, expected):
    assert DriverComponent.first_name(user_name) == expected


# --- is_radio_transmitting ---


@pytest.mark.parametrize(
    "car_idx,radio_transmit_car_idx,expected",
    [
        (1, 1, True),
        (2, 1, False),
        (1, -1, False),
    ],
    ids=[
        "matching-driver",
        "different-driver",
        "no-transmission",
    ],
)
def test_is_radio_transmitting(car_idx, radio_transmit_car_idx, expected):
    assert (
        DriverComponent.is_radio_transmitting(car_idx, radio_transmit_car_idx)
        is expected
    )
