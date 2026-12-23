#!/usr/bin/env python3
"""Render the ADU planner page from the town data files.

    python3 tools/build-planner.py

The planner at /adu-planner/ takes a South Shore town and who the unit is for
and shows what the town's bylaw allows, what state law sets for every town,
the state programs that help with planning and paying for an ADU, and the next
step. It reads the same towns/_data/<slug>.json files as the town pages, and
the statewide rules from tools/build-towns.py, so a fact appears once: the page
lists the towns and fetches the chosen town's data file when the reader asks. Edit the
JSON or the programs list below, never the generated HTML.

No eligibility claim and no coverage claim in the output (CLAUDE.md and the
product holds). The loan caps and the cost benchmarks are the ones adus.html and
the ADU finance post already publish, each cited where it appears to the same
source (decided 2026-11-30);
no computed estimate. Each program is described and linked, never matched to a
family. Runs with no JavaScript as a list of town pages; with JavaScript the
plan renders in the page. No third-party script. Standard library only.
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
PATH = "adu-planner/"
SRC = "planner"

PROGRAMS = [
    {"id": "prog-hmlp", "title": "Home Modification Loan Program, MassAbility",
     "text": "A zero-interest, deferred-payment loan for home modifications, which can include an accessory dwelling unit, for a Massachusetts household with a member who has a disability or is over 60. Eligibility is set by the program; check it with the program.",
     "src": {"name": "MassAbility, \"Home Modification Loan Program (HMLP)\", mass.gov",
             "url": "https://www.mass.gov/home-modification-loan-program-hmlp"},
     "figure": ("CEDAC, which administers the program, lists loans of up to $50,000 for property owners at 0% interest.",
                {"id": "fig-cedac", "name": "CEDAC, \"Home Modification Loan Program\"",
                 "url": "https://cedac.org/hmlp/"})},
    {"id": "prog-mhp", "title": "ADU Incentive Program, Massachusetts Housing Partnership",
     "text": "Phase One, launched July 21, 2026, helps a homeowner get a professional feasibility study before committing to an ADU: site conditions, local zoning and permitting, utilities, preliminary design options and high-level cost estimates. A study does not oblige the homeowner to build or to use the study provider again.",
     "src": {"name": "Executive Office of Housing and Livable Communities, \"Governor Healey Launches Statewide Program to Help Homeowners Build Accessory Dwelling Units\", mass.gov, July 21, 2026",
             "url": "https://www.mass.gov/news/governor-healey-launches-statewide-program-to-help-homeowners-build-accessory-dwelling-units"}},
    {"id": "prog-mh", "title": "ADU loan program, MassHousing",
     "text": "A fixed-rate second mortgage for building an ADU, offered through participating lenders since March 17, 2026, for eligible Massachusetts homeowners. Eligibility is set by the program; check it with MassHousing.",
     "src": {"name": "Executive Office of Housing and Livable Communities, \"Governor Healey and MassHousing Launch Affordable ADU Financing for Massachusetts Residents\", mass.gov, March 17, 2026",
             "url": "https://www.mass.gov/news/governor-healey-and-masshousing-launch-affordable-adu-financing-for-massachusetts-residents"},
     "figure": ("MassHousing lists loans of up to $250,000 for a detached ADU and up to $150,000 for an attached one.",
                {"id": "fig-mh", "name": "MassHousing, \"Accessory Dwelling Unit Loan Program\"",
                 "url": "https://www.masshousing.com/en/home-ownership/homeowners/adu"})},
]

# The cost benchmarks adus.html publishes, from the same sources.
COSTS = [
    ("As a rough benchmark, the City of Boston says ADU project costs can start at about $275 per square foot, and that costs vary widely with the project.",
     {"id": "fig-boston", "name": "City of Boston, \"Planning your accessory dwelling unit\"",
      "url": "https://content.boston.gov/departments/housing/planning-your-accessory-dwelling-unit"}),
    ("The state housing office reports that, according to some inspectors it surveyed, labor and materials, fire separation required by the building code and septic upgrades can drive the total cost of an ADU to $500,000.",
     {"id": "fig-eohlc", "name": "Executive Office of Housing and Livable Communities, \"Remaining barriers to accessory dwelling units (ADUs)\", mass.gov",
      "url": "https://www.mass.gov/info-details/remaining-barriers-to-accessory-dwelling-units-adus"}),
]

WHO = [
    {"id": "parent", "label": "A parent moving in",
     "text": "If the unit is for a parent who is over 60 or has a disability, look at the Home Modification Loan Program below. Plan for safety in the design rather than as a retrofit.",
     "link": {"href": "../grab-bars.html", "text": "Grab bars and bathroom safety"}},
    {"id": "caregiver", "label": "A family caregiver",
     "text": "State law does not let a town require that the person living in the ADU be family, so the unit can house a caregiver who is not a relative.",
     "link": {"href": "../adus.html", "text": "What an ADU involves"}},
    {"id": "other", "label": "Someone else, or not sure yet",
     "text": "If the unit may be rented, check the town's short-term rental rule above: state law lets a town restrict or prohibit short-term rentals.",
     "link": {"href": "../adus.html", "text": "What an ADU involves"}},
]

SCRIPT = """  <script>
    (function () {
      var who = JSON.parse(document.getElementById('nl-planner-data').textContent);
      var months = ['January','February','March','April','May','June','July','August','September','October','November','December'];
      function day(d) { var p = d.split('-'); return months[+p[1] - 1] + ' ' + (+p[2]) + ', ' + p[0]; }
      var form = document.getElementById('nl-planner-form');
      var out = document.getElementById('nl-planner-result');
      if (!form || !out) return;
      function el(tag, attrs, text) {
        var n = document.createElement(tag);
        if (attrs) for (var k in attrs) n.setAttribute(k, attrs[k]);
        if (text) n.textContent = text;
        return n;
      }
      function find(list, id) {
        for (var i = 0; i < list.length; i++) if (list[i].id === id || list[i].slug === id) return list[i];
        return null;
      }
      function load(townId, whoId) {
        if (!/^[a-z-]{1,40}$/.test(townId)) return;
        fetch('../towns/_data/' + townId + '.json').then(function (r) { return r.ok ? r.json() : null; })
          .then(function (t) { if (t) render(t, find(who, whoId) || who[0]); });
      }
      function render(t, w) {
        while (out.firstChild) out.removeChild(out.firstChild);
        out.appendChild(el('h2', null, 'What ' + t.name + ' allows'));
        var meta = el('p');
        meta.appendChild(document.createTextNode('From ' + t.name + "'s own bylaw and the state rules, checked " + day(t.checked) + '. Every rule is sourced on '));
        meta.appendChild(el('a', {href: '../towns/' + t.slug + '.html'}, 'ADU rules in ' + t.name));
        meta.appendChild(document.createTextNode('.'));
        out.appendChild(meta);
        var table = el('table'), body = el('tbody');
        t.facts.forEach(function (f) {
          var tr = el('tr'); tr.appendChild(el('th', {scope: 'row'}, f.label)); tr.appendChild(el('td', null, f.value)); body.appendChild(tr);
        });
        table.appendChild(body); out.appendChild(table);
        if (t.conflicts.length) {
          out.appendChild(el('h2', null, 'Where ' + t.name + "'s text and state law differ"));
          var ul = el('ul'); t.conflicts.forEach(function (c) { ul.appendChild(el('li', null, c.text)); }); out.appendChild(ul);
        }
        out.appendChild(el('h2', null, 'How to apply in ' + t.name));
        var ol = el('ol'); t.process.forEach(function (p) { ol.appendChild(el('li', null, p.text)); }); out.appendChild(ol);
        out.appendChild(el('h2', null, 'For ' + w.label.toLowerCase()));
        var wp = el('p', null, w.text + ' '); wp.appendChild(el('a', {href: w.link.href}, w.link.text)); out.appendChild(wp);
        out.appendChild(el('h2', null, 'Your next step'));
        out.appendChild(el('p', null, 'Confirm your lot with the town before you pay for plans. When you are ready to talk to a professional, tell us what your parent needs.'));
        out.appendChild(el('a', {href: '../start/?src=planner/' + t.slug, 'class': 'nl-btn nl-btn-primary'}, 'Get a free plan'));
        out.hidden = false;
        if (window.gtag) gtag('event', 'planner_result', {town: t.slug, who: w.id});
      }
      // Get a free plan takes these answers along, in this tab only, so the plan does not
      // ask for them again. The start page says so, and can leave them out.
      document.addEventListener('click', function (ev) {
        var a = ev.target.closest && ev.target.closest('a[href*="start/?src=planner"]');
        if (!a || out.hidden) return;
        try {
          sessionStorage.setItem('nl_tool_v1', JSON.stringify({ from: 'planner', answers: [
            { q: 'Which town would the ADU be in?', a: form.town.options[form.town.selectedIndex].text },
            { q: 'Who is the ADU for?', a: form.who.options[form.who.selectedIndex].text }
          ] }));
        } catch (e) {}
      });
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var town = form.town.value, w = form.who.value;
        load(town, w);
        if (window.history && history.replaceState) history.replaceState(null, '', '?town=' + encodeURIComponent(town) + '&for=' + encodeURIComponent(w));
        form.scrollIntoView({behavior: 'smooth', block: 'start'});
      });
      var q = new URLSearchParams(window.location.search);
      if (q.get('town') && form.querySelector('option[value="' + q.get('town').replace(/[^a-z-]/g, '') + '"]')) {
        form.town.value = q.get('town');
        if (q.get('for') && find(who, q.get('for'))) form.who.value = q.get('for');
        load(form.town.value, form.who.value);
      }
    })();
  </script>"""


def load_towns():
    towns = bt.released([json.loads(p.read_text()) for p in sorted(bt.DATA.glob("*.json"))])
    order = ["plymouth", "hingham", "scituate", "marshfield", "duxbury", "milton", "cohasset",
             "hull", "norwell", "hanover", "pembroke", "kingston", "weymouth"]
    towns.sort(key=lambda t: order.index(t["slug"]) if t["slug"] in order else len(order))
    return towns


def page(towns):
    e = html.escape
    title = "ADU planner for Massachusetts towns"
    desc = "Pick a Massachusetts town and who the unit is for: see what the town's bylaw and state law allow for an ADU, the state programs that help with planning and paying, and the next step. Free, no email needed."
    blob = json.dumps(WHO, ensure_ascii=False).replace("</", "<\\/")
    sources = (bt.STATE_SOURCES + [p["src"] | {"id": p["id"]} for p in PROGRAMS]
               + [p["figure"][1] for p in PROGRAMS if "figure" in p] + [c[1] for c in COSTS])
    order = [s["id"] for s in sources]
    jsonld = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": f"{SITE}/{PATH}#webpage",
        "url": f"{SITE}/{PATH}",
        "name": title,
        "description": desc,
        "isPartOf": {"@id": f"{SITE}/#website"},
        "publisher": {"@id": f"{SITE}/#organization"},
        "about": [{"@type": "City", "name": t["name"], "containedInPlace": {"@type": "State", "name": "Massachusetts"}} for t in towns],
        "citation": [s["url"] for s in sources],
        "inLanguage": "en-US",
    }
    head = bt.head(title, desc, PATH, jsonld).replace(
        "Source: towns/_data/*.json. Rebuild: python3 tools/build-towns.py",
        "Source: towns/_data/*.json and tools/build-planner.py. Rebuild: python3 tools/build-planner.py")
    out = [head, bt.NAV.replace("@@SRC@@", SRC), ""]
    out.append('  <article class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append('      <div class="nl-eyebrow"><a href="../towns/">Town ADU rules</a> · Planner</div>')
    out.append(f'      <h1 class="nl-blog-h1">{e(title)}</h1>')
    out.append('      <p class="nl-blog-lede">Pick a town and who the unit is for. The planner shows what the town and the state allow, the state programs that help with planning and paying, and where to go next. Free, and no email needed.</p>')
    out.append('      <form id="nl-planner-form" class="nl-form-card" action="./" method="get">')
    out.append('        <div class="nl-field-row">')
    out.append('          <div class="nl-field">\n            <label class="nl-label" for="town">Town</label>')
    out.append('            <select class="nl-select" name="town" id="town" required>')
    for t in towns:
        out.append(f'              <option value="{t["slug"]}">{e(t["name"])}</option>')
    out.append('            </select>\n          </div>')
    out.append('          <div class="nl-field">\n            <label class="nl-label" for="who">Who the unit is for</label>')
    out.append('            <select class="nl-select" name="for" id="who">')
    for w in WHO:
        out.append(f'              <option value="{w["id"]}">{e(w["label"])}</option>')
    out.append('            </select>\n          </div>')
    out.append('        </div>')
    out.append('        <button type="submit" class="nl-btn nl-btn-primary">Show the plan</button>')
    out.append('      </form>')
    out.append('      <noscript><p>The planner needs JavaScript. Each town\'s rules are on its own page: ' +
               ", ".join(f'<a href="../towns/{t["slug"]}.html">{e(t["name"])}</a>' for t in towns) + '.</p></noscript>')
    out.append('      <div class="nl-post-body">')
    out.append('        <div id="nl-planner-result" aria-live="polite" hidden></div>')
    out.append('        <h2>What state law sets for every town</h2>\n        <ul>')
    for text, ids, *_ in bt.STATE_RULES:
        out.append(f'          <li>{e(text)}{bt.cite(ids, order)}</li>')
    out.append('        </ul>')
    out.append('        <h2>State help with planning and paying</h2>')
    for p in PROGRAMS:
        out.append(f'        <h3>{e(p["title"])}</h3>\n        <p>{e(p["text"])}{bt.cite([p["id"]], order)}</p>')
        if "figure" in p:
            text, src = p["figure"]
            out.append(f'        <p>{e(text)}{bt.cite([src["id"]], order)}</p>')
    out.append('        <p>This planner does not check whether a family or a lot qualifies for any of these programs.</p>')
    out.append('        <h2>What it costs</h2>')
    for text, src in COSTS:
        out.append(f'        <p>{e(text)}{bt.cite([src["id"]], order)}</p>')
    out.append('        <p>These are benchmarks, not an estimate for any project. More on cost is on <a href="../adus.html">our ADU page</a>. For how families pay for one, see <a href="../blog/how-to-finance-an-adu-massachusetts-2026.html">how to finance an ADU in Massachusetts</a>.</p>')
    out.append('        <p>The planner is a summary, not a permit decision. It covers the Massachusetts towns whose rules have been checked; more are added as their sources are read.</p>')
    out.append('      </div>')
    out.append('      <div class="nl-post-sources">\n        <h2>Sources</h2>\n        <ol>')
    for n, s in enumerate(sources, 1):
        out.append(f'          <li id="src-{n}"><a href="{e(s["url"], quote=True)}">{e(s["name"])}</a>.</li>')
    out.append('        </ol>\n      </div>')
    out.append('    </div>\n  </article>\n')
    out.append(f'  <script type="application/json" id="nl-planner-data">{blob}</script>')
    out += [SCRIPT, "", bt.EMAIL.replace("@@SRC@@", SRC), "", bt.FOOTER, "", bt.NAV_SCRIPT, "</body>", "</html>", ""]
    return "\n".join(out)


LLMS_START = "<!-- PLANNER:START -->"
LLMS_END = "<!-- PLANNER:END -->"


def update_llms():
    p = ROOT / "llms.txt"
    t = p.read_text()
    block = "\n".join([LLMS_START, "",
                       f"- [ADU planner for Massachusetts towns]({SITE}/{PATH}): Pick a Massachusetts town and who the unit is for; shows what the town's bylaw and state law allow, the state ADU planning and financing programs, and the next step.",
                       "", LLMS_END])
    if LLMS_START in t:
        t = re.sub(re.escape(LLMS_START) + r".*?" + re.escape(LLMS_END), lambda m: block, t, flags=re.S)
    else:
        anchor = "<!-- TOWN-PAGES:END -->"
        if t.count(anchor) != 1:
            raise SystemExit("llms.txt: town end marker not found exactly once")
        t = t.replace(anchor, anchor + "\n\n## ADU planner\n\n<!-- Regenerated by tools/build-planner.py; do not hand-edit. -->\n" + block, 1)
    p.write_text(t)
    print("updated llms.txt")


def main():
    towns = load_towns()
    (ROOT / "adu-planner").mkdir(exist_ok=True)
    (ROOT / PATH / "index.html").write_text(page(towns))
    print("wrote", PATH + "index.html")
    update_llms()


if __name__ == "__main__":
    main()
