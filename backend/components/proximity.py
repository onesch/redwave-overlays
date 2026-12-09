# Distance in meters at which a car ahead or behind is a danger or warning.
DANGER_M = 4.5
WARNING_M = 6.5
# Maximum distance in meters at which a car ahead or behind is shown.
MAX_SHOW_DIST = 15.0


class ProximityComponent:
    """
    Proximity of a car ahead or behind: whether it is close enough to show
    and how dangerous it is.

    Takes the distances iRacing sends in CarDistAhead and CarDistBehind.
    """

    @staticmethod
    def is_nearby(dist: float | None) -> bool:
        """
        Return whether a car is close enough to show on the radar.

        Examples:
            ```
            is_nearby(10.0) >>> True
            is_nearby(15.0) >>> True     # MAX_SHOW_DIST is included
            is_nearby(15.1) >>> False
            is_nearby(-1.0) >>> False
            is_nearby(None) >>> False    # no distance, e.g. hidden by a side car
            ```
        Args:
            dist: Distance to the car in meters.

        Returns:
            True when the distance is between 0 and MAX_SHOW_DIST meters.
        """
        return dist is not None and 0 <= dist <= MAX_SHOW_DIST

    @classmethod
    def severity(cls, dist: float | None) -> str | None:
        """
        Return the severity of a car ahead or behind.

        Examples:
            ```
            severity(4.0)  >>> "danger"     # within DANGER_M
            severity(5.0)  >>> "warning"    # within WARNING_M
            severity(10.0) >>> "clear"
            severity(20.0) >>> None         # beyond MAX_SHOW_DIST
            ```
        Args:
            dist: Distance to the car in meters.

        Returns:
            "danger", "warning" or "clear", None when the car is not nearby.
        """
        if not cls.is_nearby(dist):
            return None

        if dist <= DANGER_M:
            return "danger"

        if dist <= WARNING_M:
            return "warning"

        return "clear"
