import pytest
from typing import Callable

from backend.components.car import CarComponent
from backend.components.neighbors import NeighborContext
from backend.components.session import SessionComponent
from backend.services.irsdk.state import IRSDKState
from backend.services.leaderboard.context import LeaderboardContext
from backend.services.leaderboard.service import LeaderboardService
from car_factory import make_driver
from state_factory import make_irsdk, make_state


def make_drivers(car_1_class_id: int = 1) -> list[dict]:
    """
    The three drivers of the mocked session; car 1 is in another class in
    a multiclass session.
    """
    return [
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
            CarClassID=car_1_class_id,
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


@pytest.fixture
def mock_state() -> Callable[..., IRSDKState]:
    """
    Returns a factory of the IRSDKState of the mocked session: the official
    race of 10 laps, 100 s in and 60 s after the green flag, three cars; the
    player is car 0. The overrides are named like the IRSDKState fields.
    """

    def _make_state(**overrides) -> IRSDKState:
        values = {
            "driver_info": {"Drivers": make_drivers()},
            "weekend_info": {"SessionID": 1, "Official": 1, "TrackID": 123},
            "session_info": {
                "CurrentSessionNum": 1,
                "Sessions": [
                    {"SessionType": "Lone Qualify", "SessionLaps": 2},
                    {
                        "SessionType": "Race",
                        "SessionLaps": 10,
                        "SessionTime": "100.0000 sec",
                    },
                ],
            },
            "qualify_results_info": {
                "Results": [
                    {"CarIdx": 0, "Position": 1, "ClassPosition": 1},
                    {"CarIdx": 1, "Position": 2, "ClassPosition": 2},
                    {"CarIdx": 2, "Position": 0, "ClassPosition": 0},
                ],
            },
            "session_num": 1,
            "session_time": 100.0,
            "session_time_total": 100.0,
            "session_time_remain": 40.0,
            "player_car_idx": 0,
            "car_idx_lap_dist_pct": [0.6, 0.3, 0.9],
            "car_idx_est_time": [48.0, 24.0, 72.0],
            "car_idx_on_pit_road": [False, False, False],
            "car_idx_lap": [5, 5, 4],
            "car_idx_position": [1, 2, 3],
            "car_idx_class_position": [0, 1, 2],
            "car_idx_last_lap_time": [80.0, 81.5, 82.2],
            "car_idx_best_lap_time": [11.1, 22.2, -1],
            "radio_transmit_car_idx": -1,
            **overrides,
        }
        return make_state(**values)

    return _make_state


@pytest.fixture
def mock_multiclass_state(mock_state) -> IRSDKState:
    """
    Returns the IRSDKState of the mocked session with car 1 in class 2.
    """
    return mock_state(
        driver_info={"Drivers": make_drivers(car_1_class_id=2)},
        qualify_results_info={
            "Results": [
                {"CarIdx": 0, "Position": 1, "ClassPosition": 1},
                {"CarIdx": 1, "Position": 2, "ClassPosition": 1},
                {"CarIdx": 2, "Position": 0, "ClassPosition": 0},
            ],
        },
    )


@pytest.fixture
def mock_service(mock_state) -> LeaderboardService:
    """
    Returns the LeaderboardService connected to the mocked session.
    """
    return LeaderboardService(make_irsdk(mock_state()))


@pytest.fixture
def mock_ctx(mock_state) -> Callable[..., LeaderboardContext]:
    """
    Returns a factory of the LeaderboardContext of the mocked session.
    """
    state = mock_state()

    # A snapshot of the mocked session (the race of SessionInfo): overall
    # places, no iRating changes, laps, time gaps or pit stops.
    defaults = {
        "cars": CarComponent.race_cars(
            drivers=state.driver_info["Drivers"],
            lap_dist_pcts=state.car_idx_lap_dist_pct,
            est_times=state.car_idx_est_time,
            on_pit_road=state.car_idx_on_pit_road,
        ),
        "multiclass": False,
        "player_car_idx": state.player_car_idx,
        "last_lap_times": state.car_idx_last_lap_time,
        "best_lap_times": state.car_idx_best_lap_time,
        "laps_started": state.car_idx_lap,
        "radio_transmit_car_idx": state.radio_transmit_car_idx,
        "places": state.car_idx_position,
        "session_fastest_lap": 11.1,
        "class_fastest_laps": {1: 11.1, 2: 22.2},
        "irating_deltas": {},
        "sof": 0,
        "lap_deltas": {},
        # The player (car 0) is at 0.6: car 2 is ahead at 0.9, car 1 behind
        # at 0.3.
        "neighbors_ahead": [NeighborContext(idx=2, gap_pct=0.3, gap_seconds=24.0)],
        "neighbors_behind": [
            NeighborContext(idx=1, gap_pct=-0.3, gap_seconds=-24.0)
        ],
        "pit_labels": {},
        "elapsed_time": 100.0,
        "session": SessionComponent.session(state),
    }

    def _make_ctx(**overrides):
        return LeaderboardContext(**{**defaults, **overrides})

    return _make_ctx
