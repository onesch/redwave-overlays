from dataclasses import dataclass

from backend.components.car import CarContext


@dataclass(frozen=True)
class RadarContext:
    """
    Container with radar-related telemetry data.

    Attributes:
        player_idx (int):
            Car index of the player.
        cars (dict[int, CarContext]):
            Race cars keyed by car index, without the pace car
            (see CarComponent.race_cars).
        dist_ahead (float):
            Distance to the car ahead in meters (CarDistAhead), a very
            large value (500000) without a car ahead.
        dist_behind (float):
            Distance to the car behind in meters (CarDistBehind), a very
            large value (500000) without a car behind.
        car_left_right (int):
            Sides of the player with cars (CarLeftRight), one of the
            irsdk.CarLeftRight values.
        track_length_m (float):
            Track length in meters.
            
    Used by RadarService to pass pre-fetched, consistent telemetry data
    into the snapshot.
    """
    player_idx: int
    cars: dict[int, CarContext]
    dist_ahead: float
    dist_behind: float
    car_left_right: int
    track_length_m: float
