"""Phase 5A: Safe AST Math Calculator, Instant Converter & Windows Quick Launcher.

Security & Performance Guarantees:
- Zero `eval()` / `exec()`: arithmetic uses a strict Python `ast` allowlist.
- Currency rates cached 24h in SQLite `api_cache` with built-in offline fallback.
- Windows Start Menu `.lnk` indexing runs lazily once and only launches safe indexed IDs.
"""

from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone
import hashlib
import math
import operator
import os
from pathlib import Path
import re
import threading
from typing import Any

from backend.config import DATA_DIR
from backend.database import get_cache_entry, get_setting, set_cache
from backend.http_client import http_get_json

_HTTP_TIMEOUT = 6.0
_RATES_CACHE_KEY = "currency_rates:usd:v1"
_RATES_TTL_SEC = 24 * 3600

# Sensible fallback rates vs 1 USD so currency conversion works offline immediately
_FALLBACK_USD_RATES: dict[str, float] = {
    "USD": 1.0,
    "IDR": 16200.0,
    "EUR": 0.92,
    "GBP": 0.79,
    "JPY": 154.0,
    "SGD": 1.34,
    "MYR": 4.45,
    "AUD": 1.54,
    "KRW": 1390.0,
    "CNY": 7.24,
    "THB": 34.5,
    "HKD": 7.78,
    "CAD": 1.39,
    "CHF": 0.88,
    "SAR": 3.75,
}

_CURRENCY_ALIASES: dict[str, str] = {
    "$": "USD",
    "usd": "USD",
    "dollar": "USD",
    "dolar": "USD",
    "rp": "IDR",
    "idr": "IDR",
    "rupiah": "IDR",
    "eur": "EUR",
    "euro": "EUR",
    "gbp": "GBP",
    "pound": "GBP",
    "jpy": "JPY",
    "yen": "JPY",
    "sgd": "SGD",
    "myr": "MYR",
    "rm": "MYR",
    "ringgit": "MYR",
    "aud": "AUD",
    "krw": "KRW",
    "won": "KRW",
    "cny": "CNY",
    "rmb": "CNY",
    "thb": "THB",
    "baht": "THB",
    "hkd": "HKD",
    "cad": "CAD",
    "chf": "CHF",
    "sar": "SAR",
    "riyal": "SAR",
}

_TZ_OFFSETS_MIN: dict[str, tuple[int, str]] = {
    "wib": (7 * 60, "WIB (UTC+7)"),
    "wita": (8 * 60, "WITA (UTC+8)"),
    "wit": (9 * 60, "WIT (UTC+9)"),
    "utc": (0, "UTC"),
    "gmt": (0, "GMT"),
    "jst": (9 * 60, "JST (UTC+9)"),
    "kst": (9 * 60, "KST (UTC+9)"),
    "sgt": (8 * 60, "SGT (UTC+8)"),
    "myt": (8 * 60, "MYT (UTC+8)"),
    "est": (-5 * 60, "EST (UTC-5)"),
    "edt": (-4 * 60, "EDT (UTC-4)"),
    "pst": (-8 * 60, "PST (UTC-8)"),
    "pdt": (-7 * 60, "PDT (UTC-7)"),
    "cet": (60, "CET (UTC+1)"),
    "bst": (60, "BST (UTC+1)"),
    "ist": (5 * 60 + 30, "IST (UTC+5:30)"),
    "aest": (10 * 60, "AEST (UTC+10)"),
}

