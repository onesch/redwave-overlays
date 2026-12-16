from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class SessionStateContext:
    """
    Container with session-related telemetry data.

    Attributes:
        drivers (dict[int, dict]):
            Race drivers keyed by car index, without the pace car
            (see DriverComponent.race_drivers).
        positions (list[int]):
            Overall race positions by car index.
        class_positions (list[int]):
            Class positions by car index.
        lap_dist_pct (list[float]):
            Lap distance percentage for each car.
        is_pitroad (list[bool]):
            Whether the car is currently on pit road.
        multiclass (bool):
            Whether the session contains multiple car classes.

    Used by BaseService implementations to pass pre-fetched,
    consistent data into snapshot builders.
    """
    drivers: dict[int, dict]
    positions: list[int]
    class_positions: list[int]
    lap_dist_pct: list[float]
    is_pitroad: list[bool]
    multiclass: bool


class BaseCarBuilder:
    """
    Base builder responsible for constructing per-car data
    from a SessionStateContext.

    Intended to be subclassed by services that require
    additional car-specific fields.
    """
    def build(self, idx: int, ctx: SessionStateContext) -> dict:
        """
        Build a base representation of a car.
        """
        driver = ctx.drivers[idx]

        return {
            "car_idx": idx,
            "car_number": driver.get("CarNumber"),
            "lap_dist_pct": ctx.lap_dist_pct[idx],
            "is_in_pitroad": ctx.is_pitroad[idx],
        }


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
    def __init__(self, irsdk_service, builder: BaseCarBuilder | None):
        self.irsdk = irsdk_service
        self.builder = builder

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
