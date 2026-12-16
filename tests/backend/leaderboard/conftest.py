import pytest
from typing import Callable

from backend.components.driver import DriverComponent
from backend.components.position import PositionComponent
from backend.services.leaderboard.neighbors import NeighborsService
from backend.services.leaderboard.context import LeaderboardContext
from backend.services.leaderboard.service import (
    CarDataBuilder,
    LeaderboardService,
)


@pytest.fixture
def mock_service(mock_values: Callable) -> LeaderboardService:
    """
    Returns the LeaderboardService initialized with mock values.
    """

    return LeaderboardService(mock_values())


@pytest.fixture
def mock_builder() -> CarDataBuilder:
    """
    Returns the CarDataBuilder.
    """

    return CarDataBuilder()


@pytest.fixture
def mock_neighbors(mock_builder: CarDataBuilder) -> NeighborsService:
    """
    Returns the NeighborsService initialized with mock_builder.
    """

    return NeighborsService(mock_builder)


@pytest.fixture
def mock_ctx(mock_values: Callable) -> LeaderboardContext:
    """
    Returns the LeaderboardContext with mocked data from mock_values fixture.
    """

    values = mock_values()

    defaults = {
        "drivers": values.get_value("DriverInfo")["Drivers"],
        "positions": values.get_value("CarIdxPosition"),
        "class_positions": values.get_value(
            "CarIdxClassPosition"
        ),
        "last_lap_times": values.get_value(
            "CarIdxLastLapTime"
        ),
        "best_lap_times": values.get_value(
            "CarIdxBestLapTime"
        ),
        "laps_started": values.get_value("CarIdxLap"),
        "session_fastest_lap": 11.1,
        "class_fastest_laps": {1: 11.1, 2: 22.2},
        "lap_dist_pct": values.get_value("CarIdxLapDistPct"),
        "is_pitroad": values.get_value("CarIdxOnPitRoad"),
        "multiclass": False,
        "est_times": values.get_value("CarIdxEstTime"),
        "irating_deltas": {},
        "starting_positions": {0: 2, 1: 3, 2: 1},
        "starting_class_positions": {0: 2, 1: 3, 2: 1},
        "radio_transmit_car_idx": values.get_value("RadioTransmitCarIdx"),
        "player_idx": values.get_value("PlayerCarIdx"),
    }

    def _make_ctx(**overrides):
        data = {**defaults, **overrides}
        # Keyed by car index like LeaderboardService._build_context() does.
        data["drivers"] = DriverComponent.race_drivers(data["drivers"])
        starting_positions = data.pop("starting_positions")
        starting_class_positions = data.pop("starting_class_positions")
        # Chosen like LeaderboardService._build_context() does.
        if data["multiclass"]:
            places = PositionComponent.places(
                data["class_positions"], starting_class_positions
            )
        else:
            places = PositionComponent.places(data["positions"], starting_positions)
        data.setdefault("places", places)
        # Built from the context arrays like
        # LeaderboardService._build_context() does.
        data.setdefault(
            "car_track_data",
            LeaderboardService._build_car_track_data(
                drivers=data["drivers"],
                lap_dist_pct=data["lap_dist_pct"],
                est_times=data["est_times"],
            ),
        )
        return LeaderboardContext(**data)

    return _make_ctx


@pytest.fixture
def mock_values(irsdk_mock_factory):
    """
    Return dictionary containing the data
    required for testing the LeaderboardService.
    """

    def _factory(is_multiclass: bool = False) -> dict:
        drivers = [
            {
                "CarIdx": 0,
                "CarIsPaceCar": 0,
                "UserID": 101,
                "UserName": "Driver1",
                "IRating": 2000,
                "LicString": "A 4.99",
                "CarNumber": "12",
                "CarClassColor": 16711680,
                "CarClassID": 1,
                "CarClassEstLapTime": 80.0,
            },
            {
                "CarIdx": 1,
                "CarIsPaceCar": 0,
                "UserID": 102,
                "UserName": "Driver2",
                "IRating": 1800,
                "LicString": "B 3.12",
                "CarNumber": "8",
                "CarClassColor": 16711680,
                "CarClassID": 1,
                "CarClassEstLapTime": 80.0,
            },
            {
                "CarIdx": 2,
                "CarIsPaceCar": 0,
                "UserID": 103,
                "UserName": "Driver3",
                "IRating": 1700,
                "LicString": "C 2.50",
                "CarNumber": "99",
                "CarClassColor": 16711680,
                "CarClassID": 1,
                "CarClassEstLapTime": 80.0,
            },
        ]

        values = {
            "CarIdxPosition": [1, 2, 3],
            "CarIdxClassPosition": [0, 1, 2],
            "CarIdxLap": [5, 5, 4],
            "CarIdxLastLapTime": [80.0, 81.5, 82.2],
            "CarIdxBestLapTime": [11.1, 22.2, 0.0],
            "CarIdxLapDistPct": [0.6, 0.3, 0.9],
            "CarIdxEstTime": [48.0, 24.0, 72.0],
            "CarIdxOnPitRoad": [False, False, False],
            "PlayerCarIdx": 0,
            "RadioTransmitCarIdx": -1,
            "SessionTime": 100.0,
            "SessionTimeTotal": 100.0,
            "SessionNum": 1,
            "WeekendInfo": {"SessionID": 1, "TrackID": 123},
            "QualifyResultsInfo": {
                "Results": [
                    {"CarIdx": 0, "Position": 1, "ClassPosition": 1},
                    {"CarIdx": 1, "Position": 2, "ClassPosition": 2},
                    {"CarIdx": 2, "Position": 0, "ClassPosition": 0},
                ],
            },
            "DriverInfo": {
                "Drivers": drivers,
            },
            "SessionInfo": {
                "CurrentSessionNum": 1,
                "Sessions": [
                    {
                        "SessionType": "Lone Qualify",
                        "SessionLaps": 2,
                        "SessionTime": "20 sec",
                        "ResultsFastestLap": [
                            {"CarIdx": 0, "FastestTime": 88.8},
                            {"CarIdx": 1, "FastestTime": 89.1},
                        ],
                        "ResultsPositions": [
                            {"CarIdx": 0, "Position": 1},
                            {"CarIdx": 1, "Position": 2},
                        ],
                    },
                    {
                        "SessionType": "Race",
                        "SessionLaps": 10,
                        "SessionTime": "100 sec",
                        "ResultsFastestLap": [
                            {"CarIdx": 0, "FastestTime": 79.8},
                            {"CarIdx": 1, "FastestTime": 81.0},
                            {"CarIdx": 2, "FastestTime": 99.1},
                        ],
                        "ResultsPositions": [
                            {"CarIdx": 0, "Position": 1},
                            {"CarIdx": 2, "Position": 3},
                        ],
                    },
                ],
            },
        }

        if is_multiclass:
            drivers[1]["CarClassID"] = 2

            values["QualifyResultsInfo"]["Results"] = [
                {"CarIdx": 0, "Position": 1, "ClassPosition": 1},
                {"CarIdx": 1, "Position": 2, "ClassPosition": 1},
                {"CarIdx": 2, "Position": 0, "ClassPosition": 0},
            ]

        return irsdk_mock_factory(values)

    return _factory
