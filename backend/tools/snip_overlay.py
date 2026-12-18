"""Standalone short-lived DPI-aware Windows screen region snipping overlay.

Launched strictly on-demand by `backend/tools/vision.py` as a subprocess so the main
Rainy desktop process pays ZERO idle RAM for Tkinter and avoids WinForms STA conflicts.
Outputs a single JSON line on stdout:
  {"ok": true, "cancelled": false, "b64": "...", "width": W, "height": H}
"""

from __future__ import annotations

import base64
import ctypes
import io
import json
import os
import sys

if os.name == "nt":
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def run_snip_overlay() -> dict:
    from PIL import Image, ImageEnhance, ImageGrab, ImageTk
    import tkinter as tk

    # Capture full virtual desktop (supports multi-monitor DPI)
    full_img = ImageGrab.grab(all_screens=True)
    # Get virtual screen origin so overlay aligns on multi-monitor setups
    vx, vy = 0, 0
    vw, vh = full_img.size
    if os.name == "nt":
        try:
            user32 = ctypes.windll.user32
            vx = int(user32.GetSystemMetrics(76))  # SM_XVIRTUALSCREEN
            vy = int(user32.GetSystemMetrics(77))  # SM_YVIRTUALSCREEN
            vw = int(user32.GetSystemMetrics(78)) or vw
            vh = int(user32.GetSystemMetrics(79)) or vh
        except Exception:
            pass

    dimmed = ImageEnhance.Brightness(full_img).enhance(0.52)

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.geometry(f"{vw}x{vh}+{vx}+{vy}")
    root.configure(cursor="crosshair", bg="black")
    root.focus_force()

    canvas = tk.Canvas(root, width=vw, height=vh, highlightthickness=0, bd=0)
    canvas.pack(fill="both", expand=True)

    bg_photo = ImageTk.PhotoImage(dimmed)
    canvas.create_image(0, 0, anchor="nw", image=bg_photo)

    # Top guidance banner
    banner_x = vw // 2
    canvas.create_rectangle(
        banner_x - 190, 22, banner_x + 190, 56,
        fill="#0F172A", outline="#0369A1", width=1,
    )
    canvas.create_text(
        banner_x, 39,
        text="Seret area layar untuk Rainy Vision  |  Esc untuk batal",
        fill="#FFFFFF",
        font=("Segoe UI", 10, "bold"),
    )

    state: dict = {
        "x0": 0,
        "y0": 0,
        "rect": None,
        "crop_id": None,
        "crop_photo": None,
        "badge_bg": None,
        "badge_txt": None,
        "bbox": None,
        "cancelled": True,
    }

    def on_cancel(_event=None):
        state["cancelled"] = True
        root.quit()

    def on_down(event):
        state["x0"] = int(event.x)
        state["y0"] = int(event.y)
        if state["rect"]:
            canvas.delete(state["rect"])
        state["rect"] = canvas.create_rectangle(
            event.x, event.y, event.x, event.y,
            outline="#38BDF8", width=2,
        )

    def on_drag(event):
        if state["rect"] is None:
            return
        x1, y1 = max(0, min(vw, int(event.x))), max(0, min(vh, int(event.y)))
        left, right = min(state["x0"], x1), max(state["x0"], x1)
        top, bottom = min(state["y0"], y1), max(state["y0"], y1)
        w, h = right - left, bottom - top
        canvas.coords(state["rect"], left, top, right, bottom)
        if state["badge_bg"]:
            canvas.delete(state["badge_bg"])
        if state["badge_txt"]:
            canvas.delete(state["badge_txt"])
        if w >= 8 and h >= 8:
            by = top - 24 if top > 30 else bottom + 8
            state["badge_bg"] = canvas.create_rectangle(
                left, by, left + 92, by + 20, fill="#0369A1", outline="",
            )
            state["badge_txt"] = canvas.create_text(
                left + 46, by + 10,
                text=f"{w} x {h} px",
                fill="#FFFFFF",
                font=("Consolas", 9, "bold"),
            )

    def on_up(event):
        x1, y1 = max(0, min(vw, int(event.x))), max(0, min(vh, int(event.y)))
        left, right = min(state["x0"], x1), max(state["x0"], x1)
        top, bottom = min(state["y0"], y1), max(state["y0"], y1)
        if (right - left) >= 14 and (bottom - top) >= 14:
            state["bbox"] = (left, top, right, bottom)
            state["cancelled"] = False
        root.quit()

    root.bind("<Escape>", on_cancel)
    root.bind("<Button-3>", on_cancel)
    canvas.bind("<ButtonPress-1>", on_down)
    canvas.bind("<B1-Motion>", on_drag)
    canvas.bind("<ButtonRelease-1>", on_up)

    root.mainloop()
    try:
        root.destroy()
    except Exception:
        pass

    if state["cancelled"] or not state["bbox"]:
        return {"ok": True, "cancelled": True}

    cropped = full_img.crop(state["bbox"]).convert("RGB")
    max_side = 1280
    if max(cropped.size) > max_side:
        cropped.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    cropped.save(buf, format="JPEG", quality=84, optimize=True)
    raw_bytes = buf.getvalue()
    return {
        "ok": True,
        "cancelled": False,
        "width": cropped.size[0],
        "height": cropped.size[1],
        "b64": base64.b64encode(raw_bytes).decode("ascii"),
    }


if __name__ == "__main__":
    try:
        out = run_snip_overlay()
    except Exception as exc:
        out = {"ok": False, "cancelled": False, "error": str(exc)}
    sys.stdout.write(json.dumps(out))
    sys.stdout.flush()
