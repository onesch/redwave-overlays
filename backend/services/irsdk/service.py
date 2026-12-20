import irsdk
from typing import Any

from backend.services.irsdk.state import IRSDKState


class IRSDKService():
    """Low level service to interact with iRacing SDK."""

    def __init__(self) -> None:
        self.ir = irsdk.IRSDK()
        self.started = False

    def connect(self) -> bool:
        """
        Connect to iRacing and tell whether the connection is up.

        Returns:
            bool True while iRacing is connected.
        """
        if not self.started:
            self.ir.startup()
            self.started = True
        elif not self.is_connected():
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

    def read_state(self) -> IRSDKState:
        """
        Read everything the overlays service use from iRacing.

        Called once per snapshot while iRacing is connected (see
        BaseService.get_snapshot), so a snapshot is built from one reading.

        Returns:
            IRSDKState The values as iRacing sends them.
        """
        return IRSDKState(
            driver_info=self.ir["DriverInfo"],
            weekend_info=self.ir["WeekendInfo"],
            session_info=self.ir["SessionInfo"],
            qualify_results_info=self.ir["QualifyResultsInfo"],
            session_num=self.ir["SessionNum"],
            session_time=self.ir["SessionTime"],
            session_time_total=self.ir["SessionTimeTotal"],
            player_car_idx=self.ir["PlayerCarIdx"],
            is_on_track=self.ir["IsOnTrack"],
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
            brake_abs_active=self.ir["BrakeABSactive"],
            gear=self.ir["Gear"],
            speed=self.ir["Speed"],
        )

    def get_value(self, field: str) -> Any | None:
        """
        Get any IRSDK field value.

        Args:
            field str The telemetry variable or the session info section,
                such as "Speed" or "DriverInfo".

        Returns:
            Any | None The value as iRacing sends it, None while iRacing is
                not connected or when it has no such field.
        """
        if not self.is_connected():
            return None
        try:
            return self.ir[field]
        except KeyError:
            return None
