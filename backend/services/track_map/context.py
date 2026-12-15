from dataclasses import dataclass, field

from backend.services.base import SessionStateContext


@dataclass
class TrackMapContext(SessionStateContext):
    """
    Container with track map telemetry data.

    Attributes:
        player_idx (int):
            Car index of the player.
        lap_deltas (dict[int, int]):
            Whole laps each car is ahead (positive) or behind (negative) of
            the player, keyed by car index (see LapRelationComponent).

    Used by TrackMapCarBuilder and TrackMapService to pass pre-fetched,
    consistent telemetry data into the snapshot.
    """

    player_idx: int
    lap_deltas: dict[int, int] = field(default_factory=dict)
