#!/usr/bin/env python3
"""Render the equipment spec sheets from their data files.

    python3 tools/build-equipment.py

One category is one file, equipment/_data/<category>.json, and each model in it
is one file, equipment/_data/<category>/<slug>.json. This script renders
/equipment/ (the list of categories), /equipment/<category>/ (a comparison
table of the category's models) and /equipment/<category>/<slug>.html (one spec
sheet per model). Edit the JSON, never the generated HTML.

Rules (CLAUDE.md, the equipment theme decided 2026-12-12):
- Every filled value names a page or PDF on the maker's own domain (the hosts
  listed in the category file) with the date it was read, and a PDF page number
  where it has one. A value the maker's page and manual do not state is null and
  renders as such. The script stops on a source whose host is not the maker's.
- Facts as the maker states them. No prices, no rankings, no "best", no reviews,
  no claim that anyone tested the lift. No dealer, installer or repair company
  is named; support links go to the maker's own pages.
- Manuals and spec sheets are linked, never copied into this repository.

Staged release: "release": "staged" in a category or model file renders the page
with noindex and <meta name="nl-release" content="staged">. A released hub lists
released models only; a staged hub lists every model, since nothing links to it
from an indexed page. /equipment/ is staged until two categories are released.

Uses the shared page shell from tools/build-towns.py, with paths one or two
levels deeper; tools/sync-shared-links.py rewrites the nav and footer after.
Standard library only.
"""

import html
import importlib.util
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "equipment" / "_data"
OUT = ROOT / "equipment"
SITE = "https://www.nestlonger.com"

_spec = importlib.util.spec_from_file_location("build_towns", ROOT / "tools" / "build-towns.py")
bt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bt)

NOT_STATED = "Not stated on the maker's product page or in its owner's manual"
E = html.escape


def is_staged(d):
    r = d.get("release")
    if r not in (None, "staged"):
        sys.exit(f"{d.get('slug')}: release must be \"staged\" or absent, not {r!r}")
    return r == "staged"


def deeper(text, depth):
    """The shared shell is written for one level down; move it to `depth` levels."""
    return text.replace('"../', '"' + "../" * depth)


def check_hosts(m, cat):
    for k, s in m["sources"].items():
        host = urlparse(s["url"]).hostname or ""
        if not any(host == h or host.endswith("." + h) for h in cat["hosts"]):
            sys.exit(f"{m['slug']}: source {k} is on {host}, not a maker domain in {cat['slug']}.json")


def src_link(m, key, page=None):
    s = m["sources"][key]
    p = f", page {E(page)}" if page else ""
    return (f'<span class="nl-post-note"><a href="{E(s["url"], quote=True)}">{E(host_of(s["url"]))}</a>{p}, '
            f'read <time datetime="{m["read"]}">{m["read"]}</time></span>')


def host_of(url):
    return (urlparse(url).hostname or "").removeprefix("www.")


def shell(title, desc, path, jsonld, staged, src, depth):
    head = bt.head(title, desc, path, jsonld, staged=staged).replace(
        "Source: towns/_data/*.json. Rebuild: python3 tools/build-towns.py",
        "Source: equipment/_data/. Rebuild: python3 tools/build-equipment.py")
    return [deeper(head, depth), deeper(bt.NAV.replace("@@SRC@@", src), depth), ""]


def tail(src, depth):
    return [deeper(bt.EMAIL.replace("@@SRC@@", src), depth), "", deeper(bt.FOOTER, depth), "",
            bt.NAV_SCRIPT, "</body>", "</html>", ""]


def faq_block(m, cat):
    items, entities = [], []
    for c in m["codes"]:
        fid = "code-" + re.sub(r"[^a-z0-9]+", "-", c["code"].lower()).strip("-")
        items.append(f"""          <details class="nl-faq-item" id="{fid}">
            <summary><h3 class="nl-faq-q">{E(c["q"])}</h3></summary>
            <p class="nl-faq-a">{E(c["a"])} <span class="nl-post-note">{E(m["brand"])} manual, page {E(c["page"])}.</span></p>
          </details>""")
        entities.append({"@type": "Question", "name": c["q"],
                         "acceptedAnswer": {"@type": "Answer", "text": f'{c["a"]} Source: {m["sources"]["manual" if m["sources"].get("manual") else "page"]["name"]}, page {c["page"]}.'}})
    return items, entities


