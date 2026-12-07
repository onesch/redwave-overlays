from backend.components.driver import DriverComponent
from backend.components.lap_distance import LapDistanceComponent
from backend.components.lap_relation import LapRelationComponent
from backend.components.time_gap import TimeGapComponent
from backend.services.leaderboard.context import LeaderboardContext


# Rows of the leaderboard above and below the player.
NEIGHBORS_PER_SIDE = 3


class NeighborsService:
    """
    Cars around the player on the track, shown above and below the player.

    Cars of every class are chosen by the distance on the track, only the
    chosen ones are built by CarDataBuilder.
    """

    def __init__(self, builder):
        self.builder = builder
        self.time_gap = TimeGapComponent()

    def get_neighbors(self, player_idx, ctx) -> dict:
        """
        Return the closest cars ahead of and behind the player.

        Only NEIGHBORS_PER_SIDE cars on each side are built, the others are
        only compared by their distance gap.

        Examples:
            ```
            20 cars in the race, the player is one of them.

            collect  >>> 19 candidates {idx, gap_pct, gap_sec}
            sort     >>> 11 ahead, 8 behind, the closest first
            build    >>> 3 ahead + 3 behind, the other 13 cars are not built
            ```
        Args:
            player_idx: Car index of the player.
            ctx: Leaderboard context of the current snapshot.

        Returns:
            {"ahead": [...], "behind": [...]}, the car data of the neighbors,
                the closest first.
        """
        ahead, behind = self._collect_candidates(player_idx, ctx)
        ahead, behind = self._sort_candidates(ahead, behind)

        return {
            "ahead": self._build_neighbors(ahead[:NEIGHBORS_PER_SIDE], ctx),
            "behind": self._build_neighbors(behind[:NEIGHBORS_PER_SIDE], ctx),
        }

    def _collect_candidates(
        self,
        player_idx: int,
        ctx: LeaderboardContext,
    ) -> tuple[list[dict], list[dict]]:
        """
        Split the cars on the track into the cars ahead and behind the player.

        The pace car is skipped before the closest cars are chosen, so it
        never takes the row of a race car.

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
            Candidates ahead and behind the player, both empty when the
                player has no track data.
        """
        # Cars missing from the telemetry arrays have no track data.
        player = ctx.car_track_data.get(player_idx)
        if player is None:
            return [], []

        ahead = []
        behind = []

        for idx, driver in enumerate(ctx.drivers):
            if idx == player_idx:
                continue

            if DriverComponent.is_pace_car(driver):
                continue

            car = ctx.car_track_data.get(idx)
            if car is None:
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

    def _build_neighbors(
        self,
        candidates: list[dict],
        ctx: LeaderboardContext,
    ) -> list[dict]:
        """
        Build the car data of the chosen neighbors.

        The car data is extended with the lap relation and the time gap to
        the player. The distance gap only chooses the neighbors, it is not sent.

        Examples:
            ```
            {"idx": 4, "gap_pct": -0.12345, "gap_sec": -12.3456}

            >>> {**car data of car 4, "lap_relation": None, "gap_sec": 12.35}
            ```
        Args:
            candidates: Chosen candidates, the closest first.
            ctx: Leaderboard context of the current snapshot.

        Returns:
            Car data of the neighbors in the order of the candidates.
        """
        neighbors = []

        for candidate in candidates:
            idx = candidate["idx"]
            car_data = self.builder.build(idx, ctx)
            if not car_data:
                continue

            gap_sec = candidate["gap_sec"]

            # The side already tells the direction, the overlay shows the
            # absolute gap.
            neighbors.append({
                **car_data,
                "lap_relation": LapRelationComponent.relation(
                    ctx.lap_deltas.get(idx)
                ),
                "gap_sec": round(abs(gap_sec), 2) if gap_sec is not None else None,
            })

        return neighbors
