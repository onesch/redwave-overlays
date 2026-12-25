import logging
import time
import httpx
from threading import Thread
from typing import TYPE_CHECKING, Any, Literal
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
)

if TYPE_CHECKING:
    # track_cache imports TrackGeometry from this module.
    from backend.services.track_map.track_cache import TrackGeometryCache

TRACK_API_URL = (
    "https://redwave-overlays-trackmap-api.redwave-overlays.workers.dev"
    "/tracks/{track_id}"
)
# Timeout for the Track Map API request, in seconds.
REQUEST_TIMEOUT_S = 5.0
# Pause before the only repeat of a failed request.
RETRY_DELAY_S = 30.0

logger = logging.getLogger(__name__)


class StartFinish(BaseModel):
    """
    Start/finish line location and the direction of travel.

    pct: lap fraction (0-1) along the points where the line is drawn.
    direction: 1 if cars move in the order of the points, -1 otherwise.
    """

    model_config = ConfigDict(allow_inf_nan=False)

    pct: float = Field(ge=0, le=1)
    direction: Literal[1, -1]


class TrackGeometry(BaseModel):
    """
    Track geometry as returned by the Track Map API.

    The points form the track's closed loop.
    """

    model_config = ConfigDict(allow_inf_nan=False)

    points: list[tuple[float, float]] = Field(min_length=2)
    start_finish: StartFinish


class TrackGeometryLoader:
    """
    Loads the geometry of the current track: from the persistent cache first,
    then from the Track Map API, whose answer is saved to the cache.

    The API is requested in the background, the geometry is None until it
    answers. A failed request is repeated once, `RETRY_DELAY_S` later. The
    result is then kept until the track changes, even without a geometry.
    """

    def __init__(self, cache: "TrackGeometryCache"):
        self._cache = cache
        self._track_id: int | None = None
        self._track: dict[str, Any] | None = None
        # When to repeat the failed request, None when no repeat is planned.
        self._retry_at: float | None = None

    def get(self, track_id: int) -> dict[str, Any] | None:
        """
        Return the geometry of the current track.

        Called for every snapshot; the cache and the API are used only for
        a new track and for the repeat of a failed request.

        Examples:
            ```
            get(252)  >>> {"id": 252, "points": [...], "start_finish": {...}}
            get(252)  >>> the same geometry, without the cache and the API
            get(341)  >>> None    # not in the cache, the API is requested
            get(341)  >>> {"id": 341, ...}    # the API has answered
            ```
        Args:
            track_id: Track of the session (WeekendInfo.TrackID).

        Returns:
            The track id with the points and the start/finish line of the
                track (see TrackGeometry), None while the geometry is
                loading or when it is unavailable.
        """
        is_new_track = track_id != self._track_id
        is_retry_due = (
            self._retry_at is not None and time.monotonic() >= self._retry_at
        )
        if not (is_new_track or is_retry_due):
            return self._track

        self._track_id = track_id
        self._track = None
        self._retry_at = None

        geometry = self._cache.get(track_id)
        if geometry is not None:
            self._track = {"id": track_id, **geometry}
        else:
            Thread(
                target=self._load_from_api,
                args=(track_id, is_new_track),
                daemon=True,
            ).start()

        return self._track

    def _load_from_api(self, track_id: int, is_new_track: bool) -> None:
        """
        Request the geometry of a track and keep it for the next snapshots.

        Runs in its own thread. The track can change before the API answers:
        the geometry is still saved to the cache, but is not shown.

        Examples:
            ```
            _load_from_api(252, True)   >>> get(252) returns the geometry
            _load_from_api(1, True)     >>> failed, repeated in 30 s
            _load_from_api(1, False)    >>> failed again, not repeated
            ```
        Args:
            track_id: Track of the session (WeekendInfo.TrackID).
            is_new_track: Whether this is the first request for the track,
                the only one that is repeated after a failure.

        Returns:
            None.
        """
        geometry = self._request(track_id)
        if geometry is not None:
            self._cache.put(track_id, geometry)

        if track_id != self._track_id:
            return

        if geometry is not None:
            self._track = {"id": track_id, **geometry}
        elif is_new_track:
            self._retry_at = time.monotonic() + RETRY_DELAY_S

    @staticmethod
    def _request(track_id: int) -> dict[str, Any] | None:
        """
        Request the geometry from the Track Map API and validate it.

        Examples:
            ```
            _request(252)  >>> {"points": [...], "start_finish": {...}}
            _request(1)    >>> None    # HTTP 404, logged as a warning
            ```
        Args:
            track_id: Track of the session (WeekendInfo.TrackID).

        Returns:
            The points and the start/finish line of the track, None when the
                track is unavailable or the response is malformed.
        """
        url = TRACK_API_URL.format(track_id=track_id)
        try:
            response = httpx.get(url, timeout=REQUEST_TIMEOUT_S)
            response.raise_for_status()
            geometry = TrackGeometry.model_validate(response.json())
        except httpx.HTTPStatusError as e:
            retry_after = None
            try:
                error_data = e.response.json()
                retry_after = error_data.get("retry_after")
            except ValueError:
                pass
            logger.warning(
                "Track %s map unavailable: HTTP %s, retry_after=%s",
                track_id,
                e.response.status_code,
                retry_after,
            )
            return None
        except httpx.HTTPError as e:
            logger.warning("Track %s map request failed: %s", track_id, e)
            return None
        except (ValueError, ValidationError) as e:
            # ValueError covers a body that is not JSON.
            logger.warning("Track %s map response is malformed: %s", track_id, e)
            return None

        return geometry.model_dump()
