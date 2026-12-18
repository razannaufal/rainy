"""Free Indonesian Tech News RSS Aggregator Tool (PRD Phase 2 & Phase 3 Agent Tool).

- Zero API keys required: aggregates curated Bahasa Indonesia Tech RSS feeds via httpx + feedparser.
- Sources: CNBC Indonesia Tech, CNN Indonesia Teknologi, DetikINET, Antara Tekno.
- Caches locally in SQLite api_cache for 30 minutes (1800s) with graceful offline stale fallback.
"""

from __future__ import annotations

import calendar
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import hashlib
import html
import ipaddress
import re
import time
from typing import Any
from urllib.parse import urlparse

import feedparser

from backend.database import get_cache_entry, get_setting, set_cache
from backend.http_client import http_get_bytes

NEWS_TTL_SECONDS = 30 * 60  # 30 minutes
_HTTP_TIMEOUT = 8.0
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

VALID_CATEGORIES = ("tech",)

INDONESIAN_TECH_FEEDS: tuple[tuple[str, str], ...] = (
    ("CNBC Tech", "https://www.cnbcindonesia.com/tech/rss"),
    ("CNN Teknologi", "https://www.cnnindonesia.com/teknologi/rss"),
    ("DetikINET", "https://inet.detik.com/rss"),
    ("Antara Tekno", "https://www.antaranews.com/rss/tekno.xml"),
)


def is_safe_public_http_url(url: str) -> bool:
    """Allow only public http/https URLs (blocks file://, localhost, and private LAN/metadata IPs)."""
    clean = (url or "").strip()
    if not clean or len(clean) > 400:
        return False
    try:
        parsed = urlparse(clean)
    except Exception:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    except ValueError:
        if "." not in host:
            return False
    return True


def normalize_custom_rss_feeds(raw_feeds: Any) -> list[dict[str, Any]]:
    """Validate and deduplicate user-configured custom RSS feeds (max 12)."""
    if not isinstance(raw_feeds, list):
        return []
    out: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for item in raw_feeds:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not is_safe_public_http_url(url):
            continue
        norm = url.lower()
        if norm in seen_urls:
            continue
        seen_urls.add(norm)
        host = (urlparse(url).hostname or "RSS").replace("www.", "")
        name = str(item.get("name") or "").strip()[:32] or host[:24]
        out.append({"name": name, "url": url, "enabled": bool(item.get("enabled", True))})
        if len(out) >= 12:
            break
    return out

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _clean_text(raw: str | None, max_len: int = 180) -> str:
    if not raw:
        return ""
    stripped = _TAG_RE.sub(" ", str(raw))
    unescaped = html.unescape(stripped)
    compact = _WS_RE.sub(" ", unescaped).strip()
    if len(compact) > max_len:
        return compact[: max_len - 1].rstrip() + "…"
    return compact


def _format_relative_age(ts: int | None) -> str:
    if not ts:
        return "Terbaru"
    diff = max(0, int(time.time()) - int(ts))
    if diff < 60:
        return "Baru saja"
    if diff < 3600:
        return f"{diff // 60}m lalu"
    if diff < 86400:
        return f"{diff // 3600}j lalu"
    days = diff // 86400
    if days <= 7:
        return f"{days}h lalu"
    return datetime.fromtimestamp(ts).strftime("%d %b")


def _extract_timestamp(entry: Any) -> int:
    for field in ("published_parsed", "updated_parsed", "created_parsed"):
        parsed = entry.get(field)
        if parsed:
            try:
                return int(calendar.timegm(parsed))
            except Exception:
                continue
    return int(time.time())


def _fetch_single_feed(source_name: str, url: str) -> list[dict[str, Any]]:
    try:
        raw_xml = http_get_bytes(
            url,
            headers={
                "User-Agent": _USER_AGENT,
                "Accept": "application/rss+xml, application/xml, text/xml, */*",
            },
            timeout=_HTTP_TIMEOUT,
            max_retries=1,
        )
        parsed = feedparser.parse(raw_xml)
    except Exception:
        return []

    items: list[dict[str, Any]] = []
    for entry in (parsed.entries or [])[:8]:
        title = _clean_text(entry.get("title"), max_len=160)
        link = (entry.get("link") or "").strip()
        if not title or not link:
            continue
        if not (link.startswith("http://") or link.startswith("https://")):
            continue
        summary = _clean_text(
            entry.get("summary") or entry.get("description") or "",
            max_len=165,
        )
        if summary.lower().startswith(title.lower()[:40]):
            summary = ""
        pub_ts = _extract_timestamp(entry)
        items.append(
            {
                "title": title,
                "url": link,
                "source": source_name,
                "summary": summary,
                "published_ts": pub_ts,
            }
        )
    return items


