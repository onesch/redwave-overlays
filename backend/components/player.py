from typing import Literal


class PlayerComponent:
    """
    The player: where the player is, so the overlays know when to show.

    Takes the values of the player iRacing sends, such as IsOnTrack.
    """

    @staticmethod
    def location(is_on_track: bool) -> Literal["track", "garage"]:
        """
        Return where the player is.

        The overlays are shown by it: always, only on the track or only in
        the garage (the display mode of the overlay on the frontend).

        Examples:
            ```
            location(is_on_track=True)   >>> "track"     # also in the pit stall
            location(is_on_track=False)  >>> "garage"
            ```
        Args:
            is_on_track: Whether the player is in the car and its physics
                run (IsOnTrack).

        Returns:
            "track" in the car, "garage" otherwise.
        """
        return "track" if is_on_track else "garage"
