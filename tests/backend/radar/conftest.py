import pytest
from typing import Callable

from backend.services.irsdk.state import IRSDKState
from backend.services.radar.service import RadarContext, RadarService
from car_factory import make_driver
from state_factory import make_irsdk, make_state


@pytest.fixture
def mock_state() -> Callable[..., IRSDKState]:
    """
    Returns a factory of the IRSDKState of the mocked snapshot: the player
    (car 0) at 0.50 and car 1 at 0.51 on a 3992.7 m track, a car 5 m ahead
    and a car 6 m behind, nothing beside the player. The overrides are named
    like the IRSDKState fields.
    """

    def _make_state(**overrides) -> IRSDKState:
        values = {
            "driver_info": {"Drivers": [make_driver(0), make_driver(1)]},
            "weekend_info": {
                "SessionID": 1,
                "Official": 1,
                "TrackLength": "3.9927 km",
            },
            "player_car_idx": 0,
            "car_idx_lap_dist_pct": [0.50, 0.51],
            "car_idx_est_time": [50.0, 51.0],
            "car_idx_on_pit_road": [False, False],
            "car_dist_ahead": 5.0,
            "car_dist_behind": 6.0,
            **overrides,
        }
        return make_state(**values)

    return _make_state


@pytest.fixture
def mock_service(mock_state) -> RadarService:
    """
    Returns the RadarService connected to the mocked snapshot.
    """
    return RadarService(make_irsdk(mock_state()))


@pytest.fixture
def mock_ctx() -> Callable[..., RadarContext]:
    """
    Returns a factory of the RadarContext of the mocked snapshot.
    """
    defaults = {
        "ahead_severity": "warning",
        "behind_severity": "warning",
        "left_offset_ratio": None,
        "right_offset_ratio": None,
    }

    def _make_ctx(**overrides):
        return RadarContext(**{**defaults, **overrides})

    return _make_ctx
