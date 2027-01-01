import pytest

from backend.components.camera import CameraComponent


@pytest.mark.parametrize(
    "cam_camera_state,expected",
    [
        (83, False),    # session screen, the interface is shown
        (91, True),     # the same screen with the ui_hidden bit
    ],
)
def test_is_ui_hidden(cam_camera_state, expected):
    is_ui_hidden = CameraComponent.is_ui_hidden(cam_camera_state)

    assert is_ui_hidden is expected
