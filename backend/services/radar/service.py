from typing import Any

from backend.components.driver import DriverComponent
from backend.components.lap_distance import LapDistanceComponent
from backend.components.proximity import ProximityComponent
from backend.services.base import BaseService
from backend.services.radar.context import RadarContext
from backend.services.radar.constants import (
    SIDE_WINDOW_M,
    CLR_LEFT,
    CLR_TWO_LEFT,
    CLR_BOTH,
    CLR_RIGHT,
    CLR_TWO_RIGHT,
)


class RadarService(BaseService):
    """Business logic service working with radar data."""

    def __init__(self, irsdk_service):
        super().__init__(irsdk_service, builder=None)

    def _build_context(self) -> RadarContext | None:
        """
        Returns RadarContext with up-to-date radar telemetry.
        Overridden method from BaseService.
        """
        car_left_right = self.irsdk.get_value("CarLeftRight")
        if car_left_right is None:
            return None

        weekend_info = self.irsdk.get_value("WeekendInfo") or {}
        driver_info = self.irsdk.get_value("DriverInfo") or {}

        return RadarContext(
            player_idx=self.irsdk.get_value("PlayerCarIdx"),
            drivers=driver_info.get("Drivers", []),
            is_pitroad=self.irsdk.get_value("CarIdxOnPitRoad") or [],
            dist_ahead=self.irsdk.get_value("CarDistAhead"),
            dist_behind=self.irsdk.get_value("CarDistBehind"),
            car_left_right=car_left_right,
            lap_dist_pct=self.irsdk.get_value("CarIdxLapDistPct") or [],
            track_length_m=LapDistanceComponent.track_length_m(
                weekend_info.get("TrackLength")
            ),
        )

    def _build_snapshot(
        self,
        ctx: RadarContext,
    ) -> dict[str, Any]:
        """
        Generates the snapshot for the API.
        Overridden method from BaseService.
        """
        left_data, right_data = self._build_side_data(ctx)

        suppress_ahead = (
            left_data is not None or right_data is not None
        )

        dist_ahead = None if suppress_ahead else ctx.dist_ahead
        dist_behind = None if suppress_ahead else ctx.dist_behind

        if not ProximityComponent.is_nearby(dist_ahead):
            dist_ahead = None
        if not ProximityComponent.is_nearby(dist_behind):
            dist_behind = None

        return {
            "status": "ok",
            "ahead_m": dist_ahead,
            "ahead_severity": ProximityComponent.severity(dist_ahead),
            "ahead_nearby": ProximityComponent.is_nearby(ctx.dist_ahead),
            "behind_m": dist_behind,
            "behind_severity": ProximityComponent.severity(dist_behind),
            "behind_nearby": ProximityComponent.is_nearby(ctx.dist_behind),
            "left": left_data,
            "right": right_data,
        }

    def _build_side_data(
        self, ctx: RadarContext,
    ) -> tuple[dict | None, dict | None]:
        """
        Returns data for left and right side indicators
        based on radar context.
        """
        left_present = ctx.car_left_right in (
            CLR_LEFT,
            CLR_TWO_LEFT,
            CLR_BOTH,
        )
        right_present = ctx.car_left_right in (
            CLR_RIGHT,
            CLR_TWO_RIGHT,
            CLR_BOTH,
        )
        left_data = None
        right_data = None

        # Note: When both sides are present,
        # _compute_side_offset is called twice.
        # This is intentional because offset is
        # ignored on the frontend when bothSides is true.

        if left_present:
            left_data = self._compute_side_offset(ctx)

        if right_present:
            right_data = self._compute_side_offset(ctx)

        return left_data, right_data

    def _compute_side_offset(self, ctx: RadarContext) -> dict | None:
        """
        Computes the normalized longitudinal offset of the closest side car.

        The lap distance percentage is first converted to a physical
        distance in meters using the current track length. The distance
        is then clamped to SIDE_WINDOW_M and normalized to the [-1, 1]
        range for frontend positioning.

        Example:

            Track length = 4000 m
            Player = 0.45
            Other car = 0.452

            delta_pct = 0.002
            offset_m = 0.002 * 4000 = 8 m

            clamped = 8 m
            offset_ratio = 8 / 8 = 1.0

        Result:

            {"offset_ratio": 1.0}
        """
        if ctx.track_length_m is None:
            return None

        # The pace car and the cars on the other side of the pit wall are
        # never beside the player, even with a close lap distance.
        player_on_pitroad = ctx.is_pitroad[ctx.player_idx]
        side_dists = [
            ctx.lap_dist_pct[idx]
            for idx, driver in enumerate(ctx.drivers)
            if idx != ctx.player_idx
            and ctx.is_pitroad[idx] == player_on_pitroad
            and not DriverComponent.is_pace_car(driver)
        ]

        delta_pct = LapDistanceComponent.closest_gap(
            ctx.lap_dist_pct[ctx.player_idx],
            side_dists,
        )
        if delta_pct is None:
            return None

        offset_m = delta_pct * ctx.track_length_m

        # Do not allow offset_m to be less than -8 or greater than +8
        clamped = max(
            -SIDE_WINDOW_M,
            min(SIDE_WINDOW_M, offset_m),
        )

        offset_ratio = clamped / SIDE_WINDOW_M

        return {
            "offset_ratio": round(offset_ratio, 4),
        }
