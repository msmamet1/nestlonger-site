#!/usr/bin/env python3
"""Keep the shared nav and footer the same on every page.

Every page carries its own copy of the nav and footer (see CLAUDE.md,
"Architecture"), so a new product page used to mean editing every file by hand.
This script does that one job and nothing else:

1. Nav: rewrites the <nav class="nl-nav-links"> block to NAV_LINKS, in the
   inline bar and in the mobile panel (the panel also carries MOBILE_ONLY),
   keeps the page's own call-to-action button line exactly as it was, and sets
   class="is-active" on the link that names the page. The search link follows the
   links: an icon in the bar, and the first, labelled line of the mobile panel.
2. Footer: rewrites the <div class="nl-footer-cols"> block to FOOTER_COLS, four
   named columns, and the fine-print line under it.
3. Landmarks: makes sure every page has one <main id="main"> (wrapping
   everything between the nav's </header> and the <footer> where a page has
   none) and a "Skip to content" link to it as the first element in <body>.
   The link is styled by .nl-skip in assets/styles.css (design-pass piece 3).
4. Conversion clicks: writes TRACK, one inline script, just before </body>.
   It sends a GA4 cta_click (src, page) for any click on a link to
   get-matched.html or /start/, and a form_start (src, page) on the first focus
   in a lead form, so a page added later is measured without anyone adding it.
   It also sends read_25, read_50 and read_75 as a visitor reads down <main>, and
   one next_nav, next_footer, next_answer, next_block or next_body event when a
   link opens another page of the site, named for where the link was. A new card
   or related-links component goes in BLOCK inside the script.
   A link to the family page sends family_door instead, with from: menu, home, footer or page.
   A link to /start/ also sends plan_mid, plan_end, plan_nav or plan_hero, named
   for where it was.
   The older product_cta_click and post_product_click scripts are left alone.
5. Plan block: fills every <aside class="nl-post-cta nl-plan-start"
   data-plan="mid|end" data-src="..."> with the first question of /start/, one
   link an answer. The page or its generator says where the block goes and names
   its src; the words are here, once. WHO must match WHO in start/index.html,
   which takes who out of the address before GA4 records the page.
6. Sources: writes SOURCES on every page with numbered source marks. A tap on a
   mark opens a small box with the source's name, its read date and a link out,
   filled from the list already on the page.

It keeps each page's own path prefix ("" at the root, "../" one level down,
"/" on 404.html, taken from the page's existing Grab bars link) and its
indentation. Nothing else in the page is touched. It is retry-safe: a second run
changes no byte.

tools/build-sitemap.py runs it after the page generators, so on every CI push it
also covers the town pages, /towns/, /adu-planner/, /adu-permits/ and the blog
pages that build-blog.py rendered. To add a product page to every footer, add it
to FOOTER_COLS. To add it to the nav, extend NAV_LINKS.

    python3 tools/sync-shared-links.py
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "assets", "worker", "node_modules", ".github", "_posts"}
EXTRA = [ROOT / "tools" / "blog-post.tmpl.html"]

# Nav, in order: (href relative to the site root, label). "index.html#tools" is
# written as "#tools" on the homepage itself.
NAV_LINKS = [
    ("grab-bars.html", "Grab bars"),
    ("bathroom-safety.html", "Bathroom safety"),
    ("in-home-care.html", "Care"),
    ("paying-for-it.html", "Paying for it"),
    ("index.html#tools", "Free tools"),
    ("blog/", "Blog"),
]
# Added to the mobile panel only, after Blog. The bar on a wide screen is full.
MOBILE_ONLY = [("family/", "Your family page")]

# Footer columns, in order. Each column is a list of (heading, links).
FOOTER_COLS = [
    [("The home", [
        ("grab-bars.html", "Grab bars"),
        ("bathroom-safety.html", "Bathroom safety"),
        ("stairlifts-ramps.html", "Stair lifts and ramps"),
        ("aging-in-place-modifications/", "Changes room by room"),
        ("adus.html", "ADUs"),
        ("towns/", "Town ADU rules"),
        ("adu-permits/", "ADU permit data"),
        ("contractors/", "Check a contractor"),
    ])],
    [("The money", [("paying-for-it.html", "Paying for it")]),
     ("The care", [
         ("in-home-care.html", "In-home care"),
         ("who-helps/", "Who helps your family"),
     ]),
     ("The paperwork", [("paperwork.html", "The paperwork")])],
    [("Free tools", [
        ("readiness/", "Readiness check"),
        ("benefits-check/", "Benefits check"),
        ("bathroom-check/", "Bathroom check"),
        ("guides/coming-home-from-the-hospital/", "Coming home from the hospital"),
        ("adu-planner/", "ADU planner"),
        ("ramp-calculator/", "Ramp calculator"),
        ("bathroom-measurements/", "Bathroom measurements"),
        ("doorways/", "Doorway measurements"),
        ("handrails/", "Handrail measurements"),
        ("reach-and-counters/", "Counter and reach measurements"),
        ("bed-rails/", "Bed rail safety"),
    ])],
    [("Company", [
        ("family/", "Your family page"),
        ("about.html", "About"),
        ("blog/", "Blog"),
        ("search/", "Search the site"),
        ("privacy.html", "Privacy policy"),
    ])],
]
FINE = (
    '<div class="nl-footer-fine"><span>© 2026 NestLonger.</span>'
    '<span>The home you love, for as long as possible.</span></div>'
)
MENU_SVG = (
    '<svg width="18" height="12" viewBox="0 0 18 12" aria-hidden="true" fill="none" '
    'stroke="currentColor" stroke-width="1.6" stroke-linecap="round">'
    '<path d="M1 1h16M1 6h16M1 11h16"/></svg>'
)
SEARCH = "search/"
SEARCH_SVG = (
    '<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true" fill="none" '
    'stroke="currentColor" stroke-width="1.6" stroke-linecap="round">'
    '<circle cx="7.5" cy="7.5" r="5.5"/><path d="M11.8 11.8 16.5 16.5"/></svg>'
)

GRAB = re.compile(r'<a href="([^"]*?)grab-bars\.html"')
NAV = re.compile(r'<nav class="nl-nav-links">.*?</nav>', re.S)
NAV_CTA = re.compile(r'^[ \t]*<a href="[^"]*" class="nl-btn[^"]*">[^\n]*</a>\n', re.M)
FOOTER_COLS_RE = re.compile(
    r'(?P<open>[ \t]*<div class="nl-footer-cols">\n)(?P<body>.*?)'
    r'(?P<close>\n[ \t]*</div>\n[ \t]*</div>\n)'
    r'(?P<fine>[ \t]*<div class="nl-footer-fine">.*?</div>\n)',
    re.S,
)
BODY = re.compile(r'(<body[^>]*>\n)')
HEADER_END = re.compile(r'(</header>\n)')
FOOTER_START = re.compile(r'\n([ \t]*)<footer\b')
SKIP = '  <a class="nl-skip" href="#main">Skip to content</a>\n'

# Shared conversion-path measurement. Sends no field values, does nothing
# without gtag, never holds up the navigation; with JavaScript off nothing runs.
TRACK = """  <script id="nl-cta-track">
    // Clicks and reading depth (tools/sync-shared-links.py). Sends event names and
    // this page's address, never words, numbers or places.
    (function () {
      if (!window.URL || !document.addEventListener) return;
      function send(name, data) {
        if (typeof gtag !== 'function') return;
        data = data || {}; data.transport_type = 'beacon'; gtag('event', name, data);
      }
      var BLOCK = '.nl-post-related,.nl-part,.nl-tile,.nl-blog-item,.nl-vert-card,.nl-fin-card,.nl-ins-card,.nl-q-link,.nl-orbit-tag';
      document.addEventListener('click', function (ev) {
        var a = ev.target.closest && ev.target.closest('a[href]'), u;
        if (!a) return;
        try { u = new URL(a.href, location.href); } catch (e) { return; }
        if (u.origin !== location.origin) return;
        if (/\\/get-matched\\.html$/.test(u.pathname) || u.pathname.indexOf('/start/') === 0) {
          send('cta_click', { src: u.searchParams.get('src') || 'none', page: location.pathname });
          var at = a.closest('[data-plan]');
          at = at ? at.getAttribute('data-plan') : a.closest('.nl-nav') ? 'nav' : a.closest('.nl-hero') ? 'hero' : a.closest('.nl-email-cta') ? 'end' : '';
          if (at) send('plan_' + at);
        } else if (u.pathname === '/family/' && location.pathname !== '/family/') {
          send('family_door', { from: a.closest('.nl-nav') ? 'menu' : a.closest('.nl-footer') ? 'footer' : a.closest('.nl-fam-strip') ? 'home' : 'page' });
        } else if (u.pathname !== location.pathname && /(\\/|\\.html)$/.test(u.pathname)) {
          send('next_' + (a.closest('.nl-nav') ? 'nav' : a.closest('.nl-footer') ? 'footer'
            : a.closest('[aria-live]:not(p),.nl-rd-app,.nl-search-hits') ? 'answer' : a.closest(BLOCK) ? 'block' : 'body'));
        }
      });
      var started = false;
      document.addEventListener('focusin', function (ev) {
        var f = !started && ev.target.closest && ev.target.closest('form[action="/api/lead"]');
        if (!f) return;
        started = true;
        var s = f.querySelector('input[name="source"]');
        send('form_start', { src: (s && s.value) || 'none', page: location.pathname });
      });
      // read_25, 50, 75: once each, after a first scroll, tap or key.
      var main = document.querySelector('main'), moved = false, seen = {}, marks = [];
      if (!main || !window.IntersectionObserver || !window.ResizeObserver) return;
      function flush() {
        if (moved && main.offsetHeight >= innerHeight * 1.5) marks.forEach(function (m) {
          if (seen[m.at] === 1) { seen[m.at] = 2; send('read_' + m.at); }
        });
      }
      var io = new IntersectionObserver(function (list) {
        list.forEach(function (e) { if (seen[e.target.at] !== 2) seen[e.target.at] = +e.isIntersecting; });
        flush();
      }, { rootMargin: '999999px 0px 0px 0px' });
      [25, 50, 75].forEach(function (at) {
        var m = document.createElement('i');
        m.at = at; m.style.cssText = 'position:absolute;left:0;width:1px;height:1px;pointer-events:none';
        m.setAttribute('aria-hidden', 'true'); marks.push(m); document.body.appendChild(m);
      });
      new ResizeObserver(function () {
        var top = main.getBoundingClientRect().top + pageYOffset;
        marks.forEach(function (m) { m.style.top = top + main.offsetHeight * m.at / 100 + 'px'; if (!m.on) { m.on = 1; io.observe(m); } });
      }).observe(main);
      ['wheel', 'touchmove', 'pointerdown', 'keydown'].forEach(function (t) {
        addEventListener(t, function () { if (!moved) { moved = true; flush(); } }, { passive: true });
      });
    })();
  </script>
