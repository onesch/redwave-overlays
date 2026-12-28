from typing import Any

from backend.components.car import CarComponent
from backend.components.lap_distance import LapDistanceComponent
from backend.components.proximity import ProximityComponent
from backend.components.session import SessionComponent
from backend.services.base import BaseService
from backend.services.irsdk.state import IRSDKState
from backend.services.radar.context import RadarContext


class RadarService(BaseService):
    """Business logic service working with radar data."""

    def _build_context(self, state: IRSDKState) -> RadarContext | None:
        """
        Returns RadarContext with up-to-date radar data, None while the
        player is not in the driver list yet and in a lone qualify.
        Overridden method from BaseService.
        """
        cars = CarComponent.race_cars(
            drivers=state.driver_info["Drivers"],
            lap_dist_pcts=state.car_idx_lap_dist_pct,
            est_times=state.car_idx_est_time,
            on_pit_road=state.car_idx_on_pit_road,
        )
        session = SessionComponent.session(state)

        # Nothing to show without the player or in a lone qualify.
        if (
            state.player_car_idx not in cars
            or SessionComponent.is_lone_qualify(session)
        ):
            return None

        left_offset_ratio, right_offset_ratio = ProximityComponent.side_offsets(
            car_left_right=state.car_left_right,
            player=cars[state.player_car_idx],
            cars=cars,
            track_length_m=LapDistanceComponent.track_length_m(
                state.weekend_info["TrackLength"]
            ),
        )

        return RadarContext(
            ahead_severity=ProximityComponent.severity(state.car_dist_ahead),
            behind_severity=ProximityComponent.severity(state.car_dist_behind),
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
