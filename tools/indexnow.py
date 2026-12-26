#!/usr/bin/env python3
"""Tell IndexNow (Bing, Yandex and the engines that share it) which live URLs changed.

Usage:
  python3 tools/indexnow.py FILE [FILE ...]   repo paths that changed in a deploy
  python3 tools/indexnow.py --all             every URL in sitemap.xml
  add --dry-run to print the URLs without sending

A page whose only difference is in its header, its footer or the shared scripts is left out:
a new menu is written on every page, and is not a change to any of them. The old copy is read
from the commit named in --since REF or the BEFORE variable the workflow sets.

Only URLs listed in sitemap.xml are sent, so noindex pages, drafts, the 404 page
and repo files never go out. The key file at the repo root (<key>.txt, holding
the key) proves the site owns the submission; it must stay served.
"""
import glob
import json
import os
import re
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = "www.nestlonger.com"
BASE = f"https://{HOST}/"
ENDPOINT = "https://api.indexnow.org/indexnow"


def key():
    for path in glob.glob(os.path.join(ROOT, "*.txt")):
        name = os.path.basename(path)[:-4]
        if re.fullmatch(r"[0-9a-f]{32}", name):
            with open(path) as f:
                if f.read().strip() == name:
                    return name
    sys.exit("indexnow: no key file found at the repo root")


def sitemap_urls():
    with open(os.path.join(ROOT, "sitemap.xml")) as f:
        return re.findall(r"<loc>([^<]+)</loc>", f.read())


SHARED = re.compile(r'<header class="nl-nav">.*?</header>|<footer class="nl-footer">.*?</footer>'
                    r'|<script id="nl-(?:menu|cta-track|src)">.*?</script>|(?<=styles\.css)\?v=[0-9a-f]+'
                    # the trail above the title, the label it replaced, and the same steps in the breadcrumb data
                    r'|<nav class="nl-trail".*?</nav>|<div class="nl-eyebrow">.*?</div>'
                    r'|"itemListElement": \[[^\[\]]*"ListItem"[^\[\]]*\]', re.S)


def only_shared(path, since):
    """True when the page says the same as at that commit outside the parts every page shares."""
    path = path.strip()
    if not since or not path.endswith(".html"):
        return False
    old = subprocess.run(["git", "show", f"{since}:{path}"], cwd=ROOT, capture_output=True, text=True)
    full = os.path.join(ROOT, path)
    if old.returncode or not os.path.exists(full):
        return False
    with open(full, encoding="utf-8") as f:
        new = f.read()
    plain = lambda text: re.sub(r"\s+", " ", SHARED.sub("", text))
    return plain(old.stdout) == plain(new)


def url_for(path):
    path = path.strip().lstrip("./")
    m = re.fullmatch(r"towns/_data/([a-z0-9-]+)\.json", path)
    if m:
        path = f"towns/{m.group(1)}.html"
    m = re.fullmatch(r"blog/_posts/([a-z0-9-]+)\.md", path)
    if m:
        path = f"blog/{m.group(1)}.html"
    if not path.endswith(".html"):
        return None
    if path == "index.html":
        return BASE
    if path.endswith("/index.html"):
        return BASE + path[: -len("index.html")]
    return BASE + path


def main(argv):
    dry = "--dry-run" in argv
    args = [a for a in argv if a != "--dry-run"]
    since = os.environ.get("BEFORE", "")
    if "--since" in args:
        at = args.index("--since")
        since = args[at + 1]
        del args[at:at + 2]
    listed = sitemap_urls()
    if args == ["--all"]:
        urls = listed
    else:
        allowed = set(listed)
        wanted = {url_for(a) for a in args if not only_shared(a, since)}
        urls = sorted(u for u in wanted if u in allowed)
    if not urls:
        print("indexnow: no sitemap URLs changed, nothing to send")
        return 0
    k = key()
    print(f"indexnow: {len(urls)} URL(s)")
    for u in urls:
        print("  " + u)
    if dry:
        return 0
    body = json.dumps({
        "host": HOST,
        "key": k,
        "keyLocation": f"{BASE}{k}.txt",
        "urlList": urls,
    }).encode()
    req = urllib.request.Request(
        ENDPOINT, data=body, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8",
                 "User-Agent": "nestlonger-site-indexnow/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"indexnow: HTTP {r.status}")
            return 0
    except urllib.error.HTTPError as e:
        print(f"::warning::indexnow: HTTP {e.code} {e.read()[:300]!r}")
        return 0 if e.code in (200, 202) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
