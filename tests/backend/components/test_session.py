import pytest
from irsdk import SessionState

from backend.components.session import SessionComponent
from state_factory import make_session, make_state


RACE = {
    "SessionType": "Race", "SessionLaps": "unlimited", "SessionTime": "300.0000 sec"
}
RACE_OF_LAPS = {
    "SessionType": "Race", "SessionLaps": 50, "SessionTime": "86400.0000 sec"
}
RACE_WITHOUT_TIME_LIMIT = {
    "SessionType": "Race", "SessionLaps": 25, "SessionTime": "unlimited"
}


# --- session ---


@pytest.fixture
def race_state():
    """
    The state of the race of 5 minutes of an offline event, 110 s after the
    green flag.
    """
    return make_state(
        weekend_info={"SessionID": 0, "Official": 0, "TrackID": 1},
        session_info={
            "CurrentSessionNum": 2,
            "Sessions": [
                {"SessionType": "Practice", "SessionLaps": "unlimited"},
                {"SessionType": "Lone Qualify", "SessionLaps": 2},
                RACE,
            ],
        },
        session_num=2,
        session_state=SessionState.racing,
        session_time=210.6,
        session_time_total=300.0,
        session_time_remain=190.0,
    )


def test_session_is_read_from_the_state(race_state):
    session = SessionComponent.session(race_state)

    assert session.session_id == 0
    assert session.is_official is False
    assert session.session_num == 2
    assert session.current_session == RACE
    assert session.session_state == SessionState.racing
    assert session.session_time == 210.6
    assert session.session_time_total == 300.0
    assert session.session_time_remain == 190.0


# --- current_session ---


def test_current_session_returns_the_session_by_current_session_num():
    session_info = {
        "CurrentSessionNum": 1,
        "Sessions": [{"SessionType": "Practice"}, {"SessionType": "Race"}],
    }

    current_session = SessionComponent.current_session(session_info)

    assert current_session == {"SessionType": "Race"}


# --- is_lone_qualify ---


@pytest.mark.parametrize(
    "session_type,expected",
    [
        ("Lone Qualify", True),
        ("Open Qualify", False),
        ("Practice", False),
        ("Race", False),
    ],
)
def test_is_lone_qualify(session_type, expected):
    session = make_session(current_session={"SessionType": session_type})

    result = SessionComponent.is_lone_qualify(session)

    assert result is expected


# --- is_irating_session ---


@pytest.mark.parametrize(
    "is_official,session_type,expected",
    [
        (True, "Race", True),
        (True, "Lone Qualify", True),
        (True, "Open Qualify", True),
        # The practice of an official series is official too.
        (True, "Practice", False),
        (True, "Warmup", True),
        # Hosted and offline events.
        (False, "Race", False),
        (False, "Lone Qualify", False),
    ],
)
def test_is_irating_session(is_official, session_type, expected):
    session = make_session(
        is_official=is_official, current_session={"SessionType": session_type}
    )

    result = SessionComponent.is_irating_session(session)

    assert result is expected


# --- race_time_by_laps, total_time, total_laps ---


@pytest.mark.parametrize(
    "current_session,lap_time,expected",
    [
        ({"SessionLaps": 10, "SessionType": "Race"}, 80.0, 800.0),
        ({"SessionLaps": "unlimited", "SessionType": "Race"}, 80.0, None),
        ({"SessionLaps": 10, "SessionType": "Practice"}, 80.0, None),
    ],
)
def test_race_time_by_laps(current_session, lap_time, expected):
    session = make_session(current_session=current_session)

    race_time = SessionComponent.race_time_by_laps(session, lap_time)

    assert race_time == expected


def test_total_time_is_estimated_for_a_race_limited_by_laps():
    session = make_session(
        current_session={"SessionType": "Race", "SessionLaps": 10},
        session_time_total=3600.0,
    )

    total_time, is_estimate = SessionComponent.total_time(session, 80.0)

    assert total_time == 800.0
    assert is_estimate is True


