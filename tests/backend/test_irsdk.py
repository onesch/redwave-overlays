import pytest

from backend.services.irsdk.service import IRSDKService

# --- Data tests ---


def test_connect_starts_sdk_on_first_call(irsdk_mock_factory):
    service = IRSDKService()
    service.ir = irsdk_mock_factory()

    service.connect()

    service.ir.startup.assert_called_once()


def test_connect_returns_true_when_connected(mock_irsdk_service):
    assert mock_irsdk_service.connect() is True


def test_connect_returns_false_when_not_connected(irsdk_mock_factory):
    service = IRSDKService()
    service.ir = irsdk_mock_factory(is_connected=False)

    assert service.connect() is False


def test_is_connected_true(mock_irsdk_service):
    assert mock_irsdk_service.is_connected() is True


def test_get_value_existing(mock_irsdk_service):
    assert mock_irsdk_service.get_value("Speed") == pytest.approx(10.0)


# --- Error tests ---


def test_get_value_missing(mock_irsdk_service):
    assert mock_irsdk_service.get_value("NonExistent") is None


def test_get_value_when_not_connected(irsdk_mock_factory):
    service = IRSDKService()
    service.ir = irsdk_mock_factory(is_connected=False)
    assert service.get_value("Speed") is None
