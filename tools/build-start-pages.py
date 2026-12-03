#!/usr/bin/env python3
"""Write start/pages.json: the pages the onboarding flow's answers may cite.

The Worker reads this file and hands the pages for a family's topic to the model,
which may only use facts that are on them, and must cite one page per step. Each
entry is the page's URL path, title, topics and plain text (nav, footer, scripts
and the newsletter block removed), capped so a request stays small.

Run by tools/build-sitemap.py on every push. To add a page, add it to PAGES.
"""
import html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "start" / "pages.json"
MAX_CHARS = 9000

# path on the site -> file in the repo, and the flow topics it serves
PAGES = [
    ("/grab-bars.html", "grab-bars.html", ["house", "fall"]),
    ("/bathroom-safety.html", "bathroom-safety.html", ["house", "fall"]),
    ("/stairlifts-ramps.html", "stairlifts-ramps.html", ["house", "fall"]),
    ("/aging-in-place-modifications/", "aging-in-place-modifications/index.html", ["house"]),
    ("/bathroom-check/", "bathroom-check/index.html", ["house", "fall"]),
    ("/ramp-calculator/", "ramp-calculator/index.html", ["house"]),
    ("/contractors/", "contractors/index.html", ["house"]),
    ("/adus.html", "adus.html", ["house"]),
    ("/adu-planner/", "adu-planner/index.html", ["house"]),
    ("/paying-for-it.html", "paying-for-it.html", ["money"]),
    ("/benefits-check/", "benefits-check/index.html", ["money"]),
    ("/in-home-care.html", "in-home-care.html", ["care", "fall", "alone"]),
    ("/paperwork.html", "paperwork.html", ["paperwork"]),
    ("/readiness/", "readiness/index.html", ["fall", "other", "house", "care", "money"]),
]

DROP = [
    r"<script\b.*?</script>", r"<style\b.*?</style>", r"<header\b.*?</header>",
    r"<footer\b.*?</footer>", r"<nav\b.*?</nav>", r'<section class="nl-email-cta".*?</section>',
    r"<form\b.*?</form>",
]


def page_text(raw):
    title = re.search(r"<title>(.*?)</title>", raw, re.S)
    t = raw
    for pat in DROP:
        t = re.sub(pat, " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(re.sub(r"\s+", " ", t)).strip()
    return (html.unescape(title.group(1)).strip() if title else ""), t[:MAX_CHARS]


def main():
    out = []
    for url, rel, topics in PAGES:
        f = ROOT / rel
        if not f.exists():
            print(f"::error::build-start-pages: {rel} is missing; left out of start/pages.json")
            continue
        title, text = page_text(f.read_text(encoding="utf-8"))
        out.append({"url": url, "title": title, "topics": topics, "text": text})
    OUT.parent.mkdir(exist_ok=True)
    new = json.dumps({"pages": out}, ensure_ascii=False, indent=1) + "\n"
    if not OUT.exists() or OUT.read_text(encoding="utf-8") != new:
        OUT.write_text(new, encoding="utf-8")
        print(f"start/pages.json: {len(out)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
