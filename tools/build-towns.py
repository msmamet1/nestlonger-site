#!/usr/bin/env python3
"""Render the town ADU rules pages from their data files.

    python3 tools/build-towns.py

Each town is one file, towns/_data/<slug>.json, holding the town's ADU rules
as read from its own primary sources on the date in "checked", with the source
URLs. This script renders towns/<slug>.html for every data file and rewrites
towns/index.html to list them. The data files are the single source for every
fact: edit the JSON, never the generated HTML. The ADU planner reads the same
files.

The statewide rules block is defined once here, sourced to mass.gov, and
appears on every town page.

Rules that bind every fact here (CLAUDE.md): every rule carries a numbered
source; a fact the town's source does not state is left out, never filled from
memory or a third-party summary; no cost figure, no coverage claim, no bare
scope quantifier, no named business or individual.

Staged release: a data file with "release": "staged" still renders its page,
live but with noindex and <meta name="nl-release" content="staged">, and the
town is left out of /towns/, llms.txt, the ADU planner and the permit page's
links, so the sitemap generator skips it. Removing the key releases it on the
next build. Rules: the publishing pace in the operating repo.

Standard library only.
"""

import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "towns" / "_data"
OUT = ROOT / "towns"
SITE = "https://www.nestlonger.com"

STATE_SOURCES = [
    {"id": "state-adu", "name": "Executive Office of Housing and Livable Communities, \"Accessory Dwelling Units\", mass.gov",
     "url": "https://www.mass.gov/info-details/accessory-dwelling-units"},
    {"id": "state-faq", "name": "Executive Office of Housing and Livable Communities, \"Accessory Dwelling Unit (ADU) - FAQs\", mass.gov",
     "url": "https://www.mass.gov/info-details/accessory-dwelling-unit-adu-faqs"},
    {"id": "state-reg", "name": "760 CMR 71.00: Protected Use Accessory Dwelling Units, mass.gov",
     "url": "https://www.mass.gov/regulations/760-CMR-7100-protected-use-accessory-dwelling-units"},
]

DRAFT_ID = "faq-what-would-the-proposed-2026-changes-do"
DRAFT_REDLINE = "https://www.mass.gov/doc/informational-draft-adu-regulations-redlines/download"

# (text, source ids[, trailing HTML link])
STATE_RULES = [
    ("Since February 2, 2025, one ADU is allowed by right in every zoning district where a single-family home is allowed by right. A town cannot require a special permit or other discretionary zoning approval for it.", ["state-adu", "state-faq"]),
    ("The state size cap is the smaller of 900 square feet or half the gross floor area of the main house. A town can allow a larger ADU, not a smaller one.", ["state-adu", "state-faq"]),
    ("The ADU needs a separate entrance, from outside or through a shared hall that meets the state building code for safe egress.", ["state-adu"]),
    ("A town cannot require that the owner live on the property, or that the ADU's occupant be family.", ["state-adu"]),
    ("A town cannot require more than one parking space for an ADU, or any space for an ADU within 0.5 miles of a commuter rail, subway, ferry or bus station.", ["state-adu"]),
    ("A town can set reasonable rules on site plan review, Title 5 septic, setbacks, bulk and height, and can restrict or prohibit short-term rentals.", ["state-adu", "state-faq"]),
    ("Every ADU needs a building permit and has to meet local codes.", ["state-faq"]),
    ("The state proposed revisions to 760 CMR 71.00 in 2026; the public comment period closed October 9. These pages are rechecked when revisions take effect.", ["state-adu", "state-reg"],
     f'<a href="index.html#{DRAFT_ID}">What the proposed changes would do</a>.'),
]

S40A_1A = "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleVII/Chapter40A/Section1A"
S40A_3 = "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleVII/Chapter40A/Section3"
STATE_FAQ = "https://www.mass.gov/info-details/accessory-dwelling-unit-adu-faqs"
BOSTON_ADU = "https://www.boston.gov/departments/housing/accessory-dwelling-units-adus-boston"

