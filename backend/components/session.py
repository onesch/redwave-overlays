from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True)
class SessionContext:
    """
    The session a snapshot belongs to: the event, the session of the event
    and how long it runs.

    Read once per snapshot by every service that follows the session
    changes (see SessionComponent.is_changed).

    Examples:
        ```
        The race of an offline event, 70 minutes in:

        SessionContext(
            session_id=0,         # WeekendInfo.SessionID
            session_num=2,        # SessionNum
            session_time=4204.5,  # SessionTime
        )
        ```
    Attributes:
        session_id (int):
            Event of the session (WeekendInfo.SessionID), 0 in offline
            sessions.
        session_num (int):
            Session of the event (SessionNum): the index of the practice,
            the qualify or the race in SessionInfo.Sessions.
        session_time (float):
            Seconds since the session started (SessionTime).
    """

    session_id: int
    session_num: int
    session_time: float


class SessionComponent:
    """
    The current session of SessionInfo: which session runs now, whether it
    has changed, how long it lasts in time and laps and how they are shown.

    Only is_changed() keeps state (the last session seen), so every service
    that follows session changes has its own instance; the other methods are
    static.
    """

    def __init__(self) -> None:
        # The last (SessionID, SessionNum) and SessionTime seen by is_changed().
        self._last_key: tuple[int, int] | None = None
        self._last_session_time: float | None = None

    def is_changed(self, session: SessionContext) -> bool:
        """
        Return True when a new session starts, so its state can be reset.

        A new session is another event (SessionID), another session of the
        event (SessionNum, in either direction) or a restart of the same
        session (SessionTime goes back). A replay does not count:
        rewinding it changes ReplaySessionTime, not SessionTime. The first
        session seen is new as well.

        Examples:
            ```
            SessionContext(session_id, session_num, session_time):

            is_changed(SessionContext(0, 2, 4204.5))  >>> True   # first session seen
            is_changed(SessionContext(0, 2, 4205.5))  >>> False  # same session, time goes forward
            is_changed(SessionContext(0, 2, 0.1))     >>> True   # race restarted
            is_changed(SessionContext(0, 1, 0.2))     >>> True   # race -> qualify
            is_changed(SessionContext(7, 1, 30.0))    >>> True   # another event
            ```
        Args:
            session: The session of the snapshot.

        Returns:
            True for a new session, False for the same one.
        """
        key = (session.session_id, session.session_num)
        changed = key != self._last_key
        # The same key was seen before, so the last time is known.
        restarted = (
            not changed and session.session_time < self._last_session_time
        )

        self._last_key = key
        self._last_session_time = session.session_time
        return changed or restarted

    @staticmethod
    def current_session(session_info: dict[str, Any]) -> dict[str, Any]:
        """
        Return the entry of SessionInfo.Sessions that runs now.

        A weekend has several sessions (practice, qualify, race);
        CurrentSessionNum is the index of the current one.

        Examples:
            ```
            session_info = {
                "CurrentSessionNum": 1,
                "Sessions": [
                    {"SessionNum": 0, "SessionType": "Practice", ...},
                    {"SessionNum": 1, "SessionType": "Race", ...},
                    ...,
                ],
                ...,
            }

            current_session(session_info) >>> {"SessionNum": 1, "SessionType": "Race", ...}
            ```
        Args:
            session_info: SessionInfo from iRacing.

        Returns:
            The current session.
        """
        return session_info["Sessions"][session_info["CurrentSessionNum"]]

    @staticmethod
    def race_time_by_laps(
        current_session: dict[str, Any],
        lap_time: float,
    ) -> float | None:
        """
        Estimate how long a race limited by laps lasts.

        Only a race with a lap limit is estimated: the laps of the session
        times the lap time of the player's car.

        Examples:
            ```
            current_session = {"SessionType": "Race", "SessionLaps": 10}
            lap_time        = 80.0

            race_time_by_laps(current_session, 80.0)                   >>> 800.0
            race_time_by_laps({..., "SessionLaps": "unlimited"}, 80.0) >>> None
            race_time_by_laps({"SessionType": "Practice", ...}, 80.0)  >>> None
            ```
        Args:
            current_session: Entry of SessionInfo.Sessions that runs now
                (see current_session).
            lap_time: Lap time of the player's car in seconds.

        Returns:
            The race time in seconds, or None when it is not estimated.
        """
        session_laps: int | Literal["unlimited"] = current_session["SessionLaps"]

        if session_laps != "unlimited" and current_session["SessionType"] == "Race":
            return session_laps * lap_time
        return None

    @classmethod
    def total_time(
        cls,
        current_session: dict[str, Any],
        lap_time: float,
        session_time_total: float,
    ) -> tuple[float, bool]:
        """
        Return the total time of the session and whether it is an estimate.

        A race limited by laps has no fixed time, so it is estimated from
        the laps (see race_time_by_laps); otherwise SessionTimeTotal is used.
        The laps are estimated the other way round (see total_laps).

        Examples:
            ```
            session_time_total = 3600.0

            Race of 10 laps, lap time 80.0  >>> (800.0, True)
            Race of unlimited laps          >>> (3600.0, False)
            Practice                        >>> (3600.0, False)
            ```
        Args:
            current_session: Entry of SessionInfo.Sessions that runs now
                (see current_session).
            lap_time: Lap time of the player's car in seconds
                (see LapTimeComponent.pace_lap_time).
            session_time_total: SessionTimeTotal in seconds.

        Returns:
            (session time in seconds, True when estimated from the laps).
        """
        race_time = cls.race_time_by_laps(current_session, lap_time)
        if race_time is not None:
            return race_time, True
        return session_time_total, False

    @staticmethod
    def total_laps(
        current_session: dict[str, Any],
        lap_time: float,
        session_time_total: float,
    ) -> tuple[float, bool]:
        """
        Return the total laps of the session and whether it is an estimate.

        A session without a lap limit ("unlimited") is limited by time, so
        its laps are estimated: the session time divided by the lap time of
        the player's car. The time is estimated the other way round (see
        total_time).

        Examples:
            ```
            session_time_total = 1200.0    # 20 min
            lap_time           = 80.0

            Race of 10 laps                 >>> (10, False)
            Race of unlimited laps          >>> (15.0, True)
            ```
        Args:
            current_session: Entry of SessionInfo.Sessions that runs now
                (see current_session).
            lap_time: Lap time of the player's car in seconds
                (see LapTimeComponent.pace_lap_time).
            session_time_total: SessionTimeTotal in seconds.

        Returns:
            (laps, True when estimated from the time).
        """
        session_laps: int | Literal["unlimited"] = current_session["SessionLaps"]
        if session_laps != "unlimited":
            return session_laps, False

        return session_time_total / lap_time, True

    @staticmethod
    def format_laps(laps: float, approximate: bool = False) -> str:
        """
        Format the total laps of the session.

        An estimate is shown with one decimal and "~" in front, exact laps
        as a whole number.

        Examples:
            ```
            format_laps(10)                       >>> "10"
            format_laps(15.04, approximate=True)  >>> "~15.0"
            ```
        Args:
            laps: Total laps (see total_laps).
            approximate: Whether the laps are an estimate.

        Returns:
            The formatted laps.
        """
        if approximate:
            return f"~{laps:.1f}"
        return f"{laps}"

    @staticmethod
    def format_session_time(
        seconds: float,
        show_seconds: bool,
        approximate: bool = False,
    ) -> str:
        """
        Format a session time as hours and minutes, with or without seconds.

        The time ends with the largest unit it has: "h", "m" or "s". The total
        time without seconds is never shorter than a minute, so it ends with
        "h" or "m". An estimate has "~" in front.

        Examples:
            ```
            format_session_time(5,    show_seconds=True)  >>> "00:05s"    # MM:SS
            format_session_time(605,  show_seconds=True)  >>> "10:05m"    # MM:SS
            format_session_time(605,  show_seconds=False) >>> "00:10m"    # HH:MM
            format_session_time(3665, show_seconds=False) >>> "01:01h"    # HH:MM
            format_session_time(3665, show_seconds=True)  >>> "01:01:05h" # HH:MM:SS
            format_session_time(800, show_seconds=False, approximate=True) >>> "~00:13m"
            ```
        Args:
            seconds: Time in seconds.
            show_seconds: Whether to show the seconds (the current time) or
                only hours and minutes (the total time).
            approximate: Whether the time is an estimate (see total_time).

        Returns:
            The formatted time
                (`MM:SS`, `HH:MM:SS` or `HH:MM`, with "~" in front for an
                estimate).
        """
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
