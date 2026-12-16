from dataclasses import dataclass

from backend.components.car import CarContext


@dataclass(frozen=True)
class TrackMapContext:
    """
    Container with track map telemetry data.

    Attributes:
        cars (dict[int, CarContext]):
            Race cars keyed by car index, without the pace car
            (see CarComponent.race_cars).
        multiclass (bool):
            Whether the session contains multiple car classes.
        player_idx (int):
            Car index of the player.
        lap_deltas (dict[int, int]):
            Whole laps each car is ahead (positive) or behind (negative) of
            the player, keyed by car index (see LapRelationComponent).

    Used by TrackMapService to pass pre-fetched, consistent telemetry data
    into the snapshot.
    """

    cars: dict[int, CarContext]
    multiclass: bool
    player_idx: int
    lap_deltas: dict[int, int]