# The state-law questions on /towns/. Answers are HTML with inline source links;
# the FAQPage JSON-LD gets the same text with the tags stripped. @@TOWN@@ is the
# first listed town's page. Sources read 2026-12-13.
HUB_FAQ = [
    # Scope and HOA answers from the state ADU FAQ, read 2026-12-15 (page updated October 14, 2026).
    ("Does the Massachusetts ADU law apply in every city and town?",
     'Every one except Boston. The state law that allows one ADU by right in a single-family zoning district took effect on '
     f'February 2, 2025, and it applies to <a href="{STATE_FAQ}">350 cities and towns, all but the City of Boston</a>, because Boston is not '
     'subject to the Zoning Act, M.G.L. c.40A, that the law changed. Boston sets its own ADU rules, on the '
     f'<a href="{BOSTON_ADU}">City of Boston ADU page</a>. Since that date, a local bylaw that conflicts with the state law cannot be '
     'enforced against a protected ADU. Each town\'s page in the list above, such as @@TOWN@@, states its own rules.'),
    ("How big can an ADU be in Massachusetts?",
     'Under the state Zoning Act, an ADU can be no larger than half the gross floor area of the main house or 900 square feet, '
     f'whichever is smaller (<a href="{S40A_1A}">M.G.L. c.40A, section 1A</a>). A town cannot set its own cap below 900 square feet, '
     f'but it can allow a larger ADU (<a href="{STATE_FAQ}">the state ADU FAQ</a>). The table above lists the <a href="#bigger-adus">towns that allow a bigger ADU</a>, and each town\'s page states that town\'s own size rule.'),
    # Draft regulation, read 2026-12-23: the state ADU page and the tracked changes in the redline (.docx).
    # When the final rules are filed, this answer and the last STATE_RULES line both change.
    ("What would the proposed 2026 changes to the Massachusetts ADU rules do?",
     '<p class="nl-faq-a nl-faq-lead">Nothing yet: they are proposed, not in effect. On December 23, 2026, '
     f'<a href="{STATE_SOURCES[0]["url"]}">the state\'s ADU page</a> still said it “is proposing revisions”; comments closed October 9, 2026. '
     f'<a href="{DRAFT_REDLINE}">The state\'s draft</a> would:</p>\n'
     '            <ul class="nl-faq-a nl-faq-steps">\n'
     '              <li>stop a town from requiring a separate or shared septic system for the ADU, or wastewater rules stricter than the state\'s;</li>\n'
     '              <li>put a minimum lot area for the ADU on the list of prohibited rules;</li>\n'
     '              <li>leave common areas, enclosed outside stairs and areas used mainly as a way out off the ADU\'s floor area;</li>\n'
     '              <li>name sheds, garages and gazebos as buildings whose setback and height rules an ADU can be compared with;</li>\n'
     '              <li>say that requiring rentals of more than 32 days in a row is not a short-term rental rule.</li>\n'
     '            </ul>\n'
     '            <p class="nl-faq-a">Until new rules are filed, the rules on each town\'s page stand. Ask the building department which version applies on the day you file.</p>',
     DRAFT_ID),
    ("Do you need a special permit for an ADU in Massachusetts?",
     'Not for one ADU in a single-family zoning district. Since February 2, 2025, no town bylaw may require a special permit or other '
     'discretionary zoning approval for a single ADU, or for renting it, in a single-family district '
     f'(<a href="{S40A_3}">M.G.L. c.40A, section 3</a>; <a href="{STATE_FAQ}">the state ADU FAQ</a>). A town can still apply reasonable rules, '
     'such as site plan review, setbacks, bulk and height, and Title 5 septic, and can restrict short-term rentals. A second ADU on the same lot '
     'needs a special permit, and every ADU needs a building permit. Each town\'s page in the list above, such as @@TOWN@@, states its own rules.'),
    ("Does the owner have to live on the property, and how much parking can a town require?",
     'No owner has to live there: a town cannot require the owner to live in either the ADU or the main house. A town can require at most one '
     'added parking space for an ADU, and none for an ADU within 0.5 miles of a commuter rail station, subway station, ferry terminal or bus station '
     f'(<a href="{S40A_3}">M.G.L. c.40A, section 3</a>). Each town\'s page in the list above states its own parking and use rules.'),
    # Septic answer from the state ADU FAQ, read 2026-12-14 (page updated October 14, 2026).
    ("Can a town require a new septic system for an ADU?",
     'A town must apply the state\'s Title 5 septic rules when it permits an ADU, and the state ADU FAQ says '
     f'<a href="{STATE_FAQ}">“a homeowner may be required to upgrade their septic system to comply with both Title 5 and local regulations”</a>. '
     'A local rule that goes beyond Title 5, such as added septic capacity, a separate system or an entirely new one, must pass the '
     'reasonableness test in 760 CMR 71.03(3)(a): the town has to show it serves a legitimate municipal interest and does not impose '
     'excessive costs without significantly advancing that interest. Ask the town\'s board of health what your lot\'s system needs before '
     'pricing the unit. Each town\'s page in the list above links its own bylaw.'),
    ("Can a homeowners association stop you from building an ADU in Massachusetts?",
     'It can. The state ADU law does not address homeowners associations, and the state ADU FAQ says '
     f'<a href="{STATE_FAQ}">“An HOA may allow or restrict development of an ADU so long as it follows all rules and regulations established within its rules.”</a> '
     'Read the association\'s own rules before you design the unit, and ask your city or town\'s building department what the permit needs. '
     'The state FAQ calls the question location, property and fact specific, so a lawyer or other qualified adviser can say what the rules allow on your lot.'),
]


def hub_faq(towns):
    """(visible HTML block, FAQPage JSON-LD node) for the state-law questions."""
    first = towns[0]
    link = f'<a href="{first["slug"]}.html">{html.escape(first["name"])}</a>'
    items, entities = [], []
    for q, a, *own_id in HUB_FAQ:
        a = a.replace("@@TOWN@@", link)
        fid = "faq-" + re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")[:60].rstrip("-")
        fid = own_id[0] if own_id else fid
        # An answer that needs a list brings its own blocks; a plain one is a single paragraph.
        body = a if a.startswith("<p") else f'<p class="nl-faq-a">{a}</p>'
        items.append(f"""          <details class="nl-faq-item" id="{fid}">
            <summary><h3 class="nl-faq-q">{html.escape(q)}</h3></summary>
            {body}
          </details>""")
        plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", a)).strip()
        entities.append({"@type": "Question", "name": q,
                         "acceptedAnswer": {"@type": "Answer", "text": html.unescape(plain)}})
    block = "\n".join([
        '      <section class="nl-post-faq" id="state-law">',
        '        <h2>What the state law sets</h2>',
        '        <div class="nl-faq-list">',
        *items,
        '        </div>',
        '        <script id="nl-faq-open">(function(){function o(){var h=decodeURIComponent(location.hash.slice(1));'
        'if(!h)return;var d=document.getElementById(h);if(d&&d.tagName==="DETAILS")d.open=true;}'
        'o();window.addEventListener("hashchange",o);})();</script>',
        '      </section>',
    ])
    node = {"@type": "FAQPage", "@id": f"{SITE}/towns/#faq", "url": f"{SITE}/towns/",
            "isPartOf": {"@id": f"{SITE}/towns/#webpage"}, "mainEntity": entities}
    return block, node


