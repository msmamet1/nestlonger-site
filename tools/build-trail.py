#!/usr/bin/env python3
"""Write the trail above each title: "Care / Help at home", two links back to the rest of the topic.

The first link opens the topic's starting page, the second the page's shelf on /guides/. Both
come from tools/topics.json, by way of tools/topics.py, so a page that moves to another shelf
gets its new trail on the next run. A town's ADU page and an equipment sheet link the page that
lists them instead of a shelf, and a town's help page has one link, "Local help". The five
starting pages, /who-helps/ and the pages on no shelf have no trail.

The trail takes the place of the small label (nl-eyebrow) above the title, which the page
generators still write, or goes above the title where there is no label. A page that has
breadcrumb data (BreadcrumbList) gets the same steps there: Home, the topic's starting page, the
page that lists it if it has one, and the page itself. No shelf is in that data, because a shelf
is a part of /guides/ and not a page of its own.

It is a <nav>, which site search and the plan's page text skip. A second run changes no byte.
Run by tools/build-sitemap.py after tools/sync-shared-links.py.
"""
import html
import json
import re
import sys

import topics

SITE = "https://www.nestlonger.com/"
# The label or the trail right above the title, with the title's own opening tag kept.
OPENING = re.compile(
    r'(?:<div class="nl-eyebrow">(?:(?!</div>).)*</div>|<nav class="nl-trail"(?:(?!</nav>).)*</nav>)(\s*<h1\b)', re.S)
TITLE = re.compile(r"([ \t]*)<h1\b")
CRUMBS = re.compile(r'("@type": "BreadcrumbList"(?:(?!"itemListElement").)*"itemListElement": )(?=\[)', re.S)
LINE = re.compile(r"[^\n]*\Z")


def steps_of(page):
    """[(words, address from the site root)] for the trail, [] for a page without one."""
    topic, shelf, entry, parent = topics.place_of(page)
    if topic is None or (entry and not shelf):
        return []
    if topic == "local":
        return [(topics.load()["local"]["label"], parent)]
    first = (topic["label"], topic["start"]["page"])
    if parent:
        return [first, (topics.place_of(parent)[2]["label"], parent)]
    if not any(topics.is_live(p["page"]) for p in shelf["pages"]):
        return [first]  # /guides/ leaves out a shelf with nothing live on it, so there is no such part yet
    return [first, (shelf["name"], f"guides/#{shelf['id']}")]


def write_trail(raw, page, steps):
    prefix = "../" * page.count("/")
    links = ' <span aria-hidden="true">/</span> '.join(
        f'<a href="{prefix}{address}">{html.escape(words, quote=False)}</a>' for words, address in steps)
    trail = f'<nav class="nl-trail" aria-label="Breadcrumb">{links}</nav>'
    new, count = OPENING.subn(lambda m: trail + m.group(1), raw, count=1)
    if count:
        return new
    return TITLE.sub(lambda m: f"{m.group(1)}{trail}\n{m.group(0)}", raw, count=1)


def write_crumbs(raw, steps):
    """The page's breadcrumb data with the trail's steps. Its last item, the page, is kept."""
    found = CRUMBS.search(raw)
    if not found:
        return raw
    old, length = json.JSONDecoder().raw_decode(raw[found.end():])
    pages = [("Home", "")] + [(words, address) for words, address in steps if "#" not in address]
    items = [{"@type": "ListItem", "position": i, "name": words, "item": SITE + address}
             for i, (words, address) in enumerate(pages, 1)]
    items.append({**old[-1], "position": len(items) + 1})
    if items == old:
        return raw
    line = LINE.search(raw, 0, found.start(1)).group(0)
    indent = line[: len(line) - len(line.lstrip())]
    text = json.dumps(items, indent=2, ensure_ascii=False).replace("\n", "\n" + indent)
    return raw[: found.end()] + text + raw[found.end() + length:]


def main():
    changed, missing = 0, []
    for path in sorted(topics.ROOT.rglob("*.html")):
        rel = path.relative_to(topics.ROOT)
        if set(rel.parts[:-1]) & topics.SKIP_DIRS:
            continue
        page = topics.address_of(path)
        steps = steps_of(page)
        if not steps:
            continue
        raw = path.read_text(encoding="utf-8")
        new = write_crumbs(write_trail(raw, page, steps), steps)
        if 'class="nl-trail"' not in new:
            missing.append(rel.as_posix())
        if new != raw:
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"build-trail: {changed} file(s) changed")
    for name in missing:
        print(f"  no title to put the trail above: {name}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
