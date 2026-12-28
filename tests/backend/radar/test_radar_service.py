import pytest
from irsdk import CarLeftRight

from backend.services.radar.context import RadarContext
from car_factory import make_driver, make_pace_car

# The calculations are tested in tests/backend/components/test_proximity.py,
# here only that the service reads the state and lays out the result.


# --- get_snapshot ---


def test_get_snapshot_builds_the_radar_from_the_state(mock_service):
    snapshot = mock_service.get_snapshot()

    assert set(snapshot) == {
        "status",
        "ahead_severity",
        "behind_severity",
        "left",
        "right",
        "location",
    }


# --- _build_snapshot ---


def test_build_snapshot_lays_out_the_context(mock_service, mock_ctx):
    snapshot = mock_service._build_snapshot(mock_ctx())

    assert snapshot == {
        "ahead_severity": "warning",
        "behind_severity": "warning",
        "left": None,
        "right": None,
    }


def test_build_snapshot_sends_the_offset_of_a_side_car(mock_service, mock_ctx):
    ctx = mock_ctx(left_offset_ratio=0.5)

    snapshot = mock_service._build_snapshot(ctx)

    assert snapshot["left"] == {"offset_ratio": 0.5}


# --- _build_context ---


def test_build_context_of_the_mocked_snapshot(mock_service, mock_state):
    ctx = mock_service._build_context(mock_state())

    # A car 5 m ahead and a car 6 m behind, nothing beside the player.
    assert ctx == RadarContext(
        ahead_severity="warning",
        behind_severity="warning",
        left_offset_ratio=None,
        right_offset_ratio=None,
    )


@pytest.mark.parametrize(
    "car_left_right,expected",
    [
        (CarLeftRight.car_left, (1.0, None)),
        (CarLeftRight.car_right, (None, 1.0)),
    ],
)
def test_build_context_finds_the_side_car(
    mock_service, mock_state, car_left_right, expected
):
    ctx = mock_service._build_context(mock_state(car_left_right=car_left_right))

    # Car 1 is 1% of a lap ahead: 0.01 * 3992.7 = 39.9 m, limited to 8 m.
    assert (ctx.left_offset_ratio, ctx.right_offset_ratio) == expected


def test_build_context_shows_ahead_and_behind_with_a_side_car(
    mock_service, mock_state
):
    ctx = mock_service._build_context(
        mock_state(car_left_right=CarLeftRight.car_left)
    )

    assert (ctx.ahead_severity, ctx.behind_severity) == ("warning", "warning")


def test_build_context_has_no_severity_for_the_cars_out_of_range(
    mock_service, mock_state
):
    ctx = mock_service._build_context(
        mock_state(car_dist_ahead=20.0, car_dist_behind=-1.0)
    )

    assert (ctx.ahead_severity, ctx.behind_severity) == (None, None)


def test_build_context_returns_none_in_a_lone_qualify(mock_service, mock_state):
    state = mock_state(
        session_info={
            "CurrentSessionNum": 0,
            "Sessions": [{"SessionType": "Lone Qualify"}],
        },
    )

    ctx = mock_service._build_context(state)

    assert ctx is None


def test_build_context_leaves_out_the_pace_car(mock_service, mock_state):
    # The pace car at 0.5005 is closer than car 1 at 0.51.
    state = mock_state(
        car_left_right=CarLeftRight.car_left,
        driver_info={
            "Drivers": [make_driver(0), make_driver(1), make_pace_car(2)],
        },
        car_idx_lap_dist_pct=[0.50, 0.51, 0.5005],
        car_idx_est_time=[50.0, 51.0, 50.05],
        car_idx_on_pit_road=[False, False, False],
    )

    ctx = mock_service._build_context(state)

    # Car 1: 0.01 * 3992.7 = 39.9 m, limited to 8 m.
    assert ctx.left_offset_ratio == pytest.approx(1.0)


def test_build_context_returns_none_while_the_player_is_not_a_driver(
    mock_service, mock_state
):
    state = mock_state(driver_info={"Drivers": [make_driver(1)]})

    assert mock_service._build_context(state) is None
