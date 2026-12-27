#!/usr/bin/env python3
"""Phone numbers in a page's text as links that dial, and the ones that are not links yet.

    python3 tools/phones.py                 list the numbers in page text that are not links
    python3 tools/phones.py <page.html>...  link them in hand-written pages

tools/build-who-helps-towns.py runs link() over each page it writes, so page data keeps plain
text. tools/site-lint.py warns about what find() still sees. A fax number, a number already in a
link, and anything in a heading, a button, a closed row's own label or a source's title are left
alone. An extension stays as words after the link.
"""
import re
import sys
from pathlib import Path

NUMBER = re.compile(r"(?<![\w-])(?:1-)?(?:\(\d{3}\) ?|\d{3}-)\d{3}-\d{4}(?![\w-])")
TOKEN = re.compile(r"<!--.*?-->|<[^>]*>|[^<]+", re.S)
TAG = re.compile(r"<(/?)([a-zA-Z][\w-]*)")
FAX = re.compile(r"\bfax\b[^.;]{0,24}\Z", re.I)
SKIP = {"a", "script", "style", "summary", "title", "button", "textarea", "template", "svg", "h1", "h2", "h3", "nav", "footer", "header"}
STYLE = ' style="white-space:nowrap"'


def tel(number):
    """tel:+1 and ten digits."""
    return "tel:+1" + re.sub(r"\D", "", number)[-10:]


def _walk(page, on_number):
    """page with on_number(match) in place of each number that should be a link."""
    start = page.find("<main")
    start = 0 if start < 0 else start
    stop = page.find("</main>", start)
    stop = len(page) if stop < 0 else stop
    out, closed, said, sources = [], [], "", 0
    for m in TOKEN.finditer(page, start, stop):
        token = m.group(0)
        if token.startswith("<"):
            out.append(token)
            tag = TAG.match(token)
            if not tag or token.endswith("/>"):
                continue
            end, name = tag.group(1), tag.group(2).lower()
            if name in ("td", "th", "p", "li", "div"):
                said = "fax " if not end and 'data-l="Fax"' in token else ""
            if name == "div":  # the source list: a number there is part of a title
                if not end and (sources or "nl-post-sources" in token):
                    sources += 1
                elif end and sources:
                    sources -= 1
            if name in SKIP:
                if not end:
                    closed.append(name)
                elif name in closed:
                    del closed[len(closed) - 1 - closed[::-1].index(name):]
            continue
        if closed or sources:
            out.append(token)
            said += token
            continue
        last = 0
        for n in NUMBER.finditer(token):
            out.append(token[last:n.start()])
            in_fax_cell = said.startswith("fax ")
            out.append(n.group(0) if in_fax_cell or FAX.search(said + token[:n.start()]) else on_number(n.group(0)))
            last = n.end()
        out.append(token[last:])
        said += token
    return page[:start] + "".join(out) + page[stop:]


def link(page):
    return _walk(page, lambda n: f'<a href="{tel(n)}"{STYLE}>{n}</a>')


def find(page):
    found = []
    _walk(page, lambda n: found.append(n) or n)
    return found


def main():
    if len(sys.argv) > 1:
        for name in sys.argv[1:]:
            path = Path(name)
            old = path.read_text(encoding="utf-8")
            new = link(old)
            if new != old:
                path.write_text(new, encoding="utf-8")
            print(f"{name}: {len(find(old))} linked")
        return 0
    root = Path(__file__).resolve().parent.parent
    for path in sorted(root.rglob("*.html")):
        rel = path.relative_to(root)
        if {"tools", "worker", ".git"} & set(rel.parts):
            continue
        for number in find(path.read_text(encoding="utf-8")):
            print(f"{rel}: {number}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