"""
# A numbered source mark opens its source in place. Filled from the page's own list; without
# popover support, or with JavaScript off, the mark stays the link it is.
SOURCES = """  <script id="nl-src">
    // Source marks (tools/sync-shared-links.py).
    (function () {
      if (!('popover' in HTMLElement.prototype)) return;
      var box, mark, wasOpen;
      function el(tag, name, text) { var n = document.createElement(tag); if (name) n.className = name; n.textContent = text; return n; }
      function markOf(ev) { return ev.target.closest && ev.target.closest('sup a[href^="#src-"]'); }
      document.addEventListener('pointerdown', function (ev) {
        wasOpen = box && box.matches(':popover-open') && markOf(ev) === mark;
      }, true);
      document.addEventListener('click', function (ev) {
        var a = markOf(ev), li = a && document.getElementById(a.hash.slice(1)), link = li && li.querySelector('a[href^="http"]');
        if (!link || ev.metaKey || ev.ctrlKey || ev.shiftKey) return;
        ev.preventDefault();
        if (wasOpen && a === mark) { wasOpen = false; return; }
        if (!box) {
          box = el('div', 'nl-src-box', '');
          box.popover = 'auto'; box.tabIndex = -1;
          box.setAttribute('role', 'dialog');
          box.addEventListener('toggle', function (e) {
            if (e.newState === 'closed' && (box.contains(document.activeElement) || document.activeElement === document.body)) mark.focus({ preventScroll: true });
          });
          document.body.appendChild(box);
        }
        if (box.matches(':popover-open')) box.hidePopover();
        mark = a;
        var all = li.textContent.replace(/\\s+/g, ' ').trim(), name = link.textContent.replace(/\\s+/g, ' ').trim(), at = all.indexOf(name);
        var rest = at < 0 ? '' : all.slice(at + name.length).replace(/^[\\s.,;]+/, '');
        box.textContent = '';
        box.setAttribute('aria-label', 'Source ' + a.textContent.replace(/\\D/g, ''));
        box.appendChild(el('p', 'nl-src-name', at < 0 ? all : all.slice(0, at) + name));
        if (rest) box.appendChild(el('p', 'nl-src-read', rest.charAt(0).toUpperCase() + rest.slice(1)));
        var open = el('a', '', 'Open the source');
        open.href = link.href;
        box.appendChild(open);
        box.showPopover();
        var r = a.getBoundingClientRect(), wide = document.documentElement.clientWidth;
        box.style.left = Math.max(16, Math.min(r.left - 24, wide - box.offsetWidth - 16)) + pageXOffset + 'px';
        var under = r.bottom + 10, over = r.top - 10 - box.offsetHeight;
        box.style.top = (under + box.offsetHeight > innerHeight && over > 72 ? over : under) + pageYOffset + 'px';
        box.focus({ preventScroll: true });
      });
    })();
  </script>
