#!/usr/bin/env python3
"""Render the Massachusetts town ADU permit data page.

    python3 tools/build-permits.py

/adu-permits/ publishes the state's own ADU permit figures for all 351 cities
and towns, in a lookup and one folded table, and in more detail for every town
with a page under /towns/ (and Marshfield), grouped by region. Every figure is the
Executive Office of Housing and Livable Communities' (HLC), from its ADU tracker
and the composite CSV it publishes there, read on the date in CHECKED. The
rows in adu-permits/_data/places.json are copied from that CSV, not estimated;
this page computes only the regional sums and the order of the highest list,
and says so where it shows them.

To update: run tools/check-adu-tracker.py --apply, then re-read the STATE
figures and the dataset fields by hand, and rebuild. A new town page is added to
TOWN_SLUGS. Edit this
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

# Every city and town in the state's CSV, written by tools/check-adu-tracker.py,
# never by hand. "y25": "full" (end-of-year report), "half" (mid-year report
# only, so January to June 2025), or "none" (no response). "y26": "half"
# (January to June 2026 reported) or "none". Figures: applications, approved,
# approved detached, approved attached, certificates of occupancy, all January
# 2025 to June 2026 as reported; then applications and approvals for 2025 (a25,
# p25) and January to June 2026 (a26, p26), null where not reported.
_DATA = json.loads((ROOT / "adu-permits" / "_data" / "places.json").read_text())
PLACES = _DATA["places"]
# When this page's figures were last read from the CSV; CHECKED is the date the town pages show.
READ = _DATA["read"]
TOP = 10

# The towns with a page under /towns/ (and Marshfield), in table order.
TOWN_SLUGS = [
    ("Plymouth", "plymouth"), ("Milton", "milton"), ("Marshfield", "marshfield"), ("Hanover", "hanover"),
    ("Scituate", "scituate"), ("Kingston", "kingston"), ("Pembroke", "pembroke"), ("Duxbury", "duxbury"),
    ("Hull", "hull"), ("Norwell", "norwell"), ("Hanson", "hanson"), ("Hingham", "hingham"),
    ("Weymouth", "weymouth"), ("Cohasset", "cohasset"), ("Acton", "acton"), ("Bedford", "bedford"),
    ("Bellingham", "bellingham"), ("Belmont", "belmont"), ("Boxborough", "boxborough"),
    ("Carlisle", "carlisle"), ("Concord", "concord"), ("Dighton", "dighton"), ("Dover", "dover"),
    ("Harvard", "harvard"), ("Hopkinton", "hopkinton"), ("Lakeville", "lakeville"), ("Lincoln", "lincoln"),
    ("Maynard", "maynard"), ("Medway", "medway"), ("Natick", "natick"), ("Sherborn", "sherborn"),
    ("Sudbury", "sudbury"), ("Upton", "upton"), ("Wakefield", "wakefield"), ("Wellesley", "wellesley"),
    ("Winthrop", "winthrop"), ("Woburn", "woburn"), ("East Bridgewater", "east-bridgewater"),
    ("Grafton", "grafton"), ("Leicester", "leicester"), ("Marion", "marion"), ("Nahant", "nahant"),
    ("Shrewsbury", "shrewsbury"), ("Southborough", "southborough"), ("Westford", "westford"),
]
_BY_NAME = {p["name"]: p for p in PLACES}
TOWNS = [{"name": name, "slug": slug} | _BY_NAME[name] for name, slug in TOWN_SLUGS]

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


def span(p):
    """The months a place's figures cover."""
    return {("full", "half"): "January 2025 to June 2026", ("half", "half"): "January to June of 2025 and 2026",
            ("full", "none"): "January to December 2025 only", ("half", "none"): "January to June 2025 only",
            ("none", "half"): "January to June 2026 only", ("none", "none"): "Did not answer the state's surveys"}[p["y25"], p["y26"]]


def split_note(p):
    """The approvals split, after the months in the full list; the lookup reads both from there."""
    return f'; {p["det"]:,} detached, {p["att"]:,} attached or inside the house' if p["appr"] else ""


