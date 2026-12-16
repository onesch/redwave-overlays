import pytest

from backend.components.track_time_line import (
    SEGMENTS_PER_LAP,
    TrackTimeLineComponent,
)
from car_factory import make_car, make_cars


def car_at(idx, lap_dist_pct, **overrides):
    """A car at a constant pace of 100 s per lap, unless overridden."""
    return make_car(
        idx,
        **{
            "lap_dist_pct": lap_dist_pct,
            "est_time": lap_dist_pct * 100,
            **overrides,
        },
    )


def idxs(neighbors) -> list[int]:
    return [neighbor["idx"] for neighbor in neighbors]


def gaps(neighbors) -> dict[int, float]:
    return {neighbor["idx"]: neighbor["gap_sec"] for neighbor in neighbors}


# --- collect_candidates ---


def test_collect_candidates_orders_ahead_and_behind_by_distance_gap(
    mock_neighbors,
    mock_ctx,
):
    ctx = mock_ctx(
        cars=make_cars(
            car_at(0, 0.5),
            car_at(1, 0.8),
            car_at(2, 0.6),
            car_at(3, 0.2),
            car_at(4, 0.4),
        )
    )

    ahead, behind = mock_neighbors._collect_candidates(0, ctx)
    ahead, behind = mock_neighbors._sort_candidates(ahead, behind)

    assert idxs(ahead) == [2, 1]
    assert idxs(behind) == [4, 3]


def test_collect_candidates_wraparound_neighbor_detection(mock_neighbors, mock_ctx):
    # Car 1 is ahead across the start/finish line.
    ctx = mock_ctx(cars=make_cars(car_at(0, 0.98), car_at(1, 0.02), car_at(2, 0.95)))

    ahead, behind = mock_neighbors._collect_candidates(0, ctx)

    assert ahead[0]["idx"] == 1
    assert ahead[0]["gap_pct"] == pytest.approx(0.04)
    assert ahead[0]["gap_sec"] == pytest.approx(4.0)
    assert behind[0]["idx"] == 2
    assert behind[0]["gap_pct"] == pytest.approx(-0.03)
    assert behind[0]["gap_sec"] == pytest.approx(-3.0)


def test_collect_candidates_skips_cars_off_the_track(mock_neighbors, mock_ctx):
    ctx = mock_ctx(
        cars=make_cars(car_at(0, 0.5), car_at(1, 0.6), car_at(2, -1, est_time=0))
    )

    ahead, behind = mock_neighbors._collect_candidates(0, ctx)

    assert idxs(ahead) == [1]
    assert behind == []


def test_collect_candidates_returns_empty_for_invalid_player_telemetry(
    mock_neighbors,
    mock_ctx,
):
    ctx = mock_ctx(
        cars=make_cars(car_at(0, -1, est_time=0), car_at(1, 0.6), car_at(2, 0.9))
    )

    assert mock_neighbors._collect_candidates(0, ctx) == ([], [])


# --- sort_candidates ---


def test_sort_candidates(mock_neighbors):
    ahead = [{"gap_pct": 0.3}, {"gap_pct": 0.1}, {"gap_pct": 0.2}]
    behind = [{"gap_pct": -0.3}, {"gap_pct": -0.1}, {"gap_pct": -0.2}]
    sorted_ahead, sorted_behind = mock_neighbors._sort_candidates(
        ahead, behind
    )
    assert [c["gap_pct"] for c in sorted_ahead] == [0.1, 0.2, 0.3]
    assert [c["gap_pct"] for c in sorted_behind] == [-0.1, -0.2, -0.3]


# --- get_neighbors ---


def test_get_neighbors_chooses_three_closest_cars_on_each_side(
    mock_neighbors, mock_ctx
):
    # Cars 1-8 ahead of the player and 9-16 behind, 0.01 lap apart.
    ctx = mock_ctx(
        cars=make_cars(
            car_at(0, 0.5),
            *(car_at(idx, 0.5 + 0.01 * idx) for idx in range(1, 9)),
            *(car_at(idx, 0.5 - 0.01 * (idx - 8)) for idx in range(9, 17)),
        )
    )

    ahead, behind = mock_neighbors.get_neighbors(0, ctx)

    assert idxs(ahead) == [1, 2, 3]
    assert idxs(behind) == [9, 10, 11]


def test_car_index_without_a_driver_does_not_take_a_neighbor_row(
    mock_neighbors, mock_ctx
):
    # The closest car ahead has left: car index 1 has no driver anymore.
    ctx = mock_ctx(
        cars=make_cars(
            car_at(0, 0.5), car_at(2, 0.52), car_at(3, 0.53), car_at(4, 0.54)
        )
    )

    ahead, _ = mock_neighbors.get_neighbors(0, ctx)

    assert idxs(ahead) == [2, 3, 4]


def test_other_class_cars_are_kept_in_neighbors_by_lap_distance(
    mock_neighbors,
    mock_ctx,
):
    other_class = {"class_id": 2, "est_lap_time": 80.0}
    ctx = mock_ctx(
        cars=make_cars(
            car_at(0, 0.5),
            car_at(1, 0.6),
            car_at(2, 0.7, est_time=56.0, **other_class),
            car_at(3, 0.4, est_time=32.0, **other_class),
        ),
        multiclass=True,
    )

    ahead, behind = mock_neighbors.get_neighbors(0, ctx)

    assert idxs(ahead) == [1, 2]
    assert idxs(behind) == [3]
    assert gaps(ahead)[2] == pytest.approx(20.0)


# The player, a GT3 car of another model with a 2% slower reference lap and
# a car of another class.
TRAFFIC = make_cars(
    car_at(0, 0.5),
    car_at(1, 0.6, est_time=61.2, est_lap_time=102.0),
    car_at(2, 0.7, est_time=56.0, est_lap_time=80.0, class_id=2),
)


def test_time_gaps_to_every_car_come_from_the_time_line(mock_neighbors, mock_ctx):
    # The player's car is slow between 0.5 and 0.7: 0.2 lap takes 30 s,
    # not the 20 s of the average pace (100 s lap).
    time_line = TrackTimeLineComponent()
    time_line.bind("track", 1, 100.0)
    for segment in range(SEGMENTS_PER_LAP):
        pct = (segment + 0.5) / SEGMENTS_PER_LAP
        est_time = pct * 100 + min(max(pct - 0.5, 0), 0.2) * 50
        time_line.record(car_at(0, pct, est_time=est_time))

    ahead, _ = mock_neighbors.get_neighbors(
        0, mock_ctx(cars=TRAFFIC, multiclass=True, track_time_line=time_line)
    )

    # 0.1 lap into the slow part takes 15 s, 0.2 lap takes 30 s.
    assert gaps(ahead) == pytest.approx({1: 15.0, 2: 30.0}, abs=0.05)


def test_time_gaps_fall_back_until_the_time_line_has_data(mock_neighbors, mock_ctx):
    ahead, _ = mock_neighbors.get_neighbors(
        0, mock_ctx(cars=TRAFFIC, multiclass=True)
    )

    # Same class: CarIdxEstTime rescaled from the 102 s car model,
    # 61.2 * 100 / 102 - 50 = 10 s. Another class: 0.2 lap * 100 s.
    assert gaps(ahead) == pytest.approx({1: 10.0, 2: 20.0})
