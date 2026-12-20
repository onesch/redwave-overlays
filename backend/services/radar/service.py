from typing import Any

from backend.components.car import CarComponent
from backend.components.lap_distance import LapDistanceComponent
from backend.components.proximity import ProximityComponent
from backend.services.base import BaseService
from backend.services.irsdk.state import IRSDKState
from backend.services.radar.context import RadarContext


class RadarService(BaseService):
    """Business logic service working with radar data."""

    def _build_context(self, state: IRSDKState | None = None) -> RadarContext:
        """
        Returns RadarContext with up-to-date radar data.
        Overridden method from BaseService.
        Still reads iRacing through self.irsdk, the state is not used yet.
        """
        weekend_info: dict[str, Any] = self.irsdk.get_value("WeekendInfo") or {}
        driver_info: dict[str, Any] = self.irsdk.get_value("DriverInfo") or {}

        cars = CarComponent.race_cars(
            drivers=driver_info.get("Drivers", []),
            lap_dist_pct=self.irsdk.get_value("CarIdxLapDistPct") or [],
            est_times=self.irsdk.get_value("CarIdxEstTime") or [],
            is_pitroad=self.irsdk.get_value("CarIdxOnPitRoad") or [],
        )
        left_offset_ratio, right_offset_ratio = ProximityComponent.side_offsets(
            car_left_right=self.irsdk.get_value("CarLeftRight"),
            player=cars[self.irsdk.get_value("PlayerCarIdx")],
            cars=cars,
            track_length_m=LapDistanceComponent.track_length_m(
                weekend_info["TrackLength"]
            ),
        )

        return RadarContext(
            ahead_severity=ProximityComponent.severity(
                self.irsdk.get_value("CarDistAhead")
            ),
            behind_severity=ProximityComponent.severity(
                self.irsdk.get_value("CarDistBehind")
            ),
            left_offset_ratio=left_offset_ratio,
            right_offset_ratio=right_offset_ratio,
        )

    def _build_snapshot(self, ctx: RadarContext) -> dict[str, Any]:
        """
        Generates the snapshot for the API.
        Overridden method from BaseService.
        """
        return {
            "ahead_severity": ctx.ahead_severity,
            "behind_severity": ctx.behind_severity,
            "left": self._build_side_data(ctx.left_offset_ratio),
            "right": self._build_side_data(ctx.right_offset_ratio),
        }

    @staticmethod
    def _build_side_data(offset_ratio: float | None) -> dict[str, float] | None:
        """
        Build the data of one side indicator.

        Examples:
            ```
            _build_side_data(0.5)   >>> {"offset_ratio": 0.5}
            _build_side_data(None)  >>> None    # no car on this side
            ```
        Args:
            offset_ratio: Offset of the car beside the player
                (see ProximityComponent.side_offsets), None without one.

        Returns:
            The indicator data, None for a side without a car.
        """
        if offset_ratio is None:
            return None

        return {"offset_ratio": offset_ratio}
