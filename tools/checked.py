#!/usr/bin/env python3
"""Say in the open when a page's sources were last read, and put the newest day in its page data.

    python3 tools/checked.py        run by tools/build-sitemap.py, before the search index

Each source on a page carries the day it was read, inside a list that is closed. This writes one
line under the heading "Sources" with the oldest and newest of those days, and the newest as
"dateModified" on the page's WebPage entry. The days come from the list and from nowhere else: not
from the day the page was built or edited. Only a day after "read", "checked" or "retrieved"
counts, because a list also holds the days its sources were published. Posts, and pages that show
their own checked day near the top, get no line. A list with no day it can read is named and left
alone. A second run changes no byte.
"""
import re
import sys
from datetime import date, datetime

import topics

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
READ = re.compile(rf"\b(?:read|checked|retrieved)(?: on)? ((?:{MONTHS}) \d{{1,2}}, \d{{4}})", re.I)
LIST = re.compile(r'(<div class="nl-post-sources">\s*<h2[^>]*>Sources</h2>)(\s*<p class="nl-post-meta nl-checked">.*?</p>)?(.*?</div>)', re.S)
OWN_DAY = re.compile(r'<(?:div|p) class="nl-post-meta">(?:(?!</(?:div|p)>).)*\bchecked\b(?:(?!</(?:div|p)>).)*<time datetime=', re.I | re.S)
DATA = re.compile(r'<script type="application/ld\+json">.*?</script>', re.S)
WEBPAGE = re.compile(r'"@type": "WebPage",(?P<gap>\s*)(?P<body>.*)', re.S)
MODIFIED = re.compile(r'"dateModified":\s*"(\d{4}-\d\d-\d\d)')
PUBLISHER = '"publisher": {"@id": "https://www.nestlonger.com/#organization"}'


def days_read(page):
    """The days in the page's source list, oldest first; None when the page has no such list."""
    found = LIST.search(page)
    if not found:
        return None
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", found.group(3)))
    return sorted({datetime.strptime(d, "%B %d, %Y").date() for d in READ.findall(text)})


def words(day, year=True):
    return f"{day:%B} {day.day}" + (f", {day.year}" if year else "")


def line(days):
    first, last = days[0], days[-1]
    if first == last:
        return f"Sources last checked {words(last)}."
    return f"Sources last checked between {words(first, first.year != last.year)} and {words(last)}."


def set_modified(page, day):
    """dateModified on the WebPage entry, and the publisher where it has none."""
    for block in DATA.finditer(page):
        entry = WEBPAGE.search(block.group(0))
        if not entry:
            continue
        data = block.group(0)
        at = entry.start("body")
        end = _end_of_entry(data, data.rindex("{", 0, entry.start()))
        body = data[at:end]
        if MODIFIED.search(body):
            body = MODIFIED.sub(f'"dateModified": "{day}', body, count=1)
        else:
            body = f'"dateModified": "{day}",{entry.group("gap")}' + body
        if '"publisher"' not in body:
            body = f'{PUBLISHER},{entry.group("gap")}' + body
        return page[: block.start()] + data[:at] + body + data[end:] + page[block.end():]
    return None


def _end_of_entry(data, start):
    depth, quoted, i = 0, False, start
    while i < len(data):
        c = data[i]
        if quoted:
            i += c == "\\"
            quoted = c != '"' or data[i] != '"'
        elif c == '"':
            quoted = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if not depth:
                return i
        i += 1
    raise ValueError("the WebPage entry never closes")


def oldest(count):
    """[(oldest day read, page)] for the live pages with the oldest reading."""
    found = []
    for path in pages():
        page = path.read_text(encoding="utf-8")
        if topics.NOINDEX.search(page):
            continue
        days = days_read(page)
        if days:
            found.append((days[0], path.relative_to(topics.ROOT).as_posix()))
    return sorted(found)[:count]


def pages():
    for path in sorted(topics.ROOT.rglob("*.html")):
        if not set(path.relative_to(topics.ROOT).parts[:-1]) & topics.SKIP_DIRS:
            yield path


def main():
    changed = 0
    for path in pages():
        rel = path.relative_to(topics.ROOT).as_posix()
        old = path.read_text(encoding="utf-8")
        days = days_read(old)
        if days is None or (rel.startswith("blog/") and rel != "blog/index.html"):
            continue
        if not days:
            print(f"  no day read in its source list: {rel}")
            continue
        found = LIST.search(old)
        if OWN_DAY.search(old, 0, found.start()):
            own = MODIFIED.search(old)
            if own and date.fromisoformat(own.group(1)) < days[-1]:
                print(f"  dateModified {own.group(1)} is older than a source read {days[-1]}: {rel}")
            new = old
        else:
            new = (old[: found.end(1)] + f'\n        <p class="nl-post-meta nl-checked">{line(days)}</p>'
                   + found.group(3) + old[found.end():])
            dated = set_modified(new, days[-1])
            if dated is None:
                print(f"  no WebPage entry in its page data: {rel}")
            new = dated or new
        if new != old:
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"checked: {changed} file(s) changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
