from typing import Any

from backend.components.session import SessionComponent, SessionContext
from backend.services.base import BaseService
from backend.services.irsdk.state import IRSDKState
from backend.services.telemetry.context import TelemetryContext

# Pedal values above these thresholds count as braking / throttle application.
BRAKE_THRESHOLD = 0.05
THROTTLE_THRESHOLD = 0.05


class TelemetryService(BaseService):
    """Business logic service working with telemetry data."""

    def __init__(self, irsdk_service):
        self.session = SessionComponent()
        super().__init__(irsdk_service)
        self._reset_speed_metrics()

    def _build_context(self, state: IRSDKState | None = None) -> TelemetryContext:
        """
        Returns TelemetryContext with up-to-date telemetry data.
        Overridden method from BaseService.
        Still reads iRacing through self.irsdk, the state is not used yet.
        """
        weekend_info: dict[str, Any] = self.irsdk.get_value("WeekendInfo") or {}
        throttle: float = self.irsdk.get_value("Throttle")
        brake: float = self.irsdk.get_value("Brake")
        speed_ms: float = self.irsdk.get_value("Speed")
        gear: int = self.irsdk.get_value("Gear")
        is_brake_abs: bool = self.irsdk.get_value("BrakeABSactive")

        ctx = TelemetryContext(
            throttle=throttle,
            brake=brake,
            gear=gear,
            speed_ms=speed_ms,
            is_brake_abs=is_brake_abs,
        )

        # Top Speed and Exit Speed are kept for the session.
        if self.session.is_changed(
            SessionContext(
                session_id=weekend_info["SessionID"],
                session_num=self.irsdk.get_value("SessionNum"),
                session_time=self.irsdk.get_value("SessionTime"),
            )
        ):
            self._reset_speed_metrics()

        self._track_speed_metrics(ctx)

        return ctx

    def _build_snapshot(self, ctx: TelemetryContext) -> dict[str, Any]:
        """
        Generates the snapshot for the API.
        Overridden method from BaseService.
        """
        return {
            "throttle": ctx.throttle,
            "brake": ctx.brake,
            "gear": ctx.gear,
            "speed_ms": ctx.speed_ms,
            "top_speed_ms": self.top_speed_ms,
            "exit_speed_ms": self.exit_speed_ms,
            "is_brake_abs": ctx.is_brake_abs,
        }

    def _reset_speed_metrics(self):
        """Clear Top Speed and Exit Speed tracking state."""
        self.top_speed_ms: float | None = None
        self.exit_speed_ms: float | None = None
        self._peak_speed_ms = 0.0
        self._is_braking = False
        self._is_exit_pending = False

    def _track_speed_metrics(self, ctx: TelemetryContext):
        """
        Update Top Speed and Exit Speed from the latest sample.

        Top Speed is the peak speed reached since the last brake release,
        latched when braking starts.
        Exit Speed is the speed at the first throttle application
        after braking ends.
        """
        if ctx.brake > BRAKE_THRESHOLD:
            if not self._is_braking:
                self._is_braking = True
                self.top_speed_ms = self._peak_speed_ms
            return

        if self._is_braking:
            self._is_braking = False
            self._peak_speed_ms = ctx.speed_ms
            self._is_exit_pending = True

        self._peak_speed_ms = max(self._peak_speed_ms, ctx.speed_ms)

        if self._is_exit_pending and ctx.throttle > THROTTLE_THRESHOLD:
            self.exit_speed_ms = ctx.speed_ms
            self._is_exit_pending = False
