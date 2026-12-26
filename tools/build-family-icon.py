#!/usr/bin/env python3
"""Draw the family page's home screen icons from the site's own mark, on the brand's cream.

Reads assets/favicon.png (the mark on white) and --nl-cream in assets/styles.css. Writes
family/icon-192.png and family/icon-512.png, and sets the same cream in family/app.webmanifest.
Run it by hand after the mark or the cream changes; it needs Pillow, so CI does not run it.
"""
import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "family" / "app.webmanifest"
WIDE = 0.6  # of the icon: phones cut icons to a circle, so the mark stays well inside


def main():
    cream = re.search(r"--nl-cream:\s*(#[0-9A-Fa-f]{6})", (ROOT / "assets" / "styles.css").read_text(encoding="utf-8")).group(1)
    art = Image.open(ROOT / "assets" / "favicon.png").convert("RGBA")
    page = Image.new("RGBA", art.size, "white")
    page.alpha_composite(art)
    grey = page.convert("L")
    # How much of the mark is in each pixel: 0 on the white, 255 in the middle of a letter.
    color = max((x for x in page.convert("RGB").getcolors(1 << 24) if sum(x[1]) < 400), key=lambda x: x[0])[1]
    full = Image.new("RGB", (1, 1), color).convert("L").getpixel((0, 0)) + 8
    ink = grey.point(lambda v: max(0, min(255, round((245 - v) * 255 / (245 - full)))))
    ink = ink.crop(ink.point(lambda v: 255 if v > 100 else 0).getbbox())
    for size in (192, 512):
        width = round(size * WIDE)
        mark = ink.resize((width, round(width * ink.height / ink.width)), Image.LANCZOS)
        icon = Image.new("RGB", (size, size), cream)
        icon.paste(color, ((size - mark.width) // 2, (size - mark.height) // 2), mark)
        icon.save(ROOT / "family" / f"icon-{size}.png")
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["background_color"] = data["theme_color"] = cream
    MANIFEST.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"build-family-icon: 2 icons, mark {color}, on {cream}")


if __name__ == "__main__":
    main()
