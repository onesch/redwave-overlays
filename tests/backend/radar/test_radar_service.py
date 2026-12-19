import pytest
from irsdk import CarLeftRight

from backend.services.radar.context import RadarContext
from backend.services.radar.service import RadarService
from car_factory import make_driver, make_pace_car


# --- _build_snapshot tests ---


def test_build_snapshot_lays_out_the_context(mock_service, mock_ctx):
    snapshot = mock_service._build_snapshot(mock_ctx())

    assert snapshot == {
        "status": "ok",
        "ahead_severity": "warning",
        "behind_severity": "warning",
        "left": None,
        "right": None,
    }


def test_build_snapshot_sends_the_offset_of_a_side_car(mock_service, mock_ctx):
    ctx = mock_ctx(left_offset_ratio=0.5)

    snapshot = mock_service._build_snapshot(ctx)

    assert snapshot["left"] == {"offset_ratio": 0.5}


# --- _build_context tests ---


def test_build_context(mock_service):
    ctx = mock_service._build_context()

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
    irsdk_mock_factory, mock_values_dict, car_left_right, expected
):
    service = RadarService(
        irsdk_mock_factory({**mock_values_dict, "CarLeftRight": car_left_right})
    )

    ctx = service._build_context()

    # Car 1 is 1% of a lap ahead: 0.01 * 3992.7 = 39.9 m, limited to 8 m.
    assert (ctx.left_offset_ratio, ctx.right_offset_ratio) == expected


def test_build_context_shows_ahead_and_behind_with_a_side_car(
    irsdk_mock_factory, mock_values_dict
):
    service = RadarService(
        irsdk_mock_factory(
            {**mock_values_dict, "CarLeftRight": CarLeftRight.car_left}
        )
    )

    ctx = service._build_context()

    assert (ctx.ahead_severity, ctx.behind_severity) == ("warning", "warning")


def test_build_context_has_no_severity_for_the_cars_out_of_range(
    irsdk_mock_factory, mock_values_dict
):
    service = RadarService(
        irsdk_mock_factory(
            {**mock_values_dict, "CarDistAhead": 20.0, "CarDistBehind": -1.0}
        )
    )

    ctx = service._build_context()

    assert (ctx.ahead_severity, ctx.behind_severity) == (None, None)


def test_build_context_leaves_out_the_pace_car(
    irsdk_mock_factory, mock_values_dict
):
    # The pace car at 0.5005 is closer than car 1 at 0.51.
    service = RadarService(
        irsdk_mock_factory(
            {
                **mock_values_dict,
                "CarLeftRight": CarLeftRight.car_left,
                "DriverInfo": {
                    "Drivers": [make_driver(0), make_driver(1), make_pace_car(2)],
                },
                "CarIdxLapDistPct": [0.50, 0.51, 0.5005],
                "CarIdxEstTime": [50.0, 51.0, 50.05],
                "CarIdxOnPitRoad": [False, False, False],
            }
        )
    )

    ctx = service._build_context()

    # Car 1: 0.01 * 3992.7 = 39.9 m, limited to 8 m.
    assert ctx.left_offset_ratio == pytest.approx(1.0)
