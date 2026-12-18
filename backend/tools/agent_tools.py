"""Modular Local Tool Registry for Rainy Phase 3 Gemini AI Agent.

All tool functions stay strictly decoupled from the Gemini SDK so they can be
invoked both by Function Calling and directly in unit tests.
"""

from __future__ import annotations

from datetime import datetime
import inspect
from typing import Any, Callable

from backend.config import DEFAULT_CITY
from backend.database import get_setting
from backend.tools.care import build_daily_briefing as _build_daily_briefing
from backend.tools.clipboard import list_clipboard_items as _list_clipboard_items
from backend.tools.launcher import (
    evaluate_instant as _evaluate_instant,
    launch_app_by_name as _launch_app_by_name,
)
from backend.tools.music import (
    control_system_media as _control_system_media,
    fetch_lyrics as _fetch_lyrics,
    get_system_now_playing as _get_system_now_playing,
)
from backend.tools.network import (
    get_last_speedtest,
    get_network_status as _get_network_status,
    run_cloudflare_speedtest,
)
from backend.tools.news import fetch_news
from backend.tools.notes import (
    create_note as _create_note,
    list_notes as _list_notes,
)
from backend.tools.prayer import fetch_prayer_sync
from backend.tools.stocks import fetch_tech_stocks
from backend.tools.system_info import get_system_health as _get_system_health
from backend.tools.todos import (
    add_todo as _add_todo,
    delete_todo as _delete_todo,
    list_todos as _list_todos,
    update_todo as _update_todo,
)
from backend.tools.weather import fetch_weather_sync

_DAYS_ID = (
    "Senin",
    "Selasa",
    "Rabu",
    "Kamis",
    "Jumat",
    "Sabtu",
    "Minggu",
)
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


def _default_city() -> str:
    return str(get_setting("city", DEFAULT_CITY) or DEFAULT_CITY).strip() or DEFAULT_CITY


def get_current_datetime() -> dict[str, Any]:
    """Mengambil tanggal, hari, dan jam lokal komputer pengguna saat ini."""
    now = datetime.now()
    return {
        "iso": now.isoformat(timespec="seconds"),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "day_id": _DAYS_ID[now.weekday()],
        "formatted_id": f"{_DAYS_ID[now.weekday()]}, {now.day} {_MONTHS_ID[now.month]} {now.year} {now.strftime('%H:%M')}",
    }


def get_system_health(include_processes: bool = True) -> dict[str, Any]:
    """Memeriksa kondisi hardware laptop/PC secara real-time: CPU, RAM, GPU, suhu, baterai, SSD, dan top 3 proses pemakan CPU/RAM.

    Args:
        include_processes: Jika True, sertakan daftar 3 proses pemakan CPU dan RAM tertinggi.
    """
    data = _get_system_health(include_top_processes=bool(include_processes))
    return {
        "cpu": data.get("cpu"),
        "ram": data.get("ram"),
        "gpu": data.get("gpu"),
        "battery": data.get("battery"),
        "disks": data.get("disks"),
        "top_processes": data.get("top_processes"),
    }


def get_network_status() -> dict[str, Any]:
    """Memeriksa status koneksi jaringan (Ethernet kabel / Wi-Fi / LAN lokal / Offline), kecepatan link Ethernet, nama Wi-Fi (SSID), IP lokal (IPv4/IPv6), kecepatan download/upload real-time, serta hasil speedtest Cloudflare terakhir jika ada."""
    return {
        "network": _get_network_status(),
        "last_speedtest": get_last_speedtest(),
    }


def run_speedtest() -> dict[str, Any]:
    """Menjalankan Cloudflare Speedtest on-demand untuk mengukur ping, jitter, download (10 MB), dan upload (2 MB). Hanya panggil jika pengguna secara eksplisit meminta tes kecepatan internet."""
    return run_cloudflare_speedtest()


def get_weather(city: str = "") -> dict[str, Any]:
    """Mengambil prakiraan cuaca real-time dari Open-Meteo (suhu, terasa seperti, kondisi, kelembapan, peluang hujan, suhu min/maks).

    Args:
        city: Nama kota opsional (misal 'Jakarta', 'Bandung'). Kosongkan untuk memakai kota default pengguna.
    """
    target = (city or "").strip() or _default_city()
    return fetch_weather_sync(target, force_refresh=False)


def get_prayer_times(city: str = "") -> dict[str, Any]:
    """Mengambil jadwal sholat 5 waktu (Kemenag RI) hari ini beserta sholat berikutnya dan hitung mundurnya.

    Args:
        city: Nama kota opsional. Kosongkan untuk memakai kota default pengguna.
    """
    target = (city or "").strip() or _default_city()
    return fetch_prayer_sync(target, force_refresh=False)