# Unit families: unit_alias -> (family, canonical_label, factor_to_base)
_LINEAR_UNITS: dict[str, tuple[str, str, float]] = {
    # Data (decimal-friendly MB/GB/TB in 1024 binary steps for Windows users)
    "b": ("data", "B", 1.0),
    "byte": ("data", "B", 1.0),
    "bytes": ("data", "B", 1.0),
    "kb": ("data", "KB", 1024.0),
    "mb": ("data", "MB", 1024.0**2),
    "gb": ("data", "GB", 1024.0**3),
    "tb": ("data", "TB", 1024.0**4),
    # Data speed
    "kbps": ("speed", "Kbps", 1.0),
    "mbps": ("speed", "Mbps", 1000.0),
    "gbps": ("speed", "Gbps", 1_000_000.0),
    "kbs": ("speed", "KB/s", 8.0),
    "mbs": ("speed", "MB/s", 8000.0),
    "mb/s": ("speed", "MB/s", 8000.0),
    "kb/s": ("speed", "KB/s", 8.0),
    # Length (base = meter)
    "mm": ("length", "mm", 0.001),
    "cm": ("length", "cm", 0.01),
    "m": ("length", "m", 1.0),
    "meter": ("length", "m", 1.0),
    "km": ("length", "km", 1000.0),
    "in": ("length", "in", 0.0254),
    "inch": ("length", "in", 0.0254),
    "ft": ("length", "ft", 0.3048),
    "feet": ("length", "ft", 0.3048),
    "yd": ("length", "yd", 0.9144),
    "mi": ("length", "mi", 1609.344),
    "mile": ("length", "mi", 1609.344),
    "miles": ("length", "mi", 1609.344),
    # Weight (base = gram)
    "mg": ("weight", "mg", 0.001),
    "g": ("weight", "g", 1.0),
    "gram": ("weight", "g", 1.0),
    "kg": ("weight", "kg", 1000.0),
    "ons": ("weight", "ons", 100.0),
    "oz": ("weight", "oz", 28.349523125),
    "lb": ("weight", "lb", 453.59237),
    "lbs": ("weight", "lb", 453.59237),
    "ton": ("weight", "ton", 1_000_000.0),
}

_TEMP_UNITS: dict[str, str] = {
    "c": "°C",
    "celcius": "°C",
    "celsius": "°C",
    "°c": "°C",
    "f": "°F",
    "fahrenheit": "°F",
    "°f": "°F",
    "k": "K",
    "kelvin": "K",
}

_SAFE_BIN_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_SAFE_UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_SAFE_FUNCS: dict[str, Any] = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "floor": math.floor,
    "ceil": math.ceil,
    "pow": pow,
}

_SAFE_CONSTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
}

_CONVERSION_RE = re.compile(
    r"^\s*([+-]?\d+(?:[.,_]\d+)*)\s*([a-zA-Z°/$]+)\s+(?:to|ke|in|->|=)\s+([a-zA-Z°/$]+)\s*$",
    re.IGNORECASE,
)
_TIME_CONV_RE = re.compile(
    r"^\s*(now|sekarang|\d{1,2}[:.]\d{2})\s*([a-zA-Z]+)?\s+(?:to|ke|in|->)\s+([a-zA-Z]+)\s*$",
    re.IGNORECASE,
)
_PCT_OF_RE = re.compile(
    r"^\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:of|dari)\s*(\d+(?:[.,_]\d+)*)\s*$",
    re.IGNORECASE,
)
_PCT_ADD_SUB_RE = re.compile(
    r"^\s*(\d+(?:[.,_]\d+)*)\s*([+-])\s*(\d+(?:[.,]\d+)?)\s*%\s*$"
)

# ---------------------------------------------------------------------------
# Currency Rates Helper (Cached 24h, Non-Blocking Fallback)
# ---------------------------------------------------------------------------

_RATES_REFRESHING = False
_RATES_LOCK = threading.Lock()


def _refresh_rates_bg() -> None:
    global _RATES_REFRESHING
    try:
        data = http_get_json("https://open.er-api.com/v6/latest/USD", timeout=_HTTP_TIMEOUT, max_retries=1)
        raw_rates = (data or {}).get("rates")
        if isinstance(raw_rates, dict) and raw_rates.get("IDR"):
            filtered = {
                code: float(raw_rates[code])
                for code in _FALLBACK_USD_RATES
                if code in raw_rates and isinstance(raw_rates[code], (int, float))
            }
            if filtered:
                set_cache(_RATES_CACHE_KEY, filtered, _RATES_TTL_SEC)
    except Exception:
        pass
    finally:
        with _RATES_LOCK:
            _RATES_REFRESHING = False


