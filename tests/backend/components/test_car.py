import pytest

from backend.components.car import CarComponent, CarContext
from car_factory import make_car, make_cars, make_driver, make_pace_car


# --- race_cars ---


def test_race_cars_take_the_driver_and_the_telemetry_of_the_car():
    driver = {
        "CarIdx": 0,
        "CarIsPaceCar": 0,
        "CarIsAI": 1,
        "CarNumber": "07",
        "UserName": "Name Lastname",
        "IRating": 2000,
        "LicString": "A 4.99",
        "CarClassID": 4074,
        "CarClassColor": 0xFF0000,
        "CarClassEstLapTime": 230.72,
    }

    cars = CarComponent.race_cars(
        drivers=[driver],
        lap_dist_pcts=[0.5],
        est_times=[115.36],
        on_pit_road=[True],
    )

    assert cars == {
        0: CarContext(
            idx=0,
            number="07",
            user_name="Name Lastname",
            irating=2000,
            license="A 4.99",
            class_id=4074,
            class_color=0xFF0000,
            est_lap_time=230.72,
            lap_dist_pct=0.5,
            est_time=115.36,
            is_on_pit_road=True,
            is_ai=True,
        )
    }


def test_race_cars_are_matched_by_car_index_without_the_pace_car():
    # Car index 1 has no driver: the list position is not the car index.
    cars = CarComponent.race_cars(
        drivers=[make_driver(0), make_driver(2), make_pace_car(3)],
        lap_dist_pcts=[0.5, -1, 0.62, 0.1],
        est_times=[50.0, 0, 62.0, 7.0],
        on_pit_road=[False, False, True, True],
    )

    assert list(cars) == [0, 2]
    assert cars[0].idx == 0
    assert cars[0].lap_dist_pct == 0.5
    assert cars[0].est_time == 50.0
    assert cars[0].is_on_pit_road is False
    assert cars[2].idx == 2
    assert cars[2].lap_dist_pct == 0.62
    assert cars[2].est_time == 62.0
    assert cars[2].is_on_pit_road is True


def test_race_cars_of_an_empty_session():
    cars = CarComponent.race_cars(
        drivers=[], lap_dist_pcts=[], est_times=[], on_pit_road=[]
    )

    assert cars == {}


# --- has_ai_drivers ---


def test_has_ai_drivers_with_an_ai_driver():
    cars = make_cars(
        make_car(0, is_ai=False),
        make_car(1, is_ai=True),
    )

    result = CarComponent.has_ai_drivers(cars)

    assert result is True


def test_has_ai_drivers_without_ai_drivers():
    cars = make_cars(
        make_car(0, is_ai=False),
        make_car(1, is_ai=False),
    )

    result = CarComponent.has_ai_drivers(cars)

    assert result is False


# --- is_pace_car ---


@pytest.mark.parametrize(
    "driver,expected",
    [
        ({"UserName": "Pace Car", "CarIsPaceCar": 1}, True),
        ({"UserName": "Driver1", "CarIsPaceCar": 0}, False),
    ],
)
def test_is_pace_car(driver, expected):
    is_pace_car = CarComponent.is_pace_car(driver)

    assert is_pace_car is expected