@pytest.mark.parametrize(
    "current_session",
    [
        {"SessionType": "Race", "SessionLaps": "unlimited"},
        {"SessionType": "Practice", "SessionLaps": 10},
    ],
)
def test_total_time_falls_back_to_session_time_total(current_session):
    session = make_session(
        current_session=current_session, session_time_total=3600.0
    )

    total_time, is_estimate = SessionComponent.total_time(session, 80.0)

    assert total_time == 3600.0
    assert is_estimate is False


@pytest.mark.parametrize(
    "current_session,expected_laps,expected_is_estimate",
    [
        # Limited by laps: the laps as they are.
        ({"SessionType": "Race", "SessionLaps": 10}, 10, False),
        # Limited by time: 1200 s / 80 s.
        ({"SessionType": "Race", "SessionLaps": "unlimited"}, 15.0, True),
    ],
)
def test_total_laps(current_session, expected_laps, expected_is_estimate):
    session = make_session(
        current_session=current_session, session_time_total=1200.0
    )

    total_laps, is_estimate = SessionComponent.total_laps(session, 80.0)

    assert total_laps == expected_laps
    assert is_estimate is expected_is_estimate


# --- format_laps, format_session_time ---


@pytest.mark.parametrize(
    "laps,approximate,expected",
    [
        (10, False, "10"),
        (15.0, True, "~15.0"),
        (15.04, True, "~15.0"),
    ],
)
def test_format_laps(laps, approximate, expected):
    text = SessionComponent.format_laps(laps, approximate)

    assert text == expected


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
    text = SessionComponent.format_session_time(seconds, show_seconds)

    assert text == expected


def test_format_session_time_marks_an_estimate():
    text = SessionComponent.format_session_time(
        800, show_seconds=False, approximate=True
    )

    assert text == "~00:13m"


def test_format_session_time_keeps_an_unknown_time():
    text = SessionComponent.format_session_time(None, show_seconds=True)

    assert text is None


# --- is_changed ---


def test_is_changed_is_true_for_the_first_session():
    session = make_session(session_id=0, session_num=2, session_time=4204.5)

    is_changed = SessionComponent().is_changed(session)

    assert is_changed is True


def test_is_changed_is_false_for_the_same_session():
    component = SessionComponent()
    component.is_changed(
        make_session(session_id=0, session_num=2, session_time=4204.5)
    )

    is_changed = component.is_changed(
        make_session(session_id=0, session_num=2, session_time=4205.5)
    )

    assert is_changed is False


@pytest.mark.parametrize(
    "session_id,session_num",
    [
        (0, 3),    # the next session: practice -> qualify
        (0, 1),    # a previous session: race -> qualify
        (7, 2),    # another event
    ],
)
def test_is_changed_is_true_for_another_session(session_id, session_num):
    component = SessionComponent()
    component.is_changed(
        make_session(session_id=0, session_num=2, session_time=4204.5)
    )

    is_changed = component.is_changed(
        make_session(
            session_id=session_id, session_num=session_num, session_time=4205.5
        )
    )

    assert is_changed is True


def test_is_changed_is_false_while_the_game_is_paused():
    component = SessionComponent()
    component.is_changed(
        make_session(session_id=0, session_num=2, session_time=4204.5)
    )

    is_changed = component.is_changed(
        make_session(session_id=0, session_num=2, session_time=4204.5)
    )

    assert is_changed is False


def test_is_changed_is_true_when_the_session_restarts():
    component = SessionComponent()
    component.is_changed(
        make_session(session_id=0, session_num=2, session_time=4217.9)
    )

    is_changed = component.is_changed(
        make_session(session_id=0, session_num=2, session_time=0.1)
    )

    assert is_changed is True


def test_is_changed_is_false_when_the_restarted_session_goes_on():
    component = SessionComponent()
    component.is_changed(
        make_session(session_id=0, session_num=2, session_time=4217.9)
    )
    component.is_changed(
        make_session(session_id=0, session_num=2, session_time=0.1)
    )

    is_changed = component.is_changed(
        make_session(session_id=0, session_num=2, session_time=1.2)
    )

    assert is_changed is False