def _get_usd_rates() -> tuple[dict[str, float], bool]:
    """Return (rates_dict, is_live_or_cached) without blocking UI latency."""
    global _RATES_REFRESHING
    payload, is_fresh, _ = get_cache_entry(_RATES_CACHE_KEY)
    if isinstance(payload, dict) and payload.get("IDR"):
        if not is_fresh:
            with _RATES_LOCK:
                if not _RATES_REFRESHING:
                    _RATES_REFRESHING = True
                    threading.Thread(target=_refresh_rates_bg, daemon=True).start()
        return {**_FALLBACK_USD_RATES, **payload}, is_fresh

    with _RATES_LOCK:
        if not _RATES_REFRESHING:
            _RATES_REFRESHING = True
            threading.Thread(target=_refresh_rates_bg, daemon=True).start()
    return dict(_FALLBACK_USD_RATES), False


# ---------------------------------------------------------------------------
# 1. Safe AST Math Evaluator & Converter
# ---------------------------------------------------------------------------


def _parse_number(raw: str) -> float:
    s = raw.strip().replace("_", "").replace(" ", "")
    # Handle Indonesian thousands dots like 1.500.000
    if s.count(".") > 1 and "," not in s:
        s = s.replace(".", "")
    elif "," in s and "." not in s:
        parts = s.split(",")
        if len(parts[-1]) == 3 and len(parts) > 1:
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    elif "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    return float(s)


def _format_number(val: float, *, currency: str | None = None) -> str:
    if not math.isfinite(val):
        return "Error"
    if currency == "IDR" or currency == "JPY" or currency == "KRW":
        rounded = round(val)
        return f"{rounded:,}".replace(",", ".")
    if currency:
        return f"{val:,.2f}"
    if abs(val - round(val)) < 1e-9 and abs(val) < 1e15:
        return f"{int(round(val)):,}".replace(",", ".")
    formatted = f"{val:,.6f}".rstrip("0").rstrip(".")
    return formatted


def _eval_ast_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.Name):
        key = node.id.lower()
        if key in _SAFE_CONSTS:
            return _SAFE_CONSTS[key]
        raise ValueError(f"Simbol tidak dikenal: {node.id}")
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARY_OPS:
        return float(_SAFE_UNARY_OPS[type(node.op)](_eval_ast_node(node.operand)))
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_BIN_OPS:
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        if isinstance(node.op, ast.Pow):
            if abs(right) > 1000 or abs(left) > 1e9:
                raise ValueError("Pangkat terlalu besar")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ValueError("Pembagian dengan nol")
        return float(_SAFE_BIN_OPS[type(node.op)](left, right))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = _SAFE_FUNCS.get(node.func.id.lower())
        if fn is None or node.keywords:
            raise ValueError(f"Fungsi tidak diizinkan: {node.func.id}")
        args = [_eval_ast_node(a) for a in node.args]
        return float(fn(*args))
    raise ValueError("Ekspresi matematika tidak didukung")


