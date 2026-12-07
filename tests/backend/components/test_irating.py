import pytest

from backend.components.irating import CarIRatingContext, IRatingComponent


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
    assert IRatingComponent._win_probability(rating, opponent_rating) == (
        pytest.approx(expected)
    )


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
    assert IRatingComponent._class_deltas(iratings) == expected


# --- deltas ---


def test_deltas_calculate_every_class_by_its_places():
    cars = [
        CarIRatingContext(0, 2000, class_id=1, place=2),
        CarIRatingContext(1, 1800, class_id=2, place=1),
        CarIRatingContext(2, 1700, class_id=1, place=1),
    ]

    # Class 1: car 2 (1700) beats car 0 (2000); class 2: car 1 alone.
    assert IRatingComponent.deltas(cars) == {2: 56, 0: -55, 1: 1}


def test_deltas_leave_out_cars_without_a_place():
    cars = [
        CarIRatingContext(0, 2000, class_id=1, place=1),
        CarIRatingContext(1, 1800, class_id=1, place=None),
    ]

    assert IRatingComponent.deltas(cars) == {0: 1}


def test_deltas_are_empty_without_cars():
    assert IRatingComponent.deltas([]) == {}


# --- sof ---


@pytest.mark.parametrize(
    "iratings,expected",
    [
        ([2000, 1800, 1700], 1829),
        ([1000, 2000], 1446),
        ([], 0),
    ],
)
def test_sof(iratings, expected):
    assert IRatingComponent.sof(iratings) == expected
