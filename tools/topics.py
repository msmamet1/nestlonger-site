"""The one list of where every page sits: tools/topics.json, plus the blog posts that name their own shelf.

Read by tools/build-guides.py (the Browse by topic page), tools/sync-shared-links.py (the menu and
the footer), tools/build-trail.py (the trail above each title) and tools/site-lint.py. Add a page to
tools/topics.json, once. A blog post can carry its place in its front matter instead:

    shelf: bathroom | Turning a tub into a shower | Sizes, permits and inspections in Massachusetts.

A page is addressed the way it is linked: "grab-bars.html", "guides/medication-list/". It is live when
it carries no noindex tag, which is how a page waiting to publish and a post dated ahead are marked.
"""
import html
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / "tools" / "topics.json"
SKIP_DIRS = {".git", ".github", "assets", "tools", "worker", "node_modules", "_posts", "_data"}
NOINDEX = re.compile(r'<meta[^>]+name="robots"[^>]*content="[^"]*noindex', re.I)
GUIDE_TAG = re.compile(r'<meta name="nl-guide" content="([^"|]+)\|([^"|]+)\|([^"|]+)"')
SHELF_LINE = re.compile(r"^shelf:\s*(.+?)\s*$", re.M)


def file_of(page):
    return ROOT / (page + "index.html" if page == "" or page.endswith("/") else page)


def address_of(path):
    """The address of a file: guides/x/index.html is guides/x/."""
    rel = path.relative_to(ROOT).as_posix() if isinstance(path, Path) else path
    return rel[: -len("index.html")] if rel == "index.html" or rel.endswith("/index.html") else rel


@lru_cache(maxsize=None)
def is_live(page):
    path = file_of(page)
    return path.exists() and not NOINDEX.search(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def load():
    data = json.loads(MAP.read_text(encoding="utf-8"))
    shelves = {s["id"]: s for t in data["topics"] for s in t["shelves"]}
    listed = {p["page"] for s in shelves.values() for p in s["pages"]}
    for post in sorted((ROOT / "blog" / "_posts").glob("*.md")):
        head = post.read_text(encoding="utf-8").split("\n---", 1)[0]
        line = SHELF_LINE.search(head)
        page = f"blog/{post.stem}.html"
        if not line or page in listed:
            continue
        parts = [p.strip() for p in line.group(1).strip("\"'").split("|")]
        if len(parts) != 3 or not all(parts) or parts[0] not in shelves:
            continue  # problems() names the page, so one bad line never stops the menu
        shelves[parts[0]]["pages"].append({"page": page, "label": parts[1], "why": parts[2]})
    return data


def live_shelves(topic):
    """[(shelf, its live pages)], without the shelves that have none."""
    found = [(s, [p for p in s["pages"] if is_live(p["page"])]) for s in topic["shelves"]]
    return [(s, pages) for s, pages in found if pages]


def why(entry):
    """The line under a link: its own, or the sentence in the guide's nl-guide tag."""
    if entry.get("why"):
        return html.escape(entry["why"], quote=False)
    tag = GUIDE_TAG.search(file_of(entry["page"]).read_text(encoding="utf-8"))
    if not tag:
        raise SystemExit(f"{entry['page']}: no 'why' in tools/topics.json and no nl-guide tag")
    return tag.group(3).strip()


def place_of(page):
    """Where a page sits: (topic, shelf or None, its entry or None, the generated family's parent or "").
    (None, ...) for a page on no shelf. topic is "local" for the town help pages."""
    data = load()
    if page == data["local"]["page"]:
        return "local", None, data["local"], ""
    for topic in data["topics"]:
        if topic["start"]["page"] == page:
            return topic, None, topic["start"], ""
        for shelf in topic["shelves"]:
            for entry in shelf["pages"]:
                if entry["page"] == page:
                    return topic, shelf, entry, ""
    for start, family in data["families"].items():
        if family.get("parent") and page.startswith(start) and page != start:
            if family["topic"] == "local":
                return "local", None, None, family["parent"]
            topic = next(t for t in data["topics"] if t["key"] == family["topic"])
            shelf = next(s for s in topic["shelves"] if s["id"] == family["shelf"])
            return topic, shelf, None, family["parent"]
    return None, None, None, ""


def problems():
    """Every page has one place: missing, listed twice, or listed and not there."""
    data = load()
    listed = [t["start"]["page"] for t in data["topics"]] + [data["local"]["page"]]
    listed += [p["page"] for t in data["topics"] for s in t["shelves"] for p in s["pages"]]
    none = {address_of(p) for p in data["none"]}
    out = [f"tools/topics.json: {p} is listed twice" for p in sorted({p for p in listed if listed.count(p) > 1})]
    drafts = {f"blog/{p.stem}.html" for p in (ROOT / "blog" / "_posts").glob("*.md")}
    out += [f"tools/topics.json: {p} does not exist" for p in listed if not file_of(p).exists() and p not in drafts]
    families = tuple(k for k, f in data["families"].items() if f.get("parent"))
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if set(rel.parts[:-1]) & SKIP_DIRS:
            continue
        page = address_of(path)
        if page not in listed and page not in none and not page.startswith(families):
            out.append(f"{rel}: on no shelf; add it to tools/topics.json"
                       + (", or 'shelf: id | label | one line' to its front matter, the id from that file" if page.startswith("blog/") else ""))
    return out
