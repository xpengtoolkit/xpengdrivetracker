"""Draw the integration's brand icons.

Run from the repository root:

    python3 scripts/make_icon.py

The picture is a drive, not a car marque: a dashed route climbing to a pin, on
the card's own dark slate. It is drawn twice so Home Assistant's 1x and 2x
brand images never need scaling.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "custom_components/xpeng_drive_tracker/brand"
BACKGROUND = "#0f172a"
ROUTE = "#7dd3fc"
ACCENT = "#f97316"


def _rounded(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), BACKGROUND)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1), radius=int(size * 0.22), fill=255
    )
    image.putalpha(mask)
    return image


def _bezier(points: list[tuple[float, float]], steps: int) -> list[tuple[float, float]]:
    """Sample a cubic Bezier, enough points to draw it smoothly."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = points
    path = []
    for step in range(steps + 1):
        t = step / steps
        u = 1 - t
        path.append(
            (
                u**3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t**3 * x3,
                u**3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t**3 * y3,
            )
        )
    return path


def draw(size: int) -> Image.Image:
    image = _rounded(size)
    draw = ImageDraw.Draw(image)
    unit = size / 100

    # The road: from the bottom left to the pin at the top right.
    road = _bezier(
        [(18 * unit, 82 * unit), (34 * unit, 74 * unit), (44 * unit, 46 * unit), (64 * unit, 40 * unit)],
        60,
    )
    width = max(2, round(5 * unit))
    dash = max(2, round(6 * unit))
    for index in range(0, len(road) - 1, 2):
        if (index // 2) % 2 == 0:
            draw.line([road[index], road[index + 1]], fill=ROUTE, width=width)

    # The pin: a teardrop over the end of the road.
    cx, cy = 64 * unit, 40 * unit
    radius = 11 * unit
    draw.ellipse(
        (cx - radius, cy - radius * 1.15, cx + radius, cy + radius * 0.85),
        fill=ACCENT,
    )
    draw.polygon(
        [
            (cx - radius * 0.62, cy + radius * 0.45),
            (cx + radius * 0.62, cy + radius * 0.45),
            (cx, cy + radius * 1.55),
        ],
        fill=ACCENT,
    )
    inner = radius * 0.38
    draw.ellipse((cx - inner, cy - inner - radius * 0.12, cx + inner, cy + inner - radius * 0.12), fill=BACKGROUND)

    # The car at the start of the road, facing the way it came.
    car = 7.5 * unit
    draw.rounded_rectangle(
        (18 * unit - car / 2, 82 * unit - car / 2, 18 * unit + car / 2, 82 * unit + car / 2),
        radius=car * 0.35,
        fill="#e2e8f0",
    )
    return image


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
        draw(size).save(OUT / name, optimize=True)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
