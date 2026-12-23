#!/usr/bin/env python3
"""Write who helps with bills and papers in each who-helps town into its data
file: the SHINE regional office, the agency that takes heating help
applications, the assessors' office with the age the town reported for the
clause 41C property tax exemption, and the Probate and Family Court.

    python3 tools/fetch-town-money-offices.py            # every who-helps/_data/*.json
    python3 tools/fetch-town-money-offices.py plymouth   # one town

Run by hand at build time, not by CI; commit the data files it changes, then
run tools/build-sitemap.py to render.

SHINE: the state's "Towns by SHINE regional office" file. Its name changes with
each revision, so a 404 means finding the new one on mass.gov.

Heating help: the state's Cold Relief Brochure. Its agency and town lists are
pictures, so AGENCIES and HEAT below were read by eye from the EA (energy
assistance) column. The script stops when the brochure's bytes change: read the
new one, correct both tables, then change BROCHURE_SHA.

Property tax: the Division of Local Services report "Property Tax Exemption
Clauses Adopted", 50 towns a page. NO_AGE holds the towns whose age sits beside
a blank or zero amount, a gap in the report, so their pages send the family to
the assessors instead.

Assessors: the phone on the town's own page, read by hand into ASSESSORS. The
script reads each page again and prints any it cannot confirm.

Courts: each Probate and Family Court's page on mass.gov, which names the towns
or the county it serves.

Exits 1 when a town has no match in any list.
"""

import csv
import hashlib
import html
import http.cookiejar
import io
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "who-helps" / "_data"
SHINE = "https://www.mass.gov/files/csv/2026-12/towns-by-shine-regional-office-directory-Revised-November-2026_1--.csv"
BROCHURE = "https://www.mass.gov/doc/fy-2027-cold-relief-brochure/download"
BROCHURE_SHA = "d7c885311df7f53ced3df646ad99e83443fb5b5647fe4a95d5fdef860d9e8af3"
CLAUSES = "https://dls-gw.dor.state.ma.us/reports/"
NO_AGE = {"scituate", "weymouth"}

AGENCIES = {
    "6": ("CAPIC", "(617) 884-6130", ""),
    "7": ("Citizens for Citizens", "(508) 823-6346", "Taunton office"),
    "8": ("Community Teamwork", "(978) 459-6161", ""),
    "12": ("LEO", "(781) 581-7220", ""),
    "13": ("Making Opportunity Count", "(978) 342-4520", ""),
    "16": ("Quincy Community Action Programs", "(617) 479-8181", "ext. 301"),
    "18": ("Self Help", "(508) 588-5440", ""),
    "19": ("South Middlesex Opportunity Council", "(508) 620-2342", ""),
    "21": ("South Shore Community Action Council", "(508) 746-6707", ""),
}
HEAT = {
    "6": ["winthrop"],
    "7": ["dighton", "lakeville"],
    "8": ["bedford", "belmont", "carlisle"],
    "12": ["nahant", "wakefield"],
    "13": ["harvard"],
    "16": ["milton", "weymouth"],
    "18": ["hanson"],
    "19": ["acton", "bellingham", "boxborough", "concord", "dover", "hopkinton", "lincoln", "maynard", "medway",
           "natick", "sherborn", "sudbury", "upton", "wellesley"],
    "21": ["cohasset", "duxbury", "hanover", "hingham", "hull", "kingston", "norwell", "pembroke", "plymouth", "scituate"],
}

