import pytest

from backend.services.irsdk.state import IRSDKState
from backend.services.leaderboard.service import LeaderboardService
from car_factory import make_driver, make_pace_car
from state_factory import get_last_snapshot, make_irsdk, make_state

# The calculations are tested in tests/backend/components.

RACE_OF_10_LAPS = {
    "SessionType": "Race", "SessionLaps": 10, "SessionTime": "3600.0000 sec"
}
RACE_OF_20_MINUTES = {
    "SessionType": "Race", "SessionLaps": "unlimited", "SessionTime": "1200.0000 sec"
}


def make_leaderboard_state(**overrides) -> IRSDKState:
    """
    An official race of 10 laps, 60 s after the green flag. The player is
    car 1 at 0.6, car 0 is ahead at 0.9 and car 2 is behind at 0.3.
    """
    values = {
        "driver_info": {
            "Drivers": [
                make_driver(0, UserName="Ahead Driver", IRating=1800),
                make_driver(1, UserName="Player Driver", IRating=2000),
                make_driver(2, UserName="Behind Driver", IRating=1700),
            ],
        },
        "session_info": {"CurrentSessionNum": 0, "Sessions": [RACE_OF_10_LAPS]},
        "session_time": 100.0,
        "session_time_total": 3600.0,
        "session_time_remain": 3540.0,
        "player_car_idx": 1,
        "car_idx_lap_dist_pct": [0.9, 0.6, 0.3],
        "car_idx_est_time": [90.0, 60.0, 30.0],
        "car_idx_on_pit_road": [False, False, False],
        "car_idx_lap": [5, 5, 5],
        "car_idx_position": [1, 2, 3],
        "car_idx_class_position": [1, 2, 3],
        "car_idx_last_lap_time": [81.0, 82.0, 83.0],
        "car_idx_best_lap_time": [79.0, 80.0, 81.0],
        **overrides,
    }
    return make_state(**values)


def make_multiclass_drivers() -> list[dict]:
    """Car 0 is in class 2, the player and car 2 are in class 1."""
    return [
        make_driver(0, IRating=1800, CarClassID=2, CarClassColor=0x0000FF),
        make_driver(1, IRating=2000, CarClassID=1, CarClassColor=0xFF0000),
        make_driver(2, IRating=1700, CarClassID=1, CarClassColor=0xFF0000),
    ]


def get_snapshot(state: IRSDKState) -> dict:
    return LeaderboardService(make_irsdk(state)).get_snapshot()


# --- rows ---


def test_player_row_has_the_data_of_the_player():
    # The player is third overall and second in the class, in the pits.
    state = make_leaderboard_state(
        driver_info={
            "Drivers": [
                make_driver(0, IRating=1800, CarClassID=2),
                make_driver(
                    1,
                    CarNumber="12",
                    UserName="Player Driver",
                    IRating=2000,
                    LicString="B 3.12",
                    CarClassID=1,
                    CarClassColor=0xFF0000,
                ),
                make_driver(2, IRating=1700, CarClassID=1),
            ],
        },
        car_idx_position=[1, 3, 2],
        car_idx_class_position=[1, 2, 1],
        car_idx_on_pit_road=[False, True, False],
        car_idx_last_lap_time=[71.0, 82.0, 81.0],
        car_idx_best_lap_time=[70.0, 80.0, 79.0],
        radio_transmit_car_idx=1,
    )

    snapshot = get_snapshot(state)

    assert snapshot["player"] == {
        "car_number": "12",
        "is_on_pit_road": True,
        "place": 2,
        "name": "Player",
        "irating": 2000,
        "irating_delta": -55,
        "license": "B 3.12",
        "is_radio_transmitting": True,
        "class_color": "#ff0000",
        "pit_label": "IN L5",
        "last_lap_seconds": 82.0,
        "best_lap_seconds": 80.0,
        "session_fastest_lap_seconds": 70.0,
        "class_fastest_lap_seconds": 79.0,
    }


