import pytest
from irsdk import SessionState

from backend.components.session import SessionComponent, SessionContext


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


def test_format_session_time_keeps_an_unknown_time():
    assert SessionComponent.format_session_time(None, show_seconds=True) is None


# --- is_changed ---


def test_is_changed_is_true_for_the_first_session():
    assert SessionComponent().is_changed(SessionContext(0, 2, 4204.5)) is True


def test_is_changed_is_false_for_the_same_session():
    session = SessionComponent()
    session.is_changed(SessionContext(0, 2, 4204.5))

    assert session.is_changed(SessionContext(0, 2, 4205.5)) is False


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
    session.is_changed(SessionContext(0, 2, 4204.5))

    assert session.is_changed(SessionContext(session_id, session_num, 4205.5)) is True


def test_is_changed_is_true_when_the_session_restarts():
    session = SessionComponent()
    session.is_changed(SessionContext(0, 2, 4217.9))

    assert session.is_changed(SessionContext(0, 2, 0.1)) is True
    # The restarted session goes on.
    assert session.is_changed(SessionContext(0, 2, 1.2)) is False


def test_is_changed_compares_the_time_of_the_new_session_only():
    session = SessionComponent()
    session.is_changed(SessionContext(0, 2, 18.2))
    session.is_changed(SessionContext(0, 1, 0.1))    # race -> qualify

    assert session.is_changed(SessionContext(0, 1, 1.2)) is False


# --- elapsed_time ---


RACE = {"SessionType": "Race", "SessionLaps": "unlimited"}
RACE_OF_LAPS = {"SessionType": "Race", "SessionLaps": 50}


@pytest.mark.parametrize("session_type", ["Practice", "Lone Qualify"])
def test_elapsed_time_is_the_session_time_outside_a_race(session_type):
    elapsed_time = SessionComponent().elapsed_time(
        False, {"SessionType": session_type}, SessionState.racing, 70.2, 900.0, 829.8
    )

    assert elapsed_time == 70.2


@pytest.mark.parametrize(
    "session_state,session_time,session_time_remain",
    [
        (SessionState.get_in_car, 0.5, 299.6),   # the time to get in the car
        (SessionState.warmup, 14.7, -1.0),
        (SessionState.parade_laps, 90.0, -1.0),
    ],
)
def test_elapsed_time_is_the_session_time_until_the_green_flag(
    session_state, session_time, session_time_remain
):
    elapsed_time = SessionComponent().elapsed_time(
        False, RACE, session_state, session_time, 300.0, session_time_remain
    )

    assert elapsed_time == session_time


def test_elapsed_time_starts_from_zero_at_the_green_flag():
    session = SessionComponent()
    session.elapsed_time(False, RACE, SessionState.parade_laps, 100.6, 300.0, -1.0)

    elapsed_time = session.elapsed_time(
        False, RACE, SessionState.racing, 100.7, 300.0, -1.0
    )

    assert elapsed_time == 0.0


@pytest.mark.parametrize(
    "current_session,session_time_total,session_time_remain",
    [(RACE, 300.0, 190.0), (RACE_OF_LAPS, 86400.0, 86290.0)],
)
def test_elapsed_time_of_a_race_counts_from_the_green_flag(
    current_session, session_time_total, session_time_remain
):
    # A new component: the app was started during the race.
    elapsed_time = SessionComponent().elapsed_time(
        False,
        current_session,
        SessionState.racing,
        210.0,
        session_time_total,
        session_time_remain,
    )

    assert elapsed_time == pytest.approx(110.0)


def test_elapsed_time_goes_on_after_the_time_of_the_race_is_over():
    # The green flag at 100.0.
    session = SessionComponent()
    session.elapsed_time(False, RACE, SessionState.racing, 390.0, 300.0, 10.0)

    elapsed_time = session.elapsed_time(
        False, RACE, SessionState.racing, 440.0, 300.0, 0.0
    )

    assert elapsed_time == pytest.approx(340.0)


@pytest.mark.parametrize(
    "session_state,session_time_remain",
    [
        (SessionState.checkered, -1.0),
        (SessionState.checkered, 647.5),
        (SessionState.cool_down, 604799.8),
    ],
)
def test_elapsed_time_is_kept_after_the_finish(session_state, session_time_remain):
    # The green flag at 100.0.
    session = SessionComponent()
    session.elapsed_time(False, RACE, SessionState.racing, 390.0, 300.0, 10.0)

    elapsed_time = session.elapsed_time(
        False, RACE, session_state, 460.0, 300.0, session_time_remain
    )

    assert elapsed_time == pytest.approx(290.0)


@pytest.mark.parametrize(
    "session_state,session_time_remain",
    [
        (SessionState.racing, 0.0),           # after the time of the race
        (SessionState.checkered, -1.0),
        (SessionState.cool_down, 604799.8),
    ],
)
def test_elapsed_time_is_unknown_when_the_app_starts_after_the_green_flag_is_lost(
    session_state, session_time_remain
):
    elapsed_time = SessionComponent().elapsed_time(
        False, RACE, session_state, 460.0, 300.0, session_time_remain
    )

    assert elapsed_time is None


def test_elapsed_time_forgets_the_green_flag_of_a_restarted_race():
    session = SessionComponent()
    session.elapsed_time(False, RACE, SessionState.racing, 390.0, 300.0, 10.0)

    elapsed_time = session.elapsed_time(
        True, RACE, SessionState.racing, 80.0, 300.0, -1.0
    )

    assert elapsed_time == 0.0
