#!/usr/bin/env python3
"""Monthly check of the state's ADU tracker for new survey figures.

    python3 tools/check-adu-tracker.py           # report only, writes nothing
    python3 tools/check-adu-tracker.py --apply   # rewrite the data file if the tracker moved
    python3 tools/check-adu-tracker.py --reread  # rewrite the data file from the CSV already cited

Reads the "Last updated" date on the Executive Office of Housing and Livable
Communities' ADU tracker page and compares it with TRACKER_UPDATED in
tools/build-permits.py.

- Same date: prints "unchanged" and exits 0. Nothing is written, so no page,
  sitemap lastmod or IndexNow submission changes.
- Newer date: prints the new date and CSV link and exits 2. With --apply it also
  downloads the CSV, rewrites adu-permits/_data/places.json from it (all 351
  cities and towns, figures copied, never computed), and sets CSV_URL, CHECKED
  and TRACKER_UPDATED in build-permits.py. The statewide lines (STATE) and the press release
  sources are not in the CSV: re-read them from the tracker and the new press
  release by hand before pushing. Then run tools/build-sitemap.py and the checks.

The tracker answers a plain request; a browser User-Agent got 403 (2026-12-13).
Standard library only.
"""

import csv
import io
import json
import re
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PERMITS = ROOT / "tools" / "build-permits.py"
PLACES = ROOT / "adu-permits" / "_data" / "places.json"
MUNICIPALITIES = 351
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
    return None if x.strip() == "" else int(x)


def rows_from_csv(data):
    """One row per city or town in the state's file, figures copied, never computed."""
    out = []
    for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        name = r["muni_name"].strip()
        y25, y26 = S25.get(r["Source_25"]), S26.get(r["Source_26"])
        if y25 is None or y26 is None:
            sys.exit(f"check-adu-tracker: {name} has an unknown source value; the CSV layout changed, update by hand")
        out.append({"name": name, "apps": num(r["Submitted_Total"]), "appr": num(r["Approved_Total"]),
                    "det": num(r["Approved_Detached_Total"]), "att": num(r["Approved_Attached_Total"]),
                    "coo": num(r["CoO_Total"]), "y25": y25, "y26": y26, "a25": num(r["Submitted_25"]),
                    "p25": num(r["Approved_25"]), "a26": num(r["Submitted_26"]), "p26": num(r["Approved_26"])})
    if len(out) != MUNICIPALITIES:
        sys.exit(f"check-adu-tracker: {len(out)} rows, expected {MUNICIPALITIES}; the CSV layout changed, update by hand")
    return out


def write_places(url, rows, read):
    lines = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in rows)
    PLACES.write_text(f'{{"csv": {json.dumps(url)}, "read": "{read}", "places": [\n{lines}\n]}}\n')


def main():
    apply = "--apply" in sys.argv[1:]
    src = PERMITS.read_text()
    if "--reread" in sys.argv[1:]:
        url = re.search(r'^CSV_URL = "([^"]+)"', src, re.M).group(1)
        rows = rows_from_csv(get(url))
        write_places(url, rows, date.today().isoformat())
        print(f"wrote {len(rows)} places to {PLACES.relative_to(ROOT)}")
        return 0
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
    rows = rows_from_csv(get(links[0]))
    write_places(links[0], rows, date.today().isoformat())
    src = re.sub(r'^CSV_URL = "[^"]*"', f'CSV_URL = "{links[0]}"', src, flags=re.M)
    src = re.sub(r'^CHECKED = "[^"]*"', f'CHECKED = "{date.today().isoformat()}"', src, flags=re.M)
    src = re.sub(r'^TRACKER_UPDATED = "[^"]*"', f'TRACKER_UPDATED = "{updated.isoformat()}"', src, flags=re.M)
    PERMITS.write_text(src)
    print(f"rewrote {len(rows)} places in {PLACES.relative_to(ROOT)}. Now re-read STATE and the press release sources by hand, "
          "fix the CSV source name and temporalCoverage if the period changed, then run tools/build-sitemap.py and the checks.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
