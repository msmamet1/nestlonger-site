#!/usr/bin/env python3
"""Stop a push that loses something search engines rank a page for.

site-lint.py checks each page alone. This sets every changed page beside what it was
and names what went missing, one line a page.

  Must not change   address, canonical, title, h1, noindex, structured data types, ids
  Must not be lost  links to our own pages, source links, FAQ questions, figures
  Searched words    a word people find the page with (tools/search-words.json, or the
                    page's title) that stood in a heading or the first 100 words
  Text              the words a reader can reach, open or closed, down by more than 15%

Moving any of these is fine. The header, the footer and the trail are ignored. A waiting
page that comes out, a new page, a new data type and a new id pass. A page search engines
are kept off for good (noindex, and not staged) has nothing to lose and is left out.

A loss that is meant goes through when a commit message in the push says why:
  [guard-ok: the source page is gone]   lets lost links, questions, figures, words and text through
  [guard-ok: titles]                    lets a changed title through
What must not change is let through only by its own name first: titles, h1, canonical,
address, noindex, types or ids, as in [guard-ok: ids, the section moved to its own page].

Usage:
  python3 tools/search-guard.py                  this folder against origin/main (run the generators first)
  python3 tools/search-guard.py --note "[guard-ok: why]"   the same, with the message you are about to write
  python3 tools/search-guard.py BEFORE AFTER     two commits, each with its generators run (what CI runs)
Exit 1 when a page lost something; 0 otherwise.
"""
import html
import json
import posixpath
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import page_dates

