import httpx
import pytest
from types import SimpleNamespace

from backend.components.driver import DriverComponent
from backend.services.track_map import service as track_map_service
from backend.services.track_map import track_api
from backend.services.track_map.context import TrackMapContext
from backend.services.track_map.service import (
    TrackMapCarBuilder,
    TrackMapService,
)


@pytest.fixture
def mock_service(mock_values: dict) -> TrackMapService:
    """
    Returns the TrackMapService initialized with mock values.
    """
    return TrackMapService(mock_values)


@pytest.fixture
def mock_builder() -> TrackMapCarBuilder:
    """
    Returns an initialized TrackMapCarBuilder object.
    """
    return TrackMapCarBuilder()


@pytest.fixture
def mock_ctx(mock_values: dict) -> TrackMapContext:
    """
    Returns the TrackMapContext with mocked data from mock_values fixture.
    """
    defaults = {
        "drivers": mock_values.get_value("DriverInfo")["Drivers"],
        "lap_dist_pct": mock_values.get_value("CarIdxLapDistPct"),
        "is_pitroad": mock_values.get_value("CarIdxOnPitRoad"),
        "positions": mock_values.get_value("CarIdxPosition"),
        "class_positions": mock_values.get_value(
            "CarIdxClassPosition"
        ),
        "multiclass": False,
        "player_idx": mock_values.get_value("PlayerCarIdx"),
    }

    def _make_ctx(**overrides):
        data = {**defaults, **overrides}
        # Keyed by car index like TrackMapService._build_context() does.
        data["drivers"] = DriverComponent.race_drivers(data["drivers"])
        return TrackMapContext(**data)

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
        "CarIdxPosition": [1, 2],
        "CarIdxClassPosition": [0, 1],
        "DriverInfo": {
            "Drivers": [
                {
                    "CarIdx": 0,
                    "CarIsPaceCar": 0,
                    "CarNumber": "12",
                    "CarClassColor": 16711680,
                    "CarClassID": 1,
                },
                {
                    "CarIdx": 1,
                    "CarIsPaceCar": 0,
                    "CarNumber": "8",
                    "CarClassColor": 16711680,
                    "CarClassID": 1,
                }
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
