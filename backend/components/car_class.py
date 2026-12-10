from backend.components.driver import DriverComponent

# CarClassColor of a class without its own color, e.g. in single-class
# sessions.
NO_CLASS_COLOR = 0xFFFFFF


class CarClassComponent:
    """
    Car classes of a session: multiclass sessions, whether two cars race
    in the same class and the color of a class.
    """

    @staticmethod
    def is_multiclass(drivers: list[dict]) -> bool:
        """
        Return True when the session has more than one car class.

        The pace car (see DriverComponent.is_pace_car) is not counted. Class 0
        counts as a class too: every car of an AI session without classes has it.

        Examples:
            ```
            CarClassID of the drivers:

            [4074, 4074, 4074]               >>> False    # GT3 only
            [4074, 4074, 2523]               >>> True     # GT3 and LMP2
            [4074, 4074, 11 (pace car)]      >>> False
            [0, 0, 11 (pace car)]            >>> False    # AI session
            ```
        Args:
            drivers: DriverInfo.Drivers entries.

        Returns:
            True if more than one CarClassID is present.
        """
        class_ids = {
            driver["CarClassID"]
            for driver in drivers
            if not DriverComponent.is_pace_car(driver)
        }
        return len(class_ids) > 1

    @staticmethod
    def is_same_class(reference_class_id: int, target_class_id: int) -> bool:
        """
        Return True when two cars race in the same car class.

        Calculations that rely on cars sharing the class (TimeGapComponent)
        use it to choose how to compare the cars.

        Examples:
            ```
            is_same_class(4074, 4074) >>> True
            is_same_class(4074, 2523) >>> False    # GT3 and LMP2
            is_same_class(0, 0)       >>> True     # one car without classes
            ```
        Args:
            reference_class_id: Car class of the reference car (CarClassID).
            target_class_id: Car class of the target car (CarClassID).

        Returns:
            True when the class ids are equal.
        """
        return reference_class_id == target_class_id

    @staticmethod
    def class_color(rgb: int, multiclass: bool) -> str | None:
        """
        Return the class color to show for a car as '#rrggbb', or None.

        Class colors tell the classes apart, so they are only shown in
        multiclass sessions. iRacing sends white (NO_CLASS_COLOR) for a class
        without its own color, so white means "no color", not a white class.
        The overlays draw the color when they get one and the default color
        otherwise, without checking the session themselves.

        Examples:
            ```
            CarClassColor 16711680 (0xFF0000), red GT3 class:

            class_color(0xFF0000, multiclass=True)  >>> "#ff0000"
            class_color(0x00000A, multiclass=True)  >>> "#00000a"  # 6 digits
            class_color(0xFF0000, multiclass=False) >>> None       # one class
            class_color(0xFFFFFF, multiclass=True)  >>> None       # no color
            ```
        Args:
            rgb: CarClassColor of a driver entry (0xRRGGBB integer).
            multiclass: Whether the session has more than one car class
                (see is_multiclass).

        Returns:
            The color as '#rrggbb', or None when no class color is shown.
        """
        if not multiclass or rgb == NO_CLASS_COLOR:
            return None
        return f"#{rgb:06x}"
