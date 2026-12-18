"""Open-Meteo Weather & Geocoding Tool (PRD Phase 2 — Free, Zero API Key).

- Geocodes city names (cached 7 days in SQLite api_cache + built-in Indonesia fallbacks).
- Fetches current weather & daily high/low from Open-Meteo (cached 15 minutes).
- Supplies weather_code to Rainy's real-time mascot state machine (triggers `rain` state).
"""

from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timezone
from typing import Any

from backend.config import DEFAULT_CITY
from backend.database import get_cache_entry, set_cache
from backend.http_client import http_get_json
from backend.state_engine import RAIN_WMO_CODES

WEATHER_TTL_SECONDS = 10 * 60       # 10 minutes
GEO_TTL_SECONDS = 7 * 24 * 3600     # 7 days
_HTTP_TIMEOUT = 9.0
_METAR_TIMEOUT = 3.5
_METAR_MAX_AGE_SECONDS = 90 * 60
_METAR_CORROBORATE_KM = 25.0
_METAR_UPGRADE_KM = 15.0
_DRIZZLE_WMO_CODES = {51, 53, 55, 56, 57}
_LIGHT_RAIN_WMO_CODES = {61, 80}

# Built-in fallback coordinates for common Indonesian cities (offline-resilient)
_KNOWN_CITIES: dict[str, dict[str, Any]] = {
    "depok": {"name": "Depok", "country": "Indonesia", "lat": -6.4025, "lon": 106.7942},
    "jakarta": {"name": "Jakarta", "country": "Indonesia", "lat": -6.2088, "lon": 106.8456},
    "bogor": {"name": "Bogor", "country": "Indonesia", "lat": -6.5971, "lon": 106.8060},
    "tangerang": {"name": "Tangerang", "country": "Indonesia", "lat": -6.1783, "lon": 106.6319},
    "bekasi": {"name": "Bekasi", "country": "Indonesia", "lat": -6.2383, "lon": 106.9756},
    "bandung": {"name": "Bandung", "country": "Indonesia", "lat": -6.9175, "lon": 107.6191},
    "surabaya": {"name": "Surabaya", "country": "Indonesia", "lat": -7.2575, "lon": 112.7521},
    "yogyakarta": {"name": "Yogyakarta", "country": "Indonesia", "lat": -7.7956, "lon": 110.3695},
    "jogja": {"name": "Yogyakarta", "country": "Indonesia", "lat": -7.7956, "lon": 110.3695},
    "semarang": {"name": "Semarang", "country": "Indonesia", "lat": -6.9667, "lon": 110.4167},
    "malang": {"name": "Malang", "country": "Indonesia", "lat": -7.9666, "lon": 112.6326},
    "solo": {"name": "Surakarta", "country": "Indonesia", "lat": -7.5755, "lon": 110.8243},
    "surakarta": {"name": "Surakarta", "country": "Indonesia", "lat": -7.5755, "lon": 110.8243},
    "medan": {"name": "Medan", "country": "Indonesia", "lat": 3.5952, "lon": 98.6722},
    "palembang": {"name": "Palembang", "country": "Indonesia", "lat": -2.9761, "lon": 104.7754},
    "makassar": {"name": "Makassar", "country": "Indonesia", "lat": -5.1477, "lon": 119.4327},
    "denpasar": {"name": "Denpasar", "country": "Indonesia", "lat": -8.6705, "lon": 115.2126},
    "bali": {"name": "Denpasar", "country": "Indonesia", "lat": -8.6705, "lon": 115.2126},
    "batam": {"name": "Batam", "country": "Indonesia", "lat": 1.0456, "lon": 104.0305},
    "balikpapan": {"name": "Balikpapan", "country": "Indonesia", "lat": -1.2379, "lon": 116.8529},
    "padang": {"name": "Padang", "country": "Indonesia", "lat": -0.9471, "lon": 100.4172},
    "pekanbaru": {"name": "Pekanbaru", "country": "Indonesia", "lat": 0.5071, "lon": 101.4478},
    "banjarmasin": {"name": "Banjarmasin", "country": "Indonesia", "lat": -3.3186, "lon": 114.5944},
    "manado": {"name": "Manado", "country": "Indonesia", "lat": 1.4748, "lon": 124.8421},
    "pontianak": {"name": "Pontianak", "country": "Indonesia", "lat": -0.0263, "lon": 109.3425},
}

