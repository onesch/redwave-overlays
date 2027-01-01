import time
from threading import Lock
import irsdk

from backend.services.irsdk.game_window import is_game_minimized
from backend.services.irsdk.state import IRSDKState

# Seconds without new data after which the game counts as closed. A running
# game sends new data 60 times a second.
DATA_TIMEOUT_S = 2.0


class IRSDKService():
    """Low level service to interact with iRacing SDK."""

    def __init__(self) -> None:
        self.ir = irsdk.IRSDK()
        self.started = False
        self._lock = Lock()
        # The last SessionTick and when it was seen.
        self._last_tick: int | None = None
        self._last_tick_at = 0.0

    def connect(self) -> bool:
        """
        Connect to iRacing and tell whether the connection is up.

        Returns:
            bool True while iRacing is connected.
        """
        if not self.started:
            self.ir.startup()
            self.started = True
        elif not self.is_connected() or self._is_data_stale():
            self.ir.shutdown()
            self.ir.startup()

        return self.is_connected()

    def is_connected(self) -> bool:
        """
        Check if IRSDK is connected.

        Returns:
            bool True while iRacing is connected and its data can be read.
        """
        return self.ir.is_initialized and self.ir.is_connected

    def _is_data_stale(self) -> bool:
        """
        Check if the data of iRacing is stale.

        Returns:
            bool True when the connection has to be opened again.
        """
        now = time.monotonic()
        tick = self.ir["SessionTick"]
        if tick != self._last_tick:
            self._last_tick = tick
            self._last_tick_at = now

        if now - self._last_tick_at > DATA_TIMEOUT_S:
            return True
        return self.ir.session_info_update < self.ir.last_session_info_update

    def read_state(self) -> IRSDKState | None:
        """
        Read everything the overlays service use from iRacing.

        Returns:
            IRSDKState The values as iRacing sends them, None while iRacing
            is not connected.
        """
        with self._lock:
            if not self.connect():
                return None

            return IRSDKState(
                driver_info=self.ir["DriverInfo"],
                weekend_info=self.ir["WeekendInfo"],
                session_info=self.ir["SessionInfo"],
                qualify_results_info=self.ir["QualifyResultsInfo"],
                session_num=self.ir["SessionNum"],
                session_state=self.ir["SessionState"],
                session_time=self.ir["SessionTime"],
                session_time_total=self.ir["SessionTimeTotal"],
                session_time_remain=self.ir["SessionTimeRemain"],
                player_car_idx=self.ir["PlayerCarIdx"],
                is_on_track=self.ir["IsOnTrack"],
                is_garage_visible=self.ir["IsGarageVisible"],
                car_idx_lap_dist_pct=self.ir["CarIdxLapDistPct"],
                car_idx_est_time=self.ir["CarIdxEstTime"],
                car_idx_on_pit_road=self.ir["CarIdxOnPitRoad"],
                car_idx_lap=self.ir["CarIdxLap"],
                car_idx_position=self.ir["CarIdxPosition"],
                car_idx_class_position=self.ir["CarIdxClassPosition"],
                car_idx_last_lap_time=self.ir["CarIdxLastLapTime"],
                car_idx_best_lap_time=self.ir["CarIdxBestLapTime"],
                radio_transmit_car_idx=self.ir["RadioTransmitCarIdx"],
                car_dist_ahead=self.ir["CarDistAhead"],
                car_dist_behind=self.ir["CarDistBehind"],
                car_left_right=self.ir["CarLeftRight"],
                throttle=self.ir["Throttle"],
                brake=self.ir["Brake"],
                is_brake_abs_active=self.ir["BrakeABSactive"],
                gear=self.ir["Gear"],
                speed=self.ir["Speed"],
                cam_camera_state=self.ir["CamCameraState"],
                is_game_minimized=is_game_minimized(),
            )