def evaluate_instant(query: str) -> dict[str, Any] | None:
    """Evaluate safe math expression, currency conversion, unit conversion, or timezone."""
    raw = (query or "").strip()
    if not raw or len(raw) > 160:
        return None

    # A. Timezone conversion (`14:00 wib to jst` or `now to jst`)
    tz_match = _TIME_CONV_RE.match(raw)
    if tz_match:
        time_part = tz_match.group(1).lower()
        src_tz_raw = (tz_match.group(2) or "wib").lower()
        dst_tz_raw = tz_match.group(3).lower()
        if src_tz_raw in _TZ_OFFSETS_MIN and dst_tz_raw in _TZ_OFFSETS_MIN:
            src_off, src_label = _TZ_OFFSETS_MIN[src_tz_raw]
            dst_off, dst_label = _TZ_OFFSETS_MIN[dst_tz_raw]
            if time_part in ("now", "sekarang"):
                now_utc = datetime.now(timezone.utc)
                src_dt = now_utc + timedelta(minutes=src_off)
            else:
                hh, mm = [int(x) for x in time_part.replace(".", ":").split(":")]
                if not (0 <= hh <= 23 and 0 <= mm <= 59):
                    return None
                today = datetime.now(timezone.utc).date()
                src_dt = datetime(today.year, today.month, today.day, hh, mm, tzinfo=timezone.utc)
            dst_dt = src_dt + timedelta(minutes=(dst_off - src_off))
            day_delta = (dst_dt.date() - src_dt.date()).days
            day_note = " (+1 hari)" if day_delta > 0 else (" (-1 hari)" if day_delta < 0 else "")
            result_str = f"{dst_dt.strftime('%H:%M')} {dst_tz_raw.upper()}{day_note}"
            return {
                "kind": "timezone",
                "title": result_str,
                "subtitle": f"{src_dt.strftime('%H:%M')} {src_label} -> {dst_label}",
                "copy_value": dst_dt.strftime("%H:%M"),
            }

    # B. Unit / Currency / Temperature conversion (`150 usd to idr`, `32 gb to mb`, `30 c to f`)
    conv = _CONVERSION_RE.match(raw)
    if conv:
        try:
            val = _parse_number(conv.group(1))
        except ValueError:
            val = None
        if val is not None:
            u_from = conv.group(2).lower()
            u_to = conv.group(3).lower()

            # Currency
            c_from = _CURRENCY_ALIASES.get(u_from)
            c_to = _CURRENCY_ALIASES.get(u_to)
            if c_from and c_to:
                rates, is_live = _get_usd_rates()
                if c_from in rates and c_to in rates:
                    usd_val = val / rates[c_from]
                    out_val = usd_val * rates[c_to]
                    fmt = _format_number(out_val, currency=c_to)
                    prefix = "Rp " if c_to == "IDR" else f"{c_to} "
                    note = "Kurs lokal tersimpan" if is_live else "Kurs estimasi offline"
                    return {
                        "kind": "currency",
                        "title": f"{prefix}{fmt}" if c_to == "IDR" else f"{fmt} {c_to}",
                        "subtitle": f"{_format_number(val)} {c_from} -> {c_to} · {note}",
                        "copy_value": str(round(out_val, 2) if c_to != "IDR" else int(round(out_val))),
                    }

            # Temperature
            t_from = _TEMP_UNITS.get(u_from)
            t_to = _TEMP_UNITS.get(u_to)
            if t_from and t_to:
                if t_from == "°C":
                    c_val = val
                elif t_from == "°F":
                    c_val = (val - 32.0) * 5.0 / 9.0
                else:
                    c_val = val - 273.15
                if t_to == "°C":
                    out_val = c_val
                elif t_to == "°F":
                    out_val = c_val * 9.0 / 5.0 + 32.0
                else:
                    out_val = c_val + 273.15
                fmt = f"{out_val:.2f}".rstrip("0").rstrip(".")
                return {
                    "kind": "unit",
                    "title": f"{fmt} {t_to}",
                    "subtitle": f"{val:g} {t_from} -> {t_to}",
                    "copy_value": fmt,
                }

            # Linear units (data, speed, length, weight)
            lin_from = _LINEAR_UNITS.get(u_from)
            lin_to = _LINEAR_UNITS.get(u_to)
            if lin_from and lin_to and lin_from[0] == lin_to[0]:
                out_val = (val * lin_from[2]) / lin_to[2]
                fmt = _format_number(out_val)
                return {
                    "kind": "unit",
                    "title": f"{fmt} {lin_to[1]}",
                    "subtitle": f"{_format_number(val)} {lin_from[1]} -> {lin_to[1]}",
                    "copy_value": str(round(out_val, 6)).rstrip("0").rstrip("."),
                }

    # C. Percentage shorthands (`20% of 150000`, `150000 + 11%`)
    m_pct_of = _PCT_OF_RE.match(raw)
    if m_pct_of:
        pct = _parse_number(m_pct_of.group(1))
        base = _parse_number(m_pct_of.group(2))
        out_val = (pct / 100.0) * base
        return {
            "kind": "calc",
            "title": _format_number(out_val),
            "subtitle": f"{pct:g}% dari {_format_number(base)}",
            "copy_value": str(int(round(out_val)) if abs(out_val - round(out_val)) < 1e-9 else round(out_val, 6)),
        }

    m_pct_add = _PCT_ADD_SUB_RE.match(raw)
    if m_pct_add:
        base = _parse_number(m_pct_add.group(1))
        op_s = m_pct_add.group(2)
        pct = _parse_number(m_pct_add.group(3))
        out_val = base * (1.0 + pct / 100.0) if op_s == "+" else base * (1.0 - pct / 100.0)
        return {
            "kind": "calc",
            "title": _format_number(out_val),
            "subtitle": f"{_format_number(base)} {op_s} {pct:g}%",
            "copy_value": str(int(round(out_val)) if abs(out_val - round(out_val)) < 1e-9 else round(out_val, 6)),
        }

    # D. General Safe Math Expression
    expr = raw[1:].strip() if raw.startswith("=") else raw
    # Require at least one digit and one math operator or known function so plain words don't trigger
    has_digit = any(ch.isdigit() for ch in expr)
    has_math_clue = any(sym in expr for sym in "+-*/^×÷()") or any(
        f"{fn}(" in expr.lower() for fn in _SAFE_FUNCS
    )
    if not (has_digit and has_math_clue):
        return None

    normalized = (
        expr.replace("×", "*")
        .replace("÷", "/")
        .replace("^", "**")
        .replace(",", ".")
    )
    # Allow `12 x 5` shorthand safely only between digits/spaces
    normalized = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", " * ", normalized)
    if not re.match(r"^[0-9a-zA-Z_+\-*/().\s]+$", normalized):
        return None

    try:
        tree = ast.parse(normalized, mode="eval")
        out_val = _eval_ast_node(tree)
        if not math.isfinite(out_val):
            return None
        clean_copy = (
            str(int(round(out_val)))
            if abs(out_val - round(out_val)) < 1e-9 and abs(out_val) < 1e15
            else f"{out_val:.8f}".rstrip("0").rstrip(".")
        )
        return {
            "kind": "calc",
            "title": _format_number(out_val),
            "subtitle": f"= {expr}",
            "copy_value": clean_copy,
        }
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 2. Windows Start Menu & Folder Quick Launcher (Safe Indexed IDs Only)
# ---------------------------------------------------------------------------