NAV = """  <header class="nl-nav">
    <div class="nl-nav-inner">
      <a href="../index.html" class="nl-wordmark" aria-label="NestLonger">Nest<span>Longer</span></a>
      <nav class="nl-nav-links">
        <a href="../grab-bars.html">Grab bars</a>
        <a href="../adus.html">ADUs</a>
        <a href="../partners.html">For partners</a>
        <a href="../blog/">Blog</a>
        <a href="../start/?src=@@SRC@@" class="nl-btn nl-btn-primary nl-btn-sm">Get a free plan</a>
        <details class="nl-nav-mobile">
          <summary aria-label="Menu"><svg width="18" height="12" viewBox="0 0 18 12" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M1 1h16M1 6h16M1 11h16"/></svg></summary>
          <div class="nl-nav-mobile-panel">
          <a href="../grab-bars.html">Grab bars</a>
          <a href="../adus.html">ADUs</a>
          <a href="../partners.html">For partners</a>
          <a href="../blog/">Blog</a>
          </div>
        </details>
      </nav>
    </div>
  </header>"""

FOOTER = """  <footer class="nl-footer">
    <div class="nl-footer-inner">
      <div class="nl-footer-brand">
        <div class="nl-wordmark nl-wordmark-footer">Nest<span>Longer</span></div>
        <div class="nl-footer-tag">Stay home, safely.</div>
        <p class="nl-footer-blurb">
          NestLonger helps adult children get ahead of the hard stuff, before the crisis forces their hand.
        </p>
      </div>
      <div class="nl-footer-cols">
        <div class="nl-footer-col">
          <div class="nl-footer-col-h">Verticals</div>
          <a href="../grab-bars.html">Grab bars</a>
          <a href="../adus.html">ADUs</a>
          <a href="../towns/">Town ADU rules</a>
          <a href="../adu-planner/">ADU planner</a>
          <a href="../adu-permits/">ADU permit data</a>
        </div>
        <div class="nl-footer-col">
          <div class="nl-footer-col-h">Company</div>
          <a href="../partners.html">For partners</a>
          <a href="../about.html">About</a>
          <a href="../blog/">Blog</a>
        </div>
        <div class="nl-footer-col">
          <div class="nl-footer-col-h">Legal</div>
          <a href="../privacy.html">Privacy policy</a>
        </div>
      </div>
    </div>
    <div class="nl-footer-fine">© 2026 NestLonger. The home you love, for as long as possible.</div>
  </footer>"""


def plan(place, src):
    """The plan block, empty: tools/sync-shared-links.py writes what goes in it."""
    return f'      <aside class="nl-post-cta nl-plan-start" data-plan="{place}" data-src="{src}"></aside>'


NAV_SCRIPT = """  <script>
    (function () {
      var nav = document.querySelector('.nl-nav');
      if (!nav) return;
      var onScroll = function () { nav.classList.toggle('is-scrolled', window.scrollY > 40); };
      onScroll();
      window.addEventListener('scroll', onScroll, { passive: true });
    })();
  </script>"""


def css_href():
    """Use the fingerprint the rest of the site is linking right now."""
    m = re.search(r'assets/styles\.css\?v=([0-9a-f]+)', (ROOT / "about.html").read_text())
    return f"../assets/styles.css?v={m.group(1)}"


STAGED_META = """  <meta name="robots" content="noindex" />
  <meta name="nl-release" content="staged" />"""


def is_staged(t):
    """True when a town's data file holds back its release (publishing pace)."""
    r = t.get("release")
    if r not in (None, "staged"):
        sys.exit(f"{t.get('slug')}: release must be \"staged\" or absent, not {r!r}")
    return r == "staged"


def released(towns):
    return [t for t in towns if not is_staged(t)]


def page_title(title):
    """The title with the site's name after it, or alone when the two are over 60 characters:
    search results cut a longer one, and print the site's name themselves."""
    full = f"{title}, NestLonger"
    return full if len(full) <= 60 else title