def highest():
    """The TOP places by ADUs approved, plus any tied with the last of them."""
    ranked = sorted((p for p in PLACES if reported(p)), key=lambda p: (-p["appr"], p["name"]))
    return [p for p in ranked if p["appr"] >= ranked[TOP - 1]["appr"]]


def every_town(published, c):
    """The lookup, the folded table of all places it reads from, and the highest list."""
    e = html.escape
    slug = {t["name"]: t["slug"] for t in TOWNS}
    label = lambda p: (f'<a href="../towns/{slug[p["name"]]}.html">{e(p["name"])}</a>' if slug.get(p["name"]) in published else e(p["name"]))
    out = ['        <h2 id="find">Find your city or town</h2>',
           f'        <p>All {len(PLACES)} Massachusetts cities and towns, as each reported to the state{c(["csv"])}.</p>',
           '        <form class="nl-quickcheck" id="nl-permit-form" action="./" method="get" hidden>',
           '          <label for="nl-permit-place">City or town</label>',
           '          <input class="nl-input" type="text" id="nl-permit-place" name="place" list="nl-permit-places" autocomplete="off" placeholder="For example, Lowell">',
           '          <datalist id="nl-permit-places"></datalist>',
           '          <button type="submit" class="nl-btn nl-btn-primary">Show the figures</button>',
           '          <div id="nl-permit-result" class="nl-qc-result" aria-live="polite" hidden></div>',
           '        </form>',
           '        <details class="nl-steps-fold">',
           f'          <summary class="nl-btn nl-btn-ghost"><span class="nl-steps-fold-show">All {len(PLACES)} cities and towns</span><span class="nl-steps-fold-hide">Hide the {len(PLACES)} cities and towns</span></summary>',
           '          <table id="nl-permit-table" aria-label="All 351 cities and towns">',
           '            <thead><tr><th scope="col">City or town</th><th scope="col">Applications</th><th scope="col">Approved</th></tr></thead>',
           '            <tbody>']
    for p in sorted(PLACES, key=lambda p: p["name"]):
        out.append(f'              <tr><th scope="row">{label(p)}<br><span class="nl-post-note">{e(span(p), quote=False)}{split_note(p)}</span></th><td>{n(p["apps"])}</td><td>{n(p["appr"])}</td></tr>')
    out += ['            </tbody>', '          </table>', '        </details>']
    top = highest()
    ties = len([p for p in top if p["appr"] == top[-1]["appr"]])
    tied = f' {("", "", "Two", "Three", "Four", "Five", "Six")[ties] if ties < 7 else ties} places tie at {top[-1]["appr"]}, so {len(top)} are shown.' if len(top) > TOP else ""
    out.append('        <h2 id="highest">Highest by ADUs approved</h2>')
    out.append(f'        <p>Our sort of the state\'s figures, highest first, January 2025 to June 2026{c(["csv"])}.{tied} The table above gives the months each one reported. A bigger place has more houses to add one to.</p>')
    out.append('        <table aria-labelledby="highest">\n          <thead><tr><th scope="col">City or town</th><th scope="col">Applications</th><th scope="col">Approved</th></tr></thead>\n          <tbody>')
    for p in top:
        out.append(f'            <tr><th scope="row">{label(p)}</th><td>{n(p["apps"])}</td><td>{n(p["appr"])}</td></tr>')
    out.append('          </tbody>\n        </table>')
    out += split_section(label, c)
    return out