def test_is_changed_compares_the_time_of_the_new_session_only():
    component = SessionComponent()
    component.is_changed(
        make_session(session_id=0, session_num=2, session_time=18.2)
    )
    # Race -> qualify.
    component.is_changed(
        make_session(session_id=0, session_num=1, session_time=0.1)
    )

    is_changed = component.is_changed(
        make_session(session_id=0, session_num=1, session_time=1.2)
    )

    assert is_changed is False


# --- elapsed_time ---


@pytest.mark.parametrize("session_type", ["Practice", "Lone Qualify"])
def test_elapsed_time_is_the_session_time_outside_a_race(session_type):
    session = make_session(
        current_session={"SessionType": session_type},
        session_state=SessionState.racing,
        session_time=70.2,
        session_time_total=900.0,
        session_time_remain=829.8,
    )

    elapsed_time = SessionComponent().elapsed_time(False, session)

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
    session = make_session(
        current_session=RACE,
        session_state=session_state,
        session_time=session_time,
        session_time_total=300.0,
        session_time_remain=session_time_remain,
    )

    elapsed_time = SessionComponent().elapsed_time(False, session)

    assert elapsed_time == session_time


@pytest.mark.parametrize(
    "current_session,session_time_total,session_time_remain",
    [(RACE, 300.0, -1.0), (RACE_WITHOUT_TIME_LIMIT, 604800.0, 604800.0)],
)
def test_elapsed_time_starts_from_zero_at_the_green_flag(
    current_session, session_time_total, session_time_remain
):
    component = SessionComponent()
    component.elapsed_time(
        False,
        make_session(
            current_session=current_session,
            session_state=SessionState.parade_laps,
            session_time=100.6,
            session_time_total=session_time_total,
            session_time_remain=session_time_remain,
        ),
    )

    elapsed_time = component.elapsed_time(
        False,
        make_session(
            current_session=current_session,
            session_state=SessionState.racing,
            session_time=100.7,
            session_time_total=session_time_total,
            session_time_remain=session_time_remain,
        ),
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
    session = make_session(
        current_session=current_session,
        session_state=SessionState.racing,
        session_time=210.0,
        session_time_total=session_time_total,
        session_time_remain=session_time_remain,
    )

    elapsed_time = SessionComponent().elapsed_time(False, session)

    assert elapsed_time == pytest.approx(110.0)


@pytest.fixture
def green_flag_seen() -> SessionComponent:
    """
    A component that has seen the race of 300 s with the green flag at
    SessionTime 100.0.
    """
    component = SessionComponent()
    component.elapsed_time(
        False,
        make_session(
            current_session=RACE,
            session_state=SessionState.racing,
            session_time=390.0,
            session_time_total=300.0,
            session_time_remain=10.0,
        ),
    )
    return component


def test_elapsed_time_goes_on_after_the_time_of_the_race_is_over(green_flag_seen):
    session = make_session(
        current_session=RACE,
        session_state=SessionState.racing,
        session_time=440.0,
        session_time_total=300.0,
        session_time_remain=0.0,
    )

    elapsed_time = green_flag_seen.elapsed_time(False, session)

    assert elapsed_time == pytest.approx(340.0)


@pytest.mark.parametrize(
    "session_state,session_time_remain",
    [
        (SessionState.checkered, -1.0),
        (SessionState.checkered, 647.5),
        (SessionState.cool_down, 604799.8),
    ],
)
def test_elapsed_time_is_kept_after_the_finish(
    green_flag_seen, session_state, session_time_remain
):
    session = make_session(
        current_session=RACE,
        session_state=session_state,
        session_time=460.0,
        session_time_total=300.0,
        session_time_remain=session_time_remain,
    )

    elapsed_time = green_flag_seen.elapsed_time(False, session)

    # The last time of the race: 390.0 - 100.0.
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
    session = make_session(
        current_session=RACE,
        session_state=session_state,
        session_time=460.0,
        session_time_total=300.0,
        session_time_remain=session_time_remain,
    )

    elapsed_time = SessionComponent().elapsed_time(False, session)

    assert elapsed_time is None


def test_elapsed_time_forgets_the_green_flag_of_a_restarted_race(green_flag_seen):
    session = make_session(
        current_session=RACE,
        session_state=SessionState.checkered,
        session_time=80.0,
        session_time_total=300.0,
        session_time_remain=-1.0,
    )

    elapsed_time = green_flag_seen.elapsed_time(True, session)

    assert elapsed_time is None


@pytest.fixture
def green_flag_seen_without_time_limit() -> SessionComponent:
    """
    A component that has seen the race without a time limit end its parade
    laps and get the green flag at SessionTime 205.0.
    """
    component = SessionComponent()
    component.elapsed_time(
        False,
        make_session(
            current_session=RACE_WITHOUT_TIME_LIMIT,
            session_state=SessionState.parade_laps,
            session_time=204.9,
            session_time_total=604800.0,
            session_time_remain=604800.0,
        ),
    )
    component.elapsed_time(
        False,
        make_session(
            current_session=RACE_WITHOUT_TIME_LIMIT,
            session_state=SessionState.racing,
            session_time=205.0,
            session_time_total=604800.0,
            session_time_remain=604800.0,
        ),
    )
    return component


def test_elapsed_time_of_a_race_without_a_time_limit_counts_from_the_green_flag(
    green_flag_seen_without_time_limit,
):
    session = make_session(
        current_session=RACE_WITHOUT_TIME_LIMIT,
        session_state=SessionState.racing,
        session_time=1183.0,
        session_time_total=604800.0,
        session_time_remain=604800.0,
    )

    elapsed_time = green_flag_seen_without_time_limit.elapsed_time(False, session)

    assert elapsed_time == pytest.approx(978.0)


@pytest.mark.parametrize(
    "session_state", [SessionState.checkered, SessionState.cool_down]
)
def test_elapsed_time_of_a_race_without_a_time_limit_is_kept_after_the_finish(
    green_flag_seen_without_time_limit, session_state
):
    green_flag_seen_without_time_limit.elapsed_time(
        False,
        make_session(
            current_session=RACE_WITHOUT_TIME_LIMIT,
            session_state=SessionState.racing,
            session_time=1183.0,
            session_time_total=604800.0,
            session_time_remain=604800.0,
        ),
    )
    session = make_session(
        current_session=RACE_WITHOUT_TIME_LIMIT,
        session_state=session_state,
        session_time=1224.0,
        session_time_total=604800.0,
        session_time_remain=604800.0,
    )

    elapsed_time = green_flag_seen_without_time_limit.elapsed_time(False, session)

    # The last time of the race: 1183.0 - 205.0.
    assert elapsed_time == pytest.approx(978.0)


@pytest.mark.parametrize(
    "session_state",
    [SessionState.racing, SessionState.checkered, SessionState.cool_down],
)
def test_elapsed_time_of_a_race_without_a_time_limit_is_the_session_time_when_the_green_flag_was_missed(
    session_state,
):
    # A new component: the app was started during the race.
    session = make_session(
        current_session=RACE_WITHOUT_TIME_LIMIT,
        session_state=session_state,
        session_time=1183.0,
        session_time_total=604800.0,
        session_time_remain=604800.0,
    )

    elapsed_time = SessionComponent().elapsed_time(False, session)

    assert elapsed_time == 1183.0


def test_elapsed_time_forgets_the_parade_laps_of_another_session():
    component = SessionComponent()
    component.elapsed_time(
        False,
        make_session(
            current_session=RACE_WITHOUT_TIME_LIMIT,
            session_state=SessionState.parade_laps,
            session_time=204.9,
            session_time_total=604800.0,
            session_time_remain=604800.0,
        ),
    )
    # Another event, joined during its race.
    session = make_session(
        session_id=7,
        current_session=RACE_WITHOUT_TIME_LIMIT,
        session_state=SessionState.racing,
        session_time=1183.0,
        session_time_total=604800.0,
        session_time_remain=604800.0,
    )

    elapsed_time = component.elapsed_time(True, session)

    assert elapsed_time == 1183.0
