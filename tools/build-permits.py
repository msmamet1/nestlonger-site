#!/usr/bin/env python3
"""Render the Massachusetts town ADU permit data page.

    python3 tools/build-permits.py

/adu-permits/ publishes the state's own ADU permit figures for every town with
a page under /towns/ (and Marshfield), grouped by region, town by town, with the statewide totals beside them. Every figure is the
Executive Office of Housing and Livable Communities' (HLC), from its ADU tracker
and the composite CSV it publishes there, read on the date in CHECKED. The town
rows below are copied from that CSV, not estimated; the one figure this page
computes is the sum of those rows, and the page says so where it shows it.

To update: download the CSV linked from the tracker, replace the TOWNS rows and
the STATE figures, set CHECKED and the dataset fields, and rebuild. Edit this
file, never the generated HTML.

Rules that bind every figure here (CLAUDE.md): a numbered source on every
figure, in the body, the meta description and the JSON-LD; no bare scope
quantifier; no trend claim the data does not state; no cost figure; no named
business or individual. Standard library only.
"""

import html
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_towns", ROOT / "tools" / "build-towns.py")
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)

SITE = bt.SITE
PATH = "adu-permits/"
SRC = "adu-permits"
CHECKED = "2026-12-13"
# The tracker page's "Last updated" date as last read; tools/check-adu-tracker.py compares it monthly.
TRACKER_UPDATED = "2026-08-12"

CSV_URL = "https://www.mass.gov/files/csv/2026-08/ADUSurvey2026Midyear_DownloadableComposite.csv"

SOURCES = [
    {"id": "tracker", "name": "Executive Office of Housing and Livable Communities, \"Accessory Dwelling Unit Tracker\", mass.gov, last updated " + bt.human(TRACKER_UPDATED),
     "url": "https://www.mass.gov/info-details/accessory-dwelling-unit-tracker"},
    {"id": "csv", "name": "Executive Office of Housing and Livable Communities, ADU survey results by municipality, 2026 mid-year composite (CSV), mass.gov",
     "url": CSV_URL},
    {"id": "pr-2026", "name": "Office of the Governor, \"More Than 2,000 ADUs Approved Under Governor Healey's Housing Bill\", mass.gov, August 12, 2026",
     "url": "https://www.mass.gov/news/more-than-2000-adus-approved-under-governor-healeys-housing-bill"},
    {"id": "pr-2025", "name": "Office of the Governor, \"ADU applications surge statewide under Governor Healey's Affordable Homes Act\", mass.gov, September 26, 2025",
     "url": "https://www.mass.gov/news/adu-applications-surge-statewide-under-governor-healeys-affordable-homes-act"},
]

# Statewide figures, each as the source states it.
STATE = [
    ("2,824 applications for ADU building permits were submitted from January 2025 through June 2026.", ["tracker", "csv"]),
    ("2,084 ADUs were approved over the same period, 854 of them from January to June 2026.", ["tracker", "pr-2026"]),
    ("Half of the approvals were for detached ADUs and half for attached or interior units.", ["tracker"]),
    ("246 municipalities reported approving at least one ADU.", ["tracker"]),
    ("Excluding Boston, Plymouth had the third-highest number of approved ADUs in the state since the start of 2025, at 49, and Milton was in the top ten, at 24.", ["pr-2026"]),
    ("In the first half of 2025, the first survey, Plymouth had the most ADU applications of any community outside Boston, at 32, and Milton the second most, at 25.", ["pr-2025"]),
]

