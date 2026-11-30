#!/usr/bin/env python3
"""Keep the product links in the shared nav and footer the same on every page.

Every page carries its own copy of the nav and footer (see CLAUDE.md,
"Architecture"), so a new product page used to mean editing every file by hand.
This script does that one job and nothing else:

1. Nav: makes sure "Bathroom safety" sits after "Grab bars", in the inline bar
   and in the mobile panel, with class="is-active" on bathroom-safety.html.
2. Footer: rewrites the links in the "Verticals" column to the list in
   VERTICALS below, in that order.

It keeps each page's own path prefix ("" at the root, "../" one level down,
"/" on 404.html, taken from the page's existing Grab bars link) and its
indentation. Nothing else in the page is touched. It is retry-safe: a second run
changes no byte.

tools/build-sitemap.py runs it after the page generators, so on every CI push it
also covers the town pages, /towns/, /adu-planner/, /adu-permits/ and the blog
pages that build-blog.py rendered. To add a product page to every footer, add a
line to VERTICALS. To add it to the nav, extend NAV_AFTER_GRAB_BARS.

    python3 tools/sync-shared-links.py
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "assets", "worker", "node_modules", ".github", "_posts"}
EXTRA = [ROOT / "tools" / "blog-post.tmpl.html"]

# Footer "Verticals" column, in order: (href relative to the site root, label).
VERTICALS = [
    ("grab-bars.html", "Grab bars"),
    ("bathroom-safety.html", "Bathroom safety"),
    ("stairlifts-ramps.html", "Stair lifts and ramps"),
    ("paying-for-it.html", "Paying for it"),
    ("in-home-care.html", "In-home care"),
    ("adus.html", "ADUs"),
    ("towns/", "Town ADU rules"),
    ("adu-planner/", "ADU planner"),
    ("adu-permits/", "ADU permit data"),
    ("contractors/", "Check a contractor"),
]

# Nav links inserted after "Grab bars", in order.
NAV_AFTER_GRAB_BARS = [("bathroom-safety.html", "Bathroom safety")]

GRAB = re.compile(r'<a href="([^"]*?)grab-bars\.html"')
FOOTER_COL = re.compile(
    r'(<div class="nl-footer-col-h">Verticals</div>\n)((?:[ \t]*<a [^\n]*</a>\n)+)'
)
NAV = re.compile(r'<nav class="nl-nav-links">.*?</nav>', re.S)
NAV_GRAB = re.compile(r'^([ \t]*)<a href="([^"]*?)grab-bars\.html"( class="is-active")?>Grab bars</a>\n', re.M)


def prefix_of(html):
    m = GRAB.search(html)
    return m.group(1) if m else None


def fix_footer(html, prefix):
    def repl(m):
        first = m.group(2).splitlines()[0]
        indent = first[: len(first) - len(first.lstrip())]
        lines = []
        for href, label in VERTICALS:
            lines.append(f'{indent}<a href="{prefix}{href}">{label}</a>\n')
        return m.group(1) + "".join(lines)

    return FOOTER_COL.sub(repl, html, count=1)


def fix_nav(html, page):
    def fix_block(block):
        def repl(m):
            indent, prefix = m.group(1), m.group(2)
            out = m.group(0)
            for href, label in NAV_AFTER_GRAB_BARS:
                if f'href="{prefix}{href}"' in block:
                    continue
                active = ' class="is-active"' if page == href else ""
                out += f'{indent}<a href="{prefix}{href}"{active}>{label}</a>\n'
            return out

        return NAV_GRAB.sub(repl, block)

    return NAV.sub(lambda m: fix_block(m.group(0)), html, count=1)


def pages():
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if set(rel.parts) & SKIP_DIRS:
            continue
        yield path
    for path in EXTRA:
        if path.exists():
            yield path


def main():
    changed = 0
    for path in pages():
        html = path.read_text(encoding="utf-8")
        if 'class="nl-footer"' not in html and 'class="nl-nav-links"' not in html:
            continue
        prefix = prefix_of(html)
        if prefix is None:
            print(f"  skip (no Grab bars link): {path.relative_to(ROOT)}")
            continue
        page = path.relative_to(ROOT).as_posix()
        new = fix_nav(fix_footer(html, prefix), page)
        if new != html:
            path.write_text(new, encoding="utf-8")
            changed += 1
            print(f"  synced {path.relative_to(ROOT)}")
    print(f"sync-shared-links: {changed} file(s) changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
