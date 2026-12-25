import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def apis(monkeypatch, tmp_path):
    """
    Returns the module with the overlay streams. Its services are created on
    the import, the track geometry cache is pointed to a temporary folder.
    """
    monkeypatch.setenv("REDWAVE_USER_DATA_DIR", str(tmp_path))
    from backend.routers import apis

    return apis


@pytest.mark.parametrize(
    "path,service_name",
    [
        ("/ws/radar", "radar_service"),
        ("/ws/leaderboard", "leaderboard_service"),
        ("/ws/track-map", "track_map_service"),
        ("/ws/telemetry", "telemetry_service"),
    ],
)
def test_overlay_stream_sends_the_snapshots_of_its_service(
    apis, monkeypatch, path, service_name
):
    monkeypatch.setattr(
        getattr(apis, service_name),
        "get_snapshot",
        lambda: {"service": service_name},
    )

    with TestClient(apis.router).websocket_connect(path) as websocket:
        first = websocket.receive_json()
        second = websocket.receive_json()

    assert first == {"service": service_name}
    assert second == {"service": service_name}
