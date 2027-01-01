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

    Only update_best_laps() and clear() keep state (the best laps of the
    session), so the service that shows the best laps has its own instance;
    the other methods are static.

    Examples:
        ```
        lap_times = LapTimeComponent()

        lap_times.update_best_laps(best_lap_times)   # every snapshot
        lap_times.clear()                            # a new session
        LapTimeComponent.fastest_lap(best_laps)      # stateless, on the class
        ```
    """

    def __init__(self) -> None:
        # The last known best lap of every car, by car index.
        self._best_laps: dict[int, float] = {}

    def clear(self) -> None:
        """
        Forget the best laps of all cars.

        Called when a new session starts or the session restarts.

        Returns:
            None.
        """
        self._best_laps.clear()

    def update_best_laps(self, best_lap_times: list[float]) -> list[float]:
        """
        Remember the known best laps and return the best lap of every car.

        A car that is not in the session world (iRacing sends -1, see the
        class docstring) keeps its last known best lap.

        Examples:
            ```
            update_best_laps([79.5, 82.0, -1])  >>> [79.5, 82.0, -1]    # car 2: no lap yet
            update_best_laps([-1,   81.4, -1])  >>> [79.5, 81.4, -1]    # car 0 left
            clear()
            update_best_laps([-1,   -1,   -1])  >>> [-1,   -1,   -1]    # a new session
            ```
        Args:
            best_lap_times: Best lap by car index (CarIdxBestLapTime).

        Returns:
            The best lap by car index, -1 for a car without a known one.
        """
        best_laps = []

        for idx, lap_time in enumerate(best_lap_times):
            if self.is_valid_lap_time(lap_time):
                self._best_laps[idx] = lap_time
            best_laps.append(self._best_laps.get(idx, lap_time))

        return best_laps

    @staticmethod
    def is_valid_lap_time(lap_time: float) -> bool:
        """
        Return True if a lap time is known (iRacing sends -1 if it is not).

        Not for CarIdxEstTime, where 0 is a car exactly on the S/F line.
        """
        return lap_time > 0

    @classmethod
    def fastest_lap(cls, lap_times: Iterable[float]) -> float | None:
        """Return the fastest known lap time, None if all are unknown."""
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
        """Return the fastest known lap of a car class, None without one."""
        return cls.fastest_lap(
            best_lap_times[idx]
            for idx, car in cars.items()
            if car.class_id == class_id
        )

    @classmethod
    def pace_lap_time(
        cls,
        best_lap: float,
        est_lap_time: float,
    ) -> float:
        """Return the best lap of a car, or its reference lap without one."""
        if cls.is_valid_lap_time(best_lap):
            return best_lap

        return est_lap_time
