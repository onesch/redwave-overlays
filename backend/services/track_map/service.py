from typing import Any

from backend.components.car import CarComponent
from backend.components.car_class import CarClassComponent
from backend.components.lap_relation import LapRelationComponent
from backend.components.session import SessionComponent, SessionContext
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
        self.session = SessionComponent()

        # Persistent geometry cache: survives app restarts.
        self._track_loader = TrackGeometryLoader(
            TrackGeometryCache(get_user_data_path() / TRACK_CACHE_FILENAME)
        )

        super().__init__(irsdk_service)

    def _build_context(self, state: IRSDKState | None = None) -> TrackMapContext:
        """
        Returns a TrackMapContext with up-to-date data.
        Overridden method from BaseService.
        Still reads iRacing through self.irsdk, the state is not used yet.
        """
        weekend_info: dict[str, Any] = self.irsdk.get_value("WeekendInfo") or {}
        driver_info = self.irsdk.get_value("DriverInfo") or {}
        lap_dist_pct = self.irsdk.get_value("CarIdxLapDistPct") or []
        player_idx: int = self.irsdk.get_value("PlayerCarIdx")

        cars = CarComponent.race_cars(
            drivers=driver_info.get("Drivers", []),
            lap_dist_pct=lap_dist_pct,
            est_times=self.irsdk.get_value("CarIdxEstTime") or [],
            is_pitroad=self.irsdk.get_value("CarIdxOnPitRoad") or [],
        )
        laps = LapRelationComponent.normalize_laps(
            self.irsdk.get_value("CarIdxLap") or []
        )
        session = SessionContext(
            session_id=weekend_info["SessionID"],
            session_num=self.irsdk.get_value("SessionNum"),
            session_time=self.irsdk.get_value("SessionTime"),
        )
        is_session_changed = self.session.is_changed(session)

        return TrackMapContext(
            cars=cars,
            multiclass=CarClassComponent.is_multiclass(cars),
            player_idx=player_idx,
            lap_deltas=LapRelationComponent.compute(
                laps=laps,
                lap_dist_pct=lap_dist_pct,
                reference_idx=player_idx,
            ),
            is_session_changed=is_session_changed,
            track=self._track_loader.get(weekend_info["TrackID"]),
        )

    def _build_snapshot(self, ctx: TrackMapContext) -> dict[str, Any]:
        """
        Generates the snapshot for the API.
        Overridden method from BaseService.
        """
        return {
            "player_car_idx": ctx.player_idx,
            "is_session_changed": ctx.is_session_changed,
            "multiclass": ctx.multiclass,
            "cars": [self._build_car_data(idx, ctx) for idx in ctx.cars],
            "track": ctx.track,
        }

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
            "lap_relation": LapRelationComponent.relation(ctx.lap_deltas.get(idx)),
        }
