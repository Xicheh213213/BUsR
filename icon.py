import os
import sys
import ctypes

_base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
ICON_PATH = os.path.join(_base, "favicon.ico")


def apply_icon(window):
    """Устанавливает иконку заголовка и планирует установку иконки панели задач."""
    if not os.path.exists(ICON_PATH):
        return
    window.iconbitmap(ICON_PATH)
    window.after(50, lambda: _set_taskbar_icon(window))


def _set_taskbar_icon(window):
    """Устанавливает иконку панели задач через Win32 WM_SETICON."""
    try:
        LR_LOADFROMFILE = 0x10
        WM_SETICON      = 0x0080
        ICON_SMALL      = 0
        ICON_BIG        = 1
        SM_CXICON       = 11
        SM_CYICON       = 12
        SM_CXSMICON     = 49
        SM_CYSMICON     = 50

        user32  = ctypes.windll.user32
        large_w = user32.GetSystemMetrics(SM_CXICON)
        large_h = user32.GetSystemMetrics(SM_CYICON)
        small_w = user32.GetSystemMetrics(SM_CXSMICON)
        small_h = user32.GetSystemMetrics(SM_CYSMICON)

        big_icon   = user32.LoadImageW(None, ICON_PATH, 1, large_w, large_h, LR_LOADFROMFILE)
        small_icon = user32.LoadImageW(None, ICON_PATH, 1, small_w, small_h, LR_LOADFROMFILE)

        hwnd = user32.GetParent(window.winfo_id()) or window.winfo_id()
        user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG,   big_icon)
        user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, small_icon)
    except Exception:
        pass
