from typing import Iterable

from backend.components.car import CarContext


class LapTimeComponent:
    """
    Lap time values from iRacing: which of them can be used, the fastest
    lap of the session or of a class and the lap time of a car.

    iRacing sends -1 in CarIdxLastLapTime and CarIdxBestLapTime when the time
    is unknown:

    - the car has no lap with a counted time yet, or its last lap was not
      counted (only CarIdxLastLapTime is -1 then);
    - the car is not in the session world: the driver has left or is being
      moved to the pits. The times come back together with the car.

    The reference lap of a car model (CarClassEstLapTime) is always known.
    """

    @staticmethod
    def is_valid_lap_time(lap_time: float) -> bool:
        """
        Return True when a lap time from the telemetry is known.

        Used for the laps a car has driven (CarIdxLastLapTime,
        CarIdxBestLapTime), which are -1 when unknown (see the class
        docstring). Not for CarIdxEstTime, where 0 is a car exactly on the
        S/F line.

        Examples:
            ```
            is_valid_lap_time(230.72) >>> True
            is_valid_lap_time(-1)     >>> False    # unknown
            ```
        Args:
            lap_time: A time in seconds from the telemetry.

        Returns:
            True above 0, False for an unknown time.
        """
        return lap_time > 0

    @classmethod
    def fastest_lap(cls, lap_times: Iterable[float]) -> float | None:
        """
        Return the fastest valid lap time of a collection.

        Unknown times (see is_valid_lap_time) are skipped, so the best lap of
        a car that is not in the session world does not count.

        Examples:
            ```
            fastest_lap([-1, 81.2, 79.0]) >>> 79.0
            fastest_lap([-1, -1])         >>> None    # all unknown
            ```
        Args:
            lap_times: Lap times in seconds, e.g. CarIdxBestLapTime.

        Returns:
            The smallest valid lap time, None without a valid one.
        """
        return min(
            (lap_time for lap_time in lap_times if cls.is_valid_lap_time(lap_time)),
            default=None,
        )

    @classmethod
    def class_fastest_lap(
        cls,
        best_lap_times: list[float],
        cars: dict[int, CarContext],
        class_id: int,
    ) -> float | None:
        """
        Return the fastest valid best lap of the cars of one car class.

        The best laps are matched to the cars by their car index.

        Examples:
            ```
            best_lap_times = [82.0, 79.5, 90.0, -1]
            CarClassID     = [4074, 4074, 2523, 2523]

            class_fastest_lap(..., class_id=4074) >>> 79.5
            class_fastest_lap(..., class_id=2523) >>> 90.0    # -1: unknown
            class_fastest_lap(..., class_id=11)   >>> None    # no such class
            ```
        Args:
            best_lap_times: Best lap by car index (CarIdxBestLapTime).
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            class_id: Car class to look for (CarClassID).

        Returns:
            The fastest valid best lap of the class, None without one.
        """
        return cls.fastest_lap(
            best_lap_times[idx]
            for idx, car in cars.items()
            if car.class_id == class_id
        )

    @classmethod
    def reference_lap_time(
        cls,
        best_lap: float,
        est_lap_time: float,
    ) -> float:
        """
        Return the lap time to use as the pace of a car.

        The best lap of the car shows its real pace. While it is unknown, the
        reference lap of the car model is used, which iRacing sends from the
        start of the session.

        Examples:
            ```
            reference_lap_time(best_lap=79.5, est_lap_time=82.0) >>> 79.5
            reference_lap_time(best_lap=-1,   est_lap_time=82.0) >>> 82.0  # unknown
            ```
        Args:
            best_lap: Best lap of the car (CarIdxBestLapTime), -1 when
                unknown.
            est_lap_time: Reference lap of the car model (CarClassEstLapTime).

        Returns:
            The best lap in seconds, or the reference lap without a best one.
        """
        if cls.is_valid_lap_time(best_lap):
            return best_lap

        return est_lap_time