def model_page(m, cat):
    check_hosts(m, cat)
    slug, cs = m["slug"], cat["slug"]
    path = f"equipment/{cs}/{slug}.html"
    src = f"equipment/{cs}/{slug}"
    name = f'{m["model"]} {m["model_number"]}' if m["model_number"] not in m["model"] else m["model"]
    title = f'{name} stair lift: specs, manual and support'
    cap = m["capacity"]
    desc = (f'{name} {cat["singular"]}: the maker\'s rated capacity of {cap["value"]}, its specs, owner\'s manual, '
            f'support page and what its codes and beeps mean, each from the maker\'s own documents.')
    url = f"{SITE}/{path}"
    props = [{"@type": "PropertyValue", "name": s["label"], "value": s["value"]} for s in m["specs"] if s["value"]]
    product = {"@type": "Product", "@id": f"{url}#product", "name": name,
               "brand": {"@type": "Brand", "name": m["brand"]},
               "manufacturer": {"@type": "Organization", "name": m["maker"]},
               "model": m["model_number"], "category": cat["name"], "additionalProperty": props,
               "subjectOf": {"@type": "DigitalDocument", "name": m["sources"][m["manual"]["src"]]["name"],
                             "url": m["sources"][m["manual"]["src"]]["url"]}}
    items, entities = faq_block(m, cat)
    webpage = {"@type": "WebPage", "@id": f"{url}#webpage", "url": url, "name": title, "description": desc,
               "dateModified": m["read"], "isPartOf": {"@id": f"{SITE}/#website"},
               "publisher": {"@id": f"{SITE}/#organization"}, "about": {"@id": f"{url}#product"},
               "citation": [s["url"] for s in m["sources"].values()],
               "breadcrumb": {"@id": f"{url}#breadcrumb"}, "inLanguage": "en-US"}
    faq = {"@type": "FAQPage", "@id": f"{url}#faq", "url": url, "isPartOf": {"@id": f"{url}#webpage"},
           "mainEntity": entities}
    jsonld = {"@context": "https://schema.org", "@graph": [webpage, product, faq, bt.breadcrumb(
        f"{url}#breadcrumb", [("Home", f"{SITE}/"), ("Equipment", f"{SITE}/equipment/"),
                              (cat["name"], f"{SITE}/equipment/{cs}/"), (name, None)])]}
    staged = is_staged(m) or is_staged(cat)
    out = shell(title, desc, path, jsonld, staged, src, 2)
    out.append('  <main id="main">')
    out.append('  <article class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append(f'      <div class="nl-eyebrow"><a href="../">Equipment</a> · <a href="./">{E(cat["name"])}</a></div>')
    out.append(f'      <h1 class="nl-blog-h1">{E(title)}</h1>')
    out.append(f'      <div class="nl-post-meta">{E(m["type"])} staircase model. Checked against the maker\'s documents <time datetime="{m["read"]}">{bt.human(m["read"])}</time></div>')
    out.append('      <div class="nl-post-body">')
    out.append('        <div class="nl-stat-card">')
    out.append(f'          <div class="nl-stat-num">{E(cap["value"])}</div>')
    out.append(f'          <div class="nl-stat-label">{E(cap["sub"])}, as {E(m["brand"])} rates the {E(name)}. {src_link(m, cap["src"], cap.get("page"))}</div>')
    out.append('        </div>')
    man, sup = m["manual"], m["support"]
    out.append('        <div class="nl-inshort">')
    out.append(f'          <p><strong>Owner\'s manual:</strong> <a href="{E(m["sources"][man["src"]]["url"], quote=True)}">{E(man["label"])}</a>, on {E(host_of(m["sources"][man["src"]]["url"]))}.'
               + (f' Also: <a href="{E(m["sources"][m["quick_guide"]["src"]]["url"], quote=True)}">{E(m["quick_guide"]["label"])}</a>.' if m.get("quick_guide") else "") + '</p>')
    out.append(f'          <p><strong>Support:</strong> <a href="{E(m["sources"][sup["src"]]["url"], quote=True)}">{E(sup["label"])}</a>, or <a href="tel:+1{re.sub(r"[^0-9]", "", sup["phone"])[-10:]}" style="white-space:nowrap">{E(sup["phone"])}</a> ({E(sup["phone_note"])}).</p>')
    out.append('        </div>')
    out.append(f'        <p>{E(m["summary"])}</p>')

    out.append(f'        <h2 id="specs">{E(name)} specifications</h2>')
    out.append('        <table>\n          <thead><tr><th scope="col">Spec</th><th scope="col">What the maker states</th></tr></thead>\n          <tbody>')
    for s in m["specs"]:
        if s["value"]:
            cell = f'{E(s["value"])}<br>{src_link(m, s["src"], s.get("page"))}'
        else:
            cell = f'<em>{E(NOT_STATED)}</em>'
        out.append(f'            <tr><th scope="row">{E(s["label"])}</th><td>{cell}</td></tr>')
    out.append('          </tbody>\n        </table>')
    for n in m.get("notes", []):
        out.append(f'        <p>{E(n["text"])} {src_link(m, n["src"], n.get("page"))}</p>')

    out.append('      </div>')
    out.append(f'      <section class="nl-post-faq" id="codes">')
    out.append(f'        <h2>What the {E(m["brand"])} {E(m["model"].replace(m["brand"] + " ", ""))} is telling you</h2>')
    out.append(f'        <p>{E(m["codes_intro"])}</p>')
    out.append('        <div class="nl-faq-list">')
    out += items
    out.append('        </div>')
    out.append('        <script id="nl-faq-open">(function(){function o(){var h=decodeURIComponent(location.hash.slice(1));'
               'if(!h)return;var d=document.getElementById(h);if(d&&d.tagName==="DETAILS")d.open=true;}'
               'o();window.addEventListener("hashchange",o);})();</script>')
    out.append('      </section>')
    out.append('      <div class="nl-post-body">')
    st = m["stuck"]
    out.append(f'        <p>{E(st["text"])} {src_link(m, st["src"], st.get("page"))}</p>')
    out.append('        <h2>About this page</h2>')
    out.append(f'        <p>Every figure here is quoted from {E(m["maker"])}\'s own product page or manual on the date shown; nothing is from a dealer, a review or our own use. '
               f'NestLonger has not tested, rated or sold this lift and is not connected to {E(m["brand"])}. Makers change specifications, so check the label on your lift and the manual for its model number. '
               f'This page lists no prices. To correct something, email <a href="mailto:hello@nestlonger.com">hello@nestlonger.com</a>.</p>')
    out.append(f'        <p>More for families weighing the stairs: <a href="./">every stair lift spec sheet, side by side</a>, and '
               f'<a href="../../stairlifts-ramps.html">stair lifts and ramps in Massachusetts</a>.</p>')
    out.append('      </div>')
    out.append('      <div class="nl-post-sources">\n        <h2>Sources</h2>\n        <ol>')
    for s in m["sources"].values():
        out.append(f'          <li><a href="{E(s["url"], quote=True)}">{E(s["name"])}</a>. Retrieved {bt.human(m["read"])}.</li>')
    out.append('        </ol>\n      </div>')
    out.append(f"""      <div class="nl-post-cta">
        <div class="nl-post-cta-h">Planning around the stairs?</div>
        <p>Tell us about the house and what your parent needs. We read every request and follow up by email. Free to families.</p>
        <a href="../../start/?src={src}" class="nl-btn nl-btn-primary">Get a free plan</a>
      </div>""")
    out.append('    </div>\n  </article>\n  </main>\n')
    out += tail(src, 2)
    return path, "\n".join(out)


def spec_value(m, label_start):
    for s in m["specs"]:
        if s["label"].lower().startswith(label_start):
            return s
    return None


def category_page(cat, models):
    cs = cat["slug"]
    path = f"equipment/{cs}/index.html"
    url = f"{SITE}/equipment/{cs}/"
    src = f"equipment/{cs}"
    staged = is_staged(cat)
    shown = models if staged else [m for m in models if not is_staged(m)]
    title = f"{cat['name']}: spec sheets from the makers"
    desc = (f"{cat['name']} compared on the makers' own figures: rated capacity, staircase type, warranty and the "
            f"owner's manual for each model, with the date each was read.")
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": f"{url}#webpage", "url": url, "name": title, "description": desc,
         "isPartOf": {"@id": f"{SITE}/#website"}, "publisher": {"@id": f"{SITE}/#organization"},
         "hasPart": [{"@id": f"{SITE}/equipment/{cs}/{m['slug']}.html#webpage"} for m in shown],
         "breadcrumb": {"@id": f"{url}#breadcrumb"}, "inLanguage": "en-US"},
        bt.breadcrumb(f"{url}#breadcrumb", [("Home", f"{SITE}/"), ("Equipment", f"{SITE}/equipment/"), (cat["name"], None)])]}
    out = shell(title, desc, f"equipment/{cs}/", jsonld, staged, src, 2)
    out.append('  <main id="main">')
    out.append('  <article class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append('      <div class="nl-eyebrow"><a href="../">Equipment</a></div>')
    out.append(f'      <h1 class="nl-blog-h1">{E(title)}</h1>')
    out.append(f'      <div class="nl-post-meta">Checked against the makers\' documents <time datetime="{cat["read"]}">{bt.human(cat["read"])}</time></div>')
    out.append('      <div class="nl-post-body">')
    out.append(f'        <p>{E(cat["summary"])}</p>')
    out.append('        <div class="nl-inshort">')
    out.append('          <p><strong>Already have a lift?</strong> Find the model on the label on the carriage or in the paperwork from the install, then open its sheet below for the manual and the codes.</p>')
    out.append('        </div>')
    heading = "The models, side by side" if len(shown) > 1 else "The model read so far"
    out.append(f'        <h2 id="compare">{heading}</h2>')
    out.append('        <div class="nl-post-figure-scroll">\n        <table>')
    out.append('          <thead><tr><th scope="col">Model</th><th scope="col">Staircase</th><th scope="col">Rated capacity</th><th scope="col">Manual</th></tr></thead>\n          <tbody>')
    for m in shown:
        name = f'{m["model"]} {m["model_number"]}' if m["model_number"] not in m["model"] else m["model"]
        man = m["sources"][m["manual"]["src"]]
        out.append(f'            <tr><td><a href="{m["slug"]}.html"><strong>{E(name)}</strong></a><br><span class="nl-post-note">{E(m["maker"])}</span></td>'
                   f'<td>{E(m["type"])}</td><td>{E(m["capacity"]["value"])}<br>{src_link(m, m["capacity"]["src"], m["capacity"].get("page"))}</td>'
                   f'<td><a href="{E(man["url"], quote=True)}">Manual</a></td></tr>')
    out.append('          </tbody>\n        </table>\n        </div>')
    out.append('        <h2>How to read these sheets</h2>')
    out.append('        <ol>')
    out.append('          <li><strong>Every value has its source.</strong> The line under each figure links the maker\'s page or PDF it came from, with the page number and the date it was read.</li>')
    out.append('          <li><strong>Rated capacity is the maker\'s limit for the rider.</strong> Where a maker\'s documents give two figures, the sheet shows both and says so.</li>')
    out.append('          <li><strong>A gap means the maker does not say.</strong> If a figure is not on the maker\'s product page or in its manual, the sheet says that rather than filling it from a dealer or a review.</li>')
    out.append('          <li><strong>Warranties are quoted, with their conditions.</strong> Several depend on yearly service or on staying with the original owner, so read the condition before relying on one.</li>')
    out.append('        </ol>')
    out.append('        <h2>Before you choose one</h2>')
    out.append('        <p>The models differ in what the makers rate them for, how they charge and how they tell you something is wrong. '
               'The stairs decide much of it: a straight run takes a straight rail, while turns and landings need a curved rail made for that staircase. '
               'Ask for the rated capacity, the stair width the maker needs, and who services the lift after the install, in writing.</p>')
    out.append('        <h2>About these pages</h2>')
    out.append('        <p>NestLonger has not tested, rated or sold any of these lifts and is not connected to their makers. No prices, rankings or dealer names appear here. '
               'To correct something, email <a href="mailto:hello@nestlonger.com">hello@nestlonger.com</a>. '
               'For the bigger picture, read <a href="../../stairlifts-ramps.html">stair lifts and ramps in Massachusetts</a>.</p>')
    out.append('      </div>')
    out.append(f"""      <div class="nl-post-cta">
        <div class="nl-post-cta-h">Planning around the stairs?</div>
        <p>Tell us about the house and what your parent needs. We read every request and follow up by email. Free to families.</p>
        <a href="../../start/?src={src}" class="nl-btn nl-btn-primary">Get a free plan</a>
      </div>""")
    out.append('    </div>\n  </article>\n  </main>\n')
    out += tail(src, 2)
    return path, "\n".join(out)


def index_page(cats):
    path = "equipment/index.html"
    url = f"{SITE}/equipment/"
    # One category is too thin a page to index, so this one waits for a second.
    staged = sum(not is_staged(c) for c, _ in cats) < 2
    shown = cats if staged else [(c, ms) for c, ms in cats if not is_staged(c)]
    title = "Home equipment spec sheets"
    desc = "Spec sheets for home accessibility equipment, one per model, from the makers' own product pages and manuals."
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": f"{url}#webpage", "url": url, "name": title, "description": desc,
         "isPartOf": {"@id": f"{SITE}/#website"}, "publisher": {"@id": f"{SITE}/#organization"},
         "breadcrumb": {"@id": f"{url}#breadcrumb"}, "inLanguage": "en-US"},
        bt.breadcrumb(f"{url}#breadcrumb", [("Home", f"{SITE}/"), ("Equipment", None)])]}
    out = shell(title, desc, "equipment/", jsonld, staged, "equipment", 1)
    out.append('  <main id="main">')
    out.append('  <article class="nl-blog">\n    <div class="nl-blog-inner">')
    out.append(f'      <h1 class="nl-blog-h1">{E(title)}</h1>')
    out.append('      <div class="nl-post-body">')
    out.append('        <p>One page per model, with the specs, the model number and the maker\'s manual, for the moment a lift beeps or stops, or when you are comparing two models. '
               'Every figure links the maker\'s own page or PDF with the date it was read. No prices, rankings or dealer names.</p>')
    out.append('        <ul>')
    for c, ms in shown:
        out.append(f'          <li><a href="{c["slug"]}/"><strong>{E(c["name"])}</strong></a>: {len(ms)} models. {E(c["summary"])}</li>')
    out.append('        </ul>')
    out.append('        <p>More categories are being added.</p>')
    out.append('      </div>')
    out.append('    </div>\n  </article>\n  </main>\n')
    out += tail("equipment", 1)
    return path, "\n".join(out)


def main():
    cats = []
    for f in sorted(DATA.glob("*.json")):
        cat = json.loads(f.read_text())
        models = [json.loads(p.read_text()) for p in sorted((DATA / cat["slug"]).glob("*.json"))]
        (OUT / cat["slug"]).mkdir(parents=True, exist_ok=True)
        for m in models:
            path, text = model_page(m, cat)
            (ROOT / path).write_text(text)
        path, text = category_page(cat, models)
        (ROOT / path).write_text(text)
        cats.append((cat, models))
    path, text = index_page(cats)
    (ROOT / path).write_text(text)
    print(f"equipment: {len(cats)} categories, {sum(len(ms) for _, ms in cats)} model pages")


if __name__ == "__main__":
    main()
