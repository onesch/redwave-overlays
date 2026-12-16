from typing import Any

from backend.components.car_class import CarClassComponent
from backend.components.driver import DriverComponent
from backend.components.lap_relation import LapRelationComponent
from backend.components.session import SessionComponent
from backend.services.base import (
    BaseService,
    BaseCarBuilder,
)
from backend.services.track_map.context import TrackMapContext
from backend.services.track_map.track_api import TrackGeometryLoader
from backend.services.track_map.track_cache import (
    TRACK_CACHE_FILENAME,
    TrackGeometryCache,
)
from backend.utils.paths import get_user_data_path


class TrackMapCarBuilder(BaseCarBuilder):
    """
    Car builder for track-map visualization.
    """

    def build(self, idx: int, ctx: TrackMapContext) -> dict:
        """
        Extends base car data with class and lap relation data.
        """
        car = super().build(idx, ctx)
        # Specific fields
        driver = ctx.drivers[idx]
        car["class_id"] = driver.get("CarClassID")
        car["class_color"] = CarClassComponent.class_color(
            driver.get("CarClassColor"), ctx.multiclass
        )
        car["lap_relation"] = LapRelationComponent.relation(
            ctx.lap_deltas.get(idx)
        )
        return car


class TrackMapService(BaseService):
    """Business logic service working with track-map data."""

    def __init__(self, irsdk_service):
        self.session = SessionComponent()

        # Persistent geometry cache: survives app restarts.
        self._track_loader = TrackGeometryLoader(
            TrackGeometryCache(get_user_data_path() / TRACK_CACHE_FILENAME)
        )

        super().__init__(irsdk_service, TrackMapCarBuilder())

    def _build_context(self) -> TrackMapContext | None:
        """
        Returns a TrackMapContext with up-to-date data.
        Overridden method from BaseService.
        """
        driver_info = self.irsdk.get_value("DriverInfo") or {}
        drivers = DriverComponent.race_drivers(driver_info.get("Drivers", []))
        if not drivers:
            return None

        multiclass: bool = CarClassComponent.is_multiclass(drivers)
        player_idx: int = self.irsdk.get_value("PlayerCarIdx")
        lap_dist_pct = self.irsdk.get_value("CarIdxLapDistPct") or []
        laps = LapRelationComponent.normalize_laps(
            self.irsdk.get_value("CarIdxLap") or []
        )

        return TrackMapContext(
            drivers=drivers,
            lap_dist_pct=lap_dist_pct,
            is_pitroad=self.irsdk.get_value("CarIdxOnPitRoad") or [],
            positions=self.irsdk.get_value("CarIdxPosition") or [],
            class_positions=self.irsdk.get_value("CarIdxClassPosition") or [],
            multiclass=multiclass,
            player_idx=player_idx,
            lap_deltas=LapRelationComponent.compute(
                laps=laps,
                lap_dist_pct=lap_dist_pct,
                reference_idx=player_idx,
            ),
        )

    def _build_snapshot(self, ctx: TrackMapContext) -> dict[str, Any]:
        """
        Generates the snapshot for the API.
        Overridden method from BaseService.
        """
        weekend_info: dict[str, Any] = (
            self.irsdk.get_value("WeekendInfo") or {}
        )

        is_session_changed = self.session.is_changed(
            session_id=weekend_info["SessionID"],
            session_num=self.irsdk.get_value("SessionNum"),
            session_time=self.irsdk.get_value("SessionTime"),
        )

        cars = []
        for idx in ctx.drivers:
            car = self.builder.build(idx, ctx)
            cars.append(
                {
                    "player_id": idx,
                    "car_number": car["car_number"],
                    "lap_dist_pct": car["lap_dist_pct"],
                    "class_id": car["class_id"],
                    "class_color": car["class_color"],
                    "lap_relation": car["lap_relation"],
                }
            )
        return {
            "status": "ok",
            "player_id": ctx.player_idx,
            "is_session_changed": is_session_changed,
            "multiclass": ctx.multiclass,
            "cars": cars,
            "track": self._track_loader.get(weekend_info["TrackID"]),
        }
