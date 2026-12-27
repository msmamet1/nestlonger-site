"""The day each page's own words last changed, for the sitemap, and the parts every page shares.

tools/build-sitemap.py calls dates() for every page in the sitemap but the posts, which keep the
"updated" day in their front matter. tools/page-dates.json holds the answer, one day a page.

A page's own words are its <body> (its title stood outside <main> until December 2026), without the parts the scripts write on every page (SHARED, which
tools/indexnow.py uses too) and without the days its sources were read, because checking a page is
not changing it. A change counts when ten or more words come or go, or any figure, price, phone
number or date is different.

A page is always set beside its text at the end of its dated day (Eastern), read from git, so small
edits on many days add up to one change. When git goes back no further than that, as in a shallow
copy, the day stays. A page with no day yet gets one by the same rule, walked forward from the day
it went live, the day its noindex came off.
"""
import html
import json
import re
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "tools" / "page-dates.json"
EASTERN = ZoneInfo("America/New_York")
ENOUGH = 10
MANY = 30  # pages dated one day before site-lint asks whether a shared part got through

# What a script writes on every page. A new shared part goes in this list, or the day it lands every page looks changed.
SHARED = re.compile("|".join((
    r'<header class="nl-nav">.*?</header>',
    r'<footer class="nl-footer">.*?</footer>',
    r'<script id="nl-(?:menu|cta-track|src)">.*?</script>',
    r'(?<=\.css)\?v=[0-9a-f]+|(?<=\.js)\?v=[0-9a-f]+',
    # the trail above the title, the label it replaced, and the same steps in the breadcrumb data
    r'<nav class="nl-trail".*?</nav>',
    r'<div class="nl-eyebrow">.*?</div>',
    r'"itemListElement": \[[^\[\]]*"ListItem"[^\[\]]*\]',
    r'<!-- nl-read-next -->.*?<!-- /nl-read-next -->',
    r'<!-- nl-on-page -->.*?<!-- /nl-on-page -->',
    r'<!-- nl-next-step -->.*?<!-- /nl-next-step -->',
    r'<!-- nl-page-link -->.*?<!-- /nl-page-link -->',
    r'<!-- nl-family-todo -->.*?<!-- /nl-family-todo -->',
    # the plan strip and the closing invitation it replaced, the "Sources last checked" line, and the button that opens a closed list
    r'<aside class="nl-post-cta\b.*?</aside>',
    r'<section class="nl-section nl-section-cta">.*?</section>',
    r'<a class="nl-skip.*?</a>',
    r'<p class="nl-post-meta nl-checked">.*?</p>',
    r'<summary class="nl-btn nl-btn-ghost">.*?</summary>',
    # the line under boxes to fill in, and the number before a step's heading, which the stylesheet writes now
    r'What you type stays [^.<]*\.',
    # where to borrow equipment, on every town help page, and the line it replaced
    r'<p>(?:Etrusco Associates in Scituate lends|Need a walker or wheelchair for a while|The state says each Council on Aging sets).*?</p>',
    # the picture a link shows when it is sent
    r'<meta (?:property="og:image(?::\w+)?"|name="twitter:(?:card|image)(?::\w+)?")[^>]*>',
    r'(?<=<h[23]>)\s*\d+\. |(?<=">)\d+\. (?=[^<]*</h[23]>)',
)), re.S)

NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', re.I)
BODY = re.compile(r"<body\b.*</body>", re.S)
HIDDEN = re.compile(r"<(script|style)\b.*?</\1>|<!--.*?-->", re.S)
# <a>, <b> and their like can come and go inside a word's punctuation; any other tag ends a word.
INLINE = re.compile(r"</?(?:a|abbr|b|em|i|span|strong|time)\b[^>]*>")
NOTE = re.compile(r'<sup\b.*?</sup>', re.S)
DAY = r"(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}(?:, \d{4})?"
CHECKED = re.compile(rf"\b(?:last )?(?:read|checked|retrieved)(?: on| between)? {DAY}(?: and {DAY})?", re.I)


def own_words(page):
    """The page's own words, counted. Order is left out: moving a section is not changing it."""
    page = SHARED.sub(" ", page)
    body = BODY.search(page)
    text = NOTE.sub(" ", HIDDEN.sub(" ", body.group(0) if body else page))
    text = html.unescape(re.sub(r"<[^>]+>", " ", INLINE.sub("", text)))
    text = CHECKED.sub(" ", re.sub(r"\s+", " ", text))
    text = text.translate(str.maketrans("‘’“”–—", "''\"\"--"))
    return Counter(w for w in (word.strip(".,;:!?()[]\"'-") for word in text.split()) if w)


def counts(old, new):
    """True when the difference between two pages' own words is a change worth a new day."""
    gone, come = old - new, new - old
    return (sum(gone.values()) >= ENOUGH or sum(come.values()) >= ENOUGH
            or any(re.search(r"\d", w) for w in (*gone, *come)))


def git(*args, text=None):
    out = subprocess.run(["git", *args], cwd=ROOT, input=text, capture_output=True)
    return out.stdout.decode("utf-8", "replace") if out.returncode == 0 else ""


def history():
    """{path: [(day, commit), ...]}, oldest first, one commit a day: the last one that has the page."""
    seen, day, commit = {}, "", ""
    log = git("log", "--first-parent", "-m", "--format=@%ct %H", "--name-status", "--no-renames", "HEAD", "--", "*.html")
    for row in log.splitlines():
        if row.startswith("@"):
            at, commit = row[1:].split()
            day = datetime.fromtimestamp(int(at), EASTERN).date().isoformat()
        elif row and not row.startswith("D"):
            days = seen.setdefault(row.split("\t", 1)[1], [])
            if not days or days[-1][0] > day:
                days.append((day, commit))
    return {path: days[::-1] for path, days in seen.items()}


def first_day(path, days, page, today):
    """A day for a page that has none: from the day it went live, moved on by each change that counts."""
    dated = text = None
    for day, commit in days:
        old = git("show", f"{commit}:{path}")
        if not old or NOINDEX.search(old):
            dated = None
            continue
        words = own_words(old)
        if dated is None or counts(text, words):
            dated, text = day, words
    if dated is None or counts(text, own_words(page)):
        return today
    return dated


def dates(paths):
    """{path: day} for these pages, kept in page-dates.json."""
    today = datetime.now(EASTERN).date().isoformat()
    kept = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    past, found = history(), {}
    for path in paths:
        page = (ROOT / path).read_text(encoding="utf-8")
        days, day = past.get(path, []), kept.get(path)
        if day is None:
            found[path] = first_day(path, days, page, today)
            print(f"  page date {found[path]}, its first: {path}" + ("" if days else " (no history to read)"))
            continue
        then = [commit for d, commit in days if d <= day]
        old = git("show", f"{then[-1]}:{path}") if then else ""
        found[path] = today if old and counts(own_words(old), own_words(page)) else day
        if found[path] != day:
            print(f"  page date {day} to {today}: {path}")
    if found != kept:
        FILE.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return found


def problems():
    """(problems, warnings) in the kept days, for tools/site-lint.py."""
    kept = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    today = datetime.now(EASTERN).date().isoformat()
    ahead = [f"tools/page-dates.json: {path} is dated {day}, which is still to come" for path, day in kept.items() if day > today]
    moved = sum(day == today for day in kept.values())
    many = [f"{moved} pages are dated today; if a part they share is why, add it to SHARED in tools/page_dates.py"] if moved > MANY else []
    return ahead, many
