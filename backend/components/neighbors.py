from dataclasses import dataclass

from backend.components.car import CarContext
from backend.components.lap_distance import LapDistanceComponent
from backend.components.time_gap import TimeGapComponent
from backend.components.track_time_line import TrackTimeLineComponent


@dataclass(frozen=True)
class NeighborContext:
    """
    One car near the player on the track and its gaps to the player.

    Built by NeighborsComponent. The car itself is read by `idx` from the
    cars of the snapshot (see CarComponent.race_cars).

    Examples:
        ```
        Lap of 230.0 s, the player at 0.50 and car 5 at 0.40:

        NeighborContext(idx=5, gap_pct=-0.1, gap_sec=-23.0)
        ```
    Attributes:
        idx (int):
            Car index of the car (CarIdx).
        gap_pct (float):
            Distance gap from the player in laps, positive when the car is
            ahead (see LapDistanceComponent.distance_gap).
        gap_sec (float | None):
            Time gap from the player in seconds, positive when the car is
            ahead, None when it is unknown (see TimeGapComponent.time_gap).
    """

    idx: int
    gap_pct: float
    gap_sec: float | None


class NeighborsComponent:
    """
    Cars around the player on the track: the closest cars ahead and behind.

    Cars of every class are compared, by their distance on the track.
    """

    @classmethod
    def closest(
        cls,
        player: CarContext,
        cars: dict[int, CarContext],
        time_line: TrackTimeLineComponent,
        per_side: int,
    ) -> tuple[list[NeighborContext], list[NeighborContext]]:
        """
        Return the closest cars ahead of and behind the player.

        Examples:
            ```
            20 cars in the race, the player is one of them, per_side = 3.

            collect  >>> 11 ahead, 8 behind
            sort     >>> the closest first
            choose   >>> 3 ahead, 3 behind
            ```
        Args:
            player: Car of the player.
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            time_line: Time line of the player's car, for the time gaps.
            per_side: How many cars to return on each side at most.

        Returns:
            Neighbors ahead and behind, the closest first.
        """
        ahead, behind = cls._collect(player, cars, time_line)

        ahead.sort(key=lambda neighbor: neighbor.gap_pct)
        behind.sort(key=lambda neighbor: neighbor.gap_pct, reverse=True)

        return ahead[:per_side], behind[:per_side]

    @staticmethod
    def _collect(
        player: CarContext,
        cars: dict[int, CarContext],
        time_line: TrackTimeLineComponent,
    ) -> tuple[list[NeighborContext], list[NeighborContext]]:
        """
        Split the cars on the track into the cars ahead and behind the player.

        The cars off the track and the cars level with the player are skipped.

        Examples:
            ```
            Lap of 230.0 s. Player at 0.50, car 3 at 0.62, car 5 at 0.40,
            car 7 off the track.

            >>> ahead  [NeighborContext(idx=3, gap_pct=0.12, gap_sec=27.6)]
                behind [NeighborContext(idx=5, gap_pct=-0.1, gap_sec=-23.0)]
            ```
        Args:
            player: Car of the player.
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            time_line: Time line of the player's car, for the time gaps.

        Returns:
            Neighbors ahead and behind, in the order of the cars.
        """
        ahead = []
        behind = []

        for idx, car in cars.items():
            if idx == player.idx:
                continue

            # Skip cars off the track or level with the player.
            gap_pct = LapDistanceComponent.distance_gap(
                player.lap_dist_pct,
                car.lap_dist_pct,
            )
            if gap_pct is None or gap_pct == 0:
                continue

            neighbor = NeighborContext(
                idx=idx,
                gap_pct=gap_pct,
                gap_sec=TimeGapComponent.time_gap(player, car, time_line),
            )
            side = ahead if gap_pct > 0 else behind
            side.append(neighbor)

        return ahead, behind
