from backend.components.car_class import CarClassComponent
from backend.components.car import CarContext
from backend.components.lap_distance import LapDistanceComponent
from backend.components.track_time_line import TrackTimeLineComponent


class TimeGapComponent:
    """
    Time gap between two cars on the track, in seconds.

    The gap is the time that the reference car needs to get to the
    current point of the target car. It uses the shortest way around the lap.

    The component uses the first source that has data:

    1. The time line of the reference car (TrackTimeLineComponent).
       This source is the most accurate, and the target car can be of any
       class. It has data only for the parts of the lap that cars of the
       reference car's class drove.
    2. CarIdxEstTime, if the two cars are in the same class.
       Cars of one class gain and lose time at the same points of the lap.
    3. The distance between the cars and the reference lap time.
       This source is less accurate for cars that are far apart.
    """

    @classmethod
    def time_gap(
        cls,
        reference: CarContext,
        target: CarContext,
        time_line: TrackTimeLineComponent | None = None,
    ) -> float | None:
        """
        Return the time gap from the reference car to the target car.

        Examples:
            ```
            Reference: GT3 at 0.20, reference lap 100.0 s, est_time 20.0.
            The target is at 0.25, there is a slow chicane between the cars.

            Any target, the time line has data:
                26.0 - 20.0                  >>> 6.0

            GT3 of another model (lap 102.0 s, est_time 26.52), no data yet:
                26.52 * 100.0 / 102.0 - 20.0 >>> 6.0

            LMP2, no data yet:
                0.05 lap * 100.0             >>> 5.0    # chicane not counted

            Target in the garage (lap_dist_pct -1) >>> None
            ```
        Args:
            reference: Car at the start of the gap, usually the player's car.
            target: Car at the end of the gap.
            time_line: Time line of the reference car, None if the caller
                does not have one.

        Returns:
            The gap in seconds, positive if the target car is ahead,
            negative if it is behind.
            None if one of the cars is not on the track.
        """
        # No gap to or from a car off the track.
        distance = LapDistanceComponent.distance_gap(
            reference.lap_dist_pct,
            target.lap_dist_pct,
        )
        if distance is None:
            return None

        # 1. The time line, when it has data at both cars.
        if time_line is not None:
            time_line_gap = time_line.time_between(
                reference.lap_dist_pct,
                target.lap_dist_pct,
            )

            if time_line_gap is not None:
                return time_line_gap

        # 2. The same class: CarIdxEstTime of both cars.
        if CarClassComponent.is_same_class(reference.class_id, target.class_id):
            return cls._est_time_gap(reference, target)

        # 3. Another class: the distance at the average speed of the lap.
        return distance * reference.est_lap_time

    @staticmethod
    def _est_time_gap(
        reference: CarContext,
        target: CarContext,
    ) -> float:
        """
        Return the time gap between two cars of the same class.

        The gap is the difference between the CarIdxEstTime values of the two
        cars, with two corrections:

        1. Car models of one class can have different reference lap times.
           The method converts the time of the target car to the reference
           lap time of the reference car.
        2. CarIdxEstTime starts from 0 at the S/F line.
           If the line is between the cars, the method corrects the gap by
           one lap.

        Examples:
            ```
            Side by side, Ferrari (lap 230.0 s) and BMW (lap 232.3 s):
                reference 115.0, target 116.15
                116.15 * 230.0 / 232.3 - 115.0 >>> 0.0

            The S/F line is between the cars, both laps 100.0 s:
                reference 98.0, target 2.0
                2.0 - 98.0 + 100.0             >>> 4.0
            ```
        Args:
            reference: Car at the start of the gap, on the track.
            target: Car at the end of the gap, on the track.

        Returns:
            The gap in seconds, positive if the target car is ahead,
            negative if it is behind.
        """
        # Rescale the target's time to the reference car's model.
        target_est_time = (
            target.est_time * reference.est_lap_time / target.est_lap_time
        )

        # Remove a whole lap when the S/F line is between the cars.
        return LapDistanceComponent.wrap_to_nearest_lap(
            target_est_time - reference.est_time,
            reference.est_lap_time,
        )
