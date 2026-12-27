#!/usr/bin/env python3
"""Write the one-line links that end a section and send a reader to the page with the next answer.

The sentences are in tools/page-links.json, one entry each: the page, the id of the section
the line ends, the page it links, and the sentence with the words to link in [square brackets].
Addresses are the ones in tools/topics.json ("guides/medication-list/", "grab-bars.html"),
and "#id" after one sends the reader to that part of the page.

The line is the section's last paragraph. A plan box that ends the section stays below it.
Each line sits between two marks, so a second run changes no byte, and nobody edits one by hand.

A target that is not out yet (noindex) is skipped: its line appears in the build that
publishes it. An entry that cannot work is an error that names the page and the section, that
page keeps what it had, the others are still written, and the script exits 1. That is: a page
or a section that isn't there, a target the page's text already links, a page linking itself,
more than one line in a section, or more than four on a page. Waiting lines count too, so a
clash shows on the day it is written and not on the day a guide comes out.

Run by tools/build-sitemap.py after the generators that write whole pages and before the jump
list and the search index. A post is written afresh by tools/build-blog.py; this puts its line back.
thin() is the count tools/site-lint.py warns with, and waiting() the pages not out yet with no line. Nothing here sees how tall a page is: check
a page at 390 px after adding a line.
"""
import html
import json
import posixpath
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import topics

ROOT = topics.ROOT
MAP = ROOT / "tools" / "page-links.json"
SKIP_DIRS = {".git", "assets", "tools", "worker", "node_modules", ".github", "_posts"}
BLOCK = re.compile(r"[ \t]*<!-- nl-page-link -->.*?<!-- /nl-page-link -->\n", re.S)
# Links that are not in a page's own text: other scripts write these blocks from lists of their own.
LISTS = re.compile(r"<!-- nl-(read-next|on-page|next-step) -->.*?<!-- /nl-\1 -->|<nav\b.*?</nav>|<aside\b.*?</aside>", re.S)
MAIN = re.compile(r"<main\b.*?</main>", re.S)
HREF = re.compile(r'<a\b[^>]*?\bhref="([^"]+)"')
WORDS = re.compile(r"\[([^\[\]]+)\]")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
PLAN = re.compile(r"[ \t]*<aside\b[^>]*\bnl-plan-start\b(?:(?!<aside\b).)*</aside>\s*\Z", re.S)
MOST, FEWEST = 4, 3
HUBS = {"", "guides/", "blog/"}  # their links are cards and lists


