#!/usr/bin/env python3
"""Keep the shared nav and footer the same on every page.

Every page carries its own copy of the nav and footer (see CLAUDE.md,
"Architecture"), so a new product page used to mean editing every file by hand.
This script does that one job and nothing else:

1. Nav: rewrites the <nav class="nl-nav-links"> block from tools/topics.json: five
   topics, each a <details> with a panel of shelves, then Local help, search and the
   family page, then the page's own call-to-action button line exactly as it was. The
   phone menu starts with the same button as a row, then lists the topics with their shelves. The topic a page sits in is
   marked (is-here; open on a phone), and the page's own link has aria-current.
   Only live pages are linked, and no counts are shown, so the menu changes only when a
   page in it is released. Such a change is on every page, and tools/indexnow.py leaves
   it out. MENU, one inline script, closes the menu and counts what is opened.
2. Footer: rewrites the <div class="nl-footer-cols"> block to the same topics and
   shelves plus NestLonger, closed rows on a phone, and the fine-print line under it.
3. Landmarks: makes sure every page has one <main id="main"> (wrapping
   everything between the nav's </header> and the <footer> where a page has
   none) and a "Skip to content" link to it as the first element in <body>.
   The link is styled by .nl-skip in assets/styles.css (design-pass piece 3).
4. Conversion clicks: writes TRACK, one inline script, just before </body>.
   It sends a GA4 cta_click (src, page) for any click on a link to
   get-matched.html or /start/, and a form_start (src, page) on the first focus
   in a lead form, so a page added later is measured without anyone adding it.
   It also sends read_25, read_50 and read_75 as a visitor reads down <main>, and
   one next_nav, next_trail, next_footer, next_answer, next_block or next_body event when a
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

7. Script versions: assets/keep-typing.js, on pages with boxes to fill in,
   assets/inches.js, on pages that take inches, assets/fill-form.js, on pages that fill in
   an agency's form, and assets/print-page.js get the ?v= of their own bytes.
8. Printing: loads assets/print-page.js on every guide, post, pillar and town page.
9. Sending: loads assets/send-page.js on every page with "Read next".
   Pages that lay out their own paper (OWN_PAPER) don't get it.

It keeps each page's own path prefix ("" at the root, "../" one level down,
"/" on 404.html, taken from the page's existing Grab bars link) and its
indentation. Nothing else in the page is touched. It is retry-safe: a second run
changes no byte.

tools/build-sitemap.py runs it after the page generators, so on every CI push it
also covers the town pages, /towns/, /adu-planner/, /adu-permits/ and the blog
pages that build-blog.py rendered. To put a page in the menu, give it a shelf in
tools/topics.json.

    python3 tools/sync-shared-links.py
"""

import hashlib
import html as html_lib
import json
import re
import sys
from fnmatch import fnmatch
from pathlib import Path

import topics

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "assets", "worker", "node_modules", ".github", "_posts"}
EXTRA = [ROOT / "tools" / "blog-post.tmpl.html"]

