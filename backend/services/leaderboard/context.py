from dataclasses import dataclass, field

from backend.components.car import CarContext
from backend.components.track_time_line import TrackTimeLineComponent


@dataclass
class LeaderboardContext:
    """
    Container for leaderboard telemetry data for a racing session.

    Attributes:
        cars (dict[int, CarContext]):
            Race cars keyed by car index, without the pace car
            (see CarComponent.race_cars).
        multiclass (bool):
            Whether the session contains multiple car classes.
        player_idx (int):
            Car index of the player, read once per snapshot.
        positions (list[int]):
            Overall race positions by car index.
        class_positions (list[int]):
            Class positions by car index.
        lap_dist_pct (list[float]):
            Lap distance by car index (CarIdxLapDistPct), for the lap
            relations of all cars.
        is_pitroad (list[bool]):
            Pit road state by car index (CarIdxOnPitRoad), for the pit stops
            of all cars.
        last_lap_times (list[float]):
            Last lap time of each driver in seconds.
        best_lap_times (list[float]):
            Best lap time of each driver in seconds.
        laps_started (list[int]):
            Number of laps started by each driver.
        radio_transmit_car_idx (int):
            Car index of the currently transmitting driver, or -1 when the
            radio is idle.
        session_fastest_lap (float | None):
            Cached fastest valid best lap across the whole session, None if
            no valid laps exist.
        class_fastest_laps (dict[int, float | None]):
            Cached fastest valid best lap, keyed by CarClassID.
        irating_deltas (dict[int, int]):
            iRating change of each car if the race ended now, keyed by car
            index; only the placed cars with an iRating
            (see IRatingComponent.deltas).
        sof (int):
            Strength of Field for the displayed leaderboard class.
        places (list[int | None]):
            Place of each car shown on the leaderboard, by car index: the
            class place in a multiclass session, otherwise the overall
            place; the starting place until the car is classified, None
            for a car without a place (see PositionComponent.places).
        lap_deltas (dict[int, int]):
            Whole laps each car is ahead (positive) or behind (negative) of
            the player, keyed by car index (see LapRelationComponent).
        track_time_line (TrackTimeLineComponent):
            Time line of the lap at the player's car pace, learned from the
            player's class; used for the time gaps to all cars. Kept by
            LeaderboardService across snapshots.
        pit_labels (dict[int, str]):
            Pit label of each car with a pit stop ("IN L5", "OUT L6", "L6"),
            keyed by car index (see PitStopComponent).

    Used by LeaderboardService to build the leaderboard rows.
    """

    # Telemetry, read from irsdk when the context is created.
    cars: dict[int, CarContext]
    multiclass: bool
    player_idx: int
    positions: list[int]
    class_positions: list[int]
    lap_dist_pct: list[float]
    is_pitroad: list[bool]
    last_lap_times: list[float]
    best_lap_times: list[float]
    laps_started: list[int]
    radio_transmit_car_idx: int
    # Set in LeaderboardService._build_context() after the context is created.
    session_fastest_lap: float | None = None
    class_fastest_laps: dict[int, float | None] = field(default_factory=dict)
    irating_deltas: dict[int, int] = field(default_factory=dict)
    sof: int = 0
    places: list[int | None] = field(default_factory=list)
    lap_deltas: dict[int, int] = field(default_factory=dict)
    track_time_line: TrackTimeLineComponent = field(
        default_factory=TrackTimeLineComponent
    )
    pit_labels: dict[int, str] = field(default_factory=dict)
