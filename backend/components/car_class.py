from typing import Any

# CarClassColor of a class without its own color, e.g. in single-class
# sessions.
NO_CLASS_COLOR = 0xFFFFFF


class CarClassComponent:
    """
    Car classes of a session: the pace car, multiclass sessions, whether
    two cars race in the same class and the color of a class.
    """

    @staticmethod
    def is_pace_car(driver: dict) -> bool:
        """
        Return True when a DriverInfo.Drivers entry is the pace car.

        iRacing flags the pace car with CarIsPaceCar; older sessions only
        name it "Pace Car". The pace car has its own car class, so it is left
        out of class calculations and the leaderboard.

        Example:

            is_pace_car({"CarIsPaceCar": 1})                      -> True
            is_pace_car({"UserName": "Pace Car"})                 -> True
            is_pace_car({"UserName": "Driver 1", "CarIsPaceCar": 0}) -> False

        Args:
            driver: A DriverInfo.Drivers entry.

        Returns:
            True if flagged by CarIsPaceCar or named "Pace Car".
        """
        return bool(driver.get("CarIsPaceCar")) or (
            driver.get("UserName", "").upper() == "PACE CAR"
        )

    @classmethod
    def is_multiclass(cls, drivers: list[dict]) -> bool:
        """
        Return True when the session has more than one car class.

        The pace car and entries without a class id are not counted.

        Example:

            CarClassID of the drivers:

            [4074, 4074, 4074]               -> False    # GT3 only
            [4074, 4074, 2523]               -> True     # GT3 and LMP2
            [4074, 4074, 11 (pace car)]      -> False

        Args:
            drivers: DriverInfo.Drivers entries.

        Returns:
            True if more than one CarClassID is present.
        """
        class_ids = {
            driver.get("CarClassID")
            for driver in drivers
            if driver.get("CarClassID") and not cls.is_pace_car(driver)
        }
        return len(class_ids) > 1

    @staticmethod
    def is_same_class(reference_class_id: Any, target_class_id: Any) -> bool:
        """
        Return True when two cars are in the same, known car class.

        A car with an unknown class is never in the same class: calculations
        that rely on cars sharing the class (TimeGapComponent) must not
        trust it.

        Example:

            is_same_class(4074, 4074) -> True
            is_same_class(4074, 2523) -> False
            is_same_class(4074, None) -> False
            is_same_class(None, None) -> False

        Args:
            reference_class_id: Car class of the reference car (CarClassID).
            target_class_id: Car class of the target car (CarClassID).

        Returns:
            False when either class is unknown.
        """
        return (
            reference_class_id is not None
            and target_class_id is not None
            and reference_class_id == target_class_id
        )

    @staticmethod
    def class_color(rgb: Any, multiclass: bool) -> str | None:
        """
        Return the class color to show for a car as '#rrggbb', or None.

        Class colors tell the classes apart, so they are only shown in
        multiclass sessions. iRacing sends white (NO_CLASS_COLOR) for a class
        without its own color, so white means "no color", not a white class.
        The overlays draw the color when they get one and the default color
        otherwise, without checking the session themselves.

        Example:

            CarClassColor 16711680 (0xFF0000), red GT3 class:

            class_color(0xFF0000, multiclass=True)  -> "#ff0000"
            class_color(0x00000A, multiclass=True)  -> "#00000a"  # 6 digits
            class_color(0xFF0000, multiclass=False) -> None       # one class
            class_color(0xFFFFFF, multiclass=True)  -> None       # no color
            class_color(None,     multiclass=True)  -> None

        Args:
            rgb: CarClassColor of a driver entry (0xRRGGBB integer).
            multiclass: Whether the session has more than one car class
                (see is_multiclass).

        Returns:
            The color as '#rrggbb', or None when no class color is shown.
        """
        if not multiclass or not isinstance(rgb, int) or rgb == NO_CLASS_COLOR:
            return None
        return f"#{rgb:06x}"
