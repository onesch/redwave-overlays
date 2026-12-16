from backend.components.lap_distance import LapDistanceComponent
from backend.components.time_gap import TimeGapComponent
from backend.services.leaderboard.context import LeaderboardContext


# Rows of the leaderboard above and below the player.
NEIGHBORS_PER_SIDE = 3


class NeighborsService:
    """
    Cars around the player on the track, shown above and below the player.

    Only chooses the cars, of every class, by the distance on the track. The
    rows of the chosen cars are built by LeaderboardService.
    """

    def __init__(self):
        self.time_gap = TimeGapComponent()

    def get_neighbors(
        self,
        player_idx: int,
        ctx: LeaderboardContext,
    ) -> tuple[list[dict], list[dict]]:
        """
        Return the closest cars ahead of and behind the player.

        At most NEIGHBORS_PER_SIDE cars are chosen on each side.

        Examples:
            ```
            20 cars in the race, the player is one of them.

            collect  >>> 19 candidates {idx, gap_pct, gap_sec}
            sort     >>> 11 ahead, 8 behind, the closest first
            choose   >>> 3 ahead, 3 behind
            ```
        Args:
            player_idx: Car index of the player.
            ctx: Leaderboard context of the current snapshot.

        Returns:
            Neighbors ahead and behind as {idx, gap_pct, gap_sec}, the closest
                first.
        """
        ahead, behind = self._collect_candidates(player_idx, ctx)
        ahead, behind = self._sort_candidates(ahead, behind)

        return ahead[:NEIGHBORS_PER_SIDE], behind[:NEIGHBORS_PER_SIDE]

    def _collect_candidates(
        self,
        player_idx: int,
        ctx: LeaderboardContext,
    ) -> tuple[list[dict], list[dict]]:
        """
        Split the cars on the track into the cars ahead and behind the player.

        Only the race cars are compared, the pace car is not among them,
        so it never takes the row of a race car.

        Examples:
            ```
            Lap of 230.0 s. Player at 0.50, car 3 at 0.62, car 5 at 0.40,
            car 7 off the track.

            >>> ahead  [{"idx": 3, "gap_pct": 0.12, "gap_sec": 27.6}]
                behind [{"idx": 5, "gap_pct": -0.1, "gap_sec": -23.0}]
            ```
        Args:
            player_idx: Car index of the player.
            ctx: Leaderboard context of the current snapshot.

        Returns:
            Candidates ahead and behind the player.
        """
        player = ctx.cars[player_idx]

        ahead = []
        behind = []

        for idx, car in ctx.cars.items():
            if idx == player_idx:
                continue

            # Skip cars off the track or level with the player.
            gap_pct = LapDistanceComponent.distance_gap(
                player.lap_dist_pct,
                car.lap_dist_pct,
            )

            if gap_pct is None or gap_pct == 0:
                continue

            candidate = {
                "idx": idx,
                "gap_pct": gap_pct,
                "gap_sec": self.time_gap.time_gap(player, car, ctx.track_time_line),
            }
            target = ahead if gap_pct > 0 else behind
            target.append(candidate)

        return ahead, behind

    @staticmethod
    def _sort_candidates(
        ahead: list[dict],
        behind: list[dict],
    ) -> tuple[list[dict], list[dict]]:
        """
        Sort the candidates by their distance from the player, the closest first.

        Examples:
            ```
            ahead  gap_pct [0.3, 0.1]    >>> [0.1, 0.3]
            behind gap_pct [-0.3, -0.1]  >>> [-0.1, -0.3]
            ```
        Args:
            ahead: Candidates ahead of the player (see _collect_candidates).
            behind: Candidates behind the player.

        Returns:
            The same lists, sorted in place.
        """
        ahead.sort(key=lambda x: x["gap_pct"])
        behind.sort(key=lambda x: x["gap_pct"], reverse=True)

        return ahead, behind
