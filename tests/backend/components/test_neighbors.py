import pytest

from backend.components.neighbors import NeighborsComponent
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


def closest(*cars, time_line=None, per_side=3):
    """The neighbors of the first car; by default the time line is empty."""
    return NeighborsComponent.closest(
        player=cars[0],
        cars=make_cars(*cars),
        time_line=time_line or TrackTimeLineComponent(),
        per_side=per_side,
    )


def idxs(neighbors) -> list[int]:
    return [neighbor.idx for neighbor in neighbors]


def gaps(neighbors) -> dict[int, float]:
    return {neighbor.idx: neighbor.gap_seconds for neighbor in neighbors}


# --- choice of the cars ---


def test_closest_orders_the_cars_by_distance_gap():
    ahead, behind = closest(
        car_at(0, 0.5),
        car_at(1, 0.8),
        car_at(2, 0.6),
        car_at(3, 0.2),
        car_at(4, 0.4),
    )

    assert idxs(ahead) == [2, 1]
    assert idxs(behind) == [4, 3]


@pytest.mark.parametrize("per_side", [1, 3])
def test_closest_returns_at_most_per_side_cars(per_side):
    # Cars 1-8 ahead of the player and 9-16 behind, 0.01 lap apart.
    ahead, behind = closest(
        car_at(0, 0.5),
        *(car_at(idx, 0.5 + 0.01 * idx) for idx in range(1, 9)),
        *(car_at(idx, 0.5 - 0.01 * (idx - 8)) for idx in range(9, 17)),
        per_side=per_side,
    )

    assert idxs(ahead) == [1, 2, 3][:per_side]
    assert idxs(behind) == [9, 10, 11][:per_side]


def test_closest_across_the_start_finish_line():
    # Car 1 is ahead across the line.
    ahead, behind = closest(car_at(0, 0.98), car_at(1, 0.02), car_at(2, 0.95))

    assert idxs(ahead) == [1]
    assert ahead[0].gap_pct == pytest.approx(0.04)
    assert ahead[0].gap_seconds == pytest.approx(4.0)
    assert idxs(behind) == [2]
    assert behind[0].gap_pct == pytest.approx(-0.03)
    assert behind[0].gap_seconds == pytest.approx(-3.0)


def test_closest_skips_cars_off_the_track_and_level_with_the_player():
    ahead, behind = closest(
        car_at(0, 0.5), car_at(1, 0.6), car_at(2, -1, est_time=0), car_at(3, 0.5)
    )

    assert idxs(ahead) == [1]
    assert behind == []


def test_closest_is_empty_when_the_player_is_off_the_track():
    player = car_at(0, -1, est_time=0)

    assert closest(player, car_at(1, 0.6), car_at(2, 0.9)) == ([], [])


def test_closest_keeps_cars_of_other_classes():
    other_class = {"class_id": 2, "est_lap_time": 80.0}

    ahead, behind = closest(
        car_at(0, 0.5),
        car_at(1, 0.6),
        car_at(2, 0.7, est_time=56.0, **other_class),
        car_at(3, 0.4, est_time=32.0, **other_class),
    )

    assert idxs(ahead) == [1, 2]
    assert idxs(behind) == [3]


# --- time gaps ---


# The player, a GT3 car of another model with a 2% slower reference lap and
# a car of another class.
TRAFFIC = [
    car_at(0, 0.5),
    car_at(1, 0.6, est_time=61.2, est_lap_time=102.0),
    car_at(2, 0.7, est_time=56.0, est_lap_time=80.0, class_id=2),
]


def test_time_gaps_to_every_car_come_from_the_time_line():
    # The player's car is slow between 0.5 and 0.7: 0.2 lap takes 30 s,
    # not the 20 s of the average pace (100 s lap).
    time_line = TrackTimeLineComponent()
    time_line.bind("track", 1, 100.0)
    for segment in range(SEGMENTS_PER_LAP):
        pct = (segment + 0.5) / SEGMENTS_PER_LAP
        est_time = pct * 100 + min(max(pct - 0.5, 0), 0.2) * 50
        time_line.record(car_at(0, pct, est_time=est_time))

    ahead, _ = closest(*TRAFFIC, time_line=time_line)

    # 0.1 lap into the slow part takes 15 s, 0.2 lap takes 30 s.
    assert gaps(ahead) == pytest.approx({1: 15.0, 2: 30.0}, abs=0.05)


def test_time_gaps_fall_back_until_the_time_line_has_data():
    ahead, _ = closest(*TRAFFIC)

    # Same class: CarIdxEstTime rescaled from the 102 s car model,
    # 61.2 * 100 / 102 - 50 = 10 s. Another class: 0.2 lap * 100 s.
    assert gaps(ahead) == pytest.approx({1: 10.0, 2: 20.0})
