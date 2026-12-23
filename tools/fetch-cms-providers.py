#!/usr/bin/env python3
"""Write the Medicare-certified home health agencies serving each who-helps town
into its data file, from the CMS Provider Data Catalog.

    python3 tools/fetch-cms-providers.py            # every who-helps/_data/*.json
    python3 tools/fetch-cms-providers.py plymouth   # one town
    python3 tools/fetch-cms-providers.py --nursing-homes-only   # leave the agencies and hospices as they are

Run by hand at build time, not by CI; commit the data files it changes, then
run tools/build-who-helps-towns.py (or tools/build-sitemap.py) to render.

Sources (public, no key):
- Home Health Care - Zip Codes (m5eg-upu5): which agency (CCN) serves which ZIP.
- Home Health Care Agencies (6jpm-sxkc): name, office, phone, services offered
  and the quality of patient care star rating, for each CCN.
Both through https://data.cms.gov/provider-data/api/1/datastore/query/<id>/0.

ZIP codes for a town: the "zips" already in its home_health block, or, when
there are none, every 2020 Census ZIP Code Tabulation Area that covers at least
10 percent of the town's land, from the Census 2020 ZCTA to county subdivision
relationship file. A ZCTA that only clips the town's edge is left out, so a
neighbouring city's agencies are not listed as serving the town.

Hospices the same way, from Hospice - Zip Data (95rg-2usp) and Hospice -
General Information (yc9t-dgbk): name, office city and phone only.

Nursing homes from Provider Information (4pq5-n9py), on the COO's terms of
2026-12-23: every home whose CMS address names the town exactly, with its
phone, certified beds, overall star rating or CMS's reason for none, special
focus status and abuse icon. A town with none gets no "nursing_homes" block.
Refresh them with the rest: an old rating or flag is unfair to the home or the
family.

Office towns from the ZIP code CMS lists: CMS spells some office towns its own
way (one MA agency's city reads "Peadoby"). Each agency's and hospice's office
town is the CMS spelling when it is a city or town name in the state's
Councils on Aging map data (the source the who-helps pages already cite); otherwise the
town that data gives for the office's ZIP code; otherwise the CMS spelling.

Writes, per town, "home_health": {"read", "dataset_modified", "zips", "agencies"}
and "hospice": {"read", "dataset_modified", "zips", "hospices"}, and, where the
town has one, "nursing_homes": {"read", "dataset_modified", "homes"}.
Names and cities are converted from the CMS capitals to title case; every
other value is as CMS publishes it. Standard library only.
"""

import json
import re
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "who-helps" / "_data"
API = "https://data.cms.gov/provider-data/api/1"
ZIPS, AGENCIES = "m5eg-upu5", "6jpm-sxkc"
HOSPICE_ZIPS, HOSPICES = "95rg-2usp", "yc9t-dgbk"
NURSING_HOMES = "4pq5-n9py"
CENSUS = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_cousub20_natl.txt"
MIN_LAND_SHARE = 0.10
COA = ("https://arcgisserver.digital.mass.gov/arcgisserver/rest/services/AGOL/Councils_on_Aging/"
       "MapServer/0/query?where=1%3D1&outFields=CITY,ZIP,REGION_SERVED&returnGeometry=false&f=json")
UA = "nestlonger-site-build/1.0 (static site data fetch)"

