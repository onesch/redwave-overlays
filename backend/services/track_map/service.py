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
from backend.services.track_map.track_api import fetch_track_geometry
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

        self._current_track_id: int | None = None
        self._current_track: dict | None = None

        # Persistent geometry cache: survives app restarts.
        self._track_cache = TrackGeometryCache(
            get_user_data_path() / TRACK_CACHE_FILENAME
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
            "track": self._get_track(weekend_info.get("TrackID")),
        }

    def _get_track(self, track_id: int | None) -> dict | None:
        """
        Return the geometry of the current track.

        The geometry is looked up once per track: in the persistent cache
        first, then in the Track Map API, whose answer is saved to the cache.
        The result is kept until the track changes, also when the API has no
        geometry, so a failed request is not repeated on every snapshot.

        Examples:
            ```
            _get_track(252)  >>> {"id": 252, "points": [...], "start_finish": {...}}
            _get_track(252)  >>> the same geometry, without the cache and the API
            _get_track(341)  >>> None    # another track, the API request failed
            _get_track(None) >>> None
            ```
        Args:
            track_id: Track of the session (WeekendInfo.TrackID).

        Returns:
            The track id with the points and the start/finish line of the
                track (see TrackGeometry), None when the geometry is
                unavailable.
        """
        if track_id is None:
            return None

        if track_id == self._current_track_id:
            return self._current_track

        self._current_track_id = track_id

        geometry = self._track_cache.get(track_id)
        if geometry is None:
            geometry = fetch_track_geometry(track_id)

            if geometry is not None:
                self._track_cache.put(track_id, geometry)

        if geometry is None:
            self._current_track = None
        else:
            self._current_track = {"id": track_id, **geometry}

        return self._current_track
