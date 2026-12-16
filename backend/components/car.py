from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CarContext:
    """
    Data of one race car as iRacing sends it: the car, its driver, its class
    and where it is on the lap.

    Built once per snapshot by CarComponent.race_cars from the driver info
    and the telemetry arrays (one entry per car index), and passed to the
    components instead of loose numbers, so a calculation always gets the
    data of one car together and can not mix up two cars.

    Only the values of iRacing are stored here. The values calculated by an
    overlay (the place, the gaps, the pit label) stay in its own context.

    Examples:
        ```
        A GT3 Ferrari halfway around Le Mans:

        CarContext(
            idx=3,                     # DriverInfo.Drivers[i].CarIdx
            number="12",               # DriverInfo.Drivers[i].CarNumber
            user_name="Name Lastname", # DriverInfo.Drivers[i].UserName
            irating=2000,              # DriverInfo.Drivers[i].IRating
            license="A 4.99",          # DriverInfo.Drivers[i].LicString
            class_id=4074,             # DriverInfo.Drivers[i].CarClassID
            class_color=0xFF0000,      # DriverInfo.Drivers[i].CarClassColor
            est_lap_time=230.72,       # DriverInfo.Drivers[i].CarClassEstLapTime
            lap_dist_pct=0.5,          # CarIdxLapDistPct
            est_time=115.36,           # CarIdxEstTime
            is_in_pitroad=False,       # CarIdxOnPitRoad
        )
        ```
    Attributes:
        idx (int):
            Car index of the car (CarIdx), its place in the CarIdx* arrays.
        number (str):
            Number of the car (CarNumber), a string: "07" is not "7".
        user_name (str):
            Full name of the driver (UserName).
        irating (int):
            iRating of the driver (IRating), 0 for an AI driver.
        license (str):
            License class and safety rating of the driver (LicString).
        class_id (int):
            Car class of the car (CarClassID).
        class_color (int):
            Color of the car class as 0xRRGGBB (CarClassColor), white for a
            class without its own color (see CarClassComponent.class_color).
        est_lap_time (float):
            Reference lap time of the car's model (CarClassEstLapTime): the
            time scale of `est_time`. Car models of one class can differ by
            a second or two (GT3, GT4).
        lap_dist_pct (float):
            Part of the lap the car has covered since the S/F line, from 0.0
            to 1.0 (CarIdxLapDistPct). Negative when the car is not on the
            track (in the garage, towed, disconnected).
        est_time (float):
            Time the car's model needs from the S/F line to this point at its
            reference pace (CarIdxEstTime). It depends only on the car model
            and the point, not on how the car is actually driven.
        is_in_pitroad (bool):
            Whether the car is on the pit road (CarIdxOnPitRoad).
    """

    idx: int
    number: str
    user_name: str
    irating: int
    license: str
    class_id: int
    class_color: int
    est_lap_time: float
    lap_dist_pct: float
    est_time: float
    is_in_pitroad: bool


class CarComponent:
    """
    Cars of a session: the race cars by car index and the pace car.
    """

    @classmethod
    def race_cars(
        cls,
        drivers: list[dict[str, Any]],
        lap_dist_pct: list[float],
        est_times: list[float],
        is_pitroad: list[bool],
    ) -> dict[int, CarContext]:
        """
        Return the race cars of the session keyed by their car index.

        The telemetry (CarIdx* arrays) is indexed by CarIdx, not by the place
        of a driver in DriverInfo.Drivers: the list can skip car indexes, so
        every car takes its telemetry by its CarIdx. The pace car is left
        out, it does not race; to show it on the leaderboard or the track
        map, take it from DriverInfo.Drivers on its own.

        Examples:
            ```
            CarIdx of DriverInfo.Drivers: [0, 2, 3 (pace car)]
            lap_dist_pct = [0.5, -1, 0.62, 0.1]

            race_cars(drivers, lap_dist_pct, est_times, is_pitroad) >>> {
                0: CarContext(idx=0, lap_dist_pct=0.5, ...),
                2: CarContext(idx=2, lap_dist_pct=0.62, ...),
            }

            Car index 1 has no driver and is left out.
            ```
        Args:
            drivers: DriverInfo.Drivers entries.
            lap_dist_pct: Lap distance by car index (CarIdxLapDistPct).
            est_times: Estimated time by car index (CarIdxEstTime).
            is_pitroad: Pit road state by car index (CarIdxOnPitRoad).

        Returns:
            The cars without the pace car, keyed by CarIdx.
        """
        cars = {}

        for driver in drivers:
            if cls.is_pace_car(driver):
                continue

            idx = driver["CarIdx"]
            cars[idx] = CarContext(
                idx=idx,
                number=driver["CarNumber"],
                user_name=driver["UserName"],
                irating=driver["IRating"],
                license=driver["LicString"],
                class_id=driver["CarClassID"],
                class_color=driver["CarClassColor"],
                est_lap_time=driver["CarClassEstLapTime"],
                lap_dist_pct=lap_dist_pct[idx],
                est_time=est_times[idx],
                is_in_pitroad=is_pitroad[idx],
            )

        return cars

    @staticmethod
    def is_pace_car(driver: dict[str, Any]) -> bool:
        """
        Return True when a DriverInfo.Drivers entry is the pace car.

        iRacing flags the pace car with CarIsPaceCar, for the other cars it
        sends 0. The pace car is not a racing car, so it is left out of the
        race cars (see race_cars).

        Examples:
            ```
            is_pace_car({"UserName": "Pace Car", "CarIsPaceCar": 1})      >>> True
            is_pace_car({"UserName": "Name Lastname", "CarIsPaceCar": 0}) >>> False
            ```
        Args:
            driver: A DriverInfo.Drivers entry.

        Returns:
            True when flagged by CarIsPaceCar.
        """
        return driver["CarIsPaceCar"] == 1
