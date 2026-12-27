#!/usr/bin/env python3
"""Write search/index.json: what the site search at /search/ looks through.

One entry per page, one per question in a closed FAQ list, and one per section that has
an anchor of its own, so a search can open the answer itself and not only the page it
sits on. Pages are discovered, not listed: a new page, question or section is searchable
on the next push with nothing added here.

Which pages are in:
- every indexable page;
- staged pages (<meta name="nl-release" content="staged">): they are finished and live,
  and only wait their turn to be shown to Google, so a visitor can find them here. The
  results are drawn in the browser on a noindex page, so no crawlable link is made;
- no other noindex page (404, thanks, drafts with a future date, the start flow, the
  partner pages while supply is paused).

Everyday ways of asking for a page go in tools/search-phrases.json ("burnout" for the guide
on caring taking over your life): a new page may need a line there. "page" is its address,
with # and the question or section when that is the answer. A line whose address is gone is
named in a CI error and left out.

An entry is a list, to keep the file small (names in KEYS below):
  page number, anchor, title, summary, other words on it (each word once).
"pages" holds [url, page title, kind, town] per page number.
"phrases" holds [entry number, phrase, phrase, ...] per line of the phrases file.

Run by tools/build-sitemap.py on every push, after the generators that write the pages
it reads. Standard library only.
"""
import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "search" / "index.json"
PHRASES = ROOT / "tools" / "search-phrases.json"
SKIP_DIRS = {".git", ".github", "assets", "tools", "worker", "node_modules", "_posts", "search"}
KEYS = ["page", "anchor", "title", "summary", "words"]
SUMMARY_CHARS = 230

TOOLS = {"readiness/", "benefits-check/", "bathroom-check/", "adu-planner/", "ramp-calculator/"}
OWN_TITLES = {"/": "NestLonger home page", "/about.html": "About NestLonger", "/blog/": "The NestLonger blog"}
# Pages kept from Google that a visitor may still look for: address, title, summary.
BY_HAND = [
    ("/family/", "Your family page",
     "One private place for your family to see who is doing what, who to call, and what happened."),
]
NOINDEX = re.compile(r'<meta[^>]+name="robots"[^>]*content="[^"]*noindex', re.I)
STAGED = re.compile(r'<meta[^>]+name="nl-release"[^>]*content="staged"', re.I)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
# Elements whose text is not an answer: code, controls, footnote numbers, the closing calls to action.
SKIP_TAGS = {"script", "style", "noscript", "svg", "sup", "form", "nav", "header", "footer", "button", "select", "template"}
SKIP_CLASSES = {"nl-email-cta", "nl-section-cta", "nl-plan-start", "nl-post-meta", "nl-eyebrow", "nl-credit", "nl-read-next", "nl-next-step", "nl-steps-fold-show", "nl-steps-fold-hide", "nl-topics"}
# Tags that do not break a word or a sentence.
INLINE = {"a", "strong", "em", "b", "i", "span", "time", "mark", "abbr", "code"}
SKIP_HEADINGS = {"sources", "about this page"}
STOP = set("""a about above after all also an and any are as at be because been before being between both but by can
could did do does doing down each for from had has have he her here hers him his how i if in into is it its just
may me might more most must my no nor not of off on once only or other our out over own per she should so some such than that
the their them then there these they this those through to too under until up us very was we were what when where
which while who whom why will with would you your""".split())


def tidy(text):
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([.,;:?!)])", r"\1", text)


