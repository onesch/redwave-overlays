from typing import Any, Iterable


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
    def is_valid_lap_time(lap_time: Any) -> bool:
        """
        Return True when a telemetry value can be used as a time on the lap.

        Used for lap times (CarIdxLastLapTime, CarIdxBestLapTime,
        CarClassEstLapTime) and for the time from the S/F line to a point
        of the lap (CarIdxEstTime): all of them are unknown at 0 or below.

        Example:

            is_valid_lap_time(230.72) -> True
            is_valid_lap_time(1)      -> True
            is_valid_lap_time(0.1)    -> True
            is_valid_lap_time(0)      -> False
            is_valid_lap_time(0.0)    -> False    # no time yet
            is_valid_lap_time(-1)     -> False
            is_valid_lap_time(None)   -> False
            is_valid_lap_time("80")   -> False

        Args:
            lap_time: A time in seconds from the telemetry.

        Returns:
            True for a number above 0, otherwise False.
        """
        return isinstance(lap_time, (int, float)) and lap_time > 0

    @classmethod
    def fastest_lap(cls, lap_times: Iterable[Any]) -> float | None:
        """
        Return the fastest valid lap time of a collection.

        Invalid values (see is_valid_lap_time) are skipped.

        Example:

            fastest_lap([0, None, 81.2, "80", 79]) -> 79
            fastest_lap([0, None, -1])             -> None

        Args:
            lap_times: Lap times in seconds, e.g. CarIdxBestLapTime.

        Returns:
            The smallest valid lap time, or None without a valid one.
        """
        valid_laps = [
            lap_time
            for lap_time in lap_times
            if cls.is_valid_lap_time(lap_time)
        ]
        return min(valid_laps) if valid_laps else None

    @classmethod
    def class_fastest_lap(
        cls,
        best_lap_times: list[Any],
        drivers: list[dict],
        class_id: int | None,
    ) -> float | None:
        """
        Return the fastest valid best lap of the cars of one car class.

        The best laps are matched to the drivers by car index. Cars missing
        from best_lap_times are skipped.

        Example:

            best_lap_times = [82.0, 79.5, 90.0, 0]
            CarClassID     = [4074, 4074, 2523, 2523]

            class_fastest_lap(..., class_id=4074) -> 79.5
            class_fastest_lap(..., class_id=2523) -> 90.0    # 0: no lap yet
            class_fastest_lap(..., class_id=11)   -> None    # no such class

        Args:
            best_lap_times: Best lap by car index (CarIdxBestLapTime).
            drivers: DriverInfo.Drivers entries.
            class_id: Car class to look for (CarClassID).

        Returns:
            The fastest valid best lap of the class, or None without one.
        """
        class_laps = (
            best_lap_times[idx]
            for idx, driver in enumerate(drivers)
            if idx < len(best_lap_times) and driver.get("CarClassID") == class_id
        )
        return cls.fastest_lap(class_laps)

    @classmethod
    def reference_lap_time(
        cls,
        best_lap: Any,
        est_lap_time: Any,
    ) -> float | None:
        """
        Return the lap time that best describes the pace of a car.

        The car's own best lap is used once it has one. Until then (no lap
        completed yet) the reference lap of its car model is used instead.

        Example:

            reference_lap_time(best_lap=79.5, est_lap_time=82.0) -> 79.5
            reference_lap_time(best_lap=0,    est_lap_time=82.0) -> 82.0
            reference_lap_time(best_lap=None, est_lap_time=0)    -> None

        Args:
            best_lap: Best lap of the car (CarIdxBestLapTime).
            est_lap_time: Reference lap of the car model
                (CarClassEstLapTime).

        Returns:
            The best lap, else the reference lap, else None when neither is
            valid.
        """
        if cls.is_valid_lap_time(best_lap):
            return best_lap

        if cls.is_valid_lap_time(est_lap_time):
            return est_lap_time

        return None
