import pytest

from backend.services.base import BaseService


class StubService(BaseService):
    """
    The smallest service: BaseService is abstract and cannot be created.
    The tests replace its methods when they need other data.
    """

    def _build_context(self):
        return "context"

    def _build_snapshot(self, ctx):
        return {"status": "ok"}


@pytest.fixture
def mock_service(mock_irsdk_service) -> BaseService:
    """
    Returns an initialized StubService object with mocked irsdk.
    """
    return StubService(irsdk_service=mock_irsdk_service)
