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
    first_name = DriverComponent.first_name(user_name)

    assert first_name == expected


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
    is_transmitting = DriverComponent.is_radio_transmitting(
        car_idx, radio_transmit_car_idx
    )

    assert is_transmitting is expected
