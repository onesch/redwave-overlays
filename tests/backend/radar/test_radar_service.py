import pytest
from irsdk import CarLeftRight

from backend.services.radar.service import RadarService
from car_factory import make_car, make_cars, make_driver, make_pace_car


# --- Snapshot tests ---


def test_snapshot_default(mock_service, mock_ctx):
    ctx = mock_ctx()
    snapshot = mock_service._build_snapshot(ctx)
    assert snapshot["status"] == "ok"
    assert snapshot["ahead_m"] == pytest.approx(5.0)
    assert snapshot["behind_m"] == pytest.approx(6.0)
    assert snapshot["ahead_severity"] == "warning"
    assert snapshot["behind_severity"] == "warning"
    assert snapshot["left"] is None
    assert snapshot["right"] is None


@pytest.mark.parametrize(
    "clr",
    [
        CarLeftRight.car_left,
        CarLeftRight.car_left_right,
        CarLeftRight.two_cars_left,
    ],
)
def test_snapshot_contains_left_alert(
    mock_service,
    mock_ctx,
    clr,
):
    ctx = mock_ctx(car_left_right=clr)

    snapshot = mock_service._build_snapshot(ctx)

    assert snapshot["left"] is not None
    assert "offset_ratio" in snapshot["left"]


@pytest.mark.parametrize(
    "clr",
    [
        CarLeftRight.car_right,
        CarLeftRight.car_left_right,
        CarLeftRight.two_cars_right,
    ],
)
def test_snapshot_contains_right_alert(
    mock_service,
    mock_ctx,
    clr,
):
    ctx = mock_ctx(car_left_right=clr)

    snapshot = mock_service._build_snapshot(ctx)

    assert snapshot["right"] is not None
    assert "offset_ratio" in snapshot["right"]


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
def test_snapshot_suppresses_front_and_back_when_side_car_present(
    mock_service,
    mock_ctx,
    clr,
):
    ctx = mock_ctx(car_left_right=clr)

    snapshot = mock_service._build_snapshot(ctx)

    assert snapshot["ahead_m"] is None
    assert snapshot["behind_m"] is None


def test_snapshot_distance_sanitization(mock_service, mock_ctx):
    # Distances out of range should become None and severity None
    ctx = mock_ctx(dist_ahead=20.0, dist_behind=-1.0)
    snapshot = mock_service._build_snapshot(ctx)
    assert snapshot["ahead_m"] is None
    assert snapshot["ahead_severity"] is None
    assert snapshot["behind_m"] is None
    assert snapshot["behind_severity"] is None


def test_distances_out_of_range(irsdk_mock_factory):
    values = {
        "WeekendInfo": {"TrackLength": "3.9927 km"},
        "CarDistAhead": 20.0,
        "CarDistBehind": -1.0,
        "CarLeftRight": 0,
    }
    service = RadarService(irsdk_mock_factory(values))
    snapshot = service.get_snapshot()
    assert snapshot["ahead_m"] is None
    assert snapshot["ahead_severity"] is None
    assert snapshot["behind_m"] is None
    assert snapshot["behind_severity"] is None


# --- _build_context tests ---


def test_build_context(mock_service):
    ctx = mock_service._build_context()

    assert ctx is not None
    assert ctx.dist_ahead == pytest.approx(5.0)
    assert ctx.dist_behind == pytest.approx(6.0)
    assert ctx.car_left_right == 0
    assert ctx.cars == make_cars(
        make_car(0, lap_dist_pct=0.50, est_time=50.0),
        make_car(1, lap_dist_pct=0.51, est_time=51.0),
    )
    assert ctx.player_idx == 0
    assert ctx.track_length_m == pytest.approx(3992.7)


def test_build_context_leaves_out_the_pace_car(irsdk_mock_factory):
    service = RadarService(
        irsdk_mock_factory(
            {
                "WeekendInfo": {"TrackLength": "3.9927 km"},
                "CarLeftRight": 0,
                "DriverInfo": {
                    "Drivers": [make_driver(0), make_driver(1), make_pace_car(2)],
                },
                "CarIdxLapDistPct": [0.50, 0.51, 0.10],
                "CarIdxEstTime": [50.0, 51.0, 10.0],
                "CarIdxOnPitRoad": [False, False, True],
                "PlayerCarIdx": 0,
            }
        )
    )

    assert list(service._build_context().cars) == [0, 1]


# --- _compute_side_offset tests ---


def cars_at(*dists):
    """Cars on the track at the given lap distances, car 0 first."""
    return make_cars(
        *(make_car(idx, lap_dist_pct=dist) for idx, dist in enumerate(dists))
    )


def test_compute_side_offset_ahead(mock_service, mock_ctx):
    # Car 1 is 2% of a lap ahead on a 4000 m track.
    # 0.02 * 4000 = 80 m, which is clamped to SIDE_WINDOW_M (8 m).
    # 8 / 8 = 1.0.
    ctx = mock_ctx(
        cars=cars_at(0.50, 0.52),
        player_idx=0,
        track_length_m=4000.0,
    )

    result = mock_service._compute_side_offset(ctx)

    assert result is not None
    assert result["offset_ratio"] == pytest.approx(1.0)


