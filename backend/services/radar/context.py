from dataclasses import dataclass


@dataclass(frozen=True)
class RadarContext:
    """
    Data of one radar snapshot: the cars ahead, behind and beside the
    player, calculated in RadarService._build_context.

    Examples:
        ```
        A car 5 m ahead, nothing behind or beside:

        RadarContext(
            ahead_severity="warning",
            behind_severity=None,
            left_offset_ratio=None, right_offset_ratio=None,
        )
        ```
    Attributes:
        ahead_severity (str | None):
            "danger", "warning" or "clear" for the car ahead (CarDistAhead),
            None when it is not nearby (see ProximityComponent.severity). The
            overlay hides the indicator without it and dims or hides the
            radar while both severities are None.
        behind_severity (str | None):
            The same for the car behind (CarDistBehind).
        left_offset_ratio (float | None):
            How far ahead (positive) or behind (negative) the car on the left
            is, from -1.0 to 1.0, None without a car on the left
            (see ProximityComponent.side_offsets).
        right_offset_ratio (float | None):
            The same for the car on the right.
    """

    ahead_severity: str | None
    behind_severity: str | None
    left_offset_ratio: float | None
    right_offset_ratio: float | None