def head(title, description, path, jsonld, staged=False):
    e = html.escape
    url = f"{SITE}/{path}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <!-- GENERATED FILE - do not edit by hand. Source: towns/_data/*.json. Rebuild: python3 tools/build-towns.py -->
  <title>{e(page_title(title))}</title>
  <meta name="description" content="{e(description, quote=True)}" />
  <link rel="canonical" href="{url}" />{chr(10) + STAGED_META if staged else ""}

  <meta property="og:type" content="website" />
  <meta property="og:url" content="{url}" />
  <meta property="og:title" content="{e(title, quote=True)}" />
  <meta property="og:description" content="{e(description, quote=True)}" />
  <meta property="og:site_name" content="NestLonger" />

  <meta name="twitter:card" content="summary" />
  <meta name="twitter:title" content="{e(title, quote=True)}" />
  <meta name="twitter:description" content="{e(description, quote=True)}" />

  <link rel="icon" type="image/png" href="../assets/favicon.png" />
  <link rel="preload" href="../assets/fonts/literata-latin.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="stylesheet" href="{css_href()}" />

  <script async src="https://www.googletagmanager.com/gtag/js?id=G-D2CB1LRG5P"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    if (navigator.webdriver || /bot|crawl|spider|slurp|headless|lighthouse/i.test(navigator.userAgent) || !/AppleWebKit|Firefox/.test(navigator.userAgent)) window['ga-disable-G-D2CB1LRG5P'] = true;
    gtag('config', 'G-D2CB1LRG5P');
  </script>

  <script type="application/ld+json">
{json.dumps(jsonld, indent=2, ensure_ascii=False)}
  </script>
