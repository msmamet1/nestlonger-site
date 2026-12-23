#!/usr/bin/env python3
"""Write each who-helps town's housing authority and transit authority, as the
state lists them, into its data file.

    python3 tools/fetch-housing-transit.py            # every who-helps/_data/*.json
    python3 tools/fetch-housing-transit.py plymouth   # one town

Run by hand at build time, not by CI (it needs pdftotext); commit the data
files it changes, then run tools/build-sitemap.py to render.

Housing: the Executive Office of Housing and Livable Communities' contact
listing (name, address, phone) and its unit counts by program (a PDF; the
column "State C. 667 (elderly)", dated in the column heads). A town the listing
leaves out gets "authority": null; an authority with no row in the unit file
gets "units": null and its page prints no number.

Rides: MassDOT's list of which transit authority serves which town. The RIDE's
towns come from its service area, with its partly served towns marked. The
RIDE's phone is the MBTA Mobility Center's, from the MBTA's own page.

Exits 1 when a page no longer reads the way this script expects, or when the
set of towns with no authority changes, so a changed list is noticed.
"""

import html
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "who-helps" / "_data"
CONTACTS = "https://www.mass.gov/info-details/local-housing-authority-contact-listing"
UNITS = "https://www.mass.gov/doc/local-housing-authority-unit-counts-by-program-listing/download"
TRANSIT = "https://www.mass.gov/info-details/public-transportation-in-massachusetts"
RIDE = {"name": "The RIDE", "phone": "(617) 337-2727", "phone_for": "MBTA Mobility Center",
        "url": "https://www.mbta.com/accessibility/the-ride/how-apply-the-ride"}
# What the lists said on 2026-12-23; a difference is printed and fails the run until it is checked and changed here.
NO_AUTHORITY = {"boxborough", "dover", "harvard", "lakeville", "lincoln", "sherborn"}
NO_UNITS = {"carlisle", "hanover"}
NO_TRANSIT = {"norwell"}


def get(url):
    """A plain request: mass.gov answers it, and refused a named agent (2026-12-22)."""
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def lines(url):
    t = get(url).decode("utf-8", "replace")
    t = re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t)).replace("\xa0", " ")
    return [re.sub(r"\s+", " ", x).strip() for x in t.split("\n") if x.strip()]


def fail(msg):
    sys.exit(f"fetch-housing-transit: {msg}")


def authorities():
    """Town name to {name, address, phone}, from the contact listing."""
    out, cur, body = {}, None, []
    rows = lines(CONTACTS)
    for x in rows:
        m = re.fullmatch(r"(.+?) Housing Authority", x)
        if m:
            cur, body = m.group(1), []
            continue
        if not cur:
            continue
        d = re.sub(r"\D", "", x)
        if len(d) == 10 and re.fullmatch(r"[\d\s().-]+", x):
            address = ", ".join(re.sub(r"[.,]+$", "", b) for b in body)
            address = re.sub(r"\s*[.,]+, MA ", ", MA ", address)
            address = re.sub(r"P\. ?O\. Box", "P.O. Box", address).replace("No. Dighton", "North Dighton")
            out[cur] = {"name": f"{cur} Housing Authority", "address": address, "phone": f"({d[:3]}) {d[3:6]}-{d[6:]}"}
            cur = None
        else:
            body.append(x)
    if len(out) < 200:
        fail(f"only {len(out)} housing authorities read; the listing's layout changed")
    return out


def unit_counts():
    """Community in capitals to its State C. 667 (elderly) units, and the date of the state counts."""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(get(UNITS))
        f.flush()
        text = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, check=True).stdout
    if not re.search(r"State C\. 200\s+State C\. 667", text):
        fail("the unit count file's first two columns are no longer C. 200 and C. 667")
    m = re.search(r"\((\d+)/(\d+)/(\d\d)\)", text)
    date = f"20{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    out = {}
    for x in text.splitlines():
        c = re.split(r"\s{2,}", x.strip())
        if len(c) == 9 and all(re.fullmatch(r"[\d,]+", v) for v in c[2:]):
            out[c[1]] = int(c[3].replace(",", ""))
    if len(out) < 200:
        fail(f"only {len(out)} rows read from the unit count file")
    return date, out


def transit():
    """Town name to the services that list it, and the list's own date."""
    rows = lines(TRANSIT)
    text = "\n".join(rows)
    m = re.search(r"\(updated ([A-Z][a-z]+ \d{1,2}, \d{4})\)", text)
    area = re.search(r"Service area\s*-\s*([^\n]+)", text)
    part = re.search(r"partial RIDE coverage is available in ([^\n]+)", text)
    if not (m and area and part):
        fail("the transit page's date or The RIDE's service area is not where it was")
    names = lambda s: [re.sub(r"^and ", "", x.strip()) for x in s.split(",")]
    out = {}
    for t in names(part.group(1)):
        out.setdefault(t, []).append(RIDE | {"part": True})
    for t in names(area.group(1)):
        out[t] = [RIDE] + [x for x in out.get(t, []) if x["name"] != "The RIDE"]
    n = 0
    for i, x in enumerate(rows):
        a = re.fullmatch(r"(.+ (?:Authority|Administration)) \((\w+)\)", x)
        if not a:
            continue
        block = rows[i + 1:i + 6]
        phones = [(re.search(r"\(\d{3}\) \d{3}-\d{4}", b), b) for b in block]
        phones = [(p.group(0), b) for p, b in phones if p]
        towns = next((b for b in block if b.count(",") >= 3 or b == "Nantucket"), None)
        if not towns or not (phones or a.group(2) == "WRTA"):
            fail(f"{a.group(1)}: no phone or member towns read")
        n += 1
        if not phones:
            continue
        phone, label = next((p for p in phones if "paratransit" in p[1]), phones[0])
        s = {"name": a.group(1), "short": a.group(2), "phone": phone, "url": f"https://{block[0].removeprefix('www.')}/"}
        if "paratransit" in label:
            s["phone_for"] = "paratransit"
        for t in names(towns):
            out.setdefault(re.sub(r" \(.*", "", t), []).append(s)
    if n != 15:
        fail(f"{n} regional transit authorities read, not 15")
    return datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat(), out


def main():
    only = set(sys.argv[1:])
    read = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    offices = authorities()
    units_date, units = unit_counts()
    list_date, rides = transit()
    changed = []
    for p in sorted(DATA.glob("*.json")):
        if only and p.stem not in only:
            continue
        t = json.loads(p.read_text())
        name, slug = t["name"], t["slug"]
        a, u, r = offices.get(name), units.get(name.upper()), rides.get(name, [])
        for missing, known, what in ((not a, NO_AUTHORITY, "housing authority"), (bool(a) and not u, NO_UNITS, "unit count"),
                                     (not r, NO_TRANSIT, "transit authority")):
            if missing != (slug in known):
                changed.append(f"{slug}: {what} {'missing' if missing else 'now listed'}")
        t["housing"] = {"read": read, "authority": a, "units": u if a and u else None, "units_date": units_date}
        t["transit"] = {"read": read, "list_date": list_date, "services": r}
        p.write_text(json.dumps(t, indent=2, ensure_ascii=False) + "\n")
        print(f"{slug}: {a and a['address']} | {a and a['phone']} | {u} | "
              + ", ".join(s["name"] + (" in part" if s.get("part") else "") + " " + s["phone"] for s in r))
    if changed:
        fail("check these against the state's pages: " + "; ".join(changed))


if __name__ == "__main__":
    main()
