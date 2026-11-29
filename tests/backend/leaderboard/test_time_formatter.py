import pytest
from backend.services.leaderboard.service import TimeFormatter


@pytest.mark.parametrize(
    "secs,expected",
    [
        (None, "--:--"),
        (-5, "--:--"),
        (0, "00:00m"),
        (3600, "01:00:00h"),
        (3665, "01:01:05h"),
        (65, "01:05m"),
    ],
)
def test_format_session_time(secs, expected):
    assert (
        TimeFormatter.format_session_time(secs, show_seconds=True) == expected
    )
