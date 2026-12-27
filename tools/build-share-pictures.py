#!/usr/bin/env python3
"""Draw the picture a link shows when it is sent in a message: assets/share/<page>.jpg, 1200 by 630.

Deep green, the page's topic and shelf in yellow, its <h1> in white, and the symbol with the name at
the foot. The colors are read from assets/styles.css and the letters from assets/fonts/. The four
pages in PHOTOS (tools/share_pictures.py) keep their photo, cropped to the same size, and
nestlonger.jpg stands in for a page that has no picture yet.

Run it by hand after adding a page, changing an <h1> or moving a page to another shelf, then run
tools/build-sitemap.py, which names the pictures in the pages. It needs Pillow, so CI does not run it.
Each picture carries the words it was drawn from, so only the ones that changed are drawn again.
Change DESIGN when the drawing itself changes.
"""
import io
import re
import sys

import share_pictures as share

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("build-share-pictures: this needs Pillow (pip install pillow). Nothing was drawn.")

DESIGN = "1"
ASSETS = share.topics.ROOT / "assets"
MOST_BYTES = 80_000
MARGIN = 80
WIDTH = share.SIZE[0] - 2 * MARGIN
SIZES = range(100, 47, -2)  # of the title: the largest that fits, never under 48
MOST_LINES = 4
TITLE_TOP, TITLE_BOTTOM = 158, 512
LEADING = 1.12


def color(name):
    css = (ASSETS / "styles.css").read_text(encoding="utf-8")
    return re.search(rf"{name}:\s*(#[0-9A-Fa-f]{{6}})", css).group(1)


def serif(size):
    font = ImageFont.truetype(str(ASSETS / "fonts" / "literata-latin.woff2"), size)
    font.set_variation_by_axes([min(72, size)])
    return font


def sans(size):
    font = ImageFont.truetype(str(ASSETS / "fonts" / "dm-sans-latin.woff2"), size)
    font.set_variation_by_axes([min(40, size), 500])
    return font


def wrap(words, font, width):
    lines = [[]]
    for word in words.split():
        if lines[-1] and font.getlength(" ".join(lines[-1] + [word])) > width:
            lines.append([])
        lines[-1].append(word)
    return [" ".join(line) for line in lines]


def fit(words):
    """The title in the largest letters that fit, its lines about even."""
    for size in SIZES:
        font = serif(size)
        lines = wrap(words, font, WIDTH)
        if (len(lines) <= MOST_LINES and len(lines) * size * LEADING <= TITLE_BOTTOM - TITLE_TOP
                and max(font.getlength(line) for line in lines) <= WIDTH):
            narrow = WIDTH
            while narrow > 400 and len(wrap(words, font, narrow - 20)) == len(lines):
                narrow -= 20
            even = wrap(words, font, narrow)
            return font, even if max(font.getlength(line) for line in even) <= WIDTH else lines
    raise SystemExit(f"build-share-pictures: too long for four lines at 48 px: {words}")


def symbol(draw, x, y, height):
    """The symbol of assets/wordmark-light.svg, two shapes in a 72 by 50 box."""
    k = height / 44
    at = lambda points: [(x + (px - 3) * k, y + (py - 3) * k) for px, py in points]
    draw.polygon(at([(3, 47), (3, 21.5), (20.5, 3), (38, 16.7), (38, 47)]), fill="#FFFFFF")
    draw.polygon(at([(43, 20.6), (69, 41), (69, 47), (43, 47)]), fill=color("--nl-porch"))


def draw_card(label, words):
    card = Image.new("RGB", share.SIZE, color("--nl-sage"))
    draw = ImageDraw.Draw(card)
    if label:
        size = 44
        while sans(size).getlength(label) > WIDTH:
            size -= 2
        draw.text((MARGIN, 112), label, font=sans(size), fill=color("--nl-porch"), anchor="ls")
    font, lines = fit(words)
    step = font.size * LEADING
    top = TITLE_TOP + (TITLE_BOTTOM - TITLE_TOP - len(lines) * step) * 0.3
    for i, line in enumerate(lines):
        draw.text((MARGIN, top + i * step + font.size * 0.86), line, font=font, fill="#FFFFFF", anchor="ls")
    # Drawn four times as large and made smaller, so its slopes are smooth.
    mark = Image.new("RGB", (76 * 4, 52 * 4), color("--nl-sage"))
    symbol(ImageDraw.Draw(mark), 0, 0, 50 * 4)
    card.paste(mark.resize((76, 52), Image.LANCZOS), (MARGIN, 530))
    draw.text((MARGIN + 92, 578), "NestLonger", font=serif(46), fill="#FFFFFF", anchor="ls")
    return card


def crop(photo, down):
    image = Image.open(ASSETS / "images" / photo).convert("RGB")
    width, height = share.SIZE
    scale = max(width / image.width, height / image.height)
    image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    left, top = (image.width - width) // 2, round((image.height - height) * down)
    return image.crop((left, top, left + width, top + height))


def save(picture, path, made_from):
    for quality in (80, 74, 68, 62, 56, 50, 44, 38):
        data = io.BytesIO()
        picture.save(data, "JPEG", quality=quality, optimize=True, progressive=True, comment=made_from.encode())
        if data.tell() <= MOST_BYTES:
            path.write_bytes(data.getvalue())
            return
    raise SystemExit(f"build-share-pictures: {path.name} stays over {MOST_BYTES} bytes")


def made_from(path):
    if not path.exists():
        return ""
    with Image.open(path) as image:
        return image.info.get("comment", b"").decode("utf-8", "replace")


def main():
    share.FOLDER.mkdir(exist_ok=True)
    colors = color("--nl-sage") + color("--nl-porch")
    wanted = {share.PLAIN: (f"{DESIGN}|{colors}||Stay home, safely.", lambda: draw_card("", "Stay home, safely."))}
    for page, path in share.pages():
        raw = path.read_text(encoding="utf-8")
        if page in share.PHOTOS:
            photo, down = share.PHOTOS[page]
            wanted[share.name_of(page)] = (f"{DESIGN}|{photo}|{down}", lambda p=photo, d=down: crop(p, d))
        elif share.own_picture(page, raw):
            label, words = share.label_of(page), share.words_of(raw)
            wanted[share.name_of(page)] = (f"{DESIGN}|{colors}|{label}|{words}", lambda a=label, b=words: draw_card(a, b))
    drawn = []
    for name, (source, draw) in wanted.items():
        path = share.FOLDER / f"{name}.jpg"
        if made_from(path) != source:
            save(draw(), path, source)
            drawn.append(name)
    old = [p for p in share.FOLDER.glob("*.jpg") if p.stem not in wanted]
    for path in old:
        path.unlink()
    total = sum(p.stat().st_size for p in share.FOLDER.glob("*.jpg"))
    print(f"build-share-pictures: {len(drawn)} drawn, {len(old)} removed, {len(wanted)} in all, {total / 1e6:.1f} MB")
    for name in drawn[:10]:
        print(f"  {name}.jpg")
    print("Now run python3 tools/build-sitemap.py, which names them in the pages.")


if __name__ == "__main__":
    main()
