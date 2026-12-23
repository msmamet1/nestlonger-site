#!/usr/bin/env python3
"""Keep the lists in /guides/ in step with what is live. Run by tools/build-sitemap.py.

Each guide is written by hand at guides/<slug>/index.html. This script fills in only the
parts that change when some other page goes live:

- guides/index.html, between <!-- nl-guides --> and <!-- /nl-guides -->: one list per part,
  of the guides that are live. A guide names its own entry in its head:
      <meta name="nl-guide" content="care|Link text|One sentence on what it answers" />
  where the part is care, money, paperwork or home. A guide without the tag is not listed.
- any guide, between <!-- nl-towns --> and <!-- /nl-towns -->: each town name in a table cell
  links its /who-helps/ page once that page is live, and is plain text until then. A cell that names no town is left alone.

A page is live when it does not carry <meta name="nl-release" content="staged" />.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGED = re.compile(r'name="nl-release"\s+content="staged"')
ENTRY = re.compile(r'<meta name="nl-guide" content="([^"|]+)\|([^"|]+)\|([^"|]+)"')
PARTS = [("care", "The care"), ("money", "The money"), ("paperwork", "The paperwork"), ("home", "The home")]


def is_live(path):
    return path.exists() and not STAGED.search(path.read_text(encoding="utf-8"))


def fill(text, name, body):
    return re.sub(rf"(<!-- {name} -->\n)[\s\S]*?([ \t]*<!-- /{name} -->)", lambda m: m.group(1) + body + m.group(2), text)


def guide_list():
    found = {key: [] for key, _ in PARTS}
    for page in sorted((ROOT / "guides").glob("*/index.html")):
        entry = ENTRY.search(page.read_text(encoding="utf-8"))
        if not entry or not is_live(page):
            continue
        part, label, blurb = entry.groups()
        if part not in found:
            raise SystemExit(f"{page.relative_to(ROOT)}: unknown part {part!r} in nl-guide")
        found[part].append(f'          <li><a href="{page.parent.name}/"><strong>{label}</strong></a>: {blurb}</li>\n')
    return "".join(
        f'        <h2 id="{key}">{title}</h2>\n        <ul>\n{"".join(found[key])}        </ul>\n'
        for key, title in PARTS if found[key]
    )


def link_towns(text, slugs):
    def cell(match):
        names = [n.strip() for n in re.sub(r"<[^>]+>", "", match.group(2)).split(",")]
        if not any(html.unescape(name) in slugs for name in names):
            return match.group(0)  # a cell of something else, such as what a town lends
        done = []
        for name in names:
            slug = slugs.get(html.unescape(name))
            live = slug and is_live(ROOT / "who-helps" / f"{slug}.html")
            done.append(f'<a href="../../who-helps/{slug}.html">{name}</a>' if live else name)
        return match.group(1) + ", ".join(done) + "</td>"

    def block(match):
        return re.sub(r"(<td>)(.*?)</td>", cell, match.group(0))

    return re.sub(r"<!-- nl-towns -->[\s\S]*?<!-- /nl-towns -->", block, text)


def main():
    data = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "who-helps/_data").glob("*.json"))]
    slugs = {t["name"]: t["slug"] for t in data}
    changed = 0
    for page in sorted((ROOT / "guides").glob("**/index.html")):
        old = page.read_text(encoding="utf-8")
        new = link_towns(fill(old, "nl-guides", guide_list()), slugs)
        if new != old:
            page.write_text(new, encoding="utf-8")
            changed += 1
    print(f"guides: {changed} pages updated")


if __name__ == "__main__":
    main()
