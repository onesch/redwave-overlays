from typing import Literal


class PlayerComponent:
    """
    The player: where the player is, so the overlays know when to show.

    Takes the values of the player iRacing sends, such as IsOnTrack.
    """

    @staticmethod
    def location(is_on_track: bool) -> Literal["track", "garage"]:
        """
        Return "track" if the player is in the car, otherwise "garage".

        The player is on the track in the pit stall too.
        """
        return "track" if is_on_track else "garage"
