#!/usr/bin/env python3
"""Structural check of the whole site: every JSON-LD block parses, and every
internal link and asset reference resolves to a file in the repo, a link to a part of
a page names a part that is there and never ends in index.html, and every page sits on one shelf in tools/topics.json,
which the menu and /guides/ are written from. No page may be dated after today in the
sitemap (tools/page-dates.json), and every public page names a picture that is in
the repo. An answer in a page's FAQPage data has the page's own words
(tools/faq_words.py). A typed text size, color, corner, shadow or space, a pasted style
block or a skipped heading level is one too (tools/style-lint.py). So is a link to the plan from a
page whose topic the plan doesn't know (SRC_TOPIC in start/index.html); a new post only gets a warning. It also names, without failing, each phone
number in page text that isn't a link (tools/phones.py links them), a day on which more than
30 pages changed, a page whose shared picture isn't drawn yet, a live guide or post that
fewer than three other pages link in their text (tools/build-page-links.py), a waiting one
that no line there links, and the ten public
pages whose sources were read longest ago.

Run it after the generators (tools/build-blog.py, tools/build-sitemap.py), so pages
CI renders from blog/_posts/*.md and towns/_data/*.json exist when links to them are
checked. .github/workflows/claim-check.yml does exactly that on every push.

A JSON-LD block that does not parse is dropped by search engines without a warning,
and a broken internal link is a dead end for a visitor and a crawler. Neither shows
anywhere else until rich results or rankings quietly drop.

Usage: python3 tools/site-lint.py      exit 1 when anything is found
"""
import html
import importlib
import json
import os
import re
import sys
from urllib.parse import parse_qs, unquote, urlsplit

import checked
import faq_words
import page_dates
import phones
import share_pictures
import topics

plain_check = importlib.import_module('plain-check')
page_links = importlib.import_module('build-page-links')
style_lint = importlib.import_module('style-lint')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {'.git', '.github', 'tools', 'worker', 'node_modules'}
LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S | re.I)
REF = re.compile(r'''<(?:a|link|img|script|source|iframe)\b[^>]*?\b(?:href|src)\s*=\s*["']([^"']+)["']''', re.I)
EXTERNAL = re.compile(r'^(?:[a-z][a-z0-9+.-]*:|//)', re.I)  # http:, mailto:, tel:, data:, //host
GROUP = re.compile(r'<details class="nl-row nl-faq-group">.*?<h3 class="nl-row-q">(.*?)</h3> <span class="nl-row-line">(\d+) questions</span>'
                   r'(.*?)(?=<details class="nl-row nl-faq-group">|</section>|\Z)', re.S)
ID = re.compile(r'''\s(?:id|name)\s*=\s*["']([^"']+)["']''', re.I)
PARTS_BY_SCRIPT = {('family/index.html', 'example')}  # the page's script reads these
CLOSED_PART = re.compile(r'<details\b[^>]*\bid="')
MAX_LOOSE_QUESTIONS = 15  # a longer list is sorted into topics a reader can pick from
TITLE = re.compile(r'<title>(.*?)</title>', re.S)
DESCRIPTION = re.compile(r'<meta\s+name="description"\s+content="(.*?)"', re.S)
MAX_TITLE, MAX_DESCRIPTION = 61, 160
PICTURE = re.compile(r'<meta property="og:image" content="([^"]*)"')
SITE = 'https://www.nestlonger.com/'
PLAN_LINK = re.compile(r'''<a\b[^>]*?\bhref="[^"]*?start/\?([^"#]*)''')
# Pages about no one topic. The plan asks a reader who comes from one what brought them.
NO_ONE_TOPIC = {'homepage', 'about', 'privacy', 'blog', 'guides', 'search', 'printables', 'readiness', '404',
                'family', 'shared-plan', 'aging-in-place', 'who-helps'}
SERVED_ELSEWHERE = ('api/',)  # the forms Worker answers /api/*


def pages():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith('_')]
        for f in files:
            if f.endswith('.html'):
                yield os.path.relpath(os.path.join(d, f), ROOT)


