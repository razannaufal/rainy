"""FastAPI local server for Rainy (bound strictly to 127.0.0.1)."""

from __future__ import annotations

from contextlib import asynccontextmanager
import json
import os
from typing import Any, Protocol
import webbrowser

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
import psutil
from pydantic import BaseModel

from backend.agent import (
    AgentError,
    get_api_key_status,
    is_agent_thinking,
    is_ai_provider_ready,
    run_agent_turn,
    set_api_key_status,
    set_thinking_listener,
    stream_agent_reply,
    test_ai_provider_connection,
    validate_gemini_api_key,
)
from backend.config import (
    ACCENT_COLORS,
    AI_PERSONA_PRESETS,
    AI_PROVIDERS,
    APP_VERSION,
    DATA_DIR,
    DEFAULT_CITY,
    FRONTEND_DIST_DIR,
    GLOBAL_HOTKEY_MAP,
    GLOBAL_HOTKEY_PRESETS,
    HIDEABLE_TABS,
    HOME_WIDGET_KEYS,
    PANEL_SIZE_PRESETS,
    RAINY_HOST,
    RAINY_PORT,
    RECOMMENDED_GEMINI_MODELS,
    THEME_MODES,
    VALID_ACCENT_COLORS,
    VALID_AI_PERSONAS,
    get_gemini_key_source,
    has_gemini_api_key,
    has_openai_api_key,
    resolve_hotkey_preset,
    save_gemini_api_key,
    save_openai_api_key,
    validate_hotkey_spec,
)
from backend.secrets import redact_secrets
from backend.database import (
    clear_chat_history,
    get_all_settings,
    get_chat_history,
    get_gemini_usage_summary,
    get_setting,
    init_db,
    reset_gemini_usage,
    update_settings,
)
from backend.startup import (
    create_windows_shortcut,
    get_autostart_status,
    set_autostart,
)
from backend.state_engine import VALID_STATES, evaluate_mascot_state
from backend.tools.care import (
    acknowledge_nudge,
    build_daily_briefing,
    evaluate_micro_care,
    get_fullscreen_quiet_state,
)
from backend.tools.clipboard import (
    clear_unpinned_clipboard,
    copy_clipboard_item,
    delete_clipboard_item,
    list_clipboard_items,
    set_clipboard_enabled,
    start_clipboard_monitor,
    stop_clipboard_monitor,
    toggle_pin_clipboard,
    write_system_clipboard_text,
)
from backend.tools.agent_tools import TOOL_REGISTRY, get_tool_catalog
from backend.tools.launcher import (
    launch_app_by_id,
    launch_app_by_name,
    normalize_custom_macros,
    query_command_palette,
)
from backend.tools.music import (
    AUDIO_MIME_TYPES,
    add_music_files,
    add_music_folder,
    control_system_media,
    extract_local_artwork_bytes,
    fetch_lyrics,
    get_artist_profile,
    get_cached_smtc_artwork,
    get_local_track_path,
    get_system_now_playing,
    pick_local_music_dialog,
    remove_music_file,
    remove_music_folder,
    scan_local_music_library,
    search_songs,
)
from backend.tools.network import (
    cancel_cloudflare_speedtest,
    get_last_speedtest,
    get_network_status,
    run_cloudflare_speedtest,
)
from backend.tools.news import (
    fetch_news,
    is_safe_public_http_url,
    normalize_custom_rss_feeds,
)
from backend.tools.notes import (
    convert_note_to_todos,
    create_note,
    delete_note,
    list_notes,
    update_note,
)
from backend.tools.prayer import (
    fetch_prayer_sync,
    get_prayer_snapshot,
    trigger_prayer_refresh_async,
)
from backend.tools.stocks import (
    WATCHLIST_PRESETS,
    fetch_tech_stocks,
    normalize_watchlist,
)
from backend.tools.system_info import get_lightweight_telemetry, get_system_health
from backend.tools.todos import (
    add_todo,
    clear_completed_todos,
    delete_todo,
    get_active_todo_count,
    list_todos,
    toggle_todo,
    update_todo,
)
from backend.tools.vision import capture_vision, delete_vision_image
from backend.tools.weather import (
    detect_city_by_ip,
    fetch_weather_sync,
    get_weather_snapshot,
    trigger_weather_refresh_async,
)


class WindowControllerProtocol(Protocol):
    """Protocol implemented by main.py's pywebview dual-window controller."""

    def toggle_panel(self, focus_chat: bool = False) -> dict[str, Any]: ...
    def show_panel(self, focus_chat: bool = False) -> dict[str, Any]: ...
    def hide_panel(self, force: bool = False) -> dict[str, Any]: ...
    def move_mascot(
        self,
        *,
        x: int | None = None,
        y: int | None = None,
        dx: int | None = None,
        dy: int | None = None,
        save: bool = False,
    ) -> dict[str, Any]: ...
    def reset_mascot_position(self) -> dict[str, Any]: ...
    def set_always_on_top(self, enabled: bool) -> dict[str, Any]: ...
    def set_panel_pinned(self, pinned: bool) -> dict[str, Any]: ...
    def set_panel_size(self, size_id: str) -> dict[str, Any]: ...
    def notify_overlay_theme(self, theme_mode: str, accent_color: str) -> None: ...
    def set_mascot_visibility(self, visible: bool) -> dict[str, Any]: ...
    def toggle_mascot_visibility(self) -> dict[str, Any]: ...
    def set_mascot_dock_edge(self, edge: str) -> dict[str, Any]: ...
    def notify_mascot_state(self, state: str = "") -> None: ...
    def get_window_state(self) -> dict[str, Any]: ...
    def rebind_main_hotkey(self, preset_id: str) -> dict[str, Any]: ...
    def get_hotkey_status(self) -> dict[str, Any]: ...
    def sync_overlay_config(self) -> None: ...
    def set_overlay_visible(self, visible: bool, interactive: bool = False) -> bool: ...


_window_controller: WindowControllerProtocol | None = None


def set_window_controller(controller: WindowControllerProtocol | None) -> None:
    """Attach the live pywebview dual-window controller from main.py."""
    global _window_controller
    _window_controller = controller


def _on_agent_thinking_changed(thinking: bool) -> None:
    """Sync floating MascotWindow immediately whenever Gemini starts or finishes thinking."""
    if _window_controller is None:
        return
    if thinking:
        _window_controller.notify_mascot_state("thinking")
        return
    try:
        light = get_lightweight_telemetry()
        settings = get_all_settings()
        city = str(settings.get("city") or DEFAULT_CITY)
        weather = get_weather_snapshot(city)
        prayer = get_prayer_snapshot(city)
        mascot = _evaluate_live_mascot(light, settings, weather, prayer)
        _window_controller.notify_mascot_state(mascot["state"])
    except Exception:
        _window_controller.notify_mascot_state("")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    set_thinking_listener(_on_agent_thinking_changed)
    start_clipboard_monitor()
    city = str(get_setting("city", DEFAULT_CITY) or DEFAULT_CITY)
    trigger_weather_refresh_async(city, force_refresh=False)
    trigger_prayer_refresh_async(city, force_refresh=False)
    yield
    stop_clipboard_monitor()
    set_thinking_listener(None)


