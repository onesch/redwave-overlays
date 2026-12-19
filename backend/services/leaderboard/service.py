import time
from typing import Any

from backend.components.car import CarComponent, CarContext
from backend.components.car_class import CarClassComponent
from backend.components.driver import DriverComponent
from backend.components.irating import CarIRatingContext, IRatingComponent
from backend.components.lap_relation import LapRelationComponent
from backend.components.lap_time import LapTimeComponent
from backend.components.neighbors import NeighborContext, NeighborsComponent
from backend.components.pit_stop import PitStopComponent
from backend.components.position import PositionComponent
from backend.components.session import SessionComponent, SessionContext
from backend.components.track_time_line import TrackTimeLineComponent
from backend.services.base import BaseService
from backend.services.leaderboard.context import LeaderboardContext

# Rows of the leaderboard above and below the player.
NEIGHBORS_PER_SIDE = 3


class LeaderboardService(BaseService):
    """Main service for building leaderboard data."""

    def __init__(self, irsdk_service):
        super().__init__(irsdk_service)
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
        ahead, behind = NeighborsComponent.closest(
            player=ctx.cars[player_idx],
            cars=ctx.cars,
            time_line=ctx.track_time_line,
            per_side=NEIGHBORS_PER_SIDE,
        )

        return {
            "status": "ok",
            "player": self._build_car_data(player_idx, ctx),
            "neighbors": {
                "ahead": self._build_neighbors(ahead, ctx),
                "behind": self._build_neighbors(behind, ctx),
            },
            "session_progress": self._build_session_progress(ctx),
            "sof": ctx.sof,
        }

    def _build_context(self) -> LeaderboardContext:
        """
        Returns LeaderboardContext with up-to-date leaderboard data.
        Overridden method from BaseService.
        """
        session_info: dict[str, Any] = self.irsdk.get_value("SessionInfo") or {}
        weekend_info: dict[str, Any] = self.irsdk.get_value("WeekendInfo") or {}
        driver_info: dict[str, Any] = self.irsdk.get_value("DriverInfo") or {}
        lap_dist_pct: list[float] = self.irsdk.get_value("CarIdxLapDistPct") or []
        is_pitroad: list[bool] = self.irsdk.get_value("CarIdxOnPitRoad") or []
        player_idx: int = self.irsdk.get_value("PlayerCarIdx")
        best_lap_times: list[float] = self.irsdk.get_value("CarIdxBestLapTime") or []
        session = SessionContext(
            session_id=weekend_info["SessionID"],
            session_num=self.irsdk.get_value("SessionNum"),
            session_time=self.irsdk.get_value("SessionTime"),
        )
        is_session_changed = self.session.is_changed(session)

        # Session data
        cars = CarComponent.race_cars(
            drivers=driver_info.get("Drivers", []),
            lap_dist_pct=lap_dist_pct,
            est_times=self.irsdk.get_value("CarIdxEstTime") or [],
            is_pitroad=is_pitroad,
        )

        multiclass = CarClassComponent.is_multiclass(cars)
        places = self._build_places(multiclass)
        laps_started = LapRelationComponent.normalize_laps(
            self.irsdk.get_value("CarIdxLap") or []
        )
        irating_cars = self._build_irating_cars(cars, places)
        # The player's time line learns from every snapshot.
        self._record_track_time_line(cars, player_idx, weekend_info["TrackID"])

        return LeaderboardContext(
            cars=cars,
            multiclass=multiclass,
            player_idx=player_idx,
            last_lap_times=self.irsdk.get_value("CarIdxLastLapTime") or [],
            best_lap_times=best_lap_times,
            laps_started=laps_started,
            radio_transmit_car_idx=self.irsdk.get_value("RadioTransmitCarIdx"),
            places=places,
            session_fastest_lap=LapTimeComponent.fastest_lap(best_lap_times),
            class_fastest_laps=self._class_fastest_laps(best_lap_times, cars),
            irating_deltas=IRatingComponent.deltas(irating_cars),
            sof=self._calculate_sof(
                irating_cars, cars[player_idx].class_id, multiclass
            ),
            lap_deltas=LapRelationComponent.compute(
                laps=laps_started,
                lap_dist_pct=lap_dist_pct,
                reference_idx=player_idx,
            ),
            track_time_line=self.track_time_line,
            pit_labels=self._update_pit_stops(
                is_session_changed, laps_started, is_pitroad
            ),
            session=session,
            current_session=SessionComponent.current_session(session_info),
            session_time_total=self.irsdk.get_value("SessionTimeTotal"),
        )

    @staticmethod
    def _build_car_data(idx: int, ctx: LeaderboardContext) -> dict[str, Any]:
        """
        Return the data of one car for a leaderboard row.

        Everything calculated for the whole field (places, fastest laps,
        iRating changes, pit labels) is taken from the context.

        Examples:
            ```
            _build_car_data(3, ctx) >>> {
                "car_number": "12", "is_in_pitroad": False,
                "pos": 1, "name": "Name",
                "irating": 2000, "irating_delta": 60, "license": "A 4.99",
                "is_radio_transmitting": False,
                "class_color": "#ff0000",        # None in a single-class session
                "pit_label": "OUT L6",           # None without a pit stop
                "last_lap_seconds": 80.5, "best_lap_seconds": 79.5,
                "session_fastest_lap_seconds": 78.9,
                "class_fastest_lap_seconds": 79.5,
            }
            ```
        Args:
            idx: Car index of the car (CarIdx).
            ctx: Leaderboard context of the current snapshot.

        Returns:
            The car data sent to the frontend. The place, the iRating change,
                the class color, the pit label and the fastest laps are None
                when the car or the session has none.
        """
        car = ctx.cars[idx]

        return {
            "car_number": car.number,
            "is_in_pitroad": car.is_in_pitroad,
            "pos": ctx.places[idx],
            "name": DriverComponent.first_name(car.user_name),
            "irating": car.irating,
            "irating_delta": ctx.irating_deltas.get(idx),
            "license": car.license,
            "is_radio_transmitting": DriverComponent.is_radio_transmitting(
                idx, ctx.radio_transmit_car_idx
            ),
            "class_color": CarClassComponent.class_color(
                car.class_color, ctx.multiclass
            ),
            "pit_label": ctx.pit_labels.get(idx),
            "last_lap_seconds": ctx.last_lap_times[idx],
            "best_lap_seconds": ctx.best_lap_times[idx],
            "session_fastest_lap_seconds": ctx.session_fastest_lap,
            "class_fastest_lap_seconds": ctx.class_fastest_laps[car.class_id],
        }

    def _build_neighbors(
        self,
        neighbors: list[NeighborContext],
        ctx: LeaderboardContext,
    ) -> list[dict[str, Any]]:
        """
        Build the leaderboard rows of the cars around the player.

        The car data is extended with the lap relation and the time gap to
        the player. The distance gap only chooses the neighbors, it is not sent.

        Examples:
            ```
            NeighborContext(idx=4, gap_pct=-0.12345, gap_sec=-12.3456)

            >>> {**car data of car 4, "lap_relation": None, "gap_sec": 12.35}
            ```
        Args:
            neighbors: Neighbors of one side, the closest first
                (see NeighborsComponent.closest).
            ctx: Leaderboard context of the current snapshot.

        Returns:
            Car data of the neighbors in the same order.
        """
        rows = []

        for neighbor in neighbors:
            idx = neighbor.idx

            # The side already tells the direction, the overlay shows the
            # absolute gap.
            rows.append({
                **self._build_car_data(idx, ctx),
                "lap_relation": LapRelationComponent.relation(
                    ctx.lap_deltas.get(idx)
                ),
                "gap_sec": round(abs(neighbor.gap_sec), 2),
            })

        return rows

    def _build_places(self, multiclass: bool) -> list[int | None]:
        """
        Return the place to show for every car.

        The class place in a multiclass session, the overall place otherwise
        (see PositionComponent.places).

        Args:
            multiclass: Whether the session has more than one car class.

        Returns:
            The place of every car by car index, None for a car without one.
        """
        qualify_info: dict[str, Any] = self.irsdk.get_value("QualifyResultsInfo") or {}
        starting_positions, starting_class_positions = (
            PositionComponent.starting_positions(qualify_info.get("Results") or [])
        )

        if multiclass:
            return PositionComponent.places(
                self.irsdk.get_value("CarIdxClassPosition") or [],
                starting_class_positions,
            )
        return PositionComponent.places(
            self.irsdk.get_value("CarIdxPosition") or [],
            starting_positions,
        )

    @staticmethod
    def _class_fastest_laps(
        best_lap_times: list[float],
        cars: dict[int, CarContext],
    ) -> dict[int, float | None]:
        """
        Return the fastest best lap of every car class of the session.

        Examples:
            ```
            best_lap_times = [82.0, 79.5, 90.0, -1]
            CarClassID     = [4074, 4074, 2523, 2523]

            >>> {4074: 79.5, 2523: 90.0}
            ```
        Args:
            best_lap_times: Best lap by car index (CarIdxBestLapTime).
            cars: Race cars keyed by car index (see CarComponent.race_cars).

        Returns:
            The fastest best lap keyed by CarClassID, None for a class
                without a known lap (see LapTimeComponent.class_fastest_lap).
        """
        return {
            class_id: LapTimeComponent.class_fastest_lap(
                best_lap_times=best_lap_times,
                cars=cars,
                class_id=class_id,
            )
            for class_id in {car.class_id for car in cars.values()}
        }

    def _record_track_time_line(
        self,
        cars: dict[int, CarContext],
        player_idx: int,
        track_id: int,
    ) -> None:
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
            ```
        Args:
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            player_idx: Car index of the player.
            track_id: Track of the session (WeekendInfo.TrackID).

        Returns:
            None.
        """
        player = cars[player_idx]

        # Clears the time line when the track, class or reference lap changes.
        self.track_time_line.bind(
            track_id=track_id,
            class_id=player.class_id,
            est_lap_time=player.est_lap_time,
        )

        # Only the cars of the player's class on the track.
        for car in cars.values():
            if car.class_id != player.class_id:
                continue
            if car.is_in_pitroad:
                continue

            self.track_time_line.record(car)

    def _update_pit_stops(
        self,
        is_session_changed: bool,
        laps_started: list[int],
        is_pitroad: list[bool],
    ) -> dict[int, str]:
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
            is_session_changed: Whether a new session started or the session
                restarted (see SessionComponent.is_changed).
            laps_started: Laps started by car index (normalized CarIdxLap).
            is_pitroad: Pit road state by car index (CarIdxOnPitRoad).

        Returns:
            Pit labels keyed by car index (see PitStopComponent.labels).
        """
        if is_session_changed:
            self.pit_stops.clear()

        now = time.time()
        self.pit_stops.update(
            laps_started=laps_started,
            is_pitroad=is_pitroad,
            now=now,
        )
        return self.pit_stops.labels(now)

    @staticmethod
    def _build_irating_cars(
        cars: dict[int, CarContext],
        places: list[int | None],
    ) -> list[CarIRatingContext]:
        """
        Collect the iRating data of the cars whose driver has an iRating.

        Built once per snapshot for the iRating changes and the SOF.

        Examples:
            ```
            cars   = {0: CarContext(irating=2000, class_id=4074, ...),
                      1: CarContext(irating=0, class_id=4074, ...)}  # AI driver
            places = [2, 1]

            >>> [CarIRatingContext(0, 2000, 4074, 2)]
            ```
        Args:
            cars: Race cars keyed by car index (see CarComponent.race_cars).
            places: Place of every car (see LeaderboardContext.places).

        Returns:
            iRating data of the cars, in the order of the car indexes.
        """
        irating_cars = []

        for idx, car in cars.items():
            # iRacing sends 0 for a driver without an iRating (an AI driver,
            # a spectator).
            if car.irating <= 0:
                continue

            irating_cars.append(
                CarIRatingContext(
                    car_idx=idx,
                    irating=car.irating,
                    class_id=car.class_id,
                    place=places[idx],
                )
            )

        return irating_cars

    @staticmethod
    def _calculate_sof(
        cars: list[CarIRatingContext],
        player_class_id: int,
        multiclass: bool,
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
            player_class_id: Car class of the player (CarClassID).
            multiclass: Whether the session has more than one car class.

        Returns:
            The SOF, 0 without drivers with an iRating.
        """
        if multiclass:
            cars = [car for car in cars if car.class_id == player_class_id]

        return IRatingComponent.sof([car.irating for car in cars])

    @staticmethod
    def _build_session_progress(ctx: LeaderboardContext) -> dict[str, Any]:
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
            ctx: Leaderboard context of the current snapshot.

        Returns:
            The laps started and the formatted laps and times.
        """
        lap_time = LapTimeComponent.reference_lap_time(
            best_lap=ctx.best_lap_times[ctx.player_idx],
            est_lap_time=ctx.cars[ctx.player_idx].est_lap_time,
        )

        # One of the totals is the limit, the other one is estimated.
        time_total, time_is_estimate = SessionComponent.total_time(
            ctx.current_session, lap_time, ctx.session_time_total,
        )
        laps_total, laps_is_estimate = SessionComponent.total_laps(
            ctx.current_session, lap_time, ctx.session_time_total,
        )

        return {
            "laps_started": ctx.laps_started[ctx.player_idx],
            "laps_total": SessionComponent.format_laps(
                laps_total, approximate=laps_is_estimate,
            ),
            "time_current": SessionComponent.format_session_time(
                ctx.session.session_time, show_seconds=True,
            ),
            "time_total": SessionComponent.format_session_time(
                time_total, show_seconds=False, approximate=time_is_estimate,
            ),
        }