def list_todos(include_done: bool = True) -> dict[str, Any]:
    """Membaca daftar tugas (To-Do List) lokal pengguna dari database SQLite.

    Args:
        include_done: Jika True, tampilkan semua tugas termasuk yang sudah selesai. Jika False, hanya tugas aktif.
    """
    return _list_todos(include_done=bool(include_done))


def add_todo(title: str, priority: str = "medium", due_time: str = "") -> dict[str, Any]:
    """Menambahkan tugas baru ke To-Do List lokal pengguna.

    Args:
        title: Judul atau isi tugas yang akan ditambahkan.
        priority: Tingkat prioritas: 'high' (tinggi), 'medium' (sedang), atau 'low' (rendah).
        due_time: Target jam selesai opsional dalam format 'HH:MM' (misal '20:00'), atau string kosong.
    """
    item = _add_todo(title=title, priority=priority, due_time=due_time or None)
    return {"ok": True, "created": item, "summary": _list_todos(include_done=True)["summary"]}


def complete_todo(todo_id: int) -> dict[str, Any]:
    """Menandai satu tugas di To-Do List sebagai selesai berdasarkan ID-nya.

    Args:
        todo_id: ID angka tugas yang ingin diselesaikan (lihat lewat list_todos terlebih dahulu).
    """
    updated = _update_todo(int(todo_id), is_done=True)
    if updated is None:
        return {"ok": False, "error": f"Tugas dengan ID {todo_id} tidak ditemukan."}
    return {"ok": True, "updated": updated, "summary": _list_todos(include_done=True)["summary"]}


def delete_todo(todo_id: int) -> dict[str, Any]:
    """Menghapus satu tugas dari To-Do List berdasarkan ID-nya.

    Args:
        todo_id: ID angka tugas yang ingin dihapus.
    """
    ok = _delete_todo(int(todo_id))
    if not ok:
        return {"ok": False, "error": f"Tugas dengan ID {todo_id} tidak ditemukan."}
    return {"ok": True, "deleted_id": int(todo_id), "summary": _list_todos(include_done=True)["summary"]}


def get_tech_news(limit: int = 8) -> dict[str, Any]:
    """Mengambil daftar berita teknologi terbaru berbahasa Indonesia dari CNBC Tech, CNN Teknologi, DetikINET, dan Antara Tekno.

    Args:
        limit: Jumlah maksimum berita yang dikembalikan (1 sampai 15, default 8).
    """
    safe_limit = max(1, min(15, int(limit or 8)))
    res = fetch_news("tech", force_refresh=False, limit=safe_limit)
    articles = [
        {
            "title": a.get("title"),
            "source": a.get("source"),
            "age": a.get("age_label"),
            "summary": a.get("summary"),
            "url": a.get("url"),
        }
        for a in (res.get("articles") or [])[:safe_limit]
    ]
    return {
        "available": bool(res.get("available")),
        "updated_at": res.get("updated_at"),
        "count": len(articles),
        "articles": articles,
        "error": res.get("error"),
    }


def get_tech_stocks() -> dict[str, Any]:
    """Mengambil harga saham perusahaan teknologi global terkini (NVDA, AAPL, MSFT, GOOGL, META, AMZN, TSLA, AMD) dari Yahoo Finance beserta perubahan persentase harian."""
    res = fetch_tech_stocks(force_refresh=False)
    items = [
        {
            "symbol": s.get("symbol"),
            "name": s.get("name"),
            "price_usd": s.get("price"),
            "change_usd": s.get("change"),
            "change_percent": s.get("change_percent"),
            "is_up": s.get("is_up"),
            "day_low": s.get("day_low"),
            "day_high": s.get("day_high"),
        }
        for s in (res.get("items") or [])
    ]
    return {
        "available": bool(res.get("available")),
        "updated_at": res.get("updated_at"),
        "count": len(items),
        "items": items,
        "error": res.get("error"),
    }


def get_now_playing() -> dict[str, Any]:
    """Memeriksa lagu yang sedang diputar di Windows saat ini (Spotify, Chrome/YouTube Music, Edge, VLC, dll.): judul lagu, artis, album, status putar, dan durasi."""
    data = _get_system_now_playing()
    return {
        "available": bool(data.get("available")),
        "has_track": bool(data.get("has_track")),
        "app_name": data.get("app_name"),
        "status": data.get("status"),
        "title": data.get("title"),
        "artist": data.get("artist"),
        "album": data.get("album"),
        "position_sec": data.get("position_sec"),
        "duration_sec": data.get("duration_sec"),
    }