def part_missing(page, ref, ids):
    """The page and the part, when a link names a part of one of our pages that isn't on it."""
    url = urlsplit(ref)
    part = html.unescape(unquote(url.fragment))
    if not part:
        return None
    target = page
    if url.path:
        path = unquote(url.path)
        target = path.lstrip('/') if path.startswith('/') else os.path.normpath(os.path.join(os.path.dirname(page), path)).replace(os.sep, '/')
        if target in ('', '.') or path.endswith('/') or os.path.isdir(os.path.join(ROOT, target)):
            target = os.path.normpath(os.path.join(target, 'index.html')).replace(os.sep, '/')
    if target not in ids or part in ids[target] or (target, part) in PARTS_BY_SCRIPT:
        return None
    return target, part


def resolves(page, ref):
    path = unquote(urlsplit(ref).path)
    if not path:
        return True  # "#anchor" or "?query" on the same page
    target = path.lstrip('/') if path.startswith('/') else os.path.normpath(os.path.join(os.path.dirname(page), path))
    target = target.replace(os.sep, '/')
    if target in ('', '.') or target.startswith(SERVED_ELSEWHERE):
        return True
    if target.startswith('..'):
        return False
    full = os.path.join(ROOT, target)
    if os.path.isdir(full) or path.endswith('/'):
        return os.path.isfile(os.path.join(full, 'index.html'))
    return os.path.isfile(full) or os.path.isfile(full + '.html')


def search_answers_gone(ids):
    """Lines of tools/search-asked.json whose page or part is gone. The file holds what people type and the
    address the search should open for it."""
    with open(os.path.join(ROOT, 'tools', 'search-asked.json'), encoding='utf-8') as f:
        for line in json.load(f):
            url = urlsplit(line['page'])
            page = url.path.lstrip('/')
            page = page + 'index.html' if page == '' or page.endswith('/') else page
            if page not in ids or part_missing(page, line['page'], ids):
                yield f'tools/search-asked.json: {line["page"]} is gone, and it answers: {", ".join(line["typed"])}'


def head_lengths(text):
    """The title and the description a search result prints, each with the most characters it may have."""
    for what, pattern, most in (('title', TITLE, MAX_TITLE), ('description', DESCRIPTION, MAX_DESCRIPTION)):
        m = pattern.search(text)
        yield what, html.unescape(m.group(1)).strip() if m else '', most


def plan_topics():
    """The pages in the plan's own list (SRC_TOPIC in start/index.html), whose topic it doesn't ask for."""
    with open(os.path.join(ROOT, 'start', 'index.html'), encoding='utf-8') as f:
        listed = re.search(r'var SRC_TOPIC = \{(.*?)\};', f.read(), re.S).group(1)
    return set(re.findall(r"'([^']+)':", listed))


def topic_unknown(text, known):
    """Each src in a page's links to the plan that the plan can't tell the topic of."""
    asked = [parse_qs(html.unescape(q)) for q in PLAN_LINK.findall(text)]
    for src in sorted({a['src'][0] for a in asked if 'src' in a and 'topic' not in a}):
        first = src.split('/')[0]
        # A town's help page is about no one topic, as /who-helps/ is. A post is about its own.
        if not {src, first} & known and src not in NO_ONE_TOPIC and first != 'who-helps':
            yield src


