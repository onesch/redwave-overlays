"""Cars for the tests, with every field iRacing sends."""

from typing import Any

from backend.components.car import CarContext


def make_driver(idx: int, **overrides) -> dict[str, Any]:
    """A DriverInfo.Drivers entry; the overrides are named like its keys."""
    return {
        "CarIdx": idx,
        "CarIsPaceCar": 0,
        "CarIsAI": 0,
        "CarNumber": str(idx),
        "UserName": f"Driver{idx}",
        "IRating": 2000,
        "LicString": "A 4.99",
        "CarClassID": 1,
        "CarClassColor": 0xFF0000,
        "CarClassEstLapTime": 100.0,
        **overrides,
    }


def make_pace_car(idx: int) -> dict[str, Any]:
    """The DriverInfo.Drivers entry of the pace car, in its own class."""
    return make_driver(
        idx,
        CarIsPaceCar=1,
        CarNumber="0",
        UserName="Pace Car",
        IRating=0,
        LicString="R 0.00",
        CarClassID=11,
        CarClassColor=0xFFFFFF,
    )


def make_car(idx: int = 0, **overrides) -> CarContext:
    """A CarContext; the overrides are named like its fields."""
    values = {
        "number": str(idx),
        "user_name": f"Driver{idx}",
        "irating": 2000,
        "license": "A 4.99",
        "class_id": 1,
        "class_color": 0xFF0000,
        "est_lap_time": 100.0,
        "lap_dist_pct": 0.5,
        "est_time": 50.0,
        "is_on_pit_road": False,
        "is_ai": False,
        **overrides,
    }
    return CarContext(idx=idx, **values)


def make_cars(*cars: CarContext) -> dict[int, CarContext]:
    """The cars keyed by car index, like CarComponent.race_cars returns them."""
    return {car.idx: car for car in cars}
