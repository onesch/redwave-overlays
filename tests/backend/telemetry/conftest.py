import pytest
from typing import Callable

from backend.services.irsdk.state import IRSDKState
from backend.services.telemetry.context import TelemetryContext
from backend.services.telemetry.service import TelemetryService
from state_factory import make_irsdk, make_state


@pytest.fixture
def mock_state() -> Callable[..., IRSDKState]:
    """
    Returns a factory of the IRSDKState of the mocked snapshot: the player
    in 4th gear at 246.8 m/s, on the throttle 0.73 and the brake 0.11 with
    the ABS active, the session 0 at 100.0 s. The overrides are named like
    the IRSDKState fields.
    """

    def _make_state(**overrides) -> IRSDKState:
        values = {
            "weekend_info": {"SessionID": 1, "Official": 1},
            "session_num": 0,
            "session_time": 100.0,
            "throttle": 0.73,
            "brake": 0.11,
            "gear": 4,
            "speed": 246.8,
            "is_brake_abs_active": True,
            **overrides,
        }
        return make_state(**values)

    return _make_state


@pytest.fixture
def mock_service(mock_state) -> TelemetryService:
    """
    Returns the TelemetryService connected to the mocked snapshot.
    """
    return TelemetryService(make_irsdk(mock_state()))


@pytest.fixture
def mock_ctx() -> Callable[..., TelemetryContext]:
    """
    Returns a factory of the TelemetryContext of the mocked snapshot.
    """
    defaults = {
        "throttle": 0.73,
        "brake": 0.11,
        "gear": 4,
        "speed_ms": 246.8,
        "is_brake_abs_active": True,
    }

    def _make_ctx(**overrides):
        return TelemetryContext(**{**defaults, **overrides})

    return _make_ctx
