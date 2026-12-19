import pytest

from backend.services.radar.service import RadarContext, RadarService
from car_factory import make_driver


@pytest.fixture
def mock_service(mock_values) -> RadarService:
    """
    Returns the RadarService initialized with mock values.
    """
    return RadarService(mock_values)


@pytest.fixture
def mock_ctx() -> RadarContext:
    """
    Returns the RadarContext of the mocked snapshot: a car 5 m ahead and
    a car 6 m behind, nothing beside the player.
    """
    defaults = {
        "ahead_m": 5.0,
        "ahead_severity": "warning",
        "is_ahead_nearby": True,
        "behind_m": 6.0,
        "behind_severity": "warning",
        "is_behind_nearby": True,
        "left_offset_ratio": None,
        "right_offset_ratio": None,
    }

    def _make_ctx(**overrides):
        return RadarContext(**{**defaults, **overrides})

    return _make_ctx


@pytest.fixture
def mock_values_dict() -> dict:
    """
    Return dictionary containing the data
    required for testing the RadarService.
    """
    return {
        "WeekendInfo": {"TrackLength": "3.9927 km"},
        "CarDistAhead": 5.0,
        "CarDistBehind": 6.0,
        "CarLeftRight": 0,
        "DriverInfo": {"Drivers": [make_driver(0), make_driver(1)]},
        "CarIdxLapDistPct": [0.50, 0.51],
        "CarIdxEstTime": [50.0, 51.0],
        "CarIdxOnPitRoad": [False, False],
        "PlayerCarIdx": 0,
    }


@pytest.fixture
def mock_values(irsdk_mock_factory, mock_values_dict):
    """
    Returns the irsdk mock serving mock_values_dict.
    """
    return irsdk_mock_factory(mock_values_dict)
