from dataclasses import dataclass
from typing import Any

from backend.components.car import CarContext


@dataclass(frozen=True)
class TrackMapContext:
    """
    Container with track map telemetry data.

    Attributes:
        cars (dict[int, CarContext]):
            Race cars keyed by car index, without the pace car
            (see CarComponent.race_cars). Only the player's car in a lone
            qualify.
        multiclass (bool):
            Whether the session contains multiple car classes.
        player_car_idx (int):
            Car index of the player.
        lap_deltas (dict[int, int]):
            Whole laps each car is ahead (positive) or behind (negative) of
            the player, keyed by car index (see LapRelationComponent).
        class_places (list[int | None]):
            Place of every car in its class by car index; the starting place
            until the car is classified, None for a car without a place
            (see PositionComponent.places).
        is_session_changed (bool):
            Whether a new session starts with this snapshot, so the overlay
            clears its markers (see SessionComponent.is_changed).
        track (dict[str, Any] | None):
            Geometry of the track: its id, points and start/finish line
            (see TrackGeometryLoader.get), None while it is unavailable.
    """

    cars: dict[int, CarContext]
    multiclass: bool
    player_car_idx: int
    lap_deltas: dict[int, int]
    class_places: list[int | None]
    is_session_changed: bool
    track: dict[str, Any] | None
