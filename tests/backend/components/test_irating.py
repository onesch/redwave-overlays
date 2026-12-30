import pytest

from backend.components.irating import CarIRatingContext, IRatingComponent
from car_factory import make_car, make_cars
from state_factory import make_session


# --- _win_probability ---


@pytest.mark.parametrize(
    "rating,opponent_rating,expected",
    [
        (2000, 2000, 0.5),
        (2000, 1800, 0.5385630371161682),
        (1800, 2000, 0.4614369628838318),
    ],
)
def test_win_probability(rating, opponent_rating, expected):
    probability = IRatingComponent._win_probability(rating, opponent_rating)

    assert probability == pytest.approx(expected)


def test_win_probability_is_complementary():
    driver = IRatingComponent._win_probability(2200, 1600)
    opponent = IRatingComponent._win_probability(1600, 2200)

    assert driver + opponent == pytest.approx(1.0)


# --- _class_deltas ---


@pytest.mark.parametrize(
    "iratings,expected",
    [
        ([2000, 1800, 1700], [60, 2, -60]),
        ([1000, 2000], [72, -71]),
        ([1800], [1]),
        ([], []),
    ],
)
def test_class_deltas(iratings, expected):
    deltas = IRatingComponent._class_deltas(iratings)

    assert deltas == expected


# --- deltas ---


def test_deltas_calculate_every_class_by_its_places():
    cars = [
        CarIRatingContext(0, 2000, class_id=1, place=2),
        CarIRatingContext(1, 1800, class_id=2, place=1),
        CarIRatingContext(2, 1700, class_id=1, place=1),
    ]

    deltas = IRatingComponent.deltas(cars, make_session())

    # Class 1: car 2 (1700) beats car 0 (2000); class 2: car 1 alone.
    assert deltas == {2: 56, 0: -55, 1: 1}


def test_deltas_leave_out_cars_without_a_place():
    cars = [
        CarIRatingContext(0, 2000, class_id=1, place=1),
        CarIRatingContext(1, 1800, class_id=1, place=None),
    ]

    deltas = IRatingComponent.deltas(cars, make_session())

    assert deltas == {0: 1}


def test_deltas_are_empty_without_cars():
    deltas = IRatingComponent.deltas([], make_session())

    assert deltas == {}


@pytest.mark.parametrize(
    "is_official,session_type",
    [
        (True, "Practice"),
        # A hosted or an offline race.
        (False, "Race"),
    ],
)
def test_deltas_are_empty_in_practice_and_unofficial_races(
    is_official, session_type
):
    session = make_session(
        is_official=is_official, current_session={"SessionType": session_type}
    )
    cars = [
        CarIRatingContext(0, 2000, class_id=1, place=1),
        CarIRatingContext(1, 1800, class_id=1, place=2),
    ]

    deltas = IRatingComponent.deltas(cars, session)

    assert deltas == {}


# --- sof ---


def test_sof_of_one_class():
    cars = make_cars(
        make_car(0, irating=2000),
        make_car(1, irating=1800),
        make_car(2, irating=1700),
    )

    sof = IRatingComponent.sof(cars, class_id=1)

    assert sof == 1829


def test_sof_of_an_uneven_field():
    cars = make_cars(
        make_car(0, irating=1000),
        make_car(1, irating=2000),
    )

    sof = IRatingComponent.sof(cars, class_id=1)

    assert sof == 1446


def test_sof_leaves_out_the_other_classes():
    cars = make_cars(
        make_car(0, irating=2000, class_id=1),
        make_car(1, irating=1800, class_id=2),
        make_car(2, irating=1700, class_id=1),
    )

    sof = IRatingComponent.sof(cars, class_id=1)

    assert sof == 1845


def test_sof_leaves_out_drivers_without_an_irating():
    cars = make_cars(
        make_car(0, irating=2000),
        make_car(1, irating=1700),
        make_car(2, irating=0),
    )

    sof = IRatingComponent.sof(cars, class_id=1)

    assert sof == 1845


def test_sof_is_zero_if_no_driver_has_an_irating():
    cars = make_cars(make_car(0, irating=0))

    sof = IRatingComponent.sof(cars, class_id=1)

    assert sof == 0


def test_sof_is_none_with_an_ai_driver():
    cars = make_cars(
        make_car(0, irating=2000),
        make_car(1, irating=0, is_ai=True),
    )

    sof = IRatingComponent.sof(cars, class_id=1)

    assert sof is None
