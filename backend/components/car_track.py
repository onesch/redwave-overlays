from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CarTrackContext:
    """
    Track data of one car: where it is on the lap, its time scale and class.

    Built once per snapshot by a feature service from the iRacing telemetry
    arrays (one entry per car index) and the car's driver info, and passed
    to the track components (TimeGapComponent, TrackTimeLineComponent)
    instead of loose numbers, so a calculation always gets the data of one
    car together and can not mix up two cars.

    Values are taken from iRacing as they are and may be invalid
    (a negative lap distance, a missing time). The rules for them live in
    the components: LapDistanceComponent.is_valid_lap_dist,
    LapTimeComponent.is_valid_lap_time, CarClassComponent.is_same_class.

    Examples:
        ```
        A GT3 Ferrari halfway around Le Mans:

        CarTrackContext(
            lap_dist_pct=0.5,       # CarIdxLapDistPct
            est_time=115.36,        # CarIdxEstTime
            est_lap_time=230.72,    # DriverInfo.Drivers[i].CarClassEstLapTime
            class_id=4074,          # DriverInfo.Drivers[i].CarClassID
        )
        ```
    Attributes:
        lap_dist_pct (float | None):
            Part of the lap the car has covered since the S/F line, from 0.0
            to 1.0 (CarIdxLapDistPct). Negative when the car is not on the
            track (in the garage, towed, disconnected).
        est_time (float | None):
            Time the car's model needs from the S/F line to this point at its
            reference pace (CarIdxEstTime). It depends only on the car model
            and the point, not on how the car is actually driven.
        est_lap_time (float | None):
            Reference lap time of the car's model (CarClassEstLapTime): the
            time scale of `est_time`. Car models of one class can differ by
            a second or two (GT3, GT4).
        class_id (int | None):
            Car class of the car (CarClassID).
    """

    lap_dist_pct: Any = None
    est_time: Any = None
    est_lap_time: Any = None
    class_id: int | None = None