def control_music(action: str) -> dict[str, Any]:
    """Mengontrol pemutar musik aktif di Windows (play_pause, play, pause, next, previous).

    Args:
        action: Aksi kontrol media: 'play_pause', 'play', 'pause', 'next', atau 'previous'.
    """
    res = _control_system_media(action)
    np = res.get("now_playing") or {}
    return {
        "ok": bool(res.get("ok")),
        "error": res.get("error"),
        "status": np.get("status"),
        "title": np.get("title"),
        "artist": np.get("artist"),
        "app_name": np.get("app_name"),
    }


def get_song_lyrics(title: str = "", artist: str = "") -> dict[str, Any]:
    """Mengambil lirik lagu berdasarkan judul & artis, atau otomatis dari lagu yang sedang diputar di Windows jika judul dikosongkan.

    Args:
        title: Judul lagu opsional. Kosongkan untuk mengambil lirik lagu yang sedang diputar.
        artist: Nama artis opsional.
    """
    t = (title or "").strip()
    a = (artist or "").strip()
    dur: float | None = None
    is_manual = bool(t)
    if not t:
        np = _get_system_now_playing()
        if not np.get("has_track"):
            return {"available": False, "error": "Tidak ada lagu yang sedang diputar saat ini."}
        t = str(np.get("title") or "").strip()
        a = a or str(np.get("artist") or "").strip()
        dur = float(np.get("duration_sec") or 0) or None
    if not t:
        return {"available": False, "error": "Tidak ada judul lagu atau lagu yang sedang diputar."}
    res = _fetch_lyrics(t, a, duration_sec=dur, manual=is_manual)
    plain = res.get("plain_lines") or []
    return {
        "available": bool(res.get("available")),
        "synced": bool(res.get("synced")),
        "track_name": res.get("track_name"),
        "artist_name": res.get("artist_name"),
        "album_name": res.get("album_name"),
        "lyrics_excerpt": "\n".join(plain[:40]),
        "total_lines": len(plain),
        "error": res.get("error"),
    }


def search_clipboard(query: str = "", limit: int = 8) -> dict[str, Any]:
    """Membaca atau mencari riwayat clipboard lokal pengguna yang tersimpan di Rainy (tidak termasuk password/rahasia).

    Args:
        query: Kata kunci opsional untuk menyaring riwayat clipboard.
        limit: Jumlah maksimum item yang dikembalikan (1 sampai 20, default 8).
    """
    safe_limit = max(1, min(20, int(limit or 8)))
    res = _list_clipboard_items(query=query, limit=safe_limit)
    return {
        "enabled": bool(res.get("enabled")),
        "count": len(res.get("items") or []),
        "items": [
            {
                "id": it["id"],
                "type": it["content_type"],
                "content": it["content"][:400],
                "is_pinned": it["is_pinned"],
                "source_app": it["source_app"],
            }
            for it in (res.get("items") or [])
        ],
    }


def list_notes(query: str = "") -> dict[str, Any]:
    """Membaca daftar catatan kilat (Quick Scratchpad) milik pengguna dari SQLite lokal.

    Args:
        query: Kata kunci opsional untuk mencari judul atau isi catatan.
    """
    res = _list_notes(query=query)
    return {
        "count": res.get("count", 0),
        "notes": [
            {
                "id": n["id"],
                "title": n["title"],
                "content": n["content"][:500],
                "is_pinned": n["is_pinned"],
                "updated_at": n["updated_at"],
            }
            for n in (res.get("items") or [])[:12]
        ],
    }


def save_note(title: str, content: str) -> dict[str, Any]:
    """Menyimpan catatan kilat baru ke Quick Scratchpad lokal pengguna.

    Args:
        title: Judul singkat catatan.
        content: Isi catatan (bisa berupa teks biasa atau daftar bullet).
    """
    created = _create_note(title=title, content=content)
    return {"ok": True, "created": created}


def launch_app(name: str) -> dict[str, Any]:
    """Membuka aplikasi Windows atau folder standar (Downloads, Desktop, Documents) yang terindeks aman dari Start Menu.

    Args:
        name: Nama aplikasi atau folder yang ingin dibuka (contoh: 'Spotify', 'Notepad', 'Calculator', 'Downloads').
    """
    return _launch_app_by_name(name)