_APP_INDEX_LOCK = threading.Lock()
_APP_INDEX: list[dict[str, str]] = []
_APP_BY_ID: dict[str, dict[str, str]] = {}
_APP_INDEX_BUILT = False

_BUILTIN_ENTRIES: tuple[tuple[str, str, str, str], ...] = (
    ("builtin:notepad", "Notepad", "notepad.exe", "Aplikasi Windows"),
    ("builtin:calc", "Calculator", "calc.exe", "Aplikasi Windows"),
    ("builtin:explorer", "File Explorer", "explorer.exe", "Aplikasi Windows"),
    ("builtin:taskmgr", "Task Manager", "taskmgr.exe", "Aplikasi Windows"),
    ("builtin:settings", "Windows Settings", "ms-settings:", "Pengaturan Windows"),
    ("builtin:snip", "Snipping Tool", "ms-screenclip:", "Aplikasi Windows"),
    ("builtin:cmd", "Command Prompt", "cmd.exe", "Terminal"),
    ("builtin:powershell", "Windows PowerShell", "powershell.exe", "Terminal"),
    ("builtin:paint", "Paint", "mspaint.exe", "Aplikasi Windows"),
)


def _make_entry_id(kind: str, target: str) -> str:
    return f"{kind}:{hashlib.sha1(target.lower().encode('utf-8')).hexdigest()[:12]}"


