from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CarContext:
    """
    Data of one race car as iRacing sends it: the car, its driver, its class
    and where it is on the lap.

    Built by CarComponent.race_cars from the driver info and the telemetry
    arrays (one entry per car index).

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
            is_on_pit_road=False,      # CarIdxOnPitRoad
            is_ai=False,               # DriverInfo.Drivers[i].CarIsAI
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
            and the point.
        is_on_pit_road (bool):
            Whether the car is on the pit road (CarIdxOnPitRoad).
        is_ai (bool):
            Whether an AI driver drives the car (CarIsAI).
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
    is_on_pit_road: bool
    is_ai: bool


class CarComponent:
    """
    Cars of a session: the race cars by car index, the pace car and the AI
    drivers.
    """

    @classmethod
    def race_cars(
        cls,
        drivers: list[dict[str, Any]],
        lap_dist_pcts: list[float],
        est_times: list[float],
        on_pit_road: list[bool],
    ) -> dict[int, CarContext]:
        """
        Return the race cars of the session keyed by their car index.

        The telemetry (CarIdx* arrays) is indexed by CarIdx.
        DriverInfo.Drivers can skip car indexes, so every car takes its
        telemetry by its CarIdx. The pace car is left out.

        Examples:
            ```
            CarIdx of DriverInfo.Drivers: [0, 2, 3 (pace car)]
            lap_dist_pcts = [0.5, -1, 0.62, 0.1]

            race_cars(drivers, lap_dist_pcts, est_times, on_pit_road) >>> {
                0: CarContext(idx=0, lap_dist_pct=0.5, ...),
                2: CarContext(idx=2, lap_dist_pct=0.62, ...),
            }

            Car index 1 has no driver and is left out.
            ```
        Args:
            drivers: DriverInfo.Drivers entries.
            lap_dist_pcts: Lap distance by car index (CarIdxLapDistPct).
            est_times: Estimated time by car index (CarIdxEstTime).
            on_pit_road: Pit road state by car index (CarIdxOnPitRoad).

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
                lap_dist_pct=lap_dist_pcts[idx],
                est_time=est_times[idx],
                is_on_pit_road=on_pit_road[idx],
                is_ai=driver["CarIsAI"] == 1,
            )

        return cars

    @staticmethod
    def has_ai_drivers(cars: dict[int, CarContext]) -> bool:
        """
        Return True if at least one race car has an AI driver.

        Examples:
            ```
            CarIsAI of the race cars:

            [0, 0, 0]    >>> False
            [0, 1, 1]    >>> True     # the player against AI drivers
            ```
        Args:
            cars: Race cars keyed by car index (see race_cars).

        Returns:
            True if CarIsAI is set for any car.
        """
        return any(car.is_ai for car in cars.values())

    @staticmethod
    def is_pace_car(driver: dict[str, Any]) -> bool:
        """
        Return True when a DriverInfo.Drivers entry is the pace car.

        iRacing sends CarIsPaceCar 1 for the pace car and 0 for the other
        cars.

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