</head>
<body id="top">
"""


REGION_ORDER = ["South Shore", "Southeastern Massachusetts", "Greater Boston", "MetroWest", "Central Massachusetts"]


def region_id(region):
    return "region-" + re.sub(r"[^a-z]+", "-", region.lower()).strip("-")


def by_region(towns):
    """[(region, towns)] in REGION_ORDER, each town in the build order."""
    groups = {}
    for t in towns:
        groups.setdefault(t.get("region", "South Shore"), []).append(t)
    unknown = set(groups) - set(REGION_ORDER)
    if unknown:
        sys.exit(f"build-towns: add region(s) {sorted(unknown)} to REGION_ORDER")
    return [(r, groups[r]) for r in REGION_ORDER if r in groups]


def human(d):
    y, m, dd = (int(x) for x in d.split("-"))
    return date(y, m, dd).strftime("%B %-d, %Y")


def cite(ids, order):
    nums = sorted(order.index(i) + 1 for i in ids)
    return "".join(f'<sup><a href="#src-{n}">[{n}]</a></sup>' for n in nums)


def office_block(t):
    """"Who to call in <Town>": the building office from the town's own page, in the "office" object.

    name, address, phone, src and checked are always there; hours, inspector_hours, permit_name,
    permit_url, filing and phone_note only where the town publishes them, and a missing one
    prints nothing. Offices only: no staff names and no direct lines to a person.
    """
    o = t.get("office")
    if not o:
        return []
    e = html.escape
    main, _, ext = o["phone"].partition(" ext. ")
    digits = re.sub(r"\D", "", main)
    if len(digits) != 10:
        sys.exit(f'{t["slug"]}: bad office phone {o["phone"]!r}')
    phone = f'<a href="tel:+1{digits}{"," + ext if ext else ""}" style="white-space:nowrap">{e(main)}</a>'
    phone += (f" ext. {e(ext)}" if ext else "") + (f', {e(o["phone_note"])}' if o.get("phone_note") else "")
    filing = []
    if o.get("permit_url"):
        # A named system is an online one; a "the town's ..." name describes the page itself.
        name = o["permit_name"]
        link = f'<a href="{e(o["permit_url"], quote=True)}">'
        filing.append(f"See {link}{e(name)}</a>." if name.startswith("the ") else f"Online, through {link}{e(name)}</a>.")
    if o.get("filing"):
        filing.append(e(o["filing"]))
    rows = [("Office", f'{e(o["name"])}<br>{e(o["address"])}'), ("Phone", phone),
            ("Open", e(o.get("hours", ""))), ("Inspector takes questions", e(o.get("inspector_hours", ""))),
            ("Where to file", " ".join(filing))]
    out = [f'        <h2 id="who-to-call">Who to call in {e(t["name"])}</h2>', "        <table>\n          <tbody>"]
    out += [f'            <tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in rows if v]
    out.append("          </tbody>\n        </table>")
    out.append(f'        <p class="nl-post-meta">Source: <a href="{e(o["src"], quote=True)}">{e(t["name"])}, {e(o["name"])}</a>, '
               f'read <time datetime="{o["checked"]}">{human(o["checked"])}</time>. {"Hours change, so call" if o.get("hours") or o.get("inspector_hours") else "Call"} before you go.</p>')
    return out


TOWN_PHONE = re.compile(r"\b\d{3}-\d{3}-\d{4}\b")


def only_here(t, order):
    """What is true in this town and nowhere else here, from the "only_here" object: a heading, a first
    line, up to four points with a bold start, each with its sources, and an optional last line."""
    o = t.get("only_here")
    if not o:
        return []
    if len(o["points"]) > 4:
        sys.exit(f'{t["slug"]}: only_here has more than four points')
    e = html.escape

    def words(item):
        text = TOWN_PHONE.sub(lambda m: f'<a href="tel:+1{m[0].replace("-", "")}" style="white-space:nowrap">{m[0]}</a>', e(item["text"], quote=False))
        for label, url in item.get("links", {}).items():
            if e(label, quote=False) not in text:
                sys.exit(f'{t["slug"]}: only_here link words {label!r} are not in its text')
            text = text.replace(e(label, quote=False), f'<a href="{e(url, quote=True)}">{e(label, quote=False)}</a>', 1)
        return text + cite(item["src"], order)

    out = [f'        <h2 id="only-here">{e(o["heading"], quote=False)}</h2>', f'        <p>{words(o["intro"])}</p>', "        <ul>"]
    out += [f'          <li><strong>{e(p["bold"], quote=False)}</strong> {words(p)}</li>' for p in o["points"]]
    return out + ["        </ul>"]


def breadcrumb(bid, trail):
    """BreadcrumbList for the visible trail; the last item is the page itself and carries no URL."""
    items = []
    for n, (label, url) in enumerate(trail, 1):
        item = {"@type": "ListItem", "position": n, "name": label}
        if url:
            item["item"] = url
        items.append(item)
    return {"@type": "BreadcrumbList", "@id": bid, "itemListElement": items}


# Town questions (spec town-page-faq): each answer is the town's own fact row, worded as the
# question a family searches ("<town> adu"), with the same citations. A conflict on the same
# topic adds one pointer sentence, so the answer never reads as settled where it is not.
TOWN_FAQ = [
    ("Allowed by right", "Can you build an ADU in {name}, MA?", ("special permit", "by right", "allowed")),
    ("Size cap", "How big can an ADU be in {name}?", ("size", "square feet", "floor area")),
    ("Parking", "Does an ADU in {name} need a parking space?", ("parking",)),
    ("Short-term rental", "Can an ADU in {name} be a short-term rental?", ("short-term", "rental", "rented")),
]
# The builder question (spec town-page-builder-faq) closes every town section that renders.
# It states only what the state's HIC page and the state ADU FAQ say, the same on every town.
HIC_SOURCE = {"id": "state-hic", "name": "Office of Consumer Affairs and Business Regulation, \"HIC Homeowner Resources\", mass.gov",
              "url": "https://www.mass.gov/info-details/hic-homeowner-resources", "read": "2026-12-14"}
BUILDER_Q = "How do I check an ADU builder in {name}?"
BUILDER_A = [
    ("Every ADU needs a building permit and has to meet local codes.", ["state-faq"]),
    ("A Construction Supervisor License means the holder passed an exam on the state building code and is generally required for work on a building's structural elements. A Home Improvement Contractor registration is required for work on an existing, owner-occupied home with one to four units; the state says new construction is not covered by that law, so ask the builder which records apply to your project. Have the registered contractor pull the building permit: if you apply for it yourself, you may not be eligible for the state's Guaranty Fund.", ["state-hic"]),
]
BUILDER_TAIL = ("Our contractor check page shows how to look up both.", "NestLonger does not list or recommend builders.")


def has_faq(t):
    by_label = {f["label"] for f in t["facts"]}
    return sum(1 for label, _, _ in TOWN_FAQ if label in by_label) >= 2


DIFFERS = "See where the town's published text and state law differ, above, and ask the town how it applies this."


def town_faq(t, order, path):
    """(visible HTML block, FAQPage JSON-LD node or None) from the town's fact rows."""
    e = html.escape
    by_label = {f["label"]: f for f in t["facts"]}
    items, entities = [], []
    for label, q, keys in TOWN_FAQ:
        f = by_label.get(label)
        if not f:
            continue
        q = q.format(name=t["name"])
        value, note = f["value"], ""
        if any(any(k in c["text"].lower() for k in keys) for c in t["conflicts"]):
            # The table row's own "see below" points past the table; in the answer the
            # pointer sentence does that job, so the row's version is dropped.
            value = re.sub(r";\s*see below\.$", ".", value)
            value = re.sub(r"\s*See (?:the )?(?:note|conflict)[^.]*below[^.]*\.", "", value)
            note = " " + DIFFERS
        fid = "faq-" + re.sub(r"[^a-z0-9]+", "-", q.lower().replace("'", "")).strip("-")[:60].rstrip("-")
        items.append(f"""          <details class="nl-faq-item" id="{fid}">
            <summary><h3 class="nl-faq-q">{e(q)}</h3></summary>
            <p class="nl-faq-a">{e(value)}{cite(f["src"], order)}{e(note)}</p>
          </details>""")
        entities.append({"@type": "Question", "name": q,
                         "acceptedAnswer": {"@type": "Answer", "text": value + note}})
    if len(items) < 2:
        return "", None
    q = BUILDER_Q.format(name=t["name"])
    fid = "faq-" + re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")[:60].rstrip("-")
    body = " ".join(f"{e(text)}{cite(ids, order)}" for text, ids in BUILDER_A)
    items.append(f"""          <details class="nl-faq-item" id="{fid}">
            <summary><h3 class="nl-faq-q">{e(q)}</h3></summary>
            <p class="nl-faq-a">{body} <a href="../contractors/">Our contractor check page</a> shows how to look up both. {e(BUILDER_TAIL[1])}</p>
          </details>""")
    entities.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer",
                     "text": " ".join([text for text, _ in BUILDER_A] + list(BUILDER_TAIL))}})
    block = "\n".join([
        '      <section class="nl-post-faq" id="questions">',
        f'        <h2>Questions about ADUs in {e(t["name"])}</h2>',
        '        <div class="nl-faq-list">',
        *items,
        '        </div>',
        '        <script id="nl-faq-open">(function(){function o(){var h=decodeURIComponent(location.hash.slice(1));'
        'if(!h)return;var d=document.getElementById(h);if(d&&d.tagName==="DETAILS")d.open=true;}'
        'o();window.addEventListener("hashchange",o);})();</script>',
        '      </section>',
    ])
    node = {"@type": "FAQPage", "@id": f"{SITE}/{path}#faq", "url": f"{SITE}/{path}",
            "isPartOf": {"@id": f"{SITE}/{path}#webpage"}, "mainEntity": entities}
    return block, node


