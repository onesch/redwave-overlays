import pytest
from irsdk import CarLeftRight

from backend.components.proximity import (
    DANGER_M,
    MAX_SHOW_DIST_M,
    WARNING_M,
    ProximityComponent,
)
from car_factory import make_car, make_cars


# --- is_nearby ---


@pytest.mark.parametrize(
    "dist_m,expected",
    [
        (0.0, True),
        (5.0, True),
        (MAX_SHOW_DIST_M, True),
        (MAX_SHOW_DIST_M + 0.1, False),
        (-1.0, False),
    ],
)
def test_is_nearby(dist_m, expected):
    is_nearby = ProximityComponent.is_nearby(dist_m)

    assert is_nearby is expected


# --- severity ---


@pytest.mark.parametrize(
    "dist_m,expected",
    [
        (0.0, "danger"),
        (DANGER_M, "danger"),
        (5.0, "warning"),
        (WARNING_M, "warning"),
        (10.0, "clear"),
        (MAX_SHOW_DIST_M, "clear"),
    ],
)
def test_severity(dist_m, expected):
    severity = ProximityComponent.severity(dist_m)

    assert severity == expected


@pytest.mark.parametrize("dist_m", [MAX_SHOW_DIST_M + 0.1, -1.0])
def test_severity_is_none_when_the_car_is_not_nearby(dist_m):
    severity = ProximityComponent.severity(dist_m)

    assert severity is None


# --- _car_sides ---


@pytest.mark.parametrize(
    "car_left_right,expected",
    [
        (CarLeftRight.off, set()),
        (CarLeftRight.clear, set()),
        (CarLeftRight.car_left, {"left"}),
        (CarLeftRight.two_cars_left, {"left"}),
        (CarLeftRight.car_right, {"right"}),
        (CarLeftRight.two_cars_right, {"right"}),
        (CarLeftRight.car_left_right, {"left", "right"}),
    ],
)
def test_car_sides(car_left_right, expected):
    sides = ProximityComponent._car_sides(car_left_right)

    assert sides == expected


# --- side_offsets ---


# The player (car 0) at 0.50 and car 1 at 0.501 on a 4000 m track:
# 0.001 * 4000 = 4 m ahead, 4 / 8 = 0.5.
SIDE_CARS = make_cars(
    make_car(0, lap_dist_pct=0.50),
    make_car(1, lap_dist_pct=0.501),
)


@pytest.mark.parametrize(
    "car_left_right,expected",
    [
        (CarLeftRight.car_left, (0.5, None)),
        (CarLeftRight.two_cars_left, (0.5, None)),
        (CarLeftRight.car_right, (None, 0.5)),
        (CarLeftRight.two_cars_right, (None, 0.5)),
        (CarLeftRight.car_left_right, (0.5, 0.5)),
        (CarLeftRight.clear, (None, None)),
        (CarLeftRight.off, (None, None)),
    ],
)
def test_side_offsets_gives_the_offset_to_the_sides_with_cars(
    car_left_right, expected
):
    offsets = ProximityComponent.side_offsets(
        car_left_right, SIDE_CARS[0], SIDE_CARS, 4000.0
    )

    assert offsets == expected


def test_side_offsets_without_a_car_on_the_players_side_of_the_pit_wall():
    # CarLeftRight sees car 1, but it is on the pit road.
    cars = make_cars(
        make_car(0, lap_dist_pct=0.50),
        make_car(1, lap_dist_pct=0.501, is_on_pit_road=True),
    )

    offsets = ProximityComponent.side_offsets(
        CarLeftRight.car_left, cars[0], cars, 4000.0
    )

    assert offsets == (None, None)


# --- _side_offset ---


@pytest.mark.parametrize(
    "side_car_dist,track_length_m,expected",
    [
        (0.501, 4000.0, 0.5),    # 0.001 * 4000 = 4 m, 4 / 8
        (0.499, 4000.0, -0.5),   # 4 m behind
        (0.501, 6000.0, 0.75),   # 0.001 * 6000 = 6 m, 6 / 8
        (0.52, 4000.0, 1.0),     # 0.02 * 4000 = 80 m, limited to 8 m
        (0.48, 4000.0, -1.0),    # 80 m behind, limited to -8 m
        (0.52, 6000.0, 1.0),     # 0.02 * 6000 = 120 m, limited to 8 m
    ],
)
def test_side_offset(side_car_dist, track_length_m, expected):
    cars = make_cars(
        make_car(0, lap_dist_pct=0.50),
        make_car(1, lap_dist_pct=side_car_dist),
    )

    offset_ratio = ProximityComponent._side_offset(cars[0], cars, track_length_m)

    assert offset_ratio == pytest.approx(expected)


def test_side_offset_takes_the_closest_car():
    # Car 2 at 0.501 is closer than car 1 at 0.52: 4 m -> 4 / 8 = 0.5.
    cars = make_cars(
        make_car(0, lap_dist_pct=0.50),
        make_car(1, lap_dist_pct=0.52),
        make_car(2, lap_dist_pct=0.501),
    )

    offset_ratio = ProximityComponent._side_offset(cars[0], cars, 4000.0)

    assert offset_ratio == pytest.approx(0.5)


def test_side_offset_reads_the_cars_by_car_index():
    # Car index 1 has no driver (the pace car, a car that has left): car 2 is
    # the side car. 0.001 * 4000 = 4 m -> 4 / 8 = 0.5
    cars = make_cars(
        make_car(0, lap_dist_pct=0.50),
        make_car(2, lap_dist_pct=0.501),
    )

    offset_ratio = ProximityComponent._side_offset(cars[0], cars, 4000.0)

    assert offset_ratio == pytest.approx(0.5)


@pytest.mark.parametrize(
    "on_pit_road",
    [
        [False, True, False],   # player on the track, car 1 on pit road
        [True, False, True],    # player on pit road, car 1 on the track
    ],
)
def test_side_offset_skips_cars_behind_the_pit_wall(on_pit_road):
    # Car 1 at 0.5005 is closer, but on the other side of the pit wall.
    # Car 2 at 0.501: 0.001 * 4000 = 4 m -> 4 / 8 = 0.5
    cars = make_cars(
        make_car(0, lap_dist_pct=0.50, is_on_pit_road=on_pit_road[0]),
        make_car(1, lap_dist_pct=0.5005, is_on_pit_road=on_pit_road[1]),
        make_car(2, lap_dist_pct=0.501, is_on_pit_road=on_pit_road[2]),
    )

    offset_ratio = ProximityComponent._side_offset(cars[0], cars, 4000.0)

    assert offset_ratio == pytest.approx(0.5)


def test_side_offset_without_another_car():
    cars = make_cars(make_car(0, lap_dist_pct=0.50))

    offset_ratio = ProximityComponent._side_offset(cars[0], cars, 4000.0)

    assert offset_ratio is None
