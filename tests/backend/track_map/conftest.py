import httpx
import pytest
from types import SimpleNamespace

from backend.services.track_map import service as track_map_service
from backend.services.track_map import track_api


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
