import pytest

from backend.services.base import BaseService


# --- Positive tests ---


def test_get_snapshot_calls_build_snapshot_when_context_exists(
    mock_service, mock_ctx
):
    mock_service._build_context = lambda: mock_ctx
    mock_service._build_snapshot = lambda c: {
        "status": "ok",
        "cars": [c.cars[0].number],
    }

    result = mock_service.get_snapshot()

    assert result["status"] == "ok"
    assert "12" in result["cars"]


def test_empty_snapshot_returns_correct_structure(mock_service):
    result = mock_service._empty_snapshot()
    assert isinstance(result, dict)
    assert result == {"status": "waiting"}


# --- Negative tests ---


def test_get_snapshot_returns_empty_when_context_is_none(mock_service):
    mock_service._build_context = lambda: None

    result = mock_service.get_snapshot()

    assert result == {"status": "waiting"}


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
