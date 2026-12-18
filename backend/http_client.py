"""Unified External HTTP Resilience Client for Rainy (Epic 2).

Provides:
- Consistent default timeout (9s total, 5s connect)
- Automatic retries (1-2 attempts) with exponential backoff ONLY for transient
  network errors, timeouts, HTTP 429, or HTTP 5xx server errors
- Strict NO-RETRY on 400 / 401 / 403 / 404 client errors
- Automatic secret redaction on raised error strings
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from backend.secrets import redact_secrets

DEFAULT_HTTP_TIMEOUT = 9.0
DEFAULT_CONNECT_TIMEOUT = 5.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_BACKOFF_BASE = 0.45

DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}

_NON_RETRYABLE_STATUS_CODES = frozenset({400, 401, 403, 404, 405, 422})


class ExternalHttpError(Exception):
    """Structured external network error safe for logs and UI fallback messages."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        is_network_error: bool = False,
    ) -> None:
        super().__init__(redact_secrets(message))
        self.message = redact_secrets(message)
        self.status_code = status_code
        self.is_network_error = is_network_error


def _should_retry_status(status_code: int) -> bool:
    if status_code in _NON_RETRYABLE_STATUS_CODES:
        return False
    return status_code == 429 or 500 <= status_code < 600


def _build_timeout(timeout: float) -> httpx.Timeout:
    total = max(1.0, float(timeout))
    connect = min(DEFAULT_CONNECT_TIMEOUT, total)
    return httpx.Timeout(total, connect=connect)


def http_get(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_HTTP_TIMEOUT,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_base: float = DEFAULT_BACKOFF_BASE,
    raise_for_status: bool = True,
) -> httpx.Response:
    """Perform an external GET request with timeout and smart retry/backoff."""
    merged_headers = {**DEFAULT_HEADERS, **(headers or {})}
    retries = max(0, min(3, int(max_retries)))
    last_exc: Exception | None = None

    with httpx.Client(
        timeout=_build_timeout(timeout),
        follow_redirects=True,
        headers=merged_headers,
    ) as client:
        for attempt in range(retries + 1):
            try:
                resp = client.get(url, params=params)
                if _should_retry_status(resp.status_code) and attempt < retries:
                    time.sleep(backoff_base * (2 ** attempt))
                    continue
                if raise_for_status:
                    resp.raise_for_status()
                return resp
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code if exc.response is not None else None
                last_exc = exc
                if status is not None and _should_retry_status(status) and attempt < retries:
                    time.sleep(backoff_base * (2 ** attempt))
                    continue
                raise ExternalHttpError(
                    f"HTTP {status or 'error'} saat mengakses layanan eksternal",
                    status_code=status,
                    is_network_error=False,
                ) from exc
            except (httpx.TimeoutException, httpx.TransportError, OSError) as exc:
                last_exc = exc
                if attempt < retries:
                    time.sleep(backoff_base * (2 ** attempt))
                    continue
                raise ExternalHttpError(
                    f"Gagal terhubung ke layanan eksternal: {type(exc).__name__}",
                    status_code=None,
                    is_network_error=True,
                ) from exc

    raise ExternalHttpError(
        f"Permintaan gagal: {last_exc or 'unknown error'}",
        is_network_error=True,
    )


def http_get_json(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_HTTP_TIMEOUT,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> Any:
    """GET JSON payload using the unified resilience layer."""
    req_headers = {"Accept": "application/json", **(headers or {})}
    resp = http_get(
        url,
        params=params,
        headers=req_headers,
        timeout=timeout,
        max_retries=max_retries,
        raise_for_status=True,
    )
    return resp.json()


def http_get_bytes(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_HTTP_TIMEOUT,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> bytes:
    """GET raw response bytes using the unified resilience layer."""
    resp = http_get(
        url,
        params=params,
        headers=headers,
        timeout=timeout,
        max_retries=max_retries,
        raise_for_status=True,
    )
    return resp.content