_WMO_MAP: dict[int, tuple[str, str]] = {
    0: ("Cerah", "sun"),
    1: ("Cerah Berawan", "cloud-sun"),
    2: ("Berawan Sebagian", "cloud-sun"),
    3: ("Mendung", "cloud"),
    45: ("Berkabut", "cloud-fog"),
    48: ("Kabut Tebal", "cloud-fog"),
    51: ("Gerimis Ringan", "cloud-drizzle"),
    53: ("Gerimis Sedang", "cloud-drizzle"),
    55: ("Gerimis Lebat", "cloud-drizzle"),
    56: ("Gerimis Dingin", "cloud-drizzle"),
    57: ("Gerimis Beku", "cloud-drizzle"),
    61: ("Hujan Ringan", "cloud-rain"),
    63: ("Hujan Sedang", "cloud-rain"),
    65: ("Hujan Lebat", "cloud-rain"),
    66: ("Hujan Dingin", "cloud-rain"),
    67: ("Hujan Beku", "cloud-rain"),
    71: ("Salju Ringan", "cloud-snow"),
    73: ("Salju Sedang", "cloud-snow"),
    75: ("Salju Lebat", "cloud-snow"),
    77: ("Butiran Salju", "cloud-snow"),
    80: ("Hujan Lokal Ringan", "cloud-rain"),
    81: ("Hujan Lokal Sedang", "cloud-rain"),
    82: ("Hujan Lokal Deras", "cloud-rain"),
    85: ("Hujan Salju Ringan", "cloud-snow"),
    86: ("Hujan Salju Lebat", "cloud-snow"),
    95: ("Badai Petir", "cloud-lightning"),
    96: ("Badai Petir Ringan", "cloud-lightning"),
    99: ("Badai Petir Lebat", "cloud-lightning"),
}

_IN_FLIGHT_LOCK = threading.Lock()
_IN_FLIGHT_CITIES: set[str] = set()
_LAST_ATTEMPT: dict[str, float] = {}
_RETRY_BACKOFF_SECONDS = 45.0


def _city_slug(city: str | None) -> str:
    clean = " ".join((city or DEFAULT_CITY).strip().lower().split())
    return clean or DEFAULT_CITY.lower()


def detect_city_by_ip() -> dict[str, Any]:
    """Optional lightweight IP-based city detection (never logs or stores user IP)."""
    providers = (
        ("https://ipwho.is/", ("city", "region", "country")),
        ("https://ipapi.co/json/", ("city", "region", "country_name")),
    )
    for url, (city_k, reg_k, country_k) in providers:
        try:
            data = http_get_json(url, timeout=6.0, max_retries=1)
            if not isinstance(data, dict):
                continue
            if data.get("success") is False or data.get("error"):
                continue
            city = str(data.get(city_k) or "").strip()
            if city:
                return {
                    "ok": True,
                    "city": city,
                    "region": str(data.get(reg_k) or "").strip(),
                    "country": str(data.get(country_k) or "Indonesia").strip(),
                }
        except Exception:
            continue
    return {
        "ok": False,
        "city": "",
        "error": "Tidak dapat mendeteksi kota otomatis. Periksa koneksi internet atau ketik kota secara manual.",
    }


def describe_wmo_code(code: int | None) -> tuple[str, str]:
    if code is None:
        return ("Tidak diketahui", "cloud")
    return _WMO_MAP.get(int(code), ("Berawan", "cloud"))


