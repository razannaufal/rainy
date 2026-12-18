"""Rainy Music Player Backend: Windows SMTC, Synced Lyrics (LRCLIB), Search & Local Library.

Design guarantees:
- Lazy-imports `winrt` and `mutagen` so idle RAM stays < 100 MB until Music is used.
- Zero external API keys required (Windows SMTC + LRCLIB + iTunes Search API).
- Dedicated single-thread WinRT worker avoids asyncio loop conflicts and thread churn.
- Safe deterministic track IDs for local audio streaming (never exposes raw path traversal).
- SQLite `api_cache` caching with graceful stale/offline fallback.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import ctypes
from datetime import datetime, timezone
from difflib import SequenceMatcher
import hashlib
import os
from pathlib import Path
import re
import subprocess
import threading
import time
from typing import Any
import unicodedata
from urllib.parse import quote

from backend.database import get_cache_entry, get_setting, set_cache, update_settings
from backend.http_client import http_get, http_get_json

# ---------------------------------------------------------------------------
# Constants & Shared State
# ---------------------------------------------------------------------------

_USER_AGENT = "RainyDesktopCompanion/1.0 (Windows; +https://127.0.0.1)"
_HTTP_TIMEOUT = 8.0
_LYRICS_TTL_SECONDS = 7 * 24 * 3600  # 7 days
_SEARCH_TTL_SECONDS = 15 * 60        # 15 minutes
_ARTIST_TTL_SECONDS = 30 * 60        # 30 minutes
_MAX_THUMBNAIL_BYTES = 4 * 1024 * 1024

AUDIO_EXTENSIONS: frozenset[str] = frozenset(
    {".mp3", ".m4a", ".flac", ".ogg", ".opus", ".wav", ".aac"}
)

AUDIO_MIME_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
    ".wav": "audio/wav",
    ".aac": "audio/aac",
}

_SMTC_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rainy-smtc")
_SMTC_LOCK = threading.Lock()
_ARTWORK_LOCK = threading.Lock()
# session_id -> (track_key, art_hash, mime_type, raw_bytes)
_SMTC_ARTWORK_CACHE: dict[str, tuple[str, str, str, bytes]] = {}
_MAX_ARTWORK_CACHE_ENTRIES = 10

# Track sessions that were genuinely seen playing (or explicitly activated by user)
# so cold/stale paused background apps never phantom-trigger Now Playing.
_SESSION_STATE_LOCK = threading.Lock()
_ACTIVELY_PLAYED_SESSIONS: dict[str, float] = {}
_USER_ACTIVATED_SESSIONS: dict[str, float] = {}
_PAUSED_GRACE_MUSIC_APP_SEC = 300.0
_PAUSED_GRACE_BROWSER_SEC = 60.0
_USER_ACTIVATED_GRACE_SEC = 180.0

_LOCAL_LOCK = threading.RLock()
# track_id -> {"path": Path, "mtime": float, "meta": dict}
_LOCAL_TRACK_INDEX: dict[str, dict[str, Any]] = {}

# Win32 Media Virtual-Key fallback codes
_VK_MEDIA_NEXT_TRACK = 0xB0
_VK_MEDIA_PREV_TRACK = 0xB1
_VK_MEDIA_PLAY_PAUSE = 0xB3
_KEYEVENTF_KEYUP = 0x0002

_STATUS_MAP = {
    0: "closed",
    1: "opened",
    2: "changing",
    3: "stopped",
    4: "playing",
    5: "paused",
}

_APP_NAME_HINTS: tuple[tuple[str, str], ...] = (
    ("spotify", "Spotify"),
    ("applemusic", "Apple Music"),
    ("youtube music", "YouTube Music"),
    ("youtubemusic", "YouTube Music"),
    ("chrome", "Chrome"),
    ("msedge", "Edge"),
    ("firefox", "Firefox"),
    ("brave", "Brave"),
    ("opera", "Opera"),
    ("vivaldi", "Vivaldi"),
    ("zunemusic", "Media Player"),
    ("mediaplayer", "Media Player"),
    ("vlc", "VLC"),
    ("foobar2000", "foobar2000"),
    ("tidal", "TIDAL"),
    ("deezer", "Deezer"),
    ("soundcloud", "SoundCloud"),
    ("aimp", "AIMP"),
    ("musicbee", "MusicBee"),
    ("potplayer", "PotPlayer"),
)

# Regexes for cleaning noisy browser / YouTube titles before lyrics lookup
_BRACKET_NOISE_RE = re.compile(
    r"\s*[\(\[\{][^)\]\}]*?(?:official|lyric|lyrics|audio|video|mv|m/v|hd|4k|uhd|hq|"
    r"visualizer|visualiser|lirik|resmi|klip|remaster|remastered|full\s*song|"
    r"prod\.|explicit|clean\s*version|sped\s*up|slowed|320\s*kbps|mp3)[^)\]\}]*?[\)\]\}]",
    re.IGNORECASE,
)
_TRAILING_NOISE_RE = re.compile(
    r"\s+(?:official\s+(?:music\s+|lyric\s+)?video|official\s+mv|official\s+audio|"
    r"music\s+video|lyric\s+video|m/v|mv|lyrics|lirik)\s*$",
    re.IGNORECASE,
)
_PIPE_NOISE_RE = re.compile(r"\s*[\|｜]\s*.*$")
_FEAT_RE = re.compile(
    r"\s*(?:[\(\[]\s*)?(?:feat\.?|ft\.?|featuring)\s+[^)\]\n]+[\)\]]?",
    re.IGNORECASE,
)
_ARTIST_TOPIC_RE = re.compile(r"\s*[-–—]\s*topic\s*$", re.IGNORECASE)
_ARTIST_VEVO_RE = re.compile(r"(?:vevo|official\s*channel|official)$", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_LRC_TIME_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
_LRC_OFFSET_RE = re.compile(r"\[offset:\s*([+-]?\d+)\s*\]", re.IGNORECASE)
_FILENAME_TRACKNUM_RE = re.compile(r"^\s*\d{1,3}\s*[-._)]\s*")

_GENERIC_ARTISTS = frozenset(
    {
        "",
        "unknown",
        "unknown artist",
        "artis tidak diketahui",
        "youtube",
        "youtube music",
        "soundcloud",
        "chrome",
        "google chrome",
        "microsoft edge",
        "edge",
        "firefox",
        "brave",
        "opera",
        "vivaldi",
        "spotify",
        "instagram",
        "tiktok",
        "facebook",
        "twitter",
        "x",
        "reddit",
        "whatsapp",
        "telegram",
        "discord",
        "twitch",
        "netflix",
        "bilibili",
        "threads",
        "vevo",
        "hybe labels",
        "1thek",
        "1thek (원더케이)",
        "smtown",
        "jyp entertainment",
        "yg entertainment",
        "starship",
        "monstercat",
        "nocopyrightsounds",
        "ncs",
        "colors",
        "88rising",
        "warner music",
        "sony music",
        "universal music",
        "musica studios",
        "aquarius musikindo",
        "trinity optima production",
        "hits records",
        "sony music entertainment indonesia",
    }
)

_BROWSER_AUMID_HINTS: tuple[str, ...] = (
    "chrome",
    "msedge",
    "firefox",
    "brave",
    "opera",
    "vivaldi",
    "arc",
    "waterfox",
    "zen",
)

_DEDICATED_MUSIC_HINTS: tuple[str, ...] = (
    "spotify",
    "applemusic",
    "youtubemusic",
    "youtube music",
    "tidal",
    "deezer",
    "soundcloud",
    "foobar2000",
    "aimp",
    "musicbee",
    "zunemusic",
    "mediaplayer",
    "vlc",
    "potplayer",
    "itunes",
    "amazonmusic",
    "qobuz",
)

_BLOCKED_APP_HINTS: tuple[str, ...] = (
    "whatsapp",
    "telegram",
    "discord",
    "msteams",
    "teams",
    "zoom",
    "slack",
    "skype",
    "instagram",
    "tiktok",
    "facebook",
    "messenger",
    "netflix",
    "primevideo",
    "disney",
    "twitch",
    "obs64",
    "obs32",
    "capcut",
)

_NON_MUSIC_EXACT_TITLES: frozenset[str] = frozenset(
    {
        "instagram",
        "instagram reels",
        "reels",
        "reel",
        "stories",
        "story",
        "tiktok",
        "tiktok make your day",
        "facebook",
        "fb",
        "twitter",
        "x",
        "home x",
        "home / x",
        "reddit",
        "whatsapp",
        "whatsapp web",
        "telegram",
        "telegram web",
        "discord",
        "youtube",
        "youtube shorts",
        "shorts",
        "feed",
        "explore",
        "home",
        "notifications",
        "messages",
        "direct",
        "inbox",
        "search",
        "video",
        "audio",
        "live",
        "stream",
        "untitled",
        "new tab",
        "google",
        "google meet",
        "meet",
        "zoom",
        "microsoft teams",
        "netflix",
        "twitch",
        "bilibili",
        "threads",
        "snapchat",
        "pinterest",
        "linkedin",
        "shopee",
        "tokopedia",
        "lazada",
        "blibli",
        "canva",
        "figma",
        "notion",
        "chatgpt",
        "claude",
        "gemini",
        "github",
    }
)

_NON_MUSIC_DOMAIN_TOKENS: tuple[str, ...] = (
    "instagram.com",
    "instagr.am",
    "tiktok.com",
    "facebook.com",
    "fb.watch",
    "fb.com",
    "twitter.com",
    "x.com",
    "threads.net",
    "reddit.com",
    "whatsapp.com",
    "telegram.org",
    "t.me/",
    "discord.com",
    "meet.google.com",
    "zoom.us",
    "teams.microsoft.com",
    "twitch.tv",
    "netflix.com",
    "primevideo.com",
    "disneyplus.com",
    "bilibili.tv",
    "bilibili.com",
    "shopee.co.id",
    "tokopedia.com",
    "linkedin.com",
    "pinterest.com",
    "capcut.com",
)

_NON_MUSIC_BROWSER_RE = re.compile(
    r"(?:\binstagram\b|\btiktok\b|\bfacebook\b|\bwhatsapp\b|\bgoogle\s+meet\b|"
    r"\bzoom\s+meeting\b|\bdiscord\b|\breddit\b|\bthreads\b|\bnetflix\b|\btwitch\b|"
    r"\breels?\s+by\b|\binstagram\s+(?:photo|video|reel|post)\b|"
    r"\bon\s+(?:instagram|tiktok|facebook|x)\b|"
    r"(?:/|\||•|·)\s*(?:x|instagram|tiktok|facebook|reddit|twitch)\s*$|"
    r"https?://|www\.)",
    re.IGNORECASE,
)

_HASHTAG_RE = re.compile(r"(?:^|\s)#[a-zA-Z0-9_\u00c0-\u024f]{2,}")
_AT_HANDLE_RE = re.compile(r"(?:^|\s)@[a-zA-Z0-9_.]{2,}")
_URL_OR_DOMAIN_RE = re.compile(
    r"(?:https?://|www\.|\b[a-z0-9-]+\.(?:com|net|org|io|tv|gg|co\.id|id|me|app)\b)",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _friendly_app_name(aumid: str) -> str:
    raw = (aumid or "").strip()
    if not raw:
        return "Windows Media"
    lower = raw.lower()
    for hint, label in _APP_NAME_HINTS:
        if hint in lower:
            return label
    # Trim Windows Store package family suffix (`!App`) or `.exe`
    name = raw.split("!")[0].split("\\")[-1].split("/")[-1]
    if name.lower().endswith(".exe"):
        name = name[:-4]
    if "." in name:
        parts = [p for p in name.split(".") if p]
        name = parts[-1] if parts else name
    return name[:28] or "Windows Media"


def _detect_image_mime(data: bytes, hint: str = "") -> str:
    if hint and hint.startswith("image/"):
        return hint
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"GIF8"):
        return "image/gif"
    return "image/jpeg"


def _send_media_key_fallback(vk_code: int) -> bool:
    if os.name != "nt":
        return False
    try:
        user32 = ctypes.windll.user32
        user32.keybd_event(vk_code, 0, 0, 0)
        user32.keybd_event(vk_code, 0, _KEYEVENTF_KEYUP, 0)
        return True
    except Exception:
        return False


def _clean_space(text: str) -> str:
    return _WS_RE.sub(" ", (text or "").strip())


def _is_browser_aumid(aumid: str) -> bool:
    low = (aumid or "").lower()
    return any(h in low for h in _BROWSER_AUMID_HINTS)


def _is_dedicated_music_aumid(aumid: str) -> bool:
    low = (aumid or "").lower()
    return any(h in low for h in _DEDICATED_MUSIC_HINTS)


def _is_blocked_app_aumid(aumid: str) -> bool:
    low = (aumid or "").lower()
    return any(h in low for h in _BLOCKED_APP_HINTS)


def _norm_compare_text(text: str) -> str:
    """Fold unicode/diacritics and punctuation for reliable song/artist similarity."""
    raw = _clean_space(text)
    if not raw:
        return ""
    decomposed = unicodedata.normalize("NFKD", raw)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    stripped = _BRACKET_NOISE_RE.sub(" ", stripped)
    stripped = _FEAT_RE.sub(" ", stripped)
    stripped = stripped.lower()
    stripped = _NON_ALNUM_RE.sub(" ", stripped)
    return _WS_RE.sub(" ", stripped).strip()


def _classify_smtc_session(
    aumid: str,
    title: str,
    artist: str,
    album: str,
    duration_sec: float,
) -> dict[str, Any]:
    """Classify whether an SMTC session looks like real music vs social media/non-music noise."""
    is_browser = _is_browser_aumid(aumid)
    is_dedicated = _is_dedicated_music_aumid(aumid) and not is_browser
    is_blocked_app = _is_blocked_app_aumid(aumid)

    clean_t = _clean_space(title)
    clean_a = _clean_space(artist)
    clean_alb = _clean_space(album)
    t_norm = _norm_compare_text(clean_t)
    a_low = clean_a.lower()
    combined_low = f"{clean_t} {clean_a} {clean_alb}".lower()

    if is_blocked_app:
        return {
            "is_browser": is_browser,
            "is_dedicated_music": False,
            "is_non_music": True,
            "reason": "non_music_app",
            "lyrics_eligible": False,
        }

    if not clean_t or len(t_norm) < 2:
        return {
            "is_browser": is_browser,
            "is_dedicated_music": is_dedicated,
            "is_non_music": True,
            "reason": "empty_title",
            "lyrics_eligible": False,
        }

    if is_browser:
        # 1. Explicit social media / video call / streaming-video domains & patterns
        if any(dom in combined_low for dom in _NON_MUSIC_DOMAIN_TOKENS):
            return {
                "is_browser": True,
                "is_dedicated_music": False,
                "is_non_music": True,
                "reason": "social_or_web_domain",
                "lyrics_eligible": False,
            }
        if t_norm in _NON_MUSIC_EXACT_TITLES or a_low in _NON_MUSIC_EXACT_TITLES:
            return {
                "is_browser": True,
                "is_dedicated_music": False,
                "is_non_music": True,
                "reason": "generic_social_title",
                "lyrics_eligible": False,
            }
        if _NON_MUSIC_BROWSER_RE.search(clean_t) or _NON_MUSIC_BROWSER_RE.search(clean_a):
            return {
                "is_browser": True,
                "is_dedicated_music": False,
                "is_non_music": True,
                "reason": "social_media_pattern",
                "lyrics_eligible": False,
            }
        # 2. Social media captions (hashtags, @handles, overly long feed posts)
        if (
            _HASHTAG_RE.search(clean_t)
            or clean_t.startswith("@")
            or clean_a.startswith("@")
            or len(_AT_HANDLE_RE.findall(clean_t)) >= 2
            or len(clean_t) > 140
        ):
            return {
                "is_browser": True,
                "is_dedicated_music": False,
                "is_non_music": True,
                "reason": "social_caption",
                "lyrics_eligible": False,
            }
        # 3. Short-form loops/reels/shorts/ads in browsers (< 35s without album metadata)
        if 0.0 < duration_sec < 35.0 and not clean_alb:
            return {
                "is_browser": True,
                "is_dedicated_music": False,
                "is_non_music": True,
                "reason": "short_browser_clip",
                "lyrics_eligible": False,
            }
        # 4. Generic single-word browser tab with no artist, no album, and no separator
        has_dash_sep = bool(re.search(r"\s+[-–—]\s+", clean_t))
        if not clean_a and not clean_alb and not has_dash_sep and len(t_norm.split()) <= 1:
            return {
                "is_browser": True,
                "is_dedicated_music": False,
                "is_non_music": True,
                "reason": "ambiguous_browser_tab",
                "lyrics_eligible": False,
            }

    # Eligible for automatic lyrics lookup? (skip 15+ min podcasts/livestreams in browsers)
    lyrics_ok = True
    if is_browser and not clean_alb and duration_sec > 900.0:
        lyrics_ok = False
    if 0.0 < duration_sec < 25.0 and not is_dedicated:
        lyrics_ok = False

    return {
        "is_browser": is_browser,
        "is_dedicated_music": is_dedicated,
        "is_non_music": False,
        "reason": "",
        "lyrics_eligible": lyrics_ok,
    }


def _is_lyrics_query_blocked(
    clean_title: str,
    clean_artist: str,
    duration_sec: float | None,
    *,
    manual: bool = False,
) -> tuple[bool, str]:
    """Block obviously non-music queries before calling LRCLIB."""
    t_norm = _norm_compare_text(clean_title)
    a_norm = _norm_compare_text(clean_artist)
    if len(t_norm) < 2:
        return True, "Judul lagu terlalu pendek."
    if manual:
        return False, ""

    if _URL_OR_DOMAIN_RE.search(clean_title) or _HASHTAG_RE.search(clean_title):
        return True, "Media ini bukan lagu musik."
    if clean_title.startswith("@") or clean_artist.startswith("@"):
        return True, "Media sosial tidak memiliki lirik lagu."
    if t_norm in _NON_MUSIC_EXACT_TITLES and (not a_norm or a_norm in _NON_MUSIC_EXACT_TITLES):
        return True, "Media browser/sosial bukan lagu musik."
    if any(dom in f"{clean_title} {clean_artist}".lower() for dom in _NON_MUSIC_DOMAIN_TOKENS):
        return True, "Media browser/sosial bukan lagu musik."
    if duration_sec is not None:
        if 0.0 < duration_sec < 25.0:
            return True, "Klip singkat (< 25 detik) dilewati dari pencarian lirik otomatis."
        if duration_sec > 900.0:
            return True, "Audio berdurasi panjang (> 15 menit) dilewati dari pencarian lirik otomatis."
    return False, ""


def normalize_track_query(title: str, artist: str = "") -> tuple[str, str]:
    """Clean YouTube/browser/filename noise so lyrics lookup succeeds reliably."""
    raw_title = _clean_space(title)
    raw_artist = _clean_space(artist)

    raw_artist = _ARTIST_TOPIC_RE.sub("", raw_artist).strip()
    if len(raw_artist) > 6:
        raw_artist = _ARTIST_VEVO_RE.sub("", raw_artist).strip()

    clean_title = _PIPE_NOISE_RE.sub("", raw_title).strip()
    clean_title = _BRACKET_NOISE_RE.sub("", clean_title).strip()
    clean_title = _TRAILING_NOISE_RE.sub("", clean_title).strip()
    clean_title = _clean_space(clean_title)

    # Split "Artist - Title" when artist is missing/generic or duplicated in title
    sep_match = re.split(r"\s+[-–—]\s+", clean_title, maxsplit=1)
    if len(sep_match) == 2:
        left, right = sep_match[0].strip(), sep_match[1].strip()
        if raw_artist.lower() in _GENERIC_ARTISTS:
            if left and right:
                raw_artist = left
                clean_title = right
        elif left.lower() == raw_artist.lower() and right:
            clean_title = right

    if raw_artist.lower() in _GENERIC_ARTISTS:
        raw_artist = ""

    # Remove surrounding quotes if left over
    clean_title = clean_title.strip('"\' ')
    raw_artist = raw_artist.strip('"\' ')
    return clean_title or raw_title, raw_artist


def _strip_feat(text: str) -> str:
    return _clean_space(_FEAT_RE.sub("", text or ""))


# ---------------------------------------------------------------------------
# 1. Windows Live Media Session (SMTC via PyWinRT)
# ---------------------------------------------------------------------------


def _run_smtc_coro(coro_factory):
    """Run a WinRT coroutine on the dedicated single-thread SMTC worker."""
    with _SMTC_LOCK:
        future = _SMTC_EXECUTOR.submit(lambda: asyncio.run(coro_factory()))
        return future.result(timeout=4.5)


async def _read_thumbnail_bytes(thumb_ref: Any) -> tuple[bytes, str] | None:
    if thumb_ref is None:
        return None
    try:
        from winrt.windows.storage.streams import Buffer, InputStreamOptions

        stream = await thumb_ref.open_read_async()
        size = int(getattr(stream, "size", 0) or 0)
        if size <= 0 or size > _MAX_THUMBNAIL_BYTES:
            return None
        buf = Buffer(size)
        await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
        raw = bytes(buf)
        if not raw:
            return None
        hint = str(getattr(stream, "content_type", "") or "")
        return raw, _detect_image_mime(raw, hint)
    except Exception:
        return None


def _compute_live_timeline(
    timeline: Any,
    status_name: str,
) -> tuple[float, float, bool, float | None, bool]:
    """Compute live interpolated position, duration, timeline presence, age, and stuck flag."""
    if timeline is None:
        return 0.0, 0.0, False, None, False
    try:
        end_td = timeline.end_time
        pos_td = timeline.position
        start_td = timeline.start_time
        duration = max(0.0, float(end_td.total_seconds()) - float(start_td.total_seconds()))
        raw_pos = max(0.0, float(pos_td.total_seconds()) - float(start_td.total_seconds()))
    except Exception:
        return 0.0, 0.0, False, None, False

    has_timeline = duration > 0.0 or raw_pos > 0.0
    live_pos = raw_pos
    elapsed_sec: float | None = None
    is_stuck = False

    try:
        updated = timeline.last_updated_time
        if updated is not None and updated.year > 2000:
            if updated.tzinfo is None:
                updated_utc = updated.replace(tzinfo=timezone.utc)
            else:
                updated_utc = updated.astimezone(timezone.utc)
            elapsed_sec = (datetime.now(timezone.utc) - updated_utc).total_seconds()
    except Exception:
        elapsed_sec = None

    if status_name == "playing" and elapsed_sec is not None:
        if 0.0 <= elapsed_sec <= 7200.0:
            live_pos = raw_pos + elapsed_sec
        # Detect zombie/stuck timelines where track should have ended long ago
        if duration > 0.0 and elapsed_sec > 0.0 and (raw_pos + elapsed_sec) > (duration + 30.0):
            is_stuck = True
        elif duration == 0.0 and elapsed_sec > 1800.0:
            is_stuck = True

    if duration > 0.0:
        live_pos = max(0.0, min(duration, live_pos))
    else:
        live_pos = max(0.0, live_pos)

    return round(live_pos, 2), round(duration, 2), has_timeline, elapsed_sec, is_stuck


def _mark_session_user_activated(session_id: str) -> None:
    if not session_id:
        return
    with _SESSION_STATE_LOCK:
        _USER_ACTIVATED_SESSIONS[session_id] = time.monotonic()


def _prune_artwork_cache() -> None:
    while len(_SMTC_ARTWORK_CACHE) > _MAX_ARTWORK_CACHE_ENTRIES:
        oldest_key = next(iter(_SMTC_ARTWORK_CACHE))
        _SMTC_ARTWORK_CACHE.pop(oldest_key, None)


def _empty_now_playing_payload(
    *,
    sessions: list[dict[str, Any]] | None = None,
    resumable_sessions: list[dict[str, Any]] | None = None,
    filtered_count: int = 0,
) -> dict[str, Any]:
    return {
        "supported": True,
        "available": False,
        "has_track": False,
        "lyrics_eligible": False,
        "session_id": "",
        "app_name": "",
        "status": "idle",
        "is_playing": False,
        "title": "",
        "raw_title": "",
        "artist": "",
        "raw_artist": "",
        "album": "",
        "genres": [],
        "position_sec": 0.0,
        "duration_sec": 0.0,
        "has_timeline": False,
        "has_artwork": False,
        "artwork_url": "",
        "shuffle": None,
        "controls": {
            "can_play": True,
            "can_pause": True,
            "can_toggle": True,
            "can_next": True,
            "can_previous": True,
            "can_seek": False,
        },
        "sessions": sessions or [],
        "resumable_sessions": resumable_sessions or [],
        "filtered_count": filtered_count,
        "server_ts_ms": int(time.time() * 1000),
    }


async def _fetch_smtc_snapshot_async(
    preferred_session_id: str | None = None,
    allow_paused: bool = False,
) -> dict[str, Any]:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as GSMTC,
    )

    mgr = await GSMTC.request_async()
    raw_sessions = list(mgr.get_sessions() or [])
    current_session = mgr.get_current_session()
    current_aumid = (
        str(current_session.source_app_user_model_id or "")
        if current_session is not None
        else ""
    )

    now_mono = time.monotonic()
    visible_sessions: list[dict[str, Any]] = []
    resumable_sessions: list[dict[str, Any]] = []
    active_candidates: list[tuple[str, Any, dict[str, Any]]] = []
    filtered_count = 0
    seen_aumids: set[str] = set()

    for idx, sess in enumerate(raw_sessions):
        aumid = str(sess.source_app_user_model_id or f"session-{idx}")
        seen_aumids.add(aumid)
        app_name = _friendly_app_name(aumid)
        playback_rate = 1.0
        try:
            pb_info = sess.get_playback_info()
            status_code = int(pb_info.playback_status)
            status_name = _STATUS_MAP.get(status_code, "stopped")
            controls = pb_info.controls
            try:
                if pb_info.playback_rate is not None:
                    playback_rate = float(pb_info.playback_rate)
            except Exception:
                playback_rate = 1.0
        except Exception:
            pb_info = None
            status_name = "stopped"
            controls = None

        # Zero playback rate while claiming 'playing' indicates stalled/muted idle state
        if status_name == "playing" and playback_rate <= 0.0:
            status_name = "paused"

        if status_name in ("closed", "stopped"):
            continue

        title = ""
        artist = ""
        album = ""
        genres: list[str] = []
        thumb_ref = None
        try:
            props = await sess.try_get_media_properties_async()
            if props is not None:
                title = str(props.title or "").strip()
                artist = str(props.artist or "").strip()
                if not artist:
                    artist = str(props.album_artist or "").strip()
                album = str(props.album_title or "").strip()
                try:
                    genres = [str(g) for g in (props.genres or []) if g][:3]
                except Exception:
                    genres = []
                thumb_ref = props.thumbnail
        except Exception:
            pass

        try:
            timeline = sess.get_timeline_properties()
        except Exception:
            timeline = None

        pos_sec, dur_sec, has_timeline, _elapsed, timeline_stuck = _compute_live_timeline(
            timeline, status_name
        )

        # Clean artist/title split for YouTube/browser sessions before classification
        display_title = title
        display_artist = artist
        if display_title and display_artist.lower() in _GENERIC_ARTISTS:
            norm_title, norm_artist = normalize_track_query(display_title, display_artist)
            if norm_artist:
                display_title = norm_title
                display_artist = norm_artist

        cls = _classify_smtc_session(aumid, title, artist, album, dur_sec)
        if cls["is_non_music"]:
            filtered_count += 1
            continue

        # Browser session with a zombie/stuck timeline should never fake active playback
        effective_status = status_name
        if cls["is_browser"] and timeline_stuck and effective_status == "playing":
            effective_status = "paused"

        with _SESSION_STATE_LOCK:
            if effective_status == "playing":
                _ACTIVELY_PLAYED_SESSIONS[aumid] = now_mono
            last_played = _ACTIVELY_PLAYED_SESSIONS.get(aumid)
            last_user_act = _USER_ACTIVATED_SESSIONS.get(aumid)

        recently_played = False
        if last_played is not None:
            grace = (
                _PAUSED_GRACE_MUSIC_APP_SEC
                if cls["is_dedicated_music"]
                else _PAUSED_GRACE_BROWSER_SEC
            )
            recently_played = (now_mono - last_played) <= grace

        user_activated = (
            last_user_act is not None
            and (now_mono - last_user_act) <= _USER_ACTIVATED_GRACE_SEC
        )
        explicitly_requested = bool(allow_paused and preferred_session_id == aumid)

        is_auto_active = (
            effective_status == "playing"
            or recently_played
            or user_activated
            or explicitly_requested
        )

        entry_summary = {
            "id": aumid,
            "app_name": app_name,
            "status": effective_status,
            "title": display_title,
            "raw_title": title,
            "artist": display_artist,
            "raw_artist": artist,
            "album": album,
            "is_default": aumid == current_aumid,
            "is_music_app": cls["is_dedicated_music"],
            "is_idle": not is_auto_active,
            "is_active": False,
        }
        visible_sessions.append(entry_summary)

        if is_auto_active:
            active_candidates.append(
                (
                    aumid,
                    sess,
                    {
                        "summary": entry_summary,
                        "pb_info": pb_info,
                        "controls": controls,
                        "genres": genres,
                        "thumb_ref": thumb_ref,
                        "pos_sec": pos_sec,
                        "dur_sec": dur_sec,
                        "has_timeline": has_timeline,
                        "cls": cls,
                        "last_played": last_played or 0.0,
                    },
                )
            )
        elif cls["is_dedicated_music"] and display_title:
            resumable_sessions.append(
                {
                    "id": aumid,
                    "app_name": app_name,
                    "status": effective_status,
                    "title": display_title,
                    "artist": display_artist,
                }
            )

    # Prune memory of closed/disappeared sessions
    with _SESSION_STATE_LOCK:
        for stale_id in list(_ACTIVELY_PLAYED_SESSIONS.keys()):
            if stale_id not in seen_aumids:
                _ACTIVELY_PLAYED_SESSIONS.pop(stale_id, None)
        for stale_id in list(_USER_ACTIVATED_SESSIONS.keys()):
            if stale_id not in seen_aumids:
                _USER_ACTIVATED_SESSIONS.pop(stale_id, None)

    if not active_candidates:
        return _empty_now_playing_payload(
            sessions=visible_sessions,
            resumable_sessions=resumable_sessions,
            filtered_count=filtered_count,
        )

    # Select best active session:
    # 1) user-preferred active session
    # 2) actively playing dedicated music app
    # 3) actively playing browser/other music session
    # 4) current default active session
    # 5) most recently played active session
    chosen = None
    if preferred_session_id:
        for item in active_candidates:
            if item[0] == preferred_session_id:
                chosen = item
                break

    if chosen is None:
        playing_dedicated = [
            it
            for it in active_candidates
            if it[2]["summary"]["status"] == "playing" and it[2]["cls"]["is_dedicated_music"]
        ]
        if playing_dedicated:
            chosen = playing_dedicated[0]

    if chosen is None:
        playing_any = [
            it for it in active_candidates if it[2]["summary"]["status"] == "playing"
        ]
        if playing_any:
            chosen = playing_any[0]

    if chosen is None and current_aumid:
        for item in active_candidates:
            if item[0] == current_aumid:
                chosen = item
                break

    if chosen is None:
        active_candidates.sort(key=lambda it: it[2]["last_played"], reverse=True)
        chosen = active_candidates[0]

    chosen_id, _chosen_sess, meta = chosen
    summary = meta["summary"]
    controls = meta["controls"]
    pb_info = meta["pb_info"]
    pos_sec = meta["pos_sec"]
    dur_sec = meta["dur_sec"]
    has_timeline = meta["has_timeline"]
    cls = meta["cls"]
    display_title = summary["title"]
    display_artist = summary["artist"]

    # Cache artwork bytes keyed by (session_id, raw_title, raw_artist)
    art_url = ""
    has_artwork = False
    track_key = f"{chosen_id}|{summary['raw_title']}|{summary['raw_artist']}"
    thumb_ref = meta["thumb_ref"]

    if thumb_ref is not None and summary["raw_title"]:
        with _ARTWORK_LOCK:
            cached = _SMTC_ARTWORK_CACHE.get(chosen_id)
        if cached is not None and cached[0] == track_key:
            art_hash = cached[1]
            has_artwork = True
            art_url = f"/api/music/artwork?session={quote(chosen_id, safe='')}&h={art_hash}"
        else:
            img = await _read_thumbnail_bytes(thumb_ref)
            if img is not None:
                raw_bytes, mime = img
                art_hash = hashlib.sha1(raw_bytes).hexdigest()[:12]
                with _ARTWORK_LOCK:
                    _SMTC_ARTWORK_CACHE[chosen_id] = (track_key, art_hash, mime, raw_bytes)
                    _prune_artwork_cache()
                has_artwork = True
                art_url = f"/api/music/artwork?session={quote(chosen_id, safe='')}&h={art_hash}"

    for s in visible_sessions:
        s["is_active"] = s["id"] == chosen_id

    shuffle_active = None
    try:
        if pb_info is not None and pb_info.is_shuffle_active is not None:
            shuffle_active = bool(pb_info.is_shuffle_active)
    except Exception:
        shuffle_active = None

    return {
        "supported": True,
        "available": True,
        "has_track": bool(display_title),
        "lyrics_eligible": bool(cls["lyrics_eligible"]),
        "session_id": chosen_id,
        "app_name": summary["app_name"],
        "status": summary["status"],
        "is_playing": summary["status"] == "playing",
        "title": display_title,
        "raw_title": summary["raw_title"],
        "artist": display_artist,
        "raw_artist": summary["raw_artist"],
        "album": summary["album"],
        "genres": meta["genres"],
        "position_sec": pos_sec,
        "duration_sec": dur_sec,
        "has_timeline": has_timeline,
        "has_artwork": has_artwork,
        "artwork_url": art_url,
        "shuffle": shuffle_active,
        "controls": {
            "can_play": bool(getattr(controls, "is_play_enabled", True)) if controls else True,
            "can_pause": bool(getattr(controls, "is_pause_enabled", True)) if controls else True,
            "can_toggle": bool(getattr(controls, "is_play_pause_toggle_enabled", True)) if controls else True,
            "can_next": bool(getattr(controls, "is_next_enabled", True)) if controls else True,
            "can_previous": bool(getattr(controls, "is_previous_enabled", True)) if controls else True,
            "can_seek": bool(getattr(controls, "is_playback_position_enabled", False)) if controls else False,
        },
        "sessions": visible_sessions,
        "resumable_sessions": resumable_sessions,
        "filtered_count": filtered_count,
        "server_ts_ms": int(time.time() * 1000),
    }


def get_system_now_playing(
    session_id: str | None = None,
    *,
    allow_paused: bool = False,
) -> dict[str, Any]:
    """Read current Windows SMTC media session state (Spotify, Chrome, Edge, VLC, etc.)."""
    if os.name != "nt":
        return {
            "supported": False,
            "available": False,
            "has_track": False,
            "lyrics_eligible": False,
            "status": "unsupported",
            "sessions": [],
            "resumable_sessions": [],
            "filtered_count": 0,
            "server_ts_ms": int(time.time() * 1000),
        }
    try:
        return _run_smtc_coro(
            lambda: _fetch_smtc_snapshot_async(session_id, allow_paused=allow_paused)
        )
    except ImportError:
        return {
            "supported": False,
            "available": False,
            "has_track": False,
            "lyrics_eligible": False,
            "status": "missing_winrt",
            "error": "Paket winrt-Windows.Media.Control belum terpasang.",
            "sessions": [],
            "resumable_sessions": [],
            "filtered_count": 0,
            "server_ts_ms": int(time.time() * 1000),
        }
    except Exception as exc:
        return {
            "supported": True,
            "available": False,
            "has_track": False,
            "lyrics_eligible": False,
            "status": "error",
            "error": str(exc),
            "sessions": [],
            "resumable_sessions": [],
            "filtered_count": 0,
            "server_ts_ms": int(time.time() * 1000),
        }


def get_cached_smtc_artwork(session_id: str | None = None) -> tuple[bytes, str] | None:
    """Return cached (raw_bytes, mime_type) for the active or requested SMTC session."""
    with _ARTWORK_LOCK:
        if session_id and session_id in _SMTC_ARTWORK_CACHE:
            entry = _SMTC_ARTWORK_CACHE[session_id]
            return entry[3], entry[2]
        if _SMTC_ARTWORK_CACHE:
            first = next(iter(_SMTC_ARTWORK_CACHE.values()))
            return first[3], first[2]
    return None


async def _control_smtc_async(
    action: str,
    session_id: str | None = None,
    position_sec: float | None = None,
) -> tuple[bool, str]:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as GSMTC,
    )

    mgr = await GSMTC.request_async()
    sessions = list(mgr.get_sessions() or [])
    target = None
    if session_id:
        for s in sessions:
            if str(s.source_app_user_model_id or "") == session_id:
                target = s
                break
    if target is None:
        target = mgr.get_current_session()
    if target is None and sessions:
        target = sessions[0]
    if target is None:
        return False, "Tidak ada pemutar media Windows yang aktif."

    target_aumid = str(target.source_app_user_model_id or "")
    act = (action or "").strip().lower()
    if act in ("play", "play_pause", "next", "previous", "seek"):
        _mark_session_user_activated(target_aumid)
    ok = False
    if act == "play_pause":
        try:
            pb = target.get_playback_info()
            status = int(pb.playback_status)
            if status == 4:  # PLAYING
                ok = bool(await target.try_pause_async())
            else:
                ok = bool(await target.try_play_async())
        except Exception:
            ok = False
        if not ok:
            try:
                ok = bool(await target.try_toggle_play_pause_async())
            except Exception:
                ok = False
        if not ok:
            ok = _send_media_key_fallback(_VK_MEDIA_PLAY_PAUSE)
    elif act == "play":
        ok = bool(await target.try_play_async())
        if not ok:
            ok = bool(await target.try_toggle_play_pause_async())
    elif act == "pause":
        ok = bool(await target.try_pause_async())
        if not ok:
            ok = bool(await target.try_toggle_play_pause_async())
    elif act == "next":
        ok = bool(await target.try_skip_next_async())
        if not ok:
            ok = _send_media_key_fallback(_VK_MEDIA_NEXT_TRACK)
    elif act == "previous":
        ok = bool(await target.try_skip_previous_async())
        if not ok:
            ok = _send_media_key_fallback(_VK_MEDIA_PREV_TRACK)
    elif act == "seek":
        if position_sec is None:
            return False, "Posisi seek diperlukan."
        ticks = int(max(0.0, float(position_sec)) * 10_000_000)
        ok = bool(await target.try_change_playback_position_async(ticks))
    else:
        return False, f"Aksi '{action}' tidak dikenal."

    return ok, "" if ok else f"Pemutar tidak mendukung aksi '{act}' saat ini."


def control_system_media(
    action: str,
    *,
    session_id: str | None = None,
    position_sec: float | None = None,
) -> dict[str, Any]:
    """Send a transport control command to the active Windows media session."""
    if os.name != "nt":
        return {"ok": False, "error": "Kontrol media sistem hanya didukung di Windows."}
    try:
        ok, err = _run_smtc_coro(
            lambda: _control_smtc_async(action, session_id=session_id, position_sec=position_sec)
        )
        # Brief wait so media app updates playback state before snapshot
        time.sleep(0.14)
        snapshot = get_system_now_playing(session_id=session_id, allow_paused=True)
        return {"ok": ok, "error": err or None, "now_playing": snapshot}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# 2. Synced & Plain Lyrics Engine (Local .lrc -> Embedded -> LRCLIB)
# ---------------------------------------------------------------------------


def parse_lrc(lrc_text: str) -> list[dict[str, Any]]:
    """Parse standard/enhanced LRC text into sorted [{time_sec, text}] entries."""
    if not lrc_text or not lrc_text.strip():
        return []

    offset_sec = 0.0
    off_match = _LRC_OFFSET_RE.search(lrc_text)
    if off_match:
        try:
            offset_sec = int(off_match.group(1)) / 1000.0
        except ValueError:
            offset_sec = 0.0

    entries: list[dict[str, Any]] = []
    for raw_line in lrc_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        timestamps = list(_LRC_TIME_RE.finditer(line))
        if not timestamps:
            continue
        text = _LRC_TIME_RE.sub("", line).strip()
        # Strip inline word-timing tags like <00:12.34>
        text = re.sub(r"<\d{1,3}:\d{2}(?:[.:]\d{1,3})?>", "", text).strip()
        if not text:
            continue
        for m in timestamps:
            mins = int(m.group(1))
            secs = int(m.group(2))
            frac = m.group(3) or "0"
            if len(frac) == 1:
                frac_sec = int(frac) / 10.0
            elif len(frac) == 2:
                frac_sec = int(frac) / 100.0
            else:
                frac_sec = int(frac[:3]) / 1000.0
            t = max(0.0, mins * 60.0 + secs + frac_sec - offset_sec)
            entries.append({"time_sec": round(t, 2), "text": text})

    entries.sort(key=lambda item: item["time_sec"])
    return entries


def _split_plain_lyrics(text: str) -> list[str]:
    if not text:
        return []
    return [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]


def _read_local_lyrics(track_path: Path) -> dict[str, Any] | None:
    """Check sidecar `.lrc` file or embedded ID3/MP4/Vorbis lyrics."""
    lrc_path = track_path.with_suffix(".lrc")
    if lrc_path.is_file():
        try:
            raw = lrc_path.read_text(encoding="utf-8", errors="replace")
            synced = parse_lrc(raw)
            plain = [row["text"] for row in synced] if synced else _split_plain_lyrics(raw)
            if synced or any(line.strip() for line in plain):
                return {
                    "available": True,
                    "synced": bool(synced),
                    "instrumental": False,
                    "source": "local_lrc",
                    "lrclib_id": None,
                    "track_name": track_path.stem,
                    "artist_name": "",
                    "album_name": "",
                    "duration_sec": None,
                    "synced_lines": synced,
                    "plain_lines": plain,
                    "candidates": [],
                    "stale": False,
                }
        except Exception:
            pass

    # Check embedded audio tags via mutagen
    try:
        import mutagen

        audio = mutagen.File(str(track_path))
        if audio is None or not audio.tags:
            return None

        embedded_text = ""
        tags = audio.tags
        for key in list(tags.keys()):
            k_low = str(key).lower()
            if k_low.startswith("uslt") or k_low in ("©lyr", "lyrics", "unsyncedlyrics"):
                val = tags[key]
                if hasattr(val, "text"):
                    embedded_text = str(val.text or "")
                elif isinstance(val, (list, tuple)) and val:
                    embedded_text = str(val[0] or "")
                else:
                    embedded_text = str(val or "")
                if embedded_text.strip():
                    break

        if embedded_text.strip():
            synced = parse_lrc(embedded_text)
            plain = [row["text"] for row in synced] if synced else _split_plain_lyrics(embedded_text)
            return {
                "available": True,
                "synced": bool(synced),
                "instrumental": False,
                "source": "embedded",
                "lrclib_id": None,
                "track_name": track_path.stem,
                "artist_name": "",
                "album_name": "",
                "duration_sec": None,
                "synced_lines": synced,
                "plain_lines": plain,
                "candidates": [],
                "stale": False,
            }
    except Exception:
        pass
    return None


def _token_recall(target: str, candidate: str) -> float:
    t_tokens = {w for w in target.split() if len(w) > 1}
    c_tokens = {w for w in candidate.split() if len(w) > 1}
    if not t_tokens or not c_tokens:
        return 0.0
    return len(t_tokens & c_tokens) / max(1, len(t_tokens))


def _score_lrclib_candidate(
    item: dict[str, Any],
    target_title: str,
    target_artist: str,
    target_duration: float | None,
) -> float:
    synced = bool((item.get("syncedLyrics") or "").strip())
    plain = bool((item.get("plainLyrics") or "").strip())
    instrumental = bool(item.get("instrumental"))
    if not (synced or plain or instrumental):
        return -100.0

    t_norm = _norm_compare_text(target_title)
    a_norm = _norm_compare_text(target_artist)
    c_title = _norm_compare_text(str(item.get("trackName") or ""))
    c_artist = _norm_compare_text(str(item.get("artistName") or ""))

    if not t_norm or not c_title:
        return -100.0

    # 1. Strict Title Verification (never accept a mismatched title just because syncedLyrics exist)
    title_exact = c_title == t_norm
    shorter_t, longer_t = (t_norm, c_title) if len(t_norm) <= len(c_title) else (c_title, t_norm)
    title_contains = (
        len(shorter_t) >= 4
        and shorter_t in longer_t
        and (len(shorter_t) / max(1, len(longer_t))) >= 0.45
    )
    title_sim = SequenceMatcher(None, t_norm, c_title).ratio()
    title_tok = _token_recall(t_norm, c_title)

    if title_exact:
        title_score = 55.0
    elif title_contains or title_sim >= 0.85:
        title_score = 42.0
    elif title_sim >= 0.62 or title_tok >= 0.65:
        title_score = 30.0
    else:
        return -100.0

    # 2. Strict Artist Verification (or high-bar no-artist gate)
    if a_norm:
        artist_exact = c_artist == a_norm
        shorter_a, longer_a = (a_norm, c_artist) if len(a_norm) <= len(c_artist) else (c_artist, a_norm)
        artist_contains = (
            len(shorter_a) >= 3
            and shorter_a in longer_a
        )
        artist_sim = SequenceMatcher(None, a_norm, c_artist).ratio()
        artist_tok = _token_recall(a_norm, c_artist)
        artist_tok_rev = _token_recall(c_artist, a_norm)
        best_artist_tok = max(artist_tok, artist_tok_rev)

        if artist_exact:
            artist_score = 40.0
        elif artist_contains or best_artist_tok >= 0.75:
            artist_score = 30.0
        elif artist_sim >= 0.52 or best_artist_tok >= 0.50:
            artist_score = 20.0
        else:
            # Completely unrelated artist -> reject
            return -100.0
    else:
        # Without an artist name, demand exact/near-exact title and guard short single words
        if not (title_exact or title_sim >= 0.85):
            return -100.0
        if len(t_norm.split()) == 1 and len(t_norm) <= 10:
            cand_dur = item.get("duration")
            dur_close = (
                target_duration is not None
                and target_duration > 20
                and isinstance(cand_dur, (int, float))
                and cand_dur > 0
                and abs(float(cand_dur) - float(target_duration)) <= 6.0
            )
            if not dur_close:
                return -100.0
        artist_score = 20.0

    # 3. Duration Sanity Check
    dur_score = 0.0
    if target_duration and target_duration > 15:
        cand_dur = item.get("duration")
        if isinstance(cand_dur, (int, float)) and cand_dur > 0:
            diff = abs(float(cand_dur) - float(target_duration))
            if not a_norm and diff > 15.0:
                return -100.0
            if diff > 75.0:
                return -100.0
            if diff <= 3.0:
                dur_score = 18.0
            elif diff <= 8.0:
                dur_score = 10.0
            elif diff <= 20.0:
                dur_score = 4.0
            elif diff > 35.0:
                dur_score = -20.0

    # 4. Synced lyrics acts as a clean tie-breaker, never overrides mismatched metadata
    format_bonus = 14.0 if synced else (6.0 if plain else 2.0)

    return title_score + artist_score + dur_score + format_bonus


def _format_lrclib_result(
    chosen: dict[str, Any],
    candidates_raw: list[dict[str, Any]],
    query_title: str,
    query_artist: str,
) -> dict[str, Any]:
    synced_raw = str(chosen.get("syncedLyrics") or "").strip()
    plain_raw = str(chosen.get("plainLyrics") or "").strip()
    instrumental = bool(chosen.get("instrumental"))

    synced_lines = parse_lrc(synced_raw) if synced_raw else []
    if plain_raw:
        plain_lines = _split_plain_lyrics(plain_raw)
    elif synced_lines:
        plain_lines = [row["text"] for row in synced_lines]
    else:
        plain_lines = []

    candidates: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for c in candidates_raw[:8]:
        cid = c.get("id")
        if cid is None or cid in seen_ids:
            continue
        if not (c.get("syncedLyrics") or c.get("plainLyrics") or c.get("instrumental")):
            continue
        seen_ids.add(int(cid))
        candidates.append(
            {
                "id": int(cid),
                "track_name": str(c.get("trackName") or ""),
                "artist_name": str(c.get("artistName") or ""),
                "album_name": str(c.get("albumName") or ""),
                "duration_sec": round(float(c["duration"])) if isinstance(c.get("duration"), (int, float)) else None,
                "has_synced": bool((c.get("syncedLyrics") or "").strip()),
                "instrumental": bool(c.get("instrumental")),
            }
        )

    return {
        "available": bool(synced_lines or plain_lines or instrumental),
        "synced": bool(synced_lines),
        "instrumental": instrumental and not synced_lines and not plain_lines,
        "source": "lrclib",
        "lrclib_id": int(chosen["id"]) if chosen.get("id") is not None else None,
        "track_name": str(chosen.get("trackName") or query_title),
        "artist_name": str(chosen.get("artistName") or query_artist),
        "album_name": str(chosen.get("albumName") or ""),
        "duration_sec": round(float(chosen["duration"])) if isinstance(chosen.get("duration"), (int, float)) else None,
        "synced_lines": synced_lines,
        "plain_lines": plain_lines,
        "candidates": candidates,
        "query_used": {"title": query_title, "artist": query_artist},
        "stale": False,
    }


def fetch_lyrics(
    title: str,
    artist: str = "",
    *,
    album: str = "",
    duration_sec: float | None = None,
    local_track_id: str | None = None,
    candidate_id: int | None = None,
    force_refresh: bool = False,
    manual: bool = False,
) -> dict[str, Any]:
    """Fetch synced or plain lyrics (local .lrc/embedded first, then LRCLIB with SQLite cache)."""
    # 1. Check local file lyrics first when playing a local track (unless picking LRCLIB candidate)
    if local_track_id and candidate_id is None and not force_refresh:
        local_path = get_local_track_path(local_track_id)
        if local_path is not None:
            local_res = _read_local_lyrics(local_path)
            if local_res is not None:
                local_res["query_used"] = {"title": title, "artist": artist}
                return local_res

    clean_title, clean_artist = normalize_track_query(title, artist)
    if not clean_title and candidate_id is None:
        return {
            "available": False,
            "synced": False,
            "instrumental": False,
            "source": "none",
            "synced_lines": [],
            "plain_lines": [],
            "candidates": [],
            "error": "Judul lagu kosong.",
        }

    if candidate_id is None:
        blocked, block_reason = _is_lyrics_query_blocked(
            clean_title, clean_artist, duration_sec, manual=manual
        )
        if blocked:
            return {
                "available": False,
                "synced": False,
                "instrumental": False,
                "source": "filtered",
                "synced_lines": [],
                "plain_lines": [],
                "candidates": [],
                "query_used": {"title": clean_title, "artist": clean_artist},
                "error": block_reason,
                "stale": False,
            }

    cache_ident = (
        f"id:{candidate_id}"
        if candidate_id is not None
        else f"{clean_artist.lower()}|{clean_title.lower()}|{int(round(duration_sec / 10.0)) if duration_sec else 0}"
    )
    cache_key = f"lyrics:v2:{hashlib.sha1(cache_ident.encode('utf-8')).hexdigest()[:20]}"

    cached_payload, is_fresh, _ = get_cache_entry(cache_key)
    if not force_refresh and is_fresh and isinstance(cached_payload, dict):
        return cached_payload

    try:
        req_headers = {"User-Agent": _USER_AGENT, "Accept": "application/json"}
        if candidate_id is not None:
            resp = http_get(
                f"https://lrclib.net/api/get/{int(candidate_id)}",
                headers=req_headers,
                timeout=_HTTP_TIMEOUT,
                max_retries=1,
                raise_for_status=False,
            )
            if resp.status_code == 200:
                data = resp.json()
                result = _format_lrclib_result(data, [data], clean_title, clean_artist)
                set_cache(cache_key, result, _LYRICS_TTL_SECONDS)
                return result

        candidates: list[dict[str, Any]] = []
        exact_hit: dict[str, Any] | None = None

        # Attempt 1: Exact match endpoint when artist + title exist
        if clean_title and clean_artist:
            params: dict[str, Any] = {
                "track_name": clean_title,
                "artist_name": clean_artist,
            }
            if album and album.strip():
                params["album_name"] = album.strip()
            if duration_sec and duration_sec > 15:
                params["duration"] = int(round(duration_sec))
            r_exact = http_get(
                "https://lrclib.net/api/get",
                params=params,
                headers=req_headers,
                timeout=_HTTP_TIMEOUT,
                max_retries=1,
                raise_for_status=False,
            )
            if r_exact.status_code == 200:
                d = r_exact.json()
                if isinstance(d, dict) and (
                    d.get("syncedLyrics") or d.get("plainLyrics") or d.get("instrumental")
                ):
                    exact_hit = d
                    candidates.append(d)

        # Attempt 2: Search endpoint to gather synced candidates & alternatives
        if exact_hit is None or not (exact_hit.get("syncedLyrics") or "").strip():
            search_queries: list[dict[str, str]] = []
            if clean_title and clean_artist:
                search_queries.append(
                    {"track_name": clean_title, "artist_name": clean_artist}
                )
                stripped_t = _strip_feat(clean_title)
                stripped_a = _strip_feat(clean_artist)
                if stripped_t != clean_title or stripped_a != clean_artist:
                    search_queries.append(
                        {"track_name": stripped_t, "artist_name": stripped_a}
                    )
                search_queries.append({"q": f"{stripped_a} {stripped_t}"})
            elif clean_title:
                search_queries.append({"q": _strip_feat(clean_title)})

            for q_params in search_queries:
                r_search = http_get(
                    "https://lrclib.net/api/search",
                    params=q_params,
                    headers=req_headers,
                    timeout=_HTTP_TIMEOUT,
                    max_retries=1,
                    raise_for_status=False,
                )
                if r_search.status_code == 200:
                    arr = r_search.json()
                    if isinstance(arr, list) and arr:
                        candidates.extend([x for x in arr if isinstance(x, dict)])
                        # Stop early if we found a synced lyric match
                        if any((x.get("syncedLyrics") or "").strip() for x in arr):
                            break

        if candidates:
            # Deduplicate by id while keeping best-scored at top
            unique: dict[int, dict[str, Any]] = {}
            for item in candidates:
                cid = item.get("id")
                if cid is not None and int(cid) not in unique:
                    unique[int(cid)] = item
            scored = [
                (
                    _score_lrclib_candidate(x, clean_title, clean_artist, duration_sec),
                    x,
                )
                for x in unique.values()
            ]
            valid_scored = [pair for pair in scored if pair[0] >= 55.0]
            if valid_scored:
                valid_scored.sort(key=lambda pair: pair[0], reverse=True)
                best = valid_scored[0][1]
                ranked = [pair[1] for pair in valid_scored]
                result = _format_lrclib_result(best, ranked, clean_title, clean_artist)
                set_cache(cache_key, result, _LYRICS_TTL_SECONDS)
                return result

        not_found = {
            "available": False,
            "synced": False,
            "instrumental": False,
            "source": "lrclib",
            "lrclib_id": None,
            "track_name": clean_title,
            "artist_name": clean_artist,
            "album_name": album,
            "duration_sec": round(duration_sec) if duration_sec else None,
            "synced_lines": [],
            "plain_lines": [],
            "candidates": [],
            "query_used": {"title": clean_title, "artist": clean_artist},
            "error": "Lirik belum ditemukan di database LRCLIB.",
            "stale": False,
        }
        # Cache misses briefly (15m) so retries aren't permanently stuck
        set_cache(cache_key, not_found, 900)
        return not_found

    except Exception as exc:
        if isinstance(cached_payload, dict):
            return {**cached_payload, "stale": True}
        return {
            "available": False,
            "synced": False,
            "instrumental": False,
            "source": "lrclib",
            "synced_lines": [],
            "plain_lines": [],
            "candidates": [],
            "query_used": {"title": clean_title, "artist": clean_artist},
            "error": f"Gagal mengambil lirik: {exc}",
            "stale": False,
        }


# ---------------------------------------------------------------------------
# 3. Song Search & Artist Discography (iTunes Search API — Free, Zero Key)
# ---------------------------------------------------------------------------


def _upgrade_artwork_url(url: str | None, size: int = 300) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    return re.sub(r"/\d+x\d+bb\.", f"/{size}x{size}bb.", raw)


def _itunes_item_to_track(item: dict[str, Any]) -> dict[str, Any]:
    ms = item.get("trackTimeMillis")
    dur_sec = round(float(ms) / 1000.0, 1) if isinstance(ms, (int, float)) and ms > 0 else 0.0
    release_raw = str(item.get("releaseDate") or "")
    release_year = release_raw[:4] if len(release_raw) >= 4 and release_raw[:4].isdigit() else ""
    return {
        "id": str(item.get("trackId") or ""),
        "title": str(item.get("trackName") or "").strip(),
        "artist": str(item.get("artistName") or "").strip(),
        "artist_id": str(item.get("artistId") or ""),
        "album": str(item.get("collectionName") or "").strip(),
        "artwork_url": _upgrade_artwork_url(item.get("artworkUrl100"), 300),
        "artwork_small": _upgrade_artwork_url(item.get("artworkUrl100"), 120),
        "duration_sec": dur_sec,
        "preview_url": str(item.get("previewUrl") or "").strip(),
        "release_year": release_year,
        "genre": str(item.get("primaryGenreName") or "").strip(),
        "track_url": str(item.get("trackViewUrl") or "").strip(),
    }


def search_songs(query: str, *, limit: int = 12) -> dict[str, Any]:
    """Search songs & artists via iTunes Search API (includes cover art & 30s audio preview)."""
    clean_q = _clean_space(query)
    if not clean_q:
        return {"available": True, "query": "", "items": [], "count": 0}

    safe_limit = max(1, min(25, int(limit or 12)))
    cache_key = f"music_search:v1:{hashlib.sha1(f'{clean_q.lower()}|{safe_limit}'.encode('utf-8')).hexdigest()[:20]}"
    cached, is_fresh, _ = get_cache_entry(cache_key)
    if is_fresh and isinstance(cached, dict):
        return cached

    try:
        payload = http_get_json(
            "https://itunes.apple.com/search",
            params={
                "term": clean_q,
                "media": "music",
                "entity": "song",
                "country": "ID",
                "limit": safe_limit,
            },
            headers={"User-Agent": _USER_AGENT, "Accept": "application/json"},
            timeout=_HTTP_TIMEOUT,
            max_retries=1,
        )

        raw_results = payload.get("results") or []
        tracks: list[dict[str, Any]] = []
        for row in raw_results:
            if not isinstance(row, dict) or row.get("wrapperType") != "track":
                continue
            track = _itunes_item_to_track(row)
            if track["title"]:
                tracks.append(track)

        result = {
            "available": True,
            "query": clean_q,
            "count": len(tracks),
            "items": tracks,
            "stale": False,
        }
        set_cache(cache_key, result, _SEARCH_TTL_SECONDS)
        return result
    except Exception as exc:
        if isinstance(cached, dict):
            return {**cached, "stale": True}
        return {
            "available": False,
            "query": clean_q,
            "count": 0,
            "items": [],
            "error": f"Gagal mencari lagu: {exc}",
            "stale": False,
        }


def get_artist_profile(artist_name: str, *, artist_id: str | None = None) -> dict[str, Any]:
    """Fetch artist overview, albums, and top songs from iTunes API."""
    clean_name = _clean_space(artist_name)
    clean_id = _clean_space(artist_id or "")
    if not clean_name and not clean_id:
        return {"available": False, "error": "Nama artis diperlukan.", "tracks": [], "albums": []}

    ident = f"id:{clean_id}" if clean_id else f"name:{clean_name.lower()}"
    cache_key = f"music_artist:v1:{hashlib.sha1(ident.encode('utf-8')).hexdigest()[:20]}"
    cached, is_fresh, _ = get_cache_entry(cache_key)
    if is_fresh and isinstance(cached, dict):
        return cached

    try:
        req_headers = {"User-Agent": _USER_AGENT, "Accept": "application/json"}
        raw_results: list[dict[str, Any]] = []
        if clean_id.isdigit():
            r = http_get(
                "https://itunes.apple.com/lookup",
                params={
                    "id": clean_id,
                    "entity": "song",
                    "country": "ID",
                    "limit": 18,
                },
                headers=req_headers,
                timeout=_HTTP_TIMEOUT,
                max_retries=1,
                raise_for_status=False,
            )
            if r.status_code == 200:
                raw_results = r.json().get("results") or []

        if not raw_results and clean_name:
            r = http_get(
                "https://itunes.apple.com/search",
                params={
                    "term": clean_name,
                    "media": "music",
                    "entity": "song",
                    "attribute": "artistTerm",
                    "country": "ID",
                    "limit": 18,
                },
                headers=req_headers,
                timeout=_HTTP_TIMEOUT,
                max_retries=1,
                raise_for_status=False,
            )
            if r.status_code == 200:
                raw_results = r.json().get("results") or []

        if not raw_results and clean_name:
            r = http_get(
                "https://itunes.apple.com/search",
                params={
                    "term": clean_name,
                    "media": "music",
                    "entity": "song",
                    "country": "ID",
                    "limit": 18,
                },
                headers=req_headers,
                timeout=_HTTP_TIMEOUT,
                max_retries=1,
                raise_for_status=False,
            )
            if r.status_code == 200:
                raw_results = r.json().get("results") or []

        artist_meta: dict[str, Any] = {}
        tracks: list[dict[str, Any]] = []
        seen_titles: set[str] = set()
        albums_map: dict[str, dict[str, Any]] = {}

        for row in raw_results:
            if not isinstance(row, dict):
                continue
            if row.get("wrapperType") == "artist":
                artist_meta = {
                    "name": str(row.get("artistName") or clean_name),
                    "artist_id": str(row.get("artistId") or clean_id),
                    "genre": str(row.get("primaryGenreName") or ""),
                    "artist_url": str(row.get("artistLinkUrl") or ""),
                }
                continue
            if row.get("wrapperType") != "track":
                continue

            track = _itunes_item_to_track(row)
            if not track["title"]:
                continue

            # If we searched by name without ID, prioritize rows whose artist actually matches
            if not clean_id and clean_name:
                if clean_name.lower() not in track["artist"].lower() and track["artist"].lower() not in clean_name.lower():
                    continue

            dedup_key = f"{track['title'].lower()}|{track['album'].lower()}"
            if dedup_key in seen_titles:
                continue
            seen_titles.add(dedup_key)
            tracks.append(track)

            if track["album"] and track["album"] not in albums_map:
                albums_map[track["album"]] = {
                    "name": track["album"],
                    "artwork_url": track["artwork_small"] or track["artwork_url"],
                    "release_year": track["release_year"],
                }

        resolved_name = artist_meta.get("name") or (tracks[0]["artist"] if tracks else clean_name)
        resolved_id = artist_meta.get("artist_id") or (tracks[0]["artist_id"] if tracks else clean_id)
        resolved_genre = artist_meta.get("genre") or (tracks[0]["genre"] if tracks else "")
        resolved_artwork = tracks[0]["artwork_url"] if tracks else ""

        result = {
            "available": bool(tracks or artist_meta),
            "name": resolved_name,
            "artist_id": resolved_id,
            "genre": resolved_genre,
            "artwork_url": resolved_artwork,
            "artist_url": artist_meta.get("artist_url") or "",
            "track_count": len(tracks),
            "tracks": tracks[:15],
            "albums": list(albums_map.values())[:6],
            "stale": False,
        }
        set_cache(cache_key, result, _ARTIST_TTL_SECONDS)
        return result
    except Exception as exc:
        if isinstance(cached, dict):
            return {**cached, "stale": True}
        return {
            "available": False,
            "name": clean_name,
            "tracks": [],
            "albums": [],
            "error": f"Gagal memuat info artis: {exc}",
            "stale": False,
        }


# ---------------------------------------------------------------------------
# 4. Local Music Library & Audio Metadata (`mutagen`)
# ---------------------------------------------------------------------------


def _track_id_for_path(path: Path) -> str:
    norm = str(path.resolve()).lower()
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def _default_music_folder() -> Path | None:
    candidate = Path.home() / "Music"
    return candidate if candidate.is_dir() else None


def get_configured_music_sources() -> tuple[list[str], list[str]]:
    raw_folders = get_setting("music_folders", [])
    raw_files = get_setting("music_files", [])
    folders = [str(f).strip() for f in (raw_folders if isinstance(raw_folders, list) else []) if str(f).strip()]
    files = [str(f).strip() for f in (raw_files if isinstance(raw_files, list) else []) if str(f).strip()]
    return folders, files


def add_music_folder(folder_path: str) -> dict[str, Any]:
    clean = (folder_path or "").strip().strip('"')
    p = Path(clean)
    if not clean or not p.is_dir():
        raise ValueError("Folder musik tidak ditemukan.")
    resolved = str(p.resolve())
    folders, _ = get_configured_music_sources()
    if resolved.lower() not in {f.lower() for f in folders}:
        folders.append(resolved)
        update_settings({"music_folders": folders})
    return scan_local_music_library()


def remove_music_folder(folder_path: str) -> dict[str, Any]:
    target = (folder_path or "").strip().lower()
    folders, _ = get_configured_music_sources()
    next_folders = [f for f in folders if f.lower() != target]
    update_settings({"music_folders": next_folders})
    return scan_local_music_library()


def add_music_files(file_paths: list[str]) -> dict[str, Any]:
    _, files = get_configured_music_sources()
    existing = {f.lower() for f in files}
    added = 0
    for raw in file_paths:
        p = Path(str(raw).strip().strip('"'))
        if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS:
            resolved = str(p.resolve())
            if resolved.lower() not in existing:
                files.append(resolved)
                existing.add(resolved.lower())
                added += 1
    if added:
        update_settings({"music_files": files})
    return scan_local_music_library()


def remove_music_file(track_id: str) -> dict[str, Any]:
    path = get_local_track_path(track_id)
    if path is not None:
        target = str(path.resolve()).lower()
        _, files = get_configured_music_sources()
        next_files = [f for f in files if f.lower() != target]
        if len(next_files) != len(files):
            update_settings({"music_files": next_files})
    return scan_local_music_library()


def _extract_local_metadata(path: Path, track_id: str) -> dict[str, Any]:
    """Read title, artist, album, duration, artwork presence, and local lyrics presence."""
    stem = _FILENAME_TRACKNUM_RE.sub("", path.stem).strip() or path.stem
    fallback_title, fallback_artist = normalize_track_query(stem, "")

    title = fallback_title
    artist = fallback_artist or "Artis tidak diketahui"
    album = ""
    duration_sec = 0.0
    has_artwork = False
    has_local_lyrics = path.with_suffix(".lrc").is_file()

    try:
        import mutagen

        audio = mutagen.File(str(path), easy=True)
        if audio is not None:
            if getattr(audio, "info", None) and getattr(audio.info, "length", None):
                duration_sec = round(float(audio.info.length), 1)
            tags = audio.tags or {}
            if tags.get("title"):
                title = str(tags["title"][0]).strip() or title
            if tags.get("artist"):
                artist = str(tags["artist"][0]).strip() or artist
            elif tags.get("albumartist"):
                artist = str(tags["albumartist"][0]).strip() or artist
            if tags.get("album"):
                album = str(tags["album"][0]).strip()

        raw_audio = mutagen.File(str(path))
        if raw_audio is not None:
            if not duration_sec and getattr(raw_audio, "info", None) and getattr(raw_audio.info, "length", None):
                duration_sec = round(float(raw_audio.info.length), 1)
            if getattr(raw_audio, "pictures", None):
                has_artwork = True
            raw_tags = raw_audio.tags
            if raw_tags:
                for k in raw_tags.keys():
                    ks = str(k)
                    kl = ks.lower()
                    if ks.startswith("APIC") or ks == "covr" or kl == "metadata_block_picture":
                        has_artwork = True
                    if kl.startswith("uslt") or kl in ("©lyr", "lyrics", "unsyncedlyrics"):
                        has_local_lyrics = True
    except Exception:
        pass

    return {
        "id": track_id,
        "title": title,
        "artist": artist,
        "album": album,
        "duration_sec": duration_sec,
        "ext": path.suffix.lower().lstrip("."),
        "filename": path.name,
        "folder": str(path.parent),
        "has_artwork": has_artwork,
        "artwork_url": f"/api/music/local/artwork/{track_id}" if has_artwork else "",
        "stream_url": f"/api/music/local/stream/{track_id}",
        "has_local_lyrics": has_local_lyrics,
    }


def scan_local_music_library() -> dict[str, Any]:
    """Scan configured folders, individually added files, and default ~/Music folder."""
    folders, explicit_files = get_configured_music_sources()
    default_dir = _default_music_folder()

    scan_dirs: list[Path] = []
    seen_dirs: set[str] = set()
    for f in folders:
        p = Path(f)
        if p.is_dir():
            key = str(p.resolve()).lower()
            if key not in seen_dirs:
                seen_dirs.add(key)
                scan_dirs.append(p)
    if default_dir is not None:
        key = str(default_dir.resolve()).lower()
        if key not in seen_dirs:
            seen_dirs.add(key)
            scan_dirs.append(default_dir)

    discovered_paths: list[Path] = []
    seen_files: set[str] = set()
    max_tracks = 300

    for raw_f in explicit_files:
        p = Path(raw_f)
        if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS:
            fk = str(p.resolve()).lower()
            if fk not in seen_files:
                seen_files.add(fk)
                discovered_paths.append(p)

    for directory in scan_dirs:
        if len(discovered_paths) >= max_tracks:
            break
        try:
            for root, _dirs, filenames in os.walk(directory):
                if len(discovered_paths) >= max_tracks:
                    break
                for fname in sorted(filenames):
                    p = Path(root) / fname
                    if p.suffix.lower() not in AUDIO_EXTENSIONS:
                        continue
                    fk = str(p.resolve()).lower()
                    if fk not in seen_files:
                        seen_files.add(fk)
                        discovered_paths.append(p)
                        if len(discovered_paths) >= max_tracks:
                            break
        except Exception:
            continue

    tracks: list[dict[str, Any]] = []
    with _LOCAL_LOCK:
        next_index: dict[str, dict[str, Any]] = {}
        for p in discovered_paths:
            try:
                mtime = p.stat().st_mtime
            except OSError:
                continue
            tid = _track_id_for_path(p)
            existing = _LOCAL_TRACK_INDEX.get(tid)
            if existing is not None and existing.get("mtime") == mtime:
                meta = existing["meta"]
            else:
                meta = _extract_local_metadata(p, tid)
            next_index[tid] = {"path": p.resolve(), "mtime": mtime, "meta": meta}
            tracks.append(meta)

        _LOCAL_TRACK_INDEX.clear()
        _LOCAL_TRACK_INDEX.update(next_index)

    tracks.sort(key=lambda t: (t["artist"].lower(), t["title"].lower()))

    return {
        "available": True,
        "default_music_dir": str(default_dir) if default_dir else "",
        "folders": folders,
        "explicit_files_count": len(explicit_files),
        "count": len(tracks),
        "tracks": tracks,
    }


def get_local_track_path(track_id: str) -> Path | None:
    with _LOCAL_LOCK:
        entry = _LOCAL_TRACK_INDEX.get(track_id)
    if entry is None:
        scan_local_music_library()
        with _LOCAL_LOCK:
            entry = _LOCAL_TRACK_INDEX.get(track_id)
    if entry is None:
        return None
    path: Path = entry["path"]
    return path if path.is_file() else None


def extract_local_artwork_bytes(track_id: str) -> tuple[bytes, str] | None:
    """Extract embedded cover art bytes & MIME type from a local audio file."""
    path = get_local_track_path(track_id)
    if path is None:
        return None
    try:
        import mutagen

        audio = mutagen.File(str(path))
        if audio is None:
            return None

        # FLAC / Ogg pictures
        pictures = getattr(audio, "pictures", None)
        if pictures:
            pic = pictures[0]
            if getattr(pic, "data", None):
                return bytes(pic.data), _detect_image_mime(bytes(pic.data), str(getattr(pic, "mime", "")))

        tags = audio.tags
        if not tags:
            return None

        # ID3 APIC (MP3)
        for key in list(tags.keys()):
            if str(key).startswith("APIC"):
                frame = tags[key]
                data = bytes(getattr(frame, "data", b"") or b"")
                if data:
                    return data, _detect_image_mime(data, str(getattr(frame, "mime", "")))

        # MP4/M4A covr
        if "covr" in tags and tags["covr"]:
            data = bytes(tags["covr"][0])
            if data:
                return data, _detect_image_mime(data)
    except Exception:
        return None
    return None


def pick_local_music_dialog(mode: str = "folder") -> dict[str, Any]:
    """Open an isolated native Windows folder or audio-file picker dialog.

    Runs inside a short-lived STA PowerShell subprocess with CREATE_NO_WINDOW so it
    never touches or destabilizes pywebview's WinForms/WebView2 thread.
    """
    if os.name != "nt":
        return {"ok": False, "cancelled": False, "error": "Dialog native hanya didukung di Windows."}

    clean_mode = "files" if (mode or "").strip().lower() == "files" else "folder"

    if clean_mode == "folder":
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$dlg = New-Object System.Windows.Forms.FolderBrowserDialog; "
            "$dlg.Description = 'Pilih folder berisi file lagu (MP3, FLAC, M4A, WAV, OGG)'; "
            "$dlg.ShowNewFolderButton = $false; "
            "$top = New-Object System.Windows.Forms.Form; "
            "$top.TopMost = $true; "
            "if ($dlg.ShowDialog($top) -eq [System.Windows.Forms.DialogResult]::OK) { "
            "  [Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
            "  Write-Output $dlg.SelectedPath "
            "}"
        )
    else:
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$dlg = New-Object System.Windows.Forms.OpenFileDialog; "
            "$dlg.Title = 'Pilih file lagu untuk Rainy Music Player'; "
            "$dlg.Filter = 'Audio Files (*.mp3;*.m4a;*.flac;*.wav;*.ogg;*.opus;*.aac)|*.mp3;*.m4a;*.flac;*.wav;*.ogg;*.opus;*.aac'; "
            "$dlg.Multiselect = $true; "
            "$top = New-Object System.Windows.Forms.Form; "
            "$top.TopMost = $true; "
            "if ($dlg.ShowDialog($top) -eq [System.Windows.Forms.DialogResult]::OK) { "
            "  [Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
            "  $dlg.FileNames | ForEach-Object { Write-Output $_ } "
            "}"
        )

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            creationflags=creation_flags,
        )
        lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
        if not lines:
            return {"ok": True, "cancelled": True, "paths": []}
        if clean_mode == "folder":
            library = add_music_folder(lines[0])
            return {"ok": True, "cancelled": False, "paths": [lines[0]], "library": library}
        library = add_music_files(lines)
        return {"ok": True, "cancelled": False, "paths": lines, "library": library}
    except Exception as exc:
        return {"ok": False, "cancelled": False, "error": str(exc)}
