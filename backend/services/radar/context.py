from dataclasses import dataclass


@dataclass
class RadarContext:
    """
    Immutable container with radar-related telemetry data.

    Attributes:
        player_idx (int):
            Index of the player's car in the lap_dist_pct list.
        drivers (dict[int, dict]):
            Race drivers keyed by car index, without the pace car
            (see DriverComponent.race_drivers).
        is_pitroad (list[bool]):
            Whether each car is on pit road (CarIdxOnPitRoad).
        dist_ahead (float | None):
            Distance to the car ahead in meters.
            None if not available or suppressed.
        dist_behind (float | None):
            Distance to the car behind in meters.
            None if not available or suppressed.
        car_left_right (int):
            Indicator of cars on the left or right sides.
            Used to determine side alerts
            (e.g., CLR_LEFT, CLR_RIGHT, CLR_BOTH).
        lap_dist_pct (list[float]):
            List of lap distance percentages for all cars in the session.
        track_length_m (float | None):
            Track length in meters.
            
    Used by RadarService to pass pre-fetched, consistent telemetry data
    into snapshot builders.
    """
    player_idx: int
    drivers: dict[int, dict]
    is_pitroad: list[bool]
    dist_ahead: float | None
    dist_behind: float | None
    car_left_right: int
    lap_dist_pct: list[float]
    track_length_m: float | None
