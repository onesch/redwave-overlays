import pytest

from backend.components.car_class import NO_CLASS_COLOR, CarClassComponent


# --- is_multiclass ---


@pytest.mark.parametrize(
    "drivers,expected",
    [
        ([{"CarClassID": 1}, {"CarClassID": 1}], False),
        ([{"CarClassID": 1}, {"CarClassID": 2}], True),
        # The pace car has its own class id, which must not count.
        (
            [
                {"CarClassID": 5},
                {"CarClassID": 5},
                {"UserName": "Pace Car", "CarClassID": 11, "CarIsPaceCar": 1},
            ],
            False,
        ),
        # Class 0 (an AI session without classes) counts as a class too.
        ([{"CarClassID": 0}, {"CarClassID": 0}], False),
        ([{"CarClassID": 0}, {"CarClassID": 1}], True),
        ([], False),
    ],
)
def test_is_multiclass(drivers, expected):
    assert CarClassComponent.is_multiclass(drivers) is expected


# --- is_same_class ---


@pytest.mark.parametrize(
    "reference_class_id,target_class_id,expected",
    [
        (1, 1, True),
        (1, 2, False),
        (0, 0, True),
    ],
)
def test_is_same_class(reference_class_id, target_class_id, expected):
    assert CarClassComponent.is_same_class(
        reference_class_id, target_class_id
    ) is expected


# --- class_color ---


@pytest.mark.parametrize(
    "rgb,expected",
    [
        (0xFF0000, "#ff0000"),
        (0x0000FF, "#0000ff"),
        (0x00000A, "#00000a"),  # zero-padded to six digits
        (0x000000, "#000000"),
    ],
)
def test_class_color_in_multiclass_sessions(rgb, expected):
    assert CarClassComponent.class_color(rgb, multiclass=True) == expected


def test_class_color_returns_none_without_color():
    # White stands for "no class color".
    assert CarClassComponent.class_color(NO_CLASS_COLOR, multiclass=True) is None


def test_class_color_returns_none_in_single_class_sessions():
    # One class: nothing to tell apart.
    assert CarClassComponent.class_color(0xFF0000, multiclass=False) is None
