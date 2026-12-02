from typing import Any


class PositionComponent:
    """
    Place of a car in the classification (CarIdxPosition,
    CarIdxClassPosition) and its starting place from the qualifying.
    """

    @staticmethod
    def starting_positions(
        qualify_results: list[dict[str, Any]],
    ) -> tuple[dict[int, int], dict[int, int]]:
        """
        Return the starting overall and class positions by car index.

        QualifyResultsInfo.Results counts positions from 0, the leaderboard
        from 1. Results without a car index or a position are skipped.

        Examples:
            ```
            qualify_results = [
                {"CarIdx": 0, "Position": 1, "ClassPosition": 0},
                {"CarIdx": 1, "Position": 0, "ClassPosition": None},
                {"Position": 2, "ClassPosition": 1},    # no CarIdx
            ]
            starting_positions(qualify_results) >>> ({0: 2, 1: 1}, {0: 1})
            ```

        Args:
            qualify_results: QualifyResultsInfo.Results from iRacing.

        Returns:
            (overall positions, class positions), both keyed by car index
                and counted from 1.
        """
        starting_positions: dict[int, int] = {}
        starting_class_positions: dict[int, int] = {}

        for result in qualify_results:
            car_idx = result.get("CarIdx")
            if car_idx is None:
                continue

            position = result.get("Position")
            class_position = result.get("ClassPosition")

            if position is not None:
                starting_positions[car_idx] = position + 1
            if class_position is not None:
                starting_class_positions[car_idx] = class_position + 1

        return starting_positions, starting_class_positions

    @staticmethod
    def resolve(position: Any, starting_position: int | None) -> int | None:
        """
        Return the place to show for a car.

        iRacing sends 0 until the car is classified (before the start), so
        the starting position is shown then; -1 means the car has no place.

        Examples:
            ```
            resolve(9,  starting_position=2)    >>> 9     # classified
            resolve(0,  starting_position=2)    >>> 2     # not yet, the start
            resolve(0,  starting_position=None) >>> None  # no qualifying
            resolve(-1, starting_position=2)    >>> None  # no place
            ```
        Args:
            position: CarIdxPosition or CarIdxClassPosition of the car.
            starting_position: Starting position of the car
                (see starting_positions).

        Returns:
            The current place, else the starting place, else None.
        """
        if position == -1:
            return None
        if isinstance(position, int) and position > 0:
            return position
        return starting_position
