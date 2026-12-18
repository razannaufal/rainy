"""Phase 6B: Proactive Micro-Care, Win32 Fullscreen Auto-Quiet & Zero-Token Daily Briefing.

Design guarantees:
- Zero Gemini tokens for all local nudges and structured Daily Briefing.
- Respects Windows fullscreen / D3D game / presentation mode via native
  `shell32.SHQueryUserNotificationState` so Rainy stays politely silent during focus/gaming.
- Eye-break 20-20-20 / hydration reminders default to OFF (opt-in 45m or 60m) to avoid noise.
- Hardware RAM nudge only triggers if RAM >= 92% continuously for >= 60 seconds.
"""

from __future__ import annotations

import ctypes
from datetime import datetime
import os
import threading
import time
from typing import Any

from backend.config import DEFAULT_CITY
from backend.database import get_all_settings
from backend.tools.news import fetch_news
from backend.tools.prayer import get_prayer_snapshot
from backend.tools.todos import list_todos
from backend.tools.weather import get_weather_snapshot

# Windows QUERY_USER_NOTIFICATION_STATE values
QUNS_NOT_PRESENT = 1
QUNS_BUSY = 2
QUNS_RUNNING_D3D_FULL_SCREEN = 3
QUNS_PRESENTATION_MODE = 4
QUNS_ACCEPTS_NOTIFICATIONS = 5
QUNS_QUIET_TIME = 6
QUNS_APP = 7

_QUIET_REASONS: dict[int, str] = {
    QUNS_NOT_PRESENT: "Layar terkunci atau idle",
    QUNS_BUSY: "Aplikasi layar penuh sedang aktif",
    QUNS_RUNNING_D3D_FULL_SCREEN: "Mode game fullscreen aktif",
    QUNS_PRESENTATION_MODE: "Mode presentasi aktif",
    QUNS_QUIET_TIME: "Mode senyap Windows aktif",
}

_DAYS_ID = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
_MONTHS_ID = (
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)

_LOCK = threading.Lock()
_QUNS_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_CARE_STATE: dict[str, Any] = {
    "high_ram_since": None,
    "last_low_batt_ts": 0.0,
    "last_high_ram_ts": 0.0,
    "eye_break_anchor_ts": time.monotonic(),
    "eye_break_minutes_prev": 0,
    "notified_prayers": set(),  # set of "YYYY-MM-DD:PrayerName:soon|now"
    "active_nudge": None,
    "dismissed_ids": set(),
}

_HARDWARE_COOLDOWN_SEC = 15 * 60.0
_HIGH_RAM_SUSTAINED_SEC = 60.0
_NUDGE_TTL_SEC = 12.0


def get_fullscreen_quiet_state() -> dict[str, Any]:
    """Check whether Windows is currently in fullscreen/game/presentation mode."""
    now = time.monotonic()
    with _LOCK:
        if _QUNS_CACHE["data"] is not None and (now - _QUNS_CACHE["ts"]) < 2.5:
            return dict(_QUNS_CACHE["data"])

    result = {
        "is_quiet": False,
        "state_code": QUNS_ACCEPTS_NOTIFICATIONS,
        "reason": "",
    }
    if os.name == "nt":
        try:
            state = ctypes.c_int(0)
            hr = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
            if hr == 0:
                code = int(state.value)
                is_quiet = code in _QUIET_REASONS
                result = {
                    "is_quiet": is_quiet,
                    "state_code": code,
                    "reason": _QUIET_REASONS.get(code, ""),
                }
        except Exception:
            pass

    with _LOCK:
        _QUNS_CACHE["ts"] = now
        _QUNS_CACHE["data"] = result
    return dict(result)


def _make_nudge(
    *,
    nudge_id: str,
    kind: str,
    title: str,
    message: str,
    action: str = "",
    action_label: str = "",
) -> dict[str, Any]:
    return {
        "id": nudge_id,
        "kind": kind,  # "prayer" | "hardware" | "eye_break"
        "title": title,
        "message": message,
        "action": action,
        "action_label": action_label,
        "created_ts": time.monotonic(),
    }