def convert_or_calculate(expression: str) -> dict[str, Any]:
    """Menghitung ekspresi matematika secara akurat atau mengonversi mata uang (USD/IDR/JPY/EUR), satuan (GB/MB, km/miles, C/F, kg/lbs), dan zona waktu (WIB/JST/UTC).

    Args:
        expression: Ekspresi hitung atau konversi (contoh: '150 usd to idr', '450000 + 11%', '32 gb to mb', '14:00 wib to jst').
    """
    res = _evaluate_instant(expression)
    if res is None:
        return {"ok": False, "error": "Ekspresi tidak dikenali sebagai hitungan atau konversi."}
    return {"ok": True, **res}


def get_daily_briefing(city: str = "") -> dict[str, Any]:
    """Mengambil ringkasan harian terpadu (cuaca + saran payung, sholat berikutnya, tugas prioritas aktif, dan 3 berita teknologi Indonesia teratas) dalam satu panggilan tool.

    Args:
        city: Nama kota opsional. Kosongkan untuk memakai kota default pengguna.
    """
    target = (city or "").strip() or None
    return _build_daily_briefing(city=target)


TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "get_current_datetime": {
        "fn": get_current_datetime,
        "label": "Waktu",
        "category": "info",
        "running_label": "Memeriksa waktu lokal...",
        "mutates_todos": False,
    },
    "get_system_health": {
        "fn": get_system_health,
        "label": "Sistem",
        "category": "sistem",
        "running_label": "Memeriksa CPU, RAM, GPU, dan baterai...",
        "mutates_todos": False,
    },
    "get_network_status": {
        "fn": get_network_status,
        "label": "Jaringan",
        "category": "sistem",
        "running_label": "Memeriksa status jaringan...",
        "mutates_todos": False,
    },
    "run_speedtest": {
        "fn": run_speedtest,
        "label": "Speedtest",
        "category": "sistem",
        "running_label": "Menjalankan Cloudflare Speedtest...",
        "mutates_todos": False,
    },
    "get_weather": {
        "fn": get_weather,
        "label": "Cuaca",
        "category": "info",
        "running_label": "Mengambil data cuaca...",
        "mutates_todos": False,
    },
    "get_prayer_times": {
        "fn": get_prayer_times,
        "label": "Jadwal Sholat",
        "category": "info",
        "running_label": "Mengambil jadwal sholat Kemenag RI...",
        "mutates_todos": False,
    },
    "list_todos": {
        "fn": list_todos,
        "label": "Daftar Tugas",
        "category": "tugas",
        "running_label": "Membaca daftar tugas...",
        "mutates_todos": False,
    },
    "add_todo": {
        "fn": add_todo,
        "label": "Tambah Tugas",
        "category": "tugas",
        "running_label": "Menyimpan tugas baru...",
        "mutates_todos": True,
    },
    "complete_todo": {
        "fn": complete_todo,
        "label": "Selesai Tugas",
        "category": "tugas",
        "running_label": "Memperbarui status tugas...",
        "mutates_todos": True,
    },
    "delete_todo": {
        "fn": delete_todo,
        "label": "Hapus Tugas",
        "category": "tugas",
        "running_label": "Menghapus tugas...",
        "mutates_todos": True,
    },
    "get_tech_news": {
        "fn": get_tech_news,
        "label": "Berita & RSS",
        "category": "info",
        "running_label": "Mengambil berita teknologi & RSS...",
        "mutates_todos": False,
    },
    "get_tech_stocks": {
        "fn": get_tech_stocks,
        "label": "Watchlist Saham",
        "category": "info",
        "running_label": "Mengambil harga watchlist saham/crypto...",
        "mutates_todos": False,
    },
    "get_now_playing": {
        "fn": get_now_playing,
        "label": "Sedang Diputar",
        "category": "musik",
        "running_label": "Memeriksa lagu yang sedang diputar...",
        "mutates_todos": False,
    },
    "control_music": {
        "fn": control_music,
        "label": "Kontrol Musik",
        "category": "musik",
        "running_label": "Mengirim perintah pemutar musik...",
        "mutates_todos": False,
    },
    "get_song_lyrics": {
        "fn": get_song_lyrics,
        "label": "Lirik Lagu",
        "category": "musik",
        "running_label": "Mencari lirik lagu...",
        "mutates_todos": False,
    },
    "search_clipboard": {
        "fn": search_clipboard,
        "label": "Clipboard",
        "category": "musik",
        "running_label": "Memeriksa riwayat clipboard...",
        "mutates_todos": False,
    },
    "list_notes": {
        "fn": list_notes,
        "label": "Catatan",
        "category": "tugas",
        "running_label": "Membaca catatan kilat...",
        "mutates_todos": False,
    },
    "save_note": {
        "fn": save_note,
        "label": "Simpan Catatan",
        "category": "tugas",
        "running_label": "Menyimpan catatan kilat...",
        "mutates_todos": False,
    },
    "launch_app": {
        "fn": launch_app,
        "label": "Buka Aplikasi",
        "category": "utilitas",
        "running_label": "Membuka aplikasi Windows...",
        "mutates_todos": False,
    },
    "convert_or_calculate": {
        "fn": convert_or_calculate,
        "label": "Hitung & Konversi",
        "category": "utilitas",
        "running_label": "Menghitung ekspresi...",
        "mutates_todos": False,
    },
    "get_daily_briefing": {
        "fn": get_daily_briefing,
        "label": "Ringkasan Harian",
        "category": "info",
        "running_label": "Menyusun ringkasan hari ini...",
        "mutates_todos": False,
    },
}

