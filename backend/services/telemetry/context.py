from dataclasses import dataclass


@dataclass(frozen=True)
class TelemetryContext:
    """
    Container with the player's car telemetry data.

    Attributes:
        throttle (float):
            Throttle pedal position from 0.0 (released) to 1.0 (fully
            pressed) (Throttle).
        brake (float):
            Brake pedal position from 0.0 (released) to 1.0 (fully
            pressed) (Brake).
        gear (int):
            Current gear (Gear), -1 for reverse, 0 for neutral.
        speed_ms (float):
            Speed of the car in m/s (Speed).
        is_brake_abs (bool):
            Whether the ABS is currently reducing the brake pressure
            (BrakeABSactive).

    Used by TelemetryService to pass pre-fetched, consistent telemetry data
    into the snapshot.
    """

    throttle: float
    brake: float
    gear: int
    speed_ms: float
    is_brake_abs: bool