# Copied from the CSV. "y25": "full" (end-of-year report), "half" (mid-year
# report only, so January to June 2025), or "none" (no response).
# "y26": "half" (January to June 2026 reported) or "none".
# Columns: applications, approved, approved detached, approved attached,
# certificates of occupancy, all January 2025 to June 2026 as reported; then
# applications and approvals for 2025 (a25, p25) and January to June 2026
# (a26, p26), None where the town did not report that period.
# TOWNS:START (rewritten by tools/check-adu-tracker.py when the state publishes a new CSV)
TOWNS = [
    {"name": "Plymouth", "slug": "plymouth", "apps": 61, "appr": 49, "det": 29, "att": 20, "coo": 9, "y25": "full", "y26": "half", "a25": 42, "p25": 34, "a26": 19, "p26": 15},
    {"name": "Milton", "slug": "milton", "apps": 25, "appr": 24, "det": 1, "att": 23, "coo": 0, "y25": "half", "y26": "none", "a25": 25, "p25": 24, "a26": None, "p26": None},
    {"name": "Marshfield", "slug": "marshfield", "apps": 24, "appr": 11, "det": 8, "att": 3, "coo": 0, "y25": "full", "y26": "none", "a25": 24, "p25": 11, "a26": None, "p26": None},
    {"name": "Hanover", "slug": "hanover", "apps": 19, "appr": 17, "det": 14, "att": 3, "coo": 12, "y25": "full", "y26": "half", "a25": 10, "p25": 8, "a26": 9, "p26": 9},
    {"name": "Scituate", "slug": "scituate", "apps": 17, "appr": 16, "det": 7, "att": 9, "coo": 1, "y25": "full", "y26": "half", "a25": 9, "p25": 9, "a26": 8, "p26": 7},
    {"name": "Kingston", "slug": "kingston", "apps": 12, "appr": 7, "det": 5, "att": 2, "coo": 8, "y25": "full", "y26": "half", "a25": 6, "p25": 5, "a26": 6, "p26": 2},
    {"name": "Pembroke", "slug": "pembroke", "apps": 11, "appr": 7, "det": 6, "att": 1, "coo": 0, "y25": "full", "y26": "half", "a25": 4, "p25": 4, "a26": 7, "p26": 3},
    {"name": "Duxbury", "slug": "duxbury", "apps": 9, "appr": 8, "det": 7, "att": 1, "coo": 5, "y25": "half", "y26": "half", "a25": 3, "p25": 2, "a26": 6, "p26": 6},
    {"name": "Hull", "slug": "hull", "apps": 4, "appr": 2, "det": 0, "att": 2, "coo": 2, "y25": "half", "y26": "none", "a25": 4, "p25": 2, "a26": None, "p26": None},
    {"name": "Norwell", "slug": "norwell", "apps": 3, "appr": 3, "det": 2, "att": 1, "coo": 0, "y25": "half", "y26": "none", "a25": 3, "p25": 3, "a26": None, "p26": None},
    {"name": "Hanson", "slug": "hanson", "apps": 3, "appr": 2, "det": 1, "att": 1, "coo": 0, "y25": "half", "y26": "none", "a25": 3, "p25": 2, "a26": None, "p26": None},
    {"name": "Hingham", "slug": "hingham", "apps": 2, "appr": 2, "det": 2, "att": 0, "coo": 0, "y25": "full", "y26": "none", "a25": 2, "p25": 2, "a26": None, "p26": None},
    {"name": "Weymouth", "slug": "weymouth", "apps": 1, "appr": 2, "det": 1, "att": 1, "coo": 0, "y25": "half", "y26": "none", "a25": 1, "p25": 2, "a26": None, "p26": None},
    {"name": "Cohasset", "slug": "cohasset", "apps": 0, "appr": 0, "det": 0, "att": 0, "coo": 0, "y25": "half", "y26": "none", "a25": 0, "p25": 0, "a26": None, "p26": None},
    {"name": "Acton", "slug": "acton", "apps": 4, "appr": 4, "det": 2, "att": 2, "coo": 1, "y25": "none", "y26": "half", "a25": None, "p25": None, "a26": 4, "p26": 4},
    {"name": "Bedford", "slug": "bedford", "apps": 4, "appr": 4, "det": 3, "att": 1, "coo": 0, "y25": "full", "y26": "none", "a25": 4, "p25": 4, "a26": None, "p26": None},
    {"name": "Bellingham", "slug": "bellingham", "apps": 20, "appr": 16, "det": 8, "att": 8, "coo": 6, "y25": "full", "y26": "half", "a25": 11, "p25": 7, "a26": 9, "p26": 9},
    {"name": "Belmont", "slug": "belmont", "apps": 3, "appr": 3, "det": 0, "att": 3, "coo": 3, "y25": "full", "y26": "none", "a25": 3, "p25": 3, "a26": None, "p26": None},
    {"name": "Boxborough", "slug": "boxborough", "apps": 1, "appr": 0, "det": 0, "att": 0, "coo": 0, "y25": "full", "y26": "half", "a25": 0, "p25": 0, "a26": 1, "p26": 0},
    {"name": "Carlisle", "slug": "carlisle", "apps": 4, "appr": 3, "det": 2, "att": 1, "coo": 0, "y25": "full", "y26": "half", "a25": 4, "p25": 3, "a26": 0, "p26": 0},
    {"name": "Concord", "slug": "concord", "apps": None, "appr": None, "det": None, "att": None, "coo": None, "y25": "none", "y26": "none", "a25": None, "p25": None, "a26": None, "p26": None},
    {"name": "Dighton", "slug": "dighton", "apps": 2, "appr": 2, "det": 0, "att": 2, "coo": 0, "y25": "full", "y26": "half", "a25": 1, "p25": 1, "a26": 1, "p26": 1},
    {"name": "Dover", "slug": "dover", "apps": 4, "appr": 5, "det": 5, "att": 0, "coo": 1, "y25": "full", "y26": "half", "a25": 3, "p25": 3, "a26": 1, "p26": 2},
    {"name": "Harvard", "slug": "harvard", "apps": 2, "appr": 1, "det": 1, "att": 0, "coo": 0, "y25": "half", "y26": "none", "a25": 2, "p25": 1, "a26": None, "p26": None},
    {"name": "Hopkinton", "slug": "hopkinton", "apps": 6, "appr": 5, "det": 4, "att": 1, "coo": 1, "y25": "full", "y26": "half", "a25": 3, "p25": 2, "a26": 3, "p26": 3},
    {"name": "Lakeville", "slug": "lakeville", "apps": 5, "appr": 3, "det": 3, "att": 0, "coo": 0, "y25": "full", "y26": "half", "a25": 2, "p25": 2, "a26": 3, "p26": 1},
    {"name": "Lincoln", "slug": "lincoln", "apps": 2, "appr": 2, "det": 2, "att": 0, "coo": 0, "y25": "none", "y26": "half", "a25": None, "p25": None, "a26": 2, "p26": 2},
    {"name": "Maynard", "slug": "maynard", "apps": 5, "appr": 5, "det": 5, "att": 0, "coo": 1, "y25": "full", "y26": "half", "a25": 1, "p25": 1, "a26": 4, "p26": 4},
    {"name": "Medway", "slug": "medway", "apps": 8, "appr": 7, "det": 2, "att": 5, "coo": 1, "y25": "full", "y26": "half", "a25": 5, "p25": 4, "a26": 3, "p26": 3},
    {"name": "Natick", "slug": "natick", "apps": 11, "appr": 8, "det": 2, "att": 6, "coo": 1, "y25": "full", "y26": "half", "a25": 5, "p25": 4, "a26": 6, "p26": 4},
    {"name": "Sherborn", "slug": "sherborn", "apps": 0, "appr": 1, "det": 0, "att": 1, "coo": 0, "y25": "full", "y26": "half", "a25": 0, "p25": 1, "a26": 0, "p26": 0},
    {"name": "Sudbury", "slug": "sudbury", "apps": 3, "appr": 3, "det": 2, "att": 1, "coo": 2, "y25": "full", "y26": "half", "a25": 3, "p25": 3, "a26": 0, "p26": 0},
    {"name": "Upton", "slug": "upton", "apps": 9, "appr": 8, "det": 5, "att": 3, "coo": 0, "y25": "full", "y26": "half", "a25": 5, "p25": 4, "a26": 4, "p26": 4},
    {"name": "Wakefield", "slug": "wakefield", "apps": 17, "appr": 16, "det": 6, "att": 10, "coo": 5, "y25": "full", "y26": "half", "a25": 6, "p25": 6, "a26": 11, "p26": 10},
    {"name": "Wellesley", "slug": "wellesley", "apps": 8, "appr": 8, "det": 4, "att": 4, "coo": 0, "y25": "full", "y26": "half", "a25": 4, "p25": 4, "a26": 4, "p26": 4},
    {"name": "Winthrop", "slug": "winthrop", "apps": 2, "appr": 2, "det": 1, "att": 1, "coo": 2, "y25": "full", "y26": "none", "a25": 2, "p25": 2, "a26": None, "p26": None},
    {"name": "Woburn", "slug": "woburn", "apps": 10, "appr": 10, "det": 3, "att": 7, "coo": 3, "y25": "full", "y26": "half", "a25": 6, "p25": 6, "a26": 4, "p26": 4},
    {"name": "East Bridgewater", "slug": "east-bridgewater", "apps": 10, "appr": 9, "det": 5, "att": 4, "coo": 2, "y25": "full", "y26": "half", "a25": 8, "p25": 8, "a26": 2, "p26": 1},
    {"name": "Grafton", "slug": "grafton", "apps": 2, "appr": 2, "det": 2, "att": 0, "coo": 2, "y25": "full", "y26": "none", "a25": 2, "p25": 2, "a26": None, "p26": None},
    {"name": "Leicester", "slug": "leicester", "apps": 4, "appr": 3, "det": 2, "att": 1, "coo": 1, "y25": "full", "y26": "half", "a25": 2, "p25": 2, "a26": 2, "p26": 1},
    {"name": "Marion", "slug": "marion", "apps": 2, "appr": 2, "det": 0, "att": 2, "coo": 3, "y25": "half", "y26": "half", "a25": 1, "p25": 1, "a26": 1, "p26": 1},
    {"name": "Nahant", "slug": "nahant", "apps": None, "appr": None, "det": None, "att": None, "coo": None, "y25": "none", "y26": "none", "a25": None, "p25": None, "a26": None, "p26": None},
    {"name": "Shrewsbury", "slug": "shrewsbury", "apps": 24, "appr": 12, "det": 3, "att": 9, "coo": 1, "y25": "full", "y26": "half", "a25": 16, "p25": 9, "a26": 8, "p26": 3},
    {"name": "Southborough", "slug": "southborough", "apps": 2, "appr": 0, "det": 0, "att": 0, "coo": 0, "y25": "half", "y26": "none", "a25": 2, "p25": 0, "a26": None, "p26": None},
    {"name": "Westford", "slug": "westford", "apps": 11, "appr": 11, "det": 5, "att": 6, "coo": 0, "y25": "none", "y26": "half", "a25": None, "p25": None, "a26": 11, "p26": 11},
]
# TOWNS:END

