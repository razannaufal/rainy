"""Real-time Rainy Mascot State Priority Machine (PRD Section 5.3)."""

from __future__ import annotations

from typing import Any

VALID_STATES = (
    "normal",
    "rain",
    "hot",
    "low-battery",
    "charging",
    "prayer",
    "thinking",
)

# Open-Meteo WMO codes indicating drizzle, rain, showers, or thunderstorms
RAIN_WMO_CODES = (
    set(range(51, 68))
    | {80, 81, 82}
    | set(range(95, 100))
)


def evaluate_mascot_state(
    telemetry: dict[str, Any] | None = None,
    *,
    is_thinking: bool = False,
    weather_code: int | None = None,
    weather_condition: str | None = None,
    next_prayer_minutes: float | None = None,
    override_state: str | None = None,
    thresholds: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate mascot visual state following exact PRD priority order.

    Priority:
    1. thinking    — Gemini API is processing
    2. hot         — gpu_temp >= 80°C OR cpu_temp >= 85°C OR ram_percent >= 92%
    3. low-battery — battery exists, percent <= 20%, and not charging
    4. prayer      — <= 10 minutes until next prayer time
    5. charging    — battery exists, charging, percent < 98%
    6. rain        — WMO code in rain/drizzle/storm range
    7. normal      — default
    """
    telemetry = telemetry or {}
    cpu = telemetry.get("cpu") or {}
    ram = telemetry.get("ram") or {}
    gpu = telemetry.get("gpu") or {}
    battery = telemetry.get("battery") or {}

    gpu_temp = gpu.get("temp_c") if gpu.get("available") else None
    cpu_temp = cpu.get("temp_c")
    ram_percent = ram.get("percent")

    has_battery = bool(battery.get("available"))
    battery_percent = battery.get("percent")
    is_charging = bool(battery.get("is_charging"))

    th = thresholds or {}
    gpu_limit = float(th.get("gpu_temp") or 80)
    cpu_limit = float(th.get("cpu_temp") or 85)
    ram_limit = float(th.get("ram_percent") or 92)
    batt_limit = float(th.get("battery_low") or 20)

    auto_state = "normal"
    reason = "Sistem berjalan tenang & normal"

    if is_thinking:
        auto_state = "thinking"
        reason = "Rainy sedang berpikir..."
    elif (
        (gpu_temp is not None and gpu_temp >= gpu_limit)
        or (cpu_temp is not None and cpu_temp >= cpu_limit)
        or (ram_percent is not None and ram_percent >= ram_limit)
    ):
        auto_state = "hot"
        triggers: list[str] = []
        if gpu_temp is not None and gpu_temp >= gpu_limit:
            triggers.append(f"GPU {gpu_temp:.0f}°C")
        if cpu_temp is not None and cpu_temp >= cpu_limit:
            triggers.append(f"CPU {cpu_temp:.0f}°C")
        if ram_percent is not None and ram_percent >= ram_limit:
            triggers.append(f"RAM {ram_percent:.0f}%")
        reason = "Sistem panas/padat (" + ", ".join(triggers) + ")"
    elif (
        has_battery
        and battery_percent is not None
        and battery_percent <= batt_limit
        and not is_charging
    ):
        auto_state = "low-battery"
        reason = f"Baterai menipis ({battery_percent:.0f}%)"
    elif next_prayer_minutes is not None and 0 <= next_prayer_minutes <= 10:
        auto_state = "prayer"
        reason = f"Menjelang waktu sholat ({int(round(next_prayer_minutes))}m lagi)"
    elif (
        has_battery
        and is_charging
        and battery_percent is not None
        and battery_percent < 98
    ):
        auto_state = "charging"
        reason = f"Sedang mengisi daya ({battery_percent:.0f}%)"
    elif weather_code is not None and int(weather_code) in RAIN_WMO_CODES:
        auto_state = "rain"
        reason = "Prakiraan hujan aktif di lokasi kamu"

    clean_override = (override_state or "").strip().lower()
    if clean_override in VALID_STATES:
        return {
            "state": clean_override,
            "auto_state": auto_state,
            "reason": f"Mode preview: {clean_override}",
            "title": None,
            "is_override": True,
        }

    custom_title = None
    if auto_state == "rain" and (weather_condition or "").strip():
        custom_title = str(weather_condition).strip()

    return {
        "state": auto_state,
        "auto_state": auto_state,
        "reason": reason,
        "title": custom_title,
        "is_override": False,
    }
