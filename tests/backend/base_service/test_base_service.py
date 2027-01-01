import pytest
from irsdk import CameraState

from backend.services.base import BaseService
from state_factory import make_state


# --- Positive tests ---


def test_get_snapshot_builds_the_context_from_the_state(mock_service):
    state = make_state()
    mock_service.irsdk.read_state = lambda: state
    mock_service._build_context = lambda state: {"state": state}
    mock_service._build_snapshot = lambda ctx: {"built_from": ctx}

    result = mock_service.get_snapshot()

    assert result["built_from"] == {"state": state}


def test_get_snapshot_adds_the_status(mock_service):
    result = mock_service.get_snapshot()

    assert result["status"] == "ok"


@pytest.mark.parametrize(
    "is_on_track,expected",
    [(True, "track"), (False, "garage")],
)
def test_get_snapshot_adds_the_location_of_the_player(
    mock_service, is_on_track, expected
):
    mock_service.irsdk.read_state = lambda: make_state(is_on_track=is_on_track)

    result = mock_service.get_snapshot()

    assert result["location"] == expected


@pytest.mark.parametrize("is_game_minimized", [True, False])
def test_get_snapshot_adds_whether_the_game_is_minimized(
    mock_service, is_game_minimized
):
    mock_service.irsdk.read_state = lambda: make_state(
        is_game_minimized=is_game_minimized
    )

    result = mock_service.get_snapshot()

    assert result["is_game_minimized"] is is_game_minimized


@pytest.mark.parametrize(
    "cam_camera_state,expected",
    [(CameraState.ui_hidden, True), (CameraState.is_session_screen, False)],
)
def test_get_snapshot_adds_whether_the_ui_is_hidden(
    mock_service, cam_camera_state, expected
):
    mock_service.irsdk.read_state = lambda: make_state(
        cam_camera_state=cam_camera_state
    )

    result = mock_service.get_snapshot()

    assert result["is_ui_hidden"] is expected


@pytest.mark.parametrize("is_garage_visible", [True, False])
def test_get_snapshot_adds_whether_the_garage_screen_is_open(
    mock_service, is_garage_visible
):
    mock_service.irsdk.read_state = lambda: make_state(
        is_garage_visible=is_garage_visible
    )

    result = mock_service.get_snapshot()

    assert result["is_garage_visible"] is is_garage_visible


def test_empty_snapshot_returns_correct_structure(mock_service):
    result = mock_service._empty_snapshot()
    assert isinstance(result, dict)
    assert result == {"status": "waiting"}


# --- Negative tests ---


def test_get_snapshot_returns_empty_when_not_connected(mock_service):
    mock_service.irsdk.read_state = lambda: None

    snapshot = mock_service.get_snapshot()

    assert snapshot == {"status": "waiting"}


def test_get_snapshot_returns_empty_without_a_context(mock_service):
    mock_service._build_context = lambda state: None

    snapshot = mock_service.get_snapshot()

    assert snapshot == {"status": "waiting"}


@pytest.mark.parametrize(
    "implemented,missing",
    [
        ("_build_context", "_build_snapshot"),
        ("_build_snapshot", "_build_context"),
    ],
)
def test_service_without_a_required_method_cannot_be_created(
    implemented, missing
):
    service_class = type(
        "IncompleteService", (BaseService,), {implemented: lambda self: None}
    )

    with pytest.raises(TypeError, match=missing):
        service_class(irsdk_service=None)
