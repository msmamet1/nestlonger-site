#!/usr/bin/env python3
"""Draw the family page's home screen icons: the site's symbol on deep green, edge to edge.

Reads assets/favicon.png (the symbol on a green tile) and --nl-sage, the deep green, in
assets/styles.css. Writes family/icon-192.png and family/icon-512.png, and sets the same
green in family/app.webmanifest. Run it by hand after the symbol or the green changes; it
needs Pillow, so CI does not run it.
"""
import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "family" / "app.webmanifest"
WIDE = 0.8  # of the icon: phones cut icons to a circle, so the symbol stays well inside


def main():
    green = re.search(r"--nl-sage:\s*(#[0-9A-Fa-f]{6})", (ROOT / "assets" / "styles.css").read_text(encoding="utf-8")).group(1)
    art = Image.open(ROOT / "assets" / "favicon.png").convert("RGBA")
    for size in (192, 512):
        width = round(size * WIDE)
        tile = art.resize((width, width), Image.LANCZOS)
        icon = Image.new("RGBA", (size, size), green)
        icon.alpha_composite(tile, ((size - width) // 2, (size - width) // 2))
        icon.convert("RGB").save(ROOT / "family" / f"icon-{size}.png")
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["background_color"] = data["theme_color"] = green
    MANIFEST.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"build-family-icon: 2 icons on {green}")


if __name__ == "__main__":
    main()
