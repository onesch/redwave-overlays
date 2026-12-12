from typing import Iterable


class LapTimeComponent:
    """
    Lap time values from iRacing: which of them can be used, the fastest
    lap of the session or of a class and the lap time of a car.

    iRacing sends 0 or a negative value when a time is unknown: a car without
    a completed lap (CarIdxLastLapTime, CarIdxBestLapTime), a car model
    without a reference lap (CarClassEstLapTime), a car not on the track
    (CarIdxEstTime).
    """

    @staticmethod
    def is_valid_lap_time(lap_time: float) -> bool:
        """
        Return True when a telemetry value can be used as a time on the lap.

        Used for lap times (CarIdxLastLapTime, CarIdxBestLapTime,
        CarClassEstLapTime) and for the time from the S/F line to a point
        of the lap (CarIdxEstTime): all of them are unknown at 0 or below.

        Examples:
            ```
            is_valid_lap_time(230.72) >>> True
            is_valid_lap_time(0.0)    >>> False    # no time yet
            is_valid_lap_time(-1)     >>> False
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

        Unknown times (see is_valid_lap_time) are skipped.

        Examples:
            ```
            fastest_lap([0, 81.2, 79.0]) >>> 79.0
            fastest_lap([0, -1])         >>> None    # no completed lap yet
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
        drivers: dict[int, dict],
        class_id: int | None,
    ) -> float | None:
        """
        Return the fastest valid best lap of the cars of one car class.

        The best laps are matched to the drivers by their car index.

        Examples:
            ```
            best_lap_times = [82.0, 79.5, 90.0, 0]
            CarClassID     = [4074, 4074, 2523, 2523]

            class_fastest_lap(..., class_id=4074) >>> 79.5
            class_fastest_lap(..., class_id=2523) >>> 90.0    # 0: no lap yet
            class_fastest_lap(..., class_id=11)   >>> None    # no such class
            ```
        Args:
            best_lap_times: Best lap by car index (CarIdxBestLapTime).
            drivers: Race drivers keyed by car index
                (see DriverComponent.race_drivers).
            class_id: Car class to look for (CarClassID).

        Returns:
            The fastest valid best lap of the class, None without one.
        """
        return cls.fastest_lap(
            best_lap_times[idx]
            for idx, driver in drivers.items()
            if driver.get("CarClassID") == class_id
        )

    @classmethod
    def reference_lap_time(
        cls,
        best_lap: float,
        est_lap_time: float,
    ) -> float | None:
        """
        Return the lap time that best describes the pace of a car.

        The car's own best lap once it has one, until then the reference
        lap of its car model.

        Examples:
            ```
            reference_lap_time(best_lap=79.5, est_lap_time=82.0) >>> 79.5
            reference_lap_time(best_lap=0,    est_lap_time=82.0) >>> 82.0    # no lap yet
            reference_lap_time(best_lap=0,    est_lap_time=0)    >>> None
            ```
        Args:
            best_lap: Best lap of the car (CarIdxBestLapTime).
            est_lap_time: Reference lap of the car model (CarClassEstLapTime).

        Returns:
            The best lap, else the reference lap, None when neither is valid.
        """
        if cls.is_valid_lap_time(best_lap):
            return best_lap

        if cls.is_valid_lap_time(est_lap_time):
            return est_lap_time

        return None
