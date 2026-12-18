"""Rainy Phase 3 — Gemini AI Agent & Modular Function Calling Engine.

Key design guarantees:
- Uses ONLY the official `google-genai` SDK (`from google import genai`).
- Lazy-imports `google-genai` on first chat turn so idle RAM stays < 100 MB.
- Zero-token dashboard: Gemini is ONLY called when the user sends a chat turn.
- Real-time mascot `thinking` state sync (Priority #1 in state_engine.py).
- Resilient model fallback cascade: primary_model -> fallback_model -> gemini-2.5-flash -> gemini-2.0-flash.
- Persistent multi-turn conversation memory in SQLite `chat_history`.
"""

from __future__ import annotations

from contextlib import contextmanager
import base64
from datetime import datetime
import json
import threading
import time
from typing import Any, Callable, Iterator
from urllib.parse import urlparse

from backend.config import (
    AI_PERSONA_PRESETS,
    DEFAULT_CITY,
    GEMINI_FALLBACK_MODEL,
    GEMINI_PRIMARY_MODEL,
    get_gemini_api_key,
    get_openai_api_key,
    has_gemini_api_key,
    has_openai_api_key,
)
from backend.database import (
    append_chat_message,
    get_all_settings,
    get_chat_history,
    get_gemini_usage_summary,
    record_gemini_usage,
)
from backend.secrets import redact_secrets
from backend.tools.agent_tools import (
    TOOL_FUNCTIONS,
    TOOL_REGISTRY,
    execute_tool_call,
    get_enabled_tool_functions,
    get_openai_tool_schemas,
)
from backend.tools.vision import delete_vision_image, get_vision_image

import httpx

MAX_TOOL_ROUNDS = 5
HISTORY_CONTEXT_LIMIT = 14
_HTTP_TIMEOUT_MS = 20000  # 20s fail-fast per attempt so fallback cascade triggers cleanly without hanging
_COOLDOWN_TRANSIENT_SEC = 180.0  # 3m cooldown on 503/504/429
_COOLDOWN_NOT_FOUND_SEC = 3600.0  # 1h cooldown on 404 retired models

_HARD_FALLBACK_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
)

_COOLDOWN_LOCK = threading.Lock()
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}

_THINKING_LOCK = threading.Lock()
_THINKING_COUNT = 0
_thinking_listener: Callable[[bool], None] | None = None

_KEY_STATUS_LOCK = threading.Lock()
_API_KEY_STATUS: dict[str, Any] = {
    "status": "empty",  # "valid" | "invalid" | "offline" | "empty"
    "label": "Belum Diisi",
    "detail": "",
}


def set_api_key_status(status: str, detail: str = "") -> dict[str, Any]:
    labels = {
        "valid": "Aktif",
        "invalid": "Tidak Valid",
        "offline": "Offline / Belum Diverifikasi",
        "empty": "Belum Diisi",
    }
    clean = status if status in labels else "empty"
    with _KEY_STATUS_LOCK:
        _API_KEY_STATUS["status"] = clean
        _API_KEY_STATUS["label"] = labels[clean]
        _API_KEY_STATUS["detail"] = redact_secrets(detail)
        return dict(_API_KEY_STATUS)


def get_api_key_status() -> dict[str, Any]:
    configured = has_gemini_api_key()
    with _KEY_STATUS_LOCK:
        if not configured:
            return {
                "status": "empty",
                "label": "Belum Diisi",
                "detail": "",
            }
        if _API_KEY_STATUS["status"] == "empty":
            return {
                "status": "valid",
                "label": "Aktif",
                "detail": "",
            }
        return dict(_API_KEY_STATUS)


