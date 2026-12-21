from typing import Literal

from irsdk import CarLeftRight

from backend.components.car import CarContext
from backend.components.lap_distance import LapDistanceComponent

# Distance in meters at which a car ahead or behind is a danger or warning.
DANGER_M = 4.5
WARNING_M = 6.5
# Maximum distance in meters at which a car ahead or behind is shown.
MAX_SHOW_DIST_M = 15.0
# Maximum distance in meters ahead or behind at which a car beside the
# player is shown on the side indicator.
SIDE_WINDOW_M = 8.0


class ProximityComponent:
    """
    Proximity of the cars around the player: whether a car ahead or behind
    is close enough to show and how dangerous it is, whether there is a car
    on the left or on the right and how far ahead or behind it is.

    Takes the distances iRacing sends in CarDistAhead and CarDistBehind and
    the sides it sends in CarLeftRight. CarLeftRight does not tell where the
    car beside is, so its offset is found by the lap distances of the cars.
    """

    @staticmethod
    def is_nearby(dist_m: float) -> bool:
        """
        Return whether a car is close enough to show on the radar.

        Examples:
            ```
            is_nearby(10.0) >>> True
            is_nearby(15.0) >>> True     # MAX_SHOW_DIST_M is included
            is_nearby(15.1) >>> False
            is_nearby(-1.0) >>> False
            ```
        Args:
            dist_m: Distance to the car in meters.

        Returns:
            True when the distance is between 0 and MAX_SHOW_DIST_M meters.
        """
        return 0 <= dist_m <= MAX_SHOW_DIST_M

    @classmethod
    def severity(cls, dist_m: float) -> str | None:
        """
        Return the severity of a car ahead or behind.

        Examples:
            ```
            severity(4.0)  >>> "danger"     # within DANGER_M
            severity(5.0)  >>> "warning"    # within WARNING_M
            severity(10.0) >>> "clear"
            severity(20.0) >>> None         # beyond MAX_SHOW_DIST_M
            ```
        Args:
            dist_m: Distance to the car in meters (CarDistAhead or
                CarDistBehind).

        Returns:
            "danger", "warning" or "clear", None when the car is not nearby.
        """
        if not cls.is_nearby(dist_m):
            return None

        if dist_m <= DANGER_M:
            return "danger"

        if dist_m <= WARNING_M:
            return "warning"

        return "clear"

    @classmethod
    def side_offsets(
        cls,
        car_left_right: int,
        player: CarContext,
        cars: dict[int, CarContext],
        track_length_m: float,
    ) -> tuple[float | None, float | None]:
        """
        Return the offset of the car on the left and of the car on the right.

        CarLeftRight tells on which sides of the player there are cars (see
        _car_sides), the offset tells how far ahead or behind the closest of
        them is (see _side_offset). With cars on both sides both get the same
        offset.

        Examples:
            ```
            The closest car is 4 m ahead:

            side_offsets(CarLeftRight.car_left, ...)       >>> (0.5, None)
            side_offsets(CarLeftRight.car_right, ...)      >>> (None, 0.5)
            side_offsets(CarLeftRight.car_left_right, ...) >>> (0.5, 0.5)
            side_offsets(CarLeftRight.clear, ...)          >>> (None, None)
            ```
        Args:
            car_left_right: Sides of the player with cars (CarLeftRight).
            player: Car of the player.
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            track_length_m: Track length in meters.

        Returns:
            The left and the right offset ratio, None for a side without
                a car.
        """
        sides = cls._car_sides(car_left_right)

        if not sides:
            return None, None

        offset_ratio = cls._side_offset(player, cars, track_length_m)

        return (
            offset_ratio if "left" in sides else None,
            offset_ratio if "right" in sides else None,
        )

    @staticmethod
    def _car_sides(car_left_right: int) -> set[Literal["left", "right"]]:
        """
        Return the sides of the player with cars.

        Examples:
            ```
            _car_sides(CarLeftRight.car_left)       >>> {"left"}
            _car_sides(CarLeftRight.two_cars_right) >>> {"right"}
            _car_sides(CarLeftRight.car_left_right) >>> {"left", "right"}
            _car_sides(CarLeftRight.clear)          >>> set()    # no cars around
            ```
        Args:
            car_left_right: Sides of the player with cars (CarLeftRight).

        Returns:
            "left" and "right" for the sides with one or two cars, an empty
                set without cars beside the player.
        """
        sides: set[Literal["left", "right"]] = set()

        if car_left_right in (
            CarLeftRight.car_left,
            CarLeftRight.two_cars_left,
            CarLeftRight.car_left_right,
        ):
            sides.add("left")

        if car_left_right in (
            CarLeftRight.car_right,
            CarLeftRight.two_cars_right,
            CarLeftRight.car_left_right,
        ):
            sides.add("right")

        return sides

    @staticmethod
    def _side_offset(
        player: CarContext,
        cars: dict[int, CarContext],
        track_length_m: float,
    ) -> float | None:
        """
        Return how far ahead or behind the player the closest car is, as
        a part of SIDE_WINDOW_M.

        The distance gap to the closest car is converted from laps to meters
        by the track length, limited to SIDE_WINDOW_M in both directions and
        divided by it. The frontend moves the side indicator by this ratio.
        The cars on the other side of the pit wall are never beside the
        player, even with a close lap distance.

        Examples:
            ```
            Track length 4000 m, SIDE_WINDOW_M = 8 m, player at 0.450:

            car at 0.451  >>> 0.5     # 0.001 * 4000 = 4 m, 4 / 8
            car at 0.449  >>> -0.5    # 4 m behind
            car at 0.455  >>> 1.0     # 20 m, limited to 8 m
            no other cars >>> None
            ```
        Args:
            player: Car of the player.
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            track_length_m: Track length in meters.

        Returns:
            The offset ratio from -1.0 to 1.0, positive when the car is
                ahead, negative when it is behind. None without a car on the
                player's side of the pit wall.
        """
        side_dists = [
            car.lap_dist_pct
            for car in cars.values()
            if car.idx != player.idx
            and car.is_on_pit_road == player.is_on_pit_road
        ]

        delta_pct = LapDistanceComponent.closest_gap(
            player.lap_dist_pct,
            side_dists,
        )
        if delta_pct is None:
            return None

        offset_m = delta_pct * track_length_m
        clamped_m = max(-SIDE_WINDOW_M, min(SIDE_WINDOW_M, offset_m))

        return round(clamped_m / SIDE_WINDOW_M, 4)
