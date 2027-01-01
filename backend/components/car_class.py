from backend.components.car import CarContext

# CarClassColor of a class without its own color, e.g. in single-class
# sessions.
NO_CLASS_COLOR = 0xFFFFFF


class CarClassComponent:
    """
    Car classes of a session: multiclass sessions, whether two cars race
    in the same class and the color of a class.
    """

    @staticmethod
    def is_multiclass(cars: dict[int, CarContext]) -> bool:
        """
        Return True if the session has more than one car class.

        Class 0 counts too: every car of an AI session without classes has it.
        """
        class_ids = {car.class_id for car in cars.values()}
        return len(class_ids) > 1

    @staticmethod
    def is_same_class(reference_class_id: int, target_class_id: int) -> bool:
        """Return True if two cars race in the same car class."""
        return reference_class_id == target_class_id

    @staticmethod
    def class_color(rgb: int, multiclass: bool) -> str | None:
        """
        Return the class color to show for a car as '#rrggbb', or None.

        Class colors tell the classes apart, so they are only shown in
        multiclass sessions. iRacing sends white (NO_CLASS_COLOR) for a class
        without its own color.

        Examples:
            ```
            CarClassColor 16711680 (0xFF0000), red GT3 class:

            class_color(0xFF0000, multiclass=True)  >>> "#ff0000"
            class_color(0x00000A, multiclass=True)  >>> "#00000a"  # 6 digits
            class_color(0xFF0000, multiclass=False) >>> None       # one class
            class_color(0xFFFFFF, multiclass=True)  >>> None       # no color
            ```
        Args:
            rgb: Color of the car class as 0xRRGGBB (CarClassColor).
            multiclass: Whether the session has more than one car class
                (see is_multiclass).

        Returns:
            The color as '#rrggbb', or None when no class color is shown.
        """
        if not multiclass or rgb == NO_CLASS_COLOR:
            return None
        return f"#{rgb:06x}"
