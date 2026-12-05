import pytest

from backend.components.driver import DriverComponent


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
