import pytest

from backend.components.car_class import NO_CLASS_COLOR, CarClassComponent
from car_factory import make_car, make_cars


# --- is_multiclass ---


@pytest.mark.parametrize(
    "first_class_id,second_class_id,expected",
    [
        (1, 1, False),
        (1, 2, True),
        # Class 0 (an AI session without classes) counts as a class too.
        (0, 0, False),
        (0, 1, True),
    ],
)
def test_is_multiclass(first_class_id, second_class_id, expected):
    cars = make_cars(
        make_car(0, class_id=first_class_id),
        make_car(1, class_id=second_class_id),
    )

    is_multiclass = CarClassComponent.is_multiclass(cars)

    assert is_multiclass is expected


def test_is_multiclass_is_false_without_cars():
    is_multiclass = CarClassComponent.is_multiclass({})

    assert is_multiclass is False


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
    is_same_class = CarClassComponent.is_same_class(reference_class_id, target_class_id)

    assert is_same_class is expected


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
    color = CarClassComponent.class_color(rgb, multiclass=True)

    assert color == expected


def test_class_color_returns_none_without_color():
    color = CarClassComponent.class_color(NO_CLASS_COLOR, multiclass=True)

    # White stands for "no class color".
    assert color is None


def test_class_color_returns_none_in_single_class_sessions():
    color = CarClassComponent.class_color(0xFF0000, multiclass=False)

    # One class: nothing to tell apart.
    assert color is None
