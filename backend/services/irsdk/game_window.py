import ctypes
from ctypes import wintypes

# Class and title of the window of the iRacing simulator.
WINDOW_CLASS = "SimWinClass"
WINDOW_TITLE = "iRacing.com Simulator"

_user32 = ctypes.WinDLL("user32")
_user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowW.restype = wintypes.HWND
_user32.IsIconic.argtypes = [wintypes.HWND]
_user32.IsIconic.restype = wintypes.BOOL


def is_game_minimized() -> bool:
    """
    Return True if the window of iRacing is minimized.

    Without a window of iRacing the result is False.
    """
    window = _user32.FindWindowW(WINDOW_CLASS, WINDOW_TITLE)
    return bool(_user32.IsIconic(window))
