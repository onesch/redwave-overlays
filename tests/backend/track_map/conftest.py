import httpx
import pytest
from types import SimpleNamespace

from backend.services.track_map import service as track_map_service
from backend.services.track_map import track_api
from typing import Callable

from backend.services.irsdk.state import IRSDKState
from backend.services.track_map.context import TrackMapContext
from backend.services.track_map.service import TrackMapService
from car_factory import make_car, make_cars, make_driver
from state_factory import make_irsdk, make_state


@pytest.fixture
def mock_state() -> Callable[..., IRSDKState]:
    """
    Returns a factory of the IRSDKState of the mocked snapshot: the player
    (car 0, number 12) at 0.3 and car 1 (number 8) at 0.2, both on the lap 5
    of track 123, the session 0 at 100.0 s. The overrides are named like the
    IRSDKState fields.
    """

    def _make_state(**overrides) -> IRSDKState:
        values = {
            "driver_info": {
                "Drivers": [
                    make_driver(0, CarNumber="12"),
                    make_driver(1, CarNumber="8"),
                ]
            },
            "weekend_info": {
                "SessionID": 1234567890,
                "Official": 1,
                "TrackID": 123,
            },
            "session_num": 0,
            "session_time": 100.0,
            "player_car_idx": 0,
            "car_idx_lap_dist_pct": [0.3, 0.2],
            "car_idx_est_time": [30.0, 20.0],
            "car_idx_on_pit_road": [False, False],
            "car_idx_lap": [5, 5],
            **overrides,
        }
        return make_state(**values)

    return _make_state


@pytest.fixture
def mock_service(mock_state) -> TrackMapService:
    """
    Returns the TrackMapService connected to the mocked snapshot.
    """
    return TrackMapService(make_irsdk(mock_state()))


@pytest.fixture
def mock_ctx() -> TrackMapContext:
    """
    Returns a factory of the TrackMapContext of a session with two cars.
    """
    defaults = {
        "cars": make_cars(
            make_car(0, number="12", lap_dist_pct=0.3),
            make_car(1, number="8", lap_dist_pct=0.2),
        ),
        "multiclass": False,
        "player_car_idx": 0,
        "lap_deltas": {},
        "is_session_changed": False,
        "track": None,
    }

    def _make_ctx(**overrides):
        return TrackMapContext(**{**defaults, **overrides})

    return _make_ctx


@pytest.fixture(autouse=True)
def user_data_dir(monkeypatch, tmp_path):
    """
    Points the track geometry cache to a temporary folder, so tests never
    read or write the real cache in the user's AppData.
    """
    monkeypatch.setattr(
        track_map_service, "get_user_data_path", lambda: tmp_path
    )
    return tmp_path


@pytest.fixture(autouse=True)
def fake_fetch(monkeypatch) -> SimpleNamespace:
    """
    Replaces the Track Map API request so tests never hit the network.
    Records requested track ids in `calls`; set `geometry` to change
    the returned value (None simulates a failed request).
    The fake_get fixture of test_track_api.py replaces it.
    """
    fake = SimpleNamespace(
        calls=[],
        geometry={
            "points": [(0.0, 0.0), (10.0, 0.0), (0.0, 0.0)],
            "start_finish": {"pct": 0.5, "direction": 1},
        },
    )

    def _get(url, timeout):
        fake.calls.append(int(url.rsplit("/", 1)[-1]))
        return httpx.Response(
            200 if fake.geometry else 500,
            request=httpx.Request("GET", url),
            json=fake.geometry or {"error": "Internal error"},
        )

    monkeypatch.setattr(track_api.httpx, "get", _get)
    return fake


@pytest.fixture(autouse=True)
def instant_thread(monkeypatch):
    """
    Runs the background request of the track geometry at once, so its result
    is ready when TrackGeometryLoader.get returns.
    """

    class InstantThread:
        def __init__(self, target, args, daemon):
            self.start = lambda: target(*args)

    monkeypatch.setattr(track_api, "Thread", InstantThread)
