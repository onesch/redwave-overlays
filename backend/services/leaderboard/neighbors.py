from backend.components.car_class import CarClassComponent
from backend.components.lap_relation import LapRelationComponent
from backend.components.time_gap import TimeGapComponent
from backend.components.track_position import (
    CarPositionContext,
    TrackPositionComponent,
)
from backend.services.leaderboard.context import LeaderboardContext


# Rows of the leaderboard above and below the player.
NEIGHBORS_PER_SIDE = 3


class NeighborsService:
    """
    Service responsible for detecting cars around the player
    and preparing neighbor data for Leaderboard presentation.
    """

    def __init__(self, builder):
        self.builder = builder
        self.time_gap = TimeGapComponent()

    def get_neighbors(self, player_idx, ctx) -> dict:
        """
        Calculate and return cars surrounding the player.

        1. Collect all cars on the track, of every class, and split them
           into cars ahead and cars behind the player. Only the numbers
           needed for the choice are calculated here: the distance gap and
           the time gap.
        2. Sort cars by their physical distance from the player.
        3. Build the car data only for the closest NEIGHBORS_PER_SIDE cars
           on each side, the rows shown by the leaderboard.

        Example:

            20 cars in the race, the player is one of them.

            collect -> 19 candidates {idx, gap_pct, gap_sec}
            sort    -> 11 ahead (closest first), 8 behind (closest first)
            build   -> 3 ahead + 3 behind; the other 13 cars are not built

        Returns:
            {
                "ahead": [...],
                "behind": [...]
            }
        """
        ahead, behind = self._collect_candidates(player_idx, ctx)
        ahead, behind = self._sort_candidates(ahead, behind)

        player = ctx.car_positions.get(player_idx)
        return {
            "ahead": self._build_neighbors(ahead[:NEIGHBORS_PER_SIDE], player, ctx),
            "behind": self._build_neighbors(behind[:NEIGHBORS_PER_SIDE], player, ctx),
        }

    def _collect_candidates(
        self,
        player_idx: int,
        ctx: LeaderboardContext,
    ) -> tuple[list[dict], list[dict]]:
        """
        Collect cars around the player and group them by relative
        track position.

        The pace car is skipped here, before the closest cars are chosen,
        so it never takes a row of a race car.

        Returns:
            Candidates ahead and behind the player:
            {"idx": car index, "gap_pct": distance gap, "gap_sec": time gap}.
        """
        # Validate the player's required telemetry arrays.
        if not self._has_required_arrays(player_idx, ctx):
            return [], []

        player = ctx.car_positions.get(player_idx)
        if player is None:
            return [], []

        ahead = []
        behind = []

        # Collect valid cars around the player.
        for idx, driver in enumerate(ctx.drivers):
            if idx == player_idx:
                continue

            if CarClassComponent.is_pace_car(driver):
                continue

            if not self._has_required_arrays(idx, ctx):
                continue

            car = ctx.car_positions.get(idx)
            if car is None:
                continue

            # Skip cars off the track or level with the player.
            gap_pct = TrackPositionComponent.distance_gap(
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
        Sort neighboring cars by physical relative position.
        """
        ahead.sort(key=lambda x: x["gap_pct"])
        behind.sort(key=lambda x: x["gap_pct"], reverse=True)

        return ahead, behind

    def _build_neighbors(
        self,
        candidates: list[dict],
        player: CarPositionContext | None,
        ctx: LeaderboardContext,
    ) -> list[dict]:
        """
        Build the car data of the chosen neighbors for API/UI.

        The car data of CarDataBuilder is extended with the relation to the
        player: lap flags, same class and the absolute gaps, rounded.

        Example:

            candidate {"idx": 4, "gap_pct": -0.12345, "gap_sec": -12.3456}

            -> {**car data of car 4, "is_lap_ahead": False,
                "is_lap_behind": False, "same_class": True,
                "gap_pct": 0.1235, "gap_sec": 12.35}

        Args:
            candidates: Chosen candidates, closest first.
            player: Track position of the player's car.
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

            lap_delta = ctx.lap_deltas.get(idx)
            car = ctx.car_positions[idx]
            gap_sec = candidate["gap_sec"]

            neighbors.append({
                **car_data,
                "is_lap_ahead": LapRelationComponent.is_lap_ahead(lap_delta),
                "is_lap_behind": LapRelationComponent.is_lap_behind(lap_delta),
                "same_class": CarClassComponent.is_same_class(
                    player.class_id if player else None,
                    car.class_id,
                ),
                "gap_pct": round(abs(candidate["gap_pct"]), 4),
                "gap_sec": round(abs(gap_sec), 2) if gap_sec is not None else None,
            })

        return neighbors

    @staticmethod
    def _has_required_arrays(idx: int, ctx: LeaderboardContext) -> bool:
        """
        Validate that driver has all required telemetry arrays.

        A driver can exist in the session data but have incomplete telemetry.

        Required data:
            - lap distance;
            - lap count;
            - estimated time.

        Returns:
            True if driver data is complete enough for calculations.
        """
        return (
            0 <= idx < len(ctx.lap_dist_pct)
            and 0 <= idx < len(ctx.laps_started)
            and 0 <= idx < len(ctx.est_times)
        )