# Town: phone, extension, the town page it was read on (2026-12-23).
ASSESSORS = {
    "acton": ("(978) 929-6621", "", "https://www.actonma.gov/m/directory/department?did=10"),
    "bedford": ("(781) 275-0046", "", "https://www.bedfordma.gov/157/Board-of-Assessors"),
    "bellingham": ("(508) 657-2862", "", "https://www.bellinghamma.org/m/directory/department?did=18"),
    "belmont": ("(617) 993-2630", "", "https://belmont-ma.gov/166/Assessors-Office"),
    "boxborough": ("(978) 264-1721", "", "https://www.boxborough-ma.gov/m/directory/department?did=46"),
    "carlisle": ("(978) 369-0392", "", "https://www.carlislema.gov/162/Assessors"),
    "cohasset": ("(781) 383-4100", "5124", "http://cohassetma.org/DocumentCenter/View/4807/Income-and-Expense-Form-FY-2023"),
    "concord": ("(978) 318-3070", "", "https://www.concordma.gov/m/directory/department?did=74"),
    "dighton": ("(508) 669-6431", "8", "https://dighton-ma.gov/216/Assessing"),
    "dover": ("(508) 785-0032", "241", "https://www.doverma.gov/m/directory/department?did=7"),
    "duxbury": ("(781) 934-1100", "6010", "https://www.town.duxbury.ma.us/assessing-department/pages/assessors-gis-parcel-maps"),
    "hanover": ("(781) 826-6401", "", "https://www.hanover-ma.gov/assessing"),
    "hanson": ("(781) 293-5259", "1108", "https://www.hanson-ma.gov/board-assessors"),
    "harvard": ("(978) 456-4100", "315", "https://www.harvard-ma.gov/314/Assessors"),
    "hingham": ("(781) 741-1455", "", "https://www.hingham-ma.gov/m/directory/department?did=13"),
    "hopkinton": ("(508) 497-9720", "", "https://www.hopkintonma.gov/departments/finance/assessor.php"),
    "hull": ("(781) 925-2205", "", "https://www.town.hull.ma.us/m/directory/department?did=44"),
    "kingston": ("(781) 585-0509", "", "https://kingstonma.gov/157/Assessors"),
    "lakeville": ("(508) 946-8809", "", "https://www.lakevillema.org/221/Board-of-Assessors"),
    "lincoln": ("(781) 259-2611", "", "https://www.lincolntown.org/m/directory/department?did=8"),
    "maynard": ("(978) 897-1304", "", "https://www.townofmaynard-ma.gov/159/Assessors-Office"),
    "medway": ("(508) 533-3203", "", "https://medwayma.gov/departments/assessing-department/"),
    "milton": ("(617) 898-4863", "", "https://www.miltonma.gov/173/Assessors-Department"),
    "nahant": ("(781) 581-0212", "", "https://nahant.org/assessor/"),
    "natick": ("(508) 647-6420", "", "https://www.natickma.gov/303/Assessors"),
    "norwell": ("(781) 659-8014", "", "https://townofnorwell.net/departments/assessors/index.php"),
    "pembroke": ("(781) 293-2393", "", "https://www.pembroke-ma.gov/1756/Assessors-Department"),
    "plymouth": ("(508) 322-3430", "", "https://www.plymouth-ma.gov/m/directory/department?did=10"),
    "scituate": ("(781) 545-8712", "", "https://www.scituatema.gov/1233/Assessor"),
    "sherborn": ("(508) 651-7857", "", "https://www.sherbornma.org/160/Assessors-Office"),
    "sudbury": ("(978) 639-3393", "", "https://sudbury.ma.us/assessors/"),
    "upton": ("(508) 529-1002", "", "https://www.uptonma.gov/164/Board-of-Assessors"),
    "wakefield": ("(781) 246-6380", "", "https://www.wakefieldma.gov/281/Assessor"),
    "wellesley": ("(781) 431-1019", "2275", "https://wellesleyma.gov/157/Assessors-Office"),
    "weymouth": ("(781) 682-3677", "", "https://www.weymouth.ma.us/2027/Board-of-Assessors"),
    "winthrop": ("(617) 846-2716", "", "https://www.winthropma.gov/158/Assessing-Department"),
}

# Court: mass.gov page, the words before the phone that takes estate and guardianship calls, and, where the page
# names a county instead of its towns, this site's towns in that county.
COURTS = {
    "Bristol Probate and Family Court": ("bristol-probate-and-family-court", "Register's Office", ["dighton"]),
    "Essex Probate and Family Court": ("essex-probate-and-family-court", "Phone", ["nahant"]),
    "Middlesex Probate and Family Court North": ("middlesex-probate-and-family-court-north-lowell", "Main", None),
    "Middlesex Probate and Family Court South": ("middlesex-probate-and-family-court-south-woburn", "Probate (Estates/Guardianships)", None),
    "Norfolk Probate and Family Court": ("norfolk-probate-and-family-court", "Register's Office", None),
    "Plymouth Probate and Family Court": ("plymouth-probate-and-family-court", "Clerk’s Office", None),
    "Suffolk Probate and Family Court": ("suffolk-probate-and-family-court", "Register's Office", None),
    "Worcester Probate and Family Court": ("worcester-probate-and-family-court", "Register's Office and Probation Department", ["harvard", "upton"]),
}


def fail(msg):
    sys.exit(f"fetch-town-money-offices: {msg}")


def get(url, opener=None):
    """A plain request: mass.gov answers it, and refused a named agent (2026-12-22)."""
    with (opener.open if opener else urllib.request.urlopen)(url, timeout=60) as r:
        return r.read()


def flat(page):
    t = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def nice(phone):
    d = re.sub(r"\D", "", phone)
    return f"({d[:3]}) {d[3:6]}-{d[6:]}"


def shine():
    """Town name to the regional office's name and phone."""
    out = {}
    for r in csv.DictReader(io.StringIO(get(SHINE).decode("utf-8-sig"))):
        place, _, org = re.sub(r"\s+", " ", r["SHINE Regional Office"]).strip().partition("-")
        place, org = place.strip(), org.strip()
        name = f"{place} {org}" if org == "Council on Aging" else f"{org}, {place} office"
        out[r["City or Town"].strip()] = {"name": name, "phone": nice(r["Phone"])}
    if len(out) < 340:
        fail(f"only {len(out)} towns in the SHINE file")
    return out


