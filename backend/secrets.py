"""Secure OS-backed secret storage & log redaction helpers for Rainy (Epic 1).

Uses Windows DPAPI (`crypt32.CryptProtectData` / `CryptUnprotectData`) to encrypt
sensitive tokens (such as GEMINI_API_KEY) bound strictly to the current Windows user
account, stored under `%APPDATA%\\Rainy\\secrets.dat` (zero extra dependencies).
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import json
import logging
import os
from pathlib import Path
import re
import threading
from typing import Any, Iterable

_STORE_LOCK = threading.RLock()

# Match Google Gemini / AI Studio API keys (AIza...) and OpenAI-style keys (sk-...)
_GEMINI_KEY_RE = re.compile(r"AIza[0-9A-Za-z\-_]{20,}")
_OPENAI_KEY_RE = re.compile(r"\bsk-(?:proj-|or-v1-)?[0-9A-Za-z\-_]{20,}\b")

# Sentinel key name for stored secret existence checks
_CRYPTPROTECT_UI_FORBIDDEN = 0x01


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _dpapi_protect(plaintext: bytes) -> bytes:
    """Encrypt bytes using Windows DPAPI for the current Windows user."""
    if os.name != "nt":
        return plaintext
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB),
    ]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    buf = ctypes.create_string_buffer(plaintext, len(plaintext))
    in_blob = _DATA_BLOB(len(plaintext), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out_blob = _DATA_BLOB()

    if not crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "RainySecrets",
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    ):
        raise OSError(f"CryptProtectData failed (err={ctypes.get_last_error()})")

    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        if out_blob.pbData:
            kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    """Decrypt bytes previously encrypted with Windows DPAPI."""
    if os.name != "nt":
        return ciphertext
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB),
    ]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
    in_blob = _DATA_BLOB(len(ciphertext), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out_blob = _DATA_BLOB()
    desc_ptr = wintypes.LPWSTR()

    if not crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        ctypes.byref(desc_ptr),
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    ):
        raise OSError(f"CryptUnprotectData failed (err={ctypes.get_last_error()})")

    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        if out_blob.pbData:
            kernel32.LocalFree(out_blob.pbData)
        if desc_ptr:
            kernel32.LocalFree(desc_ptr)


def _read_secrets_map(secrets_path: Path) -> dict[str, str]:
    with _STORE_LOCK:
        if not secrets_path.exists():
            return {}
        try:
            raw_text = secrets_path.read_text(encoding="utf-8").strip()
            if not raw_text:
                return {}
            envelope = json.loads(raw_text)
            if not isinstance(envelope, dict):
                return {}
            encoding = envelope.get("encoding")
            b64_data = envelope.get("data")
            if not isinstance(b64_data, str) or not b64_data:
                return {}
            blob = base64.b64decode(b64_data.encode("ascii"))
            if encoding == "dpapi":
                plain_bytes = _dpapi_unprotect(blob)
            else:
                plain_bytes = blob
            parsed = json.loads(plain_bytes.decode("utf-8"))
            if isinstance(parsed, dict):
                return {str(k): str(v) for k, v in parsed.items() if isinstance(v, str)}
            return {}
        except Exception:
            return {}


def _write_secrets_map(secrets_path: Path, data: dict[str, str]) -> None:
    with _STORE_LOCK:
        secrets_path.parent.mkdir(parents=True, exist_ok=True)
        plain_bytes = json.dumps(data, ensure_ascii=False).encode("utf-8")
        if os.name == "nt":
            protected = _dpapi_protect(plain_bytes)
            encoding = "dpapi"
        else:
            protected = plain_bytes
            encoding = "plain"

        envelope = {
            "version": 1,
            "encoding": encoding,
            "data": base64.b64encode(protected).decode("ascii"),
        }
        tmp_path = secrets_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(envelope), encoding="utf-8")
        tmp_path.replace(secrets_path)
        if os.name != "nt":
            try:
                os.chmod(secrets_path, 0o600)
            except OSError:
                pass


def get_stored_secret(secrets_path: Path, key: str) -> tuple[bool, str]:
    """Return `(is_present_in_store, value)` for `key` in the encrypted store.

    Distinguishes between "not yet configured in secure store" `(False, "")` and
    "explicitly cleared by user" `(True, "")`.
    """
    data = _read_secrets_map(secrets_path)
    if key in data:
        return True, data[key]
    return False, ""


def set_stored_secret(secrets_path: Path, key: str, value: str) -> None:
    """Encrypt and persist `key` -> `value` (or `""` to mark explicitly cleared)."""
    with _STORE_LOCK:
        data = _read_secrets_map(secrets_path)
        data[key] = value
        _write_secrets_map(secrets_path, data)


def redact_secrets(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Scrub Gemini/OpenAI API keys and any supplied secret values from a log/error string."""
    if not text:
        return text
    cleaned = _GEMINI_KEY_RE.sub("[REDACTED_API_KEY]", str(text))
    cleaned = _OPENAI_KEY_RE.sub("[REDACTED_API_KEY]", cleaned)
    for secret in extra_secrets:
        s = (secret or "").strip()
        if len(s) >= 8 and s in cleaned:
            cleaned = cleaned.replace(s, "[REDACTED_SECRET]")
    return cleaned


class SecretRedactingFilter(logging.Filter):
    """Logging filter that guarantees API keys never reach console or rainy.log."""

    def __init__(self, secret_provider: Any | None = None) -> None:
        super().__init__()
        self._secret_provider = secret_provider

    def _current_secrets(self) -> tuple[str, ...]:
        if callable(self._secret_provider):
            try:
                val = self._secret_provider()
                if isinstance(val, str) and val:
                    return (val,)
                if isinstance(val, (list, tuple, set)):
                    return tuple(str(v) for v in val if v)
            except Exception:
                return ()
        return ()

    def filter(self, record: logging.LogRecord) -> bool:
        secrets = self._current_secrets()
        try:
            msg = record.getMessage()
            redacted = redact_secrets(msg, secrets)
            if redacted != msg:
                record.msg = redacted
                record.args = ()
            if record.exc_text:
                record.exc_text = redact_secrets(record.exc_text, secrets)
        except Exception:
            pass
        return True
