#!/usr/bin/env python3
"""Render the "who helps in <town>" pages from their data files.

    python3 tools/build-who-helps-towns.py

Each town is one file, who-helps/_data/<slug>.json: the town's Council on
Aging (or the senior center it runs) and the regional Aging Services Access
Point, as the state and the town list them on the date in "checked", plus what
the town's own page says the office does. This script renders
who-helps/<slug>.html for every data file and rewrites the town list on
/who-helps/ between its markers. Edit the JSON, never the generated HTML.

Where the facts come from:
- Council on Aging name, address, phone and web page: the state's Councils on
  Aging map service behind mass.gov "Find Your Local Council on Aging"
  (STATE_SOURCES "state-coa"), checked against the town's own page.
- Aging Services Access Point: mass.gov "Find Your Regional Aging Services
  Access Point (ASAP)", which lists each ASAP and the towns it serves.
- Services: the town's own page, one numbered source per line.
- Office towns of CMS agencies and hospices: from the office ZIP code CMS
  lists, spelled as the state's Councils on Aging data spells the town, with
  the CMS spelling kept when that data has no single match
  (tools/fetch-cms-providers.py, "Office towns from the ZIP code CMS lists").

- Adult day health programs and assisted living residences: the Department of
  Public Health's and the Executive Office of Aging & Independence's own lists
  (tools/fetch-state-care-lists.py). Residences follow the COO's terms of
  2026-12-22: last among the listings, only where the town has one, and never
  in a title or meta description.
- who-helps/near.json and zips.json have two readers: the plan screen (/start/) and the People tab
  of /family/, which offers a town's numbers. Change their format in both.
- Housing authority and transit authority: the state's own lists
  (tools/fetch-housing-transit.py). The apartment count is old, so its date is
  printed beside it, and it is never called a vacancy.
- Nursing homes: CMS Provider Information (tools/fetch-cms-providers.py), on the
  COO's terms of 2026-12-23: after assisted living, only where the town has one,
  CMS's rating called CMS's, its special focus status and abuse icon in CMS's
  own words, and never in a title or meta description.

Rules (CLAUDE.md, and the directory terms decided 2026-12-12): public offices
only; facts as the source states them, each with its source and read date; no
ranking, no "recommended" or "best"; a line saying NestLonger has not checked
or referred them; no individual's name or contact details; removal on request.

Business listings: who-helps/_listings.json (written by
tools/write-listings.py from the verified rows of the D1 `listings` table, the
businesses that added themselves on /partner-apply.html, passed the state
license check and confirmed by email) renders "Contractors and handymen who
added themselves" on each town page a listing serves, alphabetical, each with
the line that the business listed itself and NestLonger has not checked or
referred it, and a removal link.

Staged release: "release": "staged" in a data file renders the page with
noindex and <meta name="nl-release" content="staged"> and leaves the town out
of the /who-helps/ list and the town ADU page link, so the sitemap generator
skips it. Removing the key releases it on the next build.

ZIP lookup for the plan screen: who-helps/zips.json maps each ZIP code in a
town's home_health "zips" to [slug, town name], staged towns included, so the
/start/ plan can link a visitor whose ZIP is listed to that town's page.
who-helps/near.json holds the office names and phones the plan lists for that town.

Uses the shared page shell from tools/build-towns.py. Standard library only.
"""

import hashlib
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

import phones

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "who-helps" / "_data"
OUT = ROOT / "who-helps"
INDEX = OUT / "index.html"
LISTINGS = OUT / "_listings.json"
TRADE_LABEL = {"contractor": "Contractor", "handyman": "Handyman", "other": "Other home work"}
SITE = "https://www.nestlonger.com"
ZIPS = OUT / "zips.json"
NEAR = OUT / "near.json"
# Stamped the way tools/fingerprint-css.py stamps it, so a rebuild changes nothing.
FAMILY_SCRIPT = ('  <script src="../assets/family-add.js?v='
                 + hashlib.sha256((ROOT / "assets/family-add.js").read_bytes()).hexdigest()[:10] + '"></script>')
LIST_START = "<!-- WHO-HELPS-TOWNS:START -->"
LIST_END = "<!-- WHO-HELPS-TOWNS:END -->"

_spec = importlib.util.spec_from_file_location("build_towns", ROOT / "tools" / "build-towns.py")
bt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bt)

STATE_SOURCES = [
    {"id": "state-coa", "name": "Executive Office of Aging & Independence, \"Find Your Local Council on Aging\", mass.gov, and the Councils on Aging map data it displays",
     "url": "https://www.mass.gov/info-details/find-your-local-council-on-aging"},
    {"id": "state-asap", "name": "Executive Office of Aging & Independence, \"Find Your Regional Aging Services Access Point (ASAP)\", mass.gov",
     "url": "https://www.mass.gov/info-details/find-your-regional-aging-services-access-point-asap"},
    {"id": "state-vso", "name": "Executive Office of Veterans Services, \"Find Your Local Veterans Service Officer (VSO)\" and its statewide listing, mass.gov",
     "url": "https://www.mass.gov/info-details/find-your-local-veterans-service-officer-vso"},
]
VSO_ROLE_URL = "https://www.mass.gov/info-details/local-veterans-service-officers"
VSO_ABOUT = "It takes applications for state veterans' benefits."

# The towns Scituate Etrusco Associates lends to, from its own page, scituateetrusco.org/how-we-help, read 2026-12-27.
ETRUSCO_TOWNS = {"abington", "cohasset", "duxbury", "hanover", "hanson", "hingham", "hull", "kingston", "marshfield",
                 "norwell", "pembroke", "rockland", "scituate", "whitman"}
ETRUSCO_PHONE = "(781) 545-4411"
BORROW = "./#faq-where-can-my-parent-borrow-a-walker-wheelchair-or-shower-chair"

CMS_SOURCES = [
    {"id": "cms-hh", "name": "Centers for Medicare & Medicaid Services, \"Home Health Care Agencies\", Provider Data Catalog, data.cms.gov",
     "url": "https://data.cms.gov/provider-data/dataset/6jpm-sxkc"},
    {"id": "cms-hh-zip", "name": "Centers for Medicare & Medicaid Services, \"Home Health Care - Zip Codes\", Provider Data Catalog, data.cms.gov",
     "url": "https://data.cms.gov/provider-data/dataset/m5eg-upu5"},
]
CMS_HOSPICE_SOURCES = [
    {"id": "cms-hospice", "name": "Centers for Medicare & Medicaid Services, \"Hospice - General Information\", Provider Data Catalog, data.cms.gov",
     "url": "https://data.cms.gov/provider-data/dataset/yc9t-dgbk"},
    {"id": "cms-hospice-zip", "name": "Centers for Medicare & Medicaid Services, \"Hospice - Zip Data\", Provider Data Catalog, data.cms.gov",
     "url": "https://data.cms.gov/provider-data/dataset/95rg-2usp"},
]
ADULT_DAY_SOURCES = [
    {"id": "dph-list", "name": "Department of Public Health, list of licensed or certified health care facilities, mass.gov",
     "url": "https://www.mass.gov/info-details/find-information-about-licensed-or-certified-health-care-facilities"},
]
ASSISTED_LIVING_SOURCES = [
    {"id": "alr-list", "name": "Executive Office of Aging & Independence, \"Certified Assisted Living Residences (ALR) in Massachusetts\", mass.gov",
     "url": "https://www.mass.gov/doc/list-of-certified-assisted-living-residences-as-of-december-2026/download"},
]
HOUSING_SOURCES = [
    {"id": "lha-list", "name": "Executive Office of Housing and Livable Communities, \"Local Housing Authority Contact Listing\", mass.gov",
     "url": "https://www.mass.gov/info-details/local-housing-authority-contact-listing"},
    {"id": "lha-units", "name": "Executive Office of Housing and Livable Communities, \"Local Housing Authority Unit Counts by Program Listing\", mass.gov",
     "url": "https://www.mass.gov/doc/local-housing-authority-unit-counts-by-program-listing/download"},
]
TRANSIT_SOURCES = [
    {"id": "transit-list", "name": "Massachusetts Department of Transportation, \"Public transportation in Massachusetts\", mass.gov",
     "url": "https://www.mass.gov/info-details/public-transportation-in-massachusetts"},
]
RIDE_SOURCE = {"id": "mbta-ride", "name": "MBTA, \"How to Apply for The RIDE\", mbta.com",
               "url": "https://www.mbta.com/accessibility/the-ride/how-apply-the-ride"}
