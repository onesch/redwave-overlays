import pytest

from backend.components.session import SessionComponent


def test_current_session_returns_the_session_by_current_session_num():
    session_info = {
        "CurrentSessionNum": 1,
        "Sessions": [{"SessionType": "Practice"}, {"SessionType": "Race"}],
    }

    assert SessionComponent.current_session(session_info) == {"SessionType": "Race"}


@pytest.mark.parametrize(
    "session,lap_time,expected",
    [
        ({"SessionLaps": 10, "SessionType": "Race"}, 80.0, 800.0),
        ({"SessionLaps": "unlimited", "SessionType": "Race"}, 80.0, None),
        ({"SessionLaps": 10, "SessionType": "Practice"}, 80.0, None),
        ({"SessionLaps": 10, "SessionType": "Race"}, None, None),
    ],
)
def test_race_time_by_laps(session, lap_time, expected):
    assert SessionComponent.race_time_by_laps(session, lap_time) == expected


def test_total_time_is_estimated_for_a_race_limited_by_laps():
    session = {"SessionType": "Race", "SessionLaps": 10}

    assert SessionComponent.total_time(session, 80.0, 3600.0) == (800.0, True)


@pytest.mark.parametrize(
    "session",
    [
        {"SessionType": "Race", "SessionLaps": "unlimited"},
        {"SessionType": "Practice", "SessionLaps": 10},
    ],
)
def test_total_time_falls_back_to_session_time_total(session):
    assert SessionComponent.total_time(session, 80.0, 3600.0) == (3600.0, False)


@pytest.mark.parametrize(
    "session,lap_time,session_time_total,expected",
    [
        # Limited by laps: the laps as they are.
        ({"SessionType": "Race", "SessionLaps": 10}, 80.0, 1200.0, (10, False)),
        # Limited by time: 1200 s / 80 s.
        ({"SessionType": "Race", "SessionLaps": "unlimited"}, 80.0, 1200.0, (15.0, True)),
        # No lap time to estimate from.
        ({"SessionType": "Race", "SessionLaps": "unlimited"}, None, 1200.0, (None, False)),
    ],
)
def test_total_laps(session, lap_time, session_time_total, expected):
    assert SessionComponent.total_laps(session, lap_time, session_time_total) == expected


@pytest.mark.parametrize(
    "laps,approximate,expected",
    [
        (10, False, "10"),
        (15.0, True, "~15.0"),
        (15.04, True, "~15.0"),
        (None, False, None),
        (None, True, None),
    ],
)
def test_format_laps(laps, approximate, expected):
    assert SessionComponent.format_laps(laps, approximate) == expected


@pytest.mark.parametrize(
    "seconds,show_seconds,expected",
    [
        # Under a minute the current time ends with "s".
        (0, True, "00:00s"),
        (1, True, "00:01s"),
        (59, True, "00:59s"),
        (60, True, "01:00m"),
        (65, True, "01:05m"),
        (3600, True, "01:00:00h"),
        (3665, True, "01:01:05h"),
        (600, False, "00:10m"),
        (3665, False, "01:01h"),
    ],
)
def test_format_session_time(seconds, show_seconds, expected):
    assert SessionComponent.format_session_time(seconds, show_seconds) == expected


def test_format_session_time_marks_an_estimate():
    assert (
        SessionComponent.format_session_time(800, show_seconds=False, approximate=True)
        == "~00:13m"
    )


# --- is_changed ---


def test_is_changed_is_true_for_the_first_session():
    assert SessionComponent().is_changed(0, 2, 4204.5) is True


def test_is_changed_is_false_for_the_same_session():
    session = SessionComponent()
    session.is_changed(0, 2, 4204.5)

    assert session.is_changed(0, 2, 4205.5) is False


@pytest.mark.parametrize(
    "session_id,session_num",
    [
        (0, 3),    # the next session: practice -> qualify
        (0, 1),    # a previous session: race -> qualify
        (7, 2),    # another event
    ],
)
def test_is_changed_is_true_for_another_session(session_id, session_num):
    session = SessionComponent()
    session.is_changed(0, 2, 4204.5)

    assert session.is_changed(session_id, session_num, 4205.5) is True


def test_is_changed_is_true_when_the_session_restarts():
    session = SessionComponent()
    session.is_changed(0, 2, 4217.9)

    assert session.is_changed(0, 2, 0.1) is True
    # The restarted session goes on.
    assert session.is_changed(0, 2, 1.2) is False


def test_is_changed_compares_the_time_of_the_new_session_only():
    session = SessionComponent()
    session.is_changed(0, 2, 18.2)
    session.is_changed(0, 1, 0.1)    # race -> qualify

    assert session.is_changed(0, 1, 1.2) is False
