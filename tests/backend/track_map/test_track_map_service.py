from backend.services.irsdk.state import IRSDKState
from backend.services.track_map.service import TrackMapService
from car_factory import make_driver, make_pace_car
from state_factory import get_last_snapshot, make_irsdk, make_state


def make_track_map_state(**overrides) -> IRSDKState:
    """
    Two cars of one class on lap 5 of track 123: the player (car 0, number
    12) at 0.3 and car 1 (number 8) at 0.2. The player leads the class.
    """
    values = {
        "driver_info": {
            "Drivers": [
                make_driver(0, CarNumber="12"),
                make_driver(1, CarNumber="8"),
            ],
        },
        "weekend_info": {"SessionID": 1, "Official": 1, "TrackID": 123},
        "car_idx_lap_dist_pct": [0.3, 0.2],
        "car_idx_est_time": [30.0, 20.0],
        "car_idx_on_pit_road": [False, False],
        "car_idx_lap": [5, 5],
        "car_idx_class_position": [1, 2],
        **overrides,
    }
    return make_state(**values)


def get_snapshot(state: IRSDKState) -> dict:
    return TrackMapService(make_irsdk(state)).get_snapshot()


def test_snapshot_has_the_cars_and_the_track(fake_fetch):
    # The player is car 1; car 0 is two laps behind in another class.
    state = make_track_map_state(
        driver_info={
            "Drivers": [
                make_driver(0, CarNumber="12", CarClassID=1, CarClassColor=0xFF0000),
                make_driver(1, CarNumber="8", CarClassID=2, CarClassColor=0x0000FF),
            ],
        },
        player_car_idx=1,
        car_idx_lap=[3, 5],
        car_idx_class_position=[1, 4],
    )

    snapshot = get_snapshot(state)

    assert snapshot == {
        "status": "ok",
        "player_car_idx": 1,
        "is_session_changed": True,
        "multiclass": True,
        "cars": [
            {
                "car_idx": 0,
                "car_number": "12",
                "lap_dist_pct": 0.3,
                "class_id": 1,
                "class_color": "#ff0000",
                "is_class_leader": True,
                "lap_relation": "behind",
            },
            {
                "car_idx": 1,
                "car_number": "8",
                "lap_dist_pct": 0.2,
                "class_id": 2,
                "class_color": "#0000ff",
                "is_class_leader": False,
                "lap_relation": None,
            },
        ],
        "track": {
            "id": 123,
            "points": fake_fetch.geometry["points"],
            "start_finish": fake_fetch.geometry["start_finish"],
        },
        "location": "track",
        "is_garage_visible": False,
        "is_game_minimized": False,
        "is_ui_hidden": False,
    }


# --- cars ---


def test_cars_have_no_class_color_in_a_single_class_session():
    state = make_track_map_state()

    snapshot = get_snapshot(state)

    assert snapshot["multiclass"] is False
    assert snapshot["cars"][0]["class_color"] is None
    assert snapshot["cars"][1]["class_color"] is None


def test_cars_are_matched_by_car_index():
    # Car index 1 has no driver, the player is car 2.
    state = make_track_map_state(
        driver_info={
            "Drivers": [
                make_driver(0, CarNumber="12"),
                make_driver(2, CarNumber="99"),
            ],
        },
        player_car_idx=2,
        car_idx_lap_dist_pct=[0.3, -1, 0.7],
        car_idx_est_time=[30.0, 0.0, 70.0],
        car_idx_on_pit_road=[False, False, False],
        car_idx_lap=[5, -1, 5],
        car_idx_class_position=[1, 0, 2],
    )

    cars = get_snapshot(state)["cars"]

    assert len(cars) == 2
    assert cars[1]["car_idx"] == 2
    assert cars[1]["car_number"] == "99"
    assert cars[1]["lap_dist_pct"] == 0.7


def test_pace_car_is_not_on_the_map():
    # The pace car has its own class.
    state = make_track_map_state(
        driver_info={"Drivers": [make_driver(0), make_pace_car(1)]},
    )

    snapshot = get_snapshot(state)

    assert len(snapshot["cars"]) == 1
    assert snapshot["cars"][0]["car_idx"] == 0
    assert snapshot["multiclass"] is False


