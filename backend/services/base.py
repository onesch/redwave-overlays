from abc import ABC, abstractmethod
from typing import Any

from backend.services.irsdk.state import IRSDKState
from backend.components.player import PlayerComponent


class BaseService(ABC):
    """
    Base service implementing the snapshot lifecycle.

    Template method pattern:
        - return an empty snapshot while iRacing is not connected
        - read the state of iRacing once (IRSDKService.read_state)
        - build context from the state
        - build snapshot from the context
        - add the parts every overlay has: the status and where the player
          is, the overlays are shown by it

    A service must implement _build_context and _build_snapshot, otherwise
    it cannot be created.
    """
    def __init__(self, irsdk_service):
        self.irsdk = irsdk_service

    def get_snapshot(self) -> dict[str, Any]:
        """
        Public entry point for retrieving service data.
        """
        if not self.irsdk.connect():
            return self._empty_snapshot()

        state = self.irsdk.read_state()
        snapshot = self._build_snapshot(self._build_context(state))

        return {
            "status": "ok",
            **snapshot,
            "location": PlayerComponent.location(state.is_on_track),
        }

    @abstractmethod
    def _build_context(self, state: IRSDKState) -> Any:
        """
        Calculate the data of the overlay from the state of iRacing.
        """

    @abstractmethod
    def _build_snapshot(self, ctx: Any) -> dict[str, Any]:
        """
        Build the data of the overlay from the context, without the parts
        every overlay has (see get_snapshot).
        """

    def _empty_snapshot(self) -> dict:
        """
        Return a default snapshot while iRacing is not connected.

        The frontend hides the overlay on a waiting snapshot without a
        location (BaseUpdater), so no feature data is sent with it.
        """
        return {"status": "waiting"}
