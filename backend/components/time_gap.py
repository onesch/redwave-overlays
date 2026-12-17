from backend.components.car_class import CarClassComponent
from backend.components.car import CarContext
from backend.components.lap_distance import LapDistanceComponent
from backend.components.track_time_line import TrackTimeLineComponent


class TimeGapComponent:
    """
    Time gap between two cars on the track, in seconds.

    Answers the question "how long does the reference car (usually the
    player) need to get to the place where the target car is now". The gap is
    positive when the target is ahead and negative when it is behind. It is
    measured the shortest way around the lap, also across the S/F line, so
    it is never longer than half a lap.

    iRacing does not send this gap, so it is calculated from one of three
    sources. The first one that fits is used:

    1. Time line of the reference car (TrackTimeLineComponent), for a target
       of any class. The most accurate, but it is learned while driving and
       is empty on the first lap.
    2. CarIdxEstTime of both cars, for a target of the same class. Cars of
       one class are fast and slow in the same places of the lap.
    3. Distance between the cars, for a target of another class. Its
       CarIdxEstTime can not be used: an LMP2 loses and gains time in other
       places than a GT3, so the gap would be wrong even side by side. The
       distance counts every part of the lap at the average speed, so it is
       good for close cars and less accurate for far ones.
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

        Both cars must be on the track. Takes the time line when it has data
        at both cars. Otherwise the class of the target decides:
        CarIdxEstTime for the same class (see _est_time_gap), the distance in
        laps times the reference lap for another one.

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
            reference: Car the gap is measured from, usually the player.
            target: Car the gap is measured to.
            time_line: Time line of the reference car, None when the caller
                does not keep one.

        Returns:
            The gap in seconds, positive when the target is ahead, negative
                when it is behind. None when one of the cars is not on the
                track.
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
        Return the time gap from CarIdxEstTime of two cars of the same class.

        CarIdxEstTime is the time a car model needs from the S/F line to its
        place on the lap, so the difference of two cars is the gap. Two
        corrections are made:

        - Car models of one class have different reference laps, so the time
          of the target is rescaled to the reference car's model.
        - CarIdxEstTime starts from 0 at the S/F line, so a whole lap is
          removed from the gap when the cars are on both sides of the line.

        Examples:
            ```
            Side by side, Ferrari (lap 230.0 s) and BMW (lap 232.3 s):
                reference 115.0, target 116.15
                116.15 * 230.0 / 232.3 - 115.0 >>> 0.0    # 1.15 if not rescaled

            The target is past the S/F line, both laps 100.0 s:
                reference 98.0, target 2.0
                2.0 - 98.0 + 100.0             >>> 4.0    # -96.0 if not corrected
            ```
        Args:
            reference: Car the gap is measured from, on the track.
            target: Car of the same class the gap is measured to, on the
                track.

        Returns:
            The gap in seconds, positive when the target is ahead.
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
