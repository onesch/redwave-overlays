from dataclasses import dataclass
from typing import Any, Literal

from irsdk import SessionState

from backend.services.irsdk.state import IRSDKState


@dataclass(frozen=True)
class SessionContext:
    """
    The session a snapshot belongs to: the event, the session of the event,
    its stage and its times.

    Built once per snapshot from the state (see SessionComponent.session).

    Examples:
        ```
        The race of 5 minutes of an offline event, 110 s after the green
        flag:

        SessionContext(
            session_id=0,                 # WeekendInfo.SessionID
            is_official=False,            # WeekendInfo.Official
            session_num=2,                # SessionNum
            current_session={             # SessionInfo.Sessions[2]
                "SessionType": "Race", "SessionLaps": "unlimited",
                "SessionTime": "300.0000 sec", ...
            },
            session_state=4,              # SessionState: racing
            session_time=210.6,           # SessionTime
            session_time_total=300.0,     # SessionTimeTotal
            session_time_remain=190.0,    # SessionTimeRemain
        )
        ```
    Attributes:
        session_id (int):
            Event of the session (WeekendInfo.SessionID), 0 in offline
            sessions.
        is_official (bool):
            Whether the event is official (WeekendInfo.Official). The
            practice of an official series is official too.
        session_num (int):
            Session of the event (SessionNum): the index of the practice,
            the qualify or the race in SessionInfo.Sessions.
        current_session (dict[str, Any]):
            Entry of SessionInfo.Sessions that runs now, for its type, laps
            and time limit (see SessionComponent.current_session).
        session_state (int):
            Stage of the session (SessionState), one of the
            irsdk.SessionState values.
        session_time (float):
            Seconds since the session started (SessionTime).
        session_time_total (float):
            Length of the session in seconds (SessionTimeTotal).
        session_time_remain (float):
            Seconds left in the session (SessionTimeRemain), -1 when unknown.
    """

    session_id: int
    is_official: bool
    session_num: int
    current_session: dict[str, Any]
    session_state: int
    session_time: float
    session_time_total: float
    session_time_remain: float


