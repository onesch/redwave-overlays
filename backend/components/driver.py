from typing import Any


class DriverComponent:
    """
    Driver of a car (DriverInfo.Drivers): the race drivers by car index, the
    pace car, the name and the radio.
    """

    @classmethod
    def race_drivers(
        cls,
        drivers: list[dict[str, Any]],
    ) -> dict[int, dict[str, Any]]:
        """
        Return the drivers of the race cars keyed by their car index.

        The telemetry (CarIdx* arrays) is indexed by CarIdx, not by the place
        of a driver in DriverInfo.Drivers: the list can skip car indexes, so
        the drivers are matched to the telemetry by their CarIdx. The pace
        car is left out, it does not race; to show it on the leaderboard or
        the track map, take it from DriverInfo.Drivers on its own.

        Examples:
            ```
            CarIdx of DriverInfo.Drivers: [0, 1, 3, 64 (pace car)]

            race_drivers(drivers) >>> {0: {...}, 1: {...}, 3: {...}}
            ```
        Args:
            drivers: DriverInfo.Drivers entries.

        Returns:
            The drivers without the pace car, keyed by CarIdx.
        """
        return {
            driver["CarIdx"]: driver
            for driver in drivers
            if not cls.is_pace_car(driver)
        }

    @staticmethod
    def is_pace_car(driver: dict[str, Any]) -> bool:
        """
        Return True when a DriverInfo.Drivers entry is the pace car.

        iRacing flags the pace car with CarIsPaceCar; older sessions only
        name it "Pace Car". The pace car is not a racing car, so it is left
        out of the race drivers (see race_drivers).

        Examples:
            ```
            is_pace_car({"CarIsPaceCar": 1})                              >>> True
            is_pace_car({"UserName": "Pace Car"})                         >>> True
            is_pace_car({"UserName": "Name Lastname", "CarIsPaceCar": 0}) >>> False
            ```
        Args:
            driver: A DriverInfo.Drivers entry.

        Returns:
            True when flagged by CarIsPaceCar or named "Pace Car".
        """
        return bool(driver.get("CarIsPaceCar")) or (
            driver.get("UserName", "").upper() == "PACE CAR"
        )

    @staticmethod
    def first_name(user_name: str) -> str:
        """
        Return the first word of the driver's name.

        Examples:
            ```
            first_name("Name Lastname")    >>> "Name"
            first_name(" SingleName ")      >>> "SingleName"
            first_name("")                  >>> ""
            ```
        Args:
            user_name: Name of the driver (UserName).

        Returns:
            The first name, or an empty string for an empty name.
        """
        names = user_name.split()
        return names[0] if names else ""

    @staticmethod
    def is_radio_transmitting(
        car_idx: int,
        radio_transmit_car_idx: int,
    ) -> bool:
        """
        Return True when the driver of a car is talking on the radio.

        iRacing sends -1 in RadioTransmitCarIdx when nobody is talking.

        Examples:
            ```
            is_radio_transmitting(3, radio_transmit_car_idx=3)        >>> True
            is_radio_transmitting(3, radio_transmit_car_idx=5)        >>> False
            is_radio_transmitting(3, radio_transmit_car_idx=-1)       >>> False  # nobody
            ```
        Args:
            car_idx: Car index of the driver (CarIdx).
            radio_transmit_car_idx: Car index of the driver who is talking
                (RadioTransmitCarIdx).

        Returns:
            True when the car index of the driver is the one talking.
        """
        return radio_transmit_car_idx != -1 and car_idx == radio_transmit_car_idx
