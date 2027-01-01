from backend.services.irsdk.state import IRSDKState
from backend.services.telemetry.service import TelemetryService
from state_factory import get_last_snapshot, make_state


def make_telemetry_state(**overrides) -> IRSDKState:
    """The player drives at 200 m/s in 4th gear without the pedals."""
    values = {
        "throttle": 0.0,
        "brake": 0.0,
        "gear": 4,
        "speed": 200.0,
        **overrides,
    }
    return make_state(**values)


def test_snapshot_has_the_telemetry_of_the_player():
    states = [
        make_telemetry_state(speed=150.0, brake=0.9),
        make_telemetry_state(speed=145.0, throttle=0.3),
        make_telemetry_state(speed=280.0, throttle=1.0),
        # Braking with the throttle still pressed.
        make_telemetry_state(
            speed=270.0, throttle=0.73, brake=0.11, is_brake_abs_active=True
        ),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot == {
        "status": "ok",
        "throttle": 0.73,
        "brake": 0.11,
        "gear": 4,
        "speed_ms": 270.0,
        "top_speed_ms": 280.0,
        "exit_speed_ms": 145.0,
        "is_brake_abs_active": True,
        "location": "track",
        "is_garage_visible": False,
        "is_game_minimized": False,
        "is_ui_hidden": False,
    }


# --- Top Speed ---


def test_top_speed_is_none_before_braking():
    states = [make_telemetry_state(speed=200.0, throttle=1.0)]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["top_speed_ms"] is None


def test_top_speed_is_the_peak_speed_before_braking():
    states = [
        make_telemetry_state(speed=200.0, throttle=1.0),
        make_telemetry_state(speed=280.0, throttle=1.0),
        make_telemetry_state(speed=270.0, throttle=1.0),
        make_telemetry_state(speed=265.0, brake=0.8),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["top_speed_ms"] == 280.0


def test_top_speed_is_kept_while_braking():
    states = [
        make_telemetry_state(speed=280.0, throttle=1.0),
        make_telemetry_state(speed=250.0, brake=0.8),
        make_telemetry_state(speed=120.0, brake=0.9),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["top_speed_ms"] == 280.0


def test_top_speed_is_kept_until_the_next_braking():
    states = [
        make_telemetry_state(speed=280.0, throttle=1.0),
        make_telemetry_state(speed=120.0, brake=0.9),
        make_telemetry_state(speed=200.0, throttle=1.0),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["top_speed_ms"] == 280.0


def test_top_speed_does_not_count_the_previous_straight():
    states = [
        make_telemetry_state(speed=280.0, throttle=1.0),
        make_telemetry_state(speed=120.0, brake=0.9),
        make_telemetry_state(speed=200.0, throttle=1.0),
        make_telemetry_state(speed=190.0, brake=0.7),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["top_speed_ms"] == 200.0


# --- Exit Speed ---


def test_exit_speed_is_none_without_braking():
    states = [make_telemetry_state(speed=200.0, throttle=1.0)]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["exit_speed_ms"] is None


def test_exit_speed_is_none_until_the_throttle_is_pressed():
    states = [
        make_telemetry_state(speed=150.0, brake=0.9),
        make_telemetry_state(speed=140.0),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["exit_speed_ms"] is None


def test_exit_speed_is_the_speed_at_the_first_throttle_after_braking():
    states = [
        make_telemetry_state(speed=150.0, brake=0.9),
        make_telemetry_state(speed=140.0),
        make_telemetry_state(speed=145.0, throttle=0.3),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["exit_speed_ms"] == 145.0


def test_exit_speed_is_kept_on_the_straight():
    states = [
        make_telemetry_state(speed=150.0, brake=0.9),
        make_telemetry_state(speed=145.0, throttle=0.3),
        make_telemetry_state(speed=180.0, throttle=1.0),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["exit_speed_ms"] == 145.0


# --- a new session ---


def test_new_session_clears_the_speeds():
    states = [
        make_telemetry_state(speed=280.0, throttle=1.0),
        make_telemetry_state(speed=150.0, brake=0.9),
        make_telemetry_state(speed=160.0, throttle=0.3),
        make_telemetry_state(session_num=1),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["top_speed_ms"] is None
    assert snapshot["exit_speed_ms"] is None


def test_new_session_does_not_count_the_previous_peak_speed():
    states = [
        make_telemetry_state(speed=280.0, throttle=1.0),
        make_telemetry_state(speed=100.0, throttle=1.0, session_num=1),
        make_telemetry_state(speed=90.0, brake=0.8, session_num=1),
    ]

    snapshot = get_last_snapshot(TelemetryService, states)

    assert snapshot["top_speed_ms"] == 100.0
