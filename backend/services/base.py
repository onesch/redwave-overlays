from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from backend.components.car import CarContext


@dataclass
class SessionStateContext:
    """
    Container with session-related telemetry data.

    Attributes:
        cars (dict[int, CarContext]):
            Race cars keyed by car index, without the pace car
            (see CarComponent.race_cars).
        multiclass (bool):
            Whether the session contains multiple car classes.

    Used by BaseService implementations to pass pre-fetched,
    consistent data into the snapshot.
    """
    cars: dict[int, CarContext]
    multiclass: bool


class BaseService(ABC):
    """
    Base service implementing the snapshot lifecycle.

    Template method pattern:
        - build context
        - build snapshot
        - return empty snapshot if context is unavailable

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
        if not ctx:
            return self._empty_snapshot()

        snapshot = self._build_snapshot(ctx)
        snapshot["location"] = self.irsdk.get_car_location()
        return snapshot

    @abstractmethod
    def _build_context(self) -> Any | None:
        """
        Collect the session data, None when it is unavailable.
        """

    @abstractmethod
    def _build_snapshot(self, ctx: Any) -> dict[str, Any]:
        """
        Build the snapshot using prepared context.
        """

    def _empty_snapshot(self) -> dict:
        """
        Return a default snapshot when data is unavailable.

        The frontend hides the overlay on a waiting snapshot without a
        location (BaseUpdater), so no feature data is sent with it.
        """
        return {"status": "waiting"}
