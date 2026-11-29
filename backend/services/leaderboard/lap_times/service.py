from typing import Any, Literal


class LapTimeService:
    """Session time calculations of the Leaderboard service."""

    def calculate_session_time_based_on_laps(
        self,
        current_session: dict[str, Any],
        player_lap_time: float | None,
    ) -> float | None:
        """Calculate race duration from lap count and player lap time."""
        session_laps: int | Literal["unlimited"] = current_session.get("SessionLaps")
        session_type: str = current_session.get("SessionType", "")

        if (
            session_laps != "unlimited"
            and session_type == "Race"
            and player_lap_time is not None
        ):
            return session_laps * player_lap_time
        return None