def main():
    problems = []
    texts = {page: open(os.path.join(ROOT, page), encoding='utf-8').read() for page in sorted(pages())}
    ids = {page: {html.unescape(i) for i in ID.findall(text)} for page, text in texts.items()}
    unlinked, undrawn, new_posts = [], [], []
    known = plan_topics()
    for page, text in texts.items():
        for src in topic_unknown(text, known):
            said = f'{page}: the plan asks its readers for a topic, because "{src}" is not in SRC_TOPIC in start/index.html; add it there'
            # The post routine commits only its post, so a post's line may come with the next site build.
            (new_posts if src.startswith('blog/') else problems).append(said)
        unlinked += [f'{page}: phone number {n} is not a link' for n in phones.find(text)]
        for i, m in enumerate(LD.finditer(text), 1):
            try:
                json.loads(m.group(1))
            except json.JSONDecodeError as e:
                line = text.count('\n', 0, m.start(1)) + e.lineno
                problems.append(f'{page}:{line}: JSON-LD block {i} does not parse: {e.msg}')
        for what, said, most in head_lengths(text):
            if len(said) > most:
                problems.append(f'{page}: its {what} is {len(said)} characters and search results cut it at about {most}: "{said}"'
                                + (' (a post takes a shorter one as search_title in its front matter)' if what == 'title' and page.startswith('blog/') else ''))
        address = topics.address_of(page)
        if not topics.NOINDEX.search(text) and address not in share_pictures.NONE:
            picture = PICTURE.search(text)
            if not picture or not picture.group(1).startswith(SITE) or not os.path.isfile(os.path.join(ROOT, picture.group(1)[len(SITE):])):
                problems.append(f'{page}: names no picture that is in the repo (og:image); run python3 tools/build-sitemap.py')
        why = share_pictures.out_of_date(address, text)
        if why:
            undrawn.append(f'{page} {why}')
        questions = text.count('<details class="nl-faq-item" id=')
        if questions > MAX_LOOSE_QUESTIONS and 'nl-faq-group' not in text:
            problems.append(f'{page}: {questions} questions in one list; over {MAX_LOOSE_QUESTIONS} they go under topic '
                            'names (<details class="nl-row nl-faq-group">, as on paperwork.html)')
        for name, said, body in GROUP.findall(text):
            if body.count('<details class="nl-faq-item" id=') != int(said):
                problems.append(f'{page}: topic "{name}" says {said} questions and holds another number')
        if 'nl-faq-group' in text and questions != text.count('"@type": "Question"'):
            problems.append(f'{page}: {questions} questions on the page, another number in its JSON-LD')
        if CLOSED_PART.search(text) and 'id="nl-faq-open"' not in text:
            problems.append(f'{page}: a link to one of its closed questions or rows would leave it closed; '
                            'copy the nl-faq-open script from paying-for-it.html')
        problems += faq_words.problems(page, text)
        seen = set()
        for m in REF.finditer(text):
            ref = m.group(1).strip()
            if ref.startswith(SITE):
                ref = ref[len(SITE) - 1:]
            if EXTERNAL.match(ref) or ref in seen:
                continue
            seen.add(ref)
            if urlsplit(ref).path.rsplit('/', 1)[-1] == 'index.html':
                line = text.count('\n', 0, m.start()) + 1
                problems.append(f'{page}:{line}: link to "{ref}" gives the page a second address; end it at the folder ("./", "../", "../who-helps/#part")')
            if not resolves(page, ref):
                line = text.count('\n', 0, m.start()) + 1
                problems.append(f'{page}:{line}: internal reference "{ref}" resolves to no file')
                continue
            gone = part_missing(page, ref, ids)
            if gone:
                line = text.count('\n', 0, m.start()) + 1
                problems.append(f'{page}:{line}: link to "{ref}", and {gone[0]} has no part "{gone[1]}"')
    problems += topics.problems()
    ahead, many = page_dates.problems()
    problems += ahead
    problems += style_lint.problems(texts)
    for p in problems:
        print(p)
    for u in new_posts:
        print(f'warning: {u}')
    for u in unlinked:
        print(f'warning: {u}; run python3 tools/phones.py {u.split(":")[0]}, or its generator')
    for u in plain_check.over({str(p): t for p, t in texts.items()}):
        print(f'warning: {u}; python3 tools/plain-check.py {u.split(":")[0]} lists them')
    for u in search_answers_gone(ids):
        print(f'warning: {u}')
    for u in undrawn:
        print(f'warning: {u}; run python3 tools/build-share-pictures.py, then tools/build-sitemap.py')
    for address, n in page_links.thin().items():
        print(f'warning: {address} is linked in the text of {n} other live page(s); add lines to tools/page-links.json until {page_links.FEWEST} link it')
    for address in page_links.waiting():
        print(f'warning: {address} is not out yet and no line in tools/page-links.json links it; add one, so a live page links it on its first day')
    idle = style_lint.unused(texts)
    if idle:
        print(f'warning: {len(idle)} classes in the stylesheet that no page or script uses: {", ".join(idle[:8])}')
    for m in many:
        print(f'warning: {m}')
    print('sources read longest ago: ' + ', '.join(f'{p} {d}' for d, p in checked.oldest(10)))
    print(f'site-lint: {len(problems)} problem(s) across {len(texts)} page(s).')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
