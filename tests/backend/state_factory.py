"""
States of iRacing and sessions for the tests, with every field IRSDKState
and SessionContext have.
"""

from unittest.mock import MagicMock

from irsdk import CameraState, CarLeftRight, SessionState

from backend.components.session import SessionContext
from backend.services.irsdk.state import IRSDKState


def make_state(**overrides) -> IRSDKState:
    """
    An IRSDKState of an empty session; the overrides are named like its
    fields. A test sets only the fields its service reads.
    """
    values = {
        "driver_info": {"Drivers": []},
        "weekend_info": {
            "SessionID": 1,
            "Official": 1,
            "TrackID": 1,
            "TrackLength": "4.0 km",
        },
        "session_info": {
            "CurrentSessionNum": 0,
            "Sessions": [
                {
                    "SessionType": "Race",
                    "SessionLaps": "unlimited",
                    "SessionTime": "0.0000 sec",
                },
            ],
        },
        "qualify_results_info": None,
        "session_num": 0,
        "session_state": SessionState.racing,
        "session_time": 0.0,
        "session_time_total": 0.0,
        "session_time_remain": 0.0,
        "player_car_idx": 0,
        "is_on_track": True,
        "is_garage_visible": False,
        "car_idx_lap_dist_pct": [],
        "car_idx_est_time": [],
        "car_idx_on_pit_road": [],
        "car_idx_lap": [],
        "car_idx_position": [],
        "car_idx_class_position": [],
        "car_idx_last_lap_time": [],
        "car_idx_best_lap_time": [],
        "radio_transmit_car_idx": -1,
        "car_dist_ahead": 500000.0,
        "car_dist_behind": 500000.0,
        "car_left_right": CarLeftRight.clear,
        "throttle": 0.0,
        "brake": 0.0,
        "is_brake_abs_active": False,
        "gear": 0,
        "speed": 0.0,
        "cam_camera_state": CameraState.is_session_screen,
        "is_game_minimized": False,
        **overrides,
    }
    return IRSDKState(**values)


def make_session(**overrides) -> SessionContext:
    """
    A SessionContext of the race of make_state, without a lap limit; the
    overrides are named like its fields.
    """
    values = {
        "session_id": 1,
        "is_official": True,
        "session_num": 0,
        "current_session": {
            "SessionType": "Race",
            "SessionLaps": "unlimited",
            "SessionTime": "0.0000 sec",
        },
        "session_state": SessionState.racing,
        "session_time": 0.0,
        "session_time_total": 0.0,
        "session_time_remain": 0.0,
        **overrides,
    }
    return SessionContext(**values)


def make_irsdk(state: IRSDKState) -> MagicMock:
    """An IRSDKService connected to iRacing that reads the given state."""
    irsdk = MagicMock()
    irsdk.read_state.return_value = state
    return irsdk


def get_last_snapshot(service_class, states: list[IRSDKState]) -> dict:
    """
    Send the states to one service one by one and return its last snapshot.
    """
    irsdk = MagicMock()
    irsdk.read_state.side_effect = states
    service = service_class(irsdk)

    for _ in states:
        snapshot = service.get_snapshot()

    return snapshot