def test_player_row_without_a_class_a_pit_stop_and_a_radio_message():
    state = make_leaderboard_state()

    player = get_snapshot(state)["player"]

    assert player["class_color"] is None
    assert player["pit_label"] is None
    assert player["is_radio_transmitting"] is False


def test_neighbors_are_the_cars_ahead_and_behind():
    state = make_leaderboard_state()

    neighbors = get_snapshot(state)["neighbors"]

    assert len(neighbors["ahead"]) == 1
    assert neighbors["ahead"][0]["name"] == "Ahead"
    assert len(neighbors["behind"]) == 1
    assert neighbors["behind"][0]["name"] == "Behind"


def test_neighbors_have_the_irating_of_their_drivers():
    state = make_leaderboard_state()

    neighbors = get_snapshot(state)["neighbors"]

    assert neighbors["ahead"][0]["irating"] == 1800
    assert neighbors["behind"][0]["irating"] == 1700


def test_neighbors_have_the_time_gap_without_a_sign():
    state = make_leaderboard_state(car_idx_est_time=[92.0, 60.0, 35.0])

    neighbors = get_snapshot(state)["neighbors"]

    assert neighbors["ahead"][0]["gap_seconds"] == pytest.approx(32.0)
    assert neighbors["behind"][0]["gap_seconds"] == pytest.approx(25.0)


def test_neighbors_have_the_lap_relation_to_the_player():
    # Car 0 is a lap ahead, car 2 is a lap behind.
    state = make_leaderboard_state(car_idx_lap=[6, 5, 4])

    neighbors = get_snapshot(state)["neighbors"]

    assert neighbors["ahead"][0]["lap_relation"] == "ahead"
    assert neighbors["behind"][0]["lap_relation"] == "behind"


def test_neighbors_on_the_lap_of_the_player_have_no_lap_relation():
    state = make_leaderboard_state()

    neighbors = get_snapshot(state)["neighbors"]

    assert neighbors["ahead"][0]["lap_relation"] is None
    assert neighbors["behind"][0]["lap_relation"] is None


def test_neighbor_past_the_start_finish_line_has_no_lap_relation():
    # Car 0 is 0.2 lap ahead of the player, already on the next lap.
    state = make_leaderboard_state(
        car_idx_lap=[6, 5, 5], car_idx_lap_dist_pct=[0.1, 0.9, 0.7]
    )

    neighbors = get_snapshot(state)["neighbors"]

    assert neighbors["ahead"][0]["lap_relation"] is None


def test_neighbors_are_three_cars_on_a_side():
    # The player at 0.5 and four cars ahead.
    state = make_leaderboard_state(
        driver_info={
            "Drivers": [
                make_driver(0),
                make_driver(1),
                make_driver(2),
                make_driver(3),
                make_driver(4),
            ],
        },
        player_car_idx=0,
        car_idx_lap_dist_pct=[0.5, 0.6, 0.7, 0.8, 0.9],
        car_idx_est_time=[50.0, 60.0, 70.0, 80.0, 90.0],
        car_idx_on_pit_road=[False, False, False, False, False],
        car_idx_lap=[5, 5, 5, 5, 5],
        car_idx_position=[5, 4, 3, 2, 1],
        car_idx_last_lap_time=[80.0, 80.0, 80.0, 80.0, 80.0],
        car_idx_best_lap_time=[80.0, 80.0, 80.0, 80.0, 80.0],
    )

    neighbors = get_snapshot(state)["neighbors"]

    assert len(neighbors["ahead"]) == 3


def test_radio_is_shown_for_the_talking_driver():
    state = make_leaderboard_state(radio_transmit_car_idx=2)

    snapshot = get_snapshot(state)

    assert snapshot["neighbors"]["behind"][0]["is_radio_transmitting"] is True
    assert snapshot["player"]["is_radio_transmitting"] is False


