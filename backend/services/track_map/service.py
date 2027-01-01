from typing import Any

from backend.components.car import CarComponent
from backend.components.car_class import CarClassComponent
from backend.components.lap_relation import LapRelationComponent
from backend.components.position import PositionComponent
from backend.components.session import SessionComponent
from backend.services.base import BaseService
from backend.services.irsdk.state import IRSDKState
from backend.services.track_map.context import TrackMapContext
from backend.services.track_map.track_api import TrackGeometryLoader
from backend.services.track_map.track_cache import (
    TRACK_CACHE_FILENAME,
    TrackGeometryCache,
)
from backend.utils.paths import get_user_data_path


class TrackMapService(BaseService):
    """Business logic service working with track-map data."""

    def __init__(self, irsdk_service):
        super().__init__(irsdk_service)
        # Remembers the last session across snapshots.
        self.session = SessionComponent()

        # Persistent geometry cache: survives app restarts.
        self._track_loader = TrackGeometryLoader(
            TrackGeometryCache(get_user_data_path() / TRACK_CACHE_FILENAME)
        )

    def _build_context(self, state: IRSDKState) -> TrackMapContext:
        """
        Returns a TrackMapContext with up-to-date data.
        Overridden method from BaseService.
        """
        cars = CarComponent.race_cars(
            drivers=state.driver_info["Drivers"],
            lap_dist_pcts=state.car_idx_lap_dist_pct,
            est_times=state.car_idx_est_time,
            on_pit_road=state.car_idx_on_pit_road,
        )
        session = SessionComponent.session(state)
        is_session_changed = self.session.is_changed(session)
        multiclass = CarClassComponent.is_multiclass(cars)

        # The player is alone on the track in a lone qualify.
        # Only the player's car is sent to the frontend.
        if SessionComponent.is_lone_qualify(session):
            cars = {
                idx: car
                for idx, car in cars.items()
                if idx == state.player_car_idx
            }

        return TrackMapContext(
            cars=cars,
            multiclass=multiclass,
            player_car_idx=state.player_car_idx,
            lap_deltas=LapRelationComponent.compute(
                laps=LapRelationComponent.normalize_laps(state.car_idx_lap),
                lap_dist_pcts=state.car_idx_lap_dist_pct,
                reference_idx=state.player_car_idx,
            ),
            class_places=self._build_class_places(
                qualify_results_info=state.qualify_results_info,
                class_positions=state.car_idx_class_position,
            ),
            is_session_changed=is_session_changed,
            track=self._track_loader.get(state.weekend_info["TrackID"]),
        )

    def _build_snapshot(self, ctx: TrackMapContext) -> dict[str, Any]:
        """
        Generates the snapshot for the API.
        Overridden method from BaseService.
        """
        return {
            "player_car_idx": ctx.player_car_idx,
            "is_session_changed": ctx.is_session_changed,
            "multiclass": ctx.multiclass,
            "cars": [self._build_car_data(idx, ctx) for idx in ctx.cars],
            "track": ctx.track,
        }

    @staticmethod
    def _build_class_places(
        qualify_results_info: dict[str, Any] | None,
        class_positions: list[int],
    ) -> list[int | None]:
        """
        Return the place of every car in its class.

        A car not classified yet takes its place from the qualifying
        (see PositionComponent.places).

        Args:
            qualify_results_info: QualifyResultsInfo, None without it.
            class_positions: Class place by car index (CarIdxClassPosition).

        Returns:
            The class place by car index, None for a car without one.
        """
        qualify_results = (qualify_results_info or {}).get("Results") or []
        _, starting_class_positions = PositionComponent.starting_positions(
            qualify_results
        )

        return PositionComponent.places(
            class_positions, starting_class_positions
        )

    @staticmethod
    def _build_car_data(idx: int, ctx: TrackMapContext) -> dict[str, Any]:
        """
        Return the data of one car for its marker on the track map.

        Examples:
            ```
            _build_car_data(3, ctx) >>> {
                "car_idx": 3, "car_number": "12", "lap_dist_pct": 0.6,
                "class_id": 4074,
                "class_color": "#ff0000",   # None in a single-class session
                "is_class_leader": True,    # first place in its class
                "lap_relation": "ahead",    # None on the player's lap
            }
            ```
        Args:
            idx: Car index of the car (CarIdx).
            ctx: Track map context of the current snapshot.

        Returns:
            The car data sent to the frontend.
        """
        car = ctx.cars[idx]

        return {
            "car_idx": idx,
            "car_number": car.number,
            "lap_dist_pct": car.lap_dist_pct,
            "class_id": car.class_id,
            "class_color": CarClassComponent.class_color(
                car.class_color, ctx.multiclass
            ),
            "is_class_leader": ctx.class_places[idx] == 1,
            "lap_relation": LapRelationComponent.relation(ctx.lap_deltas.get(idx)),
        }