RIDE_NAME = "The RIDE"
RIDE_MATCH = "https://massridematch.org/"
# Town-run transit the same state page names beside the authorities.
TOWN_TRANSIT = {"acton": ("Cross Acton Transit", "https://crosstownconnect.org/acton-route/")}
NURSING_SOURCES = [
    {"id": "cms-nh", "name": "Centers for Medicare & Medicaid Services, \"Provider Information\" (nursing homes), Provider Data Catalog, data.cms.gov",
     "url": "https://data.cms.gov/provider-data/dataset/4pq5-n9py"},
]
SFF_SOURCE = {"id": "cms-sff", "name": "Centers for Medicare & Medicaid Services, \"Special Focus Facility (SFF) Program\", November 2026, cms.gov",
              "url": "https://www.cms.gov/files/document/sff-posting-candidate-list-november-2026.pdf"}
MONEY_SOURCES = [
    {"id": "shine-list", "name": "Commonwealth of Massachusetts, \"Towns by SHINE Regional Office,\" revised November 2026, mass.gov",
     "url": "https://www.mass.gov/info-details/find-a-shine-counselor-near-you"},
    {"id": "heat-list", "name": "Executive Office of Housing and Livable Communities, \"Cold Relief Brochure,\" winter 2026 to 2027, mass.gov",
     "url": "https://www.mass.gov/doc/fy-2027-cold-relief-brochure/download"},
    {"id": "clause-41c", "name": "Division of Local Services, \"Property Tax Exemption Clauses Adopted\" (as towns reported it), dor.state.ma.us",
     "url": "https://dls-gw.dor.state.ma.us/reports/rdpage.aspx?rdreport=localoptions.propertytax"},
]
# Each row's label opens this site's answer on it.
MONEY_READ = {
    "Medicare questions": '<a href="../paying-for-it.html#faq-who-can-help-my-parent-choose-a-medicare-plan-in-massachusetts">Medicare questions</a>',
    "Heating bills": '<a href="../paying-for-it.html#faq-what-is-fuel-assistance-in-massachusetts">Heating bills</a>',
    "Property tax": '<a href="../paying-for-it.html#faq-is-there-a-property-tax-exemption-for-an-older-homeowner-in">Property tax</a>',
    "Guardianship and estates": '<a href="../paperwork.html#faq-how-do-i-become-my-parents-guardian-in-massachusetts">Guardianship</a> and '
                                '<a href="../paperwork.html#faq-how-does-probate-work-in-massachusetts">estates</a>',
}
CARE_COMPARE_HOME = "https://www.medicare.gov/care-compare/details/nursing-home/"
# CMS's own words for each reason a home has no overall rating (Nursing Home Data Dictionary, footnote table).
NH_FOOTNOTES = {
    "1": "Newly certified nursing home with less than 12-15 months of data available or the nursing home opened less than 6 months ago",
    "2": "Not enough data available to calculate a star rating",
    "18": "This facility is not rated due to a history of serious quality issues and is included in the special focus facility program",
}
NH_FOCUS = {"SFF": "Special Focus Facility", "SFF Candidate": "Special Focus Facility candidate"}
# Area codes a Massachusetts number can carry, and the toll-free ones; the page says so when a listed number has another.
LOCAL_CODES = {"339", "351", "413", "508", "617", "774", "781", "857", "978", "800", "833", "844", "855", "866", "877", "888"}
CARE_COMPARE = "https://www.medicare.gov/care-compare/?providerType=HomeHealth"
CARE_COMPARE_HOSPICE = "https://www.medicare.gov/care-compare/?providerType=Hospice"
STAR_NOTES = {
    "The number of patient episodes for this measure is too small to report.": "No rating: too few patients to report",
    "This measure currently does not have data or provider has been certified/recertified for less than 6 months.": "No rating yet: certified recently or no data",
}
FOLD_OVER = 10

ASAP_ABOUT = ("Services the state lists for every Aging Services Access Point include the home care program, "
              "home-delivered and group meals, Options Counseling on the services available nearby, "
              "and family caregiver support.")

ASK = [
    ("Say where your parent lives and what changed",
     "A fall, a hospital stay, missed meals or a stop to driving."),
    ("Ask the Council on Aging about local help",
     "Rides, meals, outreach visits and health insurance counseling differ by town, so ask how to sign up."),
    ("Ask the ASAP about help at home",
     "Its home care program and Options Counseling are where to start when your parent needs help with daily tasks."),
]


def is_staged(t):
    r = t.get("release")
    if r not in (None, "staged"):
        sys.exit(f"{t.get('slug')}: release must be \"staged\" or absent, not {r!r}")
    return r == "staged"


def tel(phone):
    d = re.sub(r"^1(?=\d{10}$)", "", re.sub(r"\D", "", phone))
    if len(d) != 10:
        sys.exit(f"bad phone {phone!r}")
    return f"+1{d}"


def vso_section(t, cite):
    """The town's Veterans' Service Officer office from the state VSO listing: office contact only, no officer name or email."""
    v = t.get("vso")
    if not v:
        return []
    e = html.escape
    name = t["name"]
    out = [f"        <h2 id=\"veterans\">{e(name)}'s Veterans' Service Officer</h2>"]
    out.append('        <table>\n          <tbody>')
    if v.get("district_office_in"):
        where = f"{name} is served by the district office in {v['district_office_in']}"
    else:
        where = f"{name} Veterans' Service Officer" + (f", {v['building']}" if v.get("building") and not v["building"].startswith("at ") else "")
        if v.get("building", "").startswith("at "):
            where += f", {v['building']}"
    out.append(f'            <tr><th scope="row">Office</th><td>{e(where)}{cite(v["src"])}</td></tr>')
    out.append(f'            <tr><th scope="row">Address</th><td>{e(v["address"])}</td></tr>')
    ext = f" ext. {e(v['ext'])}" if v.get("ext") else ""
    out.append(f'            <tr><th scope="row">Phone</th><td><a href="tel:{tel(v["phone"])}">{e(v["phone"])}</a>{ext}</td></tr>')
    out.append('          </tbody>\n        </table>')
    out.append(f'        <p class="nl-post-meta">{e(VSO_ABOUT)}{cite(v["src"])} Source: <a href="{STATE_SOURCES[2]["url"]}">mass.gov VSO finder</a>, read {bt.human(v["read"])}.</p>')
    return out


def services(a):
    s = a["services"]
    if not s:
        return "Services not reported to CMS."
    if len(s) == 6:
        return "Offers all six service types CMS tracks."
    return "Offers " + (", ".join(s[:-1]) + " and " + s[-1] if len(s) > 1 else s[0]) + "."


