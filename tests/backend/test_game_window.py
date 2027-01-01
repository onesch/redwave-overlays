import ctypes

import pytest

from backend.services.irsdk import game_window
from backend.services.irsdk.game_window import is_game_minimized

WS_MINIMIZE = 0x20000000
WINDOW_TITLE = "RedWave test window"


@pytest.fixture
def open_window(monkeypatch):
    """
    Opens a real window that is found as the window of iRacing.
    """
    user32 = ctypes.WinDLL("user32")
    user32.CreateWindowExW.restype = ctypes.c_void_p
    user32.DestroyWindow.argtypes = [ctypes.c_void_p]
    monkeypatch.setattr(game_window, "WINDOW_CLASS", "Static")
    monkeypatch.setattr(game_window, "WINDOW_TITLE", WINDOW_TITLE)
    windows = []

    def _open(style):
        window = user32.CreateWindowExW(
            0, "Static", WINDOW_TITLE, style,
            0, 0, 100, 100, None, None, None, None,
        )
        windows.append(window)

    yield _open

    for window in windows:
        user32.DestroyWindow(window)


def test_is_game_minimized_is_true_for_a_minimized_window(open_window):
    open_window(style=WS_MINIMIZE)

    result = is_game_minimized()

    assert result is True


def test_is_game_minimized_is_false_for_an_open_window(open_window):
    open_window(style=0)

    result = is_game_minimized()

    assert result is False


def test_is_game_minimized_is_false_without_a_window(monkeypatch):
    monkeypatch.setattr(game_window, "WINDOW_TITLE", WINDOW_TITLE)

    result = is_game_minimized()

    assert result is False