def _build_app_index(force: bool = False) -> list[dict[str, str]]:
    global _APP_INDEX, _APP_BY_ID, _APP_INDEX_BUILT
    with _APP_INDEX_LOCK:
        if _APP_INDEX_BUILT and not force:
            return list(_APP_INDEX)

    entries: list[dict[str, str]] = []
    seen_names: set[str] = set()

    # 1. User folders
    home = Path.home()
    for label, folder in (
        ("Downloads", home / "Downloads"),
        ("Documents", home / "Documents"),
        ("Desktop", home / "Desktop"),
        ("Pictures", home / "Pictures"),
        ("Music", home / "Music"),
        ("Rainy Data & Log", DATA_DIR),
    ):
        if folder.exists():
            entries.append(
                {
                    "id": _make_entry_id("folder", str(folder)),
                    "name": label,
                    "subtitle": str(folder),
                    "kind": "folder",
                    "target": str(folder),
                }
            )
            seen_names.add(label.lower())

    # 2. Windows Start Menu shortcuts (.lnk)
    if os.name == "nt":
        roots: list[Path] = []
        for env_key in ("APPDATA", "PROGRAMDATA"):
            base = os.environ.get(env_key)
            if base:
                p = Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
                if p.is_dir():
                    roots.append(p)
        skip_words = ("uninstall", "readme", "help", "manual", "license", "website", "documentation")
        for root in roots:
            try:
                for dirpath, _dirnames, filenames in os.walk(root):
                    for fn in filenames:
                        if not fn.lower().endswith(".lnk"):
                            continue
                        stem = Path(fn).stem.strip()
                        low = stem.lower()
                        if not stem or low in seen_names or any(w in low for w in skip_words):
                            continue
                        full_path = os.path.join(dirpath, fn)
                        entries.append(
                            {
                                "id": _make_entry_id("app", full_path),
                                "name": stem,
                                "subtitle": "Aplikasi Start Menu",
                                "kind": "app",
                                "target": full_path,
                            }
                        )
                        seen_names.add(low)
                        if len(entries) >= 240:
                            break
                    if len(entries) >= 240:
                        break
            except Exception:
                continue

        # 3. Safe built-in Windows apps (if not already indexed)
        for entry_id, name, target, subtitle in _BUILTIN_ENTRIES:
            if name.lower() not in seen_names:
                entries.append(
                    {
                        "id": entry_id,
                        "name": name,
                        "subtitle": subtitle,
                        "kind": "app",
                        "target": target,
                    }
                )
                seen_names.add(name.lower())

    entries.sort(key=lambda e: e["name"].lower())
    by_id = {e["id"]: e for e in entries}

    with _APP_INDEX_LOCK:
        _APP_INDEX = entries
        _APP_BY_ID = by_id
        _APP_INDEX_BUILT = True
    return list(entries)


def search_apps(query: str, limit: int = 8) -> list[dict[str, str]]:
    """Search indexed Start Menu apps and user folders."""
    entries = _build_app_index()
    q = (query or "").strip().lower()
    if not q:
        return [
            {k: e[k] for k in ("id", "name", "subtitle", "kind")}
            for e in entries[:limit]
        ]

    scored: list[tuple[int, dict[str, str]]] = []
    for e in entries:
        name_low = e["name"].lower()
        score = 0
        if name_low == q:
            score = 100
        elif name_low.startswith(q):
            score = 80
        elif f" {q}" in name_low:
            score = 65
        elif q in name_low:
            score = 45
        else:
            # Acronym match (e.g. "vsc" -> "Visual Studio Code")
            initials = "".join(part[0] for part in re.split(r"[\s\-_]+", name_low) if part)
            if initials.startswith(q) and len(q) >= 2:
                score = 55
        if score > 0:
            scored.append((score, e))

    scored.sort(key=lambda pair: (-pair[0], len(pair[1]["name"]), pair[1]["name"].lower()))
    return [
        {k: e[k] for k in ("id", "name", "subtitle", "kind")}
        for _, e in scored[:limit]
    ]


def launch_app_by_id(entry_id: str) -> dict[str, Any]:
    """Launch a safely indexed Start Menu shortcut, built-in tool, or user folder."""
    _build_app_index()
    with _APP_INDEX_LOCK:
        entry = _APP_BY_ID.get(entry_id)
    if entry is None:
        return {"ok": False, "error": "Aplikasi tidak ditemukan dalam indeks."}
    if os.name != "nt":
        return {"ok": False, "error": "Launcher hanya didukung di Windows."}
    try:
        os.startfile(entry["target"])  # type: ignore[attr-defined]
        return {"ok": True, "launched": entry["name"], "kind": entry["kind"]}
    except Exception as exc:
        return {"ok": False, "error": f"Gagal membuka {entry['name']}: {exc}"}


def launch_app_by_name(name: str) -> dict[str, Any]:
    """Find best indexed app matching `name` and launch it safely (used by Gemini agent)."""
    matches = search_apps(name, limit=1)
    if not matches:
        return {"ok": False, "error": f"Aplikasi '{name}' tidak ditemukan di Start Menu."}
    return launch_app_by_id(matches[0]["id"])


# ---------------------------------------------------------------------------
# 3. Unified Command Palette Query
# ---------------------------------------------------------------------------