def home_health(t, cite):
    """The Medicare-certified home health agencies section, from CMS data."""
    e = html.escape
    hh = t.get("home_health")
    if not hh or not hh["agencies"]:
        return []
    name, ag = t["name"], hh["agencies"]
    n = len(ag)
    zips = " and ".join(hh["zips"])
    local = sum(a["city"].lower() == name.lower() for a in ag)
    rated = sum(a["star"] is not None for a in ag)
    read = bt.human(hh["read"])
    ok = "<!-- claim-ok: CMS star rating quoted with source and date -->"
    out = [f'        <h2 id="home-health">Medicare-certified home health agencies serving {e(name)}</h2>']
    out.append(f'        <p>Home health is skilled nursing and therapy at home, ordered by a doctor, often after a hospital or rehab stay. '
               f'Medicare\'s data lists {n} certified {"agency" if n == 1 else "agencies"} as serving {e(name)}\'s ZIP code {zips}; '
               f'{"none has" if not local else ("one has" if local == 1 else f"{local} have")} an office in {e(name)}, and '
               f'{rated} carry a CMS quality of patient care star rating, from 1 to 5.{cite(["cms-hh-zip", "cms-hh"])} {ok}</p>')
    out.append(f'        <p>NestLonger has not checked or referred these agencies. Confirm an agency on Medicare\'s '
               f'<a href="{CARE_COMPARE}">Care Compare</a>, ask your parent\'s doctor or discharge planner which agencies the order can go to, '
               f'and use the <a href="../in-home-care.html#questions">Questions to ask an agency</a>.</p>')
    rows = ['        <table data-family-list="Home health agency" data-family-role="home care agency">', '          <thead><tr><th scope="col">Agency and phone</th><th scope="col">CMS star rating</th></tr></thead>', '          <tbody>']
    for a in ag:
        city = a["city"] + ("" if a.get("state", "MA") == "MA" else f", {a['state']}")
        ph = f'<a href="tel:{tel(a["phone"])}" style="white-space:nowrap">{e(a["phone"])}</a>' if a["phone"] else "Phone not listed"
        star = f'{e(a["star"])} of 5 {ok}' if a["star"] else e(STAR_NOTES.get(a["star_note"] or "", "No rating published"))
        rows.append(f'            <tr><td><strong>{e(a["name"])}</strong><br>{ph}<br><span class="nl-post-note">Office in {e(city)}. {e(services(a))}</span></td>'
                    f'<td>{star}</td></tr>')
    rows += ['          </tbody>', '        </table>']
    if n > FOLD_OVER:
        out.append('        <details class="nl-steps-fold">')
        out.append(f'          <summary class="nl-btn nl-btn-ghost"><span class="nl-steps-fold-show">Show the {n} agencies</span><span class="nl-steps-fold-hide">Hide the {n} agencies</span></summary>')
        out += ["  " + r for r in rows]
        out.append('        </details>')
    else:
        out += rows
    out.append(f'        <p class="nl-post-meta">Source: <a href="{CMS_SOURCES[1]["url"]}">CMS Home Health Care - Zip Codes</a> and '
               f'<a href="{CMS_SOURCES[0]["url"]}">Home Health Care Agencies</a>, data.cms.gov, dataset updated {bt.human(hh["dataset_modified"])}, read {read}. '
               f'Names are as CMS lists them, set in title case. Office towns from the ZIP code CMS lists, spelled as the state\'s Councils on Aging data spells the town. {ok}</p>')
    return out


def hospice(t, cite):
    """The Medicare-certified hospices section, from CMS data: name, office and phone only."""
    e = html.escape
    hs = t.get("hospice")
    if not hs or not hs["hospices"]:
        return []
    name, hp = t["name"], hs["hospices"]
    n = len(hp)
    zips = " and ".join(hs["zips"])
    local = sum(a["city"].lower() == name.lower() for a in hp)
    out = [f'        <h2 id="hospice">Medicare-certified hospices serving {e(name)}</h2>']
    out.append(f'        <p>Hospice is comfort care for someone near the end of life, given at home or wherever your parent lives. '
               f'Medicare\'s data lists {n} certified {"hospice" if n == 1 else "hospices"} as serving {e(name)}\'s ZIP code {zips}; '
               f'{"none has" if not local else ("one has" if local == 1 else f"{local} have")} an office in {e(name)}.{cite(["cms-hospice-zip", "cms-hospice"])}</p>')
    out.append(f'        <p>NestLonger has not checked or referred these hospices. Compare them on Medicare\'s '
               f'<a href="{CARE_COMPARE_HOSPICE}">Care Compare</a>, and read '
               f'<a href="../in-home-care.html#faq-what-is-the-difference-between-hospice-and-palliative-care">how hospice differs from palliative care</a>.</p>')
    rows = ['        <table data-family-list="Hospice">', '          <thead><tr><th scope="col">Hospice</th><th scope="col">Phone</th></tr></thead>', '          <tbody>']
    for a in hp:
        city = a["city"] + ("" if a.get("state", "MA") == "MA" else f", {a['state']}")
        ph = f'<a href="tel:{tel(a["phone"])}" style="white-space:nowrap">{e(a["phone"])}</a>' if a["phone"] else "Not listed"
        rows.append(f'            <tr><td><strong>{e(a["name"])}</strong><br><span class="nl-post-note">Office in {e(city)}.</span></td><td>{ph}</td></tr>')
    rows += ['          </tbody>', '        </table>']
    if n > FOLD_OVER:
        out.append('        <details class="nl-steps-fold">')
        out.append(f'          <summary class="nl-btn nl-btn-ghost"><span class="nl-steps-fold-show">Show the {n} hospices</span><span class="nl-steps-fold-hide">Hide the {n} hospices</span></summary>')
        out += ["  " + r for r in rows]
        out.append('        </details>')
    else:
        out += rows
    out.append(f'        <p class="nl-post-meta">Source: <a href="{CMS_HOSPICE_SOURCES[1]["url"]}">CMS Hospice - Zip Data</a> and '
               f'<a href="{CMS_HOSPICE_SOURCES[0]["url"]}">Hospice - General Information</a>, data.cms.gov, dataset updated {bt.human(hs["dataset_modified"])}, read {bt.human(hs["read"])}. '
               f'Names are as CMS lists them, set in title case. Office towns from the ZIP code CMS lists, spelled as the state\'s Councils on Aging data spells the town.</p>')
    return out


