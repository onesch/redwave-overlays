from dataclasses import dataclass
from typing import Any

from backend.components.car import CarContext
from backend.components.neighbors import NeighborContext


@dataclass(frozen=True)
class LeaderboardContext:
    """
    Data of one leaderboard snapshot: the cars, their telemetry and the
    values calculated for the whole field.

    Attributes:
        cars (dict[int, CarContext]):
            Race cars keyed by car index, without the pace car
            (see CarComponent.race_cars).
        multiclass (bool):
            Whether the session has more than one car class.
        player_car_idx (int):
            Car index of the player.
        last_lap_times (list[float]):
            Last lap of every car by car index (CarIdxLastLapTime), -1 when
            unknown (see LapTimeComponent).
        best_lap_times (list[float]):
            Best lap of every car by car index (CarIdxBestLapTime), the last
            known one while the car is not in the session world, -1 when
            unknown (see LapTimeComponent.update_best_laps).
        laps_started (list[int]):
            Laps started by every car by car index (normalized CarIdxLap).
        radio_transmit_car_idx (int):
            Car index of the driver talking on the radio
            (RadioTransmitCarIdx), -1 when nobody is talking.
        places (list[int | None]):
            Place of every car by car index: the class place in a multiclass
            session, otherwise the overall place; the starting place until
            the car is classified, None for a car without a place
            (see PositionComponent.places).
        session_fastest_lap (float | None):
            Fastest best lap of the session, None without a known lap.
        class_fastest_laps (dict[int, float | None]):
            Fastest best lap of every car class, keyed by CarClassID.
        irating_deltas (dict[int, int]):
            iRating change of every car if the race ended now, keyed by car
            index; only the placed cars with an iRating
            (see IRatingComponent.deltas).
        sof (int):
            Strength of Field of the player's race, of the player's class in
            a multiclass session.
        lap_deltas (dict[int, int]):
            Whole laps every car is ahead (positive) or behind (negative) of
            the player, keyed by car index (see LapRelationComponent).
        neighbors_ahead (list[NeighborContext]):
            The closest cars ahead of the player, the closest first
            (see NeighborsComponent.closest).
        neighbors_behind (list[NeighborContext]):
            The closest cars behind the player, the closest first.
        pit_labels (dict[int, str]):
            Pit label of every car with a pit stop ("IN L5", "OUT L6", "L6"),
            keyed by car index (see PitStopComponent).
        elapsed_time (float | None):
            Seconds the session runs, starts again from 0 at the green flag
            of a race, None when unknown (see SessionComponent.elapsed_time).
        current_session (dict[str, Any]):
            Entry of SessionInfo.Sessions that runs now, for its type and
            laps (see SessionComponent.current_session).
        session_time_total (float):
            Length of the session in seconds (SessionTimeTotal).
    """

    cars: dict[int, CarContext]
    multiclass: bool
    player_car_idx: int
    last_lap_times: list[float]
    best_lap_times: list[float]
    laps_started: list[int]
    radio_transmit_car_idx: int
    places: list[int | None]
    session_fastest_lap: float | None
    class_fastest_laps: dict[int, float | None]
    irating_deltas: dict[int, int]
    sof: int
    lap_deltas: dict[int, int]
    neighbors_ahead: list[NeighborContext]
    neighbors_behind: list[NeighborContext]
    pit_labels: dict[int, str]
    elapsed_time: float | None
    current_session: dict[str, Any]
    session_time_total: float