def resolve_city_coordinates(city: str) -> dict[str, Any]:
    """Resolve city name into {name, country, lat, lon} using SQLite cache + Open-Meteo geocoding."""
    slug = _city_slug(city)
    cache_key = f"geo:v1:{slug}"
    cached, is_fresh, _ = get_cache_entry(cache_key)
    if cached and is_fresh:
        return cached

    if slug in _KNOWN_CITIES:
        geo = dict(_KNOWN_CITIES[slug])
        set_cache(cache_key, geo, GEO_TTL_SECONDS)
        return geo

    try:
        data = http_get_json(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city.strip(), "count": 1, "language": "id", "format": "json"},
            timeout=_HTTP_TIMEOUT,
            max_retries=2,
        )
        results = (data or {}).get("results") or []
        if results:
            top = results[0]
            geo = {
                "name": top.get("name") or city.strip(),
                "country": top.get("country") or "Indonesia",
                "lat": float(top["latitude"]),
                "lon": float(top["longitude"]),
            }
            set_cache(cache_key, geo, GEO_TTL_SECONDS)
            return geo
    except Exception:
        pass

    if cached:
        return cached
    return dict(_KNOWN_CITIES.get(DEFAULT_CITY.lower(), _KNOWN_CITIES["jakarta"]))


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def _parse_metar_wx(wx_string: str | None) -> dict[str, Any]:
    """Parse METAR wxString into active station-level precipitation signals (ignoring VC vicinity)."""
    tokens = [tok.strip().upper() for tok in str(wx_string or "").split() if tok.strip()]
    active_tokens = [tok for tok in tokens if not tok.startswith("VC")]
    has_thunder = any("TS" in tok for tok in active_tokens)
    has_rain = any(("RA" in tok or "SH" in tok or "GR" in tok) for tok in active_tokens)
    has_drizzle = any("DZ" in tok for tok in active_tokens)
    return {
        "has_active_precip": bool(has_rain or has_drizzle or has_thunder),
        "has_thunder": has_thunder,
        "has_rain": has_rain,
        "has_drizzle": has_drizzle,
        "raw": " ".join(tokens),
    }


def _fetch_nearby_metar(lat: float, lon: float) -> dict[str, Any] | None:
    """Best-effort fetch of nearest live ICAO METAR ground observation within ~25 km."""
    try:
        delta = 0.25
        rows = http_get_json(
            "https://aviationweather.gov/api/data/metar",
            params={
                "bbox": f"{lat - delta:.4f},{lon - delta:.4f},{lat + delta:.4f},{lon + delta:.4f}",
                "format": "json",
            },
            timeout=_METAR_TIMEOUT,
            max_retries=0,
        )
        if not isinstance(rows, list) or not rows:
            return None

        now_ts = time.time()
        best: dict[str, Any] | None = None
        best_dist = _METAR_CORROBORATE_KM + 1.0

        for row in rows:
            if not isinstance(row, dict):
                continue
            st_lat = row.get("lat")
            st_lon = row.get("lon")
            if st_lat is None or st_lon is None:
                continue
            dist = _haversine_km(lat, lon, float(st_lat), float(st_lon))
            if dist > _METAR_CORROBORATE_KM or dist >= best_dist:
                continue

            obs_ts: float | None = None
            if isinstance(row.get("obsTime"), (int, float)):
                obs_ts = float(row["obsTime"])
            elif isinstance(row.get("reportTime"), str):
                try:
                    dt = datetime.fromisoformat(row["reportTime"].replace("Z", "+00:00"))
                    obs_ts = dt.astimezone(timezone.utc).timestamp()
                except Exception:
                    obs_ts = None

            if obs_ts is not None and (now_ts - obs_ts) > _METAR_MAX_AGE_SECONDS:
                continue

            wx_info = _parse_metar_wx(row.get("wxString"))
            best_dist = dist
            best = {
                "icao": str(row.get("icaoId") or "").strip(),
                "name": str(row.get("name") or "").strip(),
                "distance_km": round(dist, 1),
                **wx_info,
            }
        return best
    except Exception:
        return None


def _cloud_code_from_cover(cloud_cover: float | None) -> int:
    cover = 85.0 if cloud_cover is None else float(cloud_cover)
    if cover >= 80.0:
        return 3  # Mendung
    if cover >= 45.0:
        return 2  # Berawan Sebagian
    if cover >= 15.0:
        return 1  # Cerah Berawan
    return 0      # Cerah