def validate_gemini_api_key(api_key: str) -> dict[str, Any]:
    """Perform a zero-token lightweight validation request to Gemini API.

    Sends the key strictly in the `x-goog-api-key` header (never in the URL) so it
    cannot leak into HTTP logs or tracebacks.
    """
    clean = (api_key or "").strip().replace("\r", "").replace("\n", "")
    if not clean:
        return {
            "ok": False,
            "status": "empty",
            "label": "Belum Diisi",
            "detail": "API Key tidak boleh kosong.",
            "can_save_offline": False,
        }
    if any(ch.isspace() for ch in clean) or len(clean) < 12:
        return {
            "ok": False,
            "status": "invalid",
            "label": "Tidak Valid",
            "detail": "Format API Key tidak valid (terlalu pendek atau mengandung spasi).",
            "can_save_offline": False,
        }

    url = "https://generativelanguage.googleapis.com/v1beta/models"
    try:
        with httpx.Client(
            timeout=httpx.Timeout(8.0, connect=4.5),
            follow_redirects=True,
        ) as client:
            resp = client.get(
                url,
                params={"pageSize": 1},
                headers={"x-goog-api-key": clean, "Accept": "application/json"},
            )
    except (httpx.TimeoutException, httpx.TransportError, OSError):
        return {
            "ok": False,
            "status": "offline",
            "label": "Offline / Tidak Dapat Diverifikasi",
            "detail": "Tidak dapat menghubungi server Gemini untuk verifikasi. Periksa koneksi internet.",
            "can_save_offline": True,
        }
    except Exception:
        return {
            "ok": False,
            "status": "offline",
            "label": "Offline / Tidak Dapat Diverifikasi",
            "detail": "Gagal memverifikasi API Key saat ini.",
            "can_save_offline": True,
        }

    if resp.status_code == 200:
        return {
            "ok": True,
            "status": "valid",
            "label": "Aktif",
            "detail": "API Key Gemini terverifikasi dan aktif.",
            "can_save_offline": False,
        }

    if resp.status_code in (400, 401, 403):
        reason = "API Key ditolak oleh Gemini API."
        try:
            body = resp.json()
            err_msg = str((body.get("error") or {}).get("message") or "").strip()
            low = err_msg.lower()
            if "api key not valid" in low or "api_key_invalid" in low:
                reason = "API Key salah atau sudah dicabut."
            elif "permission" in low or resp.status_code == 403:
                reason = "API Key tidak memiliki izin akses Gemini API."
            elif err_msg:
                reason = redact_secrets(err_msg, (clean,))[:140]
        except Exception:
            pass
        return {
            "ok": False,
            "status": "invalid",
            "label": "Tidak Valid",
            "detail": reason,
            "can_save_offline": False,
        }

    if resp.status_code == 429:
        # Rate-limited implies the key itself authenticated successfully
        return {
            "ok": True,
            "status": "valid",
            "label": "Aktif",
            "detail": "API Key valid (server Gemini sedang padat/rate-limit sementara).",
            "can_save_offline": False,
        }

    return {
        "ok": False,
        "status": "offline",
        "label": "Offline / Tidak Dapat Diverifikasi",
        "detail": f"Server Gemini sementara tidak merespons (HTTP {resp.status_code}).",
        "can_save_offline": True,
    }


