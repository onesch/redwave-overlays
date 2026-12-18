import pytest

from backend.services.base import BaseService


# --- Positive tests ---


def test_get_snapshot_calls_build_snapshot_when_context_exists(mock_service):
    mock_service._build_context = lambda: "context"
    mock_service._build_snapshot = lambda ctx: {"status": "ok", "built_from": ctx}

    result = mock_service.get_snapshot()

    assert result["status"] == "ok"
    assert result["built_from"] == "context"


def test_empty_snapshot_returns_correct_structure(mock_service):
    result = mock_service._empty_snapshot()
    assert isinstance(result, dict)
    assert result == {"status": "waiting"}


# --- Negative tests ---


def test_get_snapshot_returns_empty_when_not_connected(
    mock_service, irsdk_mock_factory
):
    mock_service.irsdk = irsdk_mock_factory(is_connected=False)

    assert mock_service.get_snapshot() == {"status": "waiting"}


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