app = FastAPI(
    title="Rainy Local Backend",
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        f"http://{RAINY_HOST}:{RAINY_PORT}",
        f"http://localhost:{RAINY_PORT}",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def no_cache_api_headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/api/"):
        if path.startswith("/api/music/local/stream/"):
            return response
        if path.startswith("/api/music/artwork") or path.startswith("/api/music/local/artwork/"):
            response.headers["Cache-Control"] = "public, max-age=600"
            return response
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return response


# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------


class MoveMascotRequest(BaseModel):
    x: int | None = None
    y: int | None = None
    dx: int | None = None
    dy: int | None = None
    save: bool = False


class TogglePanelRequest(BaseModel):
    focus_chat: bool = False


class HidePanelRequest(BaseModel):
    force: bool = False


class MascotVisibilityRequest(BaseModel):
    visible: bool | None = None


class DockMascotRequest(BaseModel):
    edge: str = ""


class SettingsUpdateRequest(BaseModel):
    city: str | None = None
    always_on_top: bool | None = None
    panel_pinned: bool | None = None
    mascot_dock_edge: str | None = None
    primary_model: str | None = None
    fallback_model: str | None = None
    global_hotkey: str | None = None
    auto_start: bool | None = None
    state_override: str | None = None
    clipboard_enabled: bool | None = None
    care_prayer_enabled: bool | None = None
    care_eye_break_minutes: int | None = None
    care_hardware_enabled: bool | None = None
    care_fullscreen_quiet: bool | None = None
    floating_lyrics_enabled: bool | None = None
    # Tahap A: Appearance & Layout
    theme_mode: str | None = None
    accent_color: str | None = None
    panel_size: str | None = None
    hidden_tabs: list[str] | None = None
    home_widgets: dict[str, bool] | None = None
    # Tahap B: Watchlist, RSS, Pomodoro, Hardware Thresholds & Custom Sound Presets
    stock_watchlist: list[dict[str, Any]] | None = None
    custom_rss_feeds: list[dict[str, Any]] | None = None
    include_default_rss: bool | None = None
    pomodoro_focus_min: int | None = None
    pomodoro_short_min: int | None = None
    pomodoro_long_min: int | None = None
    threshold_cpu_temp: int | None = None
    threshold_gpu_temp: int | None = None
    threshold_ram_percent: int | None = None
    threshold_battery_low: int | None = None
    custom_sound_presets: list[dict[str, Any]] | None = None
    # Tahap C: AI Provider, Persona, Per-Tool Controls & Custom Workflows
    ai_provider: str | None = None
    ollama_base_url: str | None = None
    ollama_model: str | None = None
    openai_base_url: str | None = None
    openai_model: str | None = None
    ai_persona_preset: str | None = None
    ai_custom_prompt: str | None = None
    ai_language: str | None = None
    ai_disabled_tools: list[str] | None = None
    custom_macros: list[dict[str, Any]] | None = None


class OpenAiKeyRequest(BaseModel):
    api_key: str = ""


class AiProviderTestRequest(BaseModel):
    provider: str = "ollama"
    base_url: str = ""
    api_key: str = ""


class MacroRunStepRequest(BaseModel):
    step: dict[str, Any]


class CareAckRequest(BaseModel):
    nudge_id: str = ""
    reset_eye_break: bool = False


class OverlayLyricRequest(BaseModel):
    active: bool = False
    line: str = ""
    title: str = ""
    artist: str = ""
    source: str = "local"


_OVERLAY_LYRIC_STATE: dict[str, Any] = {
    "active": False,
    "line": "",
    "title": "",
    "artist": "",
    "source": "",
    "ts": 0.0,
}


class TestStateRequest(BaseModel):
    state: str = ""


class TodoCreateRequest(BaseModel):
    title: str
    priority: str = "medium"
    due_time: str | None = None


class TodoUpdateRequest(BaseModel):
    title: str | None = None
    priority: str | None = None
    due_time: str | None = None
    is_done: bool | None = None


class OpenUrlRequest(BaseModel):
    url: str


class ChatMessageRequest(BaseModel):
    message: str = ""
    image_token: str | None = None


class PaletteLaunchRequest(BaseModel):
    entry_id: str


class ClipboardCopyTextRequest(BaseModel):
    text: str


class ClipboardToggleRequest(BaseModel):
    enabled: bool


class NoteCreateRequest(BaseModel):
    title: str = ""
    content: str = ""
    is_pinned: bool = False


class NoteUpdateRequest(BaseModel):
    title: str | None = None
    content: str | None = None
    is_pinned: bool | None = None


class NoteToTodosRequest(BaseModel):
    priority: str = "medium"


class VisionCaptureRequest(BaseModel):
    mode: str = "region"


class ApiKeyUpdateRequest(BaseModel):
    api_key: str
    allow_unverified_offline: bool = False


class AutoStartRequest(BaseModel):
    enabled: bool


class ShortcutRequest(BaseModel):
    location: str = "desktop"


class MusicControlRequest(BaseModel):
    action: str
    session_id: str | None = None
    position_sec: float | None = None


class MusicFolderRequest(BaseModel):
    path: str


class MusicFilesRequest(BaseModel):
    paths: list[str]


class MusicPickRequest(BaseModel):
    mode: str = "folder"


def _get_rainy_rss_mb() -> float:
    try:
        rss = psutil.Process(os.getpid()).memory_info().rss
        return round(rss / (1024 * 1024), 1)
    except Exception:
        return 0.0


def _default_hotkey_status(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    if _window_controller is not None:
        return _window_controller.get_hotkey_status()
    st = settings if settings is not None else get_all_settings()
    preset = resolve_hotkey_preset(str(st.get("global_hotkey") or "alt+space"))
    return {
        "main": {
            "preset": preset["id"],
            "label": preset["label"],
            "keys": list(preset["keys"]),
            "is_custom": bool(preset.get("is_custom", False)),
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


def _public_hotkey_presets() -> list[dict[str, Any]]:
    return [
        {"id": item["id"], "label": item["label"], "keys": list(item["keys"])}
        for item in GLOBAL_HOTKEY_PRESETS
    ]


def _evaluate_live_mascot(
    telemetry: dict[str, Any],
    settings: dict[str, Any],
    weather: dict[str, Any] | None,
    prayer: dict[str, Any] | None,
) -> dict[str, Any]:
    weather_code = (
        weather.get("weather_code")
        if weather and weather.get("available")
        else None
    )
    weather_condition = (
        weather.get("condition")
        if weather and weather.get("available")
        else None
    )
    next_prayer_minutes = (
        (prayer.get("next_prayer") or {}).get("minutes_until")
        if prayer and prayer.get("available")
        else None
    )
    return evaluate_mascot_state(
        telemetry,
        is_thinking=is_agent_thinking(),
        weather_code=weather_code,
        weather_condition=weather_condition,
        next_prayer_minutes=next_prayer_minutes,
        override_state=settings.get("state_override", ""),
        thresholds={
            "cpu_temp": settings.get("threshold_cpu_temp", 85),
            "gpu_temp": settings.get("threshold_gpu_temp", 80),
            "ram_percent": settings.get("threshold_ram_percent", 92),
            "battery_low": settings.get("threshold_battery_low", 20),
        },
    )


# ---------------------------------------------------------------------------
# Core Health & Dashboard Telemetry Endpoints (Zero-Token Local)
# ---------------------------------------------------------------------------


@app.get("/api/health")
def api_health() -> dict[str, Any]:
    settings = get_all_settings()
    autostart = get_autostart_status()
    return {
        "status": "ok",
        "app": "rainy",
        "version": APP_VERSION,
        "phase": 5,
        "host": RAINY_HOST,
        "port": RAINY_PORT,
        "has_gemini_api_key": has_gemini_api_key(),
        "api_key_status": get_api_key_status(),
        "key_source": get_gemini_key_source(),
        "primary_model": settings.get("primary_model"),
        "fallback_model": settings.get("fallback_model"),
        "is_thinking": is_agent_thinking(),
        "rainy_rss_mb": _get_rainy_rss_mb(),
        "autostart_enabled": bool(autostart.get("enabled")),
        "hotkey_status": _default_hotkey_status(settings),
        "desktop_shell_attached": _window_controller is not None,
    }


@app.get("/api/dashboard/telemetry")
def api_dashboard_telemetry(
    include_processes: bool = Query(default=False),
) -> dict[str, Any]:
    health = get_system_health(include_top_processes=include_processes)
    network = get_network_status()
    settings = get_all_settings()
    city = str(settings.get("city") or DEFAULT_CITY)
    weather = get_weather_snapshot(city)
    prayer = get_prayer_snapshot(city)
    mascot = _evaluate_live_mascot(health, settings, weather, prayer)
    return {
        **health,
        "network": network,
        "last_speedtest": get_last_speedtest(),
        "weather": weather,
        "prayer": prayer,
        "active_todos": get_active_todo_count(),
        "mascot": mascot,
    }


@app.get("/api/dashboard/ambient")
def api_dashboard_ambient() -> dict[str, Any]:
    """Lightweight ambient & mascot state endpoint (safe for idle polling)."""
    light = get_lightweight_telemetry()
    settings = get_all_settings()
    city = str(settings.get("city") or DEFAULT_CITY)
    weather = get_weather_snapshot(city)
    prayer = get_prayer_snapshot(city)
    mascot = _evaluate_live_mascot(light, settings, weather, prayer)

    battery = light.get("battery") or {}
    gpu = light.get("gpu") or {}
    cpu = light.get("cpu") or {}
    ram = light.get("ram") or {}
    next_prayer = (prayer.get("next_prayer") or {}) if prayer and prayer.get("available") else {}
    care_info = evaluate_micro_care(light, prayer, settings)

    return {
        "phase": 6,
        "city": city,
        "mascot": mascot,
        "weather": weather,
        "prayer": prayer,
        "care": care_info,
        "floating_lyrics_enabled": bool(settings.get("floating_lyrics_enabled", False)),
        "active_todos": get_active_todo_count(),
        "quick_peek": {
            "cpu_percent": cpu.get("percent"),
            "ram_percent": ram.get("percent"),
            "gpu_temp_c": gpu.get("temp_c") if gpu.get("available") else None,
            "battery_available": bool(battery.get("available")),
            "battery_percent": battery.get("percent"),
            "is_charging": bool(battery.get("is_charging")),
            "weather_temp_c": weather.get("temp_c") if weather and weather.get("available") else None,
            "next_prayer_label": next_prayer.get("quick_peek_label"),
        },
        "window": (
            _window_controller.get_window_state()
            if _window_controller is not None
            else {
                "panel_visible": True,
                "mascot_visible": True,
                "always_on_top": bool(settings.get("always_on_top", True)),
                "panel_pinned": bool(settings.get("panel_pinned", False)),
                "dock_edge": str(settings.get("mascot_dock_edge") or ""),
                "hotkey_status": _default_hotkey_status(settings),
            }
        ),
    }


# ---------------------------------------------------------------------------
# Phase 2 Ambient Endpoints: Weather, Prayer, To-Do, RSS News & Speedtest
# ---------------------------------------------------------------------------


@app.get("/api/briefing")
def api_get_daily_briefing(city: str | None = Query(default=None)) -> dict[str, Any]:
    return build_daily_briefing(city=city)


@app.get("/api/care/status")
def api_care_status() -> dict[str, Any]:
    light = get_lightweight_telemetry()
    settings = get_all_settings()
    city = str(settings.get("city") or DEFAULT_CITY)
    prayer = get_prayer_snapshot(city)
    return evaluate_micro_care(light, prayer, settings)


@app.post("/api/care/ack")
def api_care_ack(payload: CareAckRequest | None = None) -> dict[str, Any]:
    nid = payload.nudge_id if payload else ""
    reset_eye = bool(payload.reset_eye_break) if payload else False
    return acknowledge_nudge(nid, reset_eye_break=reset_eye)


@app.post("/api/overlay/lyric")
def api_push_overlay_lyric(payload: OverlayLyricRequest) -> dict[str, Any]:
    import time as _t

    _OVERLAY_LYRIC_STATE.update(
        {
            "active": bool(payload.active and (payload.line or "").strip()),
            "line": (payload.line or "").strip()[:220],
            "title": (payload.title or "").strip()[:120],
            "artist": (payload.artist or "").strip()[:120],
            "source": (payload.source or "").strip()[:24],
            "ts": _t.monotonic(),
        }
    )
    return {"ok": True}


@app.get("/api/overlay/state")
def api_overlay_state() -> dict[str, Any]:
    import time as _t

    settings = get_all_settings()
    quiet = get_fullscreen_quiet_state()
    win_state = (
        _window_controller.get_window_state()
        if _window_controller is not None
        else {"panel_visible": False, "mascot_visible": True}
    )
    fresh_local = (
        bool(_OVERLAY_LYRIC_STATE["active"])
        and (_t.monotonic() - float(_OVERLAY_LYRIC_STATE["ts"] or 0.0)) < 6.0
    )
    light = get_lightweight_telemetry()
    city = str(settings.get("city") or DEFAULT_CITY)
    prayer = get_prayer_snapshot(city)
    care_info = evaluate_micro_care(light, prayer, settings)
    return {
        "floating_lyrics_enabled": bool(settings.get("floating_lyrics_enabled", False)),
        "panel_visible": bool(win_state.get("panel_visible", False)),
        "mascot_visible": bool(win_state.get("mascot_visible", True)),
        "fullscreen_quiet": bool(settings.get("care_fullscreen_quiet", True) and quiet.get("is_quiet")),
        "local_lyric": dict(_OVERLAY_LYRIC_STATE) if fresh_local else None,
        "care_nudge": care_info.get("active_nudge"),
    }


@app.get("/api/location/detect")
def api_detect_location(apply: bool = Query(default=False)) -> dict[str, Any]:
    res = detect_city_by_ip()
    if apply and res.get("ok") and res.get("city"):
        city = str(res["city"]).strip()
        update_settings({"city": city, "city_auto_detected": True})
        trigger_weather_refresh_async(city, force_refresh=True)
        trigger_prayer_refresh_async(city, force_refresh=True)
        res["applied"] = True
    return res


@app.get("/api/weather")
def api_get_weather(
    city: str | None = Query(default=None),
    refresh: bool = Query(default=False),
) -> dict[str, Any]:
    target_city = (city or str(get_setting("city", DEFAULT_CITY) or DEFAULT_CITY)).strip() or DEFAULT_CITY
    return fetch_weather_sync(target_city, force_refresh=refresh)


@app.get("/api/prayer")
def api_get_prayer(
    city: str | None = Query(default=None),
    refresh: bool = Query(default=False),
) -> dict[str, Any]:
    target_city = (city or str(get_setting("city", DEFAULT_CITY) or DEFAULT_CITY)).strip() or DEFAULT_CITY
    return fetch_prayer_sync(target_city, force_refresh=refresh)


@app.get("/api/todos")
def api_list_todos(include_done: bool = Query(default=True)) -> dict[str, Any]:
    return list_todos(include_done=include_done)


@app.post("/api/todos")
def api_create_todo(payload: TodoCreateRequest) -> dict[str, Any]:
    try:
        item = add_todo(
            payload.title,
            priority=payload.priority,
            due_time=payload.due_time,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"item": item, **list_todos(include_done=True)}


@app.delete("/api/todos/completed")
def api_clear_completed_todos() -> dict[str, Any]:
    removed = clear_completed_todos()
    return {"removed": removed, **list_todos(include_done=True)}


@app.patch("/api/todos/{todo_id}")
def api_update_todo(todo_id: int, payload: TodoUpdateRequest) -> dict[str, Any]:
    try:
        item = update_todo(
            todo_id,
            title=payload.title,
            priority=payload.priority,
            due_time=payload.due_time,
            is_done=payload.is_done,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail="Tugas tidak ditemukan")
    return {"item": item, **list_todos(include_done=True)}


@app.post("/api/todos/{todo_id}/toggle")
def api_toggle_todo(todo_id: int) -> dict[str, Any]:
    item = toggle_todo(todo_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Tugas tidak ditemukan")
    return {"item": item, **list_todos(include_done=True)}


@app.delete("/api/todos/{todo_id}")
def api_delete_todo(todo_id: int) -> dict[str, Any]:
    ok = delete_todo(todo_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Tugas tidak ditemukan")
    return {"deleted": True, **list_todos(include_done=True)}


@app.get("/api/news")
def api_get_news(
    category: str = Query(default="tech"),
    refresh: bool = Query(default=False),
) -> dict[str, Any]:
    return fetch_news(category, force_refresh=refresh)


@app.get("/api/stocks")
def api_get_tech_stocks(
    refresh: bool = Query(default=False),
) -> dict[str, Any]:
    return fetch_tech_stocks(force_refresh=refresh)


@app.get("/api/network/speedtest/last")
def api_last_speedtest() -> dict[str, Any]:
    return {"speedtest": get_last_speedtest()}


@app.post("/api/network/speedtest")
def api_run_speedtest() -> dict[str, Any]:
    return run_cloudflare_speedtest()


@app.post("/api/network/speedtest/cancel")
def api_cancel_speedtest() -> dict[str, Any]:
    return {"ok": cancel_cloudflare_speedtest()}


@app.post("/api/open-url")
def api_open_url(payload: OpenUrlRequest) -> dict[str, Any]:
    url = (payload.url or "").strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        raise HTTPException(status_code=400, detail="Hanya URL http/https yang diizinkan")
    try:
        webbrowser.open(url)
        return {"ok": True}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Music Player Endpoints: Windows SMTC, Synced Lyrics, Search, Artist & Local
# ---------------------------------------------------------------------------


@app.get("/api/music/now-playing")
def api_music_now_playing(
    session_id: str | None = Query(default=None),
    allow_paused: bool = Query(default=False),
) -> dict[str, Any]:
    return get_system_now_playing(session_id=session_id, allow_paused=allow_paused)


@app.get("/api/music/artwork")
def api_music_artwork(
    session: str | None = Query(default=None),
) -> Response:
    art = get_cached_smtc_artwork(session_id=session)
    if art is None:
        raise HTTPException(status_code=404, detail="Artwork tidak tersedia")
    raw_bytes, mime = art
    return Response(content=raw_bytes, media_type=mime)


@app.post("/api/music/control")
def api_music_control(payload: MusicControlRequest) -> dict[str, Any]:
    return control_system_media(
        payload.action,
        session_id=payload.session_id,
        position_sec=payload.position_sec,
    )


@app.get("/api/music/lyrics")
def api_music_lyrics(
    title: str = Query(default=""),
    artist: str = Query(default=""),
    album: str = Query(default=""),
    duration: float | None = Query(default=None),
    local_track_id: str | None = Query(default=None),
    candidate_id: int | None = Query(default=None),
    refresh: bool = Query(default=False),
    manual: bool = Query(default=False),
) -> dict[str, Any]:
    return fetch_lyrics(
        title,
        artist,
        album=album,
        duration_sec=duration,
        local_track_id=local_track_id,
        candidate_id=candidate_id,
        force_refresh=refresh,
        manual=manual,
    )


@app.get("/api/music/search")
def api_music_search(
    q: str = Query(default=""),
    limit: int = Query(default=12, ge=1, le=25),
) -> dict[str, Any]:
    return search_songs(q, limit=limit)


@app.get("/api/music/artist")
def api_music_artist(
    name: str = Query(default=""),
    artist_id: str | None = Query(default=None),
) -> dict[str, Any]:
    return get_artist_profile(name, artist_id=artist_id)


@app.get("/api/music/local/library")
def api_music_local_library() -> dict[str, Any]:
    return scan_local_music_library()


@app.post("/api/music/local/folders")
def api_music_add_folder(payload: MusicFolderRequest) -> dict[str, Any]:
    try:
        return add_music_folder(payload.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/music/local/folders")
def api_music_remove_folder(path: str = Query(...)) -> dict[str, Any]:
    return remove_music_folder(path)


@app.post("/api/music/local/files")
def api_music_add_files(payload: MusicFilesRequest) -> dict[str, Any]:
    return add_music_files(payload.paths)


@app.delete("/api/music/local/files/{track_id}")
def api_music_remove_file(track_id: str) -> dict[str, Any]:
    return remove_music_file(track_id)


@app.post("/api/music/local/pick")
def api_music_pick_local(payload: MusicPickRequest) -> dict[str, Any]:
    return pick_local_music_dialog(payload.mode)


@app.get("/api/music/local/stream/{track_id}")
def api_music_local_stream(track_id: str):
    path = get_local_track_path(track_id)
    if path is None:
        raise HTTPException(status_code=404, detail="File lagu tidak ditemukan")
    mime = AUDIO_MIME_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(str(path), media_type=mime)


@app.get("/api/music/local/artwork/{track_id}")
def api_music_local_artwork(track_id: str) -> Response:
    art = extract_local_artwork_bytes(track_id)
    if art is None:
        raise HTTPException(status_code=404, detail="Cover album tidak ditemukan")
    raw_bytes, mime = art
    return Response(content=raw_bytes, media_type=mime)


# ---------------------------------------------------------------------------
# Phase 3: Gemini AI Agent Chat & SSE Streaming Endpoints
# ---------------------------------------------------------------------------


def _format_sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/api/chat/history")
def api_get_chat_history(limit: int = Query(default=60, ge=1, le=200)) -> dict[str, Any]:
    settings = get_all_settings()
    return {
        "messages": get_chat_history(limit=limit),
        "has_gemini_api_key": has_gemini_api_key(),
        "primary_model": settings.get("primary_model"),
        "fallback_model": settings.get("fallback_model"),
        "is_thinking": is_agent_thinking(),
    }


@app.delete("/api/chat/history")
def api_clear_chat_history() -> dict[str, Any]:
    cleared = clear_chat_history()
    return {"cleared": cleared, "messages": []}


@app.post("/api/chat")
def api_chat_sync(payload: ChatMessageRequest) -> dict[str, Any]:
    try:
        return run_agent_turn(payload.message, image_token=payload.image_token)
    except AgentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@app.post("/api/chat/stream")
def api_chat_stream(payload: ChatMessageRequest):
    def _event_generator():
        try:
            for event_name, event_data in stream_agent_reply(
                payload.message, image_token=payload.image_token
            ):
                yield _format_sse(event_name, event_data)
        except AgentError as exc:
            yield _format_sse("error", {"detail": redact_secrets(exc.message), "code": exc.code})
        except Exception as exc:
            yield _format_sse(
                "error",
                {"detail": f"Terjadi kesalahan: {redact_secrets(str(exc))}", "code": "unexpected"},
            )

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Phase 5: Command Palette, Smart Clipboard, Scratchpad Notes & Rainy Vision
# ---------------------------------------------------------------------------


@app.get("/api/palette/query")
def api_palette_query(q: str = Query(default="")) -> dict[str, Any]:
    result = query_command_palette(q)
    clean_q = (q or "").strip()
    clip_hits: list[dict[str, Any]] = []
    if len(clean_q) >= 2 and not clean_q.startswith("/") and not clean_q.startswith("="):
        clip_res = list_clipboard_items(query=clean_q, limit=3)
        clip_hits = clip_res.get("items") or []
    result["clipboard"] = clip_hits
    return result


@app.post("/api/palette/launch")
def api_palette_launch(payload: PaletteLaunchRequest) -> dict[str, Any]:
    res = launch_app_by_id(payload.entry_id)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error") or "Gagal membuka aplikasi")
    return res


@app.post("/api/palette/copy")
def api_palette_copy(payload: ClipboardCopyTextRequest) -> dict[str, Any]:
    ok = write_system_clipboard_text(payload.text)
    return {"ok": ok}


@app.post("/api/macros/run-step")
def api_run_macro_step(payload: MacroRunStepRequest) -> dict[str, Any]:
    """Execute one safe server-side step of a user custom workflow (/macro)."""
    step = payload.step if isinstance(payload.step, dict) else {}
    stype = str(step.get("type") or "").strip().lower()
    if stype == "launch_app":
        app_name = str(step.get("app_name") or "").strip()
        if not app_name:
            raise HTTPException(status_code=400, detail="Nama aplikasi kosong.")
        res = launch_app_by_name(app_name)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res.get("error") or "Aplikasi tidak ditemukan.")
        return res
    if stype == "open_url":
        url = str(step.get("url") or "").strip()
        if not (url.startswith("http://") or url.startswith("https://")):
            raise HTTPException(status_code=400, detail="URL macro harus diawali http:// atau https://.")
        webbrowser.open(url, new=2)
        return {"ok": True, "opened": url}
    if stype == "music":
        act = str(step.get("action") or "play_pause").strip().lower()
        res = control_system_media(act)
        return {"ok": bool(res.get("ok")), "detail": res.get("error") or act}
    raise HTTPException(status_code=400, detail=f"Tipe langkah macro '{stype}' tidak didukung di server.")


@app.get("/api/clipboard")
def api_get_clipboard(
    q: str = Query(default=""),
    type: str = Query(default=""),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    return list_clipboard_items(query=q, content_type=type, limit=limit)


@app.post("/api/clipboard/toggle")
def api_toggle_clipboard(payload: ClipboardToggleRequest) -> dict[str, Any]:
    enabled = set_clipboard_enabled(payload.enabled)
    return {"ok": True, "enabled": enabled}


@app.post("/api/clipboard/copy/{item_id}")
def api_copy_clipboard_item(item_id: int) -> dict[str, Any]:
    res = copy_clipboard_item(item_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error") or "Item tidak ditemukan")
    return res


@app.post("/api/clipboard/{item_id}/pin")
def api_pin_clipboard_item(item_id: int) -> dict[str, Any]:
    item = toggle_pin_clipboard(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item clipboard tidak ditemukan")
    return {"ok": True, "item": item}


@app.delete("/api/clipboard/unpinned")
def api_clear_unpinned_clipboard() -> dict[str, Any]:
    deleted = clear_unpinned_clipboard()
    return {"ok": True, "deleted": deleted, **list_clipboard_items()}


@app.delete("/api/clipboard/{item_id}")
def api_delete_clipboard_item(item_id: int) -> dict[str, Any]:
    ok = delete_clipboard_item(item_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Item clipboard tidak ditemukan")
    return {"ok": True, "deleted_id": item_id}


@app.get("/api/notes")
def api_list_notes(q: str = Query(default="")) -> dict[str, Any]:
    return list_notes(query=q)


@app.post("/api/notes")
def api_create_note(payload: NoteCreateRequest) -> dict[str, Any]:
    item = create_note(title=payload.title, content=payload.content, is_pinned=payload.is_pinned)
    return {"ok": True, "item": item, **list_notes()}


@app.patch("/api/notes/{note_id}")
def api_update_note(note_id: int, payload: NoteUpdateRequest) -> dict[str, Any]:
    updated = update_note(
        note_id,
        title=payload.title,
        content=payload.content,
        is_pinned=payload.is_pinned,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Catatan tidak ditemukan")
    return {"ok": True, "item": updated}


@app.delete("/api/notes/{note_id}")
def api_delete_note(note_id: int) -> dict[str, Any]:
    ok = delete_note(note_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Catatan tidak ditemukan")
    return {"ok": True, "deleted_id": note_id, **list_notes()}


@app.post("/api/notes/{note_id}/to-todos")
def api_note_to_todos(note_id: int, payload: NoteToTodosRequest | None = None) -> dict[str, Any]:
    prio = payload.priority if payload else "medium"
    res = convert_note_to_todos(note_id, priority=prio)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error") or "Gagal mengonversi catatan")
    return res


@app.post("/api/vision/capture")
def api_vision_capture(payload: VisionCaptureRequest | None = None) -> dict[str, Any]:
    mode = (payload.mode if payload else "region") or "region"
    ctrl = _window_controller
    was_visible = False

    def _before() -> None:
        nonlocal was_visible
        if ctrl is not None:
            st = ctrl.get_window_state()
            was_visible = bool(st.get("panel_visible"))
            if was_visible:
                ctrl.hide_panel(force=True)

    def _after() -> None:
        if ctrl is not None and (was_visible or mode != "clipboard"):
            ctrl.show_panel(focus_chat=True)

    return capture_vision(
        mode=mode,
        before_capture=_before if mode != "clipboard" else None,
        after_capture=_after if mode != "clipboard" else None,
    )


@app.delete("/api/vision/{token}")
def api_vision_delete(token: str) -> dict[str, Any]:
    return {"ok": delete_vision_image(token)}


@app.get("/api/gemini/usage")
def api_gemini_usage() -> dict[str, Any]:
    return get_gemini_usage_summary()


@app.delete("/api/gemini/usage")
def api_reset_gemini_usage() -> dict[str, Any]:
    deleted = reset_gemini_usage()
    return {"ok": True, "deleted": deleted, "usage": get_gemini_usage_summary()}


@app.post("/api/settings/api-key")
def api_save_gemini_key(payload: ApiKeyUpdateRequest) -> dict[str, Any]:
    clean = (payload.api_key or "").strip()
    if not clean:
        raise HTTPException(status_code=400, detail="API Key tidak boleh kosong.")

    check = validate_gemini_api_key(clean)
    status = str(check.get("status") or "invalid")

    if status == "valid":
        configured = save_gemini_api_key(clean)
        key_status = set_api_key_status("valid", str(check.get("detail") or ""))
        return {
            "ok": True,
            "saved": True,
            "status": "valid",
            "label": key_status["label"],
            "detail": check.get("detail") or "API Key Gemini terverifikasi dan disimpan aman.",
            "has_gemini_api_key": configured,
            "key_source": get_gemini_key_source(),
            "api_key_status": key_status,
        }

    if status == "offline":
        if payload.allow_unverified_offline:
            configured = save_gemini_api_key(clean)
            key_status = set_api_key_status(
                "offline",
                "Disimpan saat offline. Akan terverifikasi otomatis saat online.",
            )
            return {
                "ok": True,
                "saved": True,
                "status": "offline",
                "label": key_status["label"],
                "detail": key_status["detail"],
                "has_gemini_api_key": configured,
                "key_source": get_gemini_key_source(),
                "api_key_status": key_status,
            }
        # Do NOT clobber an existing valid key when offline unless user explicitly confirms
        return {
            "ok": False,
            "saved": False,
            "status": "offline",
            "label": check.get("label") or "Offline / Tidak Dapat Diverifikasi",
            "detail": check.get("detail") or "Tidak dapat menghubungi Gemini API.",
            "can_save_offline": True,
            "has_gemini_api_key": has_gemini_api_key(),
            "key_source": get_gemini_key_source(),
            "api_key_status": get_api_key_status(),
        }

    # Invalid key: preserve any previously working key untouched!
    return {
        "ok": False,
        "saved": False,
        "status": "invalid",
        "label": check.get("label") or "Tidak Valid",
        "detail": check.get("detail") or "API Key Gemini tidak valid.",
        "can_save_offline": False,
        "has_gemini_api_key": has_gemini_api_key(),
        "key_source": get_gemini_key_source(),
        "api_key_status": get_api_key_status(),
    }


@app.delete("/api/settings/api-key")
def api_delete_gemini_key() -> dict[str, Any]:
    save_gemini_api_key("")
    key_status = set_api_key_status("empty", "")
    return {
        "ok": True,
        "has_gemini_api_key": False,
        "key_source": get_gemini_key_source(),
        "api_key_status": key_status,
    }


@app.post("/api/settings/openai-key")
def api_save_openai_key(payload: OpenAiKeyRequest) -> dict[str, Any]:
    clean = (payload.api_key or "").strip()
    saved = save_openai_api_key(clean)
    return {
        "ok": True,
        "has_openai_api_key": saved,
        "ai_ready": is_ai_provider_ready(),
    }


@app.delete("/api/settings/openai-key")
def api_delete_openai_key() -> dict[str, Any]:
    save_openai_api_key("")
    return {
        "ok": True,
        "has_openai_api_key": False,
        "ai_ready": is_ai_provider_ready(),
    }


@app.post("/api/ai/provider/test")
def api_test_ai_provider(payload: AiProviderTestRequest) -> dict[str, Any]:
    return test_ai_provider_connection(
        payload.provider,
        payload.base_url,
        api_key=payload.api_key,
    )


# ---------------------------------------------------------------------------
# Phase 4: Windows Startup, Shortcuts & Local Diagnostics
# ---------------------------------------------------------------------------


@app.get("/api/system/autostart")
def api_get_autostart() -> dict[str, Any]:
    return get_autostart_status()


@app.post("/api/system/autostart")
def api_set_autostart(payload: AutoStartRequest) -> dict[str, Any]:
    res = set_autostart(bool(payload.enabled))
    if res.get("ok"):
        update_settings({"auto_start": bool(res.get("enabled"))})
    return res


@app.post("/api/system/shortcut")
def api_create_shortcut(payload: ShortcutRequest) -> dict[str, Any]:
    res = create_windows_shortcut(payload.location)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error") or "Gagal membuat shortcut")
    return res


@app.post("/api/system/open-logs")
def api_open_logs() -> dict[str, Any]:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(DATA_DIR))  # type: ignore[attr-defined]
        return {"ok": True, "path": str(DATA_DIR)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Settings & Mascot Expression Tester
# ---------------------------------------------------------------------------


def _build_settings_response(
    settings: dict[str, Any],
    autostart: dict[str, Any],
    hotkey_status: dict[str, Any],
) -> dict[str, Any]:
    return {
        "settings": settings,
        "valid_states": list(VALID_STATES),
        "has_gemini_api_key": has_gemini_api_key(),
        "has_openai_api_key": has_openai_api_key(),
        "ai_ready": is_ai_provider_ready(settings),
        "api_key_status": get_api_key_status(),
        "key_source": get_gemini_key_source(),
        "recommended_models": list(RECOMMENDED_GEMINI_MODELS),
        "hotkey_presets": _public_hotkey_presets(),
        "hotkey_status": hotkey_status,
        "accent_colors": list(ACCENT_COLORS),
        "panel_size_presets": [
            {"id": k, "width": w, "height": h}
            for k, (w, h) in PANEL_SIZE_PRESETS.items()
        ],
        "watchlist_presets": WATCHLIST_PRESETS,
        "ai_personas": [{"id": p["id"], "label": p["label"]} for p in AI_PERSONA_PRESETS],
        "ai_tools_catalog": get_tool_catalog(settings.get("ai_disabled_tools")),
        "autostart": autostart,
        "app_version": APP_VERSION,
        "data_dir": str(DATA_DIR),
        "rainy_rss_mb": _get_rainy_rss_mb(),
    }


@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    settings = get_all_settings()
    autostart = get_autostart_status()
    if autostart.get("supported"):
        settings["auto_start"] = bool(autostart.get("enabled"))
    return _build_settings_response(settings, autostart, _default_hotkey_status(settings))


@app.put("/api/settings")
def api_update_settings(payload: SettingsUpdateRequest) -> dict[str, Any]:
    updates = payload.model_dump(exclude_none=True)
    if "state_override" in updates:
        raw_state = str(updates["state_override"]).strip().lower()
        if raw_state and raw_state not in VALID_STATES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid state_override '{raw_state}'. Valid: {VALID_STATES}",
            )
        updates["state_override"] = raw_state

    if "mascot_dock_edge" in updates:
        raw_edge = str(updates["mascot_dock_edge"]).strip().lower()
        if raw_edge not in ("", "left", "right"):
            raise HTTPException(
                status_code=400,
                detail="mascot_dock_edge must be '', 'left', or 'right'",
            )
        updates["mascot_dock_edge"] = raw_edge

    if "global_hotkey" in updates:
        raw_hk = str(updates["global_hotkey"]).strip().lower()
        spec, hk_err = validate_hotkey_spec(raw_hk)
        if spec is None:
            raise HTTPException(
                status_code=400,
                detail=hk_err or f"Shortcut '{raw_hk}' tidak valid.",
            )
        updates["global_hotkey"] = spec["id"]

    if "care_eye_break_minutes" in updates:
        mins = int(updates["care_eye_break_minutes"])
        updates["care_eye_break_minutes"] = mins if mins in (0, 45, 60) else 0

    # Tahap A validations
    if "theme_mode" in updates:
        tm = str(updates["theme_mode"]).strip().lower()
        updates["theme_mode"] = tm if tm in THEME_MODES else "light"
    if "accent_color" in updates:
        ac = str(updates["accent_color"]).strip().lower()
        updates["accent_color"] = ac if ac in VALID_ACCENT_COLORS else "cerulean"
    if "panel_size" in updates:
        ps = str(updates["panel_size"]).strip().lower()
        updates["panel_size"] = ps if ps in PANEL_SIZE_PRESETS else "default"
    if "hidden_tabs" in updates:
        raw_ht = updates["hidden_tabs"]
        updates["hidden_tabs"] = [
            t for t in (str(x).strip().lower() for x in (raw_ht or []))
            if t in HIDEABLE_TABS
        ]
    if "home_widgets" in updates and isinstance(updates["home_widgets"], dict):
        prev_hw = get_setting("home_widgets", {"ambient": True, "briefing": True, "hardware": True})
        if not isinstance(prev_hw, dict):
            prev_hw = {"ambient": True, "briefing": True, "hardware": True}
        merged_hw = dict(prev_hw)
        for k in HOME_WIDGET_KEYS:
            if k in updates["home_widgets"]:
                merged_hw[k] = bool(updates["home_widgets"][k])
        updates["home_widgets"] = merged_hw

    # Tahap B validations
    if "stock_watchlist" in updates:
        updates["stock_watchlist"] = normalize_watchlist(updates["stock_watchlist"])
    if "custom_rss_feeds" in updates:
        raw_feeds = updates["custom_rss_feeds"] or []
        for f in raw_feeds:
            if isinstance(f, dict) and f.get("url") and not is_safe_public_http_url(str(f.get("url"))):
                raise HTTPException(
                    status_code=400,
                    detail="URL RSS tidak valid atau diblokir. Gunakan URL publik http:// atau https://.",
                )
        updates["custom_rss_feeds"] = normalize_custom_rss_feeds(raw_feeds)
    if "pomodoro_focus_min" in updates:
        updates["pomodoro_focus_min"] = max(5, min(120, int(updates["pomodoro_focus_min"])))
    if "pomodoro_short_min" in updates:
        updates["pomodoro_short_min"] = max(1, min(30, int(updates["pomodoro_short_min"])))
    if "pomodoro_long_min" in updates:
        updates["pomodoro_long_min"] = max(5, min(60, int(updates["pomodoro_long_min"])))
    if "threshold_cpu_temp" in updates:
        updates["threshold_cpu_temp"] = max(60, min(105, int(updates["threshold_cpu_temp"])))
    if "threshold_gpu_temp" in updates:
        updates["threshold_gpu_temp"] = max(60, min(105, int(updates["threshold_gpu_temp"])))
    if "threshold_ram_percent" in updates:
        updates["threshold_ram_percent"] = max(60, min(98, int(updates["threshold_ram_percent"])))
    if "threshold_battery_low" in updates:
        updates["threshold_battery_low"] = max(5, min(40, int(updates["threshold_battery_low"])))
    if "custom_sound_presets" in updates:
        raw_sp = updates["custom_sound_presets"] or []
        clean_sp: list[dict[str, Any]] = []
        for p in raw_sp[:8]:
            if not isinstance(p, dict):
                continue
            pid = str(p.get("id") or "").strip()[:48]
            label = str(p.get("label") or "").strip()[:28]
            lv = p.get("levels") if isinstance(p.get("levels"), dict) else {}
            if pid and label:
                clean_sp.append(
                    {
                        "id": pid,
                        "label": label,
                        "levels": {
                            ch: max(0, min(100, int(lv.get(ch) or 0)))
                            for ch in ("rain_light", "rain_heavy", "brown_noise", "fireplace", "cafe")
                        },
                    }
                )
        updates["custom_sound_presets"] = clean_sp

    # Tahap C validations
    if "ai_provider" in updates:
        prov = str(updates["ai_provider"]).strip().lower()
        updates["ai_provider"] = prov if prov in AI_PROVIDERS else "gemini"
    if "ollama_base_url" in updates:
        u = str(updates["ollama_base_url"]).strip().rstrip("/")
        if u and not (u.startswith("http://") or u.startswith("https://")):
            raise HTTPException(status_code=400, detail="URL Ollama harus diawali http:// atau https://.")
        updates["ollama_base_url"] = u or "http://127.0.0.1:11434"
    if "openai_base_url" in updates:
        u = str(updates["openai_base_url"]).strip().rstrip("/")
        if u and not (u.startswith("http://") or u.startswith("https://")):
            raise HTTPException(status_code=400, detail="URL OpenAI-compatible harus diawali http:// atau https://.")
        updates["openai_base_url"] = u or "https://api.openai.com/v1"
    if "ollama_model" in updates:
        updates["ollama_model"] = str(updates["ollama_model"]).strip()[:80] or "llama3.2"
    if "openai_model" in updates:
        updates["openai_model"] = str(updates["openai_model"]).strip()[:100] or "gpt-4o-mini"
    if "ai_persona_preset" in updates:
        pp = str(updates["ai_persona_preset"]).strip().lower()
        updates["ai_persona_preset"] = pp if pp in VALID_AI_PERSONAS else "default"
    if "ai_custom_prompt" in updates:
        updates["ai_custom_prompt"] = str(updates["ai_custom_prompt"]).strip()[:800]
    if "ai_language" in updates:
        lg = str(updates["ai_language"]).strip().lower()
        updates["ai_language"] = lg if lg in ("id", "en", "auto") else "id"
    if "ai_disabled_tools" in updates:
        updates["ai_disabled_tools"] = [
            t for t in (str(x).strip() for x in (updates["ai_disabled_tools"] or []))
            if t in TOOL_REGISTRY
        ]
    if "custom_macros" in updates:
        updates["custom_macros"] = normalize_custom_macros(updates["custom_macros"])

    autostart = get_autostart_status()
    if "auto_start" in updates:
        autostart = set_autostart(bool(updates["auto_start"]))
        updates["auto_start"] = bool(autostart.get("enabled"))

    merged = update_settings(updates)

    if "city" in updates and str(updates["city"]).strip():
        new_city = str(updates["city"]).strip()
        trigger_weather_refresh_async(new_city, force_refresh=True)
        trigger_prayer_refresh_async(new_city, force_refresh=True)

    hotkey_status = _default_hotkey_status(merged)
    if _window_controller is not None:
        if "always_on_top" in updates:
            _window_controller.set_always_on_top(bool(updates["always_on_top"]))
        if "panel_pinned" in updates:
            _window_controller.set_panel_pinned(bool(updates["panel_pinned"]))
        if "panel_size" in updates:
            _window_controller.set_panel_size(updates["panel_size"])
        if "theme_mode" in updates or "accent_color" in updates:
            _window_controller.notify_overlay_theme(
                str(merged.get("theme_mode") or "light"),
                str(merged.get("accent_color") or "cerulean"),
            )
        if "mascot_dock_edge" in updates:
            _window_controller.set_mascot_dock_edge(updates["mascot_dock_edge"])
        if "global_hotkey" in updates:
            hotkey_status = _window_controller.rebind_main_hotkey(updates["global_hotkey"])
        if any(
            k in updates
            for k in (
                "floating_lyrics_enabled",
                "care_prayer_enabled",
                "care_eye_break_minutes",
                "care_hardware_enabled",
                "care_fullscreen_quiet",
            )
        ):
            _window_controller.sync_overlay_config()

    return _build_settings_response(merged, autostart, hotkey_status)


@app.post("/api/mascot/test-state")
def api_test_mascot_state(payload: TestStateRequest) -> dict[str, Any]:
    target = payload.state.strip().lower()
    if target and target not in VALID_STATES:
        raise HTTPException(
            status_code=400,
            detail=f"State must be empty (auto) or one of {VALID_STATES}",
        )
    update_settings({"state_override": target})
    light = get_lightweight_telemetry()
    settings = get_all_settings()
    city = str(settings.get("city") or DEFAULT_CITY)
    weather = get_weather_snapshot(city)
    prayer = get_prayer_snapshot(city)
    mascot = _evaluate_live_mascot(light, settings, weather, prayer)
    if _window_controller is not None:
        _window_controller.notify_mascot_state(mascot["state"])
    return {"mascot": mascot}


# ---------------------------------------------------------------------------
# Desktop Window Control Endpoints (pywebview 2-Window Strategy)
# ---------------------------------------------------------------------------


@app.get("/api/window/state")
def api_window_state() -> dict[str, Any]:
    if _window_controller is None:
        settings = get_all_settings()
        return {
            "desktop_shell_attached": False,
            "panel_visible": True,
            "mascot_visible": True,
            "always_on_top": bool(settings.get("always_on_top", True)),
            "panel_pinned": bool(settings.get("panel_pinned", False)),
            "mascot_x": settings.get("mascot_x"),
            "mascot_y": settings.get("mascot_y"),
            "dock_edge": str(settings.get("mascot_dock_edge") or ""),
            "hotkey_status": _default_hotkey_status(settings),
        }
    return {
        "desktop_shell_attached": True,
        **_window_controller.get_window_state(),
    }


@app.post("/api/window/toggle-panel")
def api_toggle_panel(payload: TogglePanelRequest | None = None) -> dict[str, Any]:
    focus_chat = payload.focus_chat if payload else False
    if _window_controller is None:
        return {"ok": False, "detail": "Desktop shell not attached"}
    return {"ok": True, **_window_controller.toggle_panel(focus_chat=focus_chat)}


@app.post("/api/window/show-panel")
def api_show_panel(payload: TogglePanelRequest | None = None) -> dict[str, Any]:
    focus_chat = payload.focus_chat if payload else False
    if _window_controller is None:
        return {"ok": False, "detail": "Desktop shell not attached"}
    return {"ok": True, **_window_controller.show_panel(focus_chat=focus_chat)}


@app.post("/api/window/hide-panel")
def api_hide_panel(payload: HidePanelRequest | None = None) -> dict[str, Any]:
    force = payload.force if payload else False
    if _window_controller is None:
        return {"ok": False, "detail": "Desktop shell not attached"}
    return {"ok": True, **_window_controller.hide_panel(force=force)}


@app.post("/api/window/move-mascot")
def api_move_mascot(payload: MoveMascotRequest) -> dict[str, Any]:
    if _window_controller is None:
        return {"ok": False, "detail": "Desktop shell not attached"}
    return {
        "ok": True,
        **_window_controller.move_mascot(
            x=payload.x,
            y=payload.y,
            dx=payload.dx,
            dy=payload.dy,
            save=payload.save,
        ),
    }


@app.post("/api/window/reset-mascot")
def api_reset_mascot() -> dict[str, Any]:
    if _window_controller is None:
        return {"ok": False, "detail": "Desktop shell not attached"}
    return {"ok": True, **_window_controller.reset_mascot_position()}


@app.post("/api/window/mascot-visibility")
def api_mascot_visibility(payload: MascotVisibilityRequest | None = None) -> dict[str, Any]:
    if _window_controller is None:
        return {"ok": False, "detail": "Desktop shell not attached"}
    if payload is None or payload.visible is None:
        return {"ok": True, **_window_controller.toggle_mascot_visibility()}
    return {"ok": True, **_window_controller.set_mascot_visibility(bool(payload.visible))}


@app.post("/api/window/dock-mascot")
def api_dock_mascot(payload: DockMascotRequest) -> dict[str, Any]:
    edge = (payload.edge or "").strip().lower()
    if edge not in ("", "left", "right", "nearest"):
        raise HTTPException(
            status_code=400,
            detail="edge must be '', 'left', 'right', or 'nearest'",
        )
    if _window_controller is None:
        clean = "" if edge == "nearest" else edge
        update_settings({"mascot_dock_edge": clean})
        return {"ok": False, "detail": "Desktop shell not attached", "dock_edge": clean}
    return {"ok": True, **_window_controller.set_mascot_dock_edge(edge)}


# ---------------------------------------------------------------------------
# Static Frontend Serving (Vue 3 built output in frontend/dist/)
# ---------------------------------------------------------------------------

assets_dir = FRONTEND_DIST_DIR / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")


@app.get("/")
def serve_frontend_root():
    index_file = FRONTEND_DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return JSONResponse(
        {
            "app": "Rainy Local Backend",
            "status": "running",
            "message": "Frontend belum di-build. Jalankan 'npm run build' di folder frontend/.",
        }
    )


@app.get("/{full_path:path}")
def serve_frontend_static(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")
    candidate = (FRONTEND_DIST_DIR / full_path).resolve()
    dist_root = FRONTEND_DIST_DIR.resolve()
    if (
        str(candidate).startswith(str(dist_root))
        and candidate.is_file()
    ):
        return FileResponse(str(candidate))
    index_file = FRONTEND_DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    raise HTTPException(status_code=404, detail="Not found")
