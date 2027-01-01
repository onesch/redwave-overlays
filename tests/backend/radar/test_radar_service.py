from irsdk import CarLeftRight

from backend.services.radar.service import RadarService
from car_factory import make_driver, make_pace_car
from state_factory import make_irsdk, make_state


def make_radar_state(**overrides):
    """
    A car 5 m ahead and a car 2 m behind; car 1 is 4 m in front of the player
    (0.001 of the 4 km track).
    """
    values = {
        "driver_info": {"Drivers": [make_driver(0), make_driver(1)]},
        "car_idx_lap_dist_pct": [0.500, 0.501],
        "car_idx_est_time": [50.0, 50.1],
        "car_idx_on_pit_road": [False, False],
        "car_dist_ahead": 5.0,
        "car_dist_behind": 2.0,
        **overrides,
    }
    return make_state(**values)


def get_snapshot(state):
    return RadarService(make_irsdk(state)).get_snapshot()


def test_snapshot_has_the_cars_ahead_and_behind():
    state = make_radar_state()

    snapshot = get_snapshot(state)

    assert snapshot == {
        "status": "ok",
        "ahead_severity": "warning",
        "behind_severity": "danger",
        "left": None,
        "right": None,
        "location": "track",
        "is_garage_visible": False,
        "is_game_minimized": False,
        "is_ui_hidden": False,
    }


def test_snapshot_has_the_car_on_the_left():
    state = make_radar_state(car_left_right=CarLeftRight.car_left)

    snapshot = get_snapshot(state)

    assert snapshot["left"] == {"offset_ratio": 0.5}
    assert snapshot["right"] is None


def test_snapshot_has_the_car_on_the_right():
    state = make_radar_state(car_left_right=CarLeftRight.car_right)

    snapshot = get_snapshot(state)

    assert snapshot["left"] is None
    assert snapshot["right"] == {"offset_ratio": 0.5}


def test_side_car_does_not_hide_the_cars_ahead_and_behind():
    state = make_radar_state(car_left_right=CarLeftRight.car_left)

    snapshot = get_snapshot(state)

    assert snapshot["ahead_severity"] == "warning"
    assert snapshot["behind_severity"] == "danger"


def test_pace_car_is_not_a_side_car():
    # The pace car is closer to the player than car 1.
    state = make_radar_state(
        car_left_right=CarLeftRight.car_left,
        driver_info={"Drivers": [make_driver(0), make_driver(1), make_pace_car(2)]},
        car_idx_lap_dist_pct=[0.500, 0.501, 0.5005],
        car_idx_est_time=[50.0, 50.1, 50.05],
        car_idx_on_pit_road=[False, False, False],
    )

    snapshot = get_snapshot(state)

    assert snapshot["left"] == {"offset_ratio": 0.5}


def test_radar_is_hidden_in_a_lone_qualify():
    state = make_radar_state(
        session_info={
            "CurrentSessionNum": 0,
            "Sessions": [{"SessionType": "Lone Qualify"}],
        },
    )

    snapshot = get_snapshot(state)

    assert snapshot == {"status": "waiting"}


def test_radar_is_hidden_while_the_player_is_not_a_driver():
    state = make_radar_state(driver_info={"Drivers": [make_driver(1)]})

    snapshot = get_snapshot(state)

    assert snapshot == {"status": "waiting"}