class AgentError(Exception):
    """Structured user-facing error raised by the Gemini agent."""

    def __init__(self, message: str, *, status_code: int = 500, code: str = "agent_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def is_agent_thinking() -> bool:
    with _THINKING_LOCK:
        return _THINKING_COUNT > 0


def set_thinking_listener(listener: Callable[[bool], None] | None) -> None:
    global _thinking_listener
    _thinking_listener = listener


@contextmanager
def _thinking_scope() -> Iterator[None]:
    global _THINKING_COUNT
    with _THINKING_LOCK:
        _THINKING_COUNT += 1
        became_active = _THINKING_COUNT == 1
    if became_active and _thinking_listener is not None:
        try:
            _thinking_listener(True)
        except Exception:
            pass
    try:
        yield
    finally:
        with _THINKING_LOCK:
            _THINKING_COUNT = max(0, _THINKING_COUNT - 1)
            became_idle = _THINKING_COUNT == 0
        if became_idle and _thinking_listener is not None:
            try:
                _thinking_listener(False)
            except Exception:
                pass


_PERSONA_PROMPT_MAP: dict[str, str] = {
    p["id"]: p["prompt"] for p in AI_PERSONA_PRESETS
}


def _is_valid_provider_url(url: str) -> bool:
    clean = (url or "").strip()
    if not clean or len(clean) > 260:
        return False
    try:
        parsed = urlparse(clean)
        return parsed.scheme in ("http", "https") and bool(parsed.hostname)
    except Exception:
        return False


def _is_local_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").strip().lower()
        return host in ("127.0.0.1", "localhost", "::1")
    except Exception:
        return False


def is_ai_provider_ready(settings: dict[str, Any] | None = None) -> bool:
    st = settings if settings is not None else get_all_settings()
    provider = str(st.get("ai_provider") or "gemini").strip().lower()
    if provider == "ollama":
        return _is_valid_provider_url(str(st.get("ollama_base_url") or "http://127.0.0.1:11434"))
    if provider == "openai_compat":
        base = str(st.get("openai_base_url") or "").strip()
        if not _is_valid_provider_url(base):
            return False
        return has_openai_api_key() or _is_local_url(base)
    return has_gemini_api_key()


def test_ai_provider_connection(
    provider: str,
    base_url: str,
    *,
    api_key: str = "",
) -> dict[str, Any]:
    """Lightweight connection + model discovery check for Ollama or OpenAI-compatible servers."""
    prov = (provider or "").strip().lower()
    clean_url = (base_url or "").strip().rstrip("/")
    if not _is_valid_provider_url(clean_url):
        return {
            "ok": False,
            "models": [],
            "detail": "URL endpoint tidak valid (wajib http:// atau https://).",
        }

    key = (api_key or "").strip() or get_openai_api_key()
    headers: dict[str, str] = {"Accept": "application/json"}
    if prov == "openai_compat" and key:
        headers["Authorization"] = f"Bearer {key}"

    target = f"{clean_url}/api/tags" if prov == "ollama" else f"{clean_url}/models"
    try:
        with httpx.Client(timeout=httpx.Timeout(6.0, connect=3.5), follow_redirects=True) as client:
            resp = client.get(target, headers=headers)
        if resp.status_code in (401, 403):
            return {
                "ok": False,
                "models": [],
                "detail": "API Key ditolak oleh server (HTTP 401/403).",
            }
        if resp.status_code >= 400:
            return {
                "ok": False,
                "models": [],
                "detail": f"Server merespons HTTP {resp.status_code}.",
            }
        body = resp.json()
        models: list[str] = []
        if prov == "ollama" and isinstance(body, dict):
            for m in body.get("models") or []:
                name = str(m.get("name") or "").strip()
                if name:
                    models.append(name)
        elif isinstance(body, dict) and isinstance(body.get("data"), list):
            for m in body["data"][:40]:
                mid = str(m.get("id") or "").strip()
                if mid:
                    models.append(mid)
        return {
            "ok": True,
            "models": models[:40],
            "detail": (
                f"Terhubung ({len(models)} model terdeteksi)."
                if models
                else "Terhubung ke server (daftar model kosong, ketik nama model manual)."
            ),
        }
    except (httpx.ConnectError, httpx.TimeoutException, OSError):
        hint = (
            f"Tidak bisa menghubungi Ollama di {clean_url}. Pastikan Ollama sedang berjalan."
            if prov == "ollama"
            else f"Tidak bisa menghubungi {clean_url}. Periksa URL atau koneksi."
        )
        return {"ok": False, "models": [], "detail": hint}
    except Exception as exc:
        return {
            "ok": False,
            "models": [],
            "detail": f"Gagal memeriksa server: {redact_secrets(str(exc), (key,))[:120]}",
        }


def _build_system_instruction(city: str, settings: dict[str, Any] | None = None) -> str:
    st = settings or {}
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    lang = str(st.get("ai_language") or "id").strip().lower()
    if lang == "en":
        lang_rule = "- Always respond in clear, concise English."
    elif lang == "auto":
        lang_rule = "- Match the language used by the user naturally and concisely."
    else:
        lang_rule = "- Jawab dalam Bahasa Indonesia yang natural, ringkas, dan jelas (atau ikuti bahasa pengguna jika mereka menulis dalam bahasa Inggris)."

    persona_id = str(st.get("ai_persona_preset") or "default").strip().lower()
    persona_block = _PERSONA_PROMPT_MAP.get(persona_id, "")
    custom_prompt = str(st.get("ai_custom_prompt") or "").strip()[:800]
    extra_lines: list[str] = []
    if persona_block:
        extra_lines.append(f"- Gaya Persona: {persona_block}")
    if custom_prompt:
        extra_lines.append(f"- Instruksi Tambahan Pengguna: {custom_prompt}")
    extra_section = ("\n" + "\n".join(extra_lines)) if extra_lines else ""

    return (
        "Kamu adalah Rainy, asisten desktop pribadi yang ringan dan langsung ke inti "
        "di komputer Windows milik pengguna.\n"
        f"- Lokasi default pengguna: {city}. Waktu sistem saat ini: {now_str}.\n"
        f"{lang_rule}\n"
        "- Jangan pernah menebak atau mengarang data real-time (CPU, RAM, GPU, baterai, SSD, jaringan, cuaca, jadwal sholat, watchlist saham/crypto, berita, lagu yang sedang diputar, clipboard, catatan, atau daftar tugas). "
        "Selalu panggil tool yang tersedia terlebih dahulu.\n"
        "- Jika pengguna mengirim tangkapan layar/gambar (Rainy Vision), baca dan analisis teks/kode/UI di gambar secara teliti, lalu jawab langsung sesuai permintaan.\n"
        "- Panggil `run_speedtest` HANYA jika pengguna secara eksplisit meminta tes kecepatan internet.\n"
        "- Jika pengguna ingin menyelesaikan atau menghapus tugas tanpa menyebut ID, panggil `list_todos` lebih dulu untuk memastikan ID yang benar.\n"
        "- Format jawaban dengan rapi dan ringkas: pakai bullet pendek atau angka penting yang ditebalkan, hindari paragraf panjang bertele-tele atau kata-kata klise AI."
        f"{extra_section}"
    )


def _mark_model_cooldown(model_name: str, exc: Exception) -> None:
    text = f"{type(exc).__name__}: {exc}".lower()
    is_not_found = "404" in text or "not_found" in text or "no longer available" in text
    duration = _COOLDOWN_NOT_FOUND_SEC if is_not_found else _COOLDOWN_TRANSIENT_SEC
    with _COOLDOWN_LOCK:
        _MODEL_COOLDOWN_UNTIL[model_name] = time.monotonic() + duration


def _clear_model_cooldown(model_name: str) -> None:
    with _COOLDOWN_LOCK:
        _MODEL_COOLDOWN_UNTIL.pop(model_name, None)


def _candidate_models(settings: dict[str, Any]) -> list[str]:
    primary = str(settings.get("primary_model") or GEMINI_PRIMARY_MODEL).strip()
    fallback = str(settings.get("fallback_model") or GEMINI_FALLBACK_MODEL).strip()
    raw = [primary, fallback, *_HARD_FALLBACK_MODELS]
    deduped: list[str] = []
    for name in raw:
        if name and name not in deduped:
            deduped.append(name)

    now = time.monotonic()
    healthy: list[str] = []
    cooling: list[str] = []
    with _COOLDOWN_LOCK:
        for name in deduped:
            until = _MODEL_COOLDOWN_UNTIL.get(name, 0.0)
            if until > now:
                cooling.append(name)
            else:
                healthy.append(name)
    # Try healthy models first; keep cooling models at the end as last resort
    return healthy + cooling


def _classify_error(exc: Exception) -> str:
    text = f"{type(exc).__name__}: {exc}".lower()
    if any(
        token in text
        for token in (
            "api_key_invalid",
            "api key not valid",
            "invalid api key",
            "permission_denied",
            "401",
            "403",
            "unauthenticated",
        )
    ):
        return "auth"
    if any(
        token in text
        for token in (
            "404",
            "not_found",
            "not found",
            "no longer available",
            "is not supported",
            "429",
            "resource_exhausted",
            "quota",
            "rate limit",
            "500",
            "502",
            "503",
            "504",
            "unavailable",
            "overloaded",
            "high demand",
            "deadline",
            "timed out",
            "timeout",
            "readtimeout",
        )
    ):
        return "retryable_model"
    if any(
        token in text
        for token in (
            "connecterror",
            "connection",
            "dns",
            "network",
            "ssl",
        )
    ):
        return "network"
    return "other"


def _make_function_response_part(types_mod: Any, name: str, result: dict[str, Any], call_id: str | None = None) -> Any:
    """Create a types.Part function response compatible across google-genai versions."""
    kwargs: dict[str, Any] = {
        "name": name,
        "response": {"result": result},
    }
    if call_id:
        kwargs["id"] = call_id
    try:
        return types_mod.Part.from_function_response(**kwargs)
    except Exception:
        return types_mod.Part(
            function_response=types_mod.FunctionResponse(**kwargs)
        )


def _extract_args(fc: Any) -> dict[str, Any]:
    raw = getattr(fc, "args", None)
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    try:
        return dict(raw)
    except Exception:
        return {}


def _build_initial_contents(
    types_mod: Any,
    history: list[dict[str, Any]],
    user_text: str,
    image_blob: tuple[bytes, str] | None = None,
) -> list[Any]:
    contents: list[Any] = []
    for msg in history:
        text = (msg.get("content") or "").strip()
        if not text:
            continue
        role = "user" if msg.get("role") == "user" else "model"
        contents.append(
            types_mod.Content(
                role=role,
                parts=[types_mod.Part.from_text(text=text)],
            )
        )
    user_parts: list[Any] = []
    if image_blob is not None:
        raw_bytes, mime = image_blob
        user_parts.append(types_mod.Part.from_bytes(data=raw_bytes, mime_type=mime))
    user_parts.append(types_mod.Part.from_text(text=user_text))
    contents.append(
        types_mod.Content(
            role="user",
            parts=user_parts,
        )
    )
    return contents


def _build_generate_config(
    types_mod: Any,
    system_instruction: str,
    enabled_tools: list[Callable[..., Any]] | None = None,
) -> Any:
    afc_cfg = None
    if hasattr(types_mod, "AutomaticFunctionCallingConfig"):
        try:
            afc_cfg = types_mod.AutomaticFunctionCallingConfig(disable=True)
        except Exception:
            afc_cfg = None

    tool_list = TOOL_FUNCTIONS if enabled_tools is None else enabled_tools
    kwargs: dict[str, Any] = {
        "system_instruction": system_instruction,
        "temperature": 0.4,
    }
    if tool_list:
        kwargs["tools"] = tool_list
    if afc_cfg is not None:
        kwargs["automatic_function_calling"] = afc_cfg

    return types_mod.GenerateContentConfig(**kwargs)


def _stream_openai_compat_reply(
    *,
    provider: str,
    settings: dict[str, Any],
    clean_text: str,
    clean_token: str,
    image_blob: tuple[bytes, str] | None,
    prior_history: list[dict[str, Any]],
    system_instruction: str,
    disabled_tools: set[str],
) -> Iterator[tuple[str, dict[str, Any]]]:
    """Stream replies & multi-round tool calls via Ollama (/v1/chat/completions) or OpenAI-compatible APIs."""
    is_ollama = provider == "ollama"
    if is_ollama:
        raw_base = str(settings.get("ollama_base_url") or "http://127.0.0.1:11434").strip().rstrip("/")
        endpoint = f"{raw_base}/chat/completions" if raw_base.endswith("/v1") else f"{raw_base}/v1/chat/completions"
        model_name = str(settings.get("ollama_model") or "llama3.2").strip() or "llama3.2"
        api_key = ""
        display_model = f"ollama/{model_name}"
    else:
        raw_base = str(settings.get("openai_base_url") or "https://api.openai.com/v1").strip().rstrip("/")
        endpoint = f"{raw_base}/chat/completions"
        model_name = str(settings.get("openai_model") or "gpt-4o-mini").strip() or "gpt-4o-mini"
        api_key = get_openai_api_key()
        if not api_key and not _is_local_url(raw_base):
            raise AgentError(
                "API Key OpenAI-compatible belum diisi. Masukkan di Pengaturan > AI & Macro.",
                status_code=400,
                code="missing_api_key",
            )
        display_model = model_name

    if not _is_valid_provider_url(raw_base):
        raise AgentError(
            "URL provider AI tidak valid (harus http:// atau https://).",
            status_code=400,
            code="invalid_provider_url",
        )

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_instruction}]
    for msg in prior_history:
        txt = (msg.get("content") or "").strip()
        if not txt:
            continue
        messages.append(
            {
                "role": "user" if msg.get("role") == "user" else "assistant",
                "content": txt,
            }
        )

    if image_blob is not None:
        raw_bytes, mime = image_blob
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": clean_text},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                ],
            }
        )
    else:
        messages.append({"role": "user", "content": clean_text})

    tool_schemas = get_openai_tool_schemas(disabled_tools)
    use_tools = bool(tool_schemas)
    headers: dict[str, str] = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    tools_used: list[dict[str, Any]] = []
    todos_changed = False
    accumulated_text: list[str] = []
    prompt_tokens = 0
    output_tokens = 0
    total_tokens = 0
    saw_usage = False

    with _thinking_scope():
        yield ("status", {"phase": "thinking", "model": display_model, "detail": f"Menghubungi {display_model}..."})
        timeout = httpx.Timeout(45.0, connect=6.0)
        try:
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                for _round in range(MAX_TOOL_ROUNDS):
                    body: dict[str, Any] = {
                        "model": model_name,
                        "messages": messages,
                        "temperature": 0.4,
                        "stream": True,
                    }
                    if use_tools and tool_schemas:
                        body["tools"] = tool_schemas
                        body["tool_choice"] = "auto"

                    retry_without_tools = False
                    round_text_parts: list[str] = []
                    tool_call_map: dict[int, dict[str, str]] = {}

                    with client.stream("POST", endpoint, json=body, headers=headers) as resp:
                        if resp.status_code == 400 and use_tools and is_ollama:
                            # Some local Ollama models do not support function calling; degrade gracefully
                            use_tools = False
                            retry_without_tools = True
                        elif resp.status_code in (401, 403):
                            raise AgentError(
                                "API Key provider AI ditolak (401/403). Periksa key di Pengaturan > AI & Macro.",
                                status_code=401,
                                code="invalid_api_key",
                            )
                        elif resp.status_code >= 400:
                            err_body = redact_secrets(resp.read().decode("utf-8", errors="ignore"), (api_key,))[:220]
                            raise AgentError(
                                f"Provider AI ({display_model}) mengembalikan HTTP {resp.status_code}: {err_body}",
                                status_code=502,
                                code="provider_error",
                            )
                        else:
                            for raw_line in resp.iter_lines():
                                line = raw_line.strip()
                                if not line or not line.startswith("data:"):
                                    continue
                                data_str = line[5:].strip()
                                if data_str == "[DONE]":
                                    break
                                try:
                                    chunk = json.loads(data_str)
                                except Exception:
                                    continue

                                usage_obj = chunk.get("usage")
                                if isinstance(usage_obj, dict):
                                    p = int(usage_obj.get("prompt_tokens") or 0)
                                    c = int(usage_obj.get("completion_tokens") or 0)
                                    t = int(usage_obj.get("total_tokens") or 0)
                                    if p or c or t:
                                        saw_usage = True
                                        prompt_tokens += p
                                        output_tokens += c
                                        total_tokens += max(t, p + c)

                                choices = chunk.get("choices") or []
                                if not choices:
                                    continue
                                delta = choices[0].get("delta") or {}
                                content_piece = delta.get("content")
                                if isinstance(content_piece, str) and content_piece:
                                    round_text_parts.append(content_piece)
                                    accumulated_text.append(content_piece)
                                    yield ("token", {"text": content_piece})

                                tc_list = delta.get("tool_calls") or []
                                for tc in tc_list:
                                    idx = int(tc.get("index", 0))
                                    slot = tool_call_map.setdefault(
                                        idx,
                                        {"id": "", "name": "", "arguments": ""},
                                    )
                                    if tc.get("id"):
                                        slot["id"] = str(tc["id"])
                                    fn_part = tc.get("function") or {}
                                    if fn_part.get("name"):
                                        slot["name"] += str(fn_part["name"])
                                    if fn_part.get("arguments"):
                                        slot["arguments"] += str(fn_part["arguments"])

                    if retry_without_tools:
                        continue

                    if not tool_call_map:
                        break

                    ordered_tcs = [tool_call_map[i] for i in sorted(tool_call_map.keys()) if tool_call_map[i]["name"]]
                    assistant_tc_msg: dict[str, Any] = {
                        "role": "assistant",
                        "content": "".join(round_text_parts) or None,
                        "tool_calls": [
                            {
                                "id": tc["id"] or f"call_{idx}",
                                "type": "function",
                                "function": {
                                    "name": tc["name"],
                                    "arguments": tc["arguments"] or "{}",
                                },
                            }
                            for idx, tc in enumerate(ordered_tcs)
                        ],
                    }
                    messages.append(assistant_tc_msg)

                    for idx, tc in enumerate(ordered_tcs):
                        fn_name = tc["name"]
                        try:
                            fn_args = json.loads(tc["arguments"] or "{}")
                            if not isinstance(fn_args, dict):
                                fn_args = {}
                        except Exception:
                            fn_args = {}
                        spec_preview = TOOL_REGISTRY.get(fn_name) or {
                            "label": fn_name,
                            "running_label": f"Menjalankan {fn_name}...",
                        }
                        yield (
                            "tool_start",
                            {
                                "name": fn_name,
                                "label": spec_preview["label"],
                                "running_label": spec_preview["running_label"],
                            },
                        )
                        result, ok, spec = execute_tool_call(
                            fn_name,
                            fn_args,
                            disabled_tools=disabled_tools,
                        )
                        if spec.get("mutates_todos") and ok:
                            todos_changed = True
                        entry = {"name": fn_name, "label": spec.get("label") or fn_name, "ok": bool(ok)}
                        tools_used.append(entry)
                        yield ("tool_done", entry)
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tc["id"] or f"call_{idx}",
                                "content": json.dumps(result, ensure_ascii=False),
                            }
                        )
        except AgentError:
            raise
        except (httpx.ConnectError, httpx.TimeoutException, OSError) as exc:
            hint = (
                f"Server Ollama tidak merespons di {raw_base}. Pastikan Ollama aktif dan model '{model_name}' sudah di-pull."
                if is_ollama
                else f"Tidak dapat terhubung ke server AI di {raw_base}. Periksa URL atau koneksi internet."
            )
            raise AgentError(hint, status_code=503, code="network_error") from exc
        except Exception as exc:
            safe_err = redact_secrets(str(exc), (api_key,))
            raise AgentError(f"Gagal memproses permintaan AI ({display_model}): {safe_err}", status_code=502) from exc

    final_text = "".join(accumulated_text).strip() or "Selesai diproses, tetapi model tidak mengembalikan teks jawaban."
    dedup_tools: list[dict[str, Any]] = []
    seen_tk: set[tuple[str, bool]] = set()
    for t in tools_used:
        k = (str(t.get("name")), bool(t.get("ok", True)))
        if k not in seen_tk:
            seen_tk.add(k)
            dedup_tools.append(t)

    if clean_token:
        delete_vision_image(clean_token)

    if not saw_usage:
        prompt_tokens = max(12, len(clean_text) // 4 + (258 if image_blob is not None else 0))
        output_tokens = max(8, len(final_text) // 4)
        total_tokens = prompt_tokens + output_tokens

    try:
        record_gemini_usage(
            model=display_model,
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            has_vision=image_blob is not None,
            tool_calls=len(tools_used),
            is_estimated=not saw_usage,
            status="ok",
        )
    except Exception:
        pass

    stored_user_text = f"[Tanya Layar] {clean_text}" if image_blob is not None else clean_text
    if image_blob is not None:
        dedup_tools.insert(0, {"name": "rainy_vision", "label": "Rainy Vision", "ok": True})

    user_msg = append_chat_message("user", stored_user_text)
    assistant_msg = append_chat_message(
        "assistant",
        final_text,
        tools_used=dedup_tools or None,
        model_used=display_model,
        used_fallback=False,
    )
    yield (
        "done",
        {
            "user_message": user_msg,
            "assistant_message": assistant_msg,
            "model_used": display_model,
            "used_fallback": False,
            "tools_used": dedup_tools,
            "todos_changed": todos_changed,
            "turn_usage": {
                "prompt_tokens": prompt_tokens,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens,
                "is_estimated": not saw_usage,
            },
            "usage_summary": get_gemini_usage_summary(),
        },
    )


def stream_agent_reply(
    user_text: str,
    *,
    image_token: str | None = None,
) -> Iterator[tuple[str, dict[str, Any]]]:
    """Run one complete Rainy AI Agent turn, yielding `(event_name, payload)` SSE tuples.

    Events:
    - `status`: `{"phase": "thinking", "model": "..."}`
    - `tool_start`: `{"name": "...", "label": "...", "running_label": "..."}`
    - `tool_done`: `{"name": "...", "label": "...", "ok": bool}`
    - `token`: `{"text": "..."}`
    - `done`: `{"user_message": ..., "assistant_message": ..., "model_used": ..., "tools_used": [...], "todos_changed": bool}`
    """
    image_blob: tuple[bytes, str] | None = None
    clean_token = (image_token or "").strip()
    if clean_token:
        image_blob = get_vision_image(clean_token, consume=False)
        if image_blob is None:
            raise AgentError(
                "Tangkapan layar sudah kedaluwarsa di memori (> 5 menit). Silakan tangkap layar ulang.",
                status_code=400,
                code="vision_expired",
            )

    clean_text = (user_text or "").strip()
    if not clean_text:
        if image_blob is not None:
            clean_text = "Jelaskan isi tangkapan layar ini secara ringkas dan jelas."
        else:
            raise AgentError("Pesan tidak boleh kosong.", status_code=400, code="empty_message")

    settings = get_all_settings()
    city = str(settings.get("city") or DEFAULT_CITY)
    prior_history = get_chat_history(limit=HISTORY_CONTEXT_LIMIT)
    disabled_tools = {
        str(x).strip() for x in (settings.get("ai_disabled_tools") or []) if str(x).strip()
    }
    system_instruction = _build_system_instruction(city, settings)

    provider = str(settings.get("ai_provider") or "gemini").strip().lower()
    if provider in ("ollama", "openai_compat"):
        yield from _stream_openai_compat_reply(
            provider=provider,
            settings=settings,
            clean_text=clean_text,
            clean_token=clean_token,
            image_blob=image_blob,
            prior_history=prior_history,
            system_instruction=system_instruction,
            disabled_tools=disabled_tools,
        )
        return

    api_key = get_gemini_api_key()
    if not api_key:
        raise AgentError(
            "GEMINI_API_KEY belum diatur. Masukkan API Key Gemini di kolom Chat atau Pengaturan terlebih dahulu.",
            status_code=400,
            code="missing_api_key",
        )

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise AgentError(
            "Library `google-genai` belum terpasang di environment Python Rainy.",
            status_code=500,
            code="sdk_missing",
        ) from exc

    primary_configured = str(settings.get("primary_model") or GEMINI_PRIMARY_MODEL).strip()
    models_to_try = _candidate_models(settings)
    enabled_tools = get_enabled_tool_functions(disabled_tools)
    config = _build_generate_config(types, system_instruction, enabled_tools=enabled_tools)

    # Disable SDK's hidden 5x exponential retry loop (which hangs 1-2 min on 503!)
    # and enforce a crisp 20s timeout so our multi-model fallback cascade switches cleanly.
    http_opts_kwargs: dict[str, Any] = {"timeout": _HTTP_TIMEOUT_MS}
    if hasattr(types, "HttpRetryOptions"):
        try:
            http_opts_kwargs["retry_options"] = types.HttpRetryOptions(attempts=1)
        except Exception:
            pass
    try:
        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(**http_opts_kwargs))
    except TypeError:
        client = genai.Client(api_key=api_key)

    tools_used: list[dict[str, Any]] = []
    todos_changed = False
    model_used = models_to_try[0]
    used_fallback = False
    final_text = ""
    last_error: Exception | None = None
    turn_prompt_tokens = 0
    turn_output_tokens = 0
    turn_total_tokens = 0
    saw_real_usage = False

    with _thinking_scope():
        for idx, candidate_model in enumerate(models_to_try):
            model_used = candidate_model
            status_detail = (
                f"Mencoba model cadangan {candidate_model}..."
                if idx > 0
                else "Berpikir..."
            )
            yield ("status", {"phase": "thinking", "model": candidate_model, "detail": status_detail})

            contents = _build_initial_contents(types, prior_history, clean_text, image_blob=image_blob)
            round_tools: list[dict[str, Any]] = []
            round_todos_changed = False
            emitted_any_token = False
            accumulated_text: list[str] = []
            model_prompt_tokens = 0
            model_output_tokens = 0
            model_total_tokens = 0
            model_saw_usage = False

            try:
                for _round in range(MAX_TOOL_ROUNDS):
                    model_parts: list[Any] = []
                    function_calls: list[Any] = []
                    round_usage_meta = None

                    stream = client.models.generate_content_stream(
                        model=candidate_model,
                        contents=contents,
                        config=config,
                    )

                    for chunk in stream:
                        um = getattr(chunk, "usage_metadata", None)
                        if um is not None:
                            round_usage_meta = um
                        candidates = getattr(chunk, "candidates", None) or []
                        if not candidates:
                            continue
                        content_obj = getattr(candidates[0], "content", None)
                        parts = getattr(content_obj, "parts", None) or []
                        for part in parts:
                            model_parts.append(part)
                            fc = getattr(part, "function_call", None)
                            if fc is not None:
                                function_calls.append(fc)
                                continue
                            is_thought = bool(getattr(part, "thought", False))
                            part_text = getattr(part, "text", None)
                            if part_text and not is_thought:
                                emitted_any_token = True
                                accumulated_text.append(part_text)
                                yield ("token", {"text": part_text})

                    if round_usage_meta is not None:
                        p_cnt = int(getattr(round_usage_meta, "prompt_token_count", 0) or 0)
                        c_cnt = int(getattr(round_usage_meta, "candidates_token_count", 0) or 0)
                        th_cnt = int(getattr(round_usage_meta, "thoughts_token_count", 0) or 0)
                        t_cnt = int(getattr(round_usage_meta, "total_token_count", 0) or 0)
                        if p_cnt or c_cnt or t_cnt:
                            model_saw_usage = True
                            model_prompt_tokens += p_cnt
                            model_output_tokens += (c_cnt + th_cnt)
                            model_total_tokens += max(t_cnt, p_cnt + c_cnt + th_cnt)

                    if not function_calls:
                        break

                    # Preserve verbatim model parts (including any thought_signature)
                    contents.append(types.Content(role="model", parts=model_parts))

                    response_parts: list[Any] = []
                    for fc in function_calls:
                        fn_name = str(getattr(fc, "name", "") or "")
                        fn_args = _extract_args(fc)
                        call_id = getattr(fc, "id", None)
                        spec_preview = TOOL_REGISTRY.get(fn_name) or {
                            "label": fn_name,
                            "running_label": f"Menjalankan {fn_name}...",
                        }

                        yield (
                            "tool_start",
                            {
                                "name": fn_name,
                                "label": spec_preview["label"],
                                "running_label": spec_preview["running_label"],
                            },
                        )

                        result, ok, spec = execute_tool_call(
                            fn_name,
                            fn_args,
                            disabled_tools=disabled_tools,
                        )
                        if spec.get("mutates_todos") and ok:
                            round_todos_changed = True

                        entry = {
                            "name": fn_name,
                            "label": spec.get("label") or fn_name,
                            "ok": bool(ok),
                        }
                        round_tools.append(entry)
                        yield ("tool_done", entry)

                        response_parts.append(
                            _make_function_response_part(types, fn_name, result, call_id=call_id)
                        )

                    contents.append(types.Content(role="user", parts=response_parts))

                tools_used = round_tools
                todos_changed = round_todos_changed
                final_text = "".join(accumulated_text).strip()
                turn_prompt_tokens = model_prompt_tokens
                turn_output_tokens = model_output_tokens
                turn_total_tokens = model_total_tokens
                saw_real_usage = model_saw_usage
                used_fallback = bool(
                    idx > 0 or (primary_configured and candidate_model != primary_configured)
                )
                last_error = None
                _clear_model_cooldown(candidate_model)
                set_api_key_status("valid")
                break

            except Exception as exc:
                last_error = exc
                kind = _classify_error(exc)
                safe_err = redact_secrets(str(exc), (api_key,))
                if kind == "auth":
                    set_api_key_status("invalid", "API Key ditolak oleh server Gemini.")
                    raise AgentError(
                        "API Key Gemini ditolak (tidak valid atau tidak punya izin). Periksa kembali key di Pengaturan.",
                        status_code=401,
                        code="invalid_api_key",
                    ) from exc
                if kind == "network":
                    raise AgentError(
                        "Tidak bisa terhubung ke server Gemini API. Periksa koneksi internet kamu.",
                        status_code=503,
                        code="network_error",
                    ) from exc
                if kind == "retryable_model":
                    _mark_model_cooldown(candidate_model, exc)
                    # Cascade cleanly if we haven't streamed partial text or mutated todos
                    if not emitted_any_token and not round_todos_changed and idx < len(models_to_try) - 1:
                        next_model = models_to_try[idx + 1]
                        yield (
                            "status",
                            {
                                "phase": "fallback",
                                "model": next_model,
                                "detail": f"{candidate_model} sibuk, beralih ke {next_model}...",
                            },
                        )
                        continue
                raise AgentError(
                    f"Gagal memproses permintaan Gemini ({candidate_model}): {safe_err}",
                    status_code=502,
                    code="gemini_error",
                ) from exc

    if last_error is not None and not final_text:
        safe_last = redact_secrets(str(last_error), (api_key,))
        raise AgentError(
            f"Semua model Gemini cadangan gagal merespons. Coba lagi sebentar lagi ({safe_last})",
            status_code=502,
            code="all_models_failed",
        )

    if not final_text:
        final_text = "Selesai diproses, tetapi model tidak mengembalikan teks jawaban."

    # Deduplicate tool badges while keeping execution order
    dedup_tools: list[dict[str, Any]] = []
    seen_tool_keys: set[tuple[str, bool]] = set()
    for t in tools_used:
        key = (str(t.get("name")), bool(t.get("ok", True)))
        if key not in seen_tool_keys:
            seen_tool_keys.add(key)
            dedup_tools.append(t)

    if clean_token:
        delete_vision_image(clean_token)

    # Record token usage locally (fallback estimate if SDK omitted usage_metadata)
    if not saw_real_usage:
        turn_prompt_tokens = max(12, len(clean_text) // 4 + (258 if image_blob is not None else 0))
        turn_output_tokens = max(8, len(final_text) // 4)
        turn_total_tokens = turn_prompt_tokens + turn_output_tokens

    try:
        record_gemini_usage(
            model=model_used,
            prompt_tokens=turn_prompt_tokens,
            output_tokens=turn_output_tokens,
            total_tokens=turn_total_tokens,
            has_vision=image_blob is not None,
            tool_calls=len(tools_used),
            is_estimated=not saw_real_usage,
            status="ok",
        )
    except Exception:
        pass

    stored_user_text = f"[Tanya Layar] {clean_text}" if image_blob is not None else clean_text
    if image_blob is not None:
        dedup_tools.insert(0, {"name": "rainy_vision", "label": "Rainy Vision", "ok": True})

    user_msg = append_chat_message("user", stored_user_text)
    assistant_msg = append_chat_message(
        "assistant",
        final_text,
        tools_used=dedup_tools or None,
        model_used=model_used,
        used_fallback=used_fallback,
    )

    yield (
        "done",
        {
            "user_message": user_msg,
            "assistant_message": assistant_msg,
            "model_used": model_used,
            "used_fallback": used_fallback,
            "tools_used": dedup_tools,
            "todos_changed": todos_changed,
            "turn_usage": {
                "prompt_tokens": turn_prompt_tokens,
                "output_tokens": turn_output_tokens,
                "total_tokens": turn_total_tokens,
                "is_estimated": not saw_real_usage,
            },
            "usage_summary": get_gemini_usage_summary(),
        },
    )


def run_agent_turn(user_text: str, *, image_token: str | None = None) -> dict[str, Any]:
    """Run one complete synchronous agent turn and return the final `done` payload."""
    final_payload: dict[str, Any] | None = None
    for event_name, payload in stream_agent_reply(user_text, image_token=image_token):
        if event_name == "done":
            final_payload = payload
    if final_payload is None:
        raise AgentError("Agent tidak mengembalikan hasil.", status_code=500)
    return final_payload