PERIOD_25 = {"full": "2025, full year", "half": "2025, January to June only", "none": "2025"}
PERIOD_26 = {"half": "January to June 2026", "none": "January to June 2026"}


def periods(t):
    def part(period, a, p):
        if a is None:
            return f"{period}: not reported"
        return f"{period}: {a:,} application{'' if a == 1 else 's'}, {p:,} approved"
    y25 = part(PERIOD_25[t["y25"]], t["a25"], t["p25"])
    y26 = part(PERIOD_26[t["y26"]], t["a26"], t["p26"])
    return f"{y25}. {y26}."


def n(x):
    return "not reported" if x is None else f"{x:,}"


REGION_ORDER = bt.REGION_ORDER


def town_data():
    return {d["slug"]: d for d in (json.loads(p.read_text()) for p in bt.DATA.glob("*.json"))}


def region_of(t, data=None):
    data = town_data() if data is None else data
    return data.get(t["slug"], {}).get("region", "South Shore")


def by_region():
    data = town_data()
    groups = {}
    for t in TOWNS:
        groups.setdefault(region_of(t, data), []).append(t)
    unknown = set(groups) - set(REGION_ORDER)
    if unknown:
        raise SystemExit(f"build-permits: add region(s) {sorted(unknown)} to REGION_ORDER")
    return [(r, groups[r]) for r in REGION_ORDER if r in groups]


