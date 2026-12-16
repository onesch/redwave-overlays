import pytest

from backend.components.driver import DriverComponent
from backend.services.base import (
    BaseCarBuilder,
    BaseService,
    SessionStateContext,
)


class StubService(BaseService):
    """
    The smallest service: BaseService is abstract and cannot be created.
    The tests replace its methods when they need other data.
    """

    def _build_context(self):
        return None

    def _build_snapshot(self, ctx):
        return {"status": "ok"}


@pytest.fixture
def mock_service(mock_builder, mock_irsdk_service) -> BaseService:
    """
    Returns an initialized StubService object
    with real builder and mocked irsdk.
    """
    return StubService(
        irsdk_service=mock_irsdk_service,
        builder=mock_builder,
    )


@pytest.fixture
def mock_builder() -> BaseCarBuilder:
    """
    Returns an initialized BaseCarBuilder object.
    """

    return BaseCarBuilder()


@pytest.fixture
def mock_ctx():
    """
    Factory for creating SessionStateContext instances.
    """

    defaults = {
        "drivers": [
            {"CarIdx": 0, "CarIsPaceCar": 0, "UserName": "Driver1", "CarNumber": "12"},
            {"CarIdx": 1, "CarIsPaceCar": 0, "UserName": "Driver2", "CarNumber": "8"},
        ],
        "positions": [1, 2],
        "class_positions": [0, 1],
        "lap_dist_pct": [0.3, 0.6],
        "is_pitroad": [False, True],
        "multiclass": False,
    }

    def _make_ctx(**overrides):
        data = {**defaults, **overrides}
        # Keyed by car index like the services do.
        data["drivers"] = DriverComponent.race_drivers(data["drivers"])
        return SessionStateContext(**data)

    return _make_ctx
