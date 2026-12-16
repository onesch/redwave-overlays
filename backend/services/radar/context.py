from dataclasses import dataclass


@dataclass(frozen=True)
class RadarContext:
    """
    Container with radar-related telemetry data.

    Attributes:
        player_idx (int):
            Index of the player's car in the lap_dist_pct list.
        drivers (dict[int, dict]):
            Race drivers keyed by car index, without the pace car
            (see DriverComponent.race_drivers).
        is_pitroad (list[bool]):
            Whether each car is on pit road (CarIdxOnPitRoad).
        dist_ahead (float):
            Distance to the car ahead in meters (CarDistAhead), a very
            large value (500000) without a car ahead.
        dist_behind (float):
            Distance to the car behind in meters (CarDistBehind), a very
            large value (500000) without a car behind.
        car_left_right (int):
            Indicator of cars on the left or right sides.
            Used to determine side alerts
            (e.g., CLR_LEFT, CLR_RIGHT, CLR_BOTH).
        lap_dist_pct (list[float]):
            List of lap distance percentages for all cars in the session.
        track_length_m (float):
            Track length in meters.
            
    Used by RadarService to pass pre-fetched, consistent telemetry data
    into snapshot builders.
    """
    player_idx: int
    drivers: dict[int, dict]
    is_pitroad: list[bool]
    dist_ahead: float
    dist_behind: float
    car_left_right: int
    lap_dist_pct: list[float]
    track_length_m: float