# Reads the folded table, so the page carries each figure once. Without it the form stays hidden and the fold is the way in.
LOOKUP_SCRIPT = """  <script>
    (function () {
      var form = document.getElementById('nl-permit-form');
      var input = document.getElementById('nl-permit-place');
      var list = document.getElementById('nl-permit-places');
      var out = document.getElementById('nl-permit-result');
      var table = document.getElementById('nl-permit-table');
      if (!form || !input || !list || !out || !table) return;
      var places = {};
      Array.prototype.forEach.call(table.tBodies[0].rows, function (row) {
        var link = row.cells[0].querySelector('a');
        var name = (link || row.cells[0].firstChild).textContent.trim();
        places[name.toLowerCase()] = {
          name: name, href: link && link.getAttribute('href'),
          span: row.cells[0].querySelector('.nl-post-note').textContent.split('; ')[0],
          split: row.cells[0].querySelector('.nl-post-note').textContent.split('; ')[1],
          apps: row.cells[1].textContent, appr: row.cells[2].textContent
        };
        var option = document.createElement('option');
        option.value = name;
        list.appendChild(option);
      });
      form.classList.add('is-js');
      form.hidden = false;
      function line(text) {
        var p = document.createElement('p');
        p.textContent = text;
        out.appendChild(p);
        return p;
      }
      function show(place) {
        out.textContent = '';
        if (!place) {
          line('No Massachusetts city or town has that name. Pick one from the list as you type.');
        } else if (place.apps === 'not reported') {
          line(place.name + ' did not answer the state\u2019s surveys, so there is no figure for it. That is not a zero.');
        } else {
          line(place.name + ': ' + place.apps + (place.apps === '1' ? ' application, ' : ' applications, ') + place.appr + ' approved, ' + place.span + '.' + (place.split ? ' Of those approved: ' + place.split + '.' : ''));
        }
        if (place && place.href) {
          var a = document.createElement('a');
          a.href = place.href;
          a.textContent = place.name + ' ADU rules and bylaw';
          line('').appendChild(a);
        }
        out.hidden = false;
        out.classList.add('is-match');
      }
      function typed() { return places[input.value.trim().toLowerCase()]; }
      input.addEventListener('input', function () { if (typed()) show(typed()); });
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        show(typed());
        if (window.gtag && typed()) gtag('event', 'permit_lookup', {place: typed().name});
      });
    })();
  </script>"""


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
            f"{appr} from January 2025 through June 2026, as the town reported them.{split_sentence(t)}")


def split_sentence(t):
    """The approvals split the state's way: detached, and attached or interior."""
    if not t["appr"]:
        return ""
    det, att = t["det"], t["att"]
    if t["appr"] == 1:
        return " The one approved was " + ("detached." if det else "attached or inside the house.")
    if not att:
        return f" All {det} were detached."
    if not det:
        return f" All {att} were attached or inside the house."
    return f" Of the {t['appr']} approved, {det} {was(det)} detached and {att} {was(att)} attached or inside the house."


def was(x):
    return "was" if x == 1 else "were"


SPLIT_MIN = 10
SPLIT_TOP = 5


def split_section(label, c):
    """Statewide split, then the places with SPLIT_MIN or more approvals that lean furthest each way."""
    done = [p for p in PLACES if reported(p) and p["appr"]]
    for p in done:
        if p["det"] + p["att"] != p["appr"]:
            raise SystemExit(f"build-permits: {p['name']} detached plus attached is not the approved total")
    det, att = sum(p["det"] for p in done), sum(p["att"] for p in done)
    pool = [p for p in done if p["appr"] >= SPLIT_MIN]
    share = lambda p: p["det"] / p["appr"]
    lists = [("Highest share detached", sorted(pool, key=lambda p: (-share(p), -p["appr"], p["name"]))[:SPLIT_TOP]),
             ("Highest share attached or inside the house", sorted(pool, key=lambda p: (share(p), -p["appr"], p["name"]))[:SPLIT_TOP])]
    out = ['        <h2 id="split">Backyard or attached</h2>',
           f'        <p>Of the {det + att:,} ADUs approved statewide from January 2025 to June 2026, {det:,} were detached and {att:,} were attached or inside the house, our sum of the state\'s town figures{c(["csv"])}. The {len(pool)} places with {SPLIT_MIN} or more approvals range from one end to the other. These are the {SPLIT_TOP} at each end, by share; where shares tie, the place with more approvals comes first.</p>']
    for title, rows in lists:
        out.append(f'        <h3>{title}</h3>')
        out.append(f'        <table aria-label="{title}">\n          <thead><tr><th scope="col">City or town</th><th scope="col">Detached</th><th scope="col">Attached or inside</th></tr></thead>\n          <tbody>')
        for p in rows:
            out.append(f'            <tr><th scope="row">{label(p)}</th><td>{n(p["det"])}</td><td>{n(p["att"])}</td></tr>')
        out.append('          </tbody>\n        </table>')
    return out


