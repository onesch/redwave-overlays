import pytest

from backend.components.lap_distance import LapDistanceComponent
from backend.services.radar.service import RadarContext, RadarService
from car_factory import make_car, make_cars, make_driver


@pytest.fixture
def mock_service(mock_values) -> RadarService:
    """
    Returns the RadarService initialized with mock values.
    """
    return RadarService(mock_values)


@pytest.fixture
def mock_ctx(mock_values: dict) -> RadarContext:
    """
    Returns the RadarContext with mocked data from mock_values fixture.
    """
    weekend_info = mock_values.get_value("WeekendInfo") or {}

    defaults = {
        "dist_ahead": mock_values.get_value("CarDistAhead"),
        "dist_behind": mock_values.get_value("CarDistBehind"),
        "car_left_right": mock_values.get_value("CarLeftRight"),
        "cars": make_cars(
            make_car(0, lap_dist_pct=0.50),
            make_car(1, lap_dist_pct=0.51),
        ),
        "player_idx": mock_values.get_value("PlayerCarIdx"),
        "track_length_m": LapDistanceComponent.track_length_m(
            weekend_info["TrackLength"]
        ),
    }

    def _make_ctx(**overrides):
        return RadarContext(**{**defaults, **overrides})

    return _make_ctx


@pytest.fixture
def mock_values(irsdk_mock_factory) -> dict:
    """
    Return dictionary containing the data
    required for testing the RadarService.
    """
    values = {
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
    return irsdk_mock_factory(values)