# The five topics and their shelves come from tools/topics.json (tools/topics.py), live pages only.
# A shelf longer than FULL shows its first FEW pages in the menu and a link to the rest.
FULL, FEW = 5, 4
COMPANY = [
    ("who-helps/", "Local help"),
    ("family/", "Your family page"),
    ("blog/", "Blog"),
    ("about.html", "About"),
    ("search/", "Search the site"),
    ("privacy.html", "Privacy policy"),
]
FINE = (
    '<div class="nl-footer-fine"><span>© 2027 NestLonger.</span>'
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

VERSIONED = re.compile(r'(assets/(keep-typing\.js|print-page\.js|send-page\.js|inches\.js|days\.js|fill-form\.js|family-add\.js)\?v=)[0-9a-f]*')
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
          send('next_' + (a.closest('.nl-nav') ? 'nav' : a.closest('.nl-trail') ? 'trail' : a.closest('.nl-footer') ? 'footer'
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
# The menu opens without JavaScript. This closes it (a press outside, Escape, a link on this page, the
# keyboard leaving it), closes the footer groups on a phone, and counts what is opened, by name only.
MENU = """  <script id="nl-menu">
    // Menu and footer groups (tools/sync-shared-links.py).
    (function () {
      var nav = document.querySelector('.nl-nav'), wide = window.matchMedia && matchMedia('(min-width: 621px)');
      function each(list, fn) { Array.prototype.forEach.call(list, fn); }
      function groups() {
        each(document.querySelectorAll('.nl-footer-col'), function (d) {
          d.open = wide.matches; d.firstElementChild.tabIndex = wide.matches ? -1 : 0;
        });
      }
      if (wide) { groups(); if (wide.addEventListener) wide.addEventListener('change', groups); }
      // A table wider than its place (larger text, wider letter spacing) scrolls inside itself, and Tab reaches it.
      function wideTables() {
        each(document.querySelectorAll('main table'), function (t) {
          t.classList.remove('is-wide');
          if (t.offsetWidth > t.parentNode.clientWidth + 1 && getComputedStyle(t.parentNode).overflowX === 'visible') t.classList.add('is-wide');
          if (t.scrollWidth > t.clientWidth + 1 && getComputedStyle(t).overflowX === 'auto') t.tabIndex = 0;
          else t.removeAttribute('tabindex');
        });
      }
      // Runs again when a reader's own spacing or text size changes what is in the box.
      var queued, sizes = window.ResizeObserver && new ResizeObserver(function () {
        if (!queued) queued = requestAnimationFrame(function () { queued = 0; wideTables(); fits(); });
      });
      function watch(n) { if (sizes && n) sizes.observe(n); }
      each(document.querySelectorAll('main table'), function (t) { watch(t); watch(t.rows[0] && t.rows[0].cells[0]); });
      window.addEventListener('load', wideTables); window.addEventListener('resize', wideTables);
      // The bar: when its links don't fit, they stand closer, then the phone menu takes their place.
      // In that menu a button with no room wraps under the bar, out of sight (stylesheet, LARGER
      // TEXT). It is the first row of the menu, so skip it here.
      var links = nav && nav.querySelector('.nl-nav-links'), cta = nav && nav.querySelector('.nl-nav-links > .nl-btn'), bars = nav && nav.querySelector('.nl-nav-mobile');
      function fits() {
        if (!links || !bars) return;
        var inner = links.parentNode, was = nav.classList.contains('is-phone');
        nav.classList.remove('is-tight', 'is-phone');
        function over() { return !bars.offsetParent && links.getBoundingClientRect().right > inner.getBoundingClientRect().right - parseFloat(getComputedStyle(inner).paddingRight) + 1; }
        if (over()) nav.classList.add('is-tight');
        if (over()) nav.classList.add('is-phone');
        if (was !== nav.classList.contains('is-phone')) shut();
        if (cta) cta.style.visibility = bars.offsetParent && cta.offsetTop > bars.offsetTop + 20 ? 'hidden' : '';
      }
      if (links) { each([links, cta, links.parentNode, nav.querySelector('.nl-wordmark')], watch); fits(); }
      if (!nav) return;
      function send(name) { if (typeof gtag === 'function') gtag('event', name); }
      function opened() { return nav.querySelectorAll('.nl-menu[open], .nl-nav-mobile[open]'); }
      function shut() { each(opened(), function (d) { d.open = false; }); }
      nav.addEventListener('click', function (ev) {
        var s = ev.target.closest('summary'), a = ev.target.closest('a[href]'), d = s && s.parentNode;
        if (a && a.pathname === location.pathname) shut();
        if (!d || d.open) return;
        each(d.parentNode.children, function (o) { if (o !== d && o.open) o.open = false; });
        send('menu_' + (d.getAttribute('data-menu') || 'open'));
      });
      document.addEventListener('click', function (ev) { if (!nav.contains(ev.target)) shut(); });
      nav.addEventListener('focusout', function (ev) { if (ev.relatedTarget && !nav.contains(ev.relatedTarget)) shut(); });
      document.addEventListener('keydown', function (ev) {
        var d = ev.key === 'Escape' && opened()[0];
        if (d) { shut(); d.querySelector('summary').focus(); }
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
MENU_RE = re.compile(r'[ \t]*<script id="nl-menu">.*?</script>\n', re.S)
TRACK_RE = re.compile(r'[ \t]*<script id="nl-cta-track">.*?</script>\n', re.S)
SOURCES_RE = re.compile(r'[ \t]*<script id="nl-src">.*?</script>\n', re.S)
BODY_END = re.compile(r'</body>')


def prefix_of(html):
    m = GRAB.search(html)
    return m.group(1) if m else None


def esc(text):
    return html_lib.escape(text, quote=False)


def link(prefix, page, href, label, indent, name="", plain=False):
    """One link. plain: a link in the bar or a menu row, which names its section too."""
    here = ' aria-current="page"' if page == href else ""
    section = plain and href != "index.html" and page.startswith(href) and href.endswith("/")
    names = " ".join(n for n in (name, "is-active" if plain and (here or section) else "") if n)
    attr = f' class="{names}"' if names else ""
    return f'{indent}<a href="{prefix}{href}"{attr}{here}>{label}</a>\n'


def search_link(prefix, page, indent, in_bar):
    here = ' aria-current="page"' if page == SEARCH else ""
    active = " is-active" if here else ""
    if in_bar:
        return (f'{indent}<a href="{prefix}{SEARCH}" class="nl-nav-search{active}" '
                f'aria-label="Search the site"{here}>{SEARCH_SVG}</a>\n')
    return f'{indent}<a href="{prefix}{SEARCH}" class="nl-nav-search-row{active}"{here}>{SEARCH_SVG}Search</a>\n'


def topic_panel(prefix, page, topic, here, i):
    """A topic in the bar on a wide screen, and the panel it opens."""
    shelves = topics.live_shelves(topic)
    start = topic["start"]
    out = [f'{i}<details class="nl-menu{" is-here" if here else ""}" name="nl-menu" data-menu="{topic["key"]}">\n',
           f'{i}  <summary>{topic["label"]}</summary>\n',
           f'{i}  <div class="nl-menu-panel"><div class="nl-menu-inner">\n',
           f'{i}    <div class="nl-menu-top">\n',
           link(prefix, page, start["page"], esc(start["label"]), i + "      ", "nl-menu-start"),
           link(prefix, "", f'guides/#{topic["anchor"]}', topic["all"], i + "      ", "nl-menu-all"),
           f'{i}    </div>\n',
           f'{i}    <div class="nl-menu-cols{" nl-menu-cols-3" if len(shelves) > 4 else ""}">\n']
    for shelf, pages in shelves:
        shown = pages if len(pages) <= FULL else pages[:FEW]
        out.append(f'{i}      <div><div class="nl-menu-h">{esc(shelf["name"])}</div><ul>\n')
        for p in shown:
            out.append(f'{i}        <li>{link(prefix, page, p["page"], esc(p["label"]), "").strip()}</li>\n')
        if shown is not pages:
            more = f'See all<span class="nl-sr">: {esc(shelf["name"])}</span>'
            out.append(f'{i}        <li>{link(prefix, "", "guides/#" + shelf["id"], more, "", "nl-menu-more").strip()}</li>\n')
        out.append(f"{i}      </ul></div>\n")
    out.append(f"{i}    </div>\n{i}  </div></div>\n{i}</details>\n")
    return "".join(out)


def topic_links(prefix, page, topic, i, first=""):
    """The starting page and the shelves, as the phone menu and the footer list them."""
    start = topic["start"]
    return link(prefix, page, start["page"], esc(start["label"]), i, first) + "".join(
        link(prefix, "", f'guides/#{shelf["id"]}', esc(shelf["name"]), i) for shelf, _ in topics.live_shelves(topic))


def fix_nav(html, page, prefix):
    m = NAV.search(html)
    if not m:
        return html
    block = m.group(0)
    line_start = html.rfind("\n", 0, m.start()) + 1
    indent = html[line_start:m.start()]
    cta = NAV_CTA.search(block)
    i1, i2, i3 = indent + "  ", indent + "    ", indent + "      "
    page = topics.address_of(page)
    at = topics.place_of(page)[0]
    data = topics.load()
    out = ['<nav class="nl-nav-links">\n']
    out += [topic_panel(prefix, page, t, at is t, i1) for t in data["topics"]]
    out.append(link(prefix, page, "who-helps/", data["local"]["label"], i1, plain=True))
    out.append(search_link(prefix, page, i1, in_bar=True))
    out.append(link(prefix, page, "family/", "Family page", i1, plain=True))
    if cta:
        out.append(i1 + cta.group(0).strip() + "\n")
    out.append(i1 + '<details class="nl-nav-mobile">\n')
    out.append(i2 + f'<summary aria-label="Menu">{MENU_SVG}</summary>\n')
    out.append(i2 + '<div class="nl-nav-mobile-panel">\n')
    if cta:  # with larger text the button leaves the bar, so its row is always here
        out.append(i2 + re.sub(r'class="[^"]*"', 'class="nl-nav-plan"', cta.group(0).strip(), count=1) + "\n")
    out.append(search_link(prefix, page, i2, in_bar=False))
    for t in data["topics"]:
        here = " is-here" if at is t else ""
        out.append(f'{i2}<details class="nl-menu-row{here}" name="nl-menu-row" data-menu="{t["key"]}"{" open" if here else ""}>\n'
                   f'{i3}<summary>{t["label"]}</summary>\n')
        out.append(topic_links(prefix, page, t, i3, "nl-menu-first"))
        out.append(link(prefix, "", f'guides/#{t["anchor"]}', t["all"], i3))
        out.append(f"{i2}</details>\n")
    out.append(link(prefix, page, "who-helps/", data["local"]["label"], i2))
    out.append(link(prefix, page, "blog/", "Blog", i2))
    out.append(link(prefix, page, "family/", "Your family page", i2))
    out.append(i2 + "</div>\n")
    out.append(i1 + "</details>\n")
    out.append(indent + "</nav>")
    return html[: m.start()] + "".join(out) + html[m.end():]


def fix_footer(html, page, prefix):
    m = FOOTER_COLS_RE.search(html)
    if not m:
        return html
    opening = m.group("open")
    indent = opening[: len(opening) - len(opening.lstrip())]
    c, h = indent + "  ", indent + "    "
    page = topics.address_of(page)
    groups = [(t["label"], topic_links(prefix, page, t, h)) for t in topics.load()["topics"]]
    groups.append(("NestLonger", "".join(link(prefix, page, href, label, h) for href, label in COMPANY)))
    lines = [f'{c}<details class="nl-footer-col" open>\n{h}<summary class="nl-footer-col-h">{label}</summary>\n{links}{c}</details>\n'
             for label, links in groups]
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
    """Fill each plan block. data-town puts the town in the question; data-zip goes in the links,
    with one more link for a parent who lives in another town. Retry-safe."""
    def fill(m):
        i, src = m.group("ind"), m.group("src")
        opening = m.group(0)[: m.group(0).index(">")]
        known = {k: v for k, v in re.findall(r' data-(town|zip)="([^"]*)"', opening)}
        town, zip_code = known.get("town", ""), known.get("zip", "")
        keep = "".join(f' data-{k}="{v}"' for k, v in known.items())
        ask = f"Who in {town} are you asking about?" if town else "Who are you asking about?"
        zip_part = f"&amp;zip={zip_code}" if zip_code else ""
        tiles = "".join(
            f'{i}    <a class="nl-start-tile" href="{prefix}start/?src={src}{zip_part}&amp;who={who}">{label}</a>\n'
            for who, label in WHO)
        elsewhere = (f'{i}  <p><a href="{prefix}start/?src={src}">My parent lives somewhere else</a></p>\n' if zip_code else "")
        return (f'{i}<aside class="nl-post-cta nl-plan-start" data-plan="{m.group("place")}" data-src="{src}"{keep} '
                f'aria-label="Free plan">\n'
                f'{i}  <div class="nl-post-cta-h">{ask}</div>\n'
                f'{i}  <div class="nl-start-tiles">\n{tiles}{i}  </div>\n'
                f'{i}  <p>A few questions, then a plan with a first step. Free, and no email needed to see it.</p>\n'
                f'{elsewhere}{i}</aside>')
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


MARK_NEXT = '<sup class="nl-mark-next">'


def fix_marks(html):
    """A source mark that touches the mark before it, or a link in a table cell, is named so the
    stylesheet can part the two. CSS alone can't tell: it skips the words between two marks. Retry-safe."""
    html = html.replace(MARK_NEXT, "<sup>")
    html = re.sub(r"</sup>(\s*)<sup>", lambda m: "</sup>" + m.group(1) + MARK_NEXT, html)
    return re.sub(r"<t[dh]\b.*?</t[dh]>", lambda m: re.sub(r"</a><sup>", "</a>" + MARK_NEXT, m.group(0)), html, flags=re.S)


def fix_track(html):
    """MENU and one TRACK block, just before </body>, after SOURCES on a page with numbered marks. Retry-safe."""
    html = MENU_RE.sub("", SOURCES_RE.sub("", TRACK_RE.sub("", html)))
    ends = list(BODY_END.finditer(html))
    if not ends:
        return html
    i = ends[-1].start()
    return html[:i] + (SOURCES if '<sup><a href="#src-' in html else "") + MENU + TRACK + html[i:]


# Pages whose own print rules lay out the whole page, and pages nobody prints to read.
OWN_PAPER = {"guides/medication-list/index.html", "guides/important-papers/index.html",
             "guides/coming-home-from-the-hospital/index.html", "printables/index.html",
             "guides/index.html", "search/index.html", "404.html"}
OWN_PAPER_DIRS = {"start", "family"}
PRINT_RE = re.compile(r'[ \t]*<script defer src="[^"]*assets/print-page\.js[^"]*"></script>\n')


def fix_print(html, page, prefix):
    """assets/print-page.js, last before </body>, on pages people print to read. Retry-safe."""
    html = PRINT_RE.sub("", html)
    if page in OWN_PAPER or page.split("/")[0] in OWN_PAPER_DIRS:
        return html
    ends = list(BODY_END.finditer(html))
    if not ends or not ("nl-post-body" in html or "nl-faq-item" in html):
        return html
    i = ends[-1].start()
    return f'{html[:i]}  <script defer src="{prefix}assets/print-page.js?v="></script>\n{html[i:]}'


SEND_RE = re.compile(r'[ \t]*<script defer src="[^"]*assets/send-page\.js[^"]*"></script>\n')


def has_read_next(page, data=json.loads((ROOT / "tools" / "read-next.json").read_text(encoding="utf-8"))):
    """Asked of the map, not the page: build-read-next.py runs later, on pages a generator just wrote."""
    return page in data["pages"] or page not in data["none"] and any(
        fnmatch(page, f["pages"]) and page.count("/") == f["pages"].count("/") for f in data["families"])


def fix_send(html, page, prefix):
    """assets/send-page.js, last before </body>, on pages with "Read next". Retry-safe."""
    html = SEND_RE.sub("", html)
    ends = list(BODY_END.finditer(html))
    if not ends or not has_read_next(page):
        return html
    i = ends[-1].start()
    return f'{html[:i]}  <script defer src="{prefix}assets/send-page.js?v="></script>\n{html[i:]}'


def pages():
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if set(rel.parts) & SKIP_DIRS:
            continue
        yield path
    for path in EXTRA:
        if path.exists():
            yield path


def fix_versions(html):
    """The version after a shared script's name is made from the file, so a change reaches readers at once."""
    def version(m):
        return m.group(1) + hashlib.sha256((ROOT / "assets" / m.group(2)).read_bytes()).hexdigest()[:10]
    return VERSIONED.sub(version, html)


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
        new = fix_versions(fix_send(fix_print(fix_track(fix_marks(fix_sources(fix_end(fix_plan(fix_landmarks(fix_nav(fix_footer(html, page, prefix), page, prefix)), prefix), prefix)))), page, prefix), page, prefix))
        if new != html:
            path.write_text(new, encoding="utf-8")
            changed += 1
            print(f"  synced {path.relative_to(ROOT)}")
    print(f"sync-shared-links: {changed} file(s) changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