def _calibrate_weather_code(
    raw_code: int | None,
    *,
    precipitation_mm: float | None = None,
    cloud_cover: float | None = None,
    metar: dict[str, Any] | None = None,
) -> tuple[int | None, bool]:
    """Calibrate coarse NWP model drizzle bias using actual precipitation & live METAR observations.

    Open-Meteo's global forecast grid often emits WMO 51/53/55 (drizzle) for trace 0.05-0.45 mm
    convective moisture over a 15-25 km cell even when the sky is only overcast/dry on the ground.
    Returns `(effective_code, was_calibrated)`.
    """
    if raw_code is None:
        return (None, False)

    code = int(raw_code)
    precip = float(precipitation_mm) if precipitation_mm is not None else 0.0
    metar_dry = bool(
        metar
        and float(metar.get("distance_km", 999)) <= _METAR_CORROBORATE_KM
        and not metar.get("has_active_precip")
    )
    metar_wet_near = bool(
        metar
        and float(metar.get("distance_km", 999)) <= _METAR_UPGRADE_KM
        and metar.get("has_active_precip")
    )

    # 1. Suppress trace NWP model drizzle when precipitation is minimal and not confirmed wet
    if code in _DRIZZLE_WMO_CODES:
        if metar and metar.get("has_active_precip"):
            return (code, False)
        if precip < 0.6 or (precip < 1.0 and metar_dry):
            return (_cloud_code_from_cover(cloud_cover), True)
        return (code, False)

    # 2. Suppress trace NWP light rain when precipitation is negligible & station confirms dry
    if code in _LIGHT_RAIN_WMO_CODES:
        if precip < 0.25 or (precip < 0.5 and metar_dry):
            return (_cloud_code_from_cover(cloud_cover), True)
        return (code, False)

    # 3. Upgrade dry forecast when a very close live ground station (<=15 km) observes active rain
    if code not in RAIN_WMO_CODES and metar_wet_near and metar:
        if metar.get("has_thunder"):
            return (95, True)
        if metar.get("has_rain"):
            return (61, True)
        if metar.get("has_drizzle"):
            return (51, True)

    return (code, False)


