from typing import Any, Literal, Sequence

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
    def normalize_laps(raw_laps: list[Any]) -> list[int]:
        """
        Return the lap counts by car index with invalid values replaced by 0.

        iRacing sends -1 in CarIdxLap for a car that is not in the session
        world; None or a non-integer can come from missing telemetry. Such
        a car counts as on lap 0, so the lap math gets only integers. A car
        that is not on the track is left out of the lap relations by its
        lap distance (see compute).

        Examples:
            ```
            normalize_laps([5, -1, 3])      >>> [5, 0, 3]
            normalize_laps([None, "bad"])   >>> [0, 0]
            normalize_laps([])              >>> []
            ```
        Args:
            raw_laps: Lap counts by car index (CarIdxLap).

        Returns:
            Lap counts from 0 up, one per car index.
        """
        return [
            lap if isinstance(lap, int) and lap >= 0 else 0
            for lap in raw_laps
        ]

    @classmethod
    def compute(
        cls,
        laps: Sequence[int],
        lap_dist_pct: Sequence[float],
        reference_idx: int | None,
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

            laps         = [5,   7,   5,   3,    6]
            lap_dist_pct = [0.5, 0.6, 0.7, 0.4, -1]

            compute(laps, lap_dist_pct, reference_idx=0) >>> {1: 2, 2: 0, 3: -2}

            Car 4 is not on the track and car 0 is the reference car: both
            are left out.
            ```
        Args:
            laps: Lap counts by car index (see normalize_laps).
            lap_dist_pct: Lap distance by car index (CarIdxLapDistPct).
            reference_idx: Index of the car the relations are measured from.

        Returns:
            Whole laps ahead (positive) or behind (negative) by car index.
            Cars without a valid lap distance and the reference car are not
            included; empty when the reference car is missing or not on the
            track.
        """
        count = min(len(laps), len(lap_dist_pct))
        if not (isinstance(reference_idx, int) and 0 <= reference_idx < count):
            return {}

        reference_dist = lap_dist_pct[reference_idx]
        if not LapDistanceComponent.is_valid_lap_dist(reference_dist):
            return {}

        deltas: dict[int, int] = {}

        for idx in range(count):
            if idx == reference_idx:
                continue

            if not LapDistanceComponent.is_valid_lap_dist(lap_dist_pct[idx]):
                continue

            deltas[idx] = cls.lap_delta(
                reference_laps=laps[reference_idx],
                reference_dist=reference_dist,
                target_laps=laps[idx],
                target_dist=lap_dist_pct[idx],
            )

        return deltas

    @staticmethod
    def lap_delta(
        reference_laps: int,
        reference_dist: float,
        target_laps: int,
        target_dist: float,
    ) -> int:
        """
        Return the whole laps between two cars beyond the distance between
        them on the track.

        The covered distance (lap + lap distance) of both cars is compared
        and rounded to whole laps. What is left after rounding is the
        distance between the cars on the track, within half a lap (see
        LapDistanceComponent.distance_gap):

            covered difference = lap delta + distance gap

        So the lap counter alone or the S/F line does not make a car a lap
        ahead; the car has to be a whole lap further than its position on
        the track next to the reference car.

        Example:

            Reference car on lap 5 at 0.90 (covered 5.90).

            Target on lap 6 at 0.10 (covered 6.10):
                6.10 - 5.90 = +0.20 -> round -> 0
                Same lap: just ahead across the S/F line.

            Target on lap 6 at 0.95 (covered 6.95):
                6.95 - 5.90 = +1.05 -> round -> 1
                A lap ahead, 0.05 lap up the road.

            Target on lap 6 at 0.60 (covered 6.60):
                6.60 - 5.90 = +0.70 -> round -> 1
                A lap ahead, 0.30 lap behind on the track: about to lap
                the reference car.

        Args:
            reference_laps: Lap count of the reference car (CarIdxLap).
            reference_dist: Lap distance of the reference car.
            target_laps: Lap count of the target car (CarIdxLap).
            target_dist: Lap distance of the target car.

        Returns:
            Whole laps, positive when the target is ahead, negative when it
            is behind, 0 on the same lap.
        """
        covered_diff = (
            (target_laps + target_dist) - (reference_laps + reference_dist)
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