TOOL_FUNCTIONS: list[Callable[..., Any]] = [spec["fn"] for spec in TOOL_REGISTRY.values()]

_PY_TYPE_TO_JSON = {
    "str": "string",
    "int": "integer",
    "float": "number",
    "bool": "boolean",
}


def get_tool_catalog(disabled_tools: list[str] | set[str] | None = None) -> list[dict[str, Any]]:
    """Return UI-friendly metadata for all local agent tools."""
    disabled = {str(x).strip() for x in (disabled_tools or []) if str(x).strip()}
    out: list[dict[str, Any]] = []
    for name, spec in TOOL_REGISTRY.items():
        doc = (inspect.getdoc(spec["fn"]) or "").splitlines()
        desc = doc[0].strip() if doc else spec["label"]
        out.append(
            {
                "name": name,
                "label": spec["label"],
                "category": spec.get("category", "utilitas"),
                "description": desc,
                "enabled": name not in disabled,
            }
        )
    return out


def get_enabled_tool_functions(disabled_tools: list[str] | set[str] | None = None) -> list[Callable[..., Any]]:
    disabled = {str(x).strip() for x in (disabled_tools or []) if str(x).strip()}
    return [spec["fn"] for name, spec in TOOL_REGISTRY.items() if name not in disabled]


def get_openai_tool_schemas(disabled_tools: list[str] | set[str] | None = None) -> list[dict[str, Any]]:
    """Generate OpenAI / Ollama compatible tool schemas from enabled TOOL_REGISTRY callables."""
    disabled = {str(x).strip() for x in (disabled_tools or []) if str(x).strip()}
    schemas: list[dict[str, Any]] = []
    for name, spec in TOOL_REGISTRY.items():
        if name in disabled:
            continue
        fn = spec["fn"]
        doc = (inspect.getdoc(fn) or "").splitlines()
        desc = doc[0].strip() if doc else spec["label"]
        sig = inspect.signature(fn)
        properties: dict[str, Any] = {}
        required: list[str] = []
        for pname, param in sig.parameters.items():
            ann = str(param.annotation) if param.annotation is not inspect._empty else "str"
            jtype = "string"
            for py_t, jt in _PY_TYPE_TO_JSON.items():
                if py_t in ann:
                    jtype = jt
                    break
            properties[pname] = {"type": jtype}
            if param.default is inspect._empty:
                required.append(pname)
        schemas.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": desc,
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": required,
                    },
                },
            }
        )
    return schemas


def execute_tool_call(
    name: str,
    args: dict[str, Any] | None = None,
    *,
    disabled_tools: list[str] | set[str] | None = None,
) -> tuple[dict[str, Any], bool, dict[str, Any]]:
    """Invoke a registered local tool safely (enforcing per-tool disable permissions).

    Returns (result_dict, ok, spec_meta).
    """
    spec = TOOL_REGISTRY.get(name)
    if spec is None:
        return (
            {"ok": False, "error": f"Tool '{name}' tidak dikenal."},
            False,
            {"label": name, "running_label": f"Menjalankan {name}...", "mutates_todos": False},
        )
    disabled = {str(x).strip() for x in (disabled_tools or []) if str(x).strip()}
    if name in disabled:
        return (
            {"ok": False, "error": f"Tool '{spec['label']}' dinonaktifkan oleh pengguna di Pengaturan."},
            False,
            spec,
        )
    try:
        clean_args = dict(args) if isinstance(args, dict) else {}
        result = spec["fn"](**clean_args)
        if not isinstance(result, dict):
            result = {"result": result}
        ok = result.get("ok", True) is not False
        return result, ok, spec
    except Exception as exc:
        return {"ok": False, "error": str(exc)}, False, spec
