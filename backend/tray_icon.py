"""Programmatic painterly Rainy cloud icon generator for Windows System Tray."""

from __future__ import annotations

from PIL import Image, ImageChops, ImageDraw, ImageFilter


def _lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c0[0] + (c1[0] - c0[0]) * t)),
        int(round(c0[1] + (c1[1] - c0[1]) * t)),
        int(round(c0[2] + (c1[2] - c0[2]) * t)),
    )


def _sample_stops(stops: list[tuple[float, tuple[int, int, int]]], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if t <= p1:
            local = (t - p0) / max(1e-6, p1 - p0)
            return _lerp_rgb(c0, c1, local)
    return stops[-1][1]


def _soft_tint_layer(
    size: tuple[int, int],
    color_rgb: tuple[int, int, int],
    draw_fn,
    blur_radius: float,
) -> Image.Image:
    """Create a pure-color Gaussian-blurred alpha layer without dark RGB fringe."""
    alpha = Image.new("L", size, 0)
    draw_fn(ImageDraw.Draw(alpha))
    if blur_radius > 0:
        alpha = alpha.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    layer = Image.new("RGBA", size, (*color_rgb, 255))
    layer.putalpha(alpha)
    return layer


def create_rainy_tray_icon(size: int = 64) -> Image.Image:
    """Draw a painterly, eyeless blush-only Rainy cloud icon using Pillow."""
    scale = 4
    w = size * scale
    h = size * scale
    u = w / 64.0  # normalized unit so geometry scales cleanly to any output size

    def make_cloud_mask(pad: float = 0.0) -> Image.Image:
        mask = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(mask)
        puffs = [
            (7.5, 27.0, 30.5, 49.5),   # left puff
            (17.0, 12.5, 45.5, 41.0),  # lofty central crown
            (33.5, 22.5, 56.5, 48.0),  # buoyant right puff
        ]
        for x0, y0, x1, y1 in puffs:
            d.ellipse(
                ((x0 - pad) * u, (y0 - pad) * u, (x1 + pad) * u, (y1 + pad) * u),
                fill=255,
            )
        d.rounded_rectangle(
            ((14.0 - pad) * u, (32.0 - pad) * u, (50.0 + pad) * u, (50.5 + pad) * u),
            radius=int((9.2 + pad) * u),
            fill=255,
        )
        return mask

    outer_mask = make_cloud_mask(pad=1.8)
    inner_mask = make_cloud_mask(pad=0.0)

    rim_stops = [
        (0.0, (186, 226, 252)),
        (0.5, (110, 196, 248)),
        (1.0, (56, 126, 196)),
    ]
    body_stops = [
        (0.0, (255, 253, 248)),
        (0.28, (242, 249, 255)),
        (0.58, (198, 230, 253)),
        (0.84, (127, 195, 247)),
        (1.0, (91, 155, 228)),
    ]

    rim_grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    body_grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rim_px = rim_grad.load()
    body_px = body_grad.load()

    y_min, y_max = int(11 * u), int(53 * u)
    x_min, x_max = int(6 * u), int(58 * u)
    for y in range(h):
        ty = (y - y_min) / max(1, y_max - y_min)
        for x in range(w):
            tx = (x - x_min) / max(1, x_max - x_min)
            t = 0.72 * ty + 0.28 * tx
            r0, g0, b0 = _sample_stops(rim_stops, t)
            rim_px[x, y] = (r0, g0, b0, 225)
            r1, g1, b1 = _sample_stops(body_stops, t)
            body_px[x, y] = (r1, g1, b1, 255)

    # 1. Soft rim contour
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rim_grad.putalpha(ImageChops.multiply(rim_grad.split()[3], outer_mask))
    canvas = Image.alpha_composite(canvas, rim_grad)

    # 2. Painterly body + pure-color blurred lighting passes (zero dark halo!)
    body_layer = body_grad.copy()

    sun = _soft_tint_layer(
        (w, h),
        (255, 254, 249),
        lambda d: (
            d.ellipse((19 * u, 14 * u, 41 * u, 34 * u), fill=220),
            d.ellipse((10 * u, 29 * u, 26 * u, 43 * u), fill=175),
        ),
        blur_radius=4.2 * u,
    )
    body_layer = Image.alpha_composite(body_layer, sun)

    belly = _soft_tint_layer(
        (w, h),
        (86, 146, 219),
        lambda d: d.ellipse((12 * u, 39 * u, 52 * u, 56 * u), fill=150),
        blur_radius=3.8 * u,
    )
    body_layer = Image.alpha_composite(body_layer, belly)

    # Soft peach-rose airbrushed blush cheeks (no eyes, no mouth)
    blush_outer = _soft_tint_layer(
        (w, h),
        (255, 158, 178),
        lambda d: (
            d.ellipse((13.5 * u, 32.5 * u, 27.5 * u, 42.5 * u), fill=170),
            d.ellipse((36.5 * u, 32.5 * u, 50.5 * u, 42.5 * u), fill=170),
        ),
        blur_radius=2.8 * u,
    )
    blush_core = _soft_tint_layer(
        (w, h),
        (255, 123, 152),
        lambda d: (
            d.ellipse((16.5 * u, 34.8 * u, 24.5 * u, 40.4 * u), fill=225),
            d.ellipse((39.5 * u, 34.8 * u, 47.5 * u, 40.4 * u), fill=225),
        ),
        blur_radius=1.5 * u,
    )
    body_layer = Image.alpha_composite(body_layer, blush_outer)
    body_layer = Image.alpha_composite(body_layer, blush_core)

    body_layer.putalpha(ImageChops.multiply(body_layer.split()[3], inner_mask))
    canvas = Image.alpha_composite(canvas, body_layer)

    return canvas.resize((size, size), Image.Resampling.LANCZOS)
