#!/usr/bin/env python3
"""Write the state-licensed adult day health programs near each who-helps town,
and the certified assisted living residences in it, into its data file.

    python3 tools/fetch-state-care-lists.py            # every who-helps/_data/*.json
    python3 tools/fetch-state-care-lists.py plymouth   # one town

Run by hand at build time, not by CI (it needs openpyxl); commit the data files
it changes, then run tools/build-sitemap.py to render. Both lists are state
xlsx files, replaced now and then: check DPH_LIST and ALR_LIST still point at
the current ones before a refresh.

Adult day health: the Department of Public Health's list of licensed or
certified health care facilities, rows of type "Adult Day Health" only. A page
shows every program in the town, then the nearest others until there are
SHOWN, nearest first. Distance is a straight line between Census ZIP code area
centers, from the ZIP of the town's Council on Aging. A program whose ZIP has no Census area (a
post office box ZIP) has no distance, so it shows only on its own town's page.

Assisted living: the Executive Office of Aging & Independence's list of
certified residences, rows whose city is the town, alphabetical. A town with
none gets no "assisted_living" block and its page says nothing.

Writes "adult_day": {"read", "list_date", "zip", "programs"} and
"assisted_living": {"read", "list_date", "residences"}. Names in capitals are
set in title case; every other value is as the state lists it.
"""

import importlib.util
import io
import json
import math
import re
import sys
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "who-helps" / "_data"
DPH_LIST = "https://www.mass.gov/doc/list-of-health-care-facilities-licensed-or-certified-by-the-division/download"
ALR_LIST = "https://www.mass.gov/doc/list-of-certified-assisted-living-residences-as-of-december-2026/download"
CENTERS = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_zcta_national.zip"
SHOWN = 5

_spec = importlib.util.spec_from_file_location("fetch_cms", ROOT / "tools" / "fetch-cms-providers.py")
cms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cms)
ACRONYMS = {"ADH", "ADHC", "CHD", "RN", "RMG", "SMEC", "DH"}


def program_name(s):
    """Title case from the list's capitals, keeping its abbreviations."""
    s = cms.title(s.replace("/", " / "))
    words = [w.upper() if re.sub(r"\W", "", w).upper() in ACRONYMS else w for w in s.split()]
    words = [w.replace("(the)", "(The)") for w in words]
    return " ".join(w[:1].upper() + w[1:] if i and words[i - 1] == "/" else w for i, w in enumerate(words))


def phone(s):
    d = re.sub(r"\D", "", str(s or ""))
    return cms.phone(d[1:] if len(d) == 11 and d[0] == "1" else d)


def get(url):
    """A plain request, as tools/check-adu-tracker.py makes: mass.gov answers it, and refused a named agent (2026-12-22)."""
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def rows(url):
    book = openpyxl.load_workbook(io.BytesIO(get(url)), read_only=True)
    return [r for r in book[book.sheetnames[0]].iter_rows(values_only=True) if any(r)]


def adult_day_programs():
    table = rows(DPH_LIST)
    dated = [r[0] for r in table[:10] if isinstance(r[0], datetime)]
    if len(dated) != 1:
        sys.exit("fetch-state-care-lists: no single date at the top of the DPH list; check its layout")
    programs = []
    for r in table:
        if r[0] != "Adult Day Health":
            continue
        capacity = str(r[8]).strip()
        if not capacity.isdigit():
            sys.exit(f"fetch-state-care-lists: {r[2]} has capacity {capacity!r}; check the list's columns")
        programs.append({"id": r[1], "name": program_name(r[2]), "town": cms.title(r[4]), "zip": str(r[5]).strip()[:5],
                         "phone": phone(r[6]), "capacity": int(capacity)})
    if not programs:
        sys.exit("fetch-state-care-lists: no Adult Day Health rows; check the list's layout")
    return dated[0].date().isoformat(), programs


def residences():
    table = rows(ALR_LIST)
    m = re.search(r"as of ([A-Z][a-z]+ \d{1,2}, \d{4})", str(table[0][0]))
    if not m or table[1][0] != "ALR Name":
        sys.exit("fetch-state-care-lists: the assisted living list's heading changed; check its layout")
    out = [{"name": r[0].strip(), "city": r[3].strip(), "phone": phone(r[4]), "units": int(r[5]), "special_care": int(r[7] or 0)}
           for r in table[2:] if r[1] == "Certified"]
    return datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat(), out


def zip_centers():
    with zipfile.ZipFile(io.BytesIO(get(CENTERS))) as z:
        lines = z.read(z.namelist()[0]).decode("utf-8-sig").splitlines()
    sep = "|" if "|" in lines[0] else "\t"
    head = [h.strip() for h in lines[0].split(sep)]
    code, lat, lon = head.index("GEOID"), head.index("INTPTLAT"), head.index("INTPTLONG")
    split = (line.split(sep) for line in lines[1:])
    return {c[code].strip(): (float(c[lat]), float(c[lon])) for c in split}


def miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def near(town, home, programs, centers):
    """Every program in the town, then the nearest others up to SHOWN in all."""
    same = lambda p: p["town"].lower() == town.lower()
    entry = lambda p, d: {k: p[k] for k in ("id", "name", "town", "phone", "capacity")} | {"miles": d}
    local = [entry(p, 0) for p in sorted((p for p in programs if same(p)), key=lambda p: p["name"].lower())]
    others = sorted(((miles(centers[home], centers[p["zip"]]), p["name"].lower(), p) for p in programs
                     if not same(p) and p["zip"] in centers), key=lambda x: x[:2])
    return local + [entry(p, round(d, 1)) for d, _, p in others[:max(0, SHOWN - len(local))]]


def main():
    only = set(sys.argv[1:])
    read = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    day_date, programs = adult_day_programs()
    alr_date, homes = residences()
    centers = zip_centers()
    for p in sorted(DATA.glob("*.json")):
        if only and p.stem not in only:
            continue
        t = json.loads(p.read_text())
        home = t["coa"]["address"].split()[-1]
        shown = near(t["name"], home, programs, centers)
        t["adult_day"] = {"read": read, "list_date": day_date, "zip": home, "programs": shown}
        here = sorted((h for h in homes if h["city"].lower() == t["name"].lower()), key=lambda h: h["name"].lower())
        t.pop("assisted_living", None)
        if here:
            t["assisted_living"] = {"read": read, "list_date": alr_date,
                                    "residences": [{k: v for k, v in h.items() if k != "city"} for h in here]}
        p.write_text(json.dumps(t, indent=2, ensure_ascii=False) + "\n")
        first = shown[0]
        print(f"{t['slug']}: ZIP {home}, {sum(not x['miles'] for x in shown)} in town, nearest {first['town']} {first['miles']}; "
              f"{len(here)} assisted living")


if __name__ == "__main__":
    main()
