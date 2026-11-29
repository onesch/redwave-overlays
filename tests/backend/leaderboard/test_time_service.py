import pytest


@pytest.mark.parametrize(
    "current_session,player_lap_time,expected",
    [
        ({"SessionLaps": "unlimited", "SessionType": "Race"}, 80.0, None),
        ({"SessionLaps": 10, "SessionType": "Practice"}, 80.0, None),
        ({"SessionLaps": 10, "SessionType": "Race"}, None, None),
        ({"SessionLaps": 10, "SessionType": "Race"}, 80.0, 800.0),
    ],
)
def test_calculate_session_time_based_on_laps(
    mock_lap_times,
    current_session,
    player_lap_time,
    expected,
):
    assert (
        mock_lap_times.calculate_session_time_based_on_laps(
            current_session,
            player_lap_time,
        )
        == expected
    )