RAINY_QUICK_COMMANDS: tuple[dict[str, str], ...] = (
    {"id": "cmd:vision_region", "command": "/snip", "name": "Tanya Layar (Pilih Area)", "subtitle": "Tangkap area layar lalu tanyakan ke Rainy Vision (Alt+Shift+S)"},
    {"id": "cmd:vision_window", "command": "/window", "name": "Tangkap Jendela Aktif", "subtitle": "Ambil screenshot jendela terakhir untuk dianalisis di Chat"},
    {"id": "cmd:vision_clipboard", "command": "/paste-img", "name": "Analisis Gambar Clipboard", "subtitle": "Kirim gambar dari clipboard ke Rainy Vision"},
    {"id": "cmd:pomodoro", "command": "/pomodoro", "name": "Mulai / Buka Pomodoro", "subtitle": "Buka tab Tasks dan mulai timer fokus 25 menit"},
    {"id": "cmd:soundscape", "command": "/hujan", "name": "Toggle Suara Hujan Fokus", "subtitle": "Nyalakan atau hentikan ambient suara hujan Rainy (offline)"},
    {"id": "cmd:briefing", "command": "/briefing", "name": "Ringkasan Hari Ini", "subtitle": "Lihat cuaca, sholat, tugas prioritas, dan berita tech di Home"},
    {"id": "cmd:clipboard", "command": "/clipboard", "name": "Buka Smart Clipboard", "subtitle": "Lihat riwayat salinan tersimpan & pin"},
    {"id": "cmd:notes", "command": "/catatan", "name": "Buka Catatan Kilat", "subtitle": "Tulis atau baca catatan singkat di Scratchpad"},
    {"id": "cmd:speedtest", "command": "/speedtest", "name": "Jalankan Cloudflare Speedtest", "subtitle": "Ukur ping, download, dan upload di tab Home"},
    {"id": "cmd:music", "command": "/music", "name": "Buka Pemutar Musik & Lirik", "subtitle": "Lihat lagu aktif, lirik tersinkron, atau cari lagu"},
    {"id": "cmd:settings", "command": "/settings", "name": "Buka Pengaturan", "subtitle": "Atur kota, model Gemini, dock, dan startup"},
    {"id": "cmd:shortcuts", "command": "/shortcut", "name": "Panduan Shortcut & Tips", "subtitle": "Lihat seluruh daftar pintasan keyboard Rainy"},
    {"id": "cmd:toggle_mascot", "command": "/hide", "name": "Tampilkan / Sembunyikan Maskot", "subtitle": "Sembunyikan awan Rainy sementara di desktop"},
)


_MACRO_CMD_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,23}$")
_VALID_MACRO_TABS = {"home", "chat", "music", "tasks", "news"}
_VALID_MACRO_POMO = {"focus", "short", "long"}
_VALID_MACRO_MUSIC = {"play_pause", "play", "pause", "next", "previous"}