class SessionComponent:
    """
    The current session of SessionInfo: which session runs now, whether it
    has changed, whether it counts for iRating, how long it runs, how long it
    lasts in time and laps and how they are shown.

    is_changed() keeps the last session seen and elapsed_time() the start of
    the race, so every service that uses them has its own instance; the other
    methods are static.
    """

    def __init__(self) -> None:
        # The last (SessionID, SessionNum) and SessionTime seen by is_changed().
        self._last_key: tuple[int, int] | None = None
        self._last_session_time: float | None = None
        # SessionTime of the green flag and the last time of the race, None
        # while unknown.
        self._green_time: float | None = None
        self._race_time: float | None = None
        # Whether the race was seen before its green flag, so its first moment
        # of racing is the green flag.
        self._is_green_awaited = False

    @classmethod
    def session(cls, state: IRSDKState) -> SessionContext:
        """
        Return the session of the snapshot from the state of iRacing.

        Examples:
            ```
            state.weekend_info["SessionID"] = 0
            state.weekend_info["Official"]   = 0
            state.session_num                = 2
            state.session_info               = {"CurrentSessionNum": 2, "Sessions": [..., race]}

            session(state) >>> SessionContext(
                session_id=0, is_official=False, session_num=2,
                current_session=race,
                session_state=state.session_state, session_time=state.session_time,
                session_time_total=state.session_time_total,
                session_time_remain=state.session_time_remain,
            )
            ```
        Args:
            state: State of iRacing of the snapshot.

        Returns:
            The session of the snapshot.
        """
        return SessionContext(
            session_id=state.weekend_info["SessionID"],
            is_official=state.weekend_info["Official"] == 1,
            session_num=state.session_num,
            current_session=cls.current_session(state.session_info),
            session_state=state.session_state,
            session_time=state.session_time,
            session_time_total=state.session_time_total,
            session_time_remain=state.session_time_remain,
        )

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
            SessionID, SessionNum, SessionTime of the sessions one by one:

            0, 2, 4204.5  >>> True   # first session seen
            0, 2, 4205.5  >>> False  # same session, time goes forward
            0, 2, 0.1     >>> True   # race restarted
            0, 1, 0.2     >>> True   # race -> qualify
            7, 1, 30.0    >>> True   # another event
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

    def elapsed_time(
        self,
        is_session_changed: bool,
        session: SessionContext,
    ) -> float | None:
        """
        Return how long the session runs, a race from its green flag.

        Before the green flag it is SessionTime, at the green flag it starts
        again from 0, after the finish it is kept.

        Examples:
            ```
            Race of 300 s, the green flag at SessionTime 100.0:

            state        SessionTime  SessionTimeRemain
            parade_laps   90.0         -1.0     >>> 90.0
            racing       100.0         -1.0     >>> 0.0    # green flag
            racing       210.0        190.0     >>> 110.0
            racing       440.0          0.0     >>> 340.0  # after 300 s
            cool_down    460.0     604794.0     >>> 340.0  # finished
            ```
        Args:
            is_session_changed: Whether a new session started or the session
                restarted (see is_changed).
            session: The session of the snapshot.

        Returns:
            Seconds since the green flag in a race, SessionTime otherwise and
                when the green flag of a race without a time limit was missed.
                None when the green flag of a race with a time limit is lost.
        """
        # a new session forgets the green flag.
        if is_session_changed:
            self._green_time = None
            self._race_time = None
            self._is_green_awaited = False

        # practice and qualify return full session time.
        if session.current_session["SessionType"] != "Race":
            return session.session_time

        # the race before the green flag: gridding, warmup, parade laps,
        # return full session time.
        if session.session_state < SessionState.racing:
            self._is_green_awaited = True
            return session.session_time

        # without a time limit SessionTimeRemain stays at SessionTimeTotal.
        is_time_limited = session.current_session["SessionTime"] != "unlimited"

        # the race runs: find its green flag and count from it.
        if session.session_state == SessionState.racing:
            # SessionTimeRemain counts from the green flag:
            # green = SessionTime - (SessionTimeTotal - SessionTimeRemain).
            if is_time_limited and session.session_time_remain > 0:
                self._green_time = session.session_time - (
                    session.session_time_total - session.session_time_remain
                )
            # without a time limit the first moment of racing after the
            # parade laps is the green flag.
            elif self._is_green_awaited:
                self._green_time = session.session_time
                self._is_green_awaited = False

            if self._green_time is not None:
                self._race_time = session.session_time - self._green_time

        # the time of the race, kept after the finish; SessionTime when the
        # green flag of a race without a time limit was missed.
        if self._race_time is None and not is_time_limited:
            return session.session_time
        return self._race_time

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
    def is_irating_session(session: SessionContext) -> bool:
        """
        Return True if the session is eligible for iRating calculation.

        Only official races, qualifying sessions, and warmups count.

        Examples:
            ```
            Official, SessionType:

            1, "Race"            >>> True
            1, "Lone Qualify"    >>> True
            1, "Open Qualify"    >>> True
            1, "Warmup"          >>> True
            1, "Practice"        >>> False
            0, "Race"            >>> False  # Hosted or offline session
            ```
        Args:
            session: The session of the snapshot.

        Returns:
            True if the session is official and has an eligible session type.
        """
        session_type = session.current_session["SessionType"]

        return session.is_official and session_type in {
            "Race",
            "Lone Qualify",
            "Open Qualify",
            "Warmup",
        }

    @staticmethod
    def race_time_by_laps(
        session: SessionContext,
        lap_time: float,
    ) -> float | None:
        """
        Estimate how long a race limited by laps lasts.

        Only a race with a lap limit is estimated: the laps of the session
        times the lap time of the player's car.

        Examples:
            ```
            Lap time 80.0, session.current_session:

            {"SessionType": "Race", "SessionLaps": 10}               >>> 800.0
            {"SessionType": "Race", "SessionLaps": "unlimited"}      >>> None
            {"SessionType": "Practice", "SessionLaps": 10}           >>> None
            ```
        Args:
            session: The session of the snapshot.
            lap_time: Lap time of the player's car in seconds.

        Returns:
            The race time in seconds, or None when it is not estimated.
        """
        current_session = session.current_session
        session_laps: int | Literal["unlimited"] = current_session["SessionLaps"]

        if session_laps != "unlimited" and current_session["SessionType"] == "Race":
            return session_laps * lap_time
        return None

    @classmethod
    def total_time(
        cls,
        session: SessionContext,
        lap_time: float,
    ) -> tuple[float, bool]:
        """
        Return the total time of the session and whether it is an estimate.

        A race limited by laps has no fixed time, so it is estimated from
        the laps (see race_time_by_laps); otherwise SessionTimeTotal is used.
        The laps are estimated the other way round (see total_laps).

        Examples:
            ```
            SessionTimeTotal 3600.0, lap time 80.0:

            Race of 10 laps                 >>> (800.0, True)
            Race of unlimited laps          >>> (3600.0, False)
            Practice                        >>> (3600.0, False)
            ```
        Args:
            session: The session of the snapshot.
            lap_time: Lap time of the player's car in seconds
                (see LapTimeComponent.pace_lap_time).

        Returns:
            (session time in seconds, True when estimated from the laps).
        """
        race_time = cls.race_time_by_laps(session, lap_time)
        if race_time is not None:
            return race_time, True
        return session.session_time_total, False

    @staticmethod
    def total_laps(
        session: SessionContext,
        lap_time: float,
    ) -> tuple[float, bool]:
        """
        Return the total laps of the session and whether it is an estimate.

        A session without a lap limit ("unlimited") is limited by time, so
        its laps are estimated: the session time divided by the lap time of
        the player's car. The time is estimated the other way round (see
        total_time).

        Examples:
            ```
            SessionTimeTotal 1200.0 (20 min), lap time 80.0:

            Race of 10 laps                 >>> (10, False)
            Race of unlimited laps          >>> (15.0, True)
            ```
        Args:
            session: The session of the snapshot.
            lap_time: Lap time of the player's car in seconds
                (see LapTimeComponent.pace_lap_time).

        Returns:
            (laps, True when estimated from the time).
        """
        session_laps: int | Literal["unlimited"] = (
            session.current_session["SessionLaps"]
        )
        if session_laps != "unlimited":
            return session_laps, False

        return session.session_time_total / lap_time, True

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
        seconds: float | None,
        show_seconds: bool,
        approximate: bool = False,
    ) -> str | None:
        """
        Format a session time as hours and minutes, with or without seconds.

        The time ends with the largest unit it has: "h", "m" or "s". The total
        time without seconds is never shorter than a minute, so it ends with
        "h" or "m". An estimate has "~" in front. An unknown time stays None.

        Examples:
            ```
            format_session_time(5,    show_seconds=True)  >>> "00:05s"    # MM:SS
            format_session_time(605,  show_seconds=True)  >>> "10:05m"    # MM:SS
            format_session_time(605,  show_seconds=False) >>> "00:10m"    # HH:MM
            format_session_time(3665, show_seconds=False) >>> "01:01h"    # HH:MM
            format_session_time(3665, show_seconds=True)  >>> "01:01:05h" # HH:MM:SS
            format_session_time(800, show_seconds=False, approximate=True) >>> "~00:13m"
            format_session_time(None, show_seconds=True) >>> None
            ```
        Args:
            seconds: Time in seconds, None when unknown.
            show_seconds: Whether to show the seconds (the current time) or
                only hours and minutes (the total time).
            approximate: Whether the time is an estimate (see total_time).

        Returns:
            The formatted time
                (`MM:SS`, `HH:MM:SS` or `HH:MM`, with "~" in front for an
                estimate), None for an unknown time.
        """
        if seconds is None:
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
