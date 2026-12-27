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

And start/guides.json: every section and question of every live guide and main page, one part
each, for "Ask a question" on the family page. "words" and "head" hold the word stems the
Worker matches a question against, made the way its faqStem makes them. "open" lets families
ask; while it is false only the test account can.

Run by tools/build-sitemap.py on every push, after the generators that write the pages it
reads. To add a page, add it to PAGES; its questions are found either way.
"""
import html, importlib.util, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "start" / "pages.json"
GUIDES = ROOT / "start" / "guides.json"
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


ASK_OPEN = False
# Rules added to the ones the Worker has: for the model that writes, and the one that checks.
ASK_WRITE = [
    'Whether to take, stop, skip or change a medicine, or whether one causes something they feel: always choose none, with who set to doctor.',
    'Whether a person gets a program, or whether a program, plan or insurer will pay for something of theirs, with or without their figures: always choose none, with who set to program. What a program is, and how to apply for one, may be answered.',
    'A lawsuit, a bill they are told to pay or a legal letter they have been sent: always choose none, with who set to lawyer.',
    'Never write about the guides themselves: not what they say, give, hold or leave out. Answer the part you can. If no part of it can be answered, choose none.',
    'If a part of the question is left out, close with who to ask about it, such as "Ask an agency for a price for nights." That needs no source.',
    'With two prices or amounts, give each its own figure and say what it is for. Never write "the lower figure" or "the higher one", even where the part does: write the figure again.',
    'When a part says to ask and does not say whom, do not name anyone: write "Get a price on ...", never "Ask the worker for a price".',
    'Keep every "unless", "except" and "only if" that the part puts on a rule. If there is no room for it, leave the rule out.',
    'Keep the condition a rule stands on in the same line as the rule: the kind of zone, "if your parent owned it alone", "only taxable income counts", "or later if the bill went out late", who has to sign and when that changes (a couple, a trust). When a limit or a deadline has such a condition anywhere in its part, the line gives both.',
    'Never open a line with "Yes" or "No" when the answer turns on a condition, a program or a date. Open with the condition: "In a single-family zone, ..." or "It can, if ...".',
    'When a cost, a claim or a rule is limited to some care, some people or some cases, or can be delayed or waived, the first line that names it says so.',
    'A figure from a study is about what the study measured. If the part says it measured something wider than the thing asked about, say that in the same line, or leave the figure out.',
    'The first thing to do comes from a part too: use only a step that its part names, and link it to that part, not to one that only shares a word with it. Never make up a step, such as looking at a card or calling an office the part does not name.',
    'Link each line to the part whose words say it. Give a name the way the part does: do not say the state, a law or an agency calls something by a name that the part gives as the everyday one. Massachusetts calls a small house in the yard an accessory dwelling unit; "in-law suite" is what people call it.',
    'When several programs could help, give each one a line that says what it does, and leave out its ages, limits and amounts: the page the line links has them. Say who decides. A deadline still comes with its later date, or stays out.',
    'Asked whether a thing is safe: say what the parts say can go wrong and for whom, and who can look at it with your parent. Do not call it safe or unsafe.',
    'An answer on what MassHealth can ask back after a death has one line on which care the state asks back for, by the date of death, from the part that lists it. Whose name is on the deed, delays and waivers go in lines of their own, each linked to its own part.',
    'When a paper needs signing, say everyone the part says must sign: each owner, both of a married couple, only the trustee.',
]
ASK_READ = [
    'Also turn a line down as unsupported if it gives a rule and drops an "unless", "except" or "only if" that its source puts on that rule.',
    'Also turn a line down as unsupported if it says what the guides, the site or a source lack or do not say, or if it says "the lower figure" or "the higher one", even when its source does.',
    'Also turn a line down as unsupported if it names a person or office to ask, call or pay that its source does not name for that. A doctor, a lawyer, a tax professional, the program, the town or an agency named as someone who can help is fine.',
    'Also turn a line down as unsupported if its source puts a condition on that very rule, limit, deadline or figure, no line of the answer gives the condition, and a reader would act wrongly without it: a later deadline, which income counts, who else must sign, which care, what a study measured. A shorter list, or a detail left out that changes nothing for the reader, is fine.',
    'A line that says what a program does, and leaves its ages, limits and amounts to the page it links, is supported. So is a line that says what can go wrong with a thing, when its source says so.',
    'Also turn a line down as unsupported if it opens with a bare "Yes" or "No" where its source gives a condition, a delay or a waiver.',
]
# Pages about us, or lists with nothing to answer from.
ASK_SKIP = {"index.html", "about.html", "partners.html", "privacy.html", "guides/index.html", "blog/index.html", "towns/index.html", "equipment/index.html", "adu-permits/index.html"}
PART_CHARS = 1300


def stems(text):
    out = []
    for w in re.findall(r"[a-z]{2,}", re.sub(r"[\u2019']", "", text.lower())):
        w = (w[:-3] if len(w) > 5 and w.endswith("ing") else w[:-3] + "y" if len(w) > 4 and w.endswith("ies")
             else w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
        if w not in out:
            out.append(w)
    return " " + " ".join(out) + " "


def guide_parts():
    spec = importlib.util.spec_from_file_location("build_search", ROOT / "tools" / "build-search.py")
    search = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(search)
    parts = []
    for f in sorted(ROOT.glob("*.html")) + sorted(ROOT.glob("*/index.html")) + sorted(ROOT.glob("guides/*/index.html")):
        rel = f.relative_to(ROOT).as_posix()
        raw = f.read_text(encoding="utf-8")
        if NOINDEX.search(raw) or rel in ASK_SKIP:
            continue
        url = "/" + re.sub(r"index\.html$", "", rel)
        page = search.Page()
        page.feed(raw)
        title = html.unescape(re.search(r"<title>(.*?)</title>", raw, re.S).group(1)).strip()
        title = re.sub(r"\s*[,:|\u2014-]\s*NestLonger$", "", title)
        for part in page.parts:
            text = cut(for_plan(search.tidy("".join(part["text"]))), PART_CHARS)
            head = title if part is page.top else part["title"]
            if len(text) < 60 or not head or head.lower() in search.SKIP_HEADINGS:
                continue
            parts.append({"url": url + ("#" + part["anchor"] if part["anchor"] else ""), "page": title, "title": for_plan(head),
                          "text": text, "head": stems(title + " " + head), "words": stems(title + " " + head + " " + text)})
    return parts


def save(path, data, what):
    path.parent.mkdir(exist_ok=True)
    new = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if not path.exists() or path.read_text(encoding="utf-8") != new:
        path.write_text(new, encoding="utf-8")
        print(f"start/{path.name}: {what}")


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
    save(OUT, {"pages": out, "faqs": questions}, f"{len(out)} pages, {len(questions)} questions")
    parts = guide_parts()
    save(GUIDES, {"open": ASK_OPEN, "write": ASK_WRITE, "read": ASK_READ, "parts": parts}, f"{len(parts)} parts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
