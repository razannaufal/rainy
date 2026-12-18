"""Configuration loader for Rainy backend.

Security guarantees:
- FastAPI always binds strictly to 127.0.0.1.
- GEMINI_API_KEY is never exposed to frontend API responses.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from backend.secrets import get_stored_secret, set_stored_secret

IS_FROZEN = bool(getattr(sys, "frozen", False))
if IS_FROZEN:
    # When packaged with PyInstaller: read bundled static assets from sys._MEIPASS,
    # and keep all writable user data/secrets in %APPDATA%\Rainy (never Program Files).
    BASE_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR)).resolve()
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    BUNDLE_DIR = BASE_DIR


def _resolve_appdata_dir() -> Path:
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata).resolve() / "Rainy"
    return Path.home().resolve() / ".rainy"


_DATA_DIR_OVERRIDE = (os.getenv("RAINY_DATA_DIR") or "").strip()
if _DATA_DIR_OVERRIDE:
    DATA_DIR = Path(_DATA_DIR_OVERRIDE).resolve()
    SECRETS_PATH = DATA_DIR / "secrets.dat"
elif IS_FROZEN:
    DATA_DIR = _resolve_appdata_dir()
    SECRETS_PATH = DATA_DIR / "secrets.dat"
else:
    DATA_DIR = BASE_DIR / "data"
    SECRETS_PATH = _resolve_appdata_dir() / "secrets.dat"

ENV_PATH = BASE_DIR / ".env"
DB_PATH = DATA_DIR / "rainy.db"
LOG_PATH = DATA_DIR / "rainy.log"
FRONTEND_DIST_DIR = BUNDLE_DIR / "frontend" / "dist"
if not FRONTEND_DIST_DIR.exists():
    FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"

APP_VERSION = "0.1-beta"

# Load local .env strictly as development fallback (never required in packaged builds)
if not IS_FROZEN and ENV_PATH.exists():
    load_dotenv(ENV_PATH)

_ENV_LOCK = threading.Lock()

# Strictly bind to loopback per security guardrail #1
RAINY_HOST = "127.0.0.1"
RAINY_PORT = int(os.getenv("RAINY_PORT", "8765"))
SERVER_ORIGIN = f"http://{RAINY_HOST}:{RAINY_PORT}"

GEMINI_PRIMARY_MODEL = os.getenv("GEMINI_PRIMARY_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite")
DEFAULT_CITY = (os.getenv("RAINY_CITY") or "Jakarta").strip() or "Jakarta"

GLOBAL_HOTKEY_PRESETS: tuple[dict[str, Any], ...] = (
    {
        "id": "alt+space",
        "label": "Alt + Space",
        "keys": ["Alt", "Space"],
        "modifiers": 0x0001 | 0x4000,  # MOD_ALT | MOD_NOREPEAT
        "vk": 0x20,  # VK_SPACE
        "pynput": ("<alt>+<space>", "<alt_gr>+<space>"),
        "is_custom": False,
    },
    {
        "id": "ctrl+shift+space",
        "label": "Ctrl + Shift + Space",
        "keys": ["Ctrl", "Shift", "Space"],
        "modifiers": 0x0002 | 0x0004 | 0x4000,  # MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT
        "vk": 0x20,  # VK_SPACE
        "pynput": ("<ctrl>+<shift>+<space>",),
        "is_custom": False,
    },
    {
        "id": "alt+q",
        "label": "Alt + Q",
        "keys": ["Alt", "Q"],
        "modifiers": 0x0001 | 0x4000,  # MOD_ALT | MOD_NOREPEAT
        "vk": 0x51,  # 'Q'
        "pynput": ("<alt>+q",),
        "is_custom": False,
    },
)

GLOBAL_HOTKEY_MAP: dict[str, dict[str, Any]] = {
    item["id"]: item for item in GLOBAL_HOTKEY_PRESETS
}

_MOD_NOREPEAT = 0x4000
_HOTKEY_MODIFIER_ORDER = ("ctrl", "alt", "shift", "win")
_HOTKEY_MODIFIER_DEFS: dict[str, tuple[int, str, str]] = {
    "ctrl": (0x0002, "Ctrl", "<ctrl>"),
    "alt": (0x0001, "Alt", "<alt>"),
    "shift": (0x0004, "Shift", "<shift>"),
    "win": (0x0008, "Win", "<cmd>"),
}
_HOTKEY_MODIFIER_ALIASES: dict[str, str] = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "alt": "alt",
    "option": "alt",
    "shift": "shift",
    "win": "win",
    "meta": "win",
    "super": "win",
    "cmd": "win",
}

_HOTKEY_KEY_DEFS: dict[str, tuple[int, str, str]] = {
    **{chr(c): (c - 32, chr(c - 32), chr(c)) for c in range(ord("a"), ord("z") + 1)},
    **{str(d): (ord(str(d)), str(d), str(d)) for d in range(10)},
    **{f"f{n}": (0x6F + n, f"F{n}", f"<f{n}>") for n in range(1, 13)},
    "space": (0x20, "Space", "<space>"),
    "tab": (0x09, "Tab", "<tab>"),
    "enter": (0x0D, "Enter", "<enter>"),
    "backspace": (0x08, "Backspace", "<backspace>"),
    "backquote": (0xC0, "`", "`"),
    "minus": (0xBD, "-", "-"),
    "equal": (0xBB, "=", "="),
    "bracketleft": (0xDB, "[", "["),
    "bracketright": (0xDD, "]", "]"),
    "semicolon": (0xBA, ";", ";"),
    "quote": (0xDE, "'", "'"),
    "comma": (0xBC, ",", ","),
    "period": (0xBE, ".", "."),
    "slash": (0xBF, "/", "/"),
    "backslash": (0xDC, "\\", "\\"),
    "up": (0x26, "Up", "<up>"),
    "down": (0x28, "Down", "<down>"),
    "left": (0x25, "Left", "<left>"),
    "right": (0x27, "Right", "<right>"),
    "home": (0x24, "Home", "<home>"),
    "end": (0x23, "End", "<end>"),
    "pageup": (0x21, "PgUp", "<page_up>"),
    "pagedown": (0x22, "PgDn", "<page_down>"),
    "insert": (0x2D, "Ins", "<insert>"),
    "delete": (0x2E, "Del", "<delete>"),
}
_HOTKEY_KEY_ALIASES: dict[str, str] = {
    "`": "backquote",
    "~": "backquote",
    "grave": "backquote",
    "-": "minus",
    "=": "equal",
    "[": "bracketleft",
    "]": "bracketright",
    ";": "semicolon",
    "'": "quote",
    ",": "comma",
    ".": "period",
    "/": "slash",
    "\\": "backslash",
    "spacebar": "space",
    "return": "enter",
    "arrowup": "up",
    "arrowdown": "down",
    "arrowleft": "left",
    "arrowright": "right",
    "pgup": "pageup",
    "pgdn": "pagedown",
    "ins": "insert",
    "del": "delete",
}

_RESERVED_SYSTEM_HOTKEYS = {
    "alt+f4",
    "alt+tab",
    "alt+shift+tab",
    "ctrl+alt+delete",
    "ctrl+c",
    "ctrl+v",
    "ctrl+x",
    "ctrl+z",
    "ctrl+y",
    "ctrl+a",
    "ctrl+s",
    "ctrl+w",
    "ctrl+f",
    "ctrl+r",
    "ctrl+t",
    "ctrl+n",
    "ctrl+p",
    "win+l",
    "win+d",
    "win+r",
    "win+e",
    "win+tab",
}


def validate_hotkey_spec(raw: str | None) -> tuple[dict[str, Any] | None, str]:
    """Validate and normalize a preset or custom global hotkey specification.

    Returns `(spec_dict, "")` on success, or `(None, error_message_id)` when invalid.
    """
    text = (raw or "").strip().lower()
    if not text:
        return (None, "Shortcut tidak boleh kosong.")

    if text in GLOBAL_HOTKEY_MAP:
        return (dict(GLOBAL_HOTKEY_MAP[text]), "")

    raw_parts = [p.strip() for p in text.split("+") if p.strip()]
    if len(raw_parts) < 2:
        return (
            None,
            "Gunakan kombinasi tombol pengubah (Ctrl, Alt, atau Win) + 1 tombol utama, misalnya Ctrl + Alt + R.",
        )

    mods: set[str] = set()
    main_key: str | None = None
    for part in raw_parts:
        mod = _HOTKEY_MODIFIER_ALIASES.get(part)
        if mod:
            mods.add(mod)
            continue
        key_id = _HOTKEY_KEY_ALIASES.get(part, part)
        if key_id not in _HOTKEY_KEY_DEFS:
            return (
                None,
                f"Tombol '{part}' tidak didukung untuk shortcut global. Gunakan huruf A-Z, angka 0-9, Space, atau F1-F12.",
            )
        if main_key is not None and main_key != key_id:
            return (None, "Pilih hanya 1 tombol utama selain Ctrl/Alt/Shift/Win.")
        main_key = key_id

    if main_key is None:
        return (
            None,
            "Tambahkan 1 tombol utama selain tombol pengubah (mis. huruf, Space, atau F1-F12).",
        )

    if not (mods & {"ctrl", "alt", "win"}):
        return (
            None,
            "Shortcut global harus menyertakan minimal Ctrl, Alt, atau Win agar tidak mengganggu pengetikan normal.",
        )

    ordered_mods = [m for m in _HOTKEY_MODIFIER_ORDER if m in mods]
    canonical_id = "+".join([*ordered_mods, main_key])

    if canonical_id in GLOBAL_HOTKEY_MAP:
        return (dict(GLOBAL_HOTKEY_MAP[canonical_id]), "")

    if canonical_id == "alt+shift+s":
        return (
            None,
            "Alt + Shift + S sudah dipakai oleh Rainy Vision (Tanya Layar). Pilih kombinasi lain.",
        )

    vk, key_label, key_pynput = _HOTKEY_KEY_DEFS[main_key]
    key_labels = [*[_HOTKEY_MODIFIER_DEFS[m][1] for m in ordered_mods], key_label]
    display_label = " + ".join(key_labels)

    if canonical_id in _RESERVED_SYSTEM_HOTKEYS:
        return (
            None,
            f"Kombinasi {display_label} adalah shortcut sistem/aplikasi penting. Tambahkan Alt atau Shift (mis. Ctrl + Alt + R).",
        )

    mod_bits = _MOD_NOREPEAT
    pynput_tokens: list[str] = []
    for m in ordered_mods:
        bit, _, p_tok = _HOTKEY_MODIFIER_DEFS[m]
        mod_bits |= bit
        pynput_tokens.append(p_tok)
    pynput_tokens.append(key_pynput)

    pynput_combos = ["+".join(pynput_tokens)]
    if "alt" in ordered_mods:
        alt_gr_tokens = ["<alt_gr>" if tok == "<alt>" else tok for tok in pynput_tokens]
        pynput_combos.append("+".join(alt_gr_tokens))

    return (
        {
            "id": canonical_id,
            "label": display_label,
            "keys": key_labels,
            "modifiers": mod_bits,
            "vk": vk,
            "pynput": tuple(pynput_combos),
            "is_custom": True,
        },
        "",
    )


def resolve_hotkey_preset(preset_id: str | None) -> dict[str, Any]:
    spec, _ = validate_hotkey_spec(preset_id)
    if spec is not None:
        return spec
    return dict(GLOBAL_HOTKEY_PRESETS[0])

RECOMMENDED_GEMINI_MODELS: tuple[dict[str, str], ...] = (
    {"id": "gemini-3.5-flash-lite", "label": "gemini-3.5-flash-lite (Cepat & Stabil)"},
    {"id": "gemini-3.1-flash-lite", "label": "gemini-3.1-flash-lite (Ringan)"},
    {"id": "gemini-3.8-flash", "label": "gemini-3.8-flash (PRD Fast)"},
    {"id": "gemini-4-hydrogen", "label": "gemini-4-hydrogen (PRD Primary)"},
    {"id": "gemini-3.7-flash", "label": "gemini-3.7-flash"},
    {"id": "gemini-3.6-flash", "label": "gemini-3.6-flash"},
    {"id": "gemini-3.5-flash", "label": "gemini-3.5-flash"},
)

_PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "YOUR_GEMINI_API_KEY"}


def get_gemini_api_key() -> str:
    """Return the configured GEMINI_API_KEY from secure storage (or dev .env fallback).

    Never return this value in any HTTP API response or log line.
    """
    with _ENV_LOCK:
        in_store, stored_val = get_stored_secret(SECRETS_PATH, "GEMINI_API_KEY")
        if in_store:
            clean = (stored_val or "").strip()
            return "" if clean in _PLACEHOLDER_KEYS else clean

        # Development-only fallback to environment / local .env when secure store has no entry yet
        if not IS_FROZEN:
            key = (os.getenv("GEMINI_API_KEY") or "").strip()
            if key not in _PLACEHOLDER_KEYS:
                return key
        return ""


def get_gemini_key_source() -> str:
    """Return safe storage source label without exposing secret material."""
    with _ENV_LOCK:
        in_store, stored_val = get_stored_secret(SECRETS_PATH, "GEMINI_API_KEY")
        if in_store:
            clean = (stored_val or "").strip()
            return "secure_storage" if clean and clean not in _PLACEHOLDER_KEYS else "none"
        if not IS_FROZEN:
            key = (os.getenv("GEMINI_API_KEY") or "").strip()
            if key and key not in _PLACEHOLDER_KEYS:
                return "dev_env"
        return "none"


def has_gemini_api_key() -> bool:
    """Return True if a non-placeholder GEMINI_API_KEY is configured."""
    return bool(get_gemini_api_key())


def save_gemini_api_key(api_key: str) -> bool:
    """Persist GEMINI_API_KEY in OS-encrypted secure storage (%APPDATA%\\Rainy\\secrets.dat).

    Passing an empty string clears the configured key from both memory and secure storage.
    """
    clean = (api_key or "").strip().replace("\r", "").replace("\n", "")
    if clean in _PLACEHOLDER_KEYS:
        clean = ""

    with _ENV_LOCK:
        set_stored_secret(SECRETS_PATH, "GEMINI_API_KEY", clean)
        if clean:
            os.environ["GEMINI_API_KEY"] = clean
        else:
            os.environ.pop("GEMINI_API_KEY", None)

    return has_gemini_api_key()


def get_openai_api_key() -> str:
    """Return optional OPENAI_COMPAT_API_KEY from Windows DPAPI encrypted storage."""
    with _ENV_LOCK:
        in_store, stored_val = get_stored_secret(SECRETS_PATH, "OPENAI_COMPAT_API_KEY")
        if in_store:
            clean = (stored_val or "").strip()
            return "" if clean in _PLACEHOLDER_KEYS else clean
        if not IS_FROZEN:
            key = (os.getenv("OPENAI_API_KEY") or "").strip()
            if key not in _PLACEHOLDER_KEYS:
                return key
        return ""


def has_openai_api_key() -> bool:
    return bool(get_openai_api_key())


def save_openai_api_key(api_key: str) -> bool:
    """Persist optional OpenAI-compatible API key in Windows DPAPI storage."""
    clean = (api_key or "").strip().replace("\r", "").replace("\n", "")
    if clean in _PLACEHOLDER_KEYS:
        clean = ""
    with _ENV_LOCK:
        set_stored_secret(SECRETS_PATH, "OPENAI_COMPAT_API_KEY", clean)
    return has_openai_api_key()


THEME_MODES: tuple[str, ...] = ("light", "dark", "system")

ACCENT_COLORS: tuple[dict[str, str], ...] = (
    {"id": "cerulean", "label": "Biru Langit", "swatch": "#0369A1"},
    {"id": "indigo", "label": "Indigo", "swatch": "#4338CA"},
    {"id": "emerald", "label": "Zamrud", "swatch": "#047857"},
    {"id": "coral", "label": "Koral", "swatch": "#B94A39"},
    {"id": "amber", "label": "Amber", "swatch": "#B45309"},
    {"id": "violet", "label": "Violet", "swatch": "#6D28D9"},
)
VALID_ACCENT_COLORS: set[str] = {a["id"] for a in ACCENT_COLORS}

PANEL_SIZE_PRESETS: dict[str, tuple[int, int]] = {
    "compact": (400, 560),
    "default": (440, 620),
    "large": (500, 680),
}

HIDEABLE_TABS: tuple[str, ...] = ("chat", "music", "tasks", "news")
HOME_WIDGET_KEYS: tuple[str, ...] = ("ambient", "briefing", "hardware")

AI_PROVIDERS: tuple[str, ...] = ("gemini", "ollama", "openai_compat")
AI_PERSONA_PRESETS: tuple[dict[str, str], ...] = (
    {
        "id": "default",
        "label": "Asisten Ringkas",
        "prompt": "",
    },
    {
        "id": "coder",
        "label": "Senior Engineer",
        "prompt": (
            "Fokus pada solusi teknis yang tepat, kode bersih, langsung tunjukkan akar masalah, "
            "dan sertakan potongan perintah/kode siap pakai bila relevan."
        ),
    },
    {
        "id": "friendly",
        "label": "Teman Santai",
        "prompt": (
            "Gunakan gaya bahasa akrab, hangat, dan santai seperti teman kerja dekat, "
            "tetap ringkas dan tidak bertele-tele."
        ),
    },
    {
        "id": "concise",
        "label": "Ultra Singkat",
        "prompt": (
            "Jawab sangat padat maksimal 3-5 poin bullet pendek atau 1-2 kalimat langsung ke inti. "
            "Hindari kata pembuka atau penutup."
        ),
    },
    {
        "id": "custom",
        "label": "Prompt Kustom",
        "prompt": "",
    },
)
VALID_AI_PERSONAS: set[str] = {p["id"] for p in AI_PERSONA_PRESETS}


DEFAULT_SETTINGS: dict[str, Any] = {
    "city": DEFAULT_CITY,
    "city_auto_detected": False,
    "always_on_top": True,
    "panel_pinned": False,
    "mascot_x": None,
    "mascot_y": None,
    "mascot_dock_edge": "",
    "primary_model": GEMINI_PRIMARY_MODEL,
    "fallback_model": GEMINI_FALLBACK_MODEL,
    "global_hotkey": "alt+space",
    "auto_start": False,
    "state_override": "",
    "music_folders": [],
    "music_files": [],
    "clipboard_enabled": True,
    "care_prayer_enabled": True,
    "care_eye_break_minutes": 0,
    "care_hardware_enabled": True,
    "care_fullscreen_quiet": True,
    "floating_lyrics_enabled": False,
    # Tahap A: Appearance & Layout
    "theme_mode": "light",
    "accent_color": "cerulean",
    "panel_size": "default",
    "hidden_tabs": [],
    "home_widgets": {"ambient": True, "briefing": True, "hardware": True},
    # Tahap B: Content, Productivity & Hardware Thresholds
    "stock_watchlist": [],
    "custom_rss_feeds": [],
    "include_default_rss": True,
    "pomodoro_focus_min": 25,
    "pomodoro_short_min": 5,
    "pomodoro_long_min": 15,
    "threshold_cpu_temp": 85,
    "threshold_gpu_temp": 80,
    "threshold_ram_percent": 92,
    "threshold_battery_low": 20,
    "custom_sound_presets": [],
    # Tahap C: AI Provider, Persona, Per-Tool Controls & Custom Workflows (/macro)
    "ai_provider": "gemini",
    "ollama_base_url": "http://127.0.0.1:11434",
    "ollama_model": "llama3.2",
    "openai_base_url": "https://api.openai.com/v1",
    "openai_model": "gpt-4o-mini",
    "ai_persona_preset": "default",
    "ai_custom_prompt": "",
    "ai_language": "id",
    "ai_disabled_tools": [],
    "custom_macros": [],
}