def housing(t, cite):
    """The town's housing authority from the state's list, with its dated count of state-aided apartments for older adults."""
    e = html.escape
    h = t.get("housing")
    if not h:
        return []
    name, a = t["name"], h["authority"]
    apply_link = '<a href="../in-home-care.html#faq-how-does-my-parent-apply-for-state-public-housing-for-older-adults">'
    out = [f'        <h2 id="housing">Public housing for older adults in {e(name)}</h2>']
    source = f'Source: <a href="{HOUSING_SOURCES[0]["url"]}">the state\'s housing authority list</a>'
    if a:
        out.append('        <table>\n          <tbody>')
        out.append(f'            <tr><th scope="row">Office</th><td>{e(a["name"])}{cite(["lha-list"])}</td></tr>')
        out.append(f'            <tr><th scope="row">Address</th><td>{e(a["address"])}</td></tr>')
        out.append(f'            <tr><th scope="row">Phone</th><td>{phone_link(a["phone"])}</td></tr>')
        if h["units"]:
            out.append(f'            <tr><th scope="row">Apartments</th><td>{h["units"]} state-aided for older adults, as of {bt.human(h["units_date"])}{cite(["lha-units"])} '
                       f'<!-- claim-ok: unit count from the state file, dated and linked --></td></tr>')
            source += f' and <a href="{HOUSING_SOURCES[1]["url"]}">unit counts</a>'
        out.append('          </tbody>\n        </table>')
        tail = f'{"A total, not openings. " if h["units"] else ""}{apply_link}How to apply for state public housing</a>.'
        out.append(f'        <p class="nl-post-meta">{tail} {source}, read {bt.human(h["read"])}.</p>')
    else:
        out.append(f'        <p>The state lists no housing authority for {e(name)}.{cite(["lha-list"])} One application covers the authorities your parent picks in other towns: '
                   f'{apply_link}how to apply for state public housing</a>.</p>')
        out.append(f'        <p class="nl-post-meta">{source}, read {bt.human(h["read"])}.</p>')
    return out


def offers(t, cite):
    """What the town says it offers. An entry with a label and a line on how to get it is a row that opens to the full text; a number in that line is a link."""
    e = html.escape
    out = [f'        <h3 id="offers">What {e(t["name"])} says it offers</h3>']
    if not all(s.get("label") and s.get("how") for s in t["services"]):
        return out + ['        <ul>'] + [f'          <li>{e(s["text"])}{cite(s["src"])}</li>' for s in t["services"]] + ['        </ul>']
    out.append('        <div class="nl-faq-list">')
    for s in t["services"]:
        for number in PHONE.findall(s["how"]):
            if number not in s["text"]:
                sys.exit(f'{t["slug"]}: {number} is in the line for "{s["label"]}" and not in its text')
        label = f'<span class="nl-faq-q">{e(s["label"])}</span>'
        answer = f'<div class="nl-faq-a">{e(s["text"])}{cite(s["src"])}</div>'
        if not PHONE.search(s["how"]):
            out.append(f'          <details class="nl-faq-item"><summary><span>{label}'
                       f' <span class="nl-post-note">{e(s["how"])}</span></span></summary>')
            out.append(f'            {answer}</details>')
            continue
        # A link inside the part that opens the row can't be told from the row by a screen reader, so
        # the line with the number stands under it. The padding makes the number a 44px target
        # without moving the line.
        how = PHONE.sub(lambda m: f'<a href="tel:{tel(m[0])}" class="nl-tel-tap">{m[0]}</a>', e(s["how"]))
        out.append(f'          <div class="nl-faq-call"><details class="nl-faq-item"><summary><span>{label}</span></summary>')
        out.append(f'            {answer}</details>')
        out.append(f'            <p class="nl-post-note">{how}</p></div>')
    return out + ['        </div>']


def borrow(t):
    """Where to borrow equipment free. The answer on the who-helps page has the sources."""
    if t["slug"] in ETRUSCO_TOWNS:
        return (f'        <p>Etrusco Associates in Scituate lends walkers and wheelchairs free: <a href="tel:{tel(ETRUSCO_PHONE)}" style="white-space:nowrap">{ETRUSCO_PHONE}</a>.'
                f' <a href="{BORROW}">More places to borrow</a>.</p>')
    return f'        <p>Need a walker or wheelchair for a while? <a href="{BORROW}">Where to borrow one free</a>.</p>'


def rides(t, cite):
    """The transit authority the state lists for the town, the council's own rides and Ride Match."""
    e = html.escape
    r = t.get("transit")
    if not r:
        return []
    name, services_ = t["name"], r["services"]
    out = [f'        <h2 id="rides">Rides in {e(name)} for a parent who does not drive</h2>']
    council = f'<a href="#offers">what {e(name)} says it offers</a>'
    match = f'<a href="{RIDE_MATCH}">Ride Match</a>, the state\'s directory'
    if services_:
        out.append('        <table>\n          <tbody>')
        for s in services_:
            label = s["name"] + (f' ({s["short"]})' if s.get("short") else ", the MBTA's paratransit service")
            ids = ["transit-list"] + (["mbta-ride"] if s["name"] == RIDE_NAME else [])
            note = f' <span class="nl-post-note">Covers part of {e(name)}.</span>' if s.get("part") else ""
            what = f' <span class="nl-post-note">{e(s["phone_for"])}</span>' if s.get("phone_for") else ""
            out.append(f'            <tr><th scope="row"><a href="{e(s["url"], quote=True)}">{e(label)}</a>{cite(ids)}{note}</th><td>{phone_link(s["phone"])}{what}</td></tr>')
        out.append('          </tbody>\n        </table>')
        own = TOWN_TRANSIT.get(t["slug"])
        extra = f' The state also names <a href="{own[1]}">{e(own[0])}</a>, run by the town.' if own else ""
        out.append(f'        <p>Ask about paratransit, a shared ride booked ahead; riders usually have to apply first.{cite(["transit-list"])} '
                   f'<!-- claim-ok: "usually" is the state page\'s own word --> See also {council} and {match}.{extra}</p>')
    else:
        out.append(f'        <p>The state\'s list shows no transit authority for {e(name)}.{cite(["transit-list"])} Start with the Council on Aging\'s rides, '
                   f'under {council}, then {match} of public, private and volunteer rides.</p>')
    out.append(f'        <p class="nl-post-meta">Source: <a href="{TRANSIT_SOURCES[0]["url"]}">the state\'s list of transit authorities</a>, '
               f'updated {bt.human(r["list_date"])}, read {bt.human(r["read"])}.</p>')
    return out


def money(t, cite):
    """Four public offices for the bills and the papers. Which office and which phone only: nothing here says what a program pays or who gets it."""
    e = html.escape
    m = t.get("money")
    if not m:
        return []
    name, a, h, k = t["name"], m["assessors"], m["heat"], m["court"]
    age = m["clause_41c_age"]
    tax = (f'{e(name)} reports an exemption for older owners (clause 41C) from age {age}.' if age
           else "Ask from what age the exemption for older owners (clause 41C) applies.")
    rows = [
        ("Medicare questions", f'SHINE: {e(m["shine"]["name"])}', "", ["shine-list"], m["shine"]["phone"], ""),
        ("Heating bills", e(h["name"]), "Home energy assistance applications.", ["heat-list"], h["phone"], h["note"]),
        ("Property tax", f'<a href="{e(a["url"], quote=True)}">{e(name)} assessors</a>', tax, ["town-assessors"] + (["clause-41c"] if age else []),
         a["phone"], f'ext. {a["ext"]}' if a["ext"] else ""),
        ("Guardianship and estates", e(k["name"]), e(k["address"]), ["probate-court"], k["phone"], ""),
    ]
    out = [f'        <h2 id="bills-and-papers">Help with bills and papers in {e(name)}</h2>', '        <table>\n          <tbody>']
    for what, office, note, ids, phone, extra in rows:
        note = f' <span class="nl-post-note">{note}</span>' if note else ""
        extra = f' <span class="nl-post-note">{e(extra)}</span>' if extra else ""
        out.append(f'            <tr><th scope="row">{MONEY_READ[what]}<br><span class="nl-post-note">{office}{cite(ids)}</span>{note}</th><td>{phone_link(phone)}{extra}</td></tr>')
    out.append('          </tbody>\n        </table>')
    out.append(f'        <p class="nl-post-meta">Offices read {bt.human(m["read"])}.</p>')
    return out