def page():
    e = html.escape
    order = [s["id"] for s in SOURCES]
    c = lambda ids: bt.cite(ids, order)
    published = {t["slug"] for t in bt.released([json.loads(p.read_text()) for p in bt.DATA.glob("*.json")])}
    groups = by_region()
    title = "ADU permits in Massachusetts, by city and town"
    desc = (f"State figures for ADU applications and approvals in all {len(PLACES)} Massachusetts cities and towns, January 2025 to June 2026, "
            "from the state's ADU survey, with the statewide totals and every source linked.")
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "@id": f"{SITE}/{PATH}#webpage", "url": f"{SITE}/{PATH}", "name": title,
             "description": desc, "isPartOf": {"@id": f"{SITE}/#website"}, "publisher": {"@id": f"{SITE}/#organization"},
             "dateModified": READ, "citation": [s["url"] for s in SOURCES], "inLanguage": "en-US"},
            {"@type": "Dataset", "@id": f"{SITE}/{PATH}#dataset",
             "name": "ADU applications and approvals by Massachusetts city and town, January 2025 to June 2026",
             "description": "ADU building permit applications, approvals (detached and attached) and certificates of occupancy for the 351 cities and towns of Massachusetts, as reported by municipal building officials to the Massachusetts Executive Office of Housing and Livable Communities in its ADU surveys of July 2025, January 2026 and July 2026.",
             "url": f"{SITE}/{PATH}", "isBasedOn": CSV_URL,
             "creator": {"@type": "Organization", "name": "Massachusetts Executive Office of Housing and Livable Communities",
                         "url": "https://www.mass.gov/orgs/executive-office-of-housing-and-livable-communities"},
             "publisher": {"@type": "Organization", "@id": f"{SITE}/#organization", "name": "NestLonger", "url": f"{SITE}/"},
             "license": {"@type": "CreativeWork", "name": "Mass.gov Terms of Use", "url": "https://www.mass.gov/massgov-terms-of-use"},
             "temporalCoverage": "2025-01-01/2026-06-30",
             "spatialCoverage": {"@type": "Place", "name": "Massachusetts"},
             "variableMeasured": ["ADU applications", "ADUs approved", "Detached ADUs approved", "Attached ADUs approved", "Certificates of occupancy"],
             "dateModified": READ, "inLanguage": "en-US"},
        ],
    }
    head = bt.head(title, desc, PATH, jsonld).replace(
        "Source: towns/_data/*.json. Rebuild: python3 tools/build-towns.py",
        "Source: tools/build-permits.py. Rebuild: python3 tools/build-permits.py")
    out = [head, bt.NAV.replace("@@SRC@@", SRC), ""]
    out.append('  <article class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append('      <div class="nl-eyebrow"><a href="../towns/">Town ADU rules</a> · Permit data</div>')
    out.append(f'      <h1 class="nl-blog-h1">{e(title)}</h1>')
    out.append(f'      <p class="nl-blog-lede">How many ADUs has your city or town approved? Applications and approvals for accessory dwelling units since the state law changed. Every figure is the state\'s, from the ADU survey of local building officials{c(["tracker", "csv"])}. Checked <time datetime="{READ}">{bt.human(READ)}</time>.</p>')
    out.append('      <div class="nl-post-body">')
    out.append('        <h2 id="statewide">Statewide</h2>\n        <ul>')
    for text, ids in STATE:
        out.append(f'          <li>{e(text)}{c(ids)}</li>')
    out.append('        </ul>')
    out += every_town(published, c)
    out.append(f'        <p>Below, by region, the towns with an ADU page here: applications for an ADU building permit and ADUs approved from January 2025 to June 2026, as each town reported them to the state{c(["csv"])}. Towns that did not answer a survey have no figures for that period, so a low number can mean a short reporting period rather than few projects. A town that answered neither survey shows as not reported, not as zero. Each town name links to its ADU rules. The last row of each table is our sum of that table\'s reporting towns, from the state\'s figures; the state does not publish a total for a region.</p>')
    for region, towns in groups:
        out.append(f'        <h2 id="{region_id(region)}">{e(region)}</h2>')
        out.append(f'        <table aria-labelledby="{region_id(region)}">\n          <thead><tr><th scope="col">Town</th><th scope="col">Applications</th><th scope="col">Approved</th></tr></thead>\n          <tbody>')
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
                detail = (f'{n(t["apps"])} application{"" if t["apps"] == 1 else "s"} and {n(t["appr"])} ADU{"" if t["appr"] == 1 else "s"} approved: {n(t["det"])} detached and {n(t["att"])} attached or inside the house. '
                          f'{n(t["coo"])} with a certificate of occupancy. {periods(t)}')
                if t["appr"] > t["apps"] or t["coo"] > t["appr"]:
                    detail += " The figures do not add up as a sequence; they are shown as the town reported them."
            rules = (f' <a href="../towns/{t["slug"]}.html">{e(t["name"])} ADU rules and bylaw</a>.'
                     if t["slug"] in published else "")
            out.append(f'          <p>{e(detail)}{c(["csv"])}{rules}</p>')
        out.append('        </details>')
    out.append('        <h2 id="reading">How to read these figures</h2>\n        <ul>')
    out.append(f'          <li>The state surveyed municipal building officials in July 2025, January 2026 and July 2026. The 2026 figures are from 265 responses to the July 2026 survey; 293 municipalities responded to one or both 2025 surveys{c(["tracker"])}.</li>')
    out.append(f'          <li>Building officials are required to record the number, type, location, cost and size of ADUs applied for and approved, and to share it with the state on request, under 760 CMR 71.04{c(["tracker"])}.</li>')
    out.append(f'          <li>An approval is a building permit issued for an ADU{c(["tracker"])}.</li>')
    out.append('          <li>The figures are as each town reported them and are not checked by NestLonger. They change when the state publishes a new survey; this page is updated from the next one.</li>')
    out.append('        </ul>')
    out.append('        <h2 id="next">If you are thinking about one</h2>')
    out.append('        <p>What a town allows comes from its own bylaw and the state rules: see <a href="../towns/">ADU rules by town</a>, or pick a town in the <a href="../adu-planner/">ADU planner</a> to see its rules next to the state planning and financing programs. Cost figures, each with its source, are on <a href="../adus.html">our ADU page</a>.</p>')
    out.append(f'        <p><a class="nl-btn nl-btn-primary" href="../start/?src={SRC}">Get a free plan</a></p>')
    out.append('      </div>')
    out.append('      <div class="nl-post-sources">\n        <h2>Sources</h2>\n        <ol>')
    for i, s in enumerate(SOURCES, 1):
        out.append(f'          <li id="src-{i}"><a href="{e(s["url"], quote=True)}">{e(s["name"])}</a>.</li>')
    out.append('        </ol>\n      </div>')
    out.append(bt.plan("end", SRC))
    out.append('    </div>\n  </article>\n')
    out += [bt.FOOTER, "", bt.NAV_SCRIPT, LOOKUP_SCRIPT, "</body>", "</html>", ""]
    return "\n".join(out)


LLMS_START = "<!-- PERMITS:START -->"
LLMS_END = "<!-- PERMITS:END -->"


def update_llms():
    p = ROOT / "llms.txt"
    t = p.read_text()
    block = "\n".join([LLMS_START, "",
                       f"- [ADU permits in Massachusetts, by city and town]({SITE}/{PATH}): ADU applications and approvals for all {len(PLACES)} Massachusetts cities and towns, January 2025 to June 2026, from the state's ADU survey of building officials, with the statewide totals and every figure sourced to mass.gov.",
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