def _decorate_ages(payload: dict[str, Any], *, cached: bool, stale: bool = False) -> dict[str, Any]:
    articles = [
        {
            **art,
            "age_label": _format_relative_age(art.get("published_ts")),
        }
        for art in (payload.get("articles") or [])
    ]
    return {
        **payload,
        "articles": articles,
        "cached": cached,
        "stale": stale,
    }


def fetch_news(
    category: str = "tech",
    *,
    force_refresh: bool = False,
    limit: int = 16,
) -> dict[str, Any]:
    """Return curated Indonesian tech RSS + user custom RSS headlines (cached 30 min)."""
    custom_feeds = normalize_custom_rss_feeds(get_setting("custom_rss_feeds", []))
    include_defaults = bool(get_setting("include_default_rss", True))

    active_feeds: list[tuple[str, str]] = []
    seen_urls: set[str] = set()
    if include_defaults:
        for name, url in INDONESIAN_TECH_FEEDS:
            active_feeds.append((name, url))
            seen_urls.add(url.lower())
    for item in custom_feeds:
        if item.get("enabled", True) and item["url"].lower() not in seen_urls:
            active_feeds.append((item["name"], item["url"]))
            seen_urls.add(item["url"].lower())
    if not active_feeds:
        active_feeds = list(INDONESIAN_TECH_FEEDS)

    sig = hashlib.sha1("|".join(u for _, u in active_feeds).encode("utf-8")).hexdigest()[:10]
    cache_key = f"news:v3:{sig}"
    cached, is_fresh, _ = get_cache_entry(cache_key)
    if cached and is_fresh and not force_refresh:
        return _decorate_ages(cached, cached=True)

    collected: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(8, max(1, len(active_feeds)))) as pool:
        futures = [
            pool.submit(_fetch_single_feed, name, url)
            for name, url in active_feeds
        ]
        for fut in as_completed(futures):
            try:
                collected.extend(fut.result())
            except Exception:
                pass

    source_names = [name for name, _ in active_feeds]
    if collected:
        seen_article_urls: set[str] = set()
        seen_titles: set[str] = set()
        unique: list[dict[str, Any]] = []

        collected.sort(key=lambda item: int(item.get("published_ts") or 0), reverse=True)
        for item in collected:
            norm_url = item["url"].split("?")[0].rstrip("/").lower()
            norm_title = item["title"].lower()
            if norm_url in seen_article_urls or norm_title in seen_titles:
                continue
            seen_article_urls.add(norm_url)
            seen_titles.add(norm_title)
            unique.append(item)
            if len(unique) >= max(1, int(limit)):
                break

        payload = {
            "available": True,
            "category": "tech",
            "language": "id",
            "articles": unique,
            "count": len(unique),
            "sources": source_names,
            "has_custom_feeds": any(f.get("enabled", True) for f in custom_feeds),
            "updated_at": datetime.now().strftime("%H:%M"),
            "cache_ttl_minutes": NEWS_TTL_SECONDS // 60,
        }
        set_cache(cache_key, payload, NEWS_TTL_SECONDS)
        return _decorate_ages(payload, cached=False)

    if cached:
        return _decorate_ages(cached, cached=True, stale=True)

    return {
        "available": False,
        "category": "tech",
        "language": "id",
        "articles": [],
        "count": 0,
        "sources": source_names,
        "has_custom_feeds": any(f.get("enabled", True) for f in custom_feeds),
        "updated_at": None,
        "cache_ttl_minutes": NEWS_TTL_SECONDS // 60,
        "error": "Tidak dapat memuat berita RSS. Periksa koneksi internet atau URL feed.",
        "cached": False,
        "stale": False,
    }