ROOT = Path(__file__).resolve().parent.parent
WORDS = ROOT / "tools" / "search-words.json"
SITE = "www.nestlonger.com"
FIRST = 100
KEEP = 0.85
SKIP_DIRS = {".git", "assets", "tools", "worker", "node_modules", ".github"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
FIXED = ("address", "canonical", "titles", "h1", "noindex", "types", "ids")
OK = re.compile(r"\[guard-ok:\s*([^\]]+)\]", re.I)
BOT = "github-actions[bot]"
SMALL = set("a an and are at be by do does for from how in is it my of on or should the to what when where which who why with your ma".split())


def words_of(text):
    text = text.translate(str.maketrans("‘’“”–—", "''\"\"--"))
    return [w for w in (re.sub(r"'s$|^[^\w$]+|[^\w%]+$", "", w) for w in text.lower().split()) if w]


def stem(word):
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def stems(text):
    return {stem(w) for part in words_of(text) for w in re.split(r"[-/]", part) if w and w not in SMALL}


class Page(HTMLParser):
    """What one page gives a search engine."""

    def __init__(self, path, text):
        super().__init__(convert_charrefs=True)
        self.path, self.open = path, []
        self.title, self.h1, self.canonical, self.robots, self.release = "", "", "", "", ""
        self.ids, self.ours, self.sources, self.questions, self.types = set(), set(), set(), set(), set()
        self.body, self.after_h1, self.headings, self.data = [], [], [], []
        self.feed(text)
        self.close()
        for block in self.data:
            try:
                self.read_data(json.loads(block))
            except ValueError:
                pass  # site-lint.py reports data that doesn't parse
        self.title, self.h1 = squash(self.title), squash(self.h1)
        plain = page_dates.CHECKED.sub(" ", squash("".join(self.body)))
        self.words = words_of(plain)
        self.figures = {w for w in self.words if re.search(r"\d", w)}
        self.found = stems(" ".join(self.headings)) | stems(" ".join("".join(self.after_h1).split()[:FIRST]))

    noindex = property(lambda self: "noindex" in self.robots.lower())
    staged = property(lambda self: self.release == "staged")

    def inside(self, *tags):
        return any(t in tags for t, _ in self.open)

    @property
    def shared(self):
        return any(mark for _, mark in self.open)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag == "meta":
            name = (a.get("name") or "").lower()
            if name == "robots":
                self.robots = a.get("content") or ""
            elif name == "nl-release":
                self.release = a.get("content") or ""
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href") or ""
        # the header, the footer, the trail, the "Sources last checked" day and the "Show the 10 sources" button
        mark = ("nl-checked" in classes or bool({"nl-steps-fold-show", "nl-steps-fold-hide"} & set(classes))
                or (tag == "header" and "nl-nav" in classes) or (tag == "footer" and "nl-footer" in classes)
                or (tag == "nav" and "nl-trail" in classes))
        if tag not in VOID:
            self.open.append(("button" if "nl-btn" in classes else tag, mark))
        if self.shared:
            return
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("href"):
            self.link(a["href"])
        if tag in ("h1", "h2", "h3", "h4"):
            self.headings.append("")
        if tag == "sup" or tag not in ("a", "abbr", "b", "em", "i", "span", "strong", "time"):
            self.text(" ")

    def handle_endtag(self, tag):
        if self.open and self.open[-1][0] == "button":
            tag = "button"
        if any(t == tag for t, _ in self.open):
            while self.open.pop()[0] != tag:
                pass
        if tag not in ("a", "abbr", "b", "em", "i", "span", "strong", "time") and not self.shared:
            self.text(" ")

    def handle_data(self, data):
        if self.inside("script"):
            if '"@context"' in data or '"@type"' in data:
                self.data.append(data)
        elif self.inside("title") and not self.inside("svg"):
            self.title += data
        elif self.inside("body") and not self.inside("style", "sup") and not self.shared:
            self.text(data)

    def text(self, data):
        self.body.append(data)
        if self.inside("h1"):
            self.h1 += data
        elif self.h1.strip() and not self.inside("button"):  # a button's words are an offer, not the page's text
            self.after_h1.append(data)
        if self.headings and self.inside("h1", "h2", "h3", "h4"):
            self.headings[-1] += data

    def link(self, href):
        parts = urlsplit(href.strip())
        if parts.scheme in ("http", "https") and parts.netloc != SITE:
            self.sources.add(href.strip())
        elif parts.scheme in ("", "http", "https") and (parts.path or parts.netloc):
            path = parts.path or "/"
            if not path.startswith("/"):
                path = "/" + posixpath.join(posixpath.dirname(self.path), path)
            path = posixpath.normpath(unquote(path)).lstrip("/") + ("/" if path.endswith("/") else "")
            path = re.sub(r"(^|/)index\.html$", r"\1", path)
            if path.strip("/.") != re.sub(r"(^|/)index\.html$", r"\1", self.path).strip("/"):
                self.ours.add("/" + path.lstrip("/."))

    def read_data(self, node):
        if isinstance(node, list):
            for item in node:
                self.read_data(item)
        elif isinstance(node, dict):
            kind = node.get("@type")
            self.types.update([kind] if isinstance(kind, str) else kind or [])
            if kind == "Question" and node.get("name"):
                self.questions.add(" ".join(words_of(html.unescape(node["name"]))))
            for value in node.values():
                self.read_data(value)


def squash(text):
    return re.sub(r"\s+", " ", text).strip()


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def folder(root):
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in root.rglob("*.html")
            if not SKIP_DIRS & set(p.relative_to(root).parts[:-1])}


def commit(rev):
    """{path: text} for the pages in a commit, read in one call."""
    paths = [p for p in git("ls-tree", "-r", "-z", "--name-only", rev).split("\0")
             if p.endswith(".html") and not SKIP_DIRS & set(p.split("/")[:-1])]
    asked = "".join(f"{rev}:{p}\n" for p in paths).encode()
    out = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, input=asked, check=True, capture_output=True).stdout
    pages, at = {}, 0
    for path in paths:
        end = out.index(b"\n", at)
        size = int(out[at:end].split()[-1])
        pages[path] = out[end + 1:end + 1 + size].decode("utf-8")
        at = end + 2 + size
    return pages


def built(rev, into):
    """The pages of a commit after its own generators have run, as CI publishes them."""
    git("worktree", "add", "--detach", "--force", str(into), rev)
    try:
        for script in ("build-blog.py", "build-sitemap.py"):
            run = subprocess.run([sys.executable, f"tools/{script}"], cwd=into, capture_output=True, text=True)
            if run.returncode:
                print(f"search-guard: {script} stopped at {rev[:10]}; its pages are read as they stand.")
        return folder(into)
    finally:
        git("worktree", "remove", "--force", str(into))


