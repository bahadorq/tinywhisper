"""Generate multi-resolution TinyWhisper Windows icon (.ico) using Pillow."""

from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image, ImageDraw


def render_icon(size: int = 256) -> Image.Image:
    """Render the TinyWhisper dark rounded badge with emerald waveform bars."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 64.0

    # Subtle outer border + dark rounded square background
    d.rounded_rectangle(
        (int(round(3 * s)), int(round(3 * s)), int(round(61 * s)), int(round(61 * s))),
        radius=int(round(16 * s)),
        fill=(20, 26, 35, 255),
        outline=(51, 65, 85, 255),
        width=max(1, int(round(1.5 * s))),
    )

    # Crisp emerald waveform bars
    bar_color = (52, 211, 153, 255)
    bars = (
        (15, 25, 20, 39),
        (23, 17, 28, 47),
        (31, 12, 36, 52),
        (39, 19, 44, 45),
        (47, 26, 52, 38),
    )
    radius = max(1, int(round(2.5 * s)))
    for x1, y1, x2, y2 in bars:
        d.rounded_rectangle(
            (int(round(x1 * s)), int(round(y1 * s)), int(round(x2 * s)), int(round(y2 * s))),
            radius=radius,
            fill=bar_color,
        )
    return img


def main() -> int:
    out_path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parent / "assets" / "tinywhisper.ico"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    master = render_icon(256)
    master.save(
        out_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
