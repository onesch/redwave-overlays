import pytest

from backend.services.telemetry.context import TelemetryContext
from backend.services.telemetry.service import TelemetryService


@pytest.fixture
def mock_service(mock_values) -> TelemetryService:
    """
    Returns the TelemetryService initialized with mock values.
    """
    return TelemetryService(mock_values)


@pytest.fixture
def mock_ctx(mock_values) -> TelemetryContext:
    """
    Returns the TelemetryContext with mocked data from mock_values fixture.
    """
    defaults = {
        "throttle": mock_values.get_value("Throttle"),
        "brake": mock_values.get_value("Brake"),
        "gear": mock_values.get_value("Gear"),
        "speed_ms": mock_values.get_value("Speed"),
        "is_brake_abs": mock_values.get_value("BrakeABSactive"),
    }

    def _make_ctx(**overrides):
        data = {**defaults, **overrides}
        return TelemetryContext(**data)

    return _make_ctx


@pytest.fixture
def mock_values_dict() -> dict:
    """
    Return dictionary containing the data
    required for testing the TelemetryService.
    """
    return {
        "Throttle": 0.73,
        "Brake": 0.11,
        "Gear": 4,
        "Speed": 246.8,
        "BrakeABSactive": True,
        "WeekendInfo": {"SessionID": 1},
        "SessionNum": 0,
        "SessionTime": 100.0,
    }


@pytest.fixture
def mock_values(irsdk_mock_factory, mock_values_dict):
    """
    Returns the irsdk mock serving mock_values_dict.
    """
    return irsdk_mock_factory(mock_values_dict)
