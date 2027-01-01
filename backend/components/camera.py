from irsdk import CameraState


class CameraComponent:
    """
    The camera system of iRacing: whether the interface of the game is
    hidden.

    Takes the bits iRacing sends in CamCameraState.
    """

    @staticmethod
    def is_ui_hidden(cam_camera_state: int) -> bool:
        """Return True if the interface of iRacing is hidden."""
        return bool(cam_camera_state & CameraState.ui_hidden)
