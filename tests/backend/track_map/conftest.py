import httpx
import pytest
from types import SimpleNamespace

from backend.services.track_map import service as track_map_service
from backend.services.track_map import track_api
from backend.services.track_map.context import TrackMapContext
from backend.services.track_map.service import TrackMapService
from car_factory import make_car, make_cars, make_driver


@pytest.fixture
def mock_service(mock_values: dict) -> TrackMapService:
    """
    Returns the TrackMapService initialized with mock values.
    """
    return TrackMapService(mock_values)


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
        "player_idx": 0,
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


@pytest.fixture
def fake_clock(monkeypatch) -> SimpleNamespace:
    """
    Replaces the clock of the track geometry loader; set `now` to move the time.
    """
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr(
        track_api, "time", SimpleNamespace(monotonic=lambda: clock.now)
    )
    return clock


@pytest.fixture
def mock_values_dict() -> dict:
    """
    Return dictionary containing the data
    required for testing the TrackMapService.
    """
    return {
        "PlayerCarIdx": 0,
        "SessionNum": 0,
        "SessionTime": 100.0,
        "CarIdxOnPitRoad": [False, False],
        "CarIdxLapDistPct": [0.3, 0.2],
        "CarIdxLap": [5, 5],
        "CarIdxEstTime": [30.0, 20.0],
        "DriverInfo": {
            "Drivers": [
                make_driver(0, CarNumber="12"),
                make_driver(1, CarNumber="8"),
            ]
        },
        "WeekendInfo": {
            "SessionID": 1234567890,
            "TrackID": 123,
        }
    }

@pytest.fixture
def mock_values(irsdk_mock_factory, mock_values_dict):
    """
    Returns the irsdk mock serving mock_values_dict.
    """
    return irsdk_mock_factory(mock_values_dict)