def clauses():
    """Town name to (clause adopted, age, amount) for clause 41C, as each town reported it."""
    o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    first = get(CLAUSES + "rdpage.aspx?rdreport=localoptions.propertytax", o).decode("utf-8", "replace")
    cache = re.search(r"rdDataCache=\d+", first)
    if not cache:
        fail("the exemption report's first page no longer carries its cache number")
    pages = [first] + [get(f"{CLAUSES}rdPage.aspx?rdReport=localoptions.propertytax&tblLO_PropTax-PageNr={n}&{cache.group(0)}"
                           "&rdShowModes=&rdSort=&rdNewPageNr=True1&rdRequestForwarding=Form", o).decode("utf-8", "replace") for n in range(2, 9)]
    if "41C Age" not in flat(first):
        fail("the exemption report no longer has a 41C Age column")
    out = {}
    for p in pages:
        for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", p, re.S | re.I):
            c = [flat(x) for x in re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S | re.I)]
            if len(c) > 12 and c[0].isdigit():
                out[c[1]] = (c[6], c[8], c[9])
    if len(out) != 351:
        fail(f"{len(out)} towns read from the exemption report, not 351")
    return out


def courts(names):
    """Town slug to its Probate and Family Court; names maps slug to town name."""
    out = {}
    for court, (path, label, listed) in COURTS.items():
        url = f"https://www.mass.gov/locations/{path}"
        t = flat(get(url).decode("utf-8", "replace"))
        a = re.search(r"Address (?:Physical address & mailing address |Register’s Office )?(\d[^()]{5,70}?, MA \d{5})", t)
        p = re.search(re.escape(label) + r" (\(\d{3}\) \d{3}-\d{4})", t)
        area = re.search(r"(?:This court|Family Court in Taunton) serves (.+?)\. ", t)
        if not (a and p and area):
            fail(f"{court}: address, phone or service area is not where it was")
        if listed is None:
            towns = {re.sub(r"^and ", "", x.strip()) for x in area.group(1).split(",")}
            served = [s for s, n in names.items() if n in towns]
        elif "all" in area.group(1) and court.split()[0] in area.group(1):
            served = listed
        else:
            fail(f"{court}: the page no longer says it serves the whole county")
        for s in served:
            if s in out:
                fail(f"{s}: listed by two courts")
            out[s] = {"name": court, "address": re.sub(r"\s+,", ",", a.group(1)), "phone": p.group(1), "url": url}
    return out


def confirm(slug):
    """None when the town's page still shows the phone, else why not."""
    phone, _, url = ASSESSORS[slug]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
            digits = re.sub(r"[\s().-]", "", flat(r.read().decode("utf-8", "replace")))
    except OSError as e:
        return f"{slug}: not read ({e}), check {url} by hand"
    return None if re.sub(r"\D", "", phone) in digits else f"{slug}: {phone} is not on {url}"


def main():
    only = set(sys.argv[1:])
    read = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    files = sorted(DATA.glob("*.json"))
    towns = {p.stem: json.loads(p.read_text()) for p in files}
    if hashlib.sha256(get(BROCHURE)).hexdigest() != BROCHURE_SHA:
        fail("the Cold Relief Brochure changed: read its two lists again, then update AGENCIES, HEAT and BROCHURE_SHA")
    offices, tax, court = shine(), clauses(), courts({s: t["name"] for s, t in towns.items()})
    heat = {s: AGENCIES[n] for n, slugs in HEAT.items() for s in slugs}
    missing = []
    for p in files:
        slug = p.stem
        if only and slug not in only:
            continue
        t = towns[slug]
        s, c, h, k, a = offices.get(t["name"]), tax.get(t["name"]), heat.get(slug), court.get(slug), ASSESSORS.get(slug)
        gaps = [w for w, v in (("SHINE office", s), ("exemption report row", c), ("heating agency", h), ("court", k), ("assessors", a)) if not v]
        if gaps:
            missing.append(f"{slug}: no {', '.join(gaps)}")
            continue
        age = int(c[1]) if c[0] == "41C" and c[1] not in ("", "0") and slug not in NO_AGE else None
        t["money"] = {"read": read, "shine": s, "heat": {"name": h[0], "phone": h[1], "note": h[2]},
                      "assessors": {"phone": a[0], "ext": a[1], "url": a[2]}, "clause_41c_age": age, "court": k}
        p.write_text(json.dumps(t, indent=2, ensure_ascii=False) + "\n")
        print(f"{slug}: {s['name']} | {h[0]} | {a[0]} | 41C {c[0]} {c[1]!r} {c[2]!r} -> {age} | {k['name']}, {k['address']}, {k['phone']}")
    with ThreadPoolExecutor(8) as ex:
        for note in filter(None, ex.map(confirm, [s for s in ASSESSORS if not only or s in only])):
            print("CHECK", note)
    if missing:
        fail("; ".join(missing))


if __name__ == "__main__":
    main()
