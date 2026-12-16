import pytest

from backend.services.base import BaseService, SessionStateContext
from car_factory import make_car, make_cars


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
def mock_service(mock_irsdk_service) -> BaseService:
    """
    Returns an initialized StubService object with mocked irsdk.
    """
    return StubService(irsdk_service=mock_irsdk_service)


@pytest.fixture
def mock_ctx() -> SessionStateContext:
    """
    Returns the SessionStateContext of a session with two cars.
    """
    return SessionStateContext(
        cars=make_cars(make_car(0, number="12"), make_car(1, number="8")),
        multiclass=False,
    )