def nursing(t, cite):
    """Medicare-certified nursing homes in the town, alphabetical, with CMS's rating and flags in CMS's words; nothing where there is none."""
    e = html.escape
    nh = t.get("nursing_homes")
    if not nh:
        return []
    name, homes = t["name"], nh["homes"]
    n = len(homes)
    ok = "<!-- claim-ok: CMS beds, rating and status, dated and linked -->"
    marks = [(sum(h["special_focus"] == k for h in homes), f"has the CMS status {v}") for k, v in NH_FOCUS.items()]
    marks.append((sum(h["abuse_icon"] for h in homes), "carries the CMS abuse icon"))
    noted = "".join(f'; {"one" if c == 1 else c} {what if c == 1 else what.replace("has ", "have ").replace("carries", "carry")}'
                    for c, what in marks if c and n > 1)
    out = [f'        <h2 id="nursing-homes">Nursing homes and rehab in {e(name)}</h2>']
    out.append(f'        <p>For a short rehab stay on the way home, start with '
               f'<a href="./#faq-what-should-we-ask-before-a-parent-leaves-the-hospital">what to ask before a parent leaves the hospital</a> and '
               f'<a href="./#faq-how-do-you-find-and-choose-a-nursing-home-in-massachusetts">how to choose a nursing home</a>. '
               f'CMS lists {"one Medicare-certified home" if n == 1 else f"{str(WORDS.get(n, n)).lower()} Medicare-certified homes"} with a {e(name)} address{noted}.{cite(["cms-nh"])} {ok}</p>')
    rows = ['        <table>', '          <thead><tr><th scope="col">Home and phone</th><th scope="col">CMS overall rating</th></tr></thead>', '          <tbody>']
    for h in homes:
        if h["star"]:
            star = f'{e(h["star"])} of 5'
        elif h["star_footnote"] in NH_FOOTNOTES:
            star = f'Not rated. CMS: &ldquo;{e(NH_FOOTNOTES[h["star_footnote"]])}.&rdquo;'
        else:
            sys.exit(f'{t["slug"]}: {h["name"]} has no rating and CMS footnote {h["star_footnote"]!r}, which NH_FOOTNOTES does not carry')
        flags = []
        if h["special_focus"]:
            if h["special_focus"] not in NH_FOCUS:
                sys.exit(f'{t["slug"]}: unknown special focus status {h["special_focus"]!r}')
            flags.append(f'CMS status: {NH_FOCUS[h["special_focus"]]}{cite(["cms-sff"])}')
        if h["abuse_icon"]:
            flags.append("CMS abuse icon: cited for abuse or neglect at harm level or above")
        flag = "".join(f"<br><strong>{f}</strong>" for f in flags)
        rows.append(f'            <tr><td><strong>{e(h["name"])}</strong><br>{phone_link(h["phone"])}'
                   f'<br><span class="nl-post-note">{h["beds"]} certified beds. <a href="{CARE_COMPARE_HOME}{h["ccn"]}">Care Compare</a></span>{flag}</td><td>{star} {ok}</td></tr>')
    rows += ['          </tbody>', '        </table>']
    focus = {h["special_focus"] for h in homes} - {None}
    if focus:
        rows.append(f'        <p>CMS says Special Focus Facilities &ldquo;have a history of serious quality issues and are included in a special program '
                    f'to stimulate improvements in their quality of care.&rdquo;'
                    + (' Candidates are the facilities &ldquo;with the most points in a state,&rdquo; counted from inspection deficiencies.' if "SFF Candidate" in focus else "")
                    + f'{cite(["cms-sff"])} <a href="{SFF_SOURCE["url"]}">CMS\'s explanation</a>. <!-- claim-ok: CMS\'s own words, quoted and linked --></p>')
    if n > 1:
        # Folded so the longest town pages stay inside the layout budget; the lead above names any CMS status.
        out.append('        <details class="nl-steps-fold">')
        out.append(f'          <summary class="nl-btn nl-btn-ghost"><span class="nl-steps-fold-show">Show the {n} homes</span><span class="nl-steps-fold-hide">Hide the {n} homes</span></summary>')
        out += ["  " + r for r in rows]
        out.append('        </details>')
    else:
        out += rows
    out.append(f'        <p class="nl-post-meta">Source: <a href="{NURSING_SOURCES[0]["url"]}">CMS Provider Information</a>, data.cms.gov, '
               f'dataset updated {bt.human(nh["dataset_modified"])}, read {bt.human(nh["read"])}. The rating is CMS\'s. '
               f'NestLonger has not checked or referred them and takes no fee. {ok}</p>')
    return out


WORDS = {2: "Two", 3: "Three", 4: "Four", 5: "Five"}


PHONE = re.compile(r"(?:\b1-)?(?:\(\d{3}\) ?|\b\d{3}-)\d{3}-\d{4}")


def phone_link(number):
    return f'<a href="tel:{tel(number)}" style="white-space:nowrap">{html.escape(number)}</a>' if number else "Phone not listed"


def adult_day(t, cite):
    """State-licensed adult day health programs: every one in town, then the nearest others."""
    e = html.escape
    ad = t.get("adult_day")
    if not ad:
        return []
    name, programs = t["name"], ad["programs"]
    local = sum(not p["miles"] for p in programs)
    ok = "<!-- claim-ok: licensed capacity and distance from the state list, dated and linked -->"
    others = [p for p in programs if p["miles"]]
    if local:
        lead = f'{"One program is" if local == 1 else f"{WORDS.get(local, local)} programs are"} licensed in {name}'
        lead += f'; the next closest is in {others[0]["town"]}, {others[0]["miles"]} miles away.' if others else "."
    else:
        lead = f'No program is licensed in {name} itself. The closest is in {others[0]["town"]}, {others[0]["miles"]} miles away.'
    out = [f'        <h2 id="adult-day">Adult day health programs near {e(name)}</h2>']
    out.append(f'        <p>Nursing care and company for the hours nobody can be home. '
               f'<a href="../in-home-care.html#faq-what-is-adult-day-health-in-massachusetts">How adult day health works</a>. {e(lead)}{cite(["dph-list"])} {ok}</p>')
    rows = ['        <table data-family-list="Adult day health program">', '          <thead><tr><th scope="col">Program and phone</th><th scope="col">Licensed for</th><th scope="col">Miles away</th></tr></thead>', '          <tbody>']
    for p in programs:
        away = p["miles"] or "In town"
        rows.append(f'            <tr><td><strong>{e(p["name"])}</strong><br>{phone_link(p["phone"])}<br><span class="nl-post-note">{e(p["town"])}</span></td>'
                    f'<td>{p["capacity"]}</td><td>{away} {ok}</td></tr>')
    out += rows + ['          </tbody>', '        </table>']
    odd = any(p["phone"] and p["phone"][1:4] not in LOCAL_CODES for p in programs)
    out.append(f'        <p class="nl-post-meta">Source: <a href="{ADULT_DAY_SOURCES[0]["url"]}">the Department of Public Health\'s facility list</a>, '
               f'dated {bt.human(ad["list_date"])}, read {bt.human(ad["read"])}. Licensed for is a maximum, not open places. '
               f'Miles run straight from the center of ZIP code {ad["zip"]}.'
               + (" Out-of-state phone numbers are as listed." if odd else "") + f' {ok}</p>')
    return out


