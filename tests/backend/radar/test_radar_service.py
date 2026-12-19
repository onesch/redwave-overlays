import pytest
from irsdk import CarLeftRight

from backend.services.radar.context import RadarContext
from backend.services.radar.service import RadarService
from car_factory import make_car, make_cars, make_driver, make_pace_car


# --- _build_snapshot tests ---


def test_build_snapshot_lays_out_the_context(mock_service, mock_ctx):
    snapshot = mock_service._build_snapshot(mock_ctx())

    assert snapshot == {
        "status": "ok",
        "ahead_m": 5.0,
        "ahead_severity": "warning",
        "ahead_nearby": True,
        "behind_m": 6.0,
        "behind_severity": "warning",
        "behind_nearby": True,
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
        ahead_m=5.0,
        ahead_severity="warning",
        is_ahead_nearby=True,
        behind_m=6.0,
        behind_severity="warning",
        is_behind_nearby=True,
        left_offset_ratio=None,
        right_offset_ratio=None,
    )


@pytest.mark.parametrize(
    "clr",
    [
        CarLeftRight.car_left,
        CarLeftRight.car_left_right,
        CarLeftRight.two_cars_left,
    ],
)
def test_build_context_finds_the_car_on_the_left(
    irsdk_mock_factory, mock_values_dict, clr
):
    service = RadarService(
        irsdk_mock_factory({**mock_values_dict, "CarLeftRight": clr})
    )

    ctx = service._build_context()

    # Car 1 is 1% of a lap ahead: 0.01 * 3992.7 = 39.9 m, limited to 8 m.
    assert ctx.left_offset_ratio == pytest.approx(1.0)


@pytest.mark.parametrize(
    "clr",
    [
        CarLeftRight.car_right,
        CarLeftRight.car_left_right,
        CarLeftRight.two_cars_right,
    ],
)
def test_build_context_finds_the_car_on_the_right(
    irsdk_mock_factory, mock_values_dict, clr
):
    service = RadarService(
        irsdk_mock_factory({**mock_values_dict, "CarLeftRight": clr})
    )

    ctx = service._build_context()

    assert ctx.right_offset_ratio == pytest.approx(1.0)


@pytest.mark.parametrize(
    "clr",
    [
        CarLeftRight.car_left,
        CarLeftRight.car_right,
        CarLeftRight.car_left_right,
        CarLeftRight.two_cars_left,
        CarLeftRight.two_cars_right,
    ],
)
def test_build_context_hides_ahead_and_behind_with_a_side_car(
    irsdk_mock_factory, mock_values_dict, clr
):
    service = RadarService(
        irsdk_mock_factory({**mock_values_dict, "CarLeftRight": clr})
    )

    ctx = service._build_context()

    assert (ctx.ahead_m, ctx.behind_m) == (None, None)


def test_build_context_keeps_the_hidden_cars_nearby(
    irsdk_mock_factory, mock_values_dict
):
    service = RadarService(
        irsdk_mock_factory(
            {**mock_values_dict, "CarLeftRight": CarLeftRight.car_left}
        )
    )

    ctx = service._build_context()

    assert (ctx.is_ahead_nearby, ctx.is_behind_nearby) == (True, True)


def test_build_context_hides_the_distances_out_of_range(
    irsdk_mock_factory, mock_values_dict
):
    service = RadarService(
        irsdk_mock_factory(
            {**mock_values_dict, "CarDistAhead": 20.0, "CarDistBehind": -1.0}
        )
    )

    ctx = service._build_context()

    assert (
        ctx.ahead_m, ctx.ahead_severity, ctx.behind_m, ctx.behind_severity
    ) == (None, None, None, None)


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


# --- _compute_side_offset tests ---


@pytest.mark.parametrize(
    "side_car_dist,track_length_m,expected",
    [
        (0.52, 4000.0, 1.0),     # 0.02 * 4000 = 80 m, limited to 8 m
        (0.48, 4000.0, -1.0),    # 80 m behind, limited to -8 m
        (0.501, 4000.0, 0.5),    # 0.001 * 4000 = 4 m, 4 / 8
        (0.501, 6000.0, 0.75),   # 0.001 * 6000 = 6 m, 6 / 8
        (0.52, 6000.0, 1.0),     # 0.02 * 6000 = 120 m, limited to 8 m
    ],
)
def test_compute_side_offset(side_car_dist, track_length_m, expected):
    cars = make_cars(
        make_car(0, lap_dist_pct=0.50),
        make_car(1, lap_dist_pct=side_car_dist),
    )

    offset_ratio = RadarService._compute_side_offset(cars, 0, track_length_m)

    assert offset_ratio == pytest.approx(expected)


def test_compute_side_offset_reads_the_cars_by_car_index():
    # Car index 1 has no driver (the pace car, a car that has left): car 2 is
    # the side car. 0.001 * 4000 = 4 m -> 4 / 8 = 0.5
    cars = make_cars(
        make_car(0, lap_dist_pct=0.50),
        make_car(2, lap_dist_pct=0.501),
    )

    offset_ratio = RadarService._compute_side_offset(cars, 0, 4000.0)

    assert offset_ratio == pytest.approx(0.5)


@pytest.mark.parametrize(
    "is_pitroad",
    [
        [False, True, False],   # player on the track, car 1 on pit road
        [True, False, True],    # player on pit road, car 1 on the track
    ],
)
def test_compute_side_offset_skips_cars_behind_the_pit_wall(is_pitroad):
    # Car 1 at 0.5005 is closer, but on the other side of the pit wall.
    # Car 2 at 0.501: 0.001 * 4000 = 4 m -> 4 / 8 = 0.5
    cars = make_cars(
        make_car(0, lap_dist_pct=0.50, is_in_pitroad=is_pitroad[0]),
        make_car(1, lap_dist_pct=0.5005, is_in_pitroad=is_pitroad[1]),
        make_car(2, lap_dist_pct=0.501, is_in_pitroad=is_pitroad[2]),
    )

    offset_ratio = RadarService._compute_side_offset(cars, 0, 4000.0)

    assert offset_ratio == pytest.approx(0.5)


def test_compute_side_offset_without_a_side_car():
    cars = make_cars(make_car(0, lap_dist_pct=0.50))

    assert RadarService._compute_side_offset(cars, 0, 4000.0) is None