def fetch_weather_sync(city: str | None = None, force_refresh: bool = False) -> dict[str, Any]:
    """Fetch current weather & today's high/low from Open-Meteo (calibrated with live METAR)."""
    clean_city = (city or DEFAULT_CITY).strip() or DEFAULT_CITY
    slug = _city_slug(clean_city)
    cache_key = f"weather:v2:{slug}"

    cached, is_fresh, _ = get_cache_entry(cache_key)
    if cached and is_fresh and not force_refresh:
        return {**cached, "cached": True, "stale": False}

    geo = resolve_city_coordinates(clean_city)
    try:
        raw = http_get_json(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": geo["lat"],
                "longitude": geo["lon"],
                "current": (
                    "temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "is_day,precipitation,rain,showers,weather_code,cloud_cover,wind_speed_10m"
                ),
                "hourly": "precipitation_probability",
                "daily": (
                    "temperature_2m_max,temperature_2m_min,"
                    "precipitation_probability_max,weather_code"
                ),
                "timezone": "auto",
                "forecast_days": 1,
                "forecast_hours": 3,
            },
            timeout=_HTTP_TIMEOUT,
            max_retries=2,
        )

        cur = raw.get("current") or {}
        hourly = raw.get("hourly") or {}
        daily = raw.get("daily") or {}

        raw_code = cur.get("weather_code")
        raw_code_int = int(raw_code) if raw_code is not None else None
        precip_mm = (
            round(float(cur["precipitation"]), 2)
            if cur.get("precipitation") is not None
            else None
        )
        cloud_cover = (
            int(round(float(cur["cloud_cover"])))
            if cur.get("cloud_cover") is not None
            else None
        )

        metar = _fetch_nearby_metar(geo["lat"], geo["lon"])
        effective_code, was_calibrated = _calibrate_weather_code(
            raw_code_int,
            precipitation_mm=precip_mm,
            cloud_cover=cloud_cover,
            metar=metar,
        )
        condition_label, icon = describe_wmo_code(effective_code)

        def _first(lst: Any) -> Any:
            return lst[0] if isinstance(lst, list) and lst else None

        prob_now_raw = _first(hourly.get("precipitation_probability"))
        prob_max_raw = _first(daily.get("precipitation_probability_max"))
        prob_now = int(round(float(prob_now_raw))) if prob_now_raw is not None else None
        prob_max = int(round(float(prob_max_raw))) if prob_max_raw is not None else None

        source_label = (
            f"Open-Meteo + METAR {metar['icao']}"
            if metar and metar.get("icao")
            else "Open-Meteo"
        )

        payload: dict[str, Any] = {
            "available": True,
            "city": geo.get("name") or clean_city,
            "country": geo.get("country") or "Indonesia",
            "latitude": geo["lat"],
            "longitude": geo["lon"],
            "temp_c": round(float(cur["temperature_2m"]), 1)
            if cur.get("temperature_2m") is not None
            else None,
            "feels_like_c": round(float(cur["apparent_temperature"]), 1)
            if cur.get("apparent_temperature") is not None
            else None,
            "humidity_percent": int(round(float(cur["relative_humidity_2m"])))
            if cur.get("relative_humidity_2m") is not None
            else None,
            "wind_kmh": round(float(cur["wind_speed_10m"]), 1)
            if cur.get("wind_speed_10m") is not None
            else None,
            "precipitation_mm": precip_mm,
            "cloud_cover": cloud_cover,
            "is_day": bool(cur.get("is_day", 1)),
            "weather_code": effective_code,
            "raw_weather_code": raw_code_int,
            "calibrated": was_calibrated,
            "metar_station": metar.get("icao") if metar else None,
            "condition": condition_label,
            "icon": icon,
            "is_rain": bool(effective_code is not None and effective_code in RAIN_WMO_CODES),
            "temp_max_c": round(float(_first(daily.get("temperature_2m_max"))), 1)
            if _first(daily.get("temperature_2m_max")) is not None
            else None,
            "temp_min_c": round(float(_first(daily.get("temperature_2m_min"))), 1)
            if _first(daily.get("temperature_2m_min")) is not None
            else None,
            "precip_prob_now": prob_now,
            "precip_prob_max": prob_now if prob_now is not None else prob_max,
            "precip_prob_daily_max": prob_max,
            "updated_at": datetime.now().strftime("%H:%M"),
            "source": source_label,
            "cached": False,
        }
        set_cache(cache_key, payload, WEATHER_TTL_SECONDS)
        return payload
    except Exception as exc:
        if cached:
            return {**cached, "cached": True, "stale": True}
        return {
            "available": False,
            "city": clean_city,
            "temp_c": None,
            "weather_code": None,
            "condition": "Cuaca tidak tersedia",
            "icon": "cloud",
            "is_rain": False,
            "error": str(exc),
            "cached": False,
        }


def trigger_weather_refresh_async(city: str | None = None, force_refresh: bool = False) -> None:
    """Kick off a non-blocking single-flight background refresh for weather."""
    target_city = (city or DEFAULT_CITY).strip() or DEFAULT_CITY
    slug = _city_slug(target_city)
    now = time.monotonic()
    with _IN_FLIGHT_LOCK:
        if slug in _IN_FLIGHT_CITIES:
            return
        if not force_refresh and (now - _LAST_ATTEMPT.get(slug, 0.0)) < _RETRY_BACKOFF_SECONDS:
            return
        _IN_FLIGHT_CITIES.add(slug)
        _LAST_ATTEMPT[slug] = now

    def _worker() -> None:
        try:
            fetch_weather_sync(target_city, force_refresh=force_refresh)
        finally:
            with _IN_FLIGHT_LOCK:
                _IN_FLIGHT_CITIES.discard(slug)

    threading.Thread(target=_worker, name=f"RainyWeather-{slug}", daemon=True).start()


def get_weather_snapshot(city: str | None = None) -> dict[str, Any] | None:
    """Zero-latency cache read for dashboard polling; auto-refreshes in background if stale."""
    target_city = (city or DEFAULT_CITY).strip() or DEFAULT_CITY
    slug = _city_slug(target_city)
    cache_key = f"weather:v2:{slug}"
    cached, is_fresh, _ = get_cache_entry(cache_key)
    if cached and is_fresh:
        return {**cached, "cached": True, "stale": False}

    trigger_weather_refresh_async(target_city, force_refresh=False)
    if cached:
        return {**cached, "cached": True, "stale": True}
    return None
