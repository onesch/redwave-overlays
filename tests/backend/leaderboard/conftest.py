import pytest
from typing import Callable

from backend.components.car import CarComponent
from backend.components.session import SessionContext
from backend.components.neighbors import NeighborContext
from backend.services.leaderboard.context import LeaderboardContext
from backend.services.leaderboard.service import LeaderboardService
from car_factory import make_driver


@pytest.fixture
def mock_service(mock_values: Callable) -> LeaderboardService:
    """
    Returns the LeaderboardService initialized with mock values.
    """

    return LeaderboardService(mock_values())


@pytest.fixture
def mock_ctx(mock_values: Callable) -> LeaderboardContext:
    """
    Returns the LeaderboardContext with mocked data from mock_values fixture.
    """

    values = mock_values()

    # A snapshot of the mocked session (the race of SessionInfo): overall
    # places, no iRating changes, laps, time gaps or pit stops.
    defaults = {
        "cars": CarComponent.race_cars(
            drivers=values.get_value("DriverInfo")["Drivers"],
            lap_dist_pct=values.get_value("CarIdxLapDistPct"),
            est_times=values.get_value("CarIdxEstTime"),
            is_pitroad=values.get_value("CarIdxOnPitRoad"),
        ),
        "multiclass": False,
        "player_idx": values.get_value("PlayerCarIdx"),
        "last_lap_times": values.get_value("CarIdxLastLapTime"),
        "best_lap_times": values.get_value("CarIdxBestLapTime"),
        "laps_started": values.get_value("CarIdxLap"),
        "radio_transmit_car_idx": values.get_value("RadioTransmitCarIdx"),
        "places": values.get_value("CarIdxPosition"),
        "session_fastest_lap": 11.1,
        "class_fastest_laps": {1: 11.1, 2: 22.2},
        "irating_deltas": {},
        "sof": 0,
        "lap_deltas": {},
        # The player (car 0) is at 0.6: car 2 is ahead at 0.9, car 1 behind
        # at 0.3.
        "neighbors_ahead": [NeighborContext(idx=2, gap_pct=0.3, gap_sec=24.0)],
        "neighbors_behind": [
            NeighborContext(idx=1, gap_pct=-0.3, gap_sec=-24.0)
        ],
        "pit_labels": {},
        "session": SessionContext(
            session_id=1, session_num=1, session_time=100.0
        ),
        "current_session": values.get_value("SessionInfo")["Sessions"][1],
        "session_time_total": values.get_value("SessionTimeTotal"),
    }

    def _make_ctx(**overrides):
        return LeaderboardContext(**{**defaults, **overrides})

    return _make_ctx


@pytest.fixture
def mock_values(irsdk_mock_factory):
    """
    Return dictionary containing the data
    required for testing the LeaderboardService.
    """

    def _factory(is_multiclass: bool = False) -> dict:
        drivers = [
            make_driver(
                0,
                UserName="Driver1",
                IRating=2000,
                LicString="A 4.99",
                CarNumber="12",
                CarClassEstLapTime=80.0,
            ),
            make_driver(
                1,
                UserName="Driver2",
                IRating=1800,
                LicString="B 3.12",
                CarNumber="8",
                CarClassEstLapTime=80.0,
            ),
            make_driver(
                2,
                UserName="Driver3",
                IRating=1700,
                LicString="C 2.50",
                CarNumber="99",
                CarClassEstLapTime=80.0,
            ),
        ]

        values = {
            "CarIdxPosition": [1, 2, 3],
            "CarIdxClassPosition": [0, 1, 2],
            "CarIdxLap": [5, 5, 4],
            "CarIdxLastLapTime": [80.0, 81.5, 82.2],
            "CarIdxBestLapTime": [11.1, 22.2, -1],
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