_PERMITS = None


def permits():
    """tools/build-permits.py, loaded once, so one CSV read feeds /adu-permits/ and every town page."""
    global _PERMITS
    if _PERMITS is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("build_permits", ROOT / "tools" / "build-permits.py")
        _PERMITS = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_PERMITS)
    return _PERMITS


def permit_row(slug):
    return next((r for r in permits().TOWNS if r["slug"] == slug), None)


def town_page(t, towns=()):
    e = html.escape
    slug, name = t["slug"], t["name"]
    src = f"towns/{slug}"
    prow = permit_row(slug)
    psources = []
    if prow:
        psources = [{"id": "adu-tracker", "name": permits().SOURCES[0]["name"], "url": permits().SOURCES[0]["url"], "read": permits().CHECKED},
                    {"id": "adu-survey-csv", "name": permits().SOURCES[1]["name"], "url": permits().SOURCES[1]["url"], "read": permits().CHECKED}]
    sources = t["sources"] + STATE_SOURCES + ([HIC_SOURCE] if has_faq(t) else []) + psources
    order = [s["id"] for s in sources]
    known = set(order)
    here = t.get("only_here")
    for item in t["facts"] + t["process"] + t["conflicts"] + ([here["intro"], *here["points"]] if here else []):
        missing = set(item["src"]) - known
        if missing:
            sys.exit(f"{slug}: unknown source id(s) {missing}")
    title = f"Accessory dwelling units in {name}, MA"
    path = f"towns/{slug}.html"
    page = {
        "@type": "WebPage",
        "@id": f"{SITE}/{path}#webpage",
        "url": f"{SITE}/{path}",
        "name": title,
        "description": t["summary"],
        "dateModified": max([t["checked"]] + [s["read"] for s in sources if s.get("read")]),
        "isPartOf": {"@id": f"{SITE}/#website"},
        "publisher": {"@id": f"{SITE}/#organization"},
        "about": {"@type": "City", "name": name,
                  "containedInPlace": {"@type": "State", "name": "Massachusetts"}},
        "citation": [s["url"] for s in sources],
        "breadcrumb": {"@id": f"{SITE}/{path}#breadcrumb"},
        "inLanguage": "en-US",
    }
    jsonld = {"@context": "https://schema.org", "@graph": [page, breadcrumb(
        f"{SITE}/{path}#breadcrumb",
        [("Home", f"{SITE}/"), ("Town ADU rules", f"{SITE}/towns/"), (name, None)])]}
    faq_html, faq_node = town_faq(t, order, path)
    if faq_node:
        jsonld["@graph"].append(faq_node)
    # The head title names "ADU" as well: Search Console shows "<town> adu" searches landing on
    # the /towns/ hub, whose title has the word, rather than on the town page. H1 unchanged.
    head_title = f"Accessory dwelling units (ADU) in {name}, MA"
    # Meta description: the town's short "meta" line (160 characters at most, so search results
    # show it whole), falling back to the summary. The page lede and JSON-LD keep the summary.
    meta = t.get("meta") or t["summary"]
    if t.get("meta") and len(meta) > 160:
        sys.exit(f"{slug}: meta is {len(meta)} characters, over 160")
    out = [head(head_title, meta, path, jsonld, staged=is_staged(t)), NAV.replace("@@SRC@@", src), ""]
    out.append('  <article class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append(f'      <div class="nl-eyebrow"><a href="index.html">Town ADU rules</a> · {e(t.get("region", "South Shore"))}</div>')
    out.append(f'      <h1 class="nl-blog-h1">{e(title)}</h1>')
    out.append(f'      <div class="nl-post-meta">Last checked against the town and state sources <time datetime="{t["checked"]}">{human(t["checked"])}</time></div>')
    out.append('      <div class="nl-post-body">')
    out.append(f'        <p>{e(t["summary"])}</p>')
    out.append(f'        <h2 id="rules">The rules in {e(name)}</h2>')
    out.append('        <table>\n          <tbody>')
    for f in t["facts"]:
        out.append(f'            <tr><th scope="row">{e(f["label"])}</th><td>{e(f["value"])}{cite(f["src"], order)}</td></tr>')
    out.append('          </tbody>\n        </table>')
    out.append(plan("mid", src))
    out.append(f'        <h2 id="apply">How to apply in {e(name)}</h2>\n        <ol>')
    for p in t["process"]:
        out.append(f'          <li>{e(p["text"])}{cite(p["src"], order)}</li>')
    out.append('        </ol>')
    out += office_block(t)
    out += only_here(t, order)
    if t["conflicts"]:
        out.append(f"        <h2 id=\"differ\">Where {e(name)}'s published text and state law differ</h2>\n        <ul>")
        for c in t["conflicts"]:
            out.append(f'          <li>{e(c["text"])}{cite(c["src"], order)}</li>')
        out.append('        </ul>')
    out.append('        <h2 id="state-law">What state law sets for every town</h2>\n        <ul>')
    for text, ids, *link in STATE_RULES:
        out.append(f'          <li>{e(text)}{cite(ids, order)}{" " + link[0] if link else ""}</li>')
    out.append('        </ul>')
    if prow:
        out.append(f'        <h2 id="permits">ADU permits in {e(name)}</h2>')
        out.append(f'        <p>{html.escape(permits().town_sentence(prow), quote=False)}{cite(["adu-tracker", "adu-survey-csv"], order)} Read <time datetime="{permits().CHECKED}">{human(permits().CHECKED)}</time>. To compare towns, see <a href="../adu-permits/#{permits().region_id(permits().region_of(prow))}">ADU permits in Massachusetts towns</a>.</p>')
    out.append('        <h2 id="design">Before you design</h2>')
    out.append(f'        <p>This page is a summary, not a permit decision. Confirm your lot with the town before you pay for plans: start at <a href="{e(t["town_page"], quote=True)}">the {e(name)} ADU page</a>. For what an ADU involves and how families pay for one, see <a href="../adus.html">ADUs</a>, <a href="../blog/massachusetts-adu-rules-2026.html">Massachusetts ADU rules in 2026</a> and <a href="../blog/how-to-finance-an-adu-massachusetts-2026.html">how to finance an ADU in Massachusetts</a>. To see these rules next to the state planning and financing programs, use the <a href="../adu-planner/?town={e(t["slug"], quote=True)}">ADU planner</a>.</p>')
    wh = ROOT / "who-helps" / "_data" / f"{slug}.json"
    if wh.exists() and json.loads(wh.read_text()).get("release") != "staged":
        out.append(f'        <p><a href="../who-helps/{slug}.html">Who helps in {e(name)}</a>: the town\'s Council on Aging and the regional Aging Services Access Point, with phone numbers and what each offers.</p>')
    # Sibling links: Search Console shows "<town> adu" searches landing on the /towns/ hub rather
    # than the town page, so each town page links the other released towns of its region.
    region = t.get("region", "South Shore")
    sibs = sorted((o for o in towns if o.get("region", "South Shore") == region
                   and o["slug"] != slug and not is_staged(o)), key=lambda o: o["name"])
    if sibs:
        links = ", ".join(f'<a href="{o["slug"]}.html">{e(o["name"])}</a>' for o in sibs)
        out.append(f'        <p>ADU rules in other {e(region)} towns: {links}. All towns are on <a href="index.html#{region_id(region)}">ADU rules by town</a>.</p>')
    out.append('      </div>')
    if faq_html:
        out.append(faq_html)
    out.append('      <div class="nl-post-sources">\n        <h2>Sources</h2>\n        <ol>')
    for n, s in enumerate(sources, 1):
        out.append(f'          <li id="src-{n}"><a href="{e(s["url"], quote=True)}">{e(s["name"])}</a>. Retrieved {human(s.get("read", t["checked"]))}.</li>')
    out.append('        </ol>\n      </div>')
    out.append(plan("end", src))
    out.append('    </div>\n  </article>\n')
    out += [FOOTER, "", NAV_SCRIPT, "</body>", "</html>", ""]
    return path, "\n".join(out)


def bigger_table(towns):
    """Released towns whose bylaw allows an ADU past the state cap, from the hand-written "bigger" field.

    Each row restates the town's own "Size cap" fact; the town page carries the source and read date.
    """
    e = html.escape
    rows = sorted((t for t in towns if t.get("bigger")), key=lambda t: t["name"])
    for t in rows:
        missing = set(t["bigger"]["src"]) - {s["id"] for s in t["sources"]}
        if missing:
            sys.exit(f"{t['slug']}: bigger cites unknown source id(s) {missing}")
    if not rows:
        return []
    out = ['      <section class="nl-post-body" id="bigger-adus">',
           '        <h2>Towns that allow a bigger ADU than state law</h2>',
           f'        <p>State law protects an ADU of up to 900 square feet or half the main house, whichever is smaller (<a href="{S40A_1A}">M.G.L. c.40A, section 1A</a>). Of the {len(towns)} towns with a page here, {len(rows)} allow a larger one. This is our reading of those bylaws, not a statewide list: a town that is not in it may still allow more. Each town\'s page has the bylaw and the date we read it.</p>',
           '        <table>\n          <thead><tr><th scope="col">Town</th><th scope="col" style="width:50%">Size allowed</th><th scope="col">How</th></tr></thead>\n          <tbody>']
    for t in rows:
        out.append(f'            <tr><th scope="row"><a href="{t["slug"]}.html">{e(t["name"])}</a></th><td>{e(t["bigger"]["max"])}</td><td>{e(t["bigger"]["how"])}</td></tr>')
    out += ['          </tbody>\n        </table>', '      </section>']
    return out


def index_page(towns):
    e = html.escape
    title = "Massachusetts ADU law and rules by town"
    desc = "What the Massachusetts ADU law allows in every city and town except Boston, and what each town's own bylaw adds, with sources and the date each was checked."
    path = "towns/index.html"
    page = {
        "@type": "CollectionPage",
        "@id": f"{SITE}/towns/#webpage",
        "url": f"{SITE}/towns/",
        "name": title,
        "description": desc,
        "isPartOf": {"@id": f"{SITE}/#website"},
        "publisher": {"@id": f"{SITE}/#organization"},
        "hasPart": [{"@id": f"{SITE}/towns/{t['slug']}.html#webpage"} for t in towns],
        "breadcrumb": {"@id": f"{SITE}/towns/#breadcrumb"},
        "inLanguage": "en-US",
    }
    faq_html, faq_node = hub_faq(towns)
    jsonld = {"@context": "https://schema.org", "@graph": [page, breadcrumb(
        f"{SITE}/towns/#breadcrumb", [("Home", f"{SITE}/"), ("Town ADU rules", None)]), faq_node]}
    out = [head(title, desc, "towns/", jsonld), NAV.replace("@@SRC@@", "towns"), ""]
    out.append('  <section class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append('      <div class="nl-eyebrow">Town ADU rules</div>')
    out.append(f'      <h1 class="nl-blog-h1">{e(title)}</h1>')
    out.append('      <p class="nl-blog-lede">Each page states one town\'s ADU rules from its own bylaw, next to the rules the state sets for every town, with every rule sourced. Towns are added as their sources are checked, the South Shore first, then Greater Boston.</p>')
    out.append('      <p class="nl-blog-lede">To see a town\'s rules next to the state planning and financing programs, use the <a href="../adu-planner/">ADU planner</a>.</p>')
    out.append('      <p class="nl-blog-lede">For how many ADUs each town has approved, see <a href="../adu-permits/">ADU permits in Massachusetts, by city and town</a>.</p>')
    out.append('      <img class="nl-split-img nl-blog-photo" src="../assets/images/chatham-house-960.webp"')
    out.append('           srcset="../assets/images/chatham-house-480.webp 480w, ../assets/images/chatham-house-960.webp 960w, ../assets/images/chatham-house.webp 1440w"')
    out.append('           sizes="(max-width: 880px) calc(100vw - 48px), 720px"')
    out.append('           width="960" height="720"')
    out.append('           alt="A grey shingled house with dark shutters, a front porch and blue hydrangeas, under tall trees in Chatham, Massachusetts."')
    out.append('           loading="lazy" decoding="async" />')
    out.append('      <p class="nl-blog-lede nl-town-jump">Jump to a region: ' + " · ".join(
        f'<a href="#{region_id(r)}">{e(r)}</a>' for r, _ in by_region(towns)) + '</p>')
    out.append(f'      <p class="nl-blog-lede">Need more than 900 square feet? See <a href="#bigger-adus">the towns that allow a bigger ADU</a>.</p>')
    for region, group in by_region(towns):
        out.append(f'      <section class="nl-town-region" id="{region_id(region)}">')
        out.append(f'        <h2>{e(region)}</h2>')
        out.append('        <div class="nl-blog-list nl-town-list">')
        for t in group:
            out.append(f"""          <a class="nl-blog-item" href="{t['slug']}.html">
            <h3 class="nl-blog-item-h">{e(t['name'])} ADU rules</h3>
            <div class="nl-blog-item-meta">Checked <time datetime="{t['checked']}">{human(t['checked'])}</time></div>
          </a>""")
        out.append('        </div>')
        out.append('      </section>')
    out += bigger_table(towns)
    out.append(faq_html)
    out.append(plan("end", "towns"))
    out.append('    </div>\n  </section>\n')
    out += [FOOTER, "", NAV_SCRIPT, "</body>", "</html>", ""]
    return path, "\n".join(out)


LLMS_START = "<!-- TOWN-PAGES:START -->"
LLMS_END = "<!-- TOWN-PAGES:END -->"


def update_llms(towns):
    """Rewrite the town section of llms.txt between its markers, adding the
    section after the blog posts on first run."""
    p = ROOT / "llms.txt"
    t = p.read_text()
    lines = [LLMS_START, ""]
    lines.append(f"- [Massachusetts ADU law and rules by town]({SITE}/towns/): What the state ADU law allows in every Massachusetts city and town except Boston, and each town's own ADU rules from its bylaw, with sources and the date checked.")
    for tw in towns:
        lines.append(f"- [Accessory dwelling units in {tw['name']}, MA]({SITE}/towns/{tw['slug']}.html): {tw['summary']}")
    lines += ["", LLMS_END]
    block = "\n".join(lines)
    if LLMS_START in t:
        t = re.sub(re.escape(LLMS_START) + r".*?" + re.escape(LLMS_END), lambda m: block, t, flags=re.S)
    else:
        anchor = "<!-- BLOG-POSTS:END -->"
        if t.count(anchor) != 1:
            sys.exit("llms.txt: blog end marker not found exactly once")
        header = "\n\n## Town ADU rules\n\n<!-- Regenerated by tools/build-towns.py; do not hand-edit. -->\n"
        t = t.replace(anchor, anchor + header + block, 1)
    p.write_text(t)
    print("updated llms.txt")


def main():
    towns = [json.loads(p.read_text()) for p in sorted(DATA.glob("*.json"))]
    order = ["plymouth", "hingham", "scituate", "marshfield", "duxbury", "milton", "cohasset",
             "hull", "norwell", "hanover", "pembroke", "kingston", "weymouth"]
    towns.sort(key=lambda t: order.index(t["slug"]) if t["slug"] in order else len(order))
    for t in towns:
        path, body = town_page(t, towns)
        (ROOT / path).write_text(body)
        print("wrote", path)
    live = released(towns)
    for t in towns:
        if is_staged(t):
            print("  staged (noindex, not listed):", t["slug"])
    path, body = index_page(live)
    (ROOT / path).write_text(body)
    print("wrote", path)
    update_llms(live)


if __name__ == "__main__":
    main()