def cut(text, limit=SUMMARY_CHARS):
    """Whole sentences up to the limit, or whole words and an ellipsis when the first runs over."""
    if len(text) <= limit:
        return text
    head = text[: limit + 1]
    ends = [m.end() for m in re.finditer(r"(?<![A-Z])[.?!][\u201d\"')]*(?=\s)", head)]
    if ends and ends[-1] >= 60:
        return head[: ends[-1]]
    return head[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "\u2026"


def words_of(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("\u2019", "").replace("'", ""))


class Page(HTMLParser):
    """Splits <main> into its page text, its anchored sections and its FAQ items."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []           # (tag, opened a skip, opened a section, opened a faq)
        self.skip = 0
        self.in_main = False
        self.top = {"anchor": "", "title": "", "text": []}
        self.parts = [self.top]
        self.section = self.top   # where loose text goes
        self.faq = None
        self.heading = None       # collecting a heading's text
        self.h2_anchor = False    # the current section was opened by an <h2 id>
        self.h1 = ""

    def where(self):
        return self.faq or self.section

    def open_part(self, anchor):
        part = {"anchor": anchor, "title": "", "text": []}
        self.parts.append(part)
        return part

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "main":
            self.in_main = True
            return
        if not self.in_main:
            return
        if tag not in INLINE:
            self.where()["text"].append(" ")
            if self.heading:
                self.heading["text"].append(" ")
        if tag in VOID:
            return
        classes = set((a.get("class") or "").split())
        skip = tag in SKIP_TAGS or bool(classes & SKIP_CLASSES) or "hidden" in a
        opened = None
        if skip:
            self.skip += 1
        elif not self.skip:
            if tag == "section":
                opened = ("section", self.section)
                self.section = self.open_part(a["id"]) if a.get("id") and a["id"] not in ("hero", "faq") else self.top
                self.h2_anchor = False
            elif tag == "details" and classes & {"nl-faq-item", "nl-row"} and a.get("id"):
                opened = ("faq", self.faq)
                self.faq = self.open_part(a["id"])
            elif tag == "h2" and not self.faq:
                if a.get("id"):
                    self.section = self.open_part(a["id"])
                    self.h2_anchor = True
                elif self.h2_anchor:
                    self.section, self.h2_anchor = self.top, False
                self.heading = {"tag": tag, "text": []}
            elif tag == "h1" or (tag == "h3" and self.faq and not self.faq["title"]):
                self.heading = {"tag": tag, "text": []}
        self.stack.append((tag, skip, opened))

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main = False
            return
        if not self.in_main or tag in VOID or not any(t == tag for t, _, _ in self.stack):
            return
        while self.stack:
            t, skip, opened = self.stack.pop()
            if skip:
                self.skip -= 1
            if self.heading and t == self.heading["tag"]:
                text = tidy("".join(self.heading["text"]))
                if t == "h1":
                    self.h1 = self.h1 or text
                elif not self.where()["title"] and self.where() is not self.top:
                    self.where()["title"] = text
                else:
                    self.where()["text"].append(" " + text + " ")
                self.heading = None
            if opened:
                if opened[0] == "faq":
                    self.faq = opened[1]
                else:
                    self.section, self.h2_anchor = opened[1], False
            if t == tag:
                break
        if tag not in INLINE:
            self.where()["text"].append(" ")

    def handle_data(self, data):
        if not self.in_main or self.skip:
            return
        (self.heading or self.where())["text"].append(data)


def meta(raw, name):
    m = re.search(r'<meta\s+name="%s"\s+content="([^"]*)"' % name, raw)
    return html.unescape(m.group(1)).strip() if m else ""


def kind_of(url):
    if url.startswith("/blog/") and url != "/blog/":
        return "Article"
    if url[1:] in TOOLS:
        return "Free tool"
    if re.match(r"/(towns|who-helps)/.+\.html$", url):
        return "Town page"
    return "Page"


def site_pages():
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if set(rel.parts[:-1]) & SKIP_DIRS:
            continue
        raw = path.read_text(encoding="utf-8")
        if NOINDEX.search(raw) and not STAGED.search(raw):
            continue
        yield "/" + re.sub(r"(^|/)index\.html$", r"\1", rel.as_posix()), raw


def town_names():
    names = {}
    for path in list(ROOT.glob("towns/_data/*.json")) + list(ROOT.glob("who-helps/_data/*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        name = data.get("town") or data.get("name") if isinstance(data, dict) else None
        names[path.stem] = name if isinstance(name, str) else path.stem.replace("-", " ").title()
    return names


def phrase_rows(pages, entries):
    """The phrases file as [entry number, phrase, ...], less any line whose address is gone."""
    at = {pages[e[0]][0] + ("#" + e[1] if e[1] else ""): n for n, e in reversed(list(enumerate(entries)))}
    rows = []
    for line in json.loads(PHRASES.read_text(encoding="utf-8")):
        if line["page"] in at:
            rows.append([at[line["page"]]] + line["asked"])
        else:
            print(f"::error::tools/search-phrases.json: {line['page']} is not a page, question or section on the site "
                  f"any more, so these are left out: {', '.join(line['asked'])}")
    return rows


def main():
    towns = town_names()
    pages, entries = [], []
    for url, raw in site_pages():
        parser = Page()
        parser.feed(raw)
        title_tag = re.search(r"<title>(.*?)</title>", raw, re.S)
        # The title tag names the subject; several product page headlines do not.
        title = html.unescape(title_tag.group(1)).strip() if title_tag else parser.h1
        title = re.sub(r"\s*[,:|\u2014-]\s*NestLonger$", "", title)
        title = OWN_TITLES.get(url, title)
        slug = url.rsplit("/", 1)[-1].removesuffix(".html")
        kind = kind_of(url)
        town = towns.get(slug, slug.replace("-", " ").title()) if kind == "Town page" else ""
        n = len(pages)
        pages.append([url, title, kind, town])
        for part in parser.parts:
            text = tidy("".join(part["text"]))
            top = part is parser.top
            head = title if top else part["title"]
            if not head or head.lower() in SKIP_HEADINGS or (not top and len(text) < 40):
                continue
            summary = cut(meta(raw, "description") if top else text)
            seen = set(words_of(head + " " + summary)) | STOP
            words = []
            for w in words_of(text):
                if w not in seen and len(w) > 1:
                    seen.add(w)
                    words.append(w)
            entries.append([n, part["anchor"], head, summary, " ".join(words)])
    for url, title, summary in BY_HAND:
        pages.append([url, title, "Page", ""])
        entries.append([len(pages) - 1, "", title, summary, ""])
    phrases = phrase_rows(pages, entries)
    dump = lambda rows: ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows)
    text = '{"keys":%s,\n"pages":[\n%s\n],\n"entries":[\n%s\n],\n"phrases":[\n%s\n]}\n' % (
        json.dumps(KEYS), dump(pages), dump(entries), dump(phrases))
    json.loads(text)
    OUT.parent.mkdir(exist_ok=True)
    if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
        OUT.write_text(text, encoding="utf-8")
    print(f"build-search: {len(pages)} pages, {len(entries)} entries, {len(text.encode()) // 1000} KB")


if __name__ == "__main__":
    main()
