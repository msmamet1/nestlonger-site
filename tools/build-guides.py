#!/usr/bin/env python3
"""Keep the lists in /guides/ in step with what is live. Run by tools/build-sitemap.py.

Each guide is written by hand at guides/<slug>/index.html. This script fills in only the
parts that change when some other page goes live:

- guides/index.html, between <!-- nl-guides --> and <!-- /nl-guides -->: Browse by topic. Five
  topics and their shelves, from tools/topics.json, each shelf closed with the number of live pages
  in it. A shelf with none is left out. The line under a guide is the sentence in its own head:
      <meta name="nl-guide" content="care|Link text|One sentence on what it answers" />
- any guide, between <!-- nl-towns --> and <!-- /nl-towns -->: each town name in a table cell
  links its /who-helps/ page once that page is live, and is plain text until then. A cell that names no town is left alone.

A page is live when it does not carry <meta name="nl-release" content="staged" />.
"""
import html
import json
import re
from pathlib import Path

import topics

ROOT = Path(__file__).resolve().parent.parent
STAGED = re.compile(r'name="nl-release"\s+content="staged"')


def is_live(path):
    return path.exists() and not STAGED.search(path.read_text(encoding="utf-8"))


def fill(text, name, body):
    return re.sub(rf"(<!-- {name} -->\n)[\s\S]*?([ \t]*<!-- /{name} -->)", lambda m: m.group(1) + body + m.group(2), text)


def entry_line(entry, name="li"):
    """A page and, under it, what it answers."""
    return (f'<{name}><a href="../{entry["page"]}">{html.escape(entry["label"], quote=False)}</a>'
            f'<span>{topics.why(entry)}</span></{name}>')


def topic_list():
    data, out = topics.load(), ['        <div class="nl-topics">\n']
    for topic in data["topics"]:
        out.append(f'          <h2 id="{topic["anchor"]}">{topic["label"]}</h2>\n')
        out.append(f'          {entry_line(topic["start"], "p")}\n')
        for shelf, pages in topics.live_shelves(topic):
            count = f'{len(pages)}<span class="nl-sr"> {"page" if len(pages) == 1 else "pages"}</span>'
            out.append(f'          <details class="nl-shelf" id="{shelf["id"]}">\n'
                       f'            <summary>{shelf["name"]}<span class="nl-shelf-n">{count}</span></summary>\n'
                       "            <ul>\n")
            out += [f"              {entry_line(p)}\n" for p in pages]
            out.append("            </ul>\n          </details>\n")
    out.append(f'          <h2 id="local">{data["local"]["label"]}</h2>\n')
    out.append(f'          {entry_line(dict(data["local"], label="Who helps, town by town"), "p")}\n        </div>\n')
    return "".join(out)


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
        new = link_towns(fill(old, "nl-guides", topic_list()), slugs)
        if new != old:
            page.write_text(new, encoding="utf-8")
            changed += 1
    print(f"guides: {changed} pages updated")


if __name__ == "__main__":
    main()