def test_rows_are_matched_by_car_index_without_the_pace_car():
    # Car index 1 has no driver, the player is car 2.
    state = make_leaderboard_state(
        driver_info={
            "Drivers": [
                make_driver(0, UserName="Ahead Driver", IRating=2000),
                make_driver(2, UserName="Player Driver", IRating=1700),
                make_pace_car(3),
            ],
        },
        player_car_idx=2,
        car_idx_lap_dist_pct=[0.6, -1, 0.3, 0.2],
        car_idx_est_time=[60.0, 0.0, 30.0, 20.0],
        car_idx_on_pit_road=[False, False, False, False],
        car_idx_lap=[5, -1, 4, 5],
        car_idx_position=[1, 0, 2, -1],
        car_idx_last_lap_time=[81.0, -1, 90.5, -1],
        car_idx_best_lap_time=[79.0, -1, 89.0, -1],
    )

    snapshot = get_snapshot(state)

    assert snapshot["player"]["name"] == "Player"
    assert snapshot["player"]["place"] == 2
    assert snapshot["player"]["last_lap_seconds"] == 90.5
    assert snapshot["player"]["best_lap_seconds"] == 89.0
    assert snapshot["session_progress"]["laps_started"] == 4
    assert snapshot["neighbors"]["ahead"][0]["name"] == "Ahead"
    assert snapshot["neighbors"]["behind"] == []


# --- places ---


def test_place_is_the_overall_place_in_a_single_class_session():
    state = make_leaderboard_state(
        car_idx_position=[1, 3, 2], car_idx_class_position=[4, 5, 6]
    )

    snapshot = get_snapshot(state)

    assert snapshot["player"]["place"] == 3


def test_place_before_the_start_is_the_overall_qualifying_place():
    state = make_leaderboard_state(
        car_idx_position=[0, 0, 0],
        qualify_results_info={
            "Results": [{"CarIdx": 1, "Position": 6, "ClassPosition": 2}],
        },
    )

    snapshot = get_snapshot(state)

    # iRacing counts the qualifying places from 0.
    assert snapshot["player"]["place"] == 7


def test_place_before_the_start_is_the_class_qualifying_place_in_multiclass():
    state = make_leaderboard_state(
        driver_info={"Drivers": make_multiclass_drivers()},
        car_idx_class_position=[0, 0, 0],
        qualify_results_info={
            "Results": [{"CarIdx": 1, "Position": 6, "ClassPosition": 2}],
        },
    )

    snapshot = get_snapshot(state)

    assert snapshot["player"]["place"] == 3


def test_place_is_none_for_a_car_without_one():
    state = make_leaderboard_state(car_idx_position=[1, -1, 2])

    snapshot = get_snapshot(state)

    assert snapshot["player"]["place"] is None
    assert snapshot["player"]["irating_delta"] is None


# --- iRating and SOF ---


def test_irating_delta_is_sent_with_every_car():
    # The places: 2000 is first, 1800 is second, 1700 is third.
    state = make_leaderboard_state(car_idx_position=[2, 1, 3])

    snapshot = get_snapshot(state)

    assert snapshot["player"]["irating_delta"] == 60
    assert snapshot["neighbors"]["ahead"][0]["irating_delta"] == 2
    assert snapshot["neighbors"]["behind"][0]["irating_delta"] == -60


def test_irating_delta_does_not_count_a_driver_without_an_irating():
    # Only the player has an iRating: the delta is the same as alone.
    state = make_leaderboard_state(
        driver_info={
            "Drivers": [
                make_driver(0, IRating=0),
                make_driver(1, IRating=1800),
                make_driver(2, IRating=0),
            ],
        },
    )

    snapshot = get_snapshot(state)

    assert snapshot["player"]["irating_delta"] == 1
    assert snapshot["neighbors"]["ahead"][0]["irating_delta"] is None


def test_unofficial_race_has_the_sof_without_the_irating_delta():
    state = make_leaderboard_state(
        weekend_info={"SessionID": 1, "Official": 0, "TrackID": 1}
    )

    snapshot = get_snapshot(state)

    assert snapshot["player"]["irating_delta"] is None
    assert snapshot["sof"] == 1829


def test_sof_is_none_with_ai_drivers():
    state = make_leaderboard_state(
        driver_info={
            "Drivers": [
                make_driver(0, IRating=0, CarIsAI=1),
                make_driver(1, IRating=2000),
                make_driver(2, IRating=0, CarIsAI=1),
            ],
        },
    )

    snapshot = get_snapshot(state)

    assert snapshot["sof"] is None


