from typing import Any

from backend.components.car import CarComponent, CarContext
from backend.components.lap_distance import LapDistanceComponent
from backend.components.proximity import ProximityComponent
from backend.services.base import BaseService
from backend.services.radar.context import RadarContext

# Maximum longitudinal side offset represented by the radar indicator.
SIDE_WINDOW_M = 8.0


class RadarService(BaseService):
    """Business logic service working with radar data."""

    def _build_context(self) -> RadarContext:
        """
        Returns RadarContext with up-to-date radar data.
        Overridden method from BaseService.
        """
        weekend_info = self.irsdk.get_value("WeekendInfo") or {}
        driver_info = self.irsdk.get_value("DriverInfo") or {}
        dist_ahead: float = self.irsdk.get_value("CarDistAhead")
        dist_behind: float = self.irsdk.get_value("CarDistBehind")

        cars = CarComponent.race_cars(
            drivers=driver_info.get("Drivers", []),
            lap_dist_pct=self.irsdk.get_value("CarIdxLapDistPct") or [],
            est_times=self.irsdk.get_value("CarIdxEstTime") or [],
            is_pitroad=self.irsdk.get_value("CarIdxOnPitRoad") or [],
        )
        left_offset_ratio, right_offset_ratio = self._side_offsets(
            car_left_right=self.irsdk.get_value("CarLeftRight"),
            cars=cars,
            player_idx=self.irsdk.get_value("PlayerCarIdx"),
            track_length_m=LapDistanceComponent.track_length_m(
                weekend_info["TrackLength"]
            ),
        )

        # A car beside the player hides the cars ahead and behind.
        is_side_car = (
            left_offset_ratio is not None or right_offset_ratio is not None
        )
        ahead_m = self._shown_distance(dist_ahead, is_side_car)
        behind_m = self._shown_distance(dist_behind, is_side_car)

        return RadarContext(
            ahead_m=ahead_m,
            ahead_severity=ProximityComponent.severity(ahead_m),
            is_ahead_nearby=ProximityComponent.is_nearby(dist_ahead),
            behind_m=behind_m,
            behind_severity=ProximityComponent.severity(behind_m),
            is_behind_nearby=ProximityComponent.is_nearby(dist_behind),
            left_offset_ratio=left_offset_ratio,
            right_offset_ratio=right_offset_ratio,
        )

    def _build_snapshot(self, ctx: RadarContext) -> dict[str, Any]:
        """
        Generates the snapshot for the API.
        Overridden method from BaseService.
        """
        return {
            "status": "ok",
            "ahead_m": ctx.ahead_m,
            "ahead_severity": ctx.ahead_severity,
            "ahead_nearby": ctx.is_ahead_nearby,
            "behind_m": ctx.behind_m,
            "behind_severity": ctx.behind_severity,
            "behind_nearby": ctx.is_behind_nearby,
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
                (see _compute_side_offset), None without one.

        Returns:
            The indicator data, None for a side without a car.
        """
        if offset_ratio is None:
            return None

        return {"offset_ratio": offset_ratio}

    @staticmethod
    def _shown_distance(dist: float, is_side_car: bool) -> float | None:
        """
        Return the distance to a car ahead or behind to show on the radar.

        Examples:
            ```
            _shown_distance(5.0,  is_side_car=False) >>> 5.0
            _shown_distance(5.0,  is_side_car=True)  >>> None    # hidden by the side car
            _shown_distance(20.0, is_side_car=False) >>> None    # not nearby
            ```
        Args:
            dist: Distance in meters (CarDistAhead or CarDistBehind).
            is_side_car: Whether there is a car beside the player.

        Returns:
            The distance in meters, None when it is hidden or the car is not
                nearby (see ProximityComponent.is_nearby).
        """
        if is_side_car or not ProximityComponent.is_nearby(dist):
            return None

        return dist

    @classmethod
    def _side_offsets(
        cls,
        car_left_right: int,
        cars: dict[int, CarContext],
        player_idx: int,
        track_length_m: float,
    ) -> tuple[float | None, float | None]:
        """
        Return the offset of the car on the left and on the right.

        CarLeftRight tells on which sides of the player there are cars, the
        offset tells how far ahead or behind the closest of them is (see
        _compute_side_offset).

        Examples:
            ```
            The closest car is 4 m ahead:

            CarLeftRight.car_left       >>> (0.5, None)
            CarLeftRight.car_right      >>> (None, 0.5)
            CarLeftRight.car_left_right >>> (0.5, 0.5)
            CarLeftRight.clear          >>> (None, None)    # no car beside
            ```
        Args:
            car_left_right: Sides of the player with cars (CarLeftRight).
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            player_idx: Car index of the player.
            track_length_m: Track length in meters.

        Returns:
            The left and the right offset, None for a side without a car.
        """
        is_left = ProximityComponent.is_car_left(car_left_right)
        is_right = ProximityComponent.is_car_right(car_left_right)

        if not (is_left or is_right):
            return None, None

        offset_ratio = cls._compute_side_offset(cars, player_idx, track_length_m)

        return (
            offset_ratio if is_left else None,
            offset_ratio if is_right else None,
        )

    @staticmethod
    def _compute_side_offset(
        cars: dict[int, CarContext],
        player_idx: int,
        track_length_m: float,
    ) -> float | None:
        """
        Return how far ahead or behind the player the closest car is, as
        a part of SIDE_WINDOW_M.

        The distance gap to the closest car is converted from laps to meters
        by the track length, limited to SIDE_WINDOW_M in both directions and
        divided by it. The frontend moves the side indicator by this ratio.

        Examples:
            ```
            Track length 4000 m, SIDE_WINDOW_M = 8 m, player at 0.450:

            car at 0.451  >>> 0.5     # 0.001 * 4000 = 4 m, 4 / 8
            car at 0.449  >>> -0.5    # 4 m behind
            car at 0.455  >>> 1.0     # 20 m, limited to 8 m
            no other cars >>> None
            ```
        Args:
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            player_idx: Car index of the player.
            track_length_m: Track length in meters.

        Returns:
            The offset ratio from -1.0 to 1.0, positive when the car is
                ahead, negative when it is behind. None without a car on the
                player's side of the pit wall.
        """
        # The cars on the other side of the pit wall are never beside the
        # player, even with a close lap distance.
        player = cars[player_idx]
        side_dists = [
            car.lap_dist_pct
            for car in cars.values()
            if car.idx != player.idx
            and car.is_in_pitroad == player.is_in_pitroad
        ]

        delta_pct = LapDistanceComponent.closest_gap(
            player.lap_dist_pct,
            side_dists,
        )
        if delta_pct is None:
            return None

        offset_m = delta_pct * track_length_m

        # Do not allow offset_m to be less than -8 or greater than +8
        clamped = max(
            -SIDE_WINDOW_M,
            min(SIDE_WINDOW_M, offset_m),
        )

        return round(clamped / SIDE_WINDOW_M, 4)