"""
# The plan's first question, as links, so it works with JavaScript off.
WHO = [("mom", "My mom"), ("dad", "My dad"), ("both", "Both my parents"),
       ("self", "Myself"), ("other", "Someone else in my family")]
PLAN_RE = re.compile(
    r'(?P<ind>[ \t]*)<aside class="nl-post-cta nl-plan-start" data-plan="(?P<place>mid|end)" '
    r'data-src="(?P<src>[^"]*)"[^>]*>.*?</aside>', re.S)
TRACK_RE = re.compile(r'[ \t]*<script id="nl-cta-track">.*?</script>\n', re.S)
SOURCES_RE = re.compile(r'[ \t]*<script id="nl-src">.*?</script>\n', re.S)
BODY_END = re.compile(r'</body>')


def prefix_of(html):
    m = GRAB.search(html)
    return m.group(1) if m else None


def is_active(page, href):
    """The nav link that names the page. Blog pages light up Blog."""
    if href == "blog/":
        return page.startswith("blog/") or page == "tools/blog-post.tmpl.html"
    if href == SEARCH:
        return page == "search/index.html"
    return page in (href, href + "index.html")


def link(prefix, page, href, label, indent):
    if href == "index.html#tools":
        target = "#tools" if page == "index.html" else prefix + "index.html#tools"
    else:
        target = prefix + href
    active = ' class="is-active"' if is_active(page, href) else ""
    return f'{indent}<a href="{target}"{active}>{label}</a>\n'


def search_link(prefix, page, indent, in_bar):
    active = " is-active" if is_active(page, SEARCH) else ""
    if in_bar:
        return (f'{indent}<a href="{prefix}{SEARCH}" class="nl-nav-search{active}" '
                f'aria-label="Search the site">{SEARCH_SVG}</a>\n')
    return f'{indent}<a href="{prefix}{SEARCH}" class="nl-nav-search-row{active}">{SEARCH_SVG}Search</a>\n'


def fix_nav(html, page, prefix):
    m = NAV.search(html)
    if not m:
        return html
    block = m.group(0)
    line_start = html.rfind("\n", 0, m.start()) + 1
    indent = html[line_start:m.start()]
    cta = NAV_CTA.search(block)
    i1, i2 = indent + "  ", indent + "    "
    out = ['<nav class="nl-nav-links">\n']
    for href, label in NAV_LINKS:
        out.append(link(prefix, page, href, label, i1))
    out.append(search_link(prefix, page, i1, in_bar=True))
    if cta:
        out.append(i1 + cta.group(0).strip() + "\n")
    out.append(i1 + '<details class="nl-nav-mobile">\n')
    out.append(i2 + f'<summary aria-label="Menu">{MENU_SVG}</summary>\n')
    out.append(i2 + '<div class="nl-nav-mobile-panel">\n')
    out.append(search_link(prefix, page, i2, in_bar=False))
    for href, label in NAV_LINKS + MOBILE_ONLY:
        out.append(link(prefix, page, href, label, i2))
    out.append(i2 + "</div>\n")
    out.append(i1 + "</details>\n")
    out.append(indent + "</nav>")
    return html[: m.start()] + "".join(out) + html[m.end():]


def fix_footer(html, prefix):
    m = FOOTER_COLS_RE.search(html)
    if not m:
        return html
    opening = m.group("open")
    indent = opening[: len(opening) - len(opening.lstrip())]
    c, h = indent + "  ", indent + "    "
    lines = []
    for col in FOOTER_COLS:
        lines.append(c + '<div class="nl-footer-col">\n')
        for heading, links in col:
            lines.append(h + f'<div class="nl-footer-col-h">{heading}</div>\n')
            for href, label in links:
                lines.append(h + f'<a href="{prefix}{href}">{label}</a>\n')
        lines.append(c + "</div>\n")
    fine = m.group("fine")
    fine_indent = fine[: len(fine) - len(fine.lstrip())]
    new = opening + "".join(lines).rstrip("\n") + m.group("close") + fine_indent + FINE + "\n"
    return html[: m.start()] + new + html[m.end():]


def fix_landmarks(html):
    """One <main id="main"> and a skip link to it. Retry-safe."""
    if "<main" not in html:
        if len(HEADER_END.findall(html)) != 1 or len(FOOTER_START.findall(html)) != 1:
            return html
        html = HEADER_END.sub(lambda m: m.group(1) + '\n  <main id="main">\n', html, count=1)
        html = FOOTER_START.sub(lambda m: "\n  </main>\n\n" + m.group(1) + "<footer", html, count=1)
    elif 'id="main"' not in html:
        html = html.replace("<main>", '<main id="main">', 1)
    if 'class="nl-skip"' not in html:
        html = BODY.sub(lambda m: m.group(1) + SKIP, html, count=1)
    return html


def fix_plan(html, prefix):
    """Fill each plan block. Retry-safe."""
    def fill(m):
        i, src = m.group("ind"), m.group("src")
        tiles = "".join(
            f'{i}    <a class="nl-start-tile" href="{prefix}start/?src={src}&amp;who={who}">{label}</a>\n'
            for who, label in WHO)
        return (f'{i}<aside class="nl-post-cta nl-plan-start" data-plan="{m.group("place")}" data-src="{src}" '
                f'aria-label="Start a free plan">\n'
                f'{i}  <div class="nl-post-cta-h">Who are you asking about?</div>\n'
                f'{i}  <div class="nl-start-tiles">\n{tiles}{i}  </div>\n'
                f'{i}  <p>A few questions, then a plan with a first step. Free, and no email needed to see it.</p>\n'
                f'{i}</aside>')
    return PLAN_RE.sub(fill, html)


# The end of a page that has the plan block partway down: one button, and the family page's link where
# tools/build-family-todos.py adds it. A page with the block only at its end keeps the block.
NEXT_START, NEXT_END = "<!-- nl-next-step -->", "<!-- /nl-next-step -->"
END_PLAN = re.compile(r'(?P<ind>[ \t]*)<aside class="nl-post-cta nl-plan-start" data-plan="end" data-src="(?P<src>[^"]*)"[^>]*>.*?</aside>\n?', re.S)
NEXT_BEFORE = re.compile(r'^([ \t]*)(?:<!-- nl-family-todo -->|<!-- nl-read-next -->|<(?:div|section)[^>]*class="nl-post-sources")', re.M)


def fix_end(html, prefix):
    """The one line in place of the second plan block, after the questions. Retry-safe."""
    m = END_PLAN.search(html)
    if not m or 'data-plan="mid"' not in html:
        return html
    rest = html[: m.start()] + html[m.end():]
    if NEXT_START in rest:
        return rest
    spot = NEXT_BEFORE.search(rest)
    at, i = (spot.start(), spot.group(1)) if spot else (m.start(), m.group("ind"))
    block = (f'{i}{NEXT_START}\n{i}<div class="nl-next-step" data-plan="end">\n'
             f'{i}  <a class="nl-btn nl-btn-primary" href="{prefix}start/?src={m.group("src")}">Get a free plan</a>\n'
             f'{i}</div>\n{i}{NEXT_END}\n')
    return rest[:at] + block + rest[at:]


LIST_RE = re.compile(
    r'(?P<head><(?:div|section)[^>]*class="nl-post-sources"[^>]*>\s*<h2[^>]*>[^<]*</h2>\n)(?P<between>(?:(?!</?(?:ol|details|section|div)\b).)*?)'
    r'(?:[ \t]*<details class="nl-steps-fold">\s*<summary.*?</summary>\n)?'
    r'(?P<ind>[ \t]*)(?P<list><ol[^>]*>.*?</ol>)(?:\s*</details>)?', re.S)


def fix_sources(html):
    """The list of sources closed behind a button that says how many. A mark still opens its own. Retry-safe."""
    def fold(m):
        i, n = m.group("ind"), m.group("list").count("<li")
        name = "source" if n == 1 else f"{n} sources"
        return (f'{m.group("head")}{m.group("between")}{i}<details class="nl-steps-fold">\n'
                f'{i}  <summary class="nl-btn nl-btn-ghost"><span class="nl-steps-fold-show">Show the {name}</span>'
                f'<span class="nl-steps-fold-hide">Hide the {name}</span></summary>\n'
                f'{i}{m.group("list")}\n{i}</details>')
    return LIST_RE.sub(fold, html, count=1)


def fix_track(html):
    """One TRACK block, just before </body>, after SOURCES on a page with numbered marks. Retry-safe."""
    html = SOURCES_RE.sub("", TRACK_RE.sub("", html))
    ends = list(BODY_END.finditer(html))
    if not ends:
        return html
    i = ends[-1].start()
    return html[:i] + (SOURCES if '<sup><a href="#src-' in html else "") + TRACK + html[i:]


def pages():
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if set(rel.parts) & SKIP_DIRS:
            continue
        yield path
    for path in EXTRA:
        if path.exists():
            yield path


def main():
    changed = 0
    for path in pages():
        html = path.read_text(encoding="utf-8")
        if 'class="nl-footer"' not in html and 'class="nl-nav-links"' not in html:
            continue
        prefix = prefix_of(html)
        if prefix is None:
            print(f"  skip (no Grab bars link): {path.relative_to(ROOT)}")
            continue
        page = path.relative_to(ROOT).as_posix()
        new = fix_track(fix_sources(fix_end(fix_plan(fix_landmarks(fix_nav(fix_footer(html, prefix), page, prefix)), prefix), prefix)))
        if new != html:
            path.write_text(new, encoding="utf-8")
            changed += 1
            print(f"  synced {path.relative_to(ROOT)}")
    print(f"sync-shared-links: {changed} file(s) changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
