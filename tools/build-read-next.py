#!/usr/bin/env python3
"""Write the "Read next" block: three hand-picked pages at the end of every page.

The picks and their words are in tools/read-next.json. This script puts them in the page,
before the sources and before the closing plan block, and rewrites the block it finds
there, so nobody edits it by hand. A second run changes no byte.

A target has to be out: an entry that names a missing page, a missing section or a page
with noindex is an error that names the page and the target. That page keeps the block it
had, the other pages are still written, and the script exits 1. So does an entry that does
not have three links, repeats one, links the page itself or the page its breadcrumb already
links, or has more than one blog post. A page that is in neither pages, families nor none
is a warning.

Run by tools/build-sitemap.py after the page generators, which write their pages without
the block, and before the search index, which leaves it out.
"""
import html
import json
import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / "tools" / "read-next.json"
SKIP_DIRS = {".git", "assets", "tools", "worker", "node_modules", ".github", "_posts"}
NOINDEX = re.compile(r'<meta[^>]+name="robots"[^>]*content="[^"]*noindex', re.I)
STAGED = re.compile(r'<meta[^>]+name="nl-release"[^>]*content="staged"', re.I)
BLOCK = re.compile(r"[ \t]*<!-- nl-read-next -->.*?<!-- /nl-read-next -->\n", re.S)
# Where the block goes: ahead of the first of these.
BEFORE = re.compile(r'^([ \t]*)(?:<(?:div|section)[^>]*class="nl-post-sources"|<aside class="nl-post-cta nl-plan-start" data-plan="end")', re.M)
# The one line that ends a page with the plan block partway down (tools/sync-shared-links.py) comes first.
NEXT_STEP = "<!-- /nl-next-step -->\n"
CRUMB = re.compile(r'<div class="nl-eyebrow"><a href="([^"]+)"')


def file_of(address):
    """The file behind an address relative to the site root."""
    path = address.split("#")[0]
    return ROOT / (path + "index.html" if path.endswith("/") or not path else path)


def problem_with(address):
    """Why an address cannot be a target, or None."""
    path = file_of(address)
    if not path.exists():
        return "there is no such page"
    raw = path.read_text(encoding="utf-8")
    if NOINDEX.search(raw):
        return "it has noindex"
    anchor = address.partition("#")[2]
    if anchor and f'id="{anchor}"' not in raw:
        return f"it has no section {anchor}"
    return None


def pick(item, targets, words):
    """One link as (address, title, why). A family link that is not out yet gives way to its else."""
    if isinstance(item, str):
        item = {"to": item}
    base = targets.get(item["to"])
    if base:
        address, title, why = base
    else:
        address, title, why = item["to"], "", ""
        for key, value in words.items():
            address = address.replace("{%s}" % key, value)
        if "else" in item and problem_with(address):
            return pick(item["else"], targets, words)
    title, why = item.get("title", title), item.get("why", why)
    for key, value in words.items():
        title, why = title.replace("{%s}" % key, value), why.replace("{%s}" % key, value)
    return address, title, why


def check(page, raw, links):
    """Everything wrong with a page's three links."""
    out = [f"{address}: {why}" for address, _, _ in links if (why := problem_with(address))]
    files = [file_of(address) for address, _, _ in links]
    if len(links) != 3 or len(set(files)) != len(files):
        out.append("it needs three different pages")
    if ROOT / page in files:
        out.append("it links itself")
    if sum(address.startswith("blog/") for address, _, _ in links) > 1:
        out.append("more than one of the three is a blog post")
    if any(not title or not why for _, title, why in links):
        out.append("a link has no title or no line on why")
    crumb = CRUMB.search(raw)
    if crumb and "#" not in crumb.group(1):
        parent = ((ROOT / page).parent / crumb.group(1)).resolve()
        parent = parent / "index.html" if crumb.group(1).endswith("/") else parent
        if parent in files:
            out.append(f"{crumb.group(1)} is already in its breadcrumb")
    return out


def write_block(page, links, indent):
    prefix = "../" * page.count("/")
    rows = "".join(
        f'{indent}    <a class="nl-blog-item" href="{prefix}{html.escape(address)}">\n'
        f'{indent}      <h3 class="nl-blog-item-h">{html.escape(title, quote=False)}</h3>\n'
        f'{indent}      <p class="nl-blog-item-body">{html.escape(why, quote=False)}</p>\n'
        f"{indent}    </a>\n"
        for address, title, why in links)
    return (f"{indent}<!-- nl-read-next -->\n"
            f'{indent}<section class="nl-post-related nl-read-next">\n'
            f"{indent}  <h2>Read next</h2>\n"
            f'{indent}  <div class="nl-blog-list">\n{rows}{indent}  </div>\n'
            f"{indent}</section>\n"
            f"{indent}<!-- /nl-read-next -->\n")


def last_block(page, raw):
    """The block the page has, or the one it had in the last commit when a generator rewrote the page."""
    found = BLOCK.search(raw)
    if not found:
        old = subprocess.run(["git", "show", f"HEAD:{page}"], cwd=ROOT, capture_output=True, text=True)
        found = BLOCK.search(old.stdout) if old.returncode == 0 else None
    return found.group(0) if found else ""


def place(raw, block):
    """The page with this block and no other, or None when it has nowhere to go."""
    raw = BLOCK.sub("", raw)
    if NEXT_STEP in raw:
        at = raw.index(NEXT_STEP) + len(NEXT_STEP)
        return raw[:at] + block + raw[at:]
    spot = BEFORE.search(raw)
    if spot:
        return raw[: spot.start()] + block + raw[spot.start():]
    return None


def links_for(page, data):
    """The page's three links, None for a page that has no block on purpose, or False when it is not in the map."""
    if page in data["pages"]:
        return [pick(item, data["targets"], {}) for item in data["pages"][page]]
    if page in data["none"]:
        return None
    for family in data["families"]:
        if fnmatch(page, family["pages"]) and page.count("/") == family["pages"].count("/"):
            slug = Path(page).stem
            town = " ".join(w.capitalize() for w in slug.split("-"))
            return [pick(item, data["targets"], {"slug": slug, "town": town}) for item in family["links"]]
    return False


def main():
    data = json.loads(MAP.read_text(encoding="utf-8"))
    changed = errors = 0
    for path in sorted(ROOT.rglob("*.html")):
        page = path.relative_to(ROOT).as_posix()
        if set(Path(page).parts) & SKIP_DIRS:
            continue
        raw = path.read_text(encoding="utf-8")
        if NOINDEX.search(raw) and not STAGED.search(raw):
            continue
        links = links_for(page, data)
        if links is None:
            continue
        if links is False:
            print(f"::warning::read next: {page} is not in tools/read-next.json")
            continue
        wrong = check(page, raw, links)
        for why in wrong:
            errors += 1
            print(f"::error::read next: {page}: {why}")
        spot = BEFORE.search(raw)
        block = last_block(page, raw) if wrong else write_block(page, links, spot.group(1) if spot else "")
        new = place(raw, block)
        if new is None:
            errors += 1
            print(f"::error::read next: {page} has no sources list or closing plan block to go before")
        elif new != raw:
            path.write_text(new, encoding="utf-8")
            changed += 1
    for page in data["pages"]:
        if not (ROOT / page).exists():
            errors += 1
            print(f"::error::read next: {page} is in tools/read-next.json and does not exist")
    print(f"build-read-next: {changed} page(s) changed, {errors} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