def region_id(region):
    return "region-" + re.sub(r"[^a-z]+", "-", region.lower()).strip("-")


def reported(t):
    return t["apps"] is not None


def town_sentence(t):
    """One sentence for the town's own page, from the same row the table shows."""
    if not reported(t):
        return (f"The state's ADU survey has no figures for {t['name']}: the town did not answer the surveys "
                "covering January 2025 through June 2026.")
    apps = f"{n(t['apps'])} application" + ("" if t["apps"] == 1 else "s")
    appr = f"{n(t['appr'])} ADU" + ("" if t["appr"] == 1 else "s")
    return (f"The state's ADU survey shows {t['name']} received {apps} and approved "
            f"{appr} from January 2025 through June 2026, as the town reported them.")


def page():
    e = html.escape
    order = [s["id"] for s in SOURCES]
    c = lambda ids: bt.cite(ids, order)
    published = {t["slug"] for t in bt.released([json.loads(p.read_text()) for p in bt.DATA.glob("*.json")])}
    groups = by_region()
    title = "ADU permits in Massachusetts towns, town by town"
    desc = (f"State figures for ADU applications and approvals in {len(TOWNS)} Massachusetts towns, January 2025 to June 2026, "
            "from the Massachusetts Executive Office of Housing and Livable Communities ADU survey, with the statewide totals and every source linked.")
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "@id": f"{SITE}/{PATH}#webpage", "url": f"{SITE}/{PATH}", "name": title,
             "description": desc, "isPartOf": {"@id": f"{SITE}/#website"}, "publisher": {"@id": f"{SITE}/#organization"},
             "dateModified": CHECKED, "citation": [s["url"] for s in SOURCES], "inLanguage": "en-US"},
            {"@type": "Dataset", "@id": f"{SITE}/{PATH}#dataset",
             "name": "ADU applications and approvals by Massachusetts town, January 2025 to June 2026",
             "description": "ADU building permit applications, approvals (detached and attached) and certificates of occupancy for Massachusetts towns on the South Shore, in Southeastern Massachusetts, Greater Boston, MetroWest and Central Massachusetts, as reported by municipal building officials to the Massachusetts Executive Office of Housing and Livable Communities in its ADU surveys of July 2025, January 2026 and July 2026.",
             "url": f"{SITE}/{PATH}", "isBasedOn": CSV_URL,
             "creator": {"@type": "Organization", "name": "Massachusetts Executive Office of Housing and Livable Communities",
                         "url": "https://www.mass.gov/orgs/executive-office-of-housing-and-livable-communities"},
             "publisher": {"@type": "Organization", "@id": f"{SITE}/#organization", "name": "NestLonger", "url": f"{SITE}/"},
             "license": {"@type": "CreativeWork", "name": "Mass.gov Terms of Use", "url": "https://www.mass.gov/massgov-terms-of-use"},
             "temporalCoverage": "2025-01-01/2026-06-30",
             "spatialCoverage": [{"@type": "Place", "name": f'{t["name"]}, Massachusetts'} for t in TOWNS],
             "variableMeasured": ["ADU applications", "ADUs approved", "Detached ADUs approved", "Attached ADUs approved", "Certificates of occupancy"],
             "dateModified": CHECKED, "inLanguage": "en-US"},
        ],
    }
    head = bt.head(title, desc, PATH, jsonld).replace(
        "Source: towns/_data/*.json. Rebuild: python3 tools/build-towns.py",
        "Source: tools/build-permits.py. Rebuild: python3 tools/build-permits.py")
    out = [head, bt.NAV.replace("@@SRC@@", SRC), ""]
    out.append('  <article class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append('      <div class="nl-eyebrow"><a href="../towns/">Town ADU rules</a> · Permit data</div>')
    out.append(f'      <h1 class="nl-blog-h1">{e(title)}</h1>')
    out.append(f'      <p class="nl-blog-lede">How many homeowners in each Massachusetts town with an ADU page here have applied to build an accessory dwelling unit since the state law changed, and how many were approved. Every figure is the state\'s, from the ADU survey of local building officials{c(["tracker", "csv"])}. Checked <time datetime="{CHECKED}">{bt.human(CHECKED)}</time>.</p>')
    out.append('      <div class="nl-post-body">')
    out.append('        <h2>Statewide</h2>\n        <ul>')
    for text, ids in STATE:
        out.append(f'          <li>{e(text)}{c(ids)}</li>')
    out.append('        </ul>')
    out.append(f'        <p>Below, applications for an ADU building permit and ADUs approved from January 2025 to June 2026, as each town reported them to the state{c(["csv"])}. Towns that did not answer a survey have no figures for that period, so a low number can mean a short reporting period rather than few projects. A town that answered neither survey shows as not reported, not as zero. Each town name links to its ADU rules. The last row of each table is our sum of that table\'s reporting towns, from the state\'s figures; the state does not publish a total for a region.</p>')
    for region, towns in groups:
        out.append(f'        <h2 id="{region_id(region)}">{e(region)}</h2>')
        out.append('        <table>\n          <thead><tr><th scope="col">Town</th><th scope="col">Applications</th><th scope="col">Approved</th></tr></thead>\n          <tbody>')
        for t in towns:
            label = e(t["name"])
            if t["slug"] in published:
                label = f'<a href="../towns/{t["slug"]}.html">{label}</a>'
            out.append(f'            <tr><th scope="row">{label}</th><td>{n(t["apps"])}</td><td>{n(t["appr"])}</td></tr>')
        counted = [t for t in towns if reported(t)]
        if len(counted) > 1:
            out.append(f'            <tr><th scope="row">The {len(counted)} reporting towns together</th><td>{n(sum(t["apps"] for t in counted))}</td><td>{n(sum(t["appr"] for t in counted))}</td></tr>')
        out.append('          </tbody>\n        </table>')
    out.append('        <h2>Reporting periods, town by town</h2>')
    out.append('        <p>Detached and attached approvals, certificates of occupancy, and which survey periods each town answered.</p>')
    for region, towns in groups:
        out.append('        <details class="nl-steps-fold">')
        out.append(f'          <summary class="nl-btn nl-btn-ghost"><span class="nl-steps-fold-show">Show {e(region)}, {len(towns)} towns</span><span class="nl-steps-fold-hide">Hide {e(region)}</span></summary>')
        for t in towns:
            out.append(f'          <h3 id="{t["slug"]}">{e(t["name"])}</h3>')
            if not reported(t):
                detail = "Not reported: the town did not answer the 2025 or 2026 survey."
            else:
                detail = (f'{n(t["apps"])} application{"" if t["apps"] == 1 else "s"} and {n(t["appr"])} ADU{"" if t["appr"] == 1 else "s"} approved: {n(t["det"])} detached and {n(t["att"])} attached. '
                          f'{n(t["coo"])} with a certificate of occupancy. {periods(t)}')
                if t["appr"] > t["apps"] or t["coo"] > t["appr"]:
                    detail += " The figures do not add up as a sequence; they are shown as the town reported them."
            rules = (f' <a href="../towns/{t["slug"]}.html">{e(t["name"])} ADU rules and bylaw</a>.'
                     if t["slug"] in published else "")
            out.append(f'          <p>{e(detail)}{c(["csv"])}{rules}</p>')
        out.append('        </details>')
    out.append('        <h2>How to read these figures</h2>\n        <ul>')
    out.append(f'          <li>The state surveyed municipal building officials in July 2025, January 2026 and July 2026. The 2026 figures are from 265 responses to the July 2026 survey; 293 municipalities responded to one or both 2025 surveys{c(["tracker"])}.</li>')
    out.append(f'          <li>Building officials are required to record the number, type, location, cost and size of ADUs applied for and approved, and to share it with the state on request, under 760 CMR 71.04{c(["tracker"])}.</li>')
    out.append(f'          <li>An approval is a building permit issued for an ADU{c(["tracker"])}.</li>')
    out.append('          <li>The figures are as each town reported them and are not checked by NestLonger. They change when the state publishes a new survey; this page is updated from the next one.</li>')
    out.append('        </ul>')
    out.append('        <h2>If you are thinking about one</h2>')
    out.append('        <p>What a town allows comes from its own bylaw and the state rules: see <a href="../towns/">ADU rules by town</a>, or pick a town in the <a href="../adu-planner/">ADU planner</a> to see its rules next to the state planning and financing programs. Cost figures, each with its source, are on <a href="../adus.html">our ADU page</a>.</p>')
    out.append(f'        <p><a class="nl-btn nl-btn-primary" href="../start/?src={SRC}">Get a free plan</a></p>')
    out.append('      </div>')
    out.append('      <div class="nl-post-sources">\n        <h2>Sources</h2>\n        <ol>')
    for i, s in enumerate(SOURCES, 1):
        out.append(f'          <li id="src-{i}"><a href="{e(s["url"], quote=True)}">{e(s["name"])}</a>.</li>')
    out.append('        </ol>\n      </div>')
    out.append('    </div>\n  </article>\n')
    out += [bt.EMAIL.replace("@@SRC@@", SRC), "", bt.FOOTER, "", bt.NAV_SCRIPT, "</body>", "</html>", ""]
    return "\n".join(out)


LLMS_START = "<!-- PERMITS:START -->"
LLMS_END = "<!-- PERMITS:END -->"


def update_llms():
    p = ROOT / "llms.txt"
    t = p.read_text()
    block = "\n".join([LLMS_START, "",
                       f"- [ADU permits in Massachusetts towns, town by town]({SITE}/{PATH}): ADU applications and approvals for {len(TOWNS)} Massachusetts towns on the South Shore, in Southeastern Massachusetts, Greater Boston, MetroWest and Central Massachusetts, January 2025 to June 2026, from the state's ADU survey of building officials, with the statewide totals and every figure sourced to mass.gov.",
                       "", LLMS_END])
    if LLMS_START in t:
        t = re.sub(re.escape(LLMS_START) + r".*?" + re.escape(LLMS_END), lambda m: block, t, flags=re.S)
    else:
        anchor = "<!-- PLANNER:END -->"
        if t.count(anchor) != 1:
            raise SystemExit("llms.txt: planner end marker not found exactly once")
        t = t.replace(anchor, anchor + "\n\n## ADU permit data\n\n<!-- Regenerated by tools/build-permits.py; do not hand-edit. -->\n" + block, 1)
    p.write_text(t)
    print("updated llms.txt")


def main():
    (ROOT / "adu-permits").mkdir(exist_ok=True)
    (ROOT / PATH / "index.html").write_text(page())
    print("wrote", PATH + "index.html")
    update_llms()


if __name__ == "__main__":
    main()