def normalize_custom_macros(raw_macros: Any) -> list[dict[str, Any]]:
    """Validate and sanitize user custom workflows (/macro) safely (max 24 macros, 6 steps each)."""
    if not isinstance(raw_macros, list):
        return []
    out: list[dict[str, Any]] = []
    seen_cmds: set[str] = set()
    for item in raw_macros:
        if not isinstance(item, dict):
            continue
        raw_cmd = str(item.get("command") or "").strip().lower().lstrip("/")
        if not _MACRO_CMD_RE.match(raw_cmd):
            continue
        cmd = f"/{raw_cmd}"
        if cmd in seen_cmds:
            continue
        name = str(item.get("name") or "").strip()[:48] or raw_cmd.replace("-", " ").title()
        raw_steps = item.get("steps")
        if not isinstance(raw_steps, list):
            continue

        clean_steps: list[dict[str, Any]] = []
        for st in raw_steps:
            if not isinstance(st, dict):
                continue
            stype = str(st.get("type") or "").strip().lower()
            if stype == "pomodoro":
                pmode = str(st.get("mode") or "focus").strip().lower()
                if pmode not in _VALID_MACRO_POMO:
                    pmode = "focus"
                clean_steps.append({"type": "pomodoro", "mode": pmode, "auto_start": bool(st.get("auto_start", True))})
            elif stype == "soundscape":
                act = str(st.get("action") or "play").strip().lower()
                if act not in ("play", "stop", "preset"):
                    act = "play"
                clean_steps.append({
                    "type": "soundscape",
                    "action": act,
                    "preset": str(st.get("preset") or "hujan_malam").strip()[:40],
                })
            elif stype == "open_tab":
                tab = str(st.get("tab") or "home").strip().lower()
                if tab in _VALID_MACRO_TABS:
                    clean_steps.append({"type": "open_tab", "tab": tab})
            elif stype == "launch_app":
                app_name = str(st.get("app_name") or "").strip()[:80]
                if app_name:
                    clean_steps.append({"type": "launch_app", "app_name": app_name})
            elif stype == "open_url":
                url = str(st.get("url") or "").strip()[:300]
                if url.startswith("http://") or url.startswith("https://"):
                    clean_steps.append({"type": "open_url", "url": url})
            elif stype == "ask_ai":
                prompt = str(st.get("prompt") or "").strip()[:400]
                if prompt:
                    clean_steps.append({"type": "ask_ai", "prompt": prompt})
            elif stype == "music":
                act = str(st.get("action") or "play_pause").strip().lower()
                if act in _VALID_MACRO_MUSIC:
                    clean_steps.append({"type": "music", "action": act})
            if len(clean_steps) >= 6:
                break

        if not clean_steps:
            continue
        seen_cmds.add(cmd)
        out.append(
            {
                "id": f"macro:{raw_cmd}",
                "command": cmd,
                "name": name,
                "steps": clean_steps,
            }
        )
        if len(out) >= 24:
            break
    return out


def _describe_macro_steps(steps: list[dict[str, Any]]) -> str:
    labels: list[str] = []
    for st in steps[:4]:
        t = st.get("type")
        if t == "pomodoro":
            labels.append(f"Pomodoro ({st.get('mode', 'focus')})")
        elif t == "soundscape":
            labels.append("Hentikan Suara" if st.get("action") == "stop" else f"Suara {st.get('preset', 'fokus')}")
        elif t == "open_tab":
            labels.append(f"Tab {str(st.get('tab', 'home')).title()}")
        elif t == "launch_app":
            labels.append(f"Buka {st.get('app_name')}")
        elif t == "open_url":
            labels.append("Buka URL")
        elif t == "ask_ai":
            labels.append("Tanya AI")
        elif t == "music":
            labels.append(f"Musik {st.get('action')}")
    suffix = f" +{len(steps) - 4}" if len(steps) > 4 else ""
    return " -> ".join(labels) + suffix


def query_command_palette(query: str) -> dict[str, Any]:
    """Unified < 10ms response for Command Palette (calc/convert + macros + commands + apps)."""
    raw = (query or "").strip()
    q_low = raw.lower()

    instant = evaluate_instant(raw)

    # Custom user workflows (/macro)
    saved_macros = normalize_custom_macros(get_setting("custom_macros", []))
    macro_hits: list[dict[str, Any]] = []
    for m in saved_macros:
        subtitle = _describe_macro_steps(m["steps"])
        if (
            not q_low
            or q_low in ("/macro", "macro", "/workflow", "workflow")
            or q_low in m["command"]
            or q_low in m["name"].lower()
            or q_low in subtitle.lower()
        ):
            macro_hits.append(
                {
                    "id": m["id"],
                    "command": m["command"],
                    "name": m["name"],
                    "subtitle": subtitle,
                    "steps": m["steps"],
                }
            )

    # Filter built-in Rainy commands
    commands: list[dict[str, str]] = []
    for cmd in RAINY_QUICK_COMMANDS:
        if not q_low:
            commands.append(cmd)
        elif (
            q_low in cmd["command"]
            or q_low in cmd["name"].lower()
            or q_low in cmd["subtitle"].lower()
        ):
            commands.append(cmd)

    # Search Windows apps/folders (skip if explicitly typing a `/command` or pure `=math`)
    apps: list[dict[str, str]] = []
    if not raw.startswith("/") and not raw.startswith("="):
        apps = search_apps(raw, limit=6 if raw else 4)

    return {
        "query": raw,
        "instant": instant,
        "macros": macro_hits[:8],
        "commands": commands[:6] if raw else commands[:5],
        "apps": apps,
    }
