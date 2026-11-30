from typing import Any, Literal

from backend.components.lap_time import LapTimeComponent


class SessionComponent:
    """
    The current session of SessionInfo: which session runs now, how long it
    lasts in time and laps and how they are shown.
    """

    @staticmethod
    def current_session(session_info: dict[str, Any]) -> dict[str, Any]:
        """
        Return the entry of SessionInfo.Sessions that runs now.

        A weekend has several sessions (practice, qualify, race);
        CurrentSessionNum is the index of the current one.

        Exemplar:

            session_info = {
                "CurrentSessionNum": 1,
                "Sessions": [{"SessionType": "Practice"},
                             {"SessionType": "Race"}],
            }

            current_session(session_info) >>> {"SessionType": "Race"}

            current_session({"Sessions": [], "CurrentSessionNum": 0}) >>> {}

        Args:
            session_info: SessionInfo from iRacing.

        Returns:
            The current session, or an empty dict when it is not in Sessions.
        """
        sessions = session_info.get("Sessions", [])
        current_num = session_info.get("CurrentSessionNum", 0)
        return sessions[current_num] if current_num < len(sessions) else {}

    @staticmethod
    def race_time_by_laps(
        session: dict[str, Any],
        lap_time: float | None,
    ) -> float | None:
        """
        Estimate how long a race limited by laps lasts.

        Only a race with a lap limit is estimated: the laps of the session
        times the lap time of the player's car.

        Exemplar:

            session  = {"SessionType": "Race", "SessionLaps": 10}
            lap_time = 80.0

            race_time_by_laps(session, 80.0)                           >>> 800.0
            race_time_by_laps({..., "SessionLaps": "unlimited"}, 80.0) >>> None
            race_time_by_laps({"SessionType": "Practice", ...}, 80.0)  >>> None
            race_time_by_laps(session, None)                           >>> None

        Args:
            session: The current session (see current_session).
            lap_time: Lap time of the player's car in seconds.

        Returns:
            The race time in seconds, or None when it is not estimated.
        """
        session_laps: int | Literal["unlimited"] = session.get("SessionLaps")
        session_type: str = session.get("SessionType", "")

        if (
            session_laps != "unlimited"
            and session_type == "Race"
            and lap_time is not None
        ):
            return session_laps * lap_time
        return None

    @classmethod
    def total_time(
        cls,
        session: dict[str, Any],
        lap_time: float | None,
        session_time_total: float | None,
    ) -> tuple[float | None, bool]:
        """
        Return the total time of the session and whether it is an estimate.

        A race limited by laps has no fixed time, so it is estimated from
        the laps (see race_time_by_laps); otherwise SessionTimeTotal is used.
        The laps are estimated the other way round (see total_laps).

        Exemplar:

            session_time_total = 3600.0

            Race of 10 laps, lap time 80.0  >>> (800.0, True)
            Race of unlimited laps          >>> (3600.0, False)
            Practice                        >>> (3600.0, False)

        Args:
            session: The current session (see current_session).
            lap_time: Lap time of the player's car in seconds.
            session_time_total: SessionTimeTotal in seconds.

        Returns:
            (session time in seconds, True when estimated from the laps).
        """
        race_time = cls.race_time_by_laps(session, lap_time)
        if race_time is not None:
            return race_time, True
        return session_time_total, False

    @staticmethod
    def total_laps(
        session: dict[str, Any],
        lap_time: float | None,
        session_time_total: float | None,
    ) -> tuple[float | None, bool]:
        """
        Return the total laps of the session and whether it is an estimate.

        A session without a lap limit ("unlimited") is limited by time, so
        its laps are estimated: the session time divided by the lap time of
        the player's car. The time is estimated the other way round (see
        total_time).

        Exemplar:

            session_time_total = 1200.0    # 20 min
            lap_time           = 80.0

            Race of 10 laps                 >>> (10, False)
            Race of unlimited laps          >>> (15.0, True)
            Unlimited laps, no lap time     >>> (None, False)

        Args:
            session: The current session (see current_session).
            lap_time: Lap time of the player's car in seconds.
            session_time_total: SessionTimeTotal in seconds.

        Returns:
            (laps, True when estimated from the time), or (None, False)
                when the laps can not be estimated.
        """
        session_laps: int | Literal["unlimited"] | None = session.get("SessionLaps")
        if session_laps != "unlimited":
            return session_laps, False

        if session_time_total is None:
            return None, False
        if not LapTimeComponent.is_valid_lap_time(lap_time):
            return None, False
        return session_time_total / lap_time, True

    @staticmethod
    def format_laps(laps: float | None, approximate: bool = False) -> str | None:
        """
        Format the total laps of the session.

        An estimate is shown with one decimal and "~" in front, exact laps
        as a whole number.

        Exemplar:

            format_laps(10)                       >>> "10"
            format_laps(15.04, approximate=True)  >>> "~15.0"
            format_laps(None)                     >>> None      # no laps

        Args:
            laps: Total laps (see total_laps).
            approximate: Whether the laps are an estimate.

        Returns:
            The formatted laps, or `None` when they are unknown.
        """
        if laps is None:
            return None
        if approximate:
            return f"~{laps:.1f}"
        return f"{laps}"

    @staticmethod
    def format_session_time(
        seconds: float | None,
        show_seconds: bool,
        approximate: bool = False,
    ) -> str | None:
        """
        Format a session time as hours and minutes, with or without seconds.

        The time ends with the largest unit it has: "h", "m" or "s". The total
        time without seconds is never shorter than a minute, so it ends with
        "h" or "m". An estimate has "~" in front.

        Exemplar:

            format_session_time(5,    show_seconds=True)  >>> "00:05s"    # MM:SS
            format_session_time(605,  show_seconds=True)  >>> "10:05m"    # MM:SS
            format_session_time(605,  show_seconds=False) >>> "00:10m"    # HH:MM
            format_session_time(3665, show_seconds=False) >>> "01:01h"    # HH:MM
            format_session_time(3665, show_seconds=True)  >>> "01:01:05h" # HH:MM:SS
            format_session_time(None, show_seconds=True)  >>> None        # no time
            format_session_time(800, show_seconds=False, approximate=True) >>> "~00:13m"

        Args:
            seconds: Time in seconds.
            show_seconds: Whether to show the seconds (the current time) or
                only hours and minutes (the total time).
            approximate: Whether the time is an estimate (see total_time).

        Returns:
            The formatted time
                (`MM:SS`, `HH:MM:SS` or `HH:MM`, with "~" in front for an
                estimate), or `None` for a missing or negative time.
        """
        if seconds is None or seconds < 0:
            return None

        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)

        if show_seconds and hours > 0:
            text = f"{hours:02d}:{minutes:02d}:{secs:02d}h"
        elif show_seconds:
            suffix = "m" if minutes > 0 else "s"
            text = f"{minutes:02d}:{secs:02d}{suffix}"
        else:
            suffix = "h" if hours > 0 else "m"
            text = f"{hours:02d}:{minutes:02d}{suffix}"

        return f"~{text}" if approximate else text
