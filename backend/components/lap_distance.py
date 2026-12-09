class LapDistanceComponent:
    """
    Lap distance of cars (CarIdxLapDistPct): whether it can be used, the
    distance between two cars across the S/F line, the closest car and the
    length of the lap.
    """

    @staticmethod
    def is_valid_lap_dist(lap_dist_pct: float) -> bool:
        """
        Return True when a lap distance can be used for distance math.

        iRacing sends a negative CarIdxLapDistPct (usually -1) for a car
        that is not on the track: in the garage, being towed or disconnected.
        Not the same as IsOnTrack, which tells whether the player is in the
        car.

        Examples:
            ```
            is_valid_lap_dist(0.0)   >>> True     # on the S/F line
            is_valid_lap_dist(0.73)  >>> True
            is_valid_lap_dist(-1)    >>> False    # not on the track
            ```
        Args:
            lap_dist_pct: Lap distance of a car (CarIdxLapDistPct).

        Returns:
            True from 0.0 up, False for a car off the track.
        """
        return lap_dist_pct >= 0

    @classmethod
    def distance_gap(cls, reference_dist: float, target_dist: float) -> float | None:
        """
        Return the shortest signed distance from the reference car to the
        target car, in laps.

        iRacing lap distance goes from 0.0 to 1.0 and starts from 0.0 again
        at the S/F line, so whole laps are removed from the difference (see
        wrap_to_nearest_lap). Cars close to each other across the line stay
        close; a car more than half a lap up the road is closer from behind.
        Whole laps between the cars (lapped cars) do not change the distance
        gap; see LapRelationComponent for them.

        Example:

            reference = 0.45, target = 0.47
                0.47 - 0.45 = 0.02                -> 0.02 (2% of a lap ahead)

            reference = 0.98, target = 0.02
                0.02 - 0.98 = -0.96 -> +1 lap     -> 0.04 (ahead, past the line)

            reference = 0.1, target = 0.7
                0.7 - 0.1 = 0.6 -> -1 lap         -> -0.4 (40% of a lap behind)

            reference = 0.5, target = -1          -> None (target off track)

            On a 4 km track 0.02 lap is 80 m.

        Args:
            reference_dist: Lap distance of the reference car (CarIdxLapDistPct).
            target_dist: Lap distance of the target car (CarIdxLapDistPct).

        Returns:
            Laps from -0.5 to 0.5: positive when the target is ahead,
            negative when it is behind, 0.0 when level. None when either
            car is not on the track.
        """
        if not (cls.is_valid_lap_dist(reference_dist) and cls.is_valid_lap_dist(target_dist)):
            return None

        return cls.wrap_to_nearest_lap(target_dist - reference_dist, 1.0)

    @classmethod
    def closest_gap(cls, reference_dist: float, target_dists: list[float]) -> float | None:
        """
        Return the distance gap from the reference car to the closest target.

        Targets off the track are skipped (see distance_gap).

        Examples:
            ```
            closest_gap(0.50, [0.51, 0.60])  >>> 0.01
            closest_gap(0.50, [0.40, 0.55])  >>> 0.05     # closer ahead
            closest_gap(0.0,  [-1, 0.98])    >>> -0.02    # -1 is off the track
            closest_gap(-1,   [0.5])         >>> None     # reference off the track
            ```
        Args:
            reference_dist: Lap distance of the reference car (CarIdxLapDistPct).
            target_dists: Lap distances of the cars to compare with.

        Returns:
            The signed gap in laps with the smallest absolute value (see
                distance_gap), None without a target on the track.
        """
        gaps = [cls.distance_gap(reference_dist, dist) for dist in target_dists]

        return min(
            (gap for gap in gaps if gap is not None),
            key=abs,
            default=None,
        )

    @staticmethod
    def wrap_to_nearest_lap(value: float, lap: float) -> float:
        """
        Remove whole laps from a difference of two positions on the lap.

        Lap distance and estimated time start from 0 again at the S/F line,
        so the plain difference of two cars close to each other across the
        line is almost a whole lap. The nearest whole number of laps is
        removed, which leaves the shortest way between the two points:
        within half a lap in both directions.

        Works for any unit of the lap: laps (lap = 1.0) or seconds
        (lap = reference lap time).

        Example:

            Lap distance (lap = 1.0):

                reference = 0.98, target = 0.02
                difference = 0.02 - 0.98 = -0.96
                -0.96 - round(-0.96) * 1.0 = -0.96 + 1.0 = 0.04

                The target is 4% of a lap ahead, just past the line.

            Time (lap = 100.0 s):

                reference = 98.0 s, target = 2.0 s
                difference = 2.0 - 98.0 = -96.0
                -96.0 - round(-0.96) * 100.0 = -96.0 + 100.0 = 4.0

                The target is 4 s ahead.

        Args:
            value: Difference of two positions, target minus reference.
            lap: Length of one lap in the units of `value`; must be positive.

        Returns:
            The difference between -lap / 2 and lap / 2: positive when the
            target is ahead, negative when it is behind.
        """
        return value - round(value / lap) * lap

    @staticmethod
    def track_length_m(track_length: str | None) -> float | None:
        """
        Return the length of the track in meters.

        iRacing sends WeekendInfo.TrackLength in kilometers with the unit.

        Examples:
            ```
            track_length_m("3.9927 km") >>> 3992.7
            track_length_m(None)        >>> None    # no WeekendInfo yet
            ```
        Args:
            track_length: WeekendInfo.TrackLength.

        Returns:
            The length in meters, None without the track length.
        """
        if not track_length:
            return None

        return float(track_length.split()[0]) * 1000
