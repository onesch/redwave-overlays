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


@pytest.mark.parametrize(
    "field,iracing_name",
    [
        ("driver_info", "DriverInfo"),
        ("weekend_info", "WeekendInfo"),
        ("session_info", "SessionInfo"),
        ("qualify_results_info", "QualifyResultsInfo"),
        ("session_num", "SessionNum"),
        ("session_time", "SessionTime"),
        ("session_time_total", "SessionTimeTotal"),
        ("player_car_idx", "PlayerCarIdx"),
        ("is_on_track", "IsOnTrack"),
        ("car_idx_lap_dist_pct", "CarIdxLapDistPct"),
        ("car_idx_est_time", "CarIdxEstTime"),
        ("car_idx_on_pit_road", "CarIdxOnPitRoad"),
        ("car_idx_lap", "CarIdxLap"),
        ("car_idx_position", "CarIdxPosition"),
        ("car_idx_class_position", "CarIdxClassPosition"),
        ("car_idx_last_lap_time", "CarIdxLastLapTime"),
        ("car_idx_best_lap_time", "CarIdxBestLapTime"),
        ("radio_transmit_car_idx", "RadioTransmitCarIdx"),
        ("car_dist_ahead", "CarDistAhead"),
        ("car_dist_behind", "CarDistBehind"),
        ("car_left_right", "CarLeftRight"),
        ("throttle", "Throttle"),
        ("brake", "Brake"),
        ("brake_abs_active", "BrakeABSactive"),
        ("gear", "Gear"),
        ("speed", "Speed"),
    ],
)
def test_read_state_reads_every_field_from_its_iracing_name(
    irsdk_mock_factory, field, iracing_name
):
    service = IRSDKService()
    service.ir = irsdk_mock_factory({iracing_name: f"value of {iracing_name}"})

    state = service.read_state()

    assert getattr(state, field) == f"value of {iracing_name}"


def test_get_value_existing(mock_irsdk_service):
    assert mock_irsdk_service.get_value("Speed") == pytest.approx(10.0)


# --- Error tests ---


def test_get_value_missing(mock_irsdk_service):
    assert mock_irsdk_service.get_value("NonExistent") is None


def test_get_value_when_not_connected(irsdk_mock_factory):
    service = IRSDKService()
    service.ir = irsdk_mock_factory(is_connected=False)
    assert service.get_value("Speed") is None
