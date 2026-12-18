from abc import ABC, abstractmethod
from typing import Any


class BaseService(ABC):
    """
    Base service implementing the snapshot lifecycle.

    Template method pattern:
        - return an empty snapshot while iRacing is not connected
        - build context
        - build snapshot

    A service must implement _build_context and _build_snapshot, otherwise
    it cannot be created.
    """
    def __init__(self, irsdk_service):
        self.irsdk = irsdk_service

    def get_snapshot(self) -> dict[str, Any]:
        """
        Public entry point for retrieving service data.
        """
        connected, _ = self.irsdk._ensure_connected()
        if not connected:
            return self._empty_snapshot()

        ctx = self._build_context()
        snapshot = self._build_snapshot(ctx)
        snapshot["location"] = self.irsdk.get_car_location()
        return snapshot

    @abstractmethod
    def _build_context(self) -> Any:
        """
        Collect the session data.
        """

    @abstractmethod
    def _build_snapshot(self, ctx: Any) -> dict[str, Any]:
        """
        Build the snapshot using prepared context.
        """

    def _empty_snapshot(self) -> dict:
        """
        Return a default snapshot while iRacing is not connected.

        The frontend hides the overlay on a waiting snapshot without a
        location (BaseUpdater), so no feature data is sent with it.
        """
        return {"status": "waiting"}
