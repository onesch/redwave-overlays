import math

from backend.components.car import CarContext
from backend.components.lap_distance import LapDistanceComponent

# The lap is split into this many equal segments: about 2-14 m of track
# per segment on real tracks (2.4 km Lime Rock - 13.6 km Le Mans).
SEGMENTS_PER_LAP = 1000

# Interpolate only between filled segments at most this far apart. At 10
# samples per second a fast car on a short track skips 2-3 segments between
# samples; a wider hole, or data on one side only, is not trusted.
MAX_INTERPOLATION_SPAN = 5


class TrackTimeLineComponent:
    """
    Time line of the lap for one car, built from the cars of its class.

    For each point of the track, the time line gives the time that the car
    needs to get there from the S/F line.

    How to use the component:

    1. bind() sets the track, the class and the car.
       All sessions on the same track use the same time line.
    2. record() adds the CarIdxEstTime of a car as a sample.
       The lap has SEGMENTS_PER_LAP segments. The time of a segment is the
       average of its samples.
    3. time_between() gives the time between two points of the track.
       It has data only for the parts of the lap that cars of the class
       drove.
    """

    def __init__(self, segments: int = SEGMENTS_PER_LAP):
        self._segments = segments
        self._track_id: int | None = None
        self._class_id: int | None = None
        self._est_lap_time: float | None = None
        self._clear()

    def _clear(self) -> None:
        """
        Remove all samples.

        The track, the class and the car of the time line do not change.

        Returns:
            None.
        """
        self._time_sums = [0.0] * self._segments
        self._sample_counts = [0] * self._segments

    def bind(self, track_id: int, class_id: int, est_lap_time: float) -> None:
        """
        Set the track, the class and the car of the time line.

        The method removes all samples if one of the three values changes.
        The reference lap time identifies the car model.

        Examples:
            ```
            bind(252, 4074, 230.72)    >>> empty, ready to record
            bind(252, 4074, 230.72)    >>> kept       # nothing changed
            bind(252, 4074, 232.76)    >>> cleared    # another GT3 model
            bind(341, 4074, 232.76)    >>> cleared    # another track
            bind(341, 2523, 211.40)    >>> cleared    # another class
            ```
        Args:
            track_id: Track of the session (WeekendInfo.TrackID).
            class_id: Car class of the time line's car (CarClassID).
            est_lap_time: Reference lap time of the time line's car
                (CarClassEstLapTime).

        Returns:
            None.
        """
        binding = (track_id, class_id, est_lap_time)

        if binding != (self._track_id, self._class_id, self._est_lap_time):
            self._track_id, self._class_id, self._est_lap_time = binding
            self._clear()

    def record(self, car: CarContext) -> None:
        """
        Add one sample of a car to the segment of its lap distance.

        The method converts the CarIdxEstTime of the car to the reference lap
        time of the time line's car.

        Call bind() first. Record only cars of the time line's class that are
        not on the pit road.

        Examples:
            ```
            Time line of a Ferrari, reference lap 230.72 s:

            Ferrari at 0.5003, est_time 115.40, reference lap 230.72 s:
                115.40 * 230.72 / 230.72    >>> 115.40 in segment 500

            BMW at 0.5007, est_time 116.43, reference lap 232.76 s:
                116.43 * 230.72 / 232.76    >>> 115.41 in segment 500

            The time of segment 500 is the average, 115.405 s.
            ```
        Args:
            car: Car of the time line's class.

        Returns:
            None. The method ignores a car that is not on the track.
        """
        if (
            not LapDistanceComponent.is_valid_lap_dist(car.lap_dist_pct)
            or car.lap_dist_pct >= 1
        ):
            return

        segment = int(car.lap_dist_pct * self._segments)
        self._time_sums[segment] += (
            car.est_time * self._est_lap_time / car.est_lap_time
        )
        self._sample_counts[segment] += 1

    def _time_at(self, lap_dist_pct: float) -> float | None:
        """
        Return the time from the S/F line to a point of the track.

        The time of a segment is the time at its center. Between the centers,
        the method interpolates the time from the nearest segments with data.
        The two segments can be on different sides of the S/F line. They must
        not be more than MAX_INTERPOLATION_SPAN segments apart.

        Examples:
            ```
            Segment 500 (center 0.5005) is 50.0 s, segment 501 is empty,
            segment 502 (center 0.5025) is 51.0 s:

            _time_at(0.5015) >>> 50.5     # halfway between the two centers
            _time_at(0.5005) >>> 50.0     # at the center of segment 500

            Segments 498 and 499 have data, the next segments are empty:

            _time_at(0.5015) >>> None     # data on one side only

            Reference lap 100.0 s, segment 999 (center 0.9995) is 99.95 s,
            segment 0 (center 0.0005) is 0.05 s:

            _time_at(0.9998) >>> 99.98    # between 99.95 and 100.05
            ```
        Args:
            lap_dist_pct: Point of the track (CarIdxLapDistPct).

        Returns:
            The time in seconds.
            None if the point is not valid or the time line has no data near it.
        """
        if (
            not LapDistanceComponent.is_valid_lap_dist(lap_dist_pct)
            or lap_dist_pct >= 1
        ):
            return None

        # Position in segments, measured from the center of segment 0.
        # The epsilon keeps a point right on a center in that segment
        # despite float rounding.
        position = lap_dist_pct * self._segments - 0.5
        base = math.floor(position + 1e-9)
        lower = self._nearest_filled(base, step=-1)
        upper = self._nearest_filled(base + 1, step=1)

        if lower is None or upper is None:
            return None

        if upper - lower > MAX_INTERPOLATION_SPAN:
            return None

        lower_time = self._segment_time(lower)
        upper_time = self._segment_time(upper)

        return lower_time + (upper_time - lower_time) * (
            (position - lower) / (upper - lower)
        )

    def time_between(
        self,
        reference_dist_pct: float,
        target_dist_pct: float,
    ) -> float | None:
        """
        Return the time from the reference point to the target point.

        Examples:
            ```
            Reference lap 100.0 s, a slow chicane between 0.20 and 0.25:

            time_between(0.20, 0.25) >>> 6.0     # 26.0 - 20.0
            time_between(0.25, 0.20) >>> -6.0    # 20.0 - 26.0
            time_between(0.98, 0.02) >>> 4.0     # 2.0 - 98.0 + 100.0
            ```
        Args:
            reference_dist_pct: Lap distance of the reference car, usually the
                player's car (CarIdxLapDistPct).
            target_dist_pct: Lap distance of the target car (CarIdxLapDistPct).

        Returns:
            The time in seconds, positive if the target car is ahead,
            negative if it is behind.
            None if the time line has no data at one of the points.
        """
        reference_time = self._time_at(reference_dist_pct)
        target_time = self._time_at(target_dist_pct)

        if reference_time is None or target_time is None:
            return None

        return LapDistanceComponent.wrap_to_nearest_lap(
            target_time - reference_time,
            self._est_lap_time,
        )

    def _nearest_filled(self, start: int, step: int) -> int | None:
        """
        Return the nearest segment with data in one direction.

        The search can cross the S/F line. With 1000 segments, -1 is segment
        999 of the previous lap and 1000 is segment 0 of the next lap.

        Args:
            start: Segment where the search starts.
            step: Direction of the search, -1 for back and 1 for forward.

        Returns:
            The number of the segment.
            None if there is no data within MAX_INTERPOLATION_SPAN segments.
        """
        for i in range(MAX_INTERPOLATION_SPAN + 1):
            segment = start + i * step

            if self._sample_counts[segment % self._segments]:
                return segment

        return None

    def _segment_time(self, segment: int) -> float:
        """
        Return the average time of a segment with data.

        The method adds one lap for a segment of the next lap and subtracts
        one lap for a segment of the previous lap.

        Examples:
            ```
            Reference lap 100.0 s, segment 999 is 99.95 s, segment 0 is 0.05 s:

            _segment_time(999)  >>> 99.95
            _segment_time(1000) >>> 100.05    # segment 0 of the next lap
            _segment_time(-1)   >>> -0.05     # segment 999 of the previous lap
            ```
        Args:
            segment: Number of the segment (see _nearest_filled).

        Returns:
            The time in seconds.
        """
        lap, index = divmod(segment, self._segments)
        average = self._time_sums[index] / self._sample_counts[index]

        return average + lap * self._est_lap_time
