#!/usr/bin/env python3
"""Regenerate sitemap.xml from the HTML actually present in the repo.

Run after adding, renaming, or removing any page:

    python3 tools/build-sitemap.py

Pages are discovered, not listed by hand, so a new blog post cannot be
forgotten. Anything carrying <meta name="robots" content="noindex"> is skipped
automatically, which is why 404.html, thanks.html and any future-dated blog draft
stay out without needing to be special-cased. Blog post source lives in
blog/_posts/*.md (skipped via SKIP_DIRS) and is rendered to blog/<slug>.html by
tools/build-blog.py before this script runs.

Before discovering pages, this script also runs tools/build-towns.py,
tools/build-who-helps-towns.py and tools/build-planner.py, so the town pages,
/towns/, the who-helps town pages (from who-helps/_data/*.json, after the town
pages because they add a link to them) and /adu-planner/ are rendered on every
CI push. It also runs tools/build-permits.py,
which renders /adu-permits/ from the figures in that script, and last
tools/sync-shared-links.py, which keeps the product links in the nav and footer
the same on every page, tools/checked.py, which says on each page when its
sources were last read, then tools/build-search.py, which writes the site search
index from the finished pages. Then tools/page_dates.py says on which day each page's
own words last changed, which is its <lastmod>. A town piece is then the data file
alone. A failure in either generator is reported and does not stop the sitemap,
so a bad town file can never block a blog post from publishing.
"""

import re
import subprocess
import sys
from pathlib import Path

import page_dates

SITE = "https://www.nestlonger.com"
ROOT = Path(__file__).resolve().parent.parent

# Directories never worth crawling. blog/_posts holds the markdown SOURCE for
# posts (build-blog.py renders it to blog/<slug>.html); the leading underscore is
# convention, this entry makes the exclusion explicit.
SKIP_DIRS = {".git", "assets", "tools", "worker", "node_modules", ".github", "_posts"}

# changefreq / priority by path. First match wins; the rest fall through
# to the default.
RULES = [
    (r"^index\.html$",        "weekly",  "1.0", "/"),
    (r"^(grab-bars|adus|bathroom-safety|stairlifts-ramps|paying-for-it|in-home-care|paperwork)\.html$", "weekly",  "0.9", None),
    (r"^blog/index\.html$",   "weekly",  "0.7", "/blog/"),
    (r"^blog/.+\.html$",      "monthly", "0.7", None),
    (r"^partners\.html$",     "monthly", "0.7", None),
    (r"^partner-apply\.html$", "monthly", "0.6", None),
    (r"^about\.html$",        "monthly", "0.6", None),
    (r"^privacy\.html$",      "yearly",  "0.3", None),
    (r"^towns/index\.html$",  "monthly", "0.7", "/towns/"),
    (r"^towns/.+\.html$",     "monthly", "0.7", None),
    (r"^adu-planner/index\.html$", "monthly", "0.8", "/adu-planner/"),
    (r"^adu-permits/index\.html$", "monthly", "0.7", "/adu-permits/"),
    (r"^contractors/index\.html$", "monthly", "0.6", "/contractors/"),
    (r"^readiness/index\.html$", "monthly", "0.8", "/readiness/"),
    (r"^bathroom-check/index\.html$", "monthly", "0.7", "/bathroom-check/"),
    (r"^benefits-check/index\.html$", "monthly", "0.7", "/benefits-check/"),
    (r"^ramp-calculator/index\.html$", "monthly", "0.7", "/ramp-calculator/"),
    (r"^bathroom-measurements/index\.html$", "monthly", "0.7", "/bathroom-measurements/"),
    (r"^doorways/index\.html$", "monthly", "0.7", "/doorways/"),
    (r"^handrails/index\.html$", "monthly", "0.7", "/handrails/"),
    (r"^reach-and-counters/index\.html$", "monthly", "0.7", "/reach-and-counters/"),
    (r"^aging-in-place-modifications/index\.html$", "monthly", "0.7", "/aging-in-place-modifications/"),
    (r"^guides/([a-z-]+)/index\.html$", "monthly", "0.7", None),
    (r"^bed-rails/index\.html$", "monthly", "0.7", "/bed-rails/"),
]
DEFAULT = ("monthly", "0.5")

# A post's day is its article:modified_time. Every other page's is the day its own words last
# changed, which tools/page_dates.py works out and keeps in tools/page-dates.json.
MODIFIED = re.compile(
    r'<meta[^>]+property=["\']article:modified_time["\'][^>]*content=["\']([^"\']+)', re.I
)
BLOG_POST = re.compile(r"^blog/(?!index\.html$).+\.html$")


def discover():
    pages = []
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if set(rel.parts) & SKIP_DIRS:
            continue
        if page_dates.NOINDEX.search(path.read_text(encoding="utf-8", errors="ignore")):
            print(f"  skip (noindex): {rel}")
            continue
        pages.append(rel.as_posix())
    return pages


def days_for(pages):
    """{page: the day it last changed}."""
    posts = [p for p in pages if BLOG_POST.match(p)]
    days = page_dates.dates([p for p in pages if p not in posts])
    for rel in posts:
        m = MODIFIED.search((ROOT / rel).read_text(encoding="utf-8", errors="ignore"))
        days[rel] = m.group(1) if m else None
    return days


def entry(rel, lastmod):
    for pattern, freq, prio, override in RULES:
        if re.match(pattern, rel):
            return (override or f"/{rel.removesuffix('index.html')}"), freq, prio, lastmod
    # A directory page with no rule of its own is listed at its canonical folder URL
    # ("/who-helps/"), never as ".../index.html".
    if rel.endswith("/index.html"):
        return f"/{rel[:-len('index.html')]}", *DEFAULT, lastmod
    return f"/{rel}", *DEFAULT, lastmod


GENERATORS = ["build-towns.py", "build-who-helps-towns.py", "build-guides.py", "build-equipment.py", "build-planner.py", "build-permits.py", "sync-shared-links.py", "build-trail.py", "build-start-pages.py", "build-read-next.py", "build-family-todos.py", "build-page-links.py", "build-on-this-page.py", "checked.py", "build-share-tags.py", "build-search.py"]


def run_generators():
    for name in GENERATORS:
        script = ROOT / "tools" / name
        if not script.exists():
            continue
        result = subprocess.run([sys.executable, str(script)], cwd=ROOT)
        if result.returncode != 0:
            print(f"::error::{name} failed (exit {result.returncode}); its pages were not regenerated.")


def main():
    run_generators()
    pages = discover()
    if not pages:
        sys.exit("No indexable pages found — refusing to write an empty sitemap.")

    days = days_for(pages)
    entries = sorted(
        (entry(p, days[p]) for p in pages),
        key=lambda e: (-float(e[2]), e[0]),
    )

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, freq, prio, lastmod in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{SITE}{loc}</loc>")
        if lastmod:
            lines.append(f"    <lastmod>{lastmod}</lastmod>")
        lines.append(f"    <changefreq>{freq}</changefreq>")
        lines.append(f"    <priority>{prio}</priority>")
        lines.append("  </url>")
    lines += ["</urlset>", ""]

    out = ROOT / "sitemap.xml"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n  wrote {out.relative_to(ROOT)} with {len(entries)} URLs:")
    for loc, _, prio, lastmod in entries:
        stamp = f"  (lastmod {lastmod})" if lastmod else ""
        print(f"    {prio}  {loc}{stamp}")


if __name__ == "__main__":
    main()
