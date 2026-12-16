import pytest

from backend.components.driver import DriverComponent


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
