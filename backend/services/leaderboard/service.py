import time
from typing import Any

from backend.components.car_class import CarClassComponent
from backend.components.driver import DriverComponent
from backend.components.irating import CarIRatingContext, IRatingComponent
from backend.components.lap_distance import CarTrackContext
from backend.components.lap_relation import LapRelationComponent
from backend.components.lap_time import LapTimeComponent
from backend.components.pit_stop import PitStopComponent
from backend.components.position import PositionComponent
from backend.components.session import SessionComponent
from backend.components.track_time_line import TrackTimeLineComponent
from backend.services.base import BaseService
from backend.services.leaderboard.car_data_builder import CarDataBuilder
from backend.services.leaderboard.context import LeaderboardContext
from backend.services.leaderboard.neighbors import NeighborsService


class LeaderboardService(BaseService):
    """Main service for building leaderboard data."""

    def __init__(self, irsdk_service):
        builder = CarDataBuilder()
        super().__init__(irsdk_service, builder)
        self.neighbors = NeighborsService(builder)
        # Stateful components: they remember across snapshots, so they live in
        # the service. Stateless components are called on the class.
        self.track_time_line = TrackTimeLineComponent()
        self.pit_stops = PitStopComponent()
        self.session = SessionComponent()

    def _build_snapshot(self, ctx: LeaderboardContext) -> dict[str, Any]:
        """
        Generates the snapshot for the API.
        Overridden method from BaseService.
        """
        player_idx = ctx.player_idx

        return {
            "status": "ok",
            "player": self.builder.build(player_idx, ctx),
            "neighbors": self.neighbors.get_neighbors(player_idx, ctx),
            "session_progress": self._build_session_progress(player_idx, ctx),
            "sof": ctx.sof,
        }

    def _build_context(self) -> LeaderboardContext | None:
        """
        Returns LeaderboardContext with up-to-date leaderboard data.
        Overridden method from BaseService.
        """
        driver_info: dict[str, Any] = self.irsdk.get_value("DriverInfo") or {}
        drivers: list[dict[str, Any]] = driver_info.get("Drivers", []) or []
        player_idx: int = self.irsdk.get_value("PlayerCarIdx")

        if not drivers:
            return None

        # Raw telemetry of the snapshot.
        ctx = LeaderboardContext(
            drivers=drivers,
            positions=self.irsdk.get_value("CarIdxPosition") or [],
            class_positions=self.irsdk.get_value("CarIdxClassPosition") or [],
            last_lap_times=self.irsdk.get_value("CarIdxLastLapTime") or [],
            best_lap_times=self.irsdk.get_value("CarIdxBestLapTime") or [],
            laps_started=LapRelationComponent.normalize_laps(
                self.irsdk.get_value("CarIdxLap") or []
            ),
            lap_dist_pct=self.irsdk.get_value("CarIdxLapDistPct") or [],
            is_pitroad=self.irsdk.get_value("CarIdxOnPitRoad") or [],
            multiclass=CarClassComponent.is_multiclass(drivers),
            est_times=self.irsdk.get_value("CarIdxEstTime") or [],
            radio_transmit_car_idx=self.irsdk.get_value("RadioTransmitCarIdx"),
            player_idx=player_idx,
        )

        # Places and lap times.
        ctx.places = self._build_places(ctx)
        ctx.session_fastest_lap = LapTimeComponent.fastest_lap(ctx.best_lap_times)
        ctx.class_fastest_laps = {
            class_id: LapTimeComponent.class_fastest_lap(
                best_lap_times=ctx.best_lap_times,
                drivers=drivers,
                class_id=class_id,
            )
            for class_id in {driver.get("CarClassID") for driver in drivers}
        }

        # iRating, calculated from the places.
        irating_cars = self._build_irating_cars(ctx.drivers, ctx.places)
        ctx.irating_deltas = IRatingComponent.deltas(irating_cars)
        ctx.sof = self._calculate_sof(irating_cars, ctx)

        # Track: laps relative to the player, the time line and the pits.
        ctx.lap_deltas = LapRelationComponent.compute(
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

    def _build_places(self, ctx: LeaderboardContext) -> list[int | None]:
        """
        Return the place to show for every car.

        The class place in a multiclass session, the overall place otherwise
        (see PositionComponent.places).

        Args:
            ctx: Leaderboard context of the current snapshot.

        Returns:
            The place of every car by car index, None for a car without one.
        """
        qualify_info: dict[str, Any] = self.irsdk.get_value("QualifyResultsInfo") or {}
        starting_positions, starting_class_positions = (
            PositionComponent.starting_positions(qualify_info.get("Results") or [])
        )

        if ctx.multiclass:
            return PositionComponent.places(
                ctx.class_positions, starting_class_positions
            )
        return PositionComponent.places(ctx.positions, starting_positions)

    @staticmethod
    def _build_car_track_data(
        drivers: list[dict[str, Any]],
        lap_dist_pct: list[float],
        est_times: list[float],
    ) -> dict[int, CarTrackContext]:
        """
        Collect the track data of every car for the track components.

        The neighbors and the time line use the same values. A car missing
        from any of the sources has no track data.

        Examples:
            ```
            drivers      = [{"CarClassID": 4074, "CarClassEstLapTime": 230.72},
                            {"CarClassID": 4074, "CarClassEstLapTime": 232.76},
                            {"CarClassID": 2523, "CarClassEstLapTime": 211.4}]
            lap_dist_pct = [0.5, 0.62]
            est_times    = [115.36, 144.31]

            _build_car_track_data(drivers, lap_dist_pct, est_times) >>> {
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

        The time line is cleared when the track, the player's class or its
        reference lap changes. Each recorded time is rescaled to the player's car.

        Examples:
            ```
            Player: Ferrari GT3 (class 4074, reference lap 230.72) at Le Mans.

            Ferrari GT3 (player)          >>> recorded
            BMW GT3     (4074)            >>> recorded, 232.76 rescaled to 230.72
            Porsche GT3 (4074), in pits   >>> skipped
            LMP2        (2523)            >>> skipped, another class
            Pace car                      >>> skipped
            ```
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

        # Clears the time line when the track, class or reference lap changes.
        self.track_time_line.bind(
            track_id=weekend_info.get("TrackID"),
            class_id=class_id,
            est_lap_time=player_driver.get("CarClassEstLapTime"),
        )

        # Only the cars of the player's class on the track.
        for idx, driver in enumerate(ctx.drivers):
            if driver.get("CarClassID") != class_id:
                continue
            if DriverComponent.is_pace_car(driver):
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

        Runs for every car, also for the cars that are not shown. The pit
        stops of the previous session are cleared first.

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
        # A new session or a restart (see SessionComponent.is_changed).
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

    @staticmethod
    def _build_irating_cars(
        drivers: list[dict[str, Any]],
        places: list[int | None],
    ) -> list[CarIRatingContext]:
        """
        Collect the iRating data of the cars whose driver has an iRating.

        Built once per snapshot for the iRating changes and the SOF.

        Examples:
            ```
            drivers = [{"IRating": 2000, "CarClassID": 4074},
                       {"IRating": 0,    "CarClassID": 4074},    # AI driver
                       {"UserName": "Pace Car", "IRating": 0}]
            places  = [2, 1, None]

            >>> [CarIRatingContext(0, 2000, 4074, 2)]
            ```
        Args:
            drivers: DriverInfo.Drivers entries.
            places: Place of every car (see LeaderboardContext.places).

        Returns:
            iRating data of the cars, in the order of the car indexes.
        """
        cars = []

        for idx, driver in enumerate(drivers):
            if DriverComponent.is_pace_car(driver):
                continue

            # iRacing sends 0 for a driver without an iRating (an AI driver,
            # a spectator).
            irating = driver.get("IRating")
            if irating <= 0:
                continue

            cars.append(
                CarIRatingContext(
                    car_idx=idx,
                    irating=irating,
                    class_id=driver.get("CarClassID"),
                    place=places[idx],
                )
            )

        return cars

    @staticmethod
    def _calculate_sof(
        cars: list[CarIRatingContext],
        ctx: LeaderboardContext,
    ) -> int:
        """
        Return the Strength of Field of the player's race.

        In a multiclass session only the player's class is counted. Cars
        without a place are counted too.

        Examples:
            ```
            Single class:  2000, 1800, 2500                >>> 2081
            Multiclass:    GT3 (player) 2000, 1800,
                           LMP2 2500                       >>> 1897  # GT3 only
            ```
        Args:
            cars: iRating data of the cars (see _build_irating_cars).
            ctx: Leaderboard context of the current snapshot.

        Returns:
            The SOF, 0 without drivers with an iRating.
        """
        if ctx.multiclass:
            player_class_id = ctx.drivers[ctx.player_idx].get("CarClassID")
            cars = [car for car in cars if car.class_id == player_class_id]

        return IRatingComponent.sof([car.irating for car in cars])

    def _build_session_progress(
        self,
        player_idx: int,
        ctx: LeaderboardContext,
    ) -> dict[str, Any]:
        """
        Build the session progress of the player, ready to show.

        The session limit (laps or time) is shown as it is, the other one is
        estimated from the player's lap time and marked with "~".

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

        # One of the totals is the limit, the other one is estimated.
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

        The choice is made by LapTimeComponent.reference_lap_time.

        Examples:
            ```
            best_lap_times[player_idx]                = 0     # no lap yet
            drivers[player_idx]["CarClassEstLapTime"] = 82.0  >>> 82.0
            ```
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