def assisted_living(t, cite):
    """State-certified assisted living residences in the town, alphabetical; nothing where there is none."""
    e = html.escape
    al = t.get("assisted_living")
    if not al:
        return []
    name, homes = t["name"], al["residences"]
    n = len(homes)
    ok = "<!-- claim-ok: unit counts from the state list, dated and linked -->"
    out = [f'        <h2 id="assisted-living">Certified assisted living in {e(name)}</h2>']
    out.append(f'        <p>If you are weighing a move against staying home, start with '
               f'<a href="../in-home-care.html#faq-what-is-the-difference-between-assisted-living-and-home-care">how assisted living differs from home care</a> and '
               f'<a href="./#faq-how-do-you-choose-assisted-living-or-memory-care">what to ask a residence</a>. '
               f'The state certifies {"one residence" if n == 1 else f"{str(WORDS.get(n, n)).lower()} residences"} in {e(name)}.{cite(["alr-list"])} {ok}</p>')
    out += ['        <table>', '          <thead><tr><th scope="col">Residence and phone</th><th scope="col">Units</th></tr></thead>', '          <tbody>']
    for h in homes:
        special = ("none for special care" if not h["special_care"] else
                   "all for special care" if h["special_care"] == h["units"] else f'{h["special_care"]} of them for special care')
        out.append(f'            <tr><td><strong>{e(h["name"])}</strong><br>{phone_link(h["phone"])}</td>'
                   f'<td>{h["units"]}, {special} {ok}</td></tr>')
    out += ['          </tbody>', '        </table>']
    out.append(f'        <p class="nl-post-meta">Source: <a href="{ASSISTED_LIVING_SOURCES[0]["url"]}">the state\'s list of certified residences</a>, '
               f'as of {bt.human(al["list_date"])}, read {bt.human(al["read"])}. Special care is the state\'s term for '
               f'<a href="../in-home-care.html#faq-what-is-memory-care-in-a-massachusetts-assisted-living">memory care</a>. '
               f'NestLonger has not checked or referred them and takes no fee.</p>')
    return out


def load_listings():
    if not LISTINGS.exists():
        return []
    return json.loads(LISTINGS.read_text())["listings"]


def listings(t, all_listings):
    """Businesses that added themselves for this town: facts they gave plus the state record."""
    e = html.escape
    name = t["name"]
    mine = [x for x in all_listings if t["slug"] in x["towns"]]
    join = (f'        <p>Are you a contractor or handyman serving {e(name)}? '
            f'<a href="../partner-apply.html">Add your business</a>.</p>')
    if not mine:
        return [], join
    ok = "<!-- claim-ok: license number and read date as the state record showed them -->"
    out = [f'        <h2 id="listings">Contractors and handymen who added themselves</h2>']
    out.append(f'        <p>These businesses listed themselves for {e(name)}. Each gave a Massachusetts construction supervisor license number, '
               f'and the state\'s license record showed it as the status below on the date read. A license says nothing about price, quality or availability, '
               f'so ask for references and a written quote, and read <a href="../grab-bars.html">what a grab bar job involves</a> before you call.</p>')
    rows = ['        <table>', '          <thead><tr><th scope="col">Business and contact</th><th scope="col">State license record</th></tr></thead>', '          <tbody>']
    for x in mine:
        d = re.sub(r"\D", "", x["phone"])
        d = d[1:] if len(d) == 11 and d[0] == "1" else d
        ph = (f'<a href="tel:+1{d}" style="white-space:nowrap">{e(x["phone"])}</a>' if len(d) == 10 else e(x["phone"]))
        web = f' · <a href="{e(x["site_url"], quote=True)}" rel="nofollow ugc">Website</a>' if x["site_url"] else ""
        rows.append(f'            <tr><td><strong>{e(x["business"])}</strong><br>{e(TRADE_LABEL.get(x["trade"], "Other home work"))}<br>{ph}{web}'
                    f'<br><span class="nl-post-note">Listed by the business. License status as the state record showed it on {bt.human(x["read"])}. '
                    f'NestLonger has not checked or referred them. <a href="../api/partner/remove?id={x["id"]}" rel="nofollow">Remove this listing</a></span></td>'
                    f'<td>{e(x["license_type"])}<br>{e(x["license_no"])}<br>{e(x["license_status"])} on {bt.human(x["read"])} {ok}</td></tr>')
    rows += ['          </tbody>', '        </table>']
    if len(mine) > FOLD_OVER:
        out.append('        <details class="nl-steps-fold">')
        out.append(f'          <summary class="nl-btn nl-btn-ghost"><span class="nl-steps-fold-show">Show the {len(mine)} businesses</span><span class="nl-steps-fold-hide">Hide the {len(mine)} businesses</span></summary>')
        out += ["  " + r for r in rows]
        out.append('        </details>')
    else:
        out += rows
    out.append(f'        <p class="nl-post-meta">Names, trades, phones and websites are as each business typed them. License fields from the '
               f'<a href="https://madpl.mylicense.com/Verification/">Massachusetts License Verification Site</a> on the date shown.</p>')
    out.append(join)
    return out, ""


def extra_sources(t):
    """Sources for the housing, rides and nursing home sections, each with its own read date."""
    out = []
    h, r, nh, m = t.get("housing"), t.get("transit"), t.get("nursing_homes"), t.get("money")
    if h:
        out += [s | {"read": h["read"]} for s in HOUSING_SOURCES if s["id"] != "lha-units" or h["units"]]
    if r:
        out += [s | {"read": r["read"]} for s in TRANSIT_SOURCES]
        if any(s["name"] == RIDE_NAME for s in r["services"]):
            out.append(RIDE_SOURCE | {"read": r["read"]})
    if m:
        out += [s | {"read": m["read"]} for s in MONEY_SOURCES if s["id"] != "clause-41c" or m["clause_41c_age"]]
        out.append({"id": "town-assessors", "name": f'Town of {t["name"]}, assessors\' office, {m["assessors"]["url"].split("/")[2].removeprefix("www.")}',
                    "url": m["assessors"]["url"], "read": m["read"]})
        out.append({"id": "probate-court", "name": f'Massachusetts Trial Court, "{m["court"]["name"]}", mass.gov', "url": m["court"]["url"], "read": m["read"]})
    if nh:
        out += [s | {"read": nh["read"]} for s in NURSING_SOURCES]
        if any(x["special_focus"] for x in nh["homes"]):
            out.append(SFF_SOURCE | {"read": nh["read"]})
    return out


