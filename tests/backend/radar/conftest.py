import pytest

from backend.components.driver import DriverComponent
from backend.components.lap_distance import LapDistanceComponent
from backend.services.radar.service import RadarContext, RadarService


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
        "lap_dist_pct": mock_values.get_value("CarIdxLapDistPct"),
        "player_idx": mock_values.get_value("PlayerCarIdx"),
        "track_length_m": LapDistanceComponent.track_length_m(
            weekend_info["TrackLength"]
        ),
    }

    def _make_ctx(**overrides):
        data = {**defaults, **overrides}
        # Every car is a race car on the track, unless a test sets otherwise.
        cars = range(len(data["lap_dist_pct"]))
        data.setdefault("drivers", [{"CarIdx": idx, "CarIsPaceCar": 0} for idx in cars])
        data.setdefault("is_pitroad", [False for _ in cars])
        # Keyed by car index like RadarService._build_context() does.
        data["drivers"] = DriverComponent.race_drivers(data["drivers"])
        return RadarContext(**data)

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
        "DriverInfo": {"Drivers": [{"CarIdx": 0, "CarIsPaceCar": 0}, {"CarIdx": 1, "CarIsPaceCar": 0}]},
        "CarIdxLapDistPct": [0.50, 0.51],
        "CarIdxOnPitRoad": [False, False],
        "PlayerCarIdx": 0,
    }
    return irsdk_mock_factory(values)
