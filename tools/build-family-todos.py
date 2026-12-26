#!/usr/bin/env python3
"""Write the "Not today? Give it a name and a date." box: one to-do a reader can put on their family page.

The to-dos are in tools/family-todos.json, by page. This script puts the box in the page right before
"Read next" and rewrites the one it finds, so nobody edits it by hand. A second run changes no byte.
assets/family-add.js adds the button and shows the box; without JavaScript it stays hidden.

A page in the list that does not exist, or has no "Read next" to go before, is an error, and the
script exits 1 after writing the others. A live guide with no line, other than the ones under
"none", is a warning. A page taken off the list loses its box.

Run by tools/build-sitemap.py after tools/build-read-next.py.
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "tools" / "family-todos.json"
SCRIPT = ROOT / "assets" / "family-add.js"
NOINDEX = re.compile(r'<meta[^>]+name="robots"[^>]*content="[^"]*noindex', re.I)
BLOCK = re.compile(r"[ \t]*<!-- nl-family-todo -->.*?<!-- /nl-family-todo -->\n", re.S)
BEFORE = re.compile(r"^([ \t]*)<!-- nl-read-next -->", re.M)
PHASES = {"now", "next", "later"}


def write_block(page, item, version, indent):
    def attr(value):
        return html.escape(value, quote=True)
    # The name GA4 gets: the guide's folder, or the page's file name.
    path = Path(page)
    source = path.parent.name if path.name == "index.html" else path.stem
    href = f' data-href="{attr(item["href"])}"' if item.get("href") else ""
    return (f"{indent}<!-- nl-family-todo -->\n"
            f'{indent}<aside class="nl-start-carried nl-fam-ask" aria-label="Add this to your family page" hidden\n'
            f'{indent}  data-family-todo="{attr(item["title"])}" data-phase="{item["phase"]}" data-pro="{attr(item.get("pro", ""))}"\n'
            f'{indent}  data-from="{attr(source)}" data-name="{attr(item["name"])}"{href}>\n'
            f"{indent}  <p><strong>Not today? Give it a name and a date.</strong></p>\n"
            f"{indent}  <p>It goes on your private family page as “{html.escape(item['title'], quote=False)}”, where a brother or sister can take it.</p>\n"
            f"{indent}</aside>\n"
            f'{indent}<script src="{"../" * page.count("/")}assets/family-add.js?v={version}" defer></script>\n'
            f"{indent}<!-- /nl-family-todo -->\n")


def main():
    data = json.loads(LIST.read_text(encoding="utf-8"))
    pages = data["pages"]
    version = hashlib.sha256(SCRIPT.read_bytes()).hexdigest()[:10]
    changed = errors = 0
    # Pages that have a box now, so one taken off the list loses it.
    files = {p.relative_to(ROOT).as_posix() for p in [*ROOT.glob("*.html"), *ROOT.glob("*/index.html"), *ROOT.glob("guides/*/index.html")]}
    for page in sorted(files | set(pages)):
        path = ROOT / page
        item = pages.get(page)
        if not path.exists():
            errors += 1
            print(f"::error::family to-dos: {page} is in tools/family-todos.json and does not exist")
            continue
        raw = path.read_text(encoding="utf-8")
        new = BLOCK.sub("", raw)
        if item:
            spot = BEFORE.search(new)
            if not spot or item["phase"] not in PHASES:
                errors += 1
                print(f"::error::family to-dos: {page} has no Read next to go before, or an unknown phase")
                continue
            new = new[: spot.start()] + write_block(page, item, version, spot.group(1)) + new[spot.start():]
        elif re.fullmatch(r"guides/[^/]+/index\.html", page) and page not in data["none"] and not NOINDEX.search(raw):
            print(f"::warning::family to-dos: {page} is live and has no line in tools/family-todos.json")
        if new != raw:
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"build-family-todos: {len(pages)} page(s) with a box, {changed} changed, {errors} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
