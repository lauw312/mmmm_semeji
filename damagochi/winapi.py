from __future__ import annotations

import ctypes

from .constants import SPI_GETWORKAREA, WINDOW_WIDTH
from .models import RECT, Surface, WorkArea


def get_window_surfaces(screen_width: int, screen_height: int) -> list[Surface]:
    user32 = ctypes.windll.user32
    surfaces: list[Surface] = []
    enum_windows_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True

        title_length = user32.GetWindowTextLengthW(hwnd)
        if title_length <= 0:
            return True

        buffer = ctypes.create_unicode_buffer(title_length + 1)
        user32.GetWindowTextW(hwnd, buffer, title_length + 1)
        title = buffer.value.strip()
        if not title or title in {"Damagochi", "Damagochi Settings"}:
            return True

        rect = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True

        width = rect.right - rect.left
        height = rect.bottom - rect.top
        if width < 160 or height < 100:
            return True
        if rect.bottom <= 0 or rect.top >= screen_height:
            return True
        if rect.right <= 0 or rect.left >= screen_width:
            return True

        left = max(0, rect.left)
        right = min(screen_width, rect.right)
        top = max(0, rect.top)
        if right - left >= WINDOW_WIDTH:
            surfaces.append(Surface(left=left, right=right, top=top, title=title))
        return True

    user32.EnumWindows(enum_windows_proc(callback), 0)
    return surfaces


def get_work_area(screen_width: int, screen_height: int) -> WorkArea:
    rect = RECT()
    try:
        if ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
            return WorkArea(rect.left, rect.top, rect.right, rect.bottom)
    except (AttributeError, OSError):
        pass
    return WorkArea(0, 0, screen_width, screen_height)
