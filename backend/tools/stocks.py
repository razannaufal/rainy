"""Live Tech Company Stocks Tool (Free Yahoo Finance Chart API, Zero API Key).

Tracks major global tech stocks (NVDA, AAPL, MSFT, GOOGL, META, AMZN, TSLA, AMD)
with live daily price, daily % change, intraday sparkline, and 5-minute SQLite caching.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import hashlib
import re
from typing import Any

from backend.database import get_cache_entry, get_setting, set_cache
from backend.http_client import http_get_json

STOCKS_TTL_SECONDS = 5 * 60  # 5 minutes
_HTTP_TIMEOUT = 8.0
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}

TECH_WATCHLIST: tuple[tuple[str, str], ...] = (
    ("NVDA", "NVIDIA"),
    ("AAPL", "Apple"),
    ("MSFT", "Microsoft"),
    ("GOOGL", "Alphabet"),
    ("META", "Meta"),
    ("AMZN", "Amazon"),
    ("TSLA", "Tesla"),
    ("AMD", "AMD"),
)

WATCHLIST_PRESETS: dict[str, list[dict[str, str]]] = {
    "tech_global": [{"symbol": s, "name": n} for s, n in TECH_WATCHLIST],
    "idx_bluechip": [
        {"symbol": "BBCA.JK", "name": "Bank Central Asia"},
        {"symbol": "BBRI.JK", "name": "Bank Rakyat Indonesia"},
        {"symbol": "BMRI.JK", "name": "Bank Mandiri"},
        {"symbol": "TLKM.JK", "name": "Telkom Indonesia"},
        {"symbol": "ASII.JK", "name": "Astra International"},
        {"symbol": "GOTO.JK", "name": "GoTo"},
    ],
    "crypto": [
        {"symbol": "BTC-USD", "name": "Bitcoin"},
        {"symbol": "ETH-USD", "name": "Ethereum"},
        {"symbol": "SOL-USD", "name": "Solana"},
        {"symbol": "BNB-USD", "name": "BNB"},
        {"symbol": "XRP-USD", "name": "XRP"},
        {"symbol": "DOGE-USD", "name": "Dogecoin"},
    ],
}

_TICKER_RE = re.compile(r"^[A-Z0-9.\-^=]{1,16}$")


def normalize_watchlist(raw_items: Any) -> list[dict[str, str]]:
    """Validate and deduplicate custom stock/IDX/crypto tickers (max 16)."""
    if not isinstance(raw_items, list):
        return []
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw_items:
        if isinstance(item, str):
            sym = item.strip().upper()
            name = ""
        elif isinstance(item, dict):
            sym = str(item.get("symbol") or "").strip().upper()
            name = str(item.get("name") or "").strip()[:40]
        else:
            continue
        if not sym or not _TICKER_RE.match(sym) or sym in seen:
            continue
        seen.add(sym)
        out.append({"symbol": sym, "name": name or sym})
        if len(out) >= 16:
            break
    return out


def _downsample(points: list[float], max_points: int = 18) -> list[float]:
    if len(points) <= max_points:
        return [round(p, 2) for p in points]
    step = (len(points) - 1) / (max_points - 1)
    return [round(points[int(round(i * step))], 2) for i in range(max_points)]


def _resolve_market_status(raw_state: str | None) -> tuple[str, str]:
    state = (raw_state or "").strip().upper()
    if state == "REGULAR":
        return ("open", "Pasar Buka")
    if state in ("CLOSED", "POST", "POSTPOST", "PRE", "PREPRE"):
        return ("closed", "Pasar Tutup")
    return ("delayed", "Data Tertunda")


def _fetch_single_quote(symbol: str, company_name: str) -> dict[str, Any] | None:
    try:
        data = http_get_json(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
            params={"range": "1d", "interval": "15m"},
            headers=_HEADERS,
            timeout=_HTTP_TIMEOUT,
            max_retries=1,
        )

        results = (data.get("chart") or {}).get("result") or []
        if not results:
            return None
        res = results[0]
        meta = res.get("meta") or {}
        quote = ((res.get("indicators") or {}).get("quote") or [{}])[0]
        raw_closes = [float(x) for x in (quote.get("close") or []) if x is not None]

        price = meta.get("regularMarketPrice")
        if price is None and raw_closes:
            price = raw_closes[-1]
        if price is None:
            return None
        price = float(price)

        prev_close = meta.get("previousClose") or meta.get("chartPreviousClose")
        if prev_close is None:
            prev_close = raw_closes[0] if raw_closes else price
        prev_close = float(prev_close)

        change = price - prev_close
        change_pct = (change / prev_close * 100.0) if prev_close > 0 else 0.0

        spark = _downsample(raw_closes, 18) if len(raw_closes) >= 2 else [round(prev_close, 2), round(price, 2)]
        raw_mstate = str(meta.get("marketState") or "").strip().upper()

        decimals = 4 if 0 < abs(price) < 1.0 else 2
        resolved_name = company_name
        if not resolved_name or resolved_name.upper() == symbol.upper():
            resolved_name = str(meta.get("shortName") or meta.get("longName") or symbol).strip()[:36]

        return {
            "symbol": symbol,
            "name": resolved_name,
            "currency": meta.get("currency") or ("IDR" if symbol.endswith(".JK") else "USD"),
            "price": round(price, decimals),
            "prev_close": round(prev_close, decimals),
            "change": round(change, decimals),
            "change_percent": round(change_pct, 2),
            "is_up": change >= 0,
            "market_state": raw_mstate,
            "day_high": round(float(meta["regularMarketDayHigh"]), decimals)
            if meta.get("regularMarketDayHigh") is not None
            else None,
            "day_low": round(float(meta["regularMarketDayLow"]), decimals)
            if meta.get("regularMarketDayLow") is not None
            else None,
            "sparkline": spark,
            "url": f"https://finance.yahoo.com/quote/{symbol}",
        }
    except Exception:
        return None


def fetch_tech_stocks(force_refresh: bool = False) -> dict[str, Any]:
    """Fetch live quotes for configured watchlist (US Tech, IDX .JK, or Crypto)."""
    custom_raw = get_setting("stock_watchlist", [])
    custom_list = normalize_watchlist(custom_raw)
    is_custom = len(custom_list) > 0
    active_pairs: list[tuple[str, str]] = (
        [(it["symbol"], it["name"]) for it in custom_list]
        if is_custom
        else list(TECH_WATCHLIST)
    )

    sig = hashlib.sha1(",".join(sym for sym, _ in active_pairs).encode("utf-8")).hexdigest()[:10]
    cache_key = f"stocks:v2:{sig}"
    cached, is_fresh, _ = get_cache_entry(cache_key)
    if cached and is_fresh and not force_refresh:
        return {**cached, "cached": True, "stale": False}

    quotes_by_sym: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=min(8, max(1, len(active_pairs)))) as pool:
        future_map = {
            pool.submit(_fetch_single_quote, sym, name): sym
            for sym, name in active_pairs
        }
        for fut in as_completed(future_map):
            try:
                item = fut.result()
                if item:
                    quotes_by_sym[item["symbol"]] = item
            except Exception:
                pass

    ordered = [quotes_by_sym[sym] for sym, _ in active_pairs if sym in quotes_by_sym]
    if ordered:
        first_state = next((q.get("market_state") for q in ordered if q.get("market_state")), "")
        market_code, market_label = _resolve_market_status(first_state)
        payload = {
            "available": True,
            "items": ordered,
            "count": len(ordered),
            "is_custom": is_custom,
            "market_status": market_code,
            "market_status_label": market_label,
            "updated_at": datetime.now().strftime("%H:%M"),
            "source": "Yahoo Finance",
            "cached": False,
            "stale": False,
        }
        set_cache(cache_key, payload, STOCKS_TTL_SECONDS)
        return payload

    if cached:
        return {**cached, "cached": True, "stale": True}

    return {
        "available": False,
        "items": [],
        "count": 0,
        "is_custom": is_custom,
        "updated_at": None,
        "source": "Yahoo Finance",
        "error": "Data watchlist sementara tidak dapat dimuat.",
        "cached": False,
        "stale": False,
    }