def compare(path, old, new, searched):
    """[(kind, what was lost)] between two copies of a page."""
    if new is None:
        return [("address", "the page is gone")]
    a, b = Page(path, old), Page(path, new)
    lost = []
    if a.noindex and not a.staged:
        return lost
    if a.canonical != b.canonical:
        lost.append(("canonical", f"canonical {a.canonical} is now {b.canonical or 'missing'}"))
    if a.title != b.title:
        lost.append(("titles", f'title "{a.title}" is now "{b.title}"'))
    if a.h1 != b.h1:
        lost.append(("h1", f'h1 "{a.h1}" is now "{b.h1}"'))
    if b.noindex and not a.noindex:
        lost.append(("noindex", "the page now carries noindex"))
    lost += [("types", f"data type {t}") for t in sorted(a.types - b.types)]
    lost += [("ids", f'id "{i}"') for i in sorted(a.ids - b.ids)]
    lost += [("loss", f"link to {u}") for u in sorted(a.ours - b.ours)]
    lost += [("loss", f"source {u}") for u in sorted(a.sources - b.sources)]
    lost += [("loss", f'question "{q}"') for q in sorted(a.questions - b.questions)]
    lost += [("loss", f"figure {f}") for f in sorted(a.figures - b.figures)]
    asked = set().union(*map(stems, searched)) if searched else stems(a.title)
    lost += [("loss", f'searched word "{w}" left the headings and the first {FIRST} words')
             for w in sorted((asked & a.found) - b.found)]
    if len(b.words) < KEEP * len(a.words):
        lost.append(("loss", f"text from {len(a.words)} words to {len(b.words)}"))
    return lost


def excused(notes):
    """The kinds of loss the commit messages let through."""
    kinds = set()
    for note in notes:
        name = re.split(r"[\s,:.]", note.strip().lower(), maxsplit=1)[0]
        kinds.add({"title": "titles", "id": "ids", "type": "types"}.get(name, name)
                  if name in FIXED or name in ("title", "id", "type") else "loss")
    return kinds


def main(argv):
    notes, revs = [], []
    while argv:
        arg, argv = argv[0], argv[1:]
        if arg == "--note" and argv:
            notes, argv = notes + OK.findall(argv[0]), argv[1:]
        elif arg.startswith("-"):
            print(__doc__)
            return 2
        else:
            revs.append(arg)
    if len(revs) == 2:
        before, after = revs
        if subprocess.run(["git", "cat-file", "-e", f"{before}^{{commit}}"], cwd=ROOT, capture_output=True).returncode:
            before = git("merge-base", "origin/main", after).strip()
        authors = set(git("log", "--format=%an", f"{before}..{after}").splitlines())
        if authors and authors <= {BOT}:
            print("search-guard: only the site's own regenerated files changed; nothing to compare.")
            return 0
        with tempfile.TemporaryDirectory() as tmp:
            with ThreadPoolExecutor(2) as side_by_side:
                old, new = side_by_side.map(built, (before, after), (Path(tmp) / "before", Path(tmp) / "after"))
        log = git("log", "--format=%B", f"{before}..{after}")
    elif not revs:
        before = git("merge-base", "origin/main", "HEAD").strip()
        old, new, log = commit(before), folder(ROOT), git("log", "--format=%B", f"{before}..HEAD")
    else:
        print(__doc__)
        return 2
    notes += OK.findall(log)
    allowed = excused(notes)
    searched = json.loads(WORDS.read_text(encoding="utf-8"))
    changed = [p for p in sorted(old) if old[p] != new.get(p)]
    stopped = 0
    for path in changed:
        lost = compare(path, old[path], new.get(path), searched.get(path))
        stop = [what for kind, what in lost if kind not in allowed]
        passed = [what for kind, what in lost if kind in allowed]
        stopped += bool(stop)
        if stop:
            print(f"{path}: LOST {'; '.join(stop)}")
        if passed:
            print(f"{path}: let through: {'; '.join(passed)}")
        if not lost and len(changed) <= 40:
            print(f"{path}: kept")
    for note in notes:
        print(f"Reason given: {note.strip()}")
    print(f"search-guard: {len(changed)} changed page(s) of {len(old)}, {stopped} lost something, "
          f"{len(set(new) - set(old))} new.")
    if stopped:
        print("Put it back, or say why in the commit message: [guard-ok: why]. "
              "What must not change needs its own name first (see the top of tools/search-guard.py).")
    return 1 if stopped else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
