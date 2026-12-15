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

    def _build_context(self) -> RadarContext:
        """
        Returns RadarContext with up-to-date radar telemetry.
        Overridden method from BaseService.
        """
        weekend_info = self.irsdk.get_value("WeekendInfo") or {}
        driver_info = self.irsdk.get_value("DriverInfo") or {}

        return RadarContext(
            player_idx=self.irsdk.get_value("PlayerCarIdx"),
            drivers=DriverComponent.race_drivers(driver_info.get("Drivers", [])),
            is_pitroad=self.irsdk.get_value("CarIdxOnPitRoad") or [],
            dist_ahead=self.irsdk.get_value("CarDistAhead"),
            dist_behind=self.irsdk.get_value("CarDistBehind"),
            car_left_right=self.irsdk.get_value("CarLeftRight"),
            lap_dist_pct=self.irsdk.get_value("CarIdxLapDistPct") or [],
            track_length_m=LapDistanceComponent.track_length_m(
                weekend_info["TrackLength"]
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
        Return the data of the left and right side indicators.

        CarLeftRight tells on which sides of the player there are cars, the
        offset tells how far ahead or behind the closest of them is (see
        _compute_side_offset).

        Examples:
            ```
            The closest car is 4 m ahead:

            CarLeftRight = CLR_LEFT   >>> ({"offset_ratio": 0.5}, None)
            CarLeftRight = CLR_RIGHT  >>> (None, {"offset_ratio": 0.5})
            CarLeftRight = CLR_BOTH   >>> ({"offset_ratio": 0.5}, {"offset_ratio": 0.5})

            No car beside the player  >>> (None, None)
            ```
        Args:
            ctx: Radar telemetry of the current snapshot.

        Returns:
            The left and the right indicator data, None for a side without
                a car.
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
        if not (left_present or right_present):
            return None, None

        offset = self._compute_side_offset(ctx)

        return (
            offset if left_present else None,
            offset if right_present else None,
        )

    def _compute_side_offset(self, ctx: RadarContext) -> dict | None:
        """
        Return how far ahead or behind the player the closest car is, as
        a part of SIDE_WINDOW_M.

        The distance gap to the closest car is converted from laps to meters
        by the track length, limited to SIDE_WINDOW_M in both directions and
        divided by it. The frontend moves the side indicator by this ratio.

        Examples:
            ```
            Track length 4000 m, SIDE_WINDOW_M = 8 m, player at 0.450:

            car at 0.451  >>> {"offset_ratio": 0.5}   # 0.001 * 4000 = 4 m, 4 / 8
            car at 0.449  >>> {"offset_ratio": -0.5}  # 4 m behind
            car at 0.455  >>> {"offset_ratio": 1.0}   # 20 m, limited to 8 m
            no other cars >>> None
            ```
        Args:
            ctx: Radar telemetry of the current snapshot.

        Returns:
            The offset_ratio from -1.0 to 1.0, positive when the car is ahead,
                negative when it is behind. None without a car on the
                player's side of the pit wall.
        """
        # The cars on the other side of the pit wall are never beside the
        # player, even with a close lap distance.
        player_on_pitroad = ctx.is_pitroad[ctx.player_idx]
        side_dists = [
            ctx.lap_dist_pct[idx]
            for idx in ctx.drivers
            if idx != ctx.player_idx
            and ctx.is_pitroad[idx] == player_on_pitroad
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
