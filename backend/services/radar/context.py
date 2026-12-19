from dataclasses import dataclass


@dataclass(frozen=True)
class RadarContext:
    """
    Data of one radar snapshot: the cars ahead, behind and beside the
    player, calculated in RadarService._build_context.

    A car beside the player hides the cars ahead and behind, so their
    distances are None then.

    Examples:
        ```
        A car 5 m ahead, nothing behind or beside:

        RadarContext(
            ahead_m=5.0, ahead_severity="warning", is_ahead_nearby=True,
            behind_m=None, behind_severity=None, is_behind_nearby=False,
            left_offset_ratio=None, right_offset_ratio=None,
        )
        ```
    Attributes:
        ahead_m (float | None):
            Distance to the car ahead in meters (CarDistAhead), None when it
            is not nearby or hidden by a car beside the player.
        ahead_severity (str | None):
            "danger", "warning" or "clear" for ahead_m, None without it
            (see ProximityComponent.severity).
        is_ahead_nearby (bool):
            Whether the car ahead is nearby, also when it is hidden
            (see ProximityComponent.is_nearby).
        behind_m (float | None):
            Distance to the car behind in meters (CarDistBehind), None when
            it is not nearby or hidden by a car beside the player.
        behind_severity (str | None):
            "danger", "warning" or "clear" for behind_m, None without it.
        is_behind_nearby (bool):
            Whether the car behind is nearby, also when it is hidden.
        left_offset_ratio (float | None):
            How far ahead (positive) or behind (negative) the car on the left
            is, from -1.0 to 1.0, None without a car on the left
            (see RadarService._compute_side_offset).
        right_offset_ratio (float | None):
            The same for the car on the right.
    """

    ahead_m: float | None
    ahead_severity: str | None
    is_ahead_nearby: bool
    behind_m: float | None
    behind_severity: str | None
    is_behind_nearby: bool
    left_offset_ratio: float | None
    right_offset_ratio: float | None
