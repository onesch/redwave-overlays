import pytest

from backend.components.position import PositionComponent


# --- starting_positions ---


def test_starting_positions_count_from_one():
    results = [
        {"CarIdx": 0, "Position": 1, "ClassPosition": 0},
        {"CarIdx": 1, "Position": 2, "ClassPosition": 1},
        {"CarIdx": 2, "Position": 0, "ClassPosition": 0},
    ]

    positions = PositionComponent.starting_positions(results)

    assert positions == (
        {0: 2, 1: 3, 2: 1},
        {0: 1, 1: 2, 2: 1},
    )


def test_starting_positions_skip_a_result_without_car_idx():
    results = [
        {"CarIdx": 0, "Position": 1, "ClassPosition": 0},
        {"Position": 2, "ClassPosition": 1},
    ]

    positions = PositionComponent.starting_positions(results)

    assert positions == ({0: 2}, {0: 1})


def test_starting_positions_skip_missing_positions():
    results = [
        {"CarIdx": 0, "Position": None, "ClassPosition": 0},
        {"CarIdx": 1, "Position": 2, "ClassPosition": None},
    ]

    positions = PositionComponent.starting_positions(results)

    assert positions == ({1: 3}, {0: 1})


def test_starting_positions_are_empty_without_qualify_results():
    positions = PositionComponent.starting_positions([])

    assert positions == ({}, {})


# --- places ---


@pytest.mark.parametrize(
    "position,starting_positions,expected",
    [
        (9, {0: 2}, 9),     # classified
        (0, {0: 2}, 2),     # not classified yet: the starting position
        (0, {}, None),      # no qualifying either
        (1, {0: 2}, 1),     # the leader
        (-1, {0: 2}, None), # the car has no place
    ],
)
def test_places_of_one_car(position, starting_positions, expected):
    places = PositionComponent.places([position], starting_positions)

    assert places == [expected]


def test_places_resolve_every_car():
    # Classified, not yet (the start), no place, not yet without a start.
    positions = [3, 0, -1, 0]
    starting_positions = {1: 2, 2: 4}

    places = PositionComponent.places(positions, starting_positions)

    assert places == [3, 2, None, None]


def test_places_are_empty_without_positions():
    places = PositionComponent.places([], {0: 1})

    assert places == []
