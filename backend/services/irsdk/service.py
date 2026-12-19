import irsdk
from typing import Any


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

    def get_car_location(self) -> str:
        """Return 'track' if player is on track, 'garage' otherwise."""
        is_on_track: bool = self.get_value("IsOnTrack")
        return "track" if is_on_track else "garage"
