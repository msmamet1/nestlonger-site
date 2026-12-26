#!/usr/bin/env python3
"""Write start/pages.json: the pages the onboarding flow's answers may cite.

The Worker reads this file and hands the pages for a family's topic to the model,
which may only use facts that are on them, and must cite one page per step. Each
entry is the page's URL path, title, topics and plain text (nav, footer, scripts
and the newsletter block removed), capped so a request stays small.

It also writes "faqs": one entry per question on every live, indexable page with FAQPage
JSON-LD (found, not listed; town pages and the blog are left out), read from the visible
answer. The url carries the question's own anchor. The Worker picks the few that match a
family's words, so a question at the end of a long page can still be used and cited.

Run by tools/build-sitemap.py on every push, after the generators that write the pages it
reads. To add a page, add it to PAGES; its questions are found either way.
"""
import html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "start" / "pages.json"
MAX_CHARS = 9000
FAQ_CHARS = 900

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
    ("/who-helps/", "who-helps/index.html", ["care", "alone", "fall"]),
    ("/paperwork.html", "paperwork.html", ["paperwork"]),
    ("/readiness/", "readiness/index.html", ["fall", "other", "house", "care", "money"]),
]

DROP = [r"<!-- nl-read-next -->.*?<!-- /nl-read-next -->", r"<!-- nl-family-todo -->.*?<!-- /nl-family-todo -->",
    r"<script\b.*?</script>", r"<style\b.*?</style>", r"<header\b.*?</header>",
    r"<footer\b.*?</footer>", r"<nav\b.*?</nav>", r'<section class="nl-email-cta".*?</section>', r'<aside class="nl-post-cta.*?</aside>',
    r"<form\b.*?</form>",
]


def for_plan(text):
    """The plan never says "senior", and a draft that repeats "senior center" is thrown away
    for the fixed answer. The state's other name for the same place, which
    /in-home-care.html gives, is "adult community center"; the plan reads that instead.
    Program names (Senior Care Options) are capitalized and stay."""
    text = re.sub(r"senior centers, sometimes called \W?adult community centers\W?", "adult community centers", text)
    text = text.replace("senior center", "adult community center")
    return re.sub(r"\b([Aa]) (?=adult community center)", r"\1n ", text)


def page_text(raw):
    title = re.search(r"<title>(.*?)</title>", raw, re.S)
    t = raw
    for pat in DROP:
        t = re.sub(pat, " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(re.sub(r"\s+", " ", t)).strip()
    return (html.unescape(title.group(1)).strip() if title else ""), for_plan(t)[:MAX_CHARS]


FAQ_ITEM = re.compile(r'<details class="nl-faq-item"([^>]*)>(.*?)</details>', re.S)
NOINDEX = re.compile(r'<meta[^>]+name="robots"[^>]*content="[^"]*noindex', re.I)


def plain(fragment):
    t = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    t = re.sub(r"<sup[^>]*>.*?</sup>", "", t, flags=re.S)  # footnote numbers
    t = re.sub(r"</?(?:a|strong|em|b|i|span)\b[^>]*>", "", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return html.unescape(re.sub(r"\s+", " ", t)).strip()


def cut(text, limit):
    """Cut at the last sentence end inside the limit, or the last word if there is none."""
    if len(text) <= limit:
        return text
    head = text[:limit + 1]
    ends = [m.end() for m in re.finditer(r"[.?!][\u201d\"')]*(?=\s)", head) if m.end() <= limit]
    return head[:ends[-1]] if ends else head[:limit].rsplit(" ", 1)[0]


def faq_pages():
    """(url, file) for every page whose questions the flow may use."""
    for f in sorted(ROOT.glob("*.html")) + sorted(ROOT.glob("*/index.html")):
        rel = f.relative_to(ROOT).as_posix()
        if rel.startswith("blog/"):
            continue
        raw = f.read_text(encoding="utf-8")
        if '"FAQPage"' not in raw or NOINDEX.search(raw):
            continue
        yield "/" + re.sub(r"index\.html$", "", rel), raw


def faqs():
    topics = {url: t for url, _, t in PAGES}
    out = []
    for url, raw in faq_pages():
        for attrs, body in FAQ_ITEM.findall(raw):
            q = re.search(r"<summary>(.*?)</summary>(.*)", body, re.S)
            anchor = re.search(r'\bid="(faq-[^"]+)"', attrs)
            title = for_plan(plain(q.group(1))) if q else ""
            text = cut(for_plan(plain(q.group(2))), FAQ_CHARS) if q else ""
            if not anchor or not title or not text:
                print(f"::error::build-start-pages: a question on {url} has no faq- id, title or answer; left out: {title[:80]}")
                continue
            # A page outside PAGES is about the house (measurements, doorways, towns).
            out.append({"url": f"{url}#{anchor.group(1)}", "title": title, "topics": topics.get(url, ["house"]), "text": text})
    return out


def main():
    out = []
    for url, rel, topics in PAGES:
        f = ROOT / rel
        if not f.exists():
            print(f"::error::build-start-pages: {rel} is missing; left out of start/pages.json")
            continue
        title, text = page_text(f.read_text(encoding="utf-8"))
        out.append({"url": url, "title": title, "topics": topics, "text": text})
    questions = faqs()
    OUT.parent.mkdir(exist_ok=True)
    new = json.dumps({"pages": out, "faqs": questions}, ensure_ascii=False, indent=1) + "\n"
    if not OUT.exists() or OUT.read_text(encoding="utf-8") != new:
        OUT.write_text(new, encoding="utf-8")
        print(f"start/pages.json: {len(out)} pages, {len(questions)} questions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