def test_compute_side_offset_behind(mock_service, mock_ctx):
    # Car 1 is 2% of a lap behind on a 4000 m track.
    # -0.02 * 4000 = -80 m, which is clamped to -SIDE_WINDOW_M (-8 m).
    # -8 / 8 = -1.0.
    ctx = mock_ctx(
        cars=cars_at(0.50, 0.48),
        player_idx=0,
        track_length_m=4000.0,
    )

    result = mock_service._compute_side_offset(ctx)

    assert result is not None
    assert result["offset_ratio"] == pytest.approx(-1.0)


def test_compute_side_offset_within_window(mock_service, mock_ctx):
    # Car 1 is 0.1% of a lap ahead on a 4000 m track.
    # 0.001 * 4000 = 4 m.
    # 4 / 8 = 0.5.
    ctx = mock_ctx(
        cars=cars_at(0.50, 0.501),
        player_idx=0,
        track_length_m=4000.0,
    )

    result = mock_service._compute_side_offset(ctx)

    assert result is not None
    assert result["offset_ratio"] == pytest.approx(0.5)


def test_compute_side_offset_depends_on_track_length(
    mock_service,
    mock_ctx,
):
    # The same percentage difference produces different physical
    # distances depending on track length.
    # 0.001 * 4000 = 4 m -> 4 / 8 = 0.5
    # 0.001 * 6000 = 6 m -> 6 / 8 = 0.75
    ctx_short = mock_ctx(
        cars=cars_at(0.50, 0.501),
        player_idx=0,
        track_length_m=4000.0,
    )
    ctx_long = mock_ctx(
        cars=cars_at(0.50, 0.501),
        player_idx=0,
        track_length_m=6000.0,
    )

    short_result = mock_service._compute_side_offset(ctx_short)
    long_result = mock_service._compute_side_offset(ctx_long)

    assert short_result is not None
    assert long_result is not None

    assert short_result["offset_ratio"] == pytest.approx(0.5)
    assert long_result["offset_ratio"] == pytest.approx(0.75)


def test_compute_side_offset_clamps_to_window(
    mock_service,
    mock_ctx,
):
    # Both physical offsets exceed SIDE_WINDOW_M, so they are clamped
    # to 8 m and both produce the maximum offset_ratio of 1.0.
    # 0.02 * 4000 = 80 m -> 8 / 8 = 1.0
    # 0.02 * 6000 = 120 m -> 8 / 8 = 1.0
    ctx_short = mock_ctx(
        cars=cars_at(0.50, 0.52),
        player_idx=0,
        track_length_m=4000.0,
    )
    ctx_long = mock_ctx(
        cars=cars_at(0.50, 0.52),
        player_idx=0,
        track_length_m=6000.0,
    )

    short_result = mock_service._compute_side_offset(ctx_short)
    long_result = mock_service._compute_side_offset(ctx_long)

    assert short_result is not None
    assert long_result is not None
    assert short_result["offset_ratio"] == pytest.approx(1.0)
    assert long_result["offset_ratio"] == pytest.approx(1.0)


def test_compute_side_offset_reads_the_cars_by_car_index(mock_service, mock_ctx):
    # Car index 1 has no driver (the pace car, a car that has left): car 2 is
    # the side car.
    # 0.001 * 4000 = 4 m -> 4 / 8 = 0.5
    ctx = mock_ctx(
        cars=make_cars(
            make_car(0, lap_dist_pct=0.50),
            make_car(2, lap_dist_pct=0.501),
        ),
        player_idx=0,
        track_length_m=4000.0,
    )

    assert mock_service._compute_side_offset(ctx)["offset_ratio"] == (
        pytest.approx(0.5)
    )


@pytest.mark.parametrize(
    "is_pitroad",
    [
        [False, True, False],   # player on the track, car 1 on pit road
        [True, False, True],    # player on pit road, car 1 on the track
    ],
)
def test_compute_side_offset_skips_cars_behind_the_pit_wall(
    mock_service,
    mock_ctx,
    is_pitroad,
):
    # Car 1 at 0.5005 is closer, but on the other side of the pit wall.
    # Car 2 at 0.501: 0.001 * 4000 = 4 m -> 4 / 8 = 0.5
    ctx = mock_ctx(
        cars=make_cars(
            make_car(0, lap_dist_pct=0.50, is_in_pitroad=is_pitroad[0]),
            make_car(1, lap_dist_pct=0.5005, is_in_pitroad=is_pitroad[1]),
            make_car(2, lap_dist_pct=0.501, is_in_pitroad=is_pitroad[2]),
        ),
        player_idx=0,
        track_length_m=4000.0,
    )

    assert mock_service._compute_side_offset(ctx)["offset_ratio"] == (
        pytest.approx(0.5)
    )


def test_compute_side_offset_without_a_side_car(mock_service, mock_ctx):
    ctx = mock_ctx(
        cars=cars_at(0.50),
        player_idx=0,
        track_length_m=4000.0,
    )

    assert mock_service._compute_side_offset(ctx) is None
