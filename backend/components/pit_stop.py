# Seconds a car keeps the "OUT" label after leaving the pit road.
PIT_EXIT_HOLD_SEC = 5


class PitStopComponent:
    """
    Pit stops of every car, followed across snapshots.

    CarIdxOnPitRoad only tells whether a car is in the pits right now, so the
    lap of the stop and the exit time are remembered here. The exit time and
    the "OUT" label use iRacing session time (SessionTime).

    Examples:
        ```
        pit_stops = PitStopComponent()

        pit_stops.update(laps_started, on_pit_road, now)   # every snapshot
        pit_stops.labels(now)                             >>> {3: "IN L5"}
        pit_stops.clear()                                 # a new session
        ```
    """

    def __init__(self) -> None:
        # Lap the car was on when last seen on the pit road, by car index.
        self._pit_laps: dict[int, int] = {}
        # SessionTime when the car left the pit road, by car index.
        self._exit_times: dict[int, float] = {}

    def clear(self) -> None:
        """
        Forget all pit stops.

        Called when a new session starts or the session restarts.

        Returns:
            None.
        """
        self._pit_laps.clear()
        self._exit_times.clear()

    def update(
        self,
        laps_started: list[int],
        on_pit_road: list[bool],
        now: float,
    ) -> None:
        """
        Record the pit road state of every car for this snapshot.

        The exit time is the first moment the car was seen out of the pits,
        so the "OUT" label lasts PIT_EXIT_HOLD_SEC from the exit.

        Examples:
            ```
            now = 1000.0

            car 0: on the pit road, lap 5     >>> pit lap 5, no exit time
            car 1: pit lap 6, back on track   >>> exit time 1000.0
            car 2: never in the pits          >>> nothing stored
            ```
        Args:
            laps_started: Laps started by car index (normalized CarIdxLap).
            on_pit_road: Pit road state by car index (CarIdxOnPitRoad).
            now: Seconds since the session started (SessionTime).

        Returns:
            None. Cars missing from either array are not updated.
        """
        count = min(len(laps_started), len(on_pit_road))

        for idx in range(count):
            if on_pit_road[idx]:
                self._pit_laps[idx] = laps_started[idx]
                self._exit_times.pop(idx, None)
            elif idx in self._pit_laps:
                self._exit_times.setdefault(idx, now)

    def labels(self, now: float) -> dict[int, str]:
        """
        Return the pit label of every car with a pit stop, ready to show.

        Examples:
            ```
            PIT_EXIT_HOLD_SEC = 5, now = 1000.0

            car 0: on the pit road, lap 5                >>> "IN L5"
            car 1: pit lap 6, left at 997.0  (3 s ago)   >>> "OUT L6"
            car 2: pit lap 6, left at 990.0  (10 s ago)  >>> "L6"
            car 3: never in the pits                     >>> no label
            ```
        Args:
            now: Seconds since the session started, the same as passed
                to update().

        Returns:
            Pit labels keyed by car index (see _label).
        """
        labels: dict[int, str] = {}

        for idx, lap in self._pit_laps.items():
            label = self._label(lap, self._exit_times.get(idx), now)
            if label:
                labels[idx] = label

        return labels

    @staticmethod
    def _label(lap: int, exit_time: float | None, now: float) -> str | None:
        """
        Return the pit label of one car.

        A stop on lap 0 (before the start) has no lap to show, so the label
        says "PIT" and is gone once the "OUT" label is over.

        Examples:
            ```
            PIT_EXIT_HOLD_SEC = 5, now = 1000.0

            _label(lap=5, exit_time=None,  now)  >>> "IN L5"
            _label(lap=6, exit_time=997.0, now)  >>> "OUT L6"
            _label(lap=6, exit_time=990.0, now)  >>> "L6"
            _label(lap=0, exit_time=None,  now)  >>> "IN PIT"
            _label(lap=0, exit_time=997.0, now)  >>> "OUT PIT"
            _label(lap=0, exit_time=990.0, now)  >>> None
            ```
        Args:
            lap: Lap of the pit stop.
            exit_time: Saved SessionTime when the car left the pit road, None
                while the car is on it.
            now: Seconds since the session started.

        Returns:
            The label, None for a stop on lap 0 after the "OUT" label.
        """
        lap_text = f"L{lap}" if lap > 0 else "PIT"

        if exit_time is None:
            return f"IN {lap_text}"

        if now - exit_time <= PIT_EXIT_HOLD_SEC:
            return f"OUT {lap_text}"

        return f"L{lap}" if lap > 0 else None
