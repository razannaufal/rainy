"""Rainy — Desktop AI Companion & System Widget (v1.0.0 Production Entry Point).

Architecture (PRD Section 4 — 2-Window Strategy):
- Single-instance Win32 Mutex guard (re-launching wakes the existing panel cleanly)
- Local FastAPI + Uvicorn server in a daemon thread (strictly 127.0.0.1:8765)
- MascotWindow (130x130, frameless, DWM transparent, draggable, edge-dockable, always-on-top)
- PanelWindow  (440x620, frameless, native Win11 Acrylic glass, smart screen-edge clamping)
- System Tray icon via pystray + Pillow
- Global Hotkey (Alt + Space) via native Win32 RegisterHotKey (lazy pynput fallback)
"""

from __future__ import annotations

import ctypes
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import signal
import sys
import threading
import time
from typing import Any
from urllib.request import Request as UrlRequest, urlopen

# Enable DPI awareness BEFORE querying monitor work areas so physical coordinates
# match WinForms and GetCursorPos 1:1 on 100%, 125%, 150%, and 200% displays.
if os.name == "nt":
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import pystray
import uvicorn
import webview

from backend.config import (
    APP_VERSION,
    DATA_DIR,
    LOG_PATH,
    PANEL_SIZE_PRESETS,
    RAINY_HOST,
    RAINY_PORT,
    SERVER_ORIGIN,
    get_gemini_api_key,
    get_openai_api_key,
    resolve_hotkey_preset,
)
from backend.secrets import SecretRedactingFilter, redact_secrets
from backend.database import (
    get_all_settings,
    get_mascot_position,
    init_db,
    save_mascot_position,
    update_settings,
)
from backend.server import app as fastapi_app, set_window_controller
from backend.startup import ensure_app_icon, get_autostart_status, set_autostart
from backend.tools.vision import capture_vision
from backend.tray_icon import create_rainy_tray_icon
from backend.win32_utils import (
    SingleInstanceMutex,
    Win32GlobalHotkey,
    apply_colorkey_transparency,
    apply_dwm_transparency,
    apply_overlay_pill_styles,
    apply_toolwindow_style,
    apply_win11_rounded_shadow,
    clamp_mascot_position,
    clear_window_region,
    compute_overlay_pill_position,
    compute_panel_position,
    default_mascot_position,
    force_foreground_window,
    get_cursor_pos,
    get_dpi_scale_for_point,
    get_monitor_work_area,
    is_windows_11,
    position_for_dock_edge,
    resolve_mascot_drop_position,
    set_mascot_peek_region,
    show_native_popup_menu,
    show_window_noactivate,
    trim_process_memory,
)


