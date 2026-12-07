import math
from dataclasses import dataclass

# The iRacing rating formula, after:
# https://github.com/arrecio/ircalculator
# https://github.com/Turbo87/irating-rs
# https://github.com/SIMRacingApps/SIMRacingApps/files/3617438/iRacing.SOF.iRating.Calculator.v1_1.xlsx

# Scale of the iRating formula: 1600 / ln 2.
BASE_RATING = 1600 / math.log(2)


@dataclass(frozen=True)
class CarIRatingContext:
    """
    iRating data of one car: its driver's iRating, its class and its place.

    Built once per snapshot by a feature service for the cars whose driver
    has an iRating (not the pace car, an AI driver or a spectator).

    Examples:
        ```
        CarIRatingContext(
            car_idx=3,          # index in DriverInfo.Drivers
            irating=2150,       # DriverInfo.Drivers[i].IRating
            class_id=4074,      # DriverInfo.Drivers[i].CarClassID
            place=5,            # see PositionComponent.places
        )
        ```
    Attributes:
        car_idx (int):
            Car index of the car.
        irating (int):
            iRating of the driver, always above 0.
        class_id (int | None):
            Car class of the car (CarClassID).
        place (int | None):
            Place of the car in its race, None for a car without one.
    """

    car_idx: int
    irating: int
    class_id: int | None
    place: int | None


class IRatingComponent:
    """
    iRating of the drivers: the change if the race ended now and the
    Strength of Field.
    """

    @staticmethod
    def _win_probability(rating: float, opponent_rating: float) -> float:
        """
        Return the chance of a driver to finish ahead of an opponent.

        Examples:
            ```
            _win_probability(2000, 2000) >>> 0.5
            _win_probability(2000, 1800) >>> 0.539
            _win_probability(1800, 2000) >>> 0.461
            ```
        Args:
            rating: iRating of the driver.
            opponent_rating: iRating of the opponent.

        Returns:
            The chance from 0.0 to 1.0.
        """
        exp = math.exp(-rating / BASE_RATING)
        opponent_exp = math.exp(-opponent_rating / BASE_RATING)

        quality = (1 - exp) * opponent_exp
        opponent_quality = (1 - opponent_exp) * exp

        return quality / (quality + opponent_quality)

    @classmethod
    def _class_deltas(cls, iratings: list[int]) -> list[int]:
        """
        Return the iRating change of every driver of one class.

        A driver gains for every driver beaten and loses for every driver
        finishing ahead, by the chance to win against each of them.

        Examples:
            ```
            _class_deltas([2000, 1800, 1700]) >>> [60, 2, -60]
            _class_deltas([1000, 2000])       >>> [72, -71]   # an upset
            _class_deltas([1800])             >>> [1]
            ```
        Args:
            iratings: iRatings of the drivers in their finishing order.

        Returns:
            The iRating changes in the same order.
        """
        total = len(iratings)
        deltas = []

        for place, rating in enumerate(iratings, start=1):
            expected = -0.5 + sum(
                cls._win_probability(rating, opponent_rating)
                for opponent_rating in iratings
            )
            change = (
                total - place - expected - ((total / 2) - place) / 100
            ) * 200 / total

            deltas.append(round(change))

        return deltas

    @classmethod
    def deltas(cls, cars: list[CarIRatingContext]) -> dict[int, int]:
        """
        Return the iRating change of every car if the race ended now.

        Every class is a race of its own. Cars without a place are left out.

        Examples:
            ```
            cars = [
                CarIRatingContext(0, 2000, class_id=1, place=2),
                CarIRatingContext(1, 1800, class_id=2, place=1),
                CarIRatingContext(2, 1700, class_id=1, place=1),
                CarIRatingContext(3, 1600, class_id=2, place=None),
            ]

            deltas(cars) >>> {2: 56, 0: -55, 1: 1}
            ```
        Args:
            cars: iRating data of the cars (see CarIRatingContext).

        Returns:
            The iRating change keyed by car index.
        """
        placed = sorted(
            (car for car in cars if car.place is not None),
            key=lambda car: car.place,
        )

        # The cars of every class in the order of their places.
        classes: dict[int | None, list[CarIRatingContext]] = {}
        for car in placed:
            classes.setdefault(car.class_id, []).append(car)

        deltas: dict[int, int] = {}
        for class_cars in classes.values():
            changes = cls._class_deltas([car.irating for car in class_cars])
            for car, delta in zip(class_cars, changes):
                deltas[car.car_idx] = delta

        return deltas

    @staticmethod
    def sof(iratings: list[int]) -> int:
        """
        Return the Strength of Field of a race.

        Examples:
            ```
            sof([2000, 1800, 1700]) >>> 1829
            sof([1000, 2000])       >>> 1446
            sof([])                 >>> 0
            ```
        Args:
            iratings: iRatings of the drivers of the race.

        Returns:
            The SOF, 0 for a race without drivers.
        """
        if not iratings:
            return 0

        total = sum(math.exp(-rating / BASE_RATING) for rating in iratings)

        return int(-BASE_RATING * math.log(total / len(iratings)))
