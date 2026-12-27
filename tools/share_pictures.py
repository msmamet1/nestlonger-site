"""Which picture stands for which page when its link is sent, and the words drawn on it.

Used by tools/build-share-pictures.py (draws them), tools/build-share-tags.py (names them in each
page's head) and tools/site-lint.py.
"""
import html
import importlib
import re

import topics

SITE = "https://www.nestlonger.com/"
FOLDER = topics.ROOT / "assets" / "share"
SIZE = (1200, 630)
PLAIN = "nestlonger"  # the picture for a page that has none of its own yet
# Pages with a photo of their own: the page, the photo, and where to center the crop, from 0 (top) to 1.
PHOTOS = {
    "": ("hero-home-wide-1200.webp", 0),
    "grab-bars.html": ("grab-bars-shower-1440.webp", 0.5),
    "bathroom-safety.html": ("grab-bars-shower-1440.webp", 0.5),
    "adus.html": ("adu.webp", 0.5),
}
# The forms and the page for a wrong address: nobody sends these on.
NONE = {"get-matched.html", "partner-apply.html", "thanks.html", "404.html"}
STAGED = '<meta name="nl-release" content="staged"'
H1 = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.S)
TITLE = re.compile(r"<title>(.*?)</title>", re.S)
NAMED_AFTER = re.compile(r"\s*[,:|\u2014-]\s*NestLonger$")
steps_of = importlib.import_module("build-trail").steps_of


def pages():
    """[(address, file)] for every page that names a picture."""
    found = []
    for path in sorted(topics.ROOT.rglob("*.html")):
        if set(path.relative_to(topics.ROOT).parts[:-1]) & topics.SKIP_DIRS:
            continue
        page = topics.address_of(path)
        if page not in NONE:
            found.append((page, path))
    return found


def name_of(page):
    """guides/bedside-commode/ is guides-bedside-commode, and the homepage is home."""
    return re.sub(r"\.html$", "", page.strip("/")).replace("/", "-") or "home"


def own_picture(page, raw):
    """True for a page that gets a picture of its own: not one kept from search for good, like the family page."""
    return STAGED in raw or not topics.NOINDEX.search(raw)


def words_of(raw):
    """The page's <h1>, or its <title> without the site's name."""
    found = H1.search(raw)
    text = found.group(1) if found else NAMED_AFTER.sub("", TITLE.search(raw).group(1))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " " if "<br" in text else "", text))).strip()


def label_of(page):
    """The page's topic and shelf, as in the trail above its title: "Money / Bills and the house"."""
    steps = steps_of(page)
    if steps:
        return " / ".join(words for words, _ in steps)
    topic, shelf, entry, _ = topics.place_of(page)
    return topic["label"] if isinstance(topic, dict) and entry else ""


def out_of_date(page, raw):
    """Why a page's picture should be drawn again, or "". A picture carries the words it was drawn from."""
    if not own_picture(page, raw) or page in NONE:
        return ""
    path = FOLDER / f"{name_of(page)}.jpg"
    if not path.exists():
        return "has no picture of its own yet, only the plain one"
    if page not in PHOTOS and f"|{label_of(page)}|{words_of(raw)}".encode() not in path.read_bytes()[:2000]:
        return "has a picture with an older title or shelf on it"
    return ""