SERVICES = [
    ("offers_nursing_care_services", "nursing"),
    ("offers_physical_therapy_services", "physical therapy"),
    ("offers_occupational_therapy_services", "occupational therapy"),
    ("offers_speech_pathology_services", "speech therapy"),
    ("offers_medical_social_services", "medical social services"),
    ("offers_home_health_aide_services", "home health aides"),
]
KEEP_UPPER = {"VNA", "LLC", "ABP", "CROI", "MA", "HHA", "II", "III", "T", "N", "BAYADA", "USA"}
SMALL = {"of", "and", "the", "an", "a", "at", "for", "in"}
BRANDS = {"ACCENTCARE": "AccentCare", "CENTERWELL": "CenterWell", "SENIORLIFE": "SeniorLife",
          "HOMECARE": "HomeCare"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def query(dataset, prop, value, fields=None):
    rows, offset = [], 0
    while True:
        q = {"limit": 500, "offset": offset, "schema": "false", "keys": "true",
             "conditions[0][property]": prop, "conditions[0][value]": value}
        for i, f in enumerate(fields or []):
            q[f"properties[{i}]"] = f
        d = json.loads(get(f"{API}/datastore/query/{dataset}/0?{urllib.parse.urlencode(q)}"))
        rows += d["results"]
        offset += 500
        if offset >= d["count"]:
            return rows


def modified(dataset):
    return json.loads(get(f"{API}/metastore/schemas/dataset/items/{dataset}"))["modified"]


def title(s):
    s = re.sub(r"\s+,", ",", s.strip())
    out = []
    for i, w in enumerate(s.split()):
        core = w.strip(",.")
        tail = w[len(core):] if w.startswith(core) else ""
        if core in BRANDS:
            t = BRANDS[core]
        elif core in KEEP_UPPER or core == "&":
            t = core
        elif "&" in core:
            t = " & ".join(p.capitalize() for p in core.split("&"))
        elif core == "INC":
            t = "Inc"
        elif i and core.lower() in SMALL:
            t = core.lower()
        else:
            t = "-".join(p.capitalize() for p in core.split("-"))
        out.append(t + tail)
    return " ".join(out)


def phone(d):
    d = re.sub(r"\D", "", d)
    return f"({d[:3]}) {d[3:6]}-{d[6:]}" if len(d) == 10 else ""


_census = None


def zip_towns():
    """ZIP code to town name, from the state's Councils on Aging map data; ZIPs
    that the data gives more than one town for are left out."""
    seen, names = {}, set()
    for f in json.loads(get(COA))["features"]:
        a = f["attributes"]
        z, c = str(a.get("ZIP") or "").strip()[:5].zfill(5), (a.get("CITY") or "").strip()
        names |= {title(n.strip().upper()) for n in (c, a.get("REGION_SERVED") or "") if n.strip()}
        if z.strip("0") and c:
            seen.setdefault(z, set()).add(title(c.upper()))
    return {z: next(iter(c)) for z, c in seen.items() if len(c) == 1}, names


def office_town(r, towns):
    zips, names = towns
    cms = title(r["citytown"])
    return cms if cms in names else zips.get(str(r.get("zip_code") or "")[:5]) or cms


def census_zips(town):
    """ZCTAs covering at least MIN_LAND_SHARE of the Massachusetts town's land."""
    global _census
    if _census is None:
        with tempfile.NamedTemporaryFile(suffix=".txt") as f:
            f.write(get(CENSUS))
            f.flush()
            _census = Path(f.name).read_text(encoding="utf-8-sig").splitlines()
    parts, total = {}, 0
    for line in _census:
        c = line.split("|")
        names = (f"{town} town", f"{town} city", f"Town of {town} city", f"{town} Town city")
        if len(c) < 17 or not c[9].startswith("25") or c[10] not in names:
            continue
        total = int(c[11])
        if c[1]:
            parts[c[1]] = parts.get(c[1], 0) + int(c[16])
    if not total:
        sys.exit(f"{town}: no Census county subdivision found")
    return sorted(z for z, a in parts.items() if a / total >= MIN_LAND_SHARE)


def nursing_homes(town, rows):
    """The homes whose CMS address names this town exactly ("BEDFORD" is not "NEW BEDFORD"), alphabetical."""
    homes = []
    for r in rows:
        if r["citytown"].strip().lower() != town.lower():
            continue
        name = r["provider_name"].strip()
        name = title(name) if name.isupper() else name
        homes.append({
            "ccn": r["cms_certification_number_ccn"],
            "name": re.sub(r", in$", ", Inc", name, flags=re.I),  # CMS cuts long names short
            "phone": phone(r["telephone_number"]),
            "beds": int(r["number_of_certified_beds"]),
            "star": r["overall_rating"].strip() or None,
            "star_footnote": r["overall_rating_footnote"].strip() or None,
            "special_focus": r["special_focus_status"].strip() or None,
            "abuse_icon": r["abuse_icon"].strip() == "Y",
        })
    return sorted(homes, key=lambda h: h["name"].lower())


def write_nursing_homes(files, read):
    mod, rows = modified(NURSING_HOMES), query(NURSING_HOMES, "state", "MA")
    if len(rows) < 200:
        sys.exit(f"only {len(rows)} Massachusetts nursing homes read; check dataset {NURSING_HOMES}")
    for p in files:
        t = json.loads(p.read_text())
        homes = nursing_homes(t["name"], rows)
        t.pop("nursing_homes", None)
        if homes:
            t["nursing_homes"] = {"read": read, "dataset_modified": mod, "homes": homes}
            print(f"{t['slug']}: " + "; ".join(f"{h['name']} {h['beds']} beds, {h['star'] or 'no rating'}"
                  + (f", {h['special_focus']}" if h["special_focus"] else "") + (", abuse icon" if h["abuse_icon"] else "") for h in homes))
        p.write_text(json.dumps(t, indent=2, ensure_ascii=False) + "\n")


def main():
    args = sys.argv[1:]
    nursing_only = "--nursing-homes-only" in args
    only = {a for a in args if not a.startswith("--")}
    files = [p for p in sorted(DATA.glob("*.json")) if not only or p.stem in only]
    read = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    write_nursing_homes(files, read)
    if nursing_only:
        return
    mod = max(modified(ZIPS), modified(AGENCIES))
    ma = {r["cms_certification_number_ccn"]: r for r in query(AGENCIES, "state", "MA")}
    hmod = max(modified(HOSPICE_ZIPS), modified(HOSPICES))
    hma = {r["cms_certification_number_ccn"]: r for r in query(HOSPICES, "state", "MA")}
    towns = zip_towns()
    for p in files:
        t = json.loads(p.read_text())
        zips = (t.get("home_health") or {}).get("zips") or census_zips(t["name"])
        ccns = set()
        for z in zips:
            ccns |= {r["cms_certification_number_ccn"] for r in query(ZIPS, "zip_code", z)}
        agencies = []
        for c in sorted(ccns):
            r = ma.get(c)
            if r is None:
                rows = query(AGENCIES, "cms_certification_number_ccn", c)
                if not rows:
                    print(f"  {t['slug']}: CCN {c} serves {zips} but has no agency row; left out")
                    continue
                r = ma[c] = rows[0]
            star = r["quality_of_patient_care_star_rating"].strip()
            agencies.append({
                "ccn": c,
                "name": title(r["provider_name"]),
                "city": office_town(r, towns),
                "state": r["state"],
                "phone": phone(r["telephone_number"]),
                "services": [label for k, label in SERVICES if r.get(k) == "Yes"],
                "star": star if star not in ("", "-") else None,
                "star_note": None if star not in ("", "-") else r["footnote_for_quality_of_patient_care_star_rating"].strip(),
            })
        agencies.sort(key=lambda a: (a["name"].lower(), a["city"].lower()))
        t["home_health"] = {"read": read, "dataset_modified": mod, "zips": zips, "agencies": agencies}
        hccns = set()
        for z in zips:
            hccns |= {r["cms_certification_number_ccn"] for r in query(HOSPICE_ZIPS, "zip_code", z)}
        hospices = []
        for c in sorted(hccns):
            r = hma.get(c)
            if r is None:
                rows = query(HOSPICES, "cms_certification_number_ccn", c)
                if not rows:
                    print(f"  {t['slug']}: hospice CCN {c} serves {zips} but has no hospice row; left out")
                    continue
                r = hma[c] = rows[0]
            hospices.append({"ccn": c, "name": title(r["facility_name"]), "city": office_town(r, towns),
                             "state": r["state"], "phone": phone(r["telephone_number"])})
        hospices.sort(key=lambda a: (a["name"].lower(), a["city"].lower()))
        t["hospice"] = {"read": read, "dataset_modified": hmod, "zips": zips, "hospices": hospices}
        p.write_text(json.dumps(t, indent=2, ensure_ascii=False) + "\n")
        print(f"{t['slug']}: ZIP {', '.join(zips)}, {len(ccns)} home health CCNs, {len(agencies)} agencies; "
              f"{len(hccns)} hospice CCNs, {len(hospices)} hospices written")


if __name__ == "__main__":
    main()
