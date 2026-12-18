"""Islamic Prayer Times Tool (PRD Phase 2 — Kemenag RI via Aladhan API, Free).

- Uses Aladhan API with method=20 (Kementerian Agama Republik Indonesia) for accurate Indonesian times.
- Falls back to coordinate-based lookup via weather.resolve_city_coordinates() if city lookup fails.
- Caches daily schedule in SQLite api_cache; dynamically computes next prayer countdown locally.
- Supplies next_prayer_minutes to Rainy's state machine (triggers `prayer` state <= 10 min before prayer).
"""

from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timedelta
from typing import Any

from backend.config import DEFAULT_CITY
from backend.database import get_cache_entry, set_cache
from backend.http_client import http_get_json
from backend.tools.weather import resolve_city_coordinates

PRAYER_TTL_SECONDS = 18 * 3600  # 18 hours (keyed per calendar day)
_HTTP_TIMEOUT = 9.0

_PRAYER_ORDER: tuple[tuple[str, str], ...] = (
    ("Fajr", "Subuh"),
    ("Dhuhr", "Dzuhur"),
    ("Asr", "Ashar"),
    ("Maghrib", "Maghrib"),
    ("Isha", "Isya"),
)

_IN_FLIGHT_LOCK = threading.Lock()
_IN_FLIGHT_KEYS: set[str] = set()
_LAST_ATTEMPT: dict[str, float] = {}
_RETRY_BACKOFF_SECONDS = 45.0


def _city_slug(city: str | None) -> str:
    clean = " ".join((city or DEFAULT_CITY).strip().lower().split())
    return clean or DEFAULT_CITY.lower()


def _clean_hhmm(raw: str | None) -> str | None:
    if not raw:
        return None
    m = re.search(r"(\d{1,2}):(\d{2})", str(raw))
    if not m:
        return None
    return f"{int(m.group(1)):02d}:{int(m.group(2)):02d}"


def _format_countdown(minutes: float) -> tuple[str, str]:
    """Return (scannable_countdown_label, compact_peek_label_suffix)."""
    total_min = max(0, int(round(minutes)))
    if total_min <= 0:
        return ("Sekarang", "Sekarang")
    if total_min < 60:
        return (f"Dalam {total_min} menit", f"{total_min}m")
    hours = total_min // 60
    rem = total_min % 60
    if rem == 0:
        return (f"Dalam {hours} jam", f"{hours}j")
    return (f"Dalam {hours}j {rem}m", f"{hours}j {rem}m")


def _enrich_prayer_schedule(base: dict[str, Any], *, cached: bool, stale: bool = False) -> dict[str, Any]:
    """Compute live next-prayer countdown locally from cached HH:MM timings."""
    timings: dict[str, str] = base.get("timings") or {}
    now = datetime.now()
    today = now.date()

    next_name = "Subuh"
    next_time_str = timings.get("Subuh") or "04:30"
    next_dt: datetime | None = None
    active_prayer = "Isya"

    schedule_list: list[dict[str, Any]] = []
    parsed_today: list[tuple[str, str, datetime]] = []

    for _api_key, label in _PRAYER_ORDER:
        hhmm = timings.get(label)
        if not hhmm:
            continue
        try:
            hh, mm = [int(p) for p in hhmm.split(":")]
            dt = datetime(today.year, today.month, today.day, hh, mm)
            parsed_today.append((label, hhmm, dt))
        except ValueError:
            continue

    for label, hhmm, dt in parsed_today:
        if dt <= now:
            active_prayer = label
        elif next_dt is None:
            next_name = label
            next_time_str = hhmm
            next_dt = dt

    if next_dt is None and parsed_today:
        # All 5 prayers today have passed -> next is tomorrow's Subuh
        first_label, first_hhmm, first_dt = parsed_today[0]
        next_name = first_label
        next_time_str = first_hhmm
        next_dt = first_dt + timedelta(days=1)

    if next_dt is not None:
        minutes_until = max(0.0, (next_dt - now).total_seconds() / 60.0)
    else:
        minutes_until = None

    for label, hhmm, dt in parsed_today:
        schedule_list.append(
            {
                "name": label,
                "time": hhmm,
                "passed": dt <= now,
                "is_current": label == active_prayer,
                "is_next": label == next_name and next_dt is not None and next_dt.date() == today,
            }
        )

    if minutes_until is not None:
        countdown_label, short_cd = _format_countdown(minutes_until)
        quick_peek_label = f"{next_name} {short_cd}"
        is_near = 0.0 <= minutes_until <= 10.0
    else:
        countdown_label = "-"
        quick_peek_label = None
        is_near = False

    return {
        "available": True,
        "city": base.get("city") or DEFAULT_CITY,
        "date": base.get("date") or today.isoformat(),
        "hijri_date": base.get("hijri_date"),
        "method": base.get("method") or "Kemenag RI",
        "imsak": base.get("imsak"),
        "sunrise": base.get("sunrise"),
        "timings": timings,
        "schedule": schedule_list,
        "current_prayer": active_prayer,
        "next_prayer": {
            "name": next_name,
            "time": next_time_str,
            "minutes_until": round(minutes_until, 1) if minutes_until is not None else None,
            "countdown_label": countdown_label,
            "quick_peek_label": quick_peek_label,
            "is_near": is_near,
        },
        "updated_at": base.get("updated_at"),
        "source": base.get("source") or "Aladhan (Kemenag RI)",
        "cached": cached,
        "stale": stale,
    }


