import pytest


# --- _build_snapshot tests ---


def test_snapshot_expected_structure(mock_service, mock_ctx):
    snapshot = mock_service._build_snapshot(mock_ctx())

    assert snapshot["status"] == "ok"
    assert snapshot["throttle"] == pytest.approx(0.73)
    assert snapshot["brake"] == pytest.approx(0.11)
    assert snapshot["gear"] == 4
    assert snapshot["speed_ms"] == pytest.approx(246.8)
    assert snapshot["is_brake_abs"] is True


# --- Top Speed and Exit Speed ---


def _sample(mock_service, mock_ctx, speed, throttle=0.0, brake=0.0):
    """
    Feed one telemetry sample through the speed metrics, as _build_context
    does, and return the snapshot.
    """
    ctx = mock_ctx(speed_ms=speed, throttle=throttle, brake=brake)
    mock_service._track_speed_metrics(ctx)
    return mock_service._build_snapshot(ctx)


def test_top_speed_is_peak_speed_before_braking(mock_service, mock_ctx):
    _sample(mock_service, mock_ctx, 200.0, throttle=1.0)
    _sample(mock_service, mock_ctx, 280.0, throttle=1.0)
    _sample(mock_service, mock_ctx, 270.0, throttle=1.0)

    snapshot = _sample(mock_service, mock_ctx, 265.0, brake=0.8)

    assert snapshot["top_speed_ms"] == pytest.approx(280.0)


def test_top_speed_is_held_while_braking(mock_service, mock_ctx):
    _sample(mock_service, mock_ctx, 280.0, throttle=1.0)
    _sample(mock_service, mock_ctx, 250.0, brake=0.8)

    # Speed drops below the braking peak but the latched value stays.
    snapshot = _sample(mock_service, mock_ctx, 120.0, brake=0.9)

    assert snapshot["top_speed_ms"] == pytest.approx(280.0)


def test_top_speed_peak_restarts_after_brake_release(mock_service, mock_ctx):
    _sample(mock_service, mock_ctx, 280.0, throttle=1.0)
    _sample(mock_service, mock_ctx, 120.0, brake=0.9)
    _sample(mock_service, mock_ctx, 130.0, throttle=0.5)
    _sample(mock_service, mock_ctx, 200.0, throttle=1.0)

    snapshot = _sample(mock_service, mock_ctx, 190.0, brake=0.7)

    # The 280 m/s peak belongs to the previous straight.
    assert snapshot["top_speed_ms"] == pytest.approx(200.0)


def test_exit_speed_is_none_until_the_throttle_after_braking(
    mock_service, mock_ctx
):
    _sample(mock_service, mock_ctx, 150.0, brake=0.9)

    # The brake is released, the throttle is not pressed yet.
    snapshot = _sample(mock_service, mock_ctx, 140.0)

    assert snapshot["exit_speed_ms"] is None


def test_exit_speed_is_speed_at_first_throttle_after_braking(
    mock_service, mock_ctx
):
    _sample(mock_service, mock_ctx, 150.0, brake=0.9)
    _sample(mock_service, mock_ctx, 140.0)

    snapshot = _sample(mock_service, mock_ctx, 145.0, throttle=0.3)

    assert snapshot["exit_speed_ms"] == pytest.approx(145.0)


def test_exit_speed_is_kept_on_later_throttle(mock_service, mock_ctx):
    _sample(mock_service, mock_ctx, 150.0, brake=0.9)
    _sample(mock_service, mock_ctx, 145.0, throttle=0.3)

    snapshot = _sample(mock_service, mock_ctx, 180.0, throttle=1.0)

    assert snapshot["exit_speed_ms"] == pytest.approx(145.0)


def test_exit_speed_ignores_throttle_without_prior_braking(
    mock_service, mock_ctx
):
    snapshot = _sample(mock_service, mock_ctx, 200.0, throttle=1.0)

    assert snapshot["exit_speed_ms"] is None


def test_speed_metrics_are_none_before_any_braking(mock_service, mock_ctx):
    snapshot = _sample(mock_service, mock_ctx, 200.0, throttle=1.0)

    assert snapshot["top_speed_ms"] is None
    assert snapshot["exit_speed_ms"] is None


# --- Session changes ---


def test_speed_metrics_reset_on_session_change(
    mock_service, mock_values_dict, irsdk_mock_factory
):
    # The speeds of the session 0; the next sample is the session 1, without
    # braking (Brake 0.11 of the mocked data starts braking).
    mock_service._build_context()
    mock_service.top_speed_ms = 280.0
    mock_service.exit_speed_ms = 260.0
    mock_service.irsdk = irsdk_mock_factory(
        {**mock_values_dict, "SessionNum": 1, "SessionTime": 0.1, "Brake": 0.0}
    )

    snapshot = mock_service._build_snapshot(mock_service._build_context())

    assert snapshot["top_speed_ms"] is None
    assert snapshot["exit_speed_ms"] is None


def test_speed_metrics_reset_on_session_restart(
    mock_service, mock_values_dict, irsdk_mock_factory
):
    # The speeds of the session at 100.0 s; the next sample is the same
    # session at 0.5 s, without braking.
    mock_service._build_context()
    mock_service.top_speed_ms = 280.0
    mock_service.exit_speed_ms = 260.0
    mock_service.irsdk = irsdk_mock_factory(
        {**mock_values_dict, "SessionTime": 0.5, "Brake": 0.0}
    )

    snapshot = mock_service._build_snapshot(mock_service._build_context())

    assert snapshot["top_speed_ms"] is None
    assert snapshot["exit_speed_ms"] is None


def test_speed_metrics_are_kept_in_the_same_session(
    mock_service, mock_values_dict, irsdk_mock_factory
):
    # The speeds of the session at 100.0 s; the next sample is the same
    # session at 100.1 s, coasting: without the brake and the throttle.
    mock_service._build_context()
    mock_service.top_speed_ms = 280.0
    mock_service.exit_speed_ms = 260.0
    mock_service.irsdk = irsdk_mock_factory(
        {**mock_values_dict, "SessionTime": 100.1, "Brake": 0.0, "Throttle": 0.0}
    )

    snapshot = mock_service._build_snapshot(mock_service._build_context())

    assert snapshot["top_speed_ms"] == pytest.approx(280.0)
    assert snapshot["exit_speed_ms"] == pytest.approx(260.0)
