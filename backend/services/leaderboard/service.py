import time
from typing import Any

from backend.components.car_class import CarClassComponent
from backend.components.lap_distance import CarTrackContext
from backend.components.lap_relation import LapRelationComponent
from backend.components.lap_time import LapTimeComponent
from backend.components.pit_stop import PitStopComponent
from backend.components.position import PositionComponent
from backend.components.session import SessionComponent
from backend.components.track_time_line import TrackTimeLineComponent
from backend.services.base import BaseService
from backend.services.irsdk.service import IRSDKService
from backend.services.leaderboard.car_data_builder import CarDataBuilder
from backend.services.leaderboard.context import LeaderboardContext
from backend.services.leaderboard.neighbors import NeighborsService
from backend.utils.irating_calculation import IRatingCalculator


class Leaderboard(BaseService):
    """Main service for building leaderboard telemetry data."""

    def __init__(self, irsdk_service):
        builder = CarDataBuilder()
        super().__init__(irsdk_service, builder)
        self.neighbors = NeighborsService(builder)
        self.irating_calculator = IRatingCalculator()
        self.lap_relation = LapRelationComponent()
        # Learned across snapshots, so it lives in the service.
        self.track_time_line = TrackTimeLineComponent()
        self.pit_stops = PitStopComponent()
        self.session = SessionComponent()

    def _build_snapshot(self, ctx: LeaderboardContext) -> dict[str, Any]:
        # Read once in _build_context(): the snapshot and the context
        # calculations (SOF, lap deltas) must use the same player car.
        player_idx = ctx.player_idx

        return {
            "status": "ok",
            "player": self.builder.build(player_idx, ctx),
            "neighbors": self.neighbors.get_neighbors(player_idx, ctx),
            "session_progress": self._build_session_progress(player_idx, ctx),
            "sof": ctx.sof,
        }

    def _build_context(self) -> LeaderboardContext | None:
        driver_info: dict[str, Any] = self.irsdk.get_value("DriverInfo") or {}
        drivers: list[dict[str, Any]] = driver_info.get("Drivers", []) or []
        player_idx: int = self.irsdk.get_value("PlayerCarIdx")

        if not drivers:
            return None

        qualify_info: dict[str, Any] = self.irsdk.get_value("QualifyResultsInfo") or {}
        starting_positions, starting_class_positions = (
            PositionComponent.starting_positions(qualify_info.get("Results") or [])
        )

        ctx = LeaderboardContext(
            drivers=drivers,
            positions=self.irsdk.get_value("CarIdxPosition") or [],
            class_positions=self.irsdk.get_value("CarIdxClassPosition") or [],
            starting_positions=starting_positions,
            starting_class_positions=starting_class_positions,
            last_lap_times=self.irsdk.get_value("CarIdxLastLapTime") or [],
            best_lap_times=self.irsdk.get_value("CarIdxBestLapTime") or [],
            laps_started=IRSDKService.normalize_laps(
                self.irsdk.get_value("CarIdxLap") or []
            ),
            lap_dist_pct=self.irsdk.get_value("CarIdxLapDistPct") or [],
            is_pitroad=self.irsdk.get_value("CarIdxOnPitRoad") or [],
            multiclass=CarClassComponent.is_multiclass(drivers),
            est_times=self.irsdk.get_value("CarIdxEstTime") or [],
            radio_transmit_car_idx=self.irsdk.get_value("RadioTransmitCarIdx"),
            player_idx=player_idx,
        )

        ctx.session_fastest_lap = LapTimeComponent.fastest_lap(ctx.best_lap_times)
        ctx.class_fastest_laps = {
            class_id: LapTimeComponent.class_fastest_lap(
                best_lap_times=ctx.best_lap_times,
                drivers=drivers,
                class_id=class_id,
            )
            for class_id in {driver.get("CarClassID") for driver in drivers}
        }
        ctx.irating_deltas = self._calculate_irating_deltas(ctx)
        ctx.sof = self._calculate_sof(ctx, player_idx)
        ctx.lap_deltas = self.lap_relation.compute(
            laps=ctx.laps_started,
            lap_dist_pct=ctx.lap_dist_pct,
            reference_idx=player_idx,
        )
        ctx.car_track_data = self._build_car_track_data(
            drivers=ctx.drivers,
            lap_dist_pct=ctx.lap_dist_pct,
            est_times=ctx.est_times,
        )
        self._record_track_time_line(ctx)
        ctx.track_time_line = self.track_time_line
        ctx.pit_labels = self._update_pit_stops(ctx)

        return ctx

    @staticmethod
    def _build_car_track_data(
        drivers: list[dict[str, Any]],
        lap_dist_pct: list[float],
        est_times: list[float],
    ) -> dict[int, CarTrackContext]:
        """
        Collect the track data of every car for the track components.

        Built once per snapshot from the telemetry arrays read in
        _build_context(), so the neighbors and the time line recording
        use the same values. A car missing from any of the sources has no
        track data, so the components never get half of a car.

        Examples:
            ```
            drivers      = [{"CarClassID": 4074, "CarClassEstLapTime": 230.72},
                            {"CarClassID": 4074, "CarClassEstLapTime": 232.76},
                            {"CarClassID": 2523, "CarClassEstLapTime": 211.4}]
            lap_dist_pct = [0.5, 0.62]
            est_times    = [115.36, 144.31]

            >>> {
                0: CarTrackContext(0.5, 115.36, 230.72, 4074),
                1: CarTrackContext(0.62, 144.31, 232.76, 4074),
            }

            Car 2 has no telemetry yet and is left out.
            ```
        Args:
            drivers: DriverInfo.Drivers entries.
            lap_dist_pct: Lap distance by car index (CarIdxLapDistPct).
            est_times: Estimated time by car index (CarIdxEstTime).

        Returns:
            Track data keyed by car index, for the cars present in all
                three sources.
        """
        count = min(len(drivers), len(lap_dist_pct), len(est_times))

        return {
            idx: CarTrackContext(
                lap_dist_pct=lap_dist_pct[idx],
                est_time=est_times[idx],
                est_lap_time=drivers[idx].get("CarClassEstLapTime"),
                class_id=drivers[idx].get("CarClassID"),
            )
            for idx in range(count)
        }

    def _record_track_time_line(self, ctx: LeaderboardContext) -> None:
        """
        Record the cars of the player's class into the player's time line.

        The time line is bound to the track, the player's class and the
        player's reference lap (cleared when any of them changes), then every
        car of the class on the track records its CarIdxEstTime; the time
        line rescales it to the player's car. Cars of another class, cars in
        the pits and the pace car are not recorded.

        Example:

            Player: Ferrari GT3 (class 4074, reference lap 230.72) at Le Mans.

            Ferrari GT3 (player)   -> recorded
            BMW GT3     (4074)     -> recorded, rescaled 232.76 -> 230.72
            Porsche GT3 (4074), in the pits     -> skipped
            LMP2        (2523)     -> skipped, another class
            Pace car               -> skipped

        Args:
            ctx: Leaderboard context of the current snapshot.

        Returns:
            None. Nothing is recorded without a valid player car.
        """
        player_idx = ctx.player_idx
        if player_idx is None or not 0 <= player_idx < len(ctx.drivers):
            return

        player_driver = ctx.drivers[player_idx]
        class_id = player_driver.get("CarClassID")
        weekend_info: dict[str, Any] = self.irsdk.get_value("WeekendInfo") or {}

        self.track_time_line.bind(
            track_id=weekend_info.get("TrackID"),
            class_id=class_id,
            est_lap_time=player_driver.get("CarClassEstLapTime"),
        )

        for idx, driver in enumerate(ctx.drivers):
            if driver.get("CarClassID") != class_id:
                continue
            if CarClassComponent.is_pace_car(driver):
                continue
            if idx < len(ctx.is_pitroad) and ctx.is_pitroad[idx]:
                continue

            car = ctx.car_track_data.get(idx)
            if car is None:
                continue

            self.track_time_line.record(car)

    def _update_pit_stops(self, ctx: LeaderboardContext) -> dict[int, str]:
        """
        Update the pit stops of all cars and return their pit labels.

        Runs once per snapshot for every car, so the pit stops are followed
        even for cars that are not shown (only the player and the neighbors
        are built). Pit stops of the previous session are cleared first
        (see SessionComponent.is_changed).

        Examples:
            ```
            Session 1, car 3 on the pit road on lap 5  >>> {3: "IN L5"}
            Session changes to 2 (or restarts)         >>> cleared >>> {}
            ```
        Args:
            ctx: Leaderboard context of the current snapshot.

        Returns:
            Pit labels keyed by car index (see PitStopComponent.labels).
        """
        weekend_info: dict[str, Any] = self.irsdk.get_value("WeekendInfo") or {}
        if self.session.is_changed(
            session_id=weekend_info.get("SessionID"),
            session_num=self.irsdk.get_value("SessionNum"),
            session_time=self.irsdk.get_value("SessionTime"),
        ):
            self.pit_stops.clear()

        now = time.time()
        self.pit_stops.update(
            laps_started=ctx.laps_started,
            is_pitroad=ctx.is_pitroad,
            now=now,
        )
        return self.pit_stops.labels(now)

    def _calculate_irating_deltas(self, ctx: LeaderboardContext) -> dict[int, int]:
        """
        Calculate iRating deltas from current leaderboard state.
        Returns mapping: UserID -> delta.
        """
        drivers = self.builder.get_irating_drivers(ctx)

        classes: dict[int, list[dict[str, Any]]] = {}

        for driver in drivers:
            if not driver["started"]:
                continue

            classes.setdefault(
                driver["class_id"],
                []
            ).append(driver)


        deltas: dict[int, int] = {}

        for class_id, class_drivers in classes.items():

            race_results = {
                driver["id"]: driver["irating"]
                for driver in class_drivers
            }

            class_deltas = self.irating_calculator.calculate(
                race_results
            )

            deltas.update(class_deltas)

        return {
            driver_id: delta
            for driver_id, delta in deltas.items()
        }

    def _calculate_sof(self, ctx: LeaderboardContext, player_idx: int) -> int:
        """Calculate Strength of Field for the active leaderboard class."""
        drivers = self.builder.get_irating_drivers(ctx)
        player_class_id = ctx.drivers[player_idx].get("CarClassID")

        race_results = {
            driver["id"]: driver["irating"]
            for driver in drivers
            if (not ctx.multiclass or driver["class_id"] == player_class_id)
        }
        return self.irating_calculator.calculate_sof(race_results)

    def _build_session_progress(
        self,
        player_idx: int,
        ctx: LeaderboardContext,
    ) -> dict[str, Any]:
        """
        Build the session progress of the player, ready to show.

        A session is limited by laps or by time: the limit is shown as it is,
        the other one is estimated from the lap time of the player's car and
        marked with "~". laps_started is the lap the player's car is on
        (CarIdxLap).

        Examples:
            ```
            Race of 20 minutes, lap time 80.0 seconds, 305.0 seconds driven,
            the player on lap 4:

            {"laps_started": 4, "laps_total": "~15.0",
             "time_current": "05:05m", "time_total": "00:20m"}

            Race of 10 laps, lap time 80.0 seconds, 305.0 seconds driven,
            the player on lap 4:

            {"laps_started": 4, "laps_total": "10",
             "time_current": "05:05m", "time_total": "~00:13m"}
            ```
        Args:
            player_idx: Car index of the player.
            ctx: Leaderboard context of the current snapshot.

        Returns:
            The laps and the formatted times, None for a value that is
                unknown.
        """
        session_info: dict[str, Any] = self.irsdk.get_value("SessionInfo") or {}

        session = SessionComponent.current_session(session_info)
        lap_time = self._player_lap_time(player_idx, ctx)
        session_time_total = self.irsdk.get_value("SessionTimeTotal")
        session_time_current = self.irsdk.get_value("SessionTime")

        time_total, time_is_estimate = SessionComponent.total_time(
            session, lap_time, session_time_total,
        )
        laps_total, laps_is_estimate = SessionComponent.total_laps(
            session, lap_time, session_time_total,
        )

        return {
            "laps_started": (
                ctx.laps_started[player_idx]
                if player_idx < len(ctx.laps_started)
                else None
            ),
            "laps_total": SessionComponent.format_laps(
                laps_total, approximate=laps_is_estimate,
            ),
            "time_current": SessionComponent.format_session_time(
                session_time_current, show_seconds=True,
            ),
            "time_total": SessionComponent.format_session_time(
                time_total, show_seconds=False, approximate=time_is_estimate,
            ),
        }

    @staticmethod
    def _player_lap_time(
        player_idx: int,
        ctx: LeaderboardContext,
    ) -> float | None:
        """
        Return the lap time of the player's car for the session estimates.

        Takes the player's values from the context arrays and lets
        LapTimeComponent.reference_lap_time() choose between them.

        Example:

            best_lap_times[player_idx]                = 0       # no lap yet
            drivers[player_idx]["CarClassEstLapTime"] = 82.0

            -> 82.0

        Args:
            player_idx: Car index of the player.
            ctx: Leaderboard context of the current snapshot.

        Returns:
            The player's best lap, else the reference lap of the car model,
            else None.
        """
        best_lap = (
            ctx.best_lap_times[player_idx]
            if player_idx < len(ctx.best_lap_times)
            else None
        )
        est_lap_time = (
            ctx.drivers[player_idx].get("CarClassEstLapTime")
            if player_idx < len(ctx.drivers)
            else None
        )
        return LapTimeComponent.reference_lap_time(
            best_lap=best_lap,
            est_lap_time=est_lap_time,
        )