def page(t, all_listings=()):
    e = html.escape
    slug, name = t["slug"], t["name"]
    src = f"who-helps/{slug}"
    sources = (t["sources"] + STATE_SOURCES + (CMS_SOURCES if t.get("home_health") else [])
               + (CMS_HOSPICE_SOURCES if t.get("hospice") else [])
               + ([s | {"read": t["adult_day"]["read"]} for s in ADULT_DAY_SOURCES] if t.get("adult_day") else [])
               + ([s | {"read": t["assisted_living"]["read"]} for s in ASSISTED_LIVING_SOURCES] if t.get("assisted_living") else [])
               + extra_sources(t))
    order = [s["id"] for s in sources]
    for item in t["services"] + [t["coa"], t["asap"]] + ([t["vso"]] if t.get("vso") else []):
        missing = set(item["src"]) - set(order)
        if missing:
            sys.exit(f"{slug}: unknown source id(s) {missing}")
    cite = lambda ids: bt.cite(ids, order)
    coa, asap = t["coa"], t["asap"]
    title = f"{name}, MA home care and Council on Aging: who to call"
    h1 = f"Home care and help for older adults in {name}, MA"
    path = f"who-helps/{slug}.html"
    desc = (f"{name} Council on Aging, home care, rides and meals: who to call, "
            f"with phone numbers from the town and the state.")
    if t.get("home_health"):
        desc = (f"{name} Council on Aging, home care, rides, meals and home health agencies: who to call, "
                f"with phone numbers from the town, the state and Medicare.")
    office = lambda o, kind: {"@type": "GovernmentOffice" if kind == "coa" else "Organization",
                              "name": o["name"], "telephone": o["phone"], "url": o["url"],
                              "address": {"@type": "PostalAddress", "streetAddress": o["address"].split(",")[0],
                                          "addressLocality": o["address"].split(",")[1].strip(),
                                          "addressRegion": "MA", "postalCode": o["address"].split()[-1]}}
    def vso_office(t):
        v = t["vso"]
        parts = [x.strip() for x in v["address"].split(",")]
        return {"@type": "GovernmentOffice", "name": f"{name} Veterans' Service Officer",
                "telephone": v["phone"] + (f" ext. {v['ext']}" if v.get("ext") else ""),
                "url": STATE_SOURCES[2]["url"],
                "address": {"@type": "PostalAddress", "streetAddress": ", ".join(parts[:-2]),
                            "addressLocality": parts[-2], "addressRegion": "MA", "postalCode": v["address"].split()[-1]}}
    webpage = {
        "@type": "WebPage", "@id": f"{SITE}/{path}#webpage", "url": f"{SITE}/{path}",
        "name": title, "description": desc, "dateModified": max([t["checked"]] + [t[k]["read"] for k in ("adult_day", "assisted_living", "housing", "transit", "money", "nursing_homes") if t.get(k)]),
        "isPartOf": {"@id": f"{SITE}/#website"}, "publisher": {"@id": f"{SITE}/#organization"},
        "about": {"@type": "City", "name": name, "containedInPlace": {"@type": "State", "name": "Massachusetts"}},
        "mentions": [office(coa, "coa"), office(asap, "asap")] + ([vso_office(t)] if t.get("vso") else []),
        "citation": [s["url"] for s in sources],
        "breadcrumb": {"@id": f"{SITE}/{path}#breadcrumb"}, "inLanguage": "en-US",
    }
    jsonld = {"@context": "https://schema.org", "@graph": [webpage, bt.breadcrumb(
        f"{SITE}/{path}#breadcrumb",
        [("Home", f"{SITE}/"), ("Who helps", f"{SITE}/who-helps/"), (name, None)])]}
    head = bt.head(title, desc, path, jsonld, staged=is_staged(t)).replace(
        "Source: towns/_data/*.json. Rebuild: python3 tools/build-towns.py",
        "Source: who-helps/_data/*.json. Rebuild: python3 tools/build-who-helps-towns.py")
    out = [head, bt.NAV.replace("@@SRC@@", src), ""]
    out.append('  <main id="main">')
    out.append('  <article class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append(f'      <div class="nl-eyebrow"><a href="./">Who helps</a> · {e(t.get("region", "South Shore"))}</div>')
    out.append(f'      <h1 class="nl-blog-h1">{e(h1)}</h1>')
    out.append(f'      <div class="nl-post-meta">Checked against the state and town sources <time datetime="{t["checked"]}">{bt.human(t["checked"])}</time></div>')
    out.append('      <div class="nl-post-body">')
    out.append(f'        <p>{e(t["summary"])}</p>')
    # assets/family-add.js reads these attributes and adds the "Save" buttons, so no button text is in the page.
    out.append(f'        <div class="nl-inshort" data-family-town="{e(name, quote=True)}">')
    out.append(f'          <p><strong>Call first:</strong> the {e(coa["name"])}, <a href="tel:{tel(coa["phone"])}" data-family-name="{e(coa["name"], quote=True)}" data-family-about="Council on Aging, for what the town runs">{e(coa["phone"])}</a>, for what the town runs. Then {e(asap["name"])}, <a href="tel:{tel(asap["phone"])}" data-family-name="{e(asap["name"], quote=True)}" data-family-about="Aging Services Access Point, for help at home">{e(asap["phone"])}</a>, for help at home.</p>')
    out.append('        </div>')

    # "Senior center" only where that is the name of the place, as the town or the state's list gives it.
    center = " and senior center" if "Senior Center" in coa["name"] + coa.get("listed_as", "") else ""
    out.append(f'        <h2 id="council">{e(name)} Council on Aging{center}</h2>')
    out.append('        <table>\n          <tbody>')
    # No listed_as means the state's council map has no entry for the town, so only the town's page is cited.
    listed = f' (the state lists it as {e(coa["listed_as"])})' if coa.get("listed_as") else ""
    out.append(f'            <tr><th scope="row">Office</th><td>{e(coa["name"])}{listed}{cite(coa["src"])}</td></tr>')
    out.append(f'            <tr><th scope="row">Address</th><td>{e(coa["address"])}</td></tr>')
    out.append(f'            <tr><th scope="row">Phone</th><td><a href="tel:{tel(coa["phone"])}">{e(coa["phone"])}</a></td></tr>')
    for o in coa.get("other_phones", []):
        out.append(f'            <tr><th scope="row">{e(o["label"])}</th><td><a href="tel:{tel(o["phone"])}">{e(o["phone"])}</a></td></tr>')
    out.append(f'            <tr><th scope="row">Hours</th><td>{e(coa["hours"])}{cite(["town"])}</td></tr>')
    out.append(f'            <tr><th scope="row">Web</th><td><a href="{e(coa["url"], quote=True)}">The town\'s page</a></td></tr>')
    out.append('          </tbody>\n        </table>')
    # A source read again on a later day says so itself ("read" in the town's sources).
    read_on = {s["id"]: s.get("read", t["checked"]) for s in t["sources"]}
    town_day = read_on.get("town", t["checked"])
    state_day = f", read {bt.human(t['checked'])}," if town_day != t["checked"] else ""
    agency = (f' The phone is from <a href="{e(asap["url"], quote=True)}">the agency\'s own page</a>, read {bt.human(read_on["asap-own"])}.'
              if "asap-own" in read_on else "")
    state_page = f'<a href="{e(STATE_SOURCES[0]["url"], quote=True)}">mass.gov, Find Your Local Council on Aging</a>{state_day} and ' if coa.get("listed_as") else ""
    out.append(f'        <p class="nl-post-meta">Source: {state_page}<a href="{e(coa["url"], quote=True)}">the town\'s page</a>, read {bt.human(town_day)}.</p>')
    out += offers(t, cite)
    out.append(borrow(t))

    # The plan's first question, with the town in it. One ZIP code: the links carry it, so the plan doesn't ask.
    zips = (t.get("home_health") or {}).get("zips") or []
    known = f' data-town="{e(name, quote=True)}"' + (f' data-zip="{zips[0]}"' if len(zips) == 1 else "")
    out.append(bt.plan("mid", src).replace("></aside>", f"{known}></aside>"))

    out.append(f'        <h2 id="aging-services">Help at home in {e(name)}: {e(re.sub(r", Inc[.]?$", "", asap["name"]))}</h2>')
    out.append(f'        <p>An Aging Services Access Point is an agency under contract with the state\'s Executive Office of Aging &amp; Independence for adults 60 and older and their caregivers. For {e(name)} it is {e(asap["name"].rstrip("."))}.{cite(asap["src"])}</p>')
    out.append(f'        <p><strong>Daily help, or someone there day and night?</strong> Ask them for Options Counseling, which goes over the services available nearby.{cite(["state-asap"])} First read <a href="../guides/overnight-and-live-in-care/">overnight or live-in care: which one</a>.</p>')
    out.append('        <table>\n          <tbody>')
    out.append(f'            <tr><th scope="row">Agency</th><td>{e(asap["name"])}</td></tr>')
    out.append(f'            <tr><th scope="row">Address</th><td>{e(asap["address"])}</td></tr>')
    out.append(f'            <tr><th scope="row">Phone</th><td><a href="tel:{tel(asap["phone"])}">{e(asap["phone"])}</a></td></tr>')
    out.append(f'            <tr><th scope="row">Web</th><td><a href="{e(asap["url"], quote=True)}">{e(asap["url"].split("//")[1].strip("/"))}</a></td></tr>')
    out.append('          </tbody>\n        </table>')
    out.append(f'        <p class="nl-post-meta">Source: <a href="{e(STATE_SOURCES[1]["url"], quote=True)}">mass.gov, Find Your Regional Aging Services Access Point</a>, read {bt.human(t["checked"])}.{agency}</p>')
    out.append(f'        <p>{e(ASAP_ABOUT)}{cite(["state-asap"])}</p>')

    out += vso_section(t, cite)
    out += housing(t, cite)
    out += rides(t, cite)
    out += money(t, cite)
    out += home_health(t, cite)
    out += hospice(t, cite)
    out += adult_day(t, cite)
    listed, join = listings(t, all_listings)
    out += listed
    out += assisted_living(t, cite)
    out += nursing(t, cite)

    out.append('        <h2>What to ask when you call</h2>\n        <ol>')
    for h, b in ASK:
        out.append(f'          <li><strong>{e(h)}.</strong> {e(b)}</li>')
    out.append('        </ol>')

    out.append('        <h2>About this page</h2>')
    kinds = [k for k, key in [("agencies", "home_health"), ("hospices", "hospice"), ("adult day programs", "adult_day"),
                              ("residences", "assisted_living"), ("nursing homes", "nursing_homes")] if t.get(key)]
    others = (", " + ", ".join(kinds[:-1]) if len(kinds) > 1 else "") + (f" or {kinds[-1]}" if kinds else "")
    out.append(f'        <p>NestLonger has not checked or referred these offices{e(others)}. The details are as the state{", CMS" if t.get("home_health") else ""} and the town list them on the date above; call to confirm before you go. To correct or remove a listing, email <a href="mailto:hello@nestlonger.com">hello@nestlonger.com</a>.</p>')
    if join:
        out.append(join)
    # The ADU page, the trip home and the money are in the "Read next" block. Only what that
    # leaves out goes here: shared words lower each town page's unique share, and several sit at the floor.
    guides = ROOT / "guides/index.html"
    if guides.exists() and 'name="nl-release" content="staged"' not in guides.read_text(encoding="utf-8"):
        out.append(f'        <p>More for {e(name)} families: <a href="../guides/">guides to care, money and paperwork</a>.</p>')
    out.append('      </div>')
    out.append('      <div class="nl-post-sources">\n        <h2>Sources</h2>\n        <details class="nl-steps-fold">')
    # Folded so the page stays inside the layout budget; a footnote link opens it, and each section names its own source.
    out.append(f'          <summary class="nl-btn nl-btn-ghost"><span class="nl-steps-fold-show">Show the {len(sources)} sources</span><span class="nl-steps-fold-hide">Hide the {len(sources)} sources</span></summary>')
    out.append('        <ol>')
    for n, s in enumerate(sources, 1):
        out.append(f'          <li id="src-{n}"><a href="{e(s["url"], quote=True)}">{e(s["name"])}</a>. Retrieved {bt.human(s.get("read", t["checked"]))}.</li>')
    out.append('        </ol>\n        </details>\n      </div>')
    # The block above asks already, so tools/sync-shared-links.py makes this one a button.
    out.append(bt.plan("end", src))
    out.append('    </div>\n  </article>\n  </main>\n')
    out += [bt.FOOTER, "", bt.NAV_SCRIPT, FAMILY_SCRIPT, "</body>", "</html>", ""]
    return path, phones.link("\n".join(out))


def update_index(towns):
    """Rewrite the town list on /who-helps/ between its markers; released towns only."""
    t = INDEX.read_text()
    if LIST_START not in t:
        return
    rel = [x for x in towns if not is_staged(x)]
    if rel:
        items = "\n".join(f'          <li><a href="{x["slug"]}.html">Who helps in {html.escape(x["name"])}</a></li>' for x in rel)
        block = (f'{LIST_START}\n        <h2 id="towns">Who helps in your town</h2>\n'
                 f'        <p>The Council on Aging and the regional Aging Services Access Point for each town, from the state and the town.</p>\n'
                 f'        <ul>\n{items}\n        </ul>\n        {LIST_END}')
    else:
        block = f"{LIST_START}\n        {LIST_END}"
    new = re.sub(re.escape(LIST_START) + r".*?" + re.escape(LIST_END), lambda m: block, t, flags=re.S)
    if new != t:
        INDEX.write_text(new)


def write_zips(towns):
    """ZIP code to [slug, town name] for the /start/ plan screen."""
    zips = {}
    for t in towns:
        for z in (t.get("home_health") or {}).get("zips") or []:
            if z in zips:
                sys.exit(f"{t['slug']}: ZIP {z} is already listed for {zips[z][0]}")
            zips[z] = [t["slug"], t["name"]]
    text = json.dumps(dict(sorted(zips.items())), separators=(",", ":")) + "\n"
    if not ZIPS.exists() or ZIPS.read_text() != text:
        ZIPS.write_text(text)


def write_near(towns):
    """Office names and phones by town slug, for the "Call these" rows on the /start/ plan screen.
    Each office is [name, phone] or [name, phone, extension]."""
    def office(o, note=""):
        ext = str(o.get("ext") or "") or "".join(re.findall(r"^ext\. (\d+)$", note or ""))
        # The plan has room for the office's name only: no "Inc.", branch office or building,
        # except where the parentheses say it is the Council on Aging.
        name = re.sub(r", Inc\.|, [\w ]+ office$", "", o["name"])
        name = re.sub(r" \((?!Council on Aging\)|HESSCO\)).*\)$", "", name).replace("Health and Social Services Consortium (HESSCO)", "HESSCO")
        return [name, o["phone"]] + ([ext] if ext else [])
    near = {}
    for t in towns:
        m = t.get("money") or {}
        near[t["slug"]] = {
            "coa": office(t["coa"]), "asap": office(t["asap"]),
            **{k: office(m[k], m[k].get("note")) for k in ("shine", "heat") if m.get(k)},
            "rides": [office({"name": s.get("short") or s["name"], "phone": s["phone"]})
                      for s in (t.get("transit") or {}).get("services") or []],
        }
    text = json.dumps(near, separators=(",", ":"), ensure_ascii=False) + "\n"
    if len(text.encode()) > 12_000:
        sys.exit(f"near.json is {len(text.encode())} bytes, over the 12 KB it may cost a phone")
    if not NEAR.exists() or NEAR.read_text() != text:
        NEAR.write_text(text)


def main():
    towns = [json.loads(p.read_text()) for p in sorted(DATA.glob("*.json"))]
    all_listings = load_listings()
    for t in towns:
        path, text = page(t, all_listings)
        (ROOT / path).write_text(text)
    update_index(towns)
    write_zips(towns)
    write_near(towns)
    print(f"who-helps: {len(towns)} town pages, {sum(not is_staged(t) for t in towns)} released")


if __name__ == "__main__":
    main()