class Section(HTMLParser):
    """Where the section with an id ends: self.at, or None when it has no such section.

    The id is on an <h2>, whose section runs to the next heading, sources, questions, script or
    block another script writes, or on a <section>, where the line goes inside its last <div>.
    """

    def __init__(self, raw, name):
        super().__init__(convert_charrefs=False)
        self.name, self.stack, self.kind, self.depth, self.at, self.last = name, [], None, 0, None, None
        self.lines = [0]
        for line in raw.split("\n"):
            self.lines.append(self.lines[-1] + len(line) + 1)
        self.feed(raw)

    def here(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        name = attrs.get("class") or ""
        if self.kind == "h2" and self.at is None and len(self.stack) == self.depth and (
                tag in ("h2", "section", "aside", "script") or "nl-post-sources" in name or "nl-faq" in name):
            self.at = self.here()
        if tag in VOID:
            return
        self.stack.append(tag)
        if self.kind is None and attrs.get("id") == self.name and tag in ("h2", "section"):
            self.kind, self.depth = tag, len(self.stack) - (tag == "h2")

    def handle_endtag(self, tag):
        if tag not in self.stack:
            return
        while self.stack[-1] != tag:
            self.stack.pop()
        if self.at is None:
            if self.kind == "h2" and len(self.stack) == self.depth:
                self.at = self.here()
            elif self.kind == "section" and len(self.stack) == self.depth + 1 and tag == "div":
                self.last = self.here()
            elif self.kind == "section" and len(self.stack) == self.depth:
                self.at = self.here() if self.last is None else self.last
        self.stack.pop()

    def handle_comment(self, data):
        if self.kind == "h2" and self.at is None and len(self.stack) == self.depth and data.strip().startswith("nl-"):
            self.at = self.here()


def linked(address, raw):
    """The files a page's own text links to."""
    main = MAIN.search(raw)
    out = set()
    for href in HREF.findall(LISTS.sub("", main.group(0) if main else "")):
        url = urlsplit(html.unescape(href))
        if url.scheme or url.netloc or not url.path:
            continue
        base = ROOT if url.path.startswith("/") else topics.file_of(address).parent
        path = (base / url.path.lstrip("/")).resolve()
        out.add(path / "index.html" if url.path.endswith("/") or path.is_dir() else path)
    return out


def write_line(address, entry, raw):
    """The page with one more line in it, or None when the section isn't there."""
    at = Section(raw, entry["section"]).at
    if at is None:
        return None
    start = raw.rfind("\n", 0, at) + 1
    if raw[start:at].strip():
        return None  # the end is in the middle of a line, where a paragraph can't go
    head = raw[:start]
    while True:  # above the blank lines that end the section, and above a plan box
        plan = PLAN.search(head)
        shorter = head[:plan.start()] if plan else re.sub(r"\n(?:[ \t]*\n)+\Z", "\n", head)
        if shorter == head:
            break
        head = shorter
    indent = re.match(r"[ \t]*", head.rstrip().rsplit("\n", 1)[-1]).group(0)
    folder = address.rpartition("/")[0] or "."
    to = posixpath.relpath(entry["to"], folder) + ("/" if entry["to"].endswith("/") else "")
    words = WORDS.sub(lambda m: f'<a href="{html.escape(to)}">{m[1]}</a>', html.escape(entry["line"], quote=False))
    return f'{head}{indent}<!-- nl-page-link --><p class="nl-page-link">{words}</p><!-- /nl-page-link -->\n{raw[len(head):]}'


def build(address, entries):
    """(what is wrong, the page with its lines) for one page."""
    path = topics.file_of(address)
    if not path.exists():
        return ["there is no such page"], None
    raw = BLOCK.sub("", path.read_text(encoding="utf-8"))
    wrong = [f"section {name}: {n} lines, and a section takes one" for name, n in Counter(e["section"] for e in entries).items() if n > 1]
    if len(entries) > MOST:
        wrong.append(f"{len(entries)} lines, and a page takes {MOST}")
    there = linked(address, raw)
    new = raw
    for entry in entries:
        target, where = topics.file_of(entry["to"].partition("#")[0]), f"section {entry['section']}"
        if len(WORDS.findall(entry["line"])) != 1:
            wrong.append(f"{where}: the sentence needs one [link]")
        if not target.exists():
            wrong.append(f"{where}: there is no page {entry['to']}")
            continue
        if target == path:
            wrong.append(f"{where}: it links its own page")
        elif target.resolve() in there and "#" not in entry["to"]:
            wrong.append(f"{where}: the page already links {entry['to']} in its text")
        with_line = write_line(address, entry, new)
        if with_line is None:
            wrong.append(f"it has no section {entry['section']} that a line can end")
        elif not topics.NOINDEX.search(target.read_text(encoding="utf-8")):
            new = with_line
    return wrong, new


def thin():
    """{address: how many other live pages link it in their text}, for live guides and posts under FEWEST."""
    live = {}
    for path in sorted(ROOT.rglob("*.html")):
        if set(path.relative_to(ROOT).parts) & SKIP_DIRS:
            continue
        raw = path.read_text(encoding="utf-8")
        if not topics.NOINDEX.search(raw):
            live[topics.address_of(path.relative_to(ROOT).as_posix())] = raw
    count = Counter()
    for address, raw in live.items():
        if address not in HUBS:
            count.update(linked(address, raw) - {topics.file_of(address).resolve()})
    return {a: n for a in live if a.startswith(("guides/", "blog/")) and a not in HUBS
            and (n := count[topics.file_of(a).resolve()]) < FEWEST}


def waiting():
    """The guides and posts not out yet that no line in the list links, so none would show on their first day."""
    lined = {entry["to"].partition("#")[0] for entry in json.loads(MAP.read_text(encoding="utf-8"))["lines"]}
    out = []
    for path in sorted([*ROOT.glob("guides/*/index.html"), *ROOT.glob("blog/*.html")]):
        address = topics.address_of(path.relative_to(ROOT).as_posix())
        if address not in HUBS and address not in lined and topics.NOINDEX.search(path.read_text(encoding="utf-8")):
            out.append(address)
    return out


def main():
    pages = {}
    for entry in json.loads(MAP.read_text(encoding="utf-8"))["lines"]:
        pages.setdefault(entry["page"], []).append(entry)
    changed = errors = 0
    # A page that lost its last entry loses its line too.
    for path in ROOT.rglob("*.html"):
        rel = path.relative_to(ROOT)
        if not set(rel.parts) & SKIP_DIRS and "<!-- nl-page-link -->" in path.read_text(encoding="utf-8"):
            pages.setdefault(topics.address_of(rel.as_posix()), [])
    for address, entries in pages.items():
        wrong, new = build(address, entries)
        for why in wrong:
            print(f"::error::page links: {address}: {why}")
        errors += len(wrong)
        path = topics.file_of(address)
        if not wrong and new != path.read_text(encoding="utf-8"):
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"build-page-links: {changed} page(s) changed, {errors} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
