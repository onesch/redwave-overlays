import pytest

from backend.components.player import PlayerComponent


@pytest.mark.parametrize(
    "is_on_track,expected",
    [
        (True, "track"),     # in the car, also in the pit stall
        (False, "garage"),
    ],
)
def test_location(is_on_track, expected):
    location = PlayerComponent.location(is_on_track)

    assert location == expected