def test_sof_is_of_the_class_of_the_player():
    state = make_leaderboard_state(
        driver_info={"Drivers": make_multiclass_drivers()}
    )

    snapshot = get_snapshot(state)

    # 2000 and 1700, without car 0.
    assert snapshot["sof"] == 1845


# --- session progress ---


def test_session_progress_of_a_race_limited_by_laps():
    state = make_leaderboard_state()

    snapshot = get_snapshot(state)

    # 10 laps of 80.0 s, the best lap of the player.
    assert snapshot["session_progress"] == {
        "laps_started": 5,
        "laps_total": "10",
        "time_current": "01:00m",
        "time_total": "~00:13m",
    }


def test_session_progress_of_a_race_limited_by_time():
    state = make_leaderboard_state(
        session_info={"CurrentSessionNum": 0, "Sessions": [RACE_OF_20_MINUTES]},
        session_time_total=1200.0,
        session_time_remain=1140.0,
    )

    snapshot = get_snapshot(state)

    # 1200 s / 80.0 s, the best lap of the player.
    assert snapshot["session_progress"] == {
        "laps_started": 5,
        "laps_total": "~15.0",
        "time_current": "01:00m",
        "time_total": "00:20m",
    }


def test_session_progress_uses_the_reference_lap_without_a_best_lap():
    state = make_leaderboard_state(car_idx_best_lap_time=[79.0, -1, 81.0])

    snapshot = get_snapshot(state)

    # 10 laps of 100.0 s (CarClassEstLapTime).
    assert snapshot["session_progress"]["time_total"] == "~00:16m"


def test_session_progress_without_a_known_time():
    # The app starts after the time of the race is over.
    state = make_leaderboard_state(session_time_remain=0.0)

    snapshot = get_snapshot(state)

    assert snapshot["session_progress"]["time_current"] is None


def test_session_progress_forgets_the_green_flag_of_the_previous_session():
    states = [
        make_leaderboard_state(session_num=0),
        make_leaderboard_state(session_num=1, session_time_remain=0.0),
    ]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["session_progress"]["time_current"] is None


# --- pit stops ---


def test_pit_label_stays_after_the_pit_stop():
    states = [
        make_leaderboard_state(car_idx_on_pit_road=[False, True, False]),
        make_leaderboard_state(session_time=101.0),
    ]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["player"]["pit_label"] == "OUT L5"


def test_pit_label_changes_by_the_session_time():
    # The player leaves the pits at 101.0 s, "OUT" is shown for 5 s.
    states = [
        make_leaderboard_state(car_idx_on_pit_road=[False, True, False]),
        make_leaderboard_state(session_time=101.0),
        make_leaderboard_state(session_time=106.5),
    ]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["player"]["pit_label"] == "L5"


def test_pit_label_is_cleared_in_a_new_session():
    states = [
        make_leaderboard_state(car_idx_on_pit_road=[False, True, False]),
        make_leaderboard_state(session_num=1),
    ]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["player"]["pit_label"] is None


# --- best laps ---


def test_fastest_lap_of_a_car_that_left_is_kept():
    # Car 0 has the fastest lap; iRacing sends -1 when it leaves.
    states = [
        make_leaderboard_state(car_idx_best_lap_time=[79.0, 80.0, 81.0]),
        make_leaderboard_state(car_idx_best_lap_time=[-1, 80.0, 81.0]),
    ]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["player"]["session_fastest_lap_seconds"] == 79.0
    assert snapshot["player"]["class_fastest_lap_seconds"] == 79.0


def test_fastest_lap_is_cleared_in_a_new_session():
    states = [
        make_leaderboard_state(car_idx_best_lap_time=[79.0, 80.0, 81.0]),
        make_leaderboard_state(
            car_idx_best_lap_time=[-1, 80.0, 81.0], session_num=1
        ),
    ]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["player"]["session_fastest_lap_seconds"] == 80.0


# --- the time line of the player ---