def _setup_logging() -> logging.Logger:
    """Configure console + rotating file logger safe for windowless `pythonw.exe`."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = []
    redact_filter = SecretRedactingFilter(lambda: (get_gemini_api_key(), get_openai_api_key()))

    try:
        file_handler = RotatingFileHandler(
            str(LOG_PATH),
            maxBytes=1_000_000,
            backupCount=2,
            encoding="utf-8",
        )
        file_handler.addFilter(redact_filter)
        handlers.append(file_handler)
    except Exception:
        pass

    if sys.stdout is not None:
        try:
            stream_handler = logging.StreamHandler(sys.stdout)
            stream_handler.addFilter(redact_filter)
            handlers.append(stream_handler)
        except Exception:
            pass

    logging.basicConfig(
        level=logging.INFO,
        format="[Rainy %(asctime)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
        handlers=handlers or None,
        force=True,
    )
    root_logger = logging.getLogger()
    root_logger.addFilter(redact_filter)
    log = logging.getLogger("rainy")
    log.addFilter(redact_filter)

    def _on_uncaught(exc_type, exc_val, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            return
        safe_msg = redact_secrets(f"{exc_type.__name__}: {exc_val}", (get_gemini_api_key(),))
        log.error("Unhandled exception: %s", safe_msg)

    def _on_thread_exc(args):
        safe_msg = redact_secrets(
            f"{args.exc_type.__name__}: {args.exc_value}", (get_gemini_api_key(),)
        )
        log.error(
            "Unhandled thread exception in %s: %s",
            getattr(args.thread, "name", "thread"),
            safe_msg,
        )

    sys.excepthook = _on_uncaught
    threading.excepthook = _on_thread_exc
    return log


logger = _setup_logging()

MASCOT_WIDTH = 130
MASCOT_HEIGHT = 130
PANEL_WIDTH = 440
PANEL_HEIGHT = 620
OVERLAY_WIDTH = 336
OVERLAY_HEIGHT = 56

# Unused chroma-key RGB for WinForms transparent click-through backing
# Mid neutral slate blends smoothly on both dark and light wallpapers without
# matching any pixel inside Rainy's cloud gradient or UI palette.
TRANSPARENCY_KEY_RGB = (120, 128, 136)
USE_WIN11_PANEL_DWM = is_windows_11()


# ---------------------------------------------------------------------------
# Embedded Uvicorn Backend Server Manager (Strictly 127.0.0.1)
# ---------------------------------------------------------------------------


class BackendServerManager:
    """Runs FastAPI via Uvicorn in a managed daemon thread."""

    def __init__(self, host: str = RAINY_HOST, port: int = RAINY_PORT) -> None:
        self.host = host
        self.port = port
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            config = uvicorn.Config(
                fastapi_app,
                host=self.host,
                port=self.port,
                log_level="warning",
                access_log=False,
            )
            self._server = uvicorn.Server(config)
            self._server.install_signal_handlers = lambda: None
            self._thread = threading.Thread(
                target=self._server.run,
                name="RainyBackendThread",
                daemon=True,
            )
            self._thread.start()
        self.wait_until_ready(timeout=10.0)

    def wait_until_ready(self, timeout: float = 10.0) -> bool:
        deadline = time.monotonic() + timeout
        health_url = f"http://{self.host}:{self.port}/api/health"
        while time.monotonic() < deadline:
            try:
                with urlopen(health_url, timeout=0.6) as resp:
                    if resp.status == 200:
                        return True
            except Exception:
                time.sleep(0.12)
        return False

    def stop(self) -> None:
        with self._lock:
            if self._server is not None:
                self._server.should_exit = True
            thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=3.0)
        with self._lock:
            self._server = None
            self._thread = None

    def restart(self) -> bool:
        logger.info("Restarting local FastAPI backend...")
        self.stop()
        time.sleep(0.25)
        self.start()
        return self.wait_until_ready(timeout=8.0)


# ---------------------------------------------------------------------------
# Dual-Window Controller & JS Bridge
# ---------------------------------------------------------------------------


class DesktopWindowController:
    """Coordinates MascotWindow and PanelWindow safely across threads."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.mascot_window: webview.Window | None = None
        self.panel_window: webview.Window | None = None
        self.overlay_window: webview.Window | None = None

        settings = get_all_settings()
        self.always_on_top: bool = bool(settings.get("always_on_top", True))
        self.panel_pinned: bool = bool(settings.get("panel_pinned", False))
        raw_psize = str(settings.get("panel_size") or "default").strip().lower()
        self.panel_size: str = raw_psize if raw_psize in PANEL_SIZE_PRESETS else "default"
        raw_dock = str(settings.get("mascot_dock_edge") or "").strip().lower()
        self.dock_edge: str = raw_dock if raw_dock in ("left", "right") else ""
        self.mascot_visible: bool = True
        self.panel_visible: bool = False
        self.overlay_visible: bool = False
        self._mascot_loaded: bool = False
        self._panel_loaded: bool = False
        self._overlay_loaded: bool = False
        self._overlay_interactive: bool = False
        self._mascot_peeking: bool = False
        self._context_menu_open: bool = False

        scale = get_dpi_scale_for_point(100, 100)
        phys_mw = int(round(MASCOT_WIDTH * scale))
        phys_mh = int(round(MASCOT_HEIGHT * scale))

        saved_x, saved_y = get_mascot_position()
        if saved_x is None or saved_y is None:
            saved_x, saved_y = default_mascot_position(phys_mw, phys_mh)
        elif self.dock_edge in ("left", "right"):
            saved_x, saved_y, self.dock_edge = position_for_dock_edge(
                saved_x, saved_y, phys_mw, phys_mh, self.dock_edge
            )
        else:
            saved_x, saved_y = clamp_mascot_position(saved_x, saved_y, phys_mw, phys_mh)

        self.mascot_x: int = int(saved_x)
        self.mascot_y: int = int(saved_y)

        # Drag tracking state (physical screen coordinates)
        self._drag_active: bool = False
        self._drag_cursor_x0: int = 0
        self._drag_cursor_y0: int = 0
        self._drag_win_x0: int = self.mascot_x
        self._drag_win_y0: int = self.mascot_y

        # Debounce timestamps so clicking Rainy while Panel is open closes cleanly
        self._panel_was_open_on_down: bool = False
        self._last_blur_hide_ts: float = 0.0
        self._last_panel_show_ts: float = 0.0

        self._shutting_down: bool = False
        self._tray_update_cb = None
        self._hotkey_rebind_cb = None
        self._hotkey_status_cb = None
        self._last_mem_trim_ts: float = 0.0

    def set_tray_update_callback(self, cb) -> None:
        self._tray_update_cb = cb

    def set_hotkey_callbacks(self, rebind_cb, status_cb) -> None:
        self._hotkey_rebind_cb = rebind_cb
        self._hotkey_status_cb = status_cb

    def rebind_main_hotkey(self, preset_id: str) -> dict[str, Any]:
        if callable(self._hotkey_rebind_cb):
            return self._hotkey_rebind_cb(preset_id)
        return self.get_hotkey_status()

    def get_hotkey_status(self) -> dict[str, Any]:
        if callable(self._hotkey_status_cb):
            return self._hotkey_status_cb()
        preset = resolve_hotkey_preset(str(get_all_settings().get("global_hotkey") or "alt+space"))
        return {
            "main": {
                "preset": preset["id"],
                "label": preset["label"],
                "keys": list(preset["keys"]),
                "active": False,
                "backend": "none",
                "conflict": False,
                "error": "",
            },
            "vision": {
                "label": "Alt + Shift + S",
                "active": False,
                "conflict": False,
                "error": "",
            },
        }

    def attach_windows(
        self,
        mascot_window: webview.Window,
        panel_window: webview.Window,
        overlay_window: webview.Window | None = None,
    ) -> None:
        self.mascot_window = mascot_window
        self.panel_window = panel_window
        self.overlay_window = overlay_window

    # --- Thread-safe WinForms UI Marshaling ---

    @staticmethod
    def _invoke_ui(window: webview.Window | None, fn) -> bool:
        if os.name != "nt" or window is None:
            return False
        native = getattr(window, "native", None)
        if native is None:
            return False
        try:
            if getattr(native, "IsDisposed", False):
                return False
            if hasattr(native, "InvokeRequired") and native.InvokeRequired:
                from System import Action  # type: ignore

                native.Invoke(Action(fn))
            else:
                fn()
            return True
        except Exception as exc:
            logger.debug("UI invoke skipped: %s", exc)
            return False

    @staticmethod
    def _begin_invoke_ui(window: webview.Window | None, fn) -> bool:
        if os.name != "nt" or window is None:
            return False
        native = getattr(window, "native", None)
        if native is None:
            return False
        try:
            if getattr(native, "IsDisposed", False):
                return False
            from System import Action  # type: ignore

            native.BeginInvoke(Action(fn))
            return True
        except Exception as exc:
            logger.debug("UI begin_invoke skipped: %s", exc)
            return False

    @staticmethod
    def _get_hwnd(native) -> int:
        handle = getattr(native, "Handle", None)
        if handle is None:
            return 0
        return int(handle.ToInt64()) if hasattr(handle, "ToInt64") else int(handle)

    def configure_mascot_native(self, apply_transparency: bool = True) -> None:
        """Apply in-place Win32 taskbar hide + true DWM per-pixel glass transparency.

        Uses DwmExtendFrameIntoClientArea(-1) with black Form BackColor instead of
        LWA_COLORKEY so WebView2 stays 100% clickable & draggable with smooth alpha.
        """
        win = self.mascot_window
        if win is None:
            return
        native = getattr(win, "native", None)
        if native is None:
            return

        def _apply():
            from System.Drawing import Color  # type: ignore

            hwnd = self._get_hwnd(native)
            native.TopMost = self.always_on_top
            if hwnd:
                apply_toolwindow_style(hwnd)
            if apply_transparency:
                native.BackColor = Color.Black
                if hwnd:
                    apply_dwm_transparency(hwnd)

        self._invoke_ui(win, _apply)

    def configure_panel_native(self, keep_hidden: bool = False) -> None:
        """Apply in-place Win32 taskbar hide + native Win11 Acrylic frosted glass."""
        win = self.panel_window
        if win is None:
            return
        native = getattr(win, "native", None)
        if native is None:
            return

        def _apply():
            from System.Drawing import Color  # type: ignore

            hwnd = self._get_hwnd(native)
            if hwnd:
                apply_toolwindow_style(hwnd)
                if USE_WIN11_PANEL_DWM:
                    native.BackColor = Color.Black
                    browser = getattr(native, "browser", None)
                    wv = getattr(browser, "webview", None) if browser is not None else None
                    if wv is not None:
                        try:
                            wv.DefaultBackgroundColor = Color.Transparent
                        except Exception:
                            pass
                    apply_win11_rounded_shadow(hwnd)
                else:
                    key = Color.FromArgb(255, *TRANSPARENCY_KEY_RGB)
                    native.BackColor = key
                    apply_colorkey_transparency(hwnd, *TRANSPARENCY_KEY_RGB)

            if keep_hidden and not self.panel_visible:
                native.Hide()

        self._invoke_ui(win, _apply)

    def configure_overlay_native(self, keep_hidden: bool = True) -> None:
        """Apply in-place Win32 click-through + no-activate + DWM glass for Overlay Pill."""
        win = self.overlay_window
        if win is None:
            return
        native = getattr(win, "native", None)
        if native is None:
            return

        def _apply():
            from System.Drawing import Color  # type: ignore

            hwnd = self._get_hwnd(native)
            native.BackColor = Color.Black
            browser = getattr(native, "browser", None)
            wv = getattr(browser, "webview", None) if browser is not None else None
            if wv is not None:
                try:
                    wv.DefaultBackgroundColor = Color.Transparent
                except Exception:
                    pass
            if hwnd:
                apply_overlay_pill_styles(hwnd, click_through=not self._overlay_interactive)
            if keep_hidden and not self.overlay_visible:
                native.Hide()

        self._invoke_ui(win, _apply)

    def _reposition_overlay_if_visible(self) -> None:
        win = self.overlay_window
        if win is None or not self.overlay_visible:
            return
        mx, my, mw, mh = self._get_live_mascot_rect()
        scale = get_dpi_scale_for_point(mx, my)
        pw = int(round(OVERLAY_WIDTH * scale))
        ph = int(round(OVERLAY_HEIGHT * scale))
        ox, oy = compute_overlay_pill_position(mx, my, mw, mh, pw, ph)
        native = getattr(win, "native", None)
        if native is not None:
            def _move():
                hwnd = self._get_hwnd(native)
                if hwnd:
                    show_window_noactivate(hwnd, ox, oy)

            self._invoke_ui(win, _move)

    def set_overlay_visible(self, visible: bool, interactive: bool = False) -> bool:
        """Show/hide floating Mini-Lyrics / Micro-Care pill without stealing OS focus."""
        with self._lock:
            win = self.overlay_window
            if win is None or self._shutting_down:
                return False
            target_vis = bool(visible)
            target_int = bool(interactive)
            self._overlay_interactive = target_int
            native = getattr(win, "native", None)

            if not target_vis:
                if self.overlay_visible:
                    self.overlay_visible = False
                    if native is not None:
                        self._invoke_ui(win, native.Hide)
                    else:
                        win.hide()
                return True

            mx, my, mw, mh = self._get_live_mascot_rect()
            scale = get_dpi_scale_for_point(mx, my)
            pw = int(round(OVERLAY_WIDTH * scale))
            ph = int(round(OVERLAY_HEIGHT * scale))
            ox, oy = compute_overlay_pill_position(mx, my, mw, mh, pw, ph)

            if native is not None:
                def _show_pill():
                    from System.Drawing import Color  # type: ignore

                    hwnd = self._get_hwnd(native)
                    native.BackColor = Color.Black
                    if hwnd:
                        apply_overlay_pill_styles(hwnd, click_through=not target_int)
                        show_window_noactivate(hwnd, ox, oy)
                    else:
                        native.Show()

                self._invoke_ui(win, _show_pill)
            else:
                self._move_window_physical(win, ox, oy)
                win.show()

            self.overlay_visible = True
            return True

    def sync_overlay_config(self) -> None:
        self._safe_eval_js(
            self.overlay_window,
            "window.__rainyOverlaySync && window.__rainyOverlaySync()",
        )

    def open_panel_processes(self) -> dict[str, Any]:
        res = self.show_panel(focus_chat=False)
        self._safe_eval_js(
            self.panel_window,
            "window.__rainyOpenProcesses && window.__rainyOpenProcesses()",
        )
        return res

    def _get_live_mascot_rect(self) -> tuple[int, int, int, int]:
        """Return mascot (x, y, width, height) in physical screen pixels."""
        scale = get_dpi_scale_for_point(self.mascot_x, self.mascot_y)
        x, y = self.mascot_x, self.mascot_y
        w = int(round(MASCOT_WIDTH * scale))
        h = int(round(MASCOT_HEIGHT * scale))

        win = self.mascot_window
        native = getattr(win, "native", None) if win is not None else None
        if native is not None:
            result: list[int] = []

            def _read():
                result.extend(
                    [int(native.Left), int(native.Top), int(native.Width), int(native.Height)]
                )

            if self._invoke_ui(win, _read) and len(result) == 4:
                x, y, w, h = result
                self.mascot_x, self.mascot_y = x, y
                return x, y, w, h
        return x, y, w, h

    def _get_panel_physical_size(self) -> tuple[int, int]:
        win = self.panel_window
        native = getattr(win, "native", None) if win is not None else None
        if native is not None:
            result: list[int] = []

            def _read():
                result.extend([int(native.Width), int(native.Height)])

            if self._invoke_ui(win, _read) and len(result) == 2 and result[0] > 100:
                return result[0], result[1]

        scale = get_dpi_scale_for_point(self.mascot_x, self.mascot_y)
        lw, lh = PANEL_SIZE_PRESETS.get(self.panel_size, (PANEL_WIDTH, PANEL_HEIGHT))
        return int(round(lw * scale)), int(round(lh * scale))

    def _move_window_physical(self, window: webview.Window | None, x: int, y: int) -> None:
        """Move a pywebview window using exact physical screen coordinates."""
        if window is None:
            return
        native = getattr(window, "native", None)
        if native is not None:
            def _set_loc():
                from System.Drawing import Point  # type: ignore

                native.Location = Point(int(x), int(y))

            if self._invoke_ui(window, _set_loc):
                return

        try:
            scale = get_dpi_scale_for_point(int(x), int(y))
            window.move(int(round(x / scale)), int(round(y / scale)))
        except Exception as exc:
            logger.debug("pywebview move fallback failed: %s", exc)

    # --- Edge-Dock Peek Region & Context Menu ---

    def _apply_mascot_region(self) -> None:
        """Apply slim click-through peek strip when tucked, or restore full window."""
        win = self.mascot_window
        if win is None:
            return
        native = getattr(win, "native", None)
        if native is None:
            return

        should_trim = (
            self.dock_edge in ("left", "right")
            and not self._mascot_peeking
            and not self._drag_active
            and not self._context_menu_open
        )
        edge = self.dock_edge

        def _apply():
            hwnd = self._get_hwnd(native)
            if not hwnd:
                return
            if should_trim:
                scale = get_dpi_scale_for_point(int(native.Left), int(native.Top))
                set_mascot_peek_region(
                    hwnd, int(native.Width), int(native.Height), edge, scale
                )
            else:
                clear_window_region(hwnd)

        self._invoke_ui(win, _apply)

    def set_mascot_peeking(self, peeking: bool) -> dict[str, Any]:
        with self._lock:
            if not peeking and (self._drag_active or self._context_menu_open):
                return self.get_window_state()
            self._mascot_peeking = bool(peeking)
            self._apply_mascot_region()
            return self.get_window_state()

    def set_mascot_dock_edge(self, edge: str) -> dict[str, Any]:
        with self._lock:
            raw = (edge or "").strip().lower()
            mx, my, mw, mh = self._get_live_mascot_rect()
            if raw == "nearest":
                cx = mx + mw // 2
                cy = my + mh // 2
                wl, _, wr, _ = get_monitor_work_area(cx, cy)
                raw = "right" if cx >= (wl + wr) // 2 else "left"

            nx, ny, clean_edge = position_for_dock_edge(mx, my, mw, mh, raw)
            self.mascot_x = nx
            self.mascot_y = ny
            self.dock_edge = clean_edge
            self._mascot_peeking = False

            if clean_edge in ("left", "right") and not self.mascot_visible:
                self.set_mascot_visibility(True)

            self._move_window_physical(self.mascot_window, nx, ny)
            save_mascot_position(nx, ny)
            update_settings({"mascot_dock_edge": clean_edge})

            self.notify_mascot_dock(tuck_now=bool(clean_edge))
            if not clean_edge:
                self._apply_mascot_region()
            else:
                # Apply slim peek region right after the CSS tuck animation settles
                def _delayed_trim():
                    time.sleep(0.32)
                    with self._lock:
                        if self.dock_edge == clean_edge and not self._mascot_peeking:
                            self._apply_mascot_region()

                threading.Thread(target=_delayed_trim, daemon=True).start()

            self.notify_panel_window_state()
            return self.get_window_state()

    def show_mascot_context_menu(self) -> bool:
        win = self.mascot_window
        native = getattr(win, "native", None) if win is not None else None
        if win is None or native is None:
            return False

        with self._lock:
            if self._context_menu_open:
                return False
            self._context_menu_open = True
            self._mascot_peeking = True
            self._apply_mascot_region()

            items: list[dict[str, Any]] = [
                {
                    "id": "toggle_panel",
                    "label": "Tutup Panel" if self.panel_visible else "Buka Panel",
                },
                {"separator": True},
                {
                    "id": "toggle_dock",
                    "label": (
                        "Keluar dari Pinggir Layar"
                        if self.dock_edge in ("left", "right")
                        else "Ngumpet ke Pinggir Layar"
                    ),
                },
                {"id": "hide_mascot", "label": "Sembunyikan Rainy (Hide)"},
                {"separator": True},
                {
                    "id": "toggle_top",
                    "label": "Always on Top",
                    "checked": self.always_on_top,
                },
                {"id": "reset_pos", "label": "Reset Posisi"},
            ]

        cx, cy = get_cursor_pos()

        def _dispatch(action: str | None) -> None:
            try:
                if action == "toggle_panel":
                    self.toggle_panel(focus_chat=False, from_mascot_click=False)
                elif action == "toggle_dock":
                    if self.dock_edge in ("left", "right"):
                        self.set_mascot_dock_edge("")
                    else:
                        self.set_mascot_dock_edge("nearest")
                elif action == "hide_mascot":
                    self.set_mascot_visibility(False)
                elif action == "toggle_top":
                    self.set_always_on_top(not self.always_on_top)
                elif action == "reset_pos":
                    self.reset_mascot_position()
            finally:
                with self._lock:
                    self._context_menu_open = False
                    if self.dock_edge in ("left", "right") and action != "toggle_dock":
                        self._mascot_peeking = False
                        self.notify_mascot_dock(tuck_now=True)
                        self._apply_mascot_region()

        def _show_menu():
            hwnd = self._get_hwnd(native)
            selected = show_native_popup_menu(hwnd, items, cx, cy)
            threading.Thread(target=_dispatch, args=(selected,), daemon=True).start()

        if not self._begin_invoke_ui(win, _show_menu):
            with self._lock:
                self._context_menu_open = False
            return False
        return True

    # --- Drag Tracking (Called via pywebview JS API) ---

    def prepare_mascot_drag(self) -> dict[str, Any]:
        with self._lock:
            cx, cy = get_cursor_pos()
            wx, wy, _, _ = self._get_live_mascot_rect()
            self._panel_was_open_on_down = self.panel_visible or (
                (time.monotonic() - self._last_blur_hide_ts) < 0.35
            )
            self._drag_active = True
            self._mascot_peeking = True
            self._apply_mascot_region()
            self._drag_cursor_x0 = cx
            self._drag_cursor_y0 = cy
            self._drag_win_x0 = wx
            self._drag_win_y0 = wy
            return {"x": wx, "y": wy}

    def step_mascot_drag(self) -> dict[str, Any]:
        with self._lock:
            if not self._drag_active:
                self.prepare_mascot_drag()
            cx, cy = get_cursor_pos()
            nx = self._drag_win_x0 + (cx - self._drag_cursor_x0)
            ny = self._drag_win_y0 + (cy - self._drag_cursor_y0)
            self.mascot_x = int(nx)
            self.mascot_y = int(ny)
            self._move_window_physical(self.mascot_window, self.mascot_x, self.mascot_y)
            return {"x": self.mascot_x, "y": self.mascot_y}

    def end_mascot_drag(self) -> dict[str, Any]:
        with self._lock:
            self._drag_active = False
            self._panel_was_open_on_down = False
            mx, my, mw, mh = self._get_live_mascot_rect()
            scale = get_dpi_scale_for_point(mx + mw // 2, my + mh // 2)
            snap_px = int(round(20 * scale))
            final_x, final_y, new_edge = resolve_mascot_drop_position(
                mx, my, mw, mh, snap_margin=snap_px
            )
            self.mascot_x = final_x
            self.mascot_y = final_y
            self.dock_edge = new_edge
            self._mascot_peeking = False

            if (final_x, final_y) != (mx, my):
                self._move_window_physical(self.mascot_window, final_x, final_y)
            save_mascot_position(final_x, final_y)
            update_settings({"mascot_dock_edge": new_edge})

            self.notify_mascot_dock(tuck_now=bool(new_edge))
            if not new_edge:
                self._apply_mascot_region()
            else:
                def _delayed_trim():
                    time.sleep(0.32)
                    with self._lock:
                        if (
                            self.dock_edge == new_edge
                            and not self._mascot_peeking
                            and not self._drag_active
                        ):
                            self._apply_mascot_region()

                threading.Thread(target=_delayed_trim, daemon=True).start()

            self.notify_panel_window_state()
            self._reposition_overlay_if_visible()
            return {"x": final_x, "y": final_y, "dock_edge": new_edge}

    def move_mascot(
        self,
        *,
        x: int | None = None,
        y: int | None = None,
        dx: int | None = None,
        dy: int | None = None,
        save: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            cur_x, cur_y, mw, mh = self._get_live_mascot_rect()
            nx = int(x) if x is not None else cur_x + int(dx or 0)
            ny = int(y) if y is not None else cur_y + int(dy or 0)
            if save:
                nx, ny = clamp_mascot_position(nx, ny, mw, mh)
                save_mascot_position(nx, ny)
            self.mascot_x, self.mascot_y = nx, ny
            self._move_window_physical(self.mascot_window, nx, ny)
            return {"x": nx, "y": ny}

    def reset_mascot_position(self) -> dict[str, Any]:
        with self._lock:
            _, _, mw, mh = self._get_live_mascot_rect()
            nx, ny = default_mascot_position(mw, mh)
            self.mascot_x, self.mascot_y = nx, ny
            self.dock_edge = ""
            self._mascot_peeking = False
            self._apply_mascot_region()
            if not self.mascot_visible:
                self.set_mascot_visibility(True)
            self._move_window_physical(self.mascot_window, nx, ny)
            save_mascot_position(nx, ny)
            update_settings({"mascot_dock_edge": ""})
            self.notify_mascot_dock(tuck_now=False)
            self.notify_panel_window_state()
            return self.get_window_state()

    # --- Panel Show / Hide / Toggle with Smart Screen-Edge Clamping ---

    def show_panel(self, focus_chat: bool = False) -> dict[str, Any]:
        with self._lock:
            win = self.panel_window
            if win is None:
                return self.get_window_state()

            mx, my, mw, mh = self._get_live_mascot_rect()
            pw, ph = self._get_panel_physical_size()
            px, py = compute_panel_position(mx, my, mw, mh, pw, ph, gap=10, margin=12)

            native = getattr(win, "native", None)
            if native is not None:
                def _show_and_focus():
                    from System.Drawing import Color, Point  # type: ignore

                    hwnd = self._get_hwnd(native)
                    if hwnd:
                        apply_toolwindow_style(hwnd)
                        if USE_WIN11_PANEL_DWM:
                            native.BackColor = Color.Black
                            browser = getattr(native, "browser", None)
                            wv = getattr(browser, "webview", None) if browser is not None else None
                            if wv is not None:
                                try:
                                    wv.DefaultBackgroundColor = Color.Transparent
                                except Exception:
                                    pass
                            apply_win11_rounded_shadow(hwnd)
                        else:
                            key = Color.FromArgb(255, *TRANSPARENCY_KEY_RGB)
                            native.BackColor = key
                            apply_colorkey_transparency(hwnd, *TRANSPARENCY_KEY_RGB)

                    native.Location = Point(int(px), int(py))
                    native.TopMost = True
                    native.Show()
                    if hwnd:
                        force_foreground_window(hwnd)
                    native.Activate()
                    native.Focus()
                    browser = getattr(native, "browser", None)
                    wv = getattr(browser, "webview", None) if browser is not None else None
                    if wv is not None:
                        try:
                            wv.Focus()
                        except Exception:
                            pass

                self._invoke_ui(win, _show_and_focus)
            else:
                self._move_window_physical(win, px, py)
                win.show()

            self.panel_visible = True
            self._last_panel_show_ts = time.monotonic()

            js = (
                "window.__rainySetPanelVisible && "
                f"window.__rainySetPanelVisible(true, {{ focusChat: {'true' if focus_chat else 'false'} }})"
            )
            self._safe_eval_js(win, js)
            self._safe_eval_js(
                self.mascot_window,
                "window.__rainySetPanelOpen && window.__rainySetPanelOpen(true)",
            )
            self.sync_overlay_config()
            return self.get_window_state()

    def trigger_vision_snip(self, mode: str = "region") -> None:
        """Capture screen region/window and attach the preview directly inside Chat tab."""
        was_visible = False
        if self.panel_visible:
            was_visible = True
            self.hide_panel(force=True)

        result = capture_vision(mode=mode)
        if result.get("cancelled"):
            if was_visible:
                self.show_panel(focus_chat=False)
            return

        self.show_panel(focus_chat=True)
        win = self.panel_window
        if win is not None and result.get("ok"):
            payload_json = json.dumps(result)
            js = f"window.__rainyAttachVision && window.__rainyAttachVision({payload_json})"
            self._safe_eval_js(win, js)

    def hide_panel(self, force: bool = False) -> dict[str, Any]:
        with self._lock:
            win = self.panel_window
            if win is None or not self.panel_visible:
                return self.get_window_state()
            if not force:
                if self.panel_pinned:
                    return self.get_window_state()
                if (time.monotonic() - self._last_panel_show_ts) < 0.35:
                    return self.get_window_state()
                self._last_blur_hide_ts = time.monotonic()

            native = getattr(win, "native", None)
            if native is not None:
                self._invoke_ui(win, native.Hide)
            else:
                win.hide()

            self.panel_visible = False
            self._safe_eval_js(
                win,
                "window.__rainySetPanelVisible && window.__rainySetPanelVisible(false)",
            )
            self._safe_eval_js(
                self.mascot_window,
                "window.__rainySetPanelOpen && window.__rainySetPanelOpen(false)",
            )
            self.sync_overlay_config()
            now = time.monotonic()
            if (now - self._last_mem_trim_ts) >= 30.0:
                self._last_mem_trim_ts = now
                threading.Thread(target=trim_process_memory, daemon=True).start()
            return self.get_window_state()

    def toggle_panel(
        self,
        focus_chat: bool = False,
        from_mascot_click: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            if from_mascot_click:
                was_open_on_down = self._panel_was_open_on_down
                self._panel_was_open_on_down = False
                self._drag_active = False
                # Debounce: clicking Rainy while panel is open blurs the panel first
                if not self.panel_visible and (
                    was_open_on_down or (time.monotonic() - self._last_blur_hide_ts) < 0.35
                ):
                    return self.get_window_state()

            if self.panel_visible:
                return self.hide_panel(force=True)
            return self.show_panel(focus_chat=focus_chat)

    def set_mascot_visibility(self, visible: bool) -> dict[str, Any]:
        with self._lock:
            win = self.mascot_window
            if win is None:
                return self.get_window_state()
            target = bool(visible)
            if target == self.mascot_visible:
                return self.get_window_state()

            native = getattr(win, "native", None)
            if not target:
                if native is not None:
                    self._invoke_ui(win, native.Hide)
                else:
                    win.hide()
                self.mascot_visible = False
            else:
                if native is not None:
                    def _show():
                        native.Show()
                        native.TopMost = self.always_on_top

                    self._invoke_ui(win, _show)
                    self.configure_mascot_native(apply_transparency=True)
                    self._mascot_peeking = False
                    self._apply_mascot_region()
                    self.notify_mascot_dock(tuck_now=bool(self.dock_edge))
                else:
                    win.show()
                self.mascot_visible = True

            self._safe_eval_js(
                self.mascot_window,
                f"window.__rainySetMascotVisible && window.__rainySetMascotVisible({'true' if self.mascot_visible else 'false'})",
            )
            if self._tray_update_cb:
                try:
                    self._tray_update_cb()
                except Exception:
                    pass
            self.notify_panel_window_state()
            return self.get_window_state()

    def toggle_mascot_visibility(self) -> dict[str, Any]:
        return self.set_mascot_visibility(not self.mascot_visible)

    def set_always_on_top(self, enabled: bool) -> dict[str, Any]:
        with self._lock:
            self.always_on_top = bool(enabled)
            update_settings({"always_on_top": self.always_on_top})
            win = self.mascot_window
            native = getattr(win, "native", None) if win is not None else None
            if native is not None:
                self._invoke_ui(win, lambda: setattr(native, "TopMost", self.always_on_top))
            elif win is not None:
                win.on_top = self.always_on_top
            if self._tray_update_cb:
                try:
                    self._tray_update_cb()
                except Exception:
                    pass
            self.notify_panel_window_state()
            return self.get_window_state()

    def set_panel_pinned(self, pinned: bool) -> dict[str, Any]:
        with self._lock:
            self.panel_pinned = bool(pinned)
            update_settings({"panel_pinned": self.panel_pinned})
            self.notify_panel_window_state()
            return self.get_window_state()

    def set_panel_size(self, size_id: str) -> dict[str, Any]:
        """Resize PanelWindow cleanly in-place (WebView2-safe, zero RecreateHandle)."""
        clean = str(size_id or "default").strip().lower()
        if clean not in PANEL_SIZE_PRESETS:
            clean = "default"
        lw, lh = PANEL_SIZE_PRESETS[clean]
        with self._lock:
            self.panel_size = clean
            win = self.panel_window
            native = getattr(win, "native", None) if win is not None else None
            mx, my, mw, mh = self._get_live_mascot_rect()
            scale = get_dpi_scale_for_point(mx + mw // 2, my + mh // 2)
            phys_pw = int(round(lw * scale))
            phys_ph = int(round(lh * scale))
            if native is not None:
                def _apply_size():
                    from System.Drawing import Size  # type: ignore

                    target = Size(phys_pw, phys_ph)
                    native.MinimumSize = target
                    native.MaximumSize = target
                    native.Size = target

                self._invoke_ui(win, _apply_size)
            elif win is not None:
                try:
                    win.resize(lw, lh)
                except Exception:
                    pass

            if self.panel_visible:
                px, py = compute_panel_position(mx, my, mw, mh, phys_pw, phys_ph)
                self._move_window_physical(win, px, py)

            self.notify_panel_window_state()
            return self.get_window_state()

    def notify_overlay_theme(self, theme_mode: str, accent_color: str) -> None:
        payload = json.dumps({"theme_mode": theme_mode, "accent_color": accent_color})
        js = f"window.__rainySyncTheme && window.__rainySyncTheme({payload})"
        self._safe_eval_js(self.overlay_window, js)

    def notify_mascot_state(self, state: str = "") -> None:
        js = f"window.__rainySyncState && window.__rainySyncState({json.dumps(state)})"
        self._safe_eval_js(self.mascot_window, js)

    def notify_mascot_dock(self, tuck_now: bool = False) -> None:
        payload = json.dumps({"edge": self.dock_edge, "tuckNow": bool(tuck_now)})
        js = f"window.__rainySyncDock && window.__rainySyncDock({payload})"
        self._safe_eval_js(self.mascot_window, js)

    def notify_panel_window_state(self) -> None:
        payload = json.dumps(self.get_window_state())
        js = f"window.__rainySyncWindowState && window.__rainySyncWindowState({payload})"
        self._safe_eval_js(self.panel_window, js)

    def reload_views(self) -> None:
        for win in (self.mascot_window, self.panel_window):
            if win is not None:
                self._safe_eval_js(win, "window.location.reload()")

    def get_window_state(self) -> dict[str, Any]:
        with self._lock:
            return {
                "panel_visible": self.panel_visible,
                "mascot_visible": self.mascot_visible,
                "always_on_top": self.always_on_top,
                "panel_pinned": self.panel_pinned,
                "panel_size": self.panel_size,
                "mascot_x": self.mascot_x,
                "mascot_y": self.mascot_y,
                "dock_edge": self.dock_edge,
                "hotkey_status": self.get_hotkey_status(),
            }

    def destroy_all(self) -> None:
        with self._lock:
            self._shutting_down = True
            for win in (self.overlay_window, self.panel_window, self.mascot_window):
                if win is not None:
                    try:
                        win.destroy()
                    except Exception:
                        pass

    def mark_mascot_loaded(self) -> None:
        self._mascot_loaded = True
        self.configure_mascot_native(apply_transparency=True)
        if self.dock_edge in ("left", "right"):
            self._mascot_peeking = False
            self.notify_mascot_dock(tuck_now=True)
            self._apply_mascot_region()

    def mark_panel_loaded(self) -> None:
        self._panel_loaded = True
        self.configure_panel_native(keep_hidden=not self.panel_visible)

    def mark_overlay_loaded(self) -> None:
        self._overlay_loaded = True
        self.configure_overlay_native(keep_hidden=not self.overlay_visible)

    def _safe_eval_js(self, window: webview.Window | None, code: str) -> None:
        if window is None or self._shutting_down:
            return
        if window is self.mascot_window and not self._mascot_loaded:
            return
        if window is self.panel_window and not self._panel_loaded:
            return
        if window is self.overlay_window and not self._overlay_loaded:
            return

        def _run():
            try:
                window.evaluate_js(code)
            except Exception:
                pass

        threading.Thread(target=_run, daemon=True).start()


class JsBridge:
    """Methods exposed directly to frontend via window.pywebview.api.*"""

    def __init__(self, controller: DesktopWindowController) -> None:
        self._ctrl = controller

    def prepare_mascot_drag(self) -> dict[str, Any]:
        return self._ctrl.prepare_mascot_drag()

    def step_mascot_drag(self) -> dict[str, Any]:
        return self._ctrl.step_mascot_drag()

    def end_mascot_drag(self) -> dict[str, Any]:
        return self._ctrl.end_mascot_drag()

    def toggle_panel(self, focus_chat: bool = False) -> dict[str, Any]:
        return self._ctrl.toggle_panel(focus_chat=bool(focus_chat), from_mascot_click=True)

    def hide_panel(self, force: bool = False) -> dict[str, Any]:
        return self._ctrl.hide_panel(force=bool(force))

    def reset_mascot_position(self) -> dict[str, Any]:
        return self._ctrl.reset_mascot_position()

    def set_mascot_peeking(self, peeking: bool = True) -> dict[str, Any]:
        return self._ctrl.set_mascot_peeking(bool(peeking))

    def set_mascot_visibility(self, visible: bool = True) -> dict[str, Any]:
        return self._ctrl.set_mascot_visibility(bool(visible))

    def toggle_mascot_visibility(self) -> dict[str, Any]:
        return self._ctrl.toggle_mascot_visibility()

    def set_mascot_dock_edge(self, edge: str = "") -> dict[str, Any]:
        return self._ctrl.set_mascot_dock_edge(str(edge or ""))

    def show_mascot_context_menu(self) -> bool:
        return self._ctrl.show_mascot_context_menu()

    def notify_mascot_state(self, state: str = "") -> bool:
        self._ctrl.notify_mascot_state(str(state or ""))
        return True

    def set_overlay_visible(self, visible: bool = False, interactive: bool = False) -> bool:
        return self._ctrl.set_overlay_visible(bool(visible), interactive=bool(interactive))

    def open_panel_processes(self) -> dict[str, Any]:
        return self._ctrl.open_panel_processes()


# ---------------------------------------------------------------------------
# System Tray & Global Hotkey Runner
# ---------------------------------------------------------------------------


class RainyAppRunner:
    """Wires backend server, pywebview windows, pystray, and Alt+Space hotkey."""

    def __init__(self) -> None:
        init_db()
        self.backend = BackendServerManager(RAINY_HOST, RAINY_PORT)
        self.controller = DesktopWindowController()
        self.bridge = JsBridge(self.controller)
        self.tray_icon: pystray.Icon | None = None
        self.win32_hotkey: Win32GlobalHotkey | None = None
        self.win32_vision_hotkey: Win32GlobalHotkey | None = None
        self.hotkey_listener: Any = None
        self._hotkey_lock = threading.Lock()
        initial_preset = resolve_hotkey_preset(str(get_all_settings().get("global_hotkey") or "alt+space"))
        self._hotkey_status: dict[str, Any] = {
            "main": {
                "preset": initial_preset["id"],
                "label": initial_preset["label"],
                "keys": list(initial_preset["keys"]),
                "is_custom": bool(initial_preset.get("is_custom", False)),
                "active": False,
                "backend": "none",
                "conflict": False,
                "error": "",
            },
            "vision": {
                "label": "Alt + Shift + S",
                "active": False,
                "conflict": False,
                "error": "",
            },
        }
        self.controller.set_hotkey_callbacks(self.rebind_main_hotkey, self.get_hotkey_status)
        self._exiting = False

    def get_hotkey_status(self) -> dict[str, Any]:
        with self._hotkey_lock:
            return {
                "main": dict(self._hotkey_status["main"]),
                "vision": dict(self._hotkey_status["vision"]),
            }

    def _on_main_hotkey_trigger(self) -> None:
        if self._exiting:
            return
        threading.Thread(
            target=self.controller.toggle_panel,
            kwargs={"focus_chat": True, "from_mascot_click": False},
            daemon=True,
        ).start()

    def _on_vision_hotkey_trigger(self) -> None:
        if self._exiting:
            return
        threading.Thread(
            target=self.controller.trigger_vision_snip,
            kwargs={"mode": "region"},
            daemon=True,
        ).start()

    def _register_main_hotkey_locked(self, preset_id: str) -> dict[str, Any]:
        preset = resolve_hotkey_preset(preset_id)
        if self.win32_hotkey is not None:
            try:
                self.win32_hotkey.stop()
            except Exception:
                pass
            self.win32_hotkey = None
        if self.hotkey_listener is not None:
            try:
                self.hotkey_listener.stop()
            except Exception:
                pass
            self.hotkey_listener = None

        status = {
            "preset": preset["id"],
            "label": preset["label"],
            "keys": list(preset["keys"]),
            "is_custom": bool(preset.get("is_custom", False)),
            "active": False,
            "backend": "none",
            "conflict": False,
            "error": "",
        }

        if os.name == "nt":
            hotkey = Win32GlobalHotkey(
                self._on_main_hotkey_trigger,
                modifiers=int(preset["modifiers"]),
                vk=int(preset["vk"]),
                hotkey_id=0x5241,
            )
            if hotkey.start():
                self.win32_hotkey = hotkey
                status["active"] = True
                status["backend"] = "win32"
                logger.info("Global hotkey active (Win32 RegisterHotKey): %s", preset["label"])
                self._hotkey_status["main"] = status
                return status

            # 1409 = ERROR_HOTKEY_ALREADY_REGISTERED (e.g., PowerToys Run owns Alt+Space)
            if hotkey.last_error == 1409:
                status["conflict"] = True
                status["error"] = (
                    f"Shortcut {preset['label']} bentrok dengan aplikasi lain (mis. PowerToys Run). "
                    "Pilih kombinasi lain di Pengaturan atau buka Rainy lewat maskot/Tray."
                )
                logger.warning(
                    "Global hotkey conflict (%s, err=1409); continuing safely without crash.",
                    preset["label"],
                )
                self._hotkey_status["main"] = status
                return status

            logger.warning(
                "Win32 RegisterHotKey(%s) unavailable (err=%s); trying pynput fallback.",
                preset["label"],
                hotkey.last_error,
            )

        try:
            from pynput import keyboard as pynput_keyboard

            mapping = {combo: self._on_main_hotkey_trigger for combo in preset["pynput"]}
            if not self._hotkey_status["vision"].get("active"):
                mapping["<alt>+<shift>+s"] = self._on_vision_hotkey_trigger
            self.hotkey_listener = pynput_keyboard.GlobalHotKeys(mapping)
            self.hotkey_listener.daemon = True
            self.hotkey_listener.start()
            status["active"] = True
            status["backend"] = "pynput"
            logger.info("Global hotkey active (pynput fallback): %s", preset["label"])
        except Exception as exc:
            status["error"] = f"Shortcut global tidak aktif: {type(exc).__name__}"
            logger.warning("Global hotkey unavailable: %s", exc)

        self._hotkey_status["main"] = status
        return status

    def rebind_main_hotkey(self, preset_id: str) -> dict[str, Any]:
        with self._hotkey_lock:
            main_status = self._register_main_hotkey_locked(preset_id)
            if self.tray_icon is not None:
                try:
                    self.tray_icon.title = f"Rainy: Desktop AI Companion ({main_status['label']})"
                except Exception:
                    pass
        self.controller.notify_panel_window_state()
        return self.get_hotkey_status()

    def _start_hotkey_listener(self) -> None:
        with self._hotkey_lock:
            if os.name == "nt":
                vision_hk = Win32GlobalHotkey(
                    self._on_vision_hotkey_trigger,
                    modifiers=0x0001 | 0x0004 | 0x4000,  # MOD_ALT | MOD_SHIFT | MOD_NOREPEAT
                    vk=0x53,  # 'S'
                    hotkey_id=0x5256,
                )
                if vision_hk.start():
                    self.win32_vision_hotkey = vision_hk
                    self._hotkey_status["vision"] = {
                        "label": "Alt + Shift + S",
                        "active": True,
                        "conflict": False,
                        "error": "",
                    }
                    logger.info("Global hotkey active (Win32 RegisterHotKey): Alt + Shift + S (Rainy Vision)")
                elif vision_hk.last_error == 1409:
                    self._hotkey_status["vision"] = {
                        "label": "Alt + Shift + S",
                        "active": False,
                        "conflict": True,
                        "error": "Alt + Shift + S bentrok dengan aplikasi lain.",
                    }
                    logger.warning("Vision hotkey Alt+Shift+S conflict (err=1409); continuing safely.")

            saved_preset = str(get_all_settings().get("global_hotkey") or "alt+space")
            main_status = self._register_main_hotkey_locked(saved_preset)
            if self.tray_icon is not None:
                try:
                    self.tray_icon.title = f"Rainy: Desktop AI Companion ({main_status['label']})"
                except Exception:
                    pass

    def _start_system_tray(self) -> None:
        def on_open_panel(_icon, _item):
            self.controller.toggle_panel(focus_chat=False)

        def on_vision_snip(_icon, _item):
            threading.Thread(
                target=self.controller.trigger_vision_snip,
                kwargs={"mode": "region"},
                daemon=True,
            ).start()

        def on_toggle_mascot(_icon, _item):
            self.controller.toggle_mascot_visibility()

        def on_toggle_top(_icon, _item):
            self.controller.set_always_on_top(not self.controller.always_on_top)

        def on_toggle_autostart(_icon, _item):
            current = bool(get_autostart_status().get("enabled"))
            res = set_autostart(not current)
            if res.get("ok"):
                update_settings({"auto_start": bool(res.get("enabled"))})
                if self.tray_icon is not None:
                    try:
                        self.tray_icon.update_menu()
                    except Exception:
                        pass
                self.controller.notify_panel_window_state()

        def on_restart_backend(_icon, _item):
            def _worker():
                if self.backend.restart():
                    self.controller.reload_views()
                    logger.info("Backend restarted successfully.")

            threading.Thread(target=_worker, daemon=True).start()

        def on_quit(_icon, _item):
            self.shutdown()

        menu = pystray.Menu(
            pystray.MenuItem("Open Panel", on_open_panel, default=True),
            pystray.MenuItem("Tanya Layar (Alt+Shift+S)", on_vision_snip),
            pystray.MenuItem(
                "Show Rainy",
                on_toggle_mascot,
                checked=lambda _item: self.controller.mascot_visible,
            ),
            pystray.MenuItem(
                "Always on Top",
                on_toggle_top,
                checked=lambda _item: self.controller.always_on_top,
            ),
            pystray.MenuItem(
                "Start with Windows",
                on_toggle_autostart,
                checked=lambda _item: bool(get_autostart_status().get("enabled")),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Restart Backend", on_restart_backend),
            pystray.MenuItem("Quit", on_quit),
        )

        self.tray_icon = pystray.Icon(
            name="Rainy",
            icon=create_rainy_tray_icon(64),
            title="Rainy: Desktop AI Companion (Alt+Space)",
            menu=menu,
        )
        self.controller.set_tray_update_callback(self.tray_icon.update_menu)
        threading.Thread(
            target=self.tray_icon.run,
            name="RainyTrayThread",
            daemon=True,
        ).start()
        logger.info("System tray icon started.")

    def shutdown(self) -> None:
        if self._exiting:
            return
        self._exiting = True
        logger.info("Shutting down Rainy cleanly...")
        try:
            if self.win32_hotkey is not None:
                self.win32_hotkey.stop()
        except Exception:
            pass
        try:
            if self.win32_vision_hotkey is not None:
                self.win32_vision_hotkey.stop()
        except Exception:
            pass
        try:
            if self.hotkey_listener is not None:
                self.hotkey_listener.stop()
        except Exception:
            pass
        try:
            if self.tray_icon is not None:
                self.tray_icon.stop()
        except Exception:
            pass
        self.controller.destroy_all()
        self.backend.stop()

    def run(self) -> None:
        set_window_controller(self.controller)
        self.backend.start()
        logger.info("Local backend running at %s", SERVER_ORIGIN)

        # pywebview 6.x multiplies create_window(x, y) by monitor DPI scale,
        # so convert our physical coordinates into logical coordinates here.
        scale = get_dpi_scale_for_point(self.controller.mascot_x, self.controller.mascot_y)
        mascot_logical_x = int(round(self.controller.mascot_x / scale))
        mascot_logical_y = int(round(self.controller.mascot_y / scale))

        mascot_window = webview.create_window(
            title="Rainy",
            url=f"{SERVER_ORIGIN}/#/mascot",
            js_api=self.bridge,
            width=MASCOT_WIDTH,
            height=MASCOT_HEIGHT,
            min_size=(MASCOT_WIDTH, MASCOT_HEIGHT),
            x=mascot_logical_x,
            y=mascot_logical_y,
            resizable=False,
            frameless=True,
            easy_drag=False,
            transparent=True,
            shadow=False,
            on_top=self.controller.always_on_top,
            hidden=False,
            background_color="#000000",
        )

        lw, lh = PANEL_SIZE_PRESETS.get(self.controller.panel_size, (PANEL_WIDTH, PANEL_HEIGHT))
        phys_mw = int(round(MASCOT_WIDTH * scale))
        phys_mh = int(round(MASCOT_HEIGHT * scale))
        phys_pw = int(round(lw * scale))
        phys_ph = int(round(lh * scale))
        panel_phys_x, panel_phys_y = compute_panel_position(
            self.controller.mascot_x,
            self.controller.mascot_y,
            phys_mw,
            phys_mh,
            phys_pw,
            phys_ph,
        )
        panel_logical_x = int(round(panel_phys_x / scale))
        panel_logical_y = int(round(panel_phys_y / scale))

        panel_window = webview.create_window(
            title="Rainy Panel",
            url=f"{SERVER_ORIGIN}/#/panel",
            js_api=self.bridge,
            width=lw,
            height=lh,
            min_size=(lw, lh),
            x=panel_logical_x,
            y=panel_logical_y,
            resizable=False,
            frameless=True,
            easy_drag=False,
            transparent=True,
            shadow=False,
            on_top=True,
            hidden=True,
            background_color="#000000" if USE_WIN11_PANEL_DWM else "#788088",
        )

        phys_ow = int(round(OVERLAY_WIDTH * scale))
        phys_oh = int(round(OVERLAY_HEIGHT * scale))
        overlay_phys_x, overlay_phys_y = compute_overlay_pill_position(
            self.controller.mascot_x,
            self.controller.mascot_y,
            phys_mw,
            phys_mh,
            phys_ow,
            phys_oh,
        )
        overlay_logical_x = int(round(overlay_phys_x / scale))
        overlay_logical_y = int(round(overlay_phys_y / scale))

        overlay_window = webview.create_window(
            title="Rainy Overlay",
            url=f"{SERVER_ORIGIN}/#/overlay",
            js_api=self.bridge,
            width=OVERLAY_WIDTH,
            height=OVERLAY_HEIGHT,
            min_size=(OVERLAY_WIDTH, OVERLAY_HEIGHT),
            x=overlay_logical_x,
            y=overlay_logical_y,
            resizable=False,
            frameless=True,
            easy_drag=False,
            transparent=True,
            shadow=False,
            on_top=True,
            hidden=True,
            background_color="#000000",
        )

        self.controller.attach_windows(mascot_window, panel_window, overlay_window)

        # Apply ONLY in-place Win32/DWM styles (never WinForms ShowInTaskbar/TransparencyKey
        # which destroy & recreate the HWND and abort WebView2 initialization).
        mascot_window.events.before_show += lambda: self.controller.configure_mascot_native(
            apply_transparency=True
        )
        mascot_window.events.shown += lambda: (
            self.controller.configure_mascot_native(apply_transparency=True),
            self.controller._move_window_physical(
                mascot_window, self.controller.mascot_x, self.controller.mascot_y
            ),
        )
        mascot_window.events.loaded += self.controller.mark_mascot_loaded

        panel_window.events.before_show += lambda: self.controller.configure_panel_native(
            keep_hidden=True
        )
        panel_window.events.shown += lambda: self.controller.configure_panel_native(
            keep_hidden=not self.controller.panel_visible
        )
        panel_window.events.loaded += self.controller.mark_panel_loaded

        overlay_window.events.before_show += lambda: self.controller.configure_overlay_native(
            keep_hidden=True
        )
        overlay_window.events.shown += lambda: self.controller.configure_overlay_native(
            keep_hidden=not self.controller.overlay_visible
        )
        overlay_window.events.loaded += self.controller.mark_overlay_loaded

        def on_app_ready():
            self._start_system_tray()
            self._start_hotkey_listener()
            try:
                ensure_app_icon(force=False)
            except Exception:
                pass

            def _post_boot_trim():
                time.sleep(2.5)
                trim_process_memory()

            threading.Thread(target=_post_boot_trim, daemon=True).start()
            logger.info("Rainy v%s ready! Klik Rainy atau tekan Alt+Space.", APP_VERSION)

        try:
            webview.start(
                func=on_app_ready,
                gui="edgechromium",
                debug=False,
            )
        finally:
            self.shutdown()


def _wake_existing_instance() -> None:
    """Signal an already-running Rainy process to pop open its PanelWindow."""
    try:
        req = UrlRequest(
            f"{SERVER_ORIGIN}/api/window/show-panel",
            data=b'{"focus_chat": false}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=1.5):
            pass
    except Exception:
        pass


def main() -> None:
    mutex = SingleInstanceMutex()
    if not mutex.acquire():
        logger.info("Rainy is already running — waking existing window.")
        _wake_existing_instance()
        return

    runner = RainyAppRunner()

    def _handle_signal(_sig, _frame):
        runner.shutdown()

    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _handle_signal)
            except Exception:
                pass

    try:
        runner.run()
    finally:
        mutex.release()


if __name__ == "__main__":
    main()
