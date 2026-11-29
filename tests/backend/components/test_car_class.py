import pytest

from backend.components.car_class import NO_CLASS_COLOR, CarClassComponent


# --- is_pace_car ---


@pytest.mark.parametrize(
    "driver,expected",
    [
        ({"UserName": "PACE CAR"}, True),
        ({"UserName": "pace car"}, True),
        ({"UserName": "Safety Car", "CarIsPaceCar": 1}, True),
        ({"UserName": "Pace Car", "CarIsPaceCar": 0}, True),
        ({"UserName": "Driver1", "CarIsPaceCar": 0}, False),
        ({"UserName": ""}, False),
        ({}, False),
    ],
)
def test_is_pace_car_by_flag_or_name(driver, expected):
    assert CarClassComponent.is_pace_car(driver) is expected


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
        # Entries without a class id are ignored.
        ([{"CarClassID": 1}, {"CarClassID": None}, {}], False),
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
        (1, None, False),
        (None, 1, False),
        (None, None, False),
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


@pytest.mark.parametrize(
    "rgb",
    [
        None,
        "16711680",
        NO_CLASS_COLOR,  # white stands for "no class color"
    ],
)
def test_class_color_returns_none_without_color(rgb):
    assert CarClassComponent.class_color(rgb, multiclass=True) is None


def test_class_color_returns_none_in_single_class_sessions():
    # One class: nothing to tell apart.
    assert CarClassComponent.class_color(0xFF0000, multiclass=False) is None
