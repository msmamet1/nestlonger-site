#!/usr/bin/env python3
"""Write "On this page": a short list of jump links near the top of the long pages.

Which sections, and the words for them, are in tools/on-this-page.json. The list goes after
the opening: under the hero's paragraph on a topic page, before the first section everywhere
else, so it is always below a tool and never above it. Add a page when it has six or more
headed sections and runs over 9,000 px on a phone. /towns/ and /who-helps/ have jump links of
their own, and the homepage is itself a list.

On a guide or a post the list stands beside the text from 1100 px wide and stays on the
screen (nl-on-page is-side, under GUIDES AND POSTS in styles.css). A guide or post that is not
in the map gets one for that width only, from its own section headings; under 1100 px it has
none (is-wide-only).

It is a closed line on a phone and open on a wide screen. A page's list has five to eight
links. A link to an id the page does not have is an error that names both, and the script
exits 1; in a family (generated pages) a link marked "optional" is left out instead. A second
run changes no byte.

The block is a <nav>, which site search, the plan's page text and the near-duplicate check
all skip. Run by tools/build-sitemap.py after the page generators.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / "tools" / "on-this-page.json"
BLOCK = re.compile(r"[ \t]*<!-- nl-on-page -->.*?<!-- /nl-on-page -->\n", re.S)
HERO_LEDE = re.compile(r'<section id="hero".*?<p class="nl-lede">.*?</p>\n(?:\s*<nav class="nl-choices".*?</nav>\n)?', re.S)
BODY = re.compile(r'<div class="nl-post-body[^"]*">')
FIRST_SECTION = re.compile(r"^[ \t]*(?:<section[^>]*>\s*)?<h2\b", re.M)
FEWEST, MOST = 5, 8
SIDE = ("guides/*/index.html", "blog/*.html")
HEADING = re.compile(r'<h2[^>]*\bid="([^"]+)"[^>]*>(.*?)</h2>', re.S)
SIDE_MOST = 12


def spot(raw):
    """Where the list goes, or None."""
    hero = HERO_LEDE.search(raw)
    if hero:
        return hero.end()
    body = BODY.search(raw)
    first = FIRST_SECTION.search(raw, body.end()) if body else None
    if not first:
        return None
    tool = raw.rfind("</form>\n", body.end(), first.start())
    return tool + len("</form>\n") if tool >= 0 else first.start()


def block(links, indent, kind=""):
    rows = "".join(f'{indent}      <li><a href="#{i}">{html.escape(label, quote=False)}</a></li>\n' for i, label in links)
    return (f"{indent}<!-- nl-on-page -->\n"
            f'{indent}<nav class="nl-on-page{kind}" aria-label="On this page">\n'
            f"{indent}  <details>\n"
            f"{indent}    <summary>On this page</summary>\n"
            f"{indent}    <ul>\n{rows}{indent}    </ul>\n"
            f"{indent}  </details>\n"
            f"{indent}  <script>if (innerWidth > 880) document.currentScript.previousElementSibling.open = true;</script>\n"
            f"{indent}</nav>\n"
            f"{indent}<!-- /nl-on-page -->\n")


def wanted(data):
    """Every (page, links) in the map."""
    for page, links in data["pages"].items():
        yield page, links
    for family in data["families"]:
        for path in sorted(ROOT.glob(family["pages"])):
            page = path.relative_to(ROOT).as_posix()
            if path.name != "index.html":
                yield page, family["links"]


def side_only(data):
    """Guides and posts with no list of their own: every section heading, for wide screens."""
    for pattern in SIDE:
        for path in sorted(ROOT.glob(pattern)):
            page = path.relative_to(ROOT).as_posix()
            if page in data["pages"]:
                continue
            raw = path.read_text(encoding="utf-8")
            bare = BLOCK.sub("", raw)
            links = [(i, html.unescape(re.sub(r"<[^>]+>", "", words)).strip()) for i, words in HEADING.findall(bare)]
            body = BODY.search(bare)  # first in the text, so it stands beside the opening
            at = bare.index("\n", body.end()) + 1 if body and FEWEST <= len(links) <= SIDE_MOST else None
            new = bare
            if at is not None:
                indent = re.match(r"\n*([ \t]*)", bare[at:]).group(1)
                new = bare[:at] + block(links, indent, " is-side is-wide-only") + bare[at:]
            if new != raw:
                path.write_text(new, encoding="utf-8")
                yield page


def main():
    data = json.loads(MAP.read_text(encoding="utf-8"))
    changed = errors = 0
    for page, links in wanted(data):
        path = ROOT / page
        wrong = []
        if path.exists():
            raw = path.read_text(encoding="utf-8")
            bare = BLOCK.sub("", raw)
            kept = [link for link in links if len(link) == 2 or f'id="{link[0]}"' in bare]
            wrong = [f"it has no section {link[0]}" for link in kept if f'id="{link[0]}"' not in bare]
            if not FEWEST <= len(kept) <= MOST:
                wrong.append(f"{len(kept)} links; it needs {FEWEST} to {MOST}")
            at = spot(bare)
            if at is None:
                wrong.append("nowhere to put the list")
        else:
            wrong.append("there is no such page")
        if wrong:
            errors += len(wrong)
            for why in wrong:
                print(f"::error::on this page: {page}: {why}")
            continue
        indent = re.match(r"\n*([ \t]*)", bare[at:]).group(1)
        kind = " is-side" if any(path.match(pattern) for pattern in SIDE) else ""
        listed = block([link[:2] for link in kept], indent, kind)
        if 'class="nl-choices"' in bare:  # the choice tiles come first, so the list stays closed
            listed = re.sub(r"[ \t]*<script>if \(innerWidth > 880\).*?</script>\n", "", listed)
        new = bare[:at] + listed + bare[at:]
        if new != raw:
            path.write_text(new, encoding="utf-8")
            changed += 1
    changed += len(list(side_only(data)))
    print(f"build-on-this-page: {changed} page(s) changed, {errors} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
