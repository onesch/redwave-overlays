from typing import Literal, Sequence

from backend.components.lap_distance import LapDistanceComponent


class LapRelationComponent:
    """
    Calculates how many whole laps each car is ahead of or behind the
    reference car (usually the player), relative to where the cars are on
    the track.

    The lap relation answers "is this car near me on the track racing on my
    lap, or is it lapping me / being lapped by me". It is not the laps down
    in the standings: a car physically behind the reference car can be
    a lap ahead (the leader catching up to lap it).
    """

    @staticmethod
    def normalize_laps(raw_laps: list[int]) -> list[int]:
        """
        Return the lap counts by car index with -1 replaced by 0.

        iRacing sends -1 in CarIdxLap for a car that is not in the session
        world; it counts as on lap 0. A car that is not on the track is left
        out of the lap relations by its lap distance (see compute).

        Examples:
            ```
            normalize_laps([5, -1, 3])  >>> [5, 0, 3]
            ```
        Args:
            raw_laps: Lap counts by car index (CarIdxLap).

        Returns:
            Lap counts from 0 up, one per car index.
        """
        return [max(lap, 0) for lap in raw_laps]

    @classmethod
    def compute(
        cls,
        laps: Sequence[int],
        lap_dist_pcts: Sequence[float],
        reference_idx: int,
    ) -> dict[int, int]:
        """
        Calculate the lap difference of every car relative to the reference
        car.

        Only the cars present in both arrays are compared. A car is left out
        when its lap distance is not valid (see
        LapDistanceComponent.is_valid_lap_dist).

        Examples:
            ```
            Reference car 0 on lap 5 at 0.5.

            laps          = [5,   7,   5,   3,    6]
            lap_dist_pcts = [0.5, 0.6, 0.7, 0.4, -1]

            compute(laps, lap_dist_pcts, reference_idx=0) >>> {1: 2, 2: 0, 3: -2}

            Car 4 is not on the track and car 0 is the reference car: both
            are left out.
            ```
        Args:
            laps: Lap counts by car index (see normalize_laps).
            lap_dist_pcts: Lap distance by car index (CarIdxLapDistPct).
            reference_idx: Index of the car the relations are measured from.

        Returns:
            Whole laps ahead (positive) or behind (negative) by car index.
            Cars without a valid lap distance and the reference car are not
            included; empty when the reference car is not on the track.
        """
        count = min(len(laps), len(lap_dist_pcts))
        reference_dist_pct = lap_dist_pcts[reference_idx]
        if not LapDistanceComponent.is_valid_lap_dist(reference_dist_pct):
            return {}

        deltas: dict[int, int] = {}

        for idx in range(count):
            if idx == reference_idx:
                continue

            if not LapDistanceComponent.is_valid_lap_dist(lap_dist_pcts[idx]):
                continue

            deltas[idx] = cls.lap_delta(
                reference_laps=laps[reference_idx],
                reference_dist_pct=reference_dist_pct,
                target_laps=laps[idx],
                target_dist_pct=lap_dist_pcts[idx],
            )

        return deltas

    @staticmethod
    def lap_delta(
        reference_laps: int,
        reference_dist_pct: float,
        target_laps: int,
        target_dist_pct: float,
    ) -> int:
        """
        Return how many whole laps the target car is ahead of or behind the
        reference car, apart from the distance between them on the track.

        The race distance of each car is its lap plus its lap distance; their
        difference is rounded to whole laps. The remainder, within half a lap,
        is the distance on the track (see LapDistanceComponent.distance_gap):

            target covered - reference covered = lap delta + distance gap

        Examples:
            ```
            Reference car on lap 5 at 0.90: covered 5.90.

            Target          covered  difference  >>> delta  on the track
            lap 6 at 0.10   6.10     +0.20       >>>  0     0.20 ahead, past the S/F
            lap 6 at 0.95   6.95     +1.05       >>>  1     0.05 ahead
            lap 6 at 0.60   6.60     +0.70       >>>  1     0.30 behind, laps it soon
            lap 5 at 0.30   5.30     -0.60       >>> -1     0.40 ahead, lapped soon
            lap 4 at 0.95   4.95     -0.95       >>> -1     0.05 ahead
            ```
        Args:
            reference_laps: Lap of the reference car (CarIdxLap).
            reference_dist_pct: Lap distance of the reference car (CarIdxLapDistPct).
            target_laps: Lap of the target car (CarIdxLap).
            target_dist_pct: Lap distance of the target car (CarIdxLapDistPct).

        Returns:
            Whole laps, positive when the target is ahead, negative when it
                is behind, 0 on the same lap. A difference ending in exactly
                half a lap goes to the even number (Python round):
                +0.5 >>> 0, +1.5 >>> 2.
        """
        covered_diff = (
            (target_laps + target_dist_pct) - (reference_laps + reference_dist_pct)
        )
        return round(covered_diff)

    @staticmethod
    def relation(delta: int | None) -> Literal["ahead", "behind"] | None:
        """
        Return whether a car is laps ahead of or behind the reference car.

        How many laps does not matter for the overlays: a car one lap ahead
        and a car two laps ahead are both shown as ahead.

        Examples:
            ```
            relation(2)     >>> "ahead"
            relation(1)     >>> "ahead"
            relation(0)     >>> None        # same lap
            relation(-1)    >>> "behind"
            relation(None)  >>> None        # unknown
            ```
        Args:
            delta: Lap difference of the car from compute(), or None when
                the car is not in the result.

        Returns:
            "ahead" for a positive lap difference, "behind" for a negative
                one, None on the same lap or when it is unknown.
        """
        if not delta:
            return None
        return "ahead" if delta > 0 else "behind"
