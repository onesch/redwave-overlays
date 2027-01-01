from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class IRSDKState:
    """
    Everything the overlays read from iRacing, read once per snapshot by
    IRSDKService.read_state.

    The values are raw, as iRacing sends them; the calculations over them
    are in the components.

    Attributes:
        driver_info (dict[str, Any]):
            DriverInfo. Drivers has the race cars and the pace cars
            (CarIsPaceCar 1, see CarComponent.race_cars). It can skip car
            indexes, and the player can be missing for a while when a
            session is loaded.
        weekend_info (dict[str, Any]):
            WeekendInfo: the event (SessionID, 0 in offline sessions), the
            track (TrackID, TrackLength such as "4.0 km").
        session_info (dict[str, Any]):
            SessionInfo: the sessions of the event (Sessions) and the current
            one (CurrentSessionNum, see SessionComponent.current_session).
        qualify_results_info (dict[str, Any] | None):
            QualifyResultsInfo: the qualifying places (Results), None when
            iRacing has no such section.
        session_num (int):
            SessionNum: index of the current session in SessionInfo.Sessions.
        session_state (int):
            SessionState: stage of the session, one of the irsdk.SessionState
            values. A race goes through get_in_car, warmup, parade_laps,
            racing (from the green flag), checkered and cool_down.
        session_time (float):
            SessionTime: seconds since the session started.
        session_time_total (float):
            SessionTimeTotal: length of the session in seconds.
        session_time_remain (float):
            SessionTimeRemain: seconds left in the session, -1 when unknown.
            In a race it counts from the green flag, also under a caution,
            and stays 0 when the race goes on after its time is over. Before
            and after the racing state it is another countdown or -1
            (see SessionComponent.elapsed_time).
        player_car_idx (int):
            PlayerCarIdx: car index of the player.
        is_on_track (bool):
            IsOnTrack: the player is in the car and its physics run, also in
            the pit stall (see PlayerComponent.location).
        is_garage_visible (bool):
            IsGarageVisible: the garage screen with the car setup is open.
        car_idx_lap_dist_pct (list[float]):
            CarIdxLapDistPct: lap distance from 0 to 1, -1 for a car that is
            not in the session world.
        car_idx_est_time (list[float]):
            CarIdxEstTime: estimated time from the S/F line in seconds at the
            pace of the car model, 0 exactly on the S/F line.
        car_idx_on_pit_road (list[bool]):
            CarIdxOnPitRoad: whether the car is on the pit road.
        car_idx_lap (list[int]):
            CarIdxLap: laps started, -1 for a car that is not in the session
            world (see LapRelationComponent.normalize_laps).
        car_idx_position (list[int]):
            CarIdxPosition: overall place, 0 for a car not classified yet
            (see PositionComponent.places).
        car_idx_class_position (list[int]):
            CarIdxClassPosition: place in the car class, 0 for a car not
            classified yet.
        car_idx_last_lap_time (list[float]):
            CarIdxLastLapTime: last lap in seconds, -1 when unknown, never 0
            (see LapTimeComponent).
        car_idx_best_lap_time (list[float]):
            CarIdxBestLapTime: best lap in seconds, -1 when unknown, never 0.
        radio_transmit_car_idx (int):
            RadioTransmitCarIdx: car index of the driver talking on the
            radio, -1 when nobody is talking.
        car_dist_ahead (float):
            CarDistAhead: distance to the car ahead in meters, a very large
            value (500000) without a car ahead.
        car_dist_behind (float):
            CarDistBehind: distance to the car behind in meters, a very large
            value (500000) without a car behind.
        car_left_right (int):
            CarLeftRight: sides of the player with cars, one of the
            irsdk.CarLeftRight values.
        throttle (float):
            Throttle: throttle pedal from 0 to 1.
        brake (float):
            Brake: brake pedal from 0 to 1.
        is_brake_abs_active (bool):
            BrakeABSactive: whether the ABS is working now.
        gear (int):
            Gear: -1 reverse, 0 neutral, 1 and up the gears.
        speed (float):
            Speed: speed of the player's car in m/s.
        cam_camera_state (int):
            CamCameraState: state of the camera system, a sum of the
            irsdk.CameraState bits (see CameraComponent.is_ui_hidden).
        is_game_minimized (bool):
            Whether the window of iRacing is minimized, read from Windows
            (see is_game_minimized in game_window.py).
    """

    # Session info
    driver_info: dict[str, Any]
    weekend_info: dict[str, Any]
    session_info: dict[str, Any]
    qualify_results_info: dict[str, Any] | None

    # Session
    session_num: int
    session_state: int
    session_time: float
    session_time_total: float
    session_time_remain: float

    # Player
    player_car_idx: int
    is_on_track: bool
    is_garage_visible: bool

    # Cars, by car index
    # The CarIdx* arrays are indexed by the car index (CarIdx).
    car_idx_lap_dist_pct: list[float]
    car_idx_est_time: list[float]
    car_idx_on_pit_road: list[bool]
    car_idx_lap: list[int]
    car_idx_position: list[int]
    car_idx_class_position: list[int]
    car_idx_last_lap_time: list[float]
    car_idx_best_lap_time: list[float]
    radio_transmit_car_idx: int

    # Cars around the player
    car_dist_ahead: float
    car_dist_behind: float
    car_left_right: int

    # Player's car
    throttle: float
    brake: float
    is_brake_abs_active: bool
    gear: int
    speed: float

    # Camera
    cam_camera_state: int

    # Game window
    is_game_minimized: bool