def make_time_line_state(**overrides) -> IRSDKState:
    """
    Car 0 of another class is 0.3 lap ahead of the player: 30 s by the
    distance and the reference lap of 100 s.
    """
    values = {
        "driver_info": {"Drivers": make_multiclass_drivers()},
        "car_idx_lap_dist_pct": [0.9005, 0.6005, 0.3005],
        "car_idx_est_time": [70.0, 60.05, 30.05],
        **overrides,
    }
    return make_leaderboard_state(**values)


def make_recorded_states(**overrides) -> list[IRSDKState]:
    """
    The player passes 0.6005 at 60.05 s and car 2 of the same class passes
    0.9005 at 95.05 s: 35 s between the points.
    """
    return [
        make_time_line_state(
            car_idx_lap_dist_pct=[0.1, 0.5985, 0.8985],
            car_idx_est_time=[8.0, 59.85, 94.85],
            **overrides,
        ),
        make_time_line_state(
            car_idx_lap_dist_pct=[0.1, 0.6015, 0.9015],
            car_idx_est_time=[8.0, 60.15, 95.15],
            **overrides,
        ),
    ]


def test_gap_without_recorded_times_is_taken_from_the_distance():
    state = make_time_line_state()

    snapshot = get_snapshot(state)

    assert snapshot["neighbors"]["ahead"][0]["gap_seconds"] == pytest.approx(30.0)


def test_gap_uses_the_recorded_times_of_the_player_class():
    states = make_recorded_states() + [make_time_line_state()]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["neighbors"]["ahead"][0]["gap_seconds"] == pytest.approx(35.0)


def test_times_on_the_pit_road_are_not_recorded():
    states = make_recorded_states(car_idx_on_pit_road=[False, False, True])
    states.append(make_time_line_state())

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["neighbors"]["ahead"][0]["gap_seconds"] == pytest.approx(30.0)


def test_times_of_another_class_are_not_recorded():
    # Car 0 of class 2 passes 0.9005 instead of car 2.
    states = [
        make_time_line_state(
            car_idx_lap_dist_pct=[0.8985, 0.5985, 0.1],
            car_idx_est_time=[69.85, 59.85, 10.0],
        ),
        make_time_line_state(
            car_idx_lap_dist_pct=[0.9015, 0.6015, 0.1],
            car_idx_est_time=[70.15, 60.15, 10.0],
        ),
        make_time_line_state(),
    ]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["neighbors"]["ahead"][0]["gap_seconds"] == pytest.approx(30.0)


def test_recorded_times_are_cleared_on_another_track():
    states = make_recorded_states()
    states.append(
        make_time_line_state(
            weekend_info={"SessionID": 2, "Official": 1, "TrackID": 2}
        )
    )

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["neighbors"]["ahead"][0]["gap_seconds"] == pytest.approx(30.0)


def test_recorded_times_are_cleared_with_another_class_of_the_player():
    drivers = [
        make_driver(0, CarClassID=2),
        make_driver(1, CarClassID=3),
        make_driver(2, CarClassID=1),
    ]
    states = make_recorded_states()
    states.append(make_time_line_state(driver_info={"Drivers": drivers}))

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["neighbors"]["ahead"][0]["gap_seconds"] == pytest.approx(30.0)


# --- the player is not in the driver list yet ---


def test_leaderboard_is_hidden_while_the_player_is_not_a_driver():
    state = make_leaderboard_state(
        driver_info={"Drivers": [make_driver(0), make_driver(2)]}
    )

    snapshot = get_snapshot(state)

    assert snapshot == {"status": "waiting"}


def test_new_session_is_noticed_when_the_player_becomes_a_driver_later():
    states = [
        make_leaderboard_state(),
        make_leaderboard_state(
            driver_info={"Drivers": [make_driver(0)]}, session_num=1
        ),
        make_leaderboard_state(
            car_idx_best_lap_time=[-1, -1, -1], session_num=1
        ),
    ]

    snapshot = get_last_snapshot(LeaderboardService, states)

    assert snapshot["player"]["best_lap_seconds"] == -1