def evaluate_micro_care(
    telemetry: dict[str, Any] | None = None,
    prayer: dict[str, Any] | None = None,
    settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate gentle Micro-Care reminders while honoring Fullscreen Auto-Quiet."""
    st = settings if settings is not None else get_all_settings()
    care_prayer = bool(st.get("care_prayer_enabled", True))
    care_hardware = bool(st.get("care_hardware_enabled", True))
    care_fullscreen = bool(st.get("care_fullscreen_quiet", True))
    ram_threshold = max(60.0, min(98.0, float(st.get("threshold_ram_percent") or 92)))
    batt_threshold = max(5.0, min(40.0, float(st.get("threshold_battery_low") or 15)))
    eye_minutes = int(st.get("care_eye_break_minutes") or 0)
    if eye_minutes not in (0, 45, 60):
        eye_minutes = 0

    quiet_info = get_fullscreen_quiet_state()
    is_suppressed = bool(care_fullscreen and quiet_info["is_quiet"])

    now_mono = time.monotonic()
    today_str = datetime.now().strftime("%Y-%m-%d")
    telemetry = telemetry or {}
    ram = telemetry.get("ram") or {}
    battery = telemetry.get("battery") or {}

    with _LOCK:
        # Reset eye-break timer whenever user switches interval from Off -> On or changes cadence
        if eye_minutes != _CARE_STATE["eye_break_minutes_prev"]:
            _CARE_STATE["eye_break_minutes_prev"] = eye_minutes
            _CARE_STATE["eye_break_anchor_ts"] = now_mono

        # Track sustained RAM >= threshold continuously for >= 60s
        ram_pct = ram.get("percent")
        if isinstance(ram_pct, (int, float)) and ram_pct >= ram_threshold:
            if _CARE_STATE["high_ram_since"] is None:
                _CARE_STATE["high_ram_since"] = now_mono
        else:
            _CARE_STATE["high_ram_since"] = None

        # Clear expired active nudge
        existing = _CARE_STATE["active_nudge"]
        if existing is not None:
            if (now_mono - float(existing.get("created_ts", 0))) > _NUDGE_TTL_SEC:
                _CARE_STATE["active_nudge"] = None
                existing = None

        if is_suppressed:
            return {
                "fullscreen_quiet": quiet_info,
                "suppressed": True,
                "active_nudge": None,
            }

        # Prune stale prayer keys from previous calendar days
        _CARE_STATE["notified_prayers"] = {
            k for k in _CARE_STATE["notified_prayers"] if k.startswith(f"{today_str}:")
        }

        candidate: dict[str, Any] | None = None

        # 1. Prayer reminder (10m before & exact time)
        if care_prayer and prayer and prayer.get("available"):
            nxt = prayer.get("next_prayer") or {}
            mins = nxt.get("minutes_until")
            pname = str(nxt.get("name") or "").strip()
            ptime = str(nxt.get("time") or "").strip()
            if pname and isinstance(mins, (int, float)):
                if 0.0 <= mins <= 1.2:
                    key = f"{today_str}:{pname}:now"
                    if key not in _CARE_STATE["notified_prayers"]:
                        _CARE_STATE["notified_prayers"].add(key)
                        candidate = _make_nudge(
                            nudge_id=f"prayer-{today_str}-{pname}-now",
                            kind="prayer",
                            title=f"Waktu {pname}",
                            message=f"Sudah masuk waktu sholat {pname} ({ptime}).",
                        )
                elif 1.2 < mins <= 10.0:
                    key = f"{today_str}:{pname}:soon"
                    if key not in _CARE_STATE["notified_prayers"]:
                        _CARE_STATE["notified_prayers"].add(key)
                        m_int = max(1, int(round(mins)))
                        candidate = _make_nudge(
                            nudge_id=f"prayer-{today_str}-{pname}-soon",
                            kind="prayer",
                            title=f"{pname} {m_int}m lagi",
                            message=f"Menjelang waktu {pname} pukul {ptime}.",
                        )

        # 2. Smart hardware alerts (Battery <= 15% unplugged OR RAM >= 92% for >= 60s)
        if candidate is None and care_hardware:
            batt_avail = bool(battery.get("available"))
            batt_pct = battery.get("percent")
            batt_chg = bool(battery.get("is_charging"))
            if (
                batt_avail
                and not batt_chg
                and isinstance(batt_pct, (int, float))
                and batt_pct <= batt_threshold
                and (now_mono - _CARE_STATE["last_low_batt_ts"]) >= _HARDWARE_COOLDOWN_SEC
            ):
                _CARE_STATE["last_low_batt_ts"] = now_mono
                candidate = _make_nudge(
                    nudge_id=f"batt-{int(now_mono)}",
                    kind="hardware",
                    title=f"Baterai {int(round(batt_pct))}%",
                    message="Baterai menipis. Sambungkan charger agar kerja tetap aman.",
                )
            elif (
                _CARE_STATE["high_ram_since"] is not None
                and (now_mono - _CARE_STATE["high_ram_since"]) >= _HIGH_RAM_SUSTAINED_SEC
                and (now_mono - _CARE_STATE["last_high_ram_ts"]) >= _HARDWARE_COOLDOWN_SEC
            ):
                _CARE_STATE["last_high_ram_ts"] = now_mono
                candidate = _make_nudge(
                    nudge_id=f"ram-{int(now_mono)}",
                    kind="hardware",
                    title=f"RAM {int(round(float(ram_pct or 92)))}%",
                    message="Pemakaian RAM tinggi > 1 menit. Cek 3 proses terberat.",
                    action="open_processes",
                    action_label="Cek Proses",
                )

        # 3. 20-20-20 Eye break & hydration reminder (strictly opt-in, default OFF)
        if candidate is None and eye_minutes > 0:
            elapsed = now_mono - float(_CARE_STATE["eye_break_anchor_ts"])
            if elapsed >= eye_minutes * 60.0:
                _CARE_STATE["eye_break_anchor_ts"] = now_mono
                candidate = _make_nudge(
                    nudge_id=f"eye-{int(now_mono)}",
                    kind="eye_break",
                    title="Istirahat Mata 20-20-20",
                    message=f"Sudah {eye_minutes} menit di depan layar. Alihkan pandangan 20 detik dan minum air.",
                )

        if candidate is not None and candidate["id"] not in _CARE_STATE["dismissed_ids"]:
            _CARE_STATE["active_nudge"] = candidate
            existing = candidate

        public_nudge = None
        if existing is not None:
            public_nudge = {
                "id": existing["id"],
                "kind": existing["kind"],
                "title": existing["title"],
                "message": existing["message"],
                "action": existing["action"],
                "action_label": existing["action_label"],
            }

        return {
            "fullscreen_quiet": quiet_info,
            "suppressed": False,
            "active_nudge": public_nudge,
        }


def acknowledge_nudge(nudge_id: str | None = None, *, reset_eye_break: bool = False) -> dict[str, Any]:
    """Dismiss the currently active Micro-Care nudge cleanly."""
    clean_id = (nudge_id or "").strip()
    with _LOCK:
        if clean_id:
            _CARE_STATE["dismissed_ids"].add(clean_id)
            if len(_CARE_STATE["dismissed_ids"]) > 50:
                _CARE_STATE["dismissed_ids"] = set(list(_CARE_STATE["dismissed_ids"])[-25:])
        active = _CARE_STATE["active_nudge"]
        if active is not None and (not clean_id or active.get("id") == clean_id):
            if active.get("kind") == "eye_break" or reset_eye_break:
                _CARE_STATE["eye_break_anchor_ts"] = time.monotonic()
            _CARE_STATE["active_nudge"] = None
        elif reset_eye_break:
            _CARE_STATE["eye_break_anchor_ts"] = time.monotonic()
    return {"ok": True}


def build_daily_briefing(city: str | None = None) -> dict[str, Any]:
    """Generate a fast Zero-Token structured Daily Briefing (weather, prayer, todos, news)."""
    settings = get_all_settings()
    target_city = (city or str(settings.get("city") or DEFAULT_CITY)).strip() or DEFAULT_CITY

    now = datetime.now()
    hour = now.hour
    if 4 <= hour < 11:
        greeting = "Selamat Pagi"
    elif 11 <= hour < 15:
        greeting = "Selamat Siang"
    elif 15 <= hour < 18:
        greeting = "Selamat Sore"
    else:
        greeting = "Selamat Malam"

    date_label = f"{_DAYS_ID[now.weekday()]}, {now.day} {_MONTHS_ID[now.month]} {now.year}"

    weather = get_weather_snapshot(target_city)
    prayer = get_prayer_snapshot(target_city)
    todos_data = list_todos(include_done=False)
    news_data = fetch_news("tech", force_refresh=False, limit=3)

    # Weather + umbrella advice
    weather_summary: dict[str, Any] = {
        "available": False,
        "city": target_city,
        "temp_c": None,
        "condition": "Cuaca belum termuat",
        "precip_prob_max": None,
        "umbrella_advice": "Periksa cuaca sebelum bepergian.",
        "needs_umbrella": False,
    }
    if weather and weather.get("available"):
        precip = weather.get("precip_prob_max")
        is_rain = bool(weather.get("is_rain"))
        needs_umbrella = is_rain or (isinstance(precip, (int, float)) and precip >= 50)
        if is_rain:
            advice = "Sedang hujan, siapkan payung bila keluar."
        elif isinstance(precip, (int, float)) and precip >= 50:
            advice = f"Peluang hujan {int(precip)}%, sebaiknya bawa payung."
        elif isinstance(precip, (int, float)) and precip >= 30:
            advice = f"Ada peluang hujan ringan ({int(precip)}%)."
        else:
            advice = "Cuaca cukup bersahabat, aman tanpa payung."
        weather_summary = {
            "available": True,
            "city": weather.get("city") or target_city,
            "temp_c": weather.get("temp_c"),
            "condition": weather.get("condition") or "Berawan",
            "precip_prob_max": precip,
            "umbrella_advice": advice,
            "needs_umbrella": needs_umbrella,
        }

    # Next prayer
    prayer_summary: dict[str, Any] = {"available": False, "name": None, "time": None, "countdown_label": None}
    if prayer and prayer.get("available") and prayer.get("next_prayer"):
        nxt = prayer["next_prayer"]
        prayer_summary = {
            "available": True,
            "name": nxt.get("name"),
            "time": nxt.get("time"),
            "countdown_label": nxt.get("countdown_label"),
        }

    # Priority tasks (top 3 active)
    active_items = todos_data.get("items") or []
    high_count = sum(1 for t in active_items if t.get("priority") == "high")
    top_tasks = [
        {
            "id": t["id"],
            "title": t["title"],
            "priority": t["priority"],
            "due_time": t.get("due_time") or "",
        }
        for t in active_items[:3]
    ]

    # Top 3 Indonesian tech headlines
    top_news = [
        {
            "title": a.get("title"),
            "source": a.get("source"),
            "age_label": a.get("age_label"),
            "url": a.get("url"),
        }
        for a in (news_data.get("articles") or [])[:3]
    ]

    # Build compact prompt for optional 1-click AI narrative summary
    prompt_lines = [
        f"Buatkan ringkasan harian singkat (maksimal 3 kalimat hangat dan langsung ke inti) untuk {greeting.lower()} ini:",
        f"- Lokasi: {weather_summary['city']}, Cuaca: {weather_summary['temp_c']}°C ({weather_summary['condition']}), {weather_summary['umbrella_advice']}",
    ]
    if prayer_summary["available"]:
        prompt_lines.append(
            f"- Sholat berikutnya: {prayer_summary['name']} pukul {prayer_summary['time']} ({prayer_summary['countdown_label']})"
        )
    if top_tasks:
        t_str = "; ".join(t["title"] for t in top_tasks)
        prompt_lines.append(f"- Tugas aktif ({len(active_items)} total, {high_count} prioritas tinggi): {t_str}")
    else:
        prompt_lines.append("- Tugas aktif: bersih (0 tugas tersisa)")
    if top_news:
        n_str = "; ".join(f"{n['title']} ({n['source']})" for n in top_news)
        prompt_lines.append(f"- Berita tech utama: {n_str}")

    return {
        "greeting": greeting,
        "date_label": date_label,
        "generated_at": now.strftime("%H:%M"),
        "weather": weather_summary,
        "prayer": prayer_summary,
        "todos": {
            "active_count": len(active_items),
            "high_priority_count": high_count,
            "top_items": top_tasks,
        },
        "news": top_news,
        "ai_prompt": "\n".join(prompt_lines),
    }