def test_only_the_player_is_on_the_map_in_a_lone_qualify():
    state = make_track_map_state(
        session_info={
            "CurrentSessionNum": 0,
            "Sessions": [{"SessionType": "Lone Qualify"}],
        },
        player_car_idx=1,
    )

    snapshot = get_snapshot(state)

    assert len(snapshot["cars"]) == 1
    assert snapshot["cars"][0]["car_idx"] == 1


def test_player_keeps_the_class_color_in_a_multiclass_lone_qualify():
    state = make_track_map_state(
        driver_info={
            "Drivers": [
                make_driver(0, CarClassID=1, CarClassColor=0xFF0000),
                make_driver(1, CarClassID=2, CarClassColor=0x0000FF),
            ],
        },
        session_info={
            "CurrentSessionNum": 0,
            "Sessions": [{"SessionType": "Lone Qualify"}],
        },
    )

    snapshot = get_snapshot(state)

    assert snapshot["multiclass"] is True
    assert snapshot["cars"][0]["class_color"] == "#ff0000"


# --- class leader ---


def test_every_class_has_its_own_leader():
    state = make_track_map_state(
        driver_info={
            "Drivers": [
                make_driver(0, CarClassID=1),
                make_driver(1, CarClassID=2),
                make_driver(2, CarClassID=2),
            ],
        },
        car_idx_lap_dist_pct=[0.3, 0.2, 0.1],
        car_idx_est_time=[30.0, 20.0, 10.0],
        car_idx_on_pit_road=[False, False, False],
        car_idx_lap=[5, 5, 5],
        car_idx_class_position=[1, 2, 1],
    )

    cars = get_snapshot(state)["cars"]

    assert cars[0]["is_class_leader"] is True
    assert cars[1]["is_class_leader"] is False
    assert cars[2]["is_class_leader"] is True


def test_leader_of_a_single_class_session():
    state = make_track_map_state(car_idx_class_position=[2, 1])

    snapshot = get_snapshot(state)

    assert snapshot["multiclass"] is False
    assert snapshot["cars"][0]["is_class_leader"] is False
    assert snapshot["cars"][1]["is_class_leader"] is True


def test_class_leader_is_taken_from_the_qualifying_before_the_start():
    state = make_track_map_state(
        qualify_results_info={
            "Results": [
                {"CarIdx": 1, "Position": 0, "ClassPosition": 0},
                {"CarIdx": 0, "Position": 1, "ClassPosition": 1},
            ],
        },
        car_idx_class_position=[0, 0],
    )

    cars = get_snapshot(state)["cars"]

    assert cars[0]["is_class_leader"] is False
    assert cars[1]["is_class_leader"] is True


def test_no_class_leader_without_places_and_qualifying():
    state = make_track_map_state(car_idx_class_position=[0, 0])

    cars = get_snapshot(state)["cars"]

    assert cars[0]["is_class_leader"] is False
    assert cars[1]["is_class_leader"] is False


# --- session changes ---


def test_session_is_not_changed_in_the_next_snapshot():
    states = [
        make_track_map_state(session_time=100.0),
        make_track_map_state(session_time=100.1),
    ]

    snapshot = get_last_snapshot(TrackMapService, states)

    assert snapshot["is_session_changed"] is False


def test_session_is_changed_in_another_session():
    states = [
        make_track_map_state(session_num=0),
        make_track_map_state(session_num=1),
    ]

    snapshot = get_last_snapshot(TrackMapService, states)

    assert snapshot["is_session_changed"] is True


# --- track ---


def test_track_is_none_when_the_api_does_not_answer(fake_fetch):
    fake_fetch.geometry = None
    state = make_track_map_state()

    snapshot = get_snapshot(state)

    assert snapshot["track"] is None


def test_track_is_loaded_from_the_cache_after_a_restart(fake_fetch, user_data_dir):
    state = make_track_map_state()
    get_snapshot(state)

    # A new service simulates an app restart.
    snapshot = get_snapshot(state)

    assert snapshot["track"]["id"] == 123
    assert fake_fetch.calls == [123]
    assert (user_data_dir / "track_geometry_cache.json.gz").exists()
