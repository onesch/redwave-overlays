from threading import Event, Thread
from types import SimpleNamespace

import pytest

from backend.services.irsdk import service as irsdk_service
from backend.services.irsdk.service import IRSDKService


@pytest.fixture
def fake_clock(monkeypatch) -> SimpleNamespace:
    """
    Replaces the clock of the iRacing connection; set `now` to move the time.
    """
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr(
        irsdk_service, "time", SimpleNamespace(monotonic=lambda: clock.now)
    )
    return clock


# --- Data tests ---


def test_connect_starts_sdk_on_first_call(irsdk_mock_factory):
    service = IRSDKService()
    service.ir = irsdk_mock_factory()

    service.connect()

    service.ir.startup.assert_called_once()


def test_connect_returns_true_when_connected(mock_irsdk_service):
    is_connected = mock_irsdk_service.connect()

    assert is_connected is True


def test_connect_returns_false_when_not_connected(irsdk_mock_factory):
    service = IRSDKService()
    service.ir = irsdk_mock_factory(is_connected=False)

    is_connected = service.connect()

    assert is_connected is False


def test_is_connected_true(mock_irsdk_service):
    is_connected = mock_irsdk_service.is_connected()

    assert is_connected is True


@pytest.mark.parametrize(
    "field,iracing_name",
    [
        ("driver_info", "DriverInfo"),
        ("weekend_info", "WeekendInfo"),
        ("session_info", "SessionInfo"),
        ("qualify_results_info", "QualifyResultsInfo"),
        ("session_num", "SessionNum"),
        ("session_state", "SessionState"),
        ("session_time", "SessionTime"),
        ("session_time_total", "SessionTimeTotal"),
        ("session_time_remain", "SessionTimeRemain"),
        ("player_car_idx", "PlayerCarIdx"),
        ("is_on_track", "IsOnTrack"),
        ("is_garage_visible", "IsGarageVisible"),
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
        ("is_brake_abs_active", "BrakeABSactive"),
        ("gear", "Gear"),
        ("speed", "Speed"),
        ("cam_camera_state", "CamCameraState"),
    ],
)
def test_read_state_reads_every_field_from_its_iracing_name(
    irsdk_mock_factory, field, iracing_name
):
    service = IRSDKService()
    service.ir = irsdk_mock_factory({iracing_name: f"value of {iracing_name}"})

    state = service.read_state()

    assert getattr(state, field) == f"value of {iracing_name}"


@pytest.mark.parametrize("is_game_minimized", [True, False])
def test_read_state_reads_whether_the_game_is_minimized(
    mock_irsdk_service, monkeypatch, is_game_minimized
):
    monkeypatch.setattr(
        irsdk_service, "is_game_minimized", lambda: is_game_minimized
    )

    state = mock_irsdk_service.read_state()

    assert state.is_game_minimized is is_game_minimized


def test_read_state_returns_none_when_not_connected(irsdk_mock_factory):
    service = IRSDKService()
    service.ir = irsdk_mock_factory(is_connected=False)

    state = service.read_state()

    assert state is None


def test_read_state_keeps_the_connection_open_while_another_thread_reads(
    irsdk_mock_factory,
):
    service = IRSDKService()
    service.ir = irsdk_mock_factory()
    is_reading = Event()
    finish_reading = Event()

    def read_slowly(key):
        is_reading.set()
        finish_reading.wait(timeout=5)

    service.ir.__getitem__.side_effect = read_slowly
    reader = Thread(target=service.read_state)
    reader.start()
    is_reading.wait(timeout=5)

    # iRacing quits, the next overlay finds it out during the reading.
    service.ir.is_connected = False
    next_overlay = Thread(target=service.read_state)
    next_overlay.start()
    next_overlay.join(timeout=0.1)
    shutdowns_while_reading = service.ir.shutdown.call_count
    finish_reading.set()
    reader.join(timeout=5)
    next_overlay.join(timeout=5)

    assert shutdowns_while_reading == 0
    assert service.ir.shutdown.call_count == 1


def test_connect_reopens_the_connection_when_the_data_stops(
    mock_irsdk_service, fake_clock
):
    """iRacing quit with its connected flag still set."""
    mock_irsdk_service.connect()
    fake_clock.now += 2.1

    mock_irsdk_service.connect()

    assert mock_irsdk_service.ir.shutdown.call_count == 1
    assert mock_irsdk_service.ir.startup.call_count == 1


def test_connect_keeps_the_connection_during_a_short_pause(
    mock_irsdk_service, fake_clock
):
    mock_irsdk_service.connect()
    fake_clock.now += 1.9

    mock_irsdk_service.connect()

    assert mock_irsdk_service.ir.shutdown.call_count == 0


def test_connect_keeps_the_connection_while_new_data_comes(
    irsdk_mock_factory, fake_clock
):
    values = {"SessionTick": 100}
    service = IRSDKService()
    service.ir = irsdk_mock_factory(values)
    service.started = True
    service.connect()
    # No overlay was open for a minute, the game was running.
    fake_clock.now += 60.0
    values["SessionTick"] = 3700

    service.connect()

    assert service.ir.shutdown.call_count == 0


def test_connect_reopens_the_connection_when_the_game_is_started_again(
    mock_irsdk_service,
):
    """The session info of the new game starts its update counter again."""
    mock_irsdk_service.ir.last_session_info_update = 300
    mock_irsdk_service.ir.session_info_update = 50

    mock_irsdk_service.connect()

    assert mock_irsdk_service.ir.shutdown.call_count == 1
    assert mock_irsdk_service.ir.startup.call_count == 1