def _parse_aladhan_response(data: dict[str, Any], city: str, date_str: str) -> dict[str, Any] | None:
    inner = data.get("data") or {}
    raw_timings = inner.get("timings") or {}
    timings: dict[str, str] = {}
    for api_key, label in _PRAYER_ORDER:
        cleaned = _clean_hhmm(raw_timings.get(api_key))
        if cleaned:
            timings[label] = cleaned
    if len(timings) < 5:
        return None

    date_info = inner.get("date") or {}
    hijri = date_info.get("hijri") or {}
    hijri_label = None
    if hijri.get("day") and (hijri.get("month") or {}).get("en") and hijri.get("year"):
        hijri_label = f"{hijri['day']} {hijri['month']['en']} {hijri['year']} H"

    return {
        "city": city,
        "date": date_str,
        "hijri_date": hijri_label,
        "method": "Kemenag RI",
        "imsak": _clean_hhmm(raw_timings.get("Imsak")),
        "sunrise": _clean_hhmm(raw_timings.get("Sunrise")),
        "timings": timings,
        "updated_at": datetime.now().strftime("%H:%M"),
        "source": "Aladhan (Kemenag RI)",
    }


def fetch_prayer_sync(city: str | None = None, force_refresh: bool = False) -> dict[str, Any]:
    """Fetch today's prayer schedule (cached per day in SQLite api_cache)."""
    clean_city = (city or DEFAULT_CITY).strip() or DEFAULT_CITY
    slug = _city_slug(clean_city)
    today_str = datetime.now().strftime("%Y-%m-%d")
    cache_key = f"prayer:v1:{slug}:{today_str}"

    cached, is_fresh, _ = get_cache_entry(cache_key)
    if cached and is_fresh and not force_refresh:
        return _enrich_prayer_schedule(cached, cached=True)

    # Try coordinate lookup first (fast & accurate with Kemenag method=20),
    # or Aladhan timingsByCity as secondary fallback.
    geo = resolve_city_coordinates(clean_city)
    parsed: dict[str, Any] | None = None
    last_error = ""

    try:
        date_dmy = datetime.now().strftime("%d-%m-%Y")
        raw = http_get_json(
            f"https://api.aladhan.com/v1/timings/{date_dmy}",
            params={
                "latitude": geo["lat"],
                "longitude": geo["lon"],
                "method": 20,  # Kemenag RI
            },
            timeout=_HTTP_TIMEOUT,
            max_retries=2,
        )
        parsed = _parse_aladhan_response(raw, geo.get("name") or clean_city, today_str)

        if parsed is None:
            raw2 = http_get_json(
                f"https://api.aladhan.com/v1/timingsByCity/{date_dmy}",
                params={
                    "city": clean_city,
                    "country": "Indonesia",
                    "method": 20,
                },
                timeout=_HTTP_TIMEOUT,
                max_retries=1,
            )
            parsed = _parse_aladhan_response(raw2, clean_city, today_str)
    except Exception as exc:
        last_error = str(exc)

    if parsed is not None:
        set_cache(cache_key, parsed, PRAYER_TTL_SECONDS)
        return _enrich_prayer_schedule(parsed, cached=False)

    if cached:
        return _enrich_prayer_schedule(cached, cached=True, stale=True)

    return {
        "available": False,
        "city": clean_city,
        "date": today_str,
        "timings": {},
        "schedule": [],
        "next_prayer": None,
        "error": last_error or "Jadwal sholat tidak tersedia",
        "cached": False,
    }


def trigger_prayer_refresh_async(city: str | None = None, force_refresh: bool = False) -> None:
    """Kick off a non-blocking single-flight background refresh for prayer times."""
    target_city = (city or DEFAULT_CITY).strip() or DEFAULT_CITY
    slug = _city_slug(target_city)
    today_str = datetime.now().strftime("%Y-%m-%d")
    key = f"{slug}:{today_str}"
    now = time.monotonic()

    with _IN_FLIGHT_LOCK:
        if key in _IN_FLIGHT_KEYS:
            return
        if not force_refresh and (now - _LAST_ATTEMPT.get(key, 0.0)) < _RETRY_BACKOFF_SECONDS:
            return
        _IN_FLIGHT_KEYS.add(key)
        _LAST_ATTEMPT[key] = now

    def _worker() -> None:
        try:
            fetch_prayer_sync(target_city, force_refresh=force_refresh)
        finally:
            with _IN_FLIGHT_LOCK:
                _IN_FLIGHT_KEYS.discard(key)

    threading.Thread(target=_worker, name=f"RainyPrayer-{slug}", daemon=True).start()


def get_prayer_snapshot(city: str | None = None) -> dict[str, Any] | None:
    """Zero-latency cache read for dashboard polling; dynamically recomputes countdown."""
    target_city = (city or DEFAULT_CITY).strip() or DEFAULT_CITY
    slug = _city_slug(target_city)
    today_str = datetime.now().strftime("%Y-%m-%d")
    cache_key = f"prayer:v1:{slug}:{today_str}"
    cached, is_fresh, _ = get_cache_entry(cache_key)
    if cached and is_fresh:
        return _enrich_prayer_schedule(cached, cached=True)

    trigger_prayer_refresh_async(target_city, force_refresh=False)
    if cached:
        return _enrich_prayer_schedule(cached, cached=True, stale=True)
    return None
