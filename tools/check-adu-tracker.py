#!/usr/bin/env python3
"""Monthly check of the state's ADU tracker for new survey figures.

    python3 tools/check-adu-tracker.py           # report only, writes nothing
    python3 tools/check-adu-tracker.py --apply   # rewrite the town rows if the tracker moved

Reads the "Last updated" date on the Executive Office of Housing and Livable
Communities' ADU tracker page and compares it with TRACKER_UPDATED in
tools/build-permits.py.

- Same date: prints "unchanged" and exits 0. Nothing is written, so no page,
  sitemap lastmod or IndexNow submission changes.
- Newer date: prints the new date and CSV link and exits 2. With --apply it also
  downloads the CSV, rewrites every row between the TOWNS markers in
  build-permits.py from it (figures copied, never computed), and sets CSV_URL,
  CHECKED and TRACKER_UPDATED. The statewide lines (STATE) and the press release
  sources are not in the CSV: re-read them from the tracker and the new press
  release by hand before pushing. Then run tools/build-sitemap.py and the checks.

The tracker answers a plain request; a browser User-Agent got 403 (2026-12-13).
Standard library only.
"""

import csv
import io
import re
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PERMITS = ROOT / "tools" / "build-permits.py"
TRACKER = "https://www.mass.gov/info-details/accessory-dwelling-unit-tracker"
S25 = {"End-of-year": "full", "Mid-year": "half", "No response": "none"}
S26 = {"Mid-year": "half", "No response": "none"}


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def tracker():
    page = get(TRACKER).decode("utf-8", "replace")
    text = re.sub(r"<[^>]+>", " ", page)
    m = re.search(r"Last updated:\s*([A-Z][a-z]+ \d{1,2}, \d{4})", re.sub(r"\s+", " ", text))
    if not m:
        sys.exit("check-adu-tracker: no 'Last updated' date on the tracker page; read it by hand")
    updated = datetime.strptime(m.group(1), "%B %d, %Y").date()
    links = sorted(set(re.findall(r'href="([^"]*/files/csv/[^"]+\.csv)"', page)))
    links = [l if l.startswith("http") else "https://www.mass.gov" + l for l in links]
    return updated, links


def num(x):
    return "None" if x.strip() == "" else str(int(x))


def rows_from_csv(data, towns):
    by_name = {r["muni_name"]: r for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig")))}
    out = []
    for name, slug in towns:
        r = by_name.get(name)
        if r is None:
            sys.exit(f"check-adu-tracker: {name} is not in the new CSV; check its columns by hand")
        f = {k: num(r[c]) for k, c in [("apps", "Submitted_Total"), ("appr", "Approved_Total"),
                                       ("det", "Approved_Detached_Total"), ("att", "Approved_Attached_Total"),
                                       ("coo", "CoO_Total"), ("a25", "Submitted_25"), ("p25", "Approved_25"),
                                       ("a26", "Submitted_26"), ("p26", "Approved_26")]}
        y25, y26 = S25.get(r["Source_25"]), S26.get(r["Source_26"])
        if y25 is None or y26 is None:
            sys.exit(f"check-adu-tracker: {name} has an unknown source value; the CSV layout changed, update by hand")
        out.append(f'    {{"name": "{name}", "slug": "{slug}", "apps": {f["apps"]}, "appr": {f["appr"]}, "det": {f["det"]}, '
                   f'"att": {f["att"]}, "coo": {f["coo"]}, "y25": "{y25}", "y26": "{y26}", "a25": {f["a25"]}, '
                   f'"p25": {f["p25"]}, "a26": {f["a26"]}, "p26": {f["p26"]}}},')
    return out


def main():
    apply = "--apply" in sys.argv[1:]
    src = PERMITS.read_text()
    known = date.fromisoformat(re.search(r'^TRACKER_UPDATED = "([\d-]+)"', src, re.M).group(1))
    updated, links = tracker()
    if updated <= known:
        print(f"unchanged: tracker last updated {updated.isoformat()}, same as TRACKER_UPDATED")
        return 0
    print(f"NEW: tracker last updated {updated.isoformat()} (was {known.isoformat()}); CSV links: {', '.join(links) or 'none found'}")
    if not apply:
        return 2
    if len(links) != 1:
        sys.exit("check-adu-tracker: expected one CSV link on the tracker; pick it by hand")
    towns = re.findall(r'\{"name": "([^"]+)",\s*"slug": "([^"]+)"', src.split("# TOWNS:START")[1].split("# TOWNS:END")[0])
    rows = rows_from_csv(get(links[0]), towns)
    block = "# TOWNS:START (rewritten by tools/check-adu-tracker.py when the state publishes a new CSV)\nTOWNS = [\n" + "\n".join(rows) + "\n]\n# TOWNS:END"
    src = re.sub(r"# TOWNS:START.*?# TOWNS:END", lambda m: block, src, flags=re.S)
    src = re.sub(r'^CSV_URL = "[^"]*"', f'CSV_URL = "{links[0]}"', src, flags=re.M)
    src = re.sub(r'^CHECKED = "[^"]*"', f'CHECKED = "{date.today().isoformat()}"', src, flags=re.M)
    src = re.sub(r'^TRACKER_UPDATED = "[^"]*"', f'TRACKER_UPDATED = "{updated.isoformat()}"', src, flags=re.M)
    PERMITS.write_text(src)
    print(f"rewrote {len(rows)} town rows in tools/build-permits.py. Now re-read STATE and the press release sources by hand, "
          "fix the CSV source name and temporalCoverage if the period changed, then run tools/build-sitemap.py and the checks.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
