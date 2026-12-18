"""Windows Win32 helper utilities for Rainy's dual-window desktop shell.

Handles:
- Native cursor position (DPI-independent drag tracking)
- Multi-monitor work area detection (excluding Windows Taskbar)
- Smart screen-edge clamping for PanelWindow and MascotWindow
- Taskbar / Alt-Tab hiding via WS_EX_TOOLWINDOW
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import threading
from typing import Callable

MONITOR_DEFAULTTONEAREST = 2
SPI_GETWORKAREA = 0x0030
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
LWA_COLORKEY = 0x00000001
LWA_ALPHA = 0x00000002
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040
HWND_TOPMOST = -1
MDT_EFFECTIVE_DPI = 0

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SW_SHOW = 5
WM_NULL = 0x0000
WM_QUIT = 0x0012
WM_HOTKEY = 0x0312
PM_NOREMOVE = 0x0000
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
VK_SPACE = 0x20

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
MF_CHECKED = 0x00000008
TPM_LEFTALIGN = 0x0000
TPM_TOPALIGN = 0x0000
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def get_cursor_pos() -> tuple[int, int]:
    """Return physical screen cursor coordinates (x, y)."""
    if os.name != "nt":
        return (0, 0)
    pt = POINT()
    if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
        return int(pt.x), int(pt.y)
    return (0, 0)


def get_primary_work_area() -> tuple[int, int, int, int]:
    """Return (left, top, right, bottom) of primary monitor work area."""
    if os.name != "nt":
        return (0, 0, 1920, 1040)
    rect = RECT()
    if ctypes.windll.user32.SystemParametersInfoW(
        SPI_GETWORKAREA, 0, ctypes.byref(rect), 0
    ):
        return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)
    w = int(ctypes.windll.user32.GetSystemMetrics(0))
    h = int(ctypes.windll.user32.GetSystemMetrics(1))
    return (0, 0, w or 1920, (h - 40) if h > 40 else 1040)


def get_monitor_work_area(x: int, y: int) -> tuple[int, int, int, int]:
    """Return (left, top, right, bottom) work area of monitor nearest (x, y)."""
    if os.name != "nt":
        return (0, 0, 1920, 1040)
    try:
        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.argtypes = [POINT, wintypes.DWORD]
        user32.MonitorFromPoint.restype = wintypes.HMONITOR
        hmon = user32.MonitorFromPoint(POINT(int(x), int(y)), MONITOR_DEFAULTTONEAREST)
        if not hmon:
            return get_primary_work_area()

        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcWork
            return int(r.left), int(r.top), int(r.right), int(r.bottom)
    except Exception:
        pass
    return get_primary_work_area()


def get_dpi_scale_for_point(x: int, y: int) -> float:
    """Return DPI scale factor (e.g. 1.0, 1.25, 1.5) for monitor containing (x, y)."""
    if os.name != "nt":
        return 1.0
    try:
        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.argtypes = [POINT, wintypes.DWORD]
        user32.MonitorFromPoint.restype = wintypes.HMONITOR
        hmon = user32.MonitorFromPoint(POINT(int(x), int(y)), MONITOR_DEFAULTTONEAREST)
        if hmon:
            dpi_x = wintypes.UINT()
            dpi_y = wintypes.UINT()
            res = ctypes.windll.shcore.GetDpiForMonitor(
                hmon, MDT_EFFECTIVE_DPI, ctypes.byref(dpi_x), ctypes.byref(dpi_y)
            )
            if res == 0 and dpi_x.value > 0:
                return float(dpi_x.value) / 96.0
    except Exception:
        pass
    return 1.0


def default_mascot_position(
    mascot_w: int,
    mascot_h: int,
    margin_x: int = 28,
    margin_y: int = 28,
) -> tuple[int, int]:
    """Place Rainy neatly at bottom-right of primary work area."""
    wl, wt, wr, wb = get_primary_work_area()
    x = max(wl + 8, wr - mascot_w - margin_x)
    y = max(wt + 8, wb - mascot_h - margin_y)
    return int(x), int(y)


def clamp_mascot_position(
    x: int,
    y: int,
    mascot_w: int,
    mascot_h: int,
    margin: int = 4,
) -> tuple[int, int]:
    """Keep MascotWindow visible inside its active monitor work area."""
    cx = int(x) + mascot_w // 2
    cy = int(y) + mascot_h // 2
    wl, wt, wr, wb = get_monitor_work_area(cx, cy)

    min_x = wl + margin
    max_x = max(min_x, wr - mascot_w - margin)
    min_y = wt + margin
    max_y = max(min_y, wb - mascot_h - margin)

    clamped_x = max(min_x, min(max_x, int(x)))
    clamped_y = max(min_y, min(max_y, int(y)))
    return clamped_x, clamped_y


def resolve_mascot_drop_position(
    x: int,
    y: int,
    mascot_w: int,
    mascot_h: int,
    *,
    snap_margin: int = 20,
    margin: int = 4,
) -> tuple[int, int, str]:
    """Resolve final (x, y, dock_edge) after dragging Rainy.

    If dropped near or beyond the left/right edge of the active monitor's work area,
    snap flush to that edge and return dock_edge='left' or 'right'.
    Otherwise clamp cleanly inside the work area with dock_edge=''.
    """
    cx = int(x) + mascot_w // 2
    cy = int(y) + mascot_h // 2
    wl, wt, wr, wb = get_monitor_work_area(cx, cy)

    min_y = wt + margin
    max_y = max(min_y, wb - mascot_h - margin)
    clamped_y = max(min_y, min(max_y, int(y)))

    if int(x) <= wl + snap_margin:
        return int(wl), clamped_y, "left"
    if int(x) + mascot_w >= wr - snap_margin:
        return int(max(wl, wr - mascot_w)), clamped_y, "right"

    min_x = wl + margin
    max_x = max(min_x, wr - mascot_w - margin)
    clamped_x = max(min_x, min(max_x, int(x)))
    return clamped_x, clamped_y, ""


def position_for_dock_edge(
    x: int,
    y: int,
    mascot_w: int,
    mascot_h: int,
    edge: str,
    margin: int = 4,
) -> tuple[int, int, str]:
    """Compute physical (x, y, normalized_edge) for docking or undocking Rainy."""
    clean_edge = (edge or "").strip().lower()
    cx = int(x) + mascot_w // 2
    cy = int(y) + mascot_h // 2
    wl, wt, wr, wb = get_monitor_work_area(cx, cy)

    min_y = wt + margin
    max_y = max(min_y, wb - mascot_h - margin)
    clamped_y = max(min_y, min(max_y, int(y)))

    if clean_edge == "left":
        return int(wl), clamped_y, "left"
    if clean_edge == "right":
        return int(max(wl, wr - mascot_w)), clamped_y, "right"

    # Undocking: nudge comfortably away from screen edges if currently flush
    min_x = wl + 24
    max_x = max(min_x, wr - mascot_w - 24)
    clamped_x = max(min_x, min(max_x, int(x)))
    return clamped_x, clamped_y, ""


def set_mascot_peek_region(
    hwnd: int,
    win_w: int,
    win_h: int,
    edge: str,
    scale: float = 1.0,
) -> None:
    """Trim MascotWindow hit-test & paint region to only the slim peeking edge strip.

    Leaves the rest of the 130x130 window 100% click-through so apps/scrollbars
    behind Rainy remain completely accessible while Rainy hides at the screen edge.
    """
    if os.name != "nt" or not hwnd or win_w <= 0 or win_h <= 0:
        return
    clean_edge = (edge or "").strip().lower()
    if clean_edge not in ("left", "right"):
        clear_window_region(hwnd)
        return
    try:
        strip_w = max(28, int(round(42 * scale)))
        top_y = max(0, int(round(26 * scale)))
        bot_y = min(win_h, int(round(114 * scale)))
        if bot_y <= top_y + 20:
            top_y, bot_y = 0, win_h

        gdi32 = ctypes.windll.gdi32
        user32 = ctypes.windll.user32
        gdi32.CreateRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        gdi32.CreateRectRgn.restype = wintypes.HRGN
        gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi32.DeleteObject.restype = wintypes.BOOL
        user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
        user32.SetWindowRgn.restype = ctypes.c_int

        if clean_edge == "right":
            rgn = gdi32.CreateRectRgn(
                max(0, win_w - strip_w), top_y, win_w, bot_y
            )
        else:
            rgn = gdi32.CreateRectRgn(
                0, top_y, min(win_w, strip_w), bot_y
            )

        if rgn:
            # Windows owns the HRGN once SetWindowRgn succeeds
            if not user32.SetWindowRgn(wintypes.HWND(hwnd), rgn, True):
                gdi32.DeleteObject(rgn)
    except Exception:
        pass


def clear_window_region(hwnd: int) -> None:
    """Restore full window region (undo peek strip clipping)."""
    if os.name != "nt" or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
        user32.SetWindowRgn.restype = ctypes.c_int
        user32.SetWindowRgn(wintypes.HWND(hwnd), None, True)
    except Exception:
        pass


def show_native_popup_menu(
    hwnd: int,
    items: list[dict],
    x: int | None = None,
    y: int | None = None,
) -> str | None:
    """Display a native Windows popup menu at (x, y) and return chosen item 'id' or None.

    Must be invoked on the UI thread owning `hwnd`.
    Item dicts:
      - {"separator": True}
      - {"id": str, "label": str, "checked": bool (optional)}
    """
    if os.name != "nt" or not hwnd:
        return None
    user32 = ctypes.windll.user32
    user32.CreatePopupMenu.restype = wintypes.HMENU
    user32.AppendMenuW.argtypes = [
        wintypes.HMENU,
        wintypes.UINT,
        ctypes.c_size_t,
        wintypes.LPCWSTR,
    ]
    user32.AppendMenuW.restype = wintypes.BOOL
    user32.TrackPopupMenuEx.argtypes = [
        wintypes.HMENU,
        wintypes.UINT,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HWND,
        ctypes.c_void_p,
    ]
    user32.TrackPopupMenuEx.restype = wintypes.BOOL
    user32.DestroyMenu.argtypes = [wintypes.HMENU]
    user32.DestroyMenu.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    ]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL

    hmenu = user32.CreatePopupMenu()
    if not hmenu:
        return None
    try:
        id_map: dict[int, str] = {}
        cmd_id = 1001
        for item in items:
            if item.get("separator"):
                user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
                continue
            flags = MF_STRING
            if item.get("checked"):
                flags |= MF_CHECKED
            user32.AppendMenuW(hmenu, flags, cmd_id, str(item.get("label", "")))
            id_map[cmd_id] = str(item.get("id", ""))
            cmd_id += 1

        if x is None or y is None:
            x, y = get_cursor_pos()

        hwnd_w = wintypes.HWND(hwnd)
        # MSDN Q135788: foreground before TrackPopupMenuEx + WM_NULL after ensures clean dismiss
        user32.SetForegroundWindow(hwnd_w)
        selected = int(
            user32.TrackPopupMenuEx(
                hmenu,
                TPM_LEFTALIGN | TPM_TOPALIGN | TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
                int(x),
                int(y),
                hwnd_w,
                None,
            )
        )
        user32.PostMessageW(hwnd_w, WM_NULL, 0, 0)
        return id_map.get(selected)
    except Exception:
        return None
    finally:
        try:
            user32.DestroyMenu(hmenu)
        except Exception:
            pass


def compute_panel_position(
    mascot_x: int,
    mascot_y: int,
    mascot_w: int,
    mascot_h: int,
    panel_w: int,
    panel_h: int,
    gap: int = 10,
    margin: int = 12,
) -> tuple[int, int]:
    """Smart Screen-Edge Clamping for PanelWindow relative to MascotWindow.

    - If Rainy is on the right half of the active monitor -> open Panel to the LEFT.
    - If Rainy is on the left half -> open Panel to the RIGHT.
    - Vertically align nicely and clamp strictly inside the monitor work area.
    """
    center_x = int(mascot_x) + mascot_w // 2
    center_y = int(mascot_y) + mascot_h // 2
    wl, wt, wr, wb = get_monitor_work_area(center_x, center_y)

    mid_x = (wl + wr) // 2
    mid_y = (wt + wb) // 2

    if center_x >= mid_x:
        px = int(mascot_x) - panel_w - gap
    else:
        px = int(mascot_x) + mascot_w + gap

    if center_y >= mid_y:
        py = int(mascot_y) + mascot_h - panel_h
    else:
        py = int(mascot_y)

    min_x = wl + margin
    max_x = max(min_x, wr - panel_w - margin)
    min_y = wt + margin
    max_y = max(min_y, wb - panel_h - margin)

    return (
        max(min_x, min(max_x, int(px))),
        max(min_y, min(max_y, int(py))),
    )


def compute_overlay_pill_position(
    mascot_x: int,
    mascot_y: int,
    mascot_w: int,
    mascot_h: int,
    pill_w: int,
    pill_h: int,
    gap: int = 8,
    margin: int = 10,
) -> tuple[int, int]:
    """Place the floating Mini-Lyrics / Micro-Care pill neatly beside or above Rainy."""
    center_x = int(mascot_x) + mascot_w // 2
    center_y = int(mascot_y) + mascot_h // 2
    wl, wt, wr, wb = get_monitor_work_area(center_x, center_y)

    mid_x = (wl + wr) // 2
    # Place to the left when mascot is on right half, else to the right
    if center_x >= mid_x:
        px = int(mascot_x) - pill_w - gap
    else:
        px = int(mascot_x) + mascot_w + gap
    py = int(mascot_y) + (mascot_h - pill_h) // 2

    min_x = wl + margin
    max_x = max(min_x, wr - pill_w - margin)
    min_y = wt + margin
    max_y = max(min_y, wb - pill_h - margin)

    return (
        max(min_x, min(max_x, int(px))),
        max(min_y, min(max_y, int(py))),
    )


def apply_overlay_pill_styles(hwnd: int, *, click_through: bool = True) -> None:
    """Configure frameless Floating Pill with toolwindow, no-activate, optional click-through & DWM glass."""
    if os.name != "nt" or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_long.restype = ctypes.c_ssize_t
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        set_long.restype = ctypes.c_ssize_t

        style = get_long(hwnd, GWL_EXSTYLE)
        new_style = (style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW
        if click_through:
            new_style |= WS_EX_TRANSPARENT
        else:
            new_style &= ~WS_EX_TRANSPARENT
        set_long(hwnd, GWL_EXSTYLE, new_style)
        user32.SetWindowPos(
            wintypes.HWND(hwnd),
            0,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        )
        apply_dwm_transparency(hwnd)
    except Exception:
        pass


def show_window_noactivate(hwnd: int, x: int, y: int) -> None:
    """Display topmost overlay pill at (x, y) without stealing focus from active apps."""
    if os.name != "nt" or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        user32.SetWindowPos(
            wintypes.HWND(hwnd),
            wintypes.HWND(HWND_TOPMOST),
            int(x),
            int(y),
            0,
            0,
            SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )
        user32.ShowWindow(wintypes.HWND(hwnd), SW_SHOWNOACTIVATE)
    except Exception:
        pass


def apply_toolwindow_style(hwnd: int) -> None:
    """Hide window from Windows Taskbar and Alt-Tab switcher."""
    if os.name != "nt" or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_long.restype = ctypes.c_ssize_t
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        set_long.restype = ctypes.c_ssize_t

        style = get_long(hwnd, GWL_EXSTYLE)
        new_style = (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        set_long(hwnd, GWL_EXSTYLE, new_style)
        user32.SetWindowPos(
            hwnd,
            0,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED,
        )
    except Exception:
        pass


def is_windows_11() -> bool:
    """Return True on Windows 11 (build >= 22000)."""
    if os.name != "nt":
        return False
    try:
        import sys

        return sys.getwindowsversion().build >= 22000
    except Exception:
        return False


def apply_colorkey_transparency(hwnd: int, r: int, g: int, b: int) -> None:
    """Apply chroma-key transparency in-place via Win32 WITHOUT WinForms RecreateHandle."""
    if os.name != "nt" or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_long.restype = ctypes.c_ssize_t
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        set_long.restype = ctypes.c_ssize_t

        style = get_long(hwnd, GWL_EXSTYLE)
        set_long(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
        colorref = (int(r) & 0xFF) | ((int(g) & 0xFF) << 8) | ((int(b) & 0xFF) << 16)
        user32.SetLayeredWindowAttributes(
            wintypes.HWND(hwnd),
            wintypes.COLORREF(colorref),
            ctypes.c_byte(255),
            wintypes.DWORD(LWA_COLORKEY),
        )
    except Exception:
        pass


def apply_win11_rounded_shadow(hwnd: int) -> None:
    """Enable native Windows 11 rounded corners + real Acrylic frosted glass backdrop."""
    if not hwnd or not is_windows_11():
        return
    try:
        dwmapi = ctypes.windll.dwmapi

        # 1. Extend glass frame across entire client area so WebView2 alpha shows live blur
        class _MARGINS(ctypes.Structure):
            _fields_ = [
                ("cxLeftWidth", ctypes.c_int),
                ("cxRightWidth", ctypes.c_int),
                ("cyTopHeight", ctypes.c_int),
                ("cyBottomHeight", ctypes.c_int),
            ]

        margins = _MARGINS(-1, -1, -1, -1)
        dwmapi.DwmExtendFrameIntoClientArea(wintypes.HWND(hwnd), ctypes.byref(margins))

        # 2. Force Light glass tint (DWMWA_USE_IMMERSIVE_DARK_MODE = 20 -> 0)
        dark_mode = ctypes.c_int(0)
        dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            wintypes.DWORD(20),
            ctypes.byref(dark_mode),
            ctypes.sizeof(dark_mode),
        )

        # 3. Native Windows 11 rounded corners + velvety shadow (DWMWCP_ROUND = 2)
        pref = ctypes.c_int(2)
        dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            wintypes.DWORD(33),
            ctypes.byref(pref),
            ctypes.sizeof(pref),
        )

        # 4. Enable NC rendering shadow
        ncrp = ctypes.c_int(2)
        dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            wintypes.DWORD(2),
            ctypes.byref(ncrp),
            ctypes.sizeof(ncrp),
        )

        # 5. Native Windows 11 Acrylic Backdrop (DWMWA_SYSTEMBACKDROP_TYPE = 38 -> DWMSBT_TRANSIENTWINDOW = 3)
        # Falls back gracefully on Win11 21H2 builds < 22621 where attr 38 is unsupported.
        backdrop = ctypes.c_int(3)
        dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            wintypes.DWORD(38),
            ctypes.byref(backdrop),
            ctypes.sizeof(backdrop),
        )
    except Exception:
        pass


def apply_dwm_transparency(hwnd: int) -> None:
    """Enable true per-pixel DWM glass transparency for WebView2 while preserving clicks.

    Unlike LWA_COLORKEY (which turns DirectComposition WebView2 windows 100% click-through
    because their GDI surface only contains the chroma-key BackColor), DWM sheet-of-glass
    (margins = -1) with a black WinForms BackColor composites WebView2's RGBA surface with
    smooth anti-aliased alpha AND full mouse hit-testing.
    """
    if os.name != "nt" or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_long.restype = ctypes.c_ssize_t
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        set_long.restype = ctypes.c_ssize_t

        style = get_long(hwnd, GWL_EXSTYLE)
        if style & WS_EX_LAYERED:
            set_long(hwnd, GWL_EXSTYLE, style & ~WS_EX_LAYERED)
            user32.SetWindowPos(
                wintypes.HWND(hwnd),
                0,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED,
            )

        dwmapi = ctypes.windll.dwmapi

        class _MARGINS(ctypes.Structure):
            _fields_ = [
                ("cxLeftWidth", ctypes.c_int),
                ("cxRightWidth", ctypes.c_int),
                ("cyTopHeight", ctypes.c_int),
                ("cyBottomHeight", ctypes.c_int),
            ]

        margins = _MARGINS(-1, -1, -1, -1)
        dwmapi.DwmExtendFrameIntoClientArea(wintypes.HWND(hwnd), ctypes.byref(margins))

        if is_windows_11():
            # Disable Win11 frame rounding & border stroke around the transparent mascot window
            no_round = ctypes.c_int(1)  # DWMWCP_DONOTROUND
            dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(hwnd),
                wintypes.DWORD(33),
                ctypes.byref(no_round),
                ctypes.sizeof(no_round),
            )
            color_none = ctypes.c_uint(0xFFFFFFFE)  # DWMWA_COLOR_NONE
            dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(hwnd),
                wintypes.DWORD(34),
                ctypes.byref(color_none),
                ctypes.sizeof(color_none),
            )
    except Exception:
        pass


def force_foreground_window(hwnd: int) -> None:
    """Reliably bring a window to foreground and grant keyboard focus on Windows."""
    if os.name != "nt" or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        hwnd_w = wintypes.HWND(hwnd)

        user32.ShowWindow(hwnd_w, SW_SHOW)
        user32.BringWindowToTop(hwnd_w)
        if user32.SetForegroundWindow(hwnd_w):
            return

        # Fallback: briefly attach to foreground window's input queue to allow activation
        fg_hwnd = user32.GetForegroundWindow()
        if not fg_hwnd or fg_hwnd == hwnd:
            return
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(wintypes.HWND(fg_hwnd), None)
        win_tid = user32.GetWindowThreadProcessId(hwnd_w, None)

        attached_fg = False
        attached_win = False
        try:
            if fg_tid and fg_tid != cur_tid:
                attached_fg = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
            if win_tid and win_tid != cur_tid and win_tid != fg_tid:
                attached_win = bool(user32.AttachThreadInput(cur_tid, win_tid, True))
            user32.BringWindowToTop(hwnd_w)
            user32.SetForegroundWindow(hwnd_w)
        finally:
            if attached_win:
                user32.AttachThreadInput(cur_tid, win_tid, False)
            if attached_fg:
                user32.AttachThreadInput(cur_tid, fg_tid, False)
    except Exception:
        pass


class Win32GlobalHotkey:
    """Native Win32 RegisterHotKey listener running on a dedicated message-loop thread.

    Benefits over WH_KEYBOARD_LL (pynput):
    - Intercepts & consumes Alt+Space cleanly (prevents Windows System Menu popup).
    - Works identically for Left Alt and Right Alt.
    - Never silently unhooked by Windows LowLevelHooksTimeout during Python GIL pauses.
    - Grants native Windows foreground activation rights on WM_HOTKEY.
    """

    def __init__(
        self,
        callback: Callable[[], None],
        *,
        modifiers: int = MOD_ALT | MOD_NOREPEAT,
        vk: int = VK_SPACE,
        hotkey_id: int = 0x5241,
    ) -> None:
        self._callback = callback
        self._modifiers = modifiers
        self._vk = vk
        self._hotkey_id = hotkey_id
        self._thread: threading.Thread | None = None
        self._thread_id: int = 0
        self._ready = threading.Event()
        self._stop_flag = False
        self.registered: bool = False
        self.last_error: int = 0

    def start(self, timeout: float = 3.0) -> bool:
        if os.name != "nt":
            return False
        self._ready.clear()
        self._stop_flag = False
        self.registered = False
        self.last_error = 0
        self._thread = threading.Thread(
            target=self._run,
            name="RainyWin32HotkeyThread",
            daemon=True,
        )
        self._thread.start()
        self._ready.wait(timeout=timeout)
        return self.registered

    def _run(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        user32.RegisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT,
        ]
        user32.RegisterHotKey.restype = wintypes.BOOL
        user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.UnregisterHotKey.restype = wintypes.BOOL
        user32.PeekMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
            wintypes.UINT,
        ]
        user32.PeekMessageW.restype = wintypes.BOOL
        user32.GetMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
        ]
        user32.GetMessageW.restype = ctypes.c_int
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD

        self._thread_id = int(kernel32.GetCurrentThreadId())

        # Ensure a Win32 message queue exists for this thread before RegisterHotKey
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_NOREMOVE)

        ok = bool(user32.RegisterHotKey(None, self._hotkey_id, self._modifiers, self._vk))
        if not ok:
            self.last_error = int(ctypes.get_last_error())
            self.registered = False
            self._ready.set()
            return

        self.registered = True
        self._ready.set()

        try:
            while not self._stop_flag:
                res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if res <= 0:
                    break
                if msg.message == WM_HOTKEY and msg.wParam == self._hotkey_id:
                    try:
                        self._callback()
                    except Exception:
                        pass
        finally:
            try:
                user32.UnregisterHotKey(None, self._hotkey_id)
            except Exception:
                pass
            self.registered = False

    def stop(self) -> None:
        self._stop_flag = True
        tid = self._thread_id
        if os.name == "nt" and tid:
            try:
                user32 = ctypes.windll.user32
                user32.PostThreadMessageW.argtypes = [
                    wintypes.DWORD,
                    wintypes.UINT,
                    wintypes.WPARAM,
                    wintypes.LPARAM,
                ]
                user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)


ERROR_ALREADY_EXISTS = 183


class SingleInstanceMutex:
    """Win32 named mutex ensuring only one Rainy desktop process runs per user session."""

    def __init__(self, name: str = r"Local\RainyDesktopCompanionSingleInstance") -> None:
        self._name = name
        self._handle: int | None = None

    def acquire(self) -> bool:
        if os.name != "nt":
            return True
        try:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
            kernel32.CreateMutexW.restype = wintypes.HANDLE
            handle = kernel32.CreateMutexW(None, False, self._name)
            err = ctypes.get_last_error()
            if not handle:
                return True
            if err == ERROR_ALREADY_EXISTS:
                kernel32.CloseHandle(handle)
                return False
            self._handle = int(handle)
            return True
        except Exception:
            return True

    def release(self) -> None:
        if os.name != "nt" or not self._handle:
            return
        try:
            ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(self._handle))
        except Exception:
            pass
        finally:
            self._handle = None


def trim_process_memory() -> bool:
    """Run Python GC and ask Windows to trim cold startup pages from the working set."""
    import gc

    gc.collect()
    if os.name != "nt":
        return False
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.SetProcessWorkingSetSize.argtypes = [
            wintypes.HANDLE,
            ctypes.c_size_t,
            ctypes.c_size_t,
        ]
        kernel32.SetProcessWorkingSetSize.restype = wintypes.BOOL
        hproc = kernel32.GetCurrentProcess()
        max_size = ctypes.c_size_t(-1)
        return bool(kernel32.SetProcessWorkingSetSize(hproc, max_size, max_size))
    except Exception:
        return False
