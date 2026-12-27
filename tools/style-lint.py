#!/usr/bin/env python3
"""Does a change stay inside the design system? Part of tools/site-lint.py, which stops on what this finds.

In assets/styles.css: a typed text size, color, corner, shadow or space with no comment that says why;
the nearest token is named. In pages and generators: a typed color or text size, a <style> rule the
stylesheet or another page already has, or a page's own block over 1,000 bytes. On pages: a skipped heading level or a
second title. Drawings (svg), printed sheets (pt, in) and data are left alone.

What was there when the check began is held in tools/style-counts.json, a count for each file, which
may only go down.

    python3 tools/style-lint.py            what is over; exit 1
    python3 tools/style-lint.py <file>     every finding in one file, held or not
    python3 tools/style-lint.py --write    lower the counts to what is there now (never raises one)
"""
import collections
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS = 'assets/styles.css'
COUNTS = os.path.join(ROOT, 'tools', 'style-counts.json')
OWN_BLOCK = 1000
SKIP = ('tools/', 'worker/', 'node_modules/', '_')
COMMENT = re.compile(r'/\*.*?\*/', re.S)
HEX = re.compile(r'#(?:[0-9a-f]{6}|[0-9a-f]{3})\b', re.I)
PX = re.compile(r'(?<![\w.-])(\d*\.?\d+)(px|rem)\b')
SPACE = re.compile(r'^(?:margin|padding)(?:-\w+)*$|^(?:row-|column-)?gap$')
PAPER = re.compile(r'\d(?:pt|in)\b')


def read(f):
    return open(os.path.join(ROOT, f), encoding='utf-8').read()


def rules(css, media='', at=0):
    """Every rule: (@media line, selector, [(property, value, has a comment, place)], place)."""
    i = 0
    clean = COMMENT.sub(lambda m: re.sub(r'[^\n]', ' ', m.group(0)), css)
    while True:
        j = clean.find('{', i)
        if j < 0:
            return
        sel, depth, k = ' '.join(clean[i:j].split()), 1, j + 1
        while depth and k < len(clean):
            depth += {'{': 1, '}': -1}.get(clean[k], 0)
            k += 1
        body = css[j + 1:k - 1]
        if sel.startswith(('@media', '@supports')):
            yield from rules(body, sel, at + j + 1)
        elif not sel.startswith('@'):
            found, p = [], 0
            for part in re.split(r';(?![^(]*\))', clean[j + 1:k - 1]):
                name, _, value = part.partition(':')
                # The comment may stand inside the value or straight after its semicolon.
                near = css[j + 1 + p:css.find('\n', j + 1 + p + len(part)) if '\n' in css[j + 1 + p + len(part):] else len(css)]
                if value:
                    found.append((name.strip().lower(), ' '.join(value.split()), '/*' in near, at + j + 1 + p + len(part) - len(part.lstrip())))
                p += len(part) + 1
            yield media, sel, found, at + i
        i = k


def tokens(css):
    root = COMMENT.sub('', re.search(r':root\s*\{(.*?)\n\}', css, re.S).group(1))
    return dict(re.findall(r'(--nl-[\w-]+):\s*([^;]+);', root))


def px(n, unit):
    return float(n) * (16 if unit == 'rem' else 1)


def nearest(value, tok, start):
    """The token of one family whose size is closest; a size that grows with the screen counts by its range."""
    best = None
    for name, said in tok.items():
        if name.startswith(start):
            sizes = [px(*m) for m in PX.findall(said)]
            if sizes:
                low, high = (sizes[0], sizes[-1]) if said.startswith('clamp') else (sizes[0], sizes[0])
                away = max(low - value, value - high, 0)
                if best is None or (away, high - low) < best[0]:
                    best = ((away, high - low), name)
    return best[1] if best else None


def color_token(value, tok):
    full = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)] if len(h) == 7 else [int(c * 2, 16) for c in h[1:]]
    a = full(value)
    near = [(sum((x - y) ** 2 for x, y in zip(a, full(v.strip()))), n) for n, v in tok.items() if re.fullmatch(r'#[0-9a-fA-F]{6}', v.strip())]
    return min(near)[1]


def typed(name, value, tok):
    """What is typed by hand in one declaration, with the token to use, or None."""
    if PAPER.search(value) or name.startswith('--') or 'url(' in value:
        return None
    if name in ('font-size', 'font'):
        m = PX.search(value)
        return m and f'text size {m.group(0)}: use {nearest(px(*m.groups()), tok, "--nl-type-")}'
    if name == 'border-radius' or re.fullmatch(r'border-\w+-\w+-radius', name):
        m = next((m for m in PX.finditer(value) if float(m.group(1))), None)
        return m and f'corner {m.group(0)}: use {nearest(px(*m.groups()), tok, "--nl-radius-")}'
    if name == 'box-shadow' and value.split()[0] not in ('none', 'inset') and not value.startswith(('var(', '0 0 0 ')):  # 0 0 0: a ring around a box in focus
        return 'a shadow: use --nl-shadow-lift'
    if SPACE.match(name):
        m = next((m for m in PX.finditer(value) if px(*m.groups()) > 2), None)
        return m and f'space {m.group(0)}: use {nearest(px(*m.groups()), tok, "--nl-space-")}'
    m = HEX.search(value)
    return m and f'color {m.group(0)}: use {color_token(m.group(0), tok)}'


def on_paper(media, sel):
    return 'print' in media or re.search(r'print|paper|sheet', sel)


def key(media, sel, found):
    return media, sel, tuple(sorted((n, v) for n, v, _, _ in found))


def page_part(text):
    """The page without its data, scripts, drawings and comments, each blanked so places stay true."""
    return re.sub(r'<!--.*?-->|<script\b.*?</script>|<svg\b.*?</svg>', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text, flags=re.S)


def in_styles(css, tok):
    for media, sel, found, _ in rules(css):
        if sel.startswith(':root') or on_paper(media, sel):
            continue
        for name, value, said_why, at in found:
            what = None if said_why else typed(name, value, tok)
            if what:
                yield css.count('\n', 0, at) + 1, f'"{sel[:60]}" types a {what} (or a comment that says why)'


def in_page(text, tok, held):
    text = page_part(text)
    size = 0
    for block in re.finditer(r'<style[^>]*>(.*?)</style>', text, re.S):
        size += len(COMMENT.sub('', block.group(1)).encode())
        again = 0
        for media, sel, found, at in rules(block.group(1)):
            line = text.count('\n', 0, block.start(1) + at) + 1
            if key(media, sel, found) in held:
                again += 1
                yield line, f'its <style> repeats "{sel[:60]}", which the stylesheet has: take it out'
            if on_paper(media, sel):
                continue
            for name, value, said_why, where in found:
                what = None if said_why else typed(name, value, tok)
                if what and what.startswith(('text', 'color')):
                    yield text.count('\n', 0, block.start(1) + where) + 1, f'its <style> types a {what}'
    if size > OWN_BLOCK:
        yield 1, f'its own <style> is {size:,} bytes, over {OWN_BLOCK:,}: move what other pages share to {CSS}'
    for m in re.finditer(r'<(?!meta|link)\w[^>]*?\sstyle="([^"]*)"', text):
        for part in m.group(1).split(';'):
            name, _, value = part.partition(':')
            what = value and typed(name.strip(), value.strip(), tok)
            if what and what.startswith(('text', 'color')):
                yield text.count('\n', 0, m.start()) + 1, f'a style="" types a {what}'
    before, titles = 0, 0
    for m in re.finditer(r'<h([1-6])\b[^>]*>', text):
        level, line = int(m.group(1)), text.count('\n', 0, m.start()) + 1
        titles += level == 1
        if level == 1 and titles == 2:
            yield line, 'a second <h1>: a page has one title'
        if before and level > before + 1:
            yield line, f'<h{level}> comes after <h{before}>: a heading level is skipped'
        before = level


def generators():
    return sorted(f'tools/{os.path.basename(f)}' for f in glob.glob(os.path.join(ROOT, 'tools', 'build-*.py')) + glob.glob(os.path.join(ROOT, 'tools', '*.tmpl.html')))


def findings(texts):
    """{file: [(line, what)]} for the stylesheet, the pages given and the scripts that write pages."""
    css = read(CSS)
    tok = tokens(css)
    held = {key(m, s, f) for m, s, f, _ in rules(css)}
    out = {CSS: list(in_styles(css, tok))}
    # A rule that stands in two pages' own blocks belongs in the stylesheet.
    own = {}
    for page, text in texts.items():
        for block in re.finditer(r'<style[^>]*>(.*?)</style>', page_part(text), re.S):
            for m, sel, found, _ in rules(block.group(1)):
                own.setdefault(key(m, sel, found), {})[page] = sel
    twice = {}
    for where in own.values():
        for page, sel in where.items() if len(where) > 1 else ():
            other = next(p for p in where if p != page)
            twice.setdefault(page, []).append((1, f'its <style> has "{sel[:60]}", and so does {other}: move it to {CSS}'))
    for page, text in texts.items():
        out[page] = list(in_page(text, tok, held)) + twice.get(page, [])
    for f in generators():
        text = read(f)
        # Doubled braces are how a Python template writes one; headings are judged on the page it makes.
        out[f] = [(n, w) for n, w in in_page(text.replace('{{', '{').replace('}}', '}'), tok, held) if '<h' not in w]
    return {f: v for f, v in out.items() if v}


def unused(texts):
    """Classes in the stylesheet that no page, script or the forms Worker names."""
    have = set(re.findall(r'\.(nl-[\w-]+)', COMMENT.sub('', read(CSS))))
    said = set()
    others = [f for pattern in ('tools/*.py', 'tools/*.html', 'worker/*.js', 'assets/*.js') for f in glob.glob(os.path.join(ROOT, pattern))]
    for text in [*texts.values(), *(open(f, encoding='utf-8').read() for f in others)]:
        said |= set(re.findall(r'nl-[\w-]+', re.sub(r'<style.*?</style>', '', text, flags=re.S)))
    # A script may build a name from its first part: 'nl-tile--' + topic.
    stems = {s for s in said if s.endswith('-')}
    return sorted(c for c in have - said if not any(c.startswith(s) for s in stems))


def counts():
    try:
        return json.load(open(COUNTS, encoding='utf-8'))
    except OSError:
        return {}


def problems(texts):
    """Lines for site-lint.py: each file that has more than it is held to."""
    old = counts()
    for f, found in sorted(findings(texts).items()):
        if len(found) > old.get(f, 0):
            was = f' ({len(found)} in all, {old[f]} were there before)' if old.get(f) else ''
            for line, what in found[:5]:
                yield f'{f}:{line}: {what}{was}'
            if len(found) > 5:
                yield f'{f}: and {len(found) - 5} more; python3 tools/style-lint.py {f} lists them'


def pages():
    for f in sorted(glob.glob(os.path.join(ROOT, '**', '*.html'), recursive=True)):
        r = os.path.relpath(f, ROOT).replace(os.sep, '/')
        if not r.startswith(SKIP) and '/_' not in r:
            yield r


def main(args):
    texts = {p: read(p) for p in pages()}
    if '--write' in args:
        old, now = counts(), {f: len(v) for f, v in findings(texts).items()}
        new = {f: min(n, old[f]) if f in old else n for f, n in now.items() if f in old or not old}
        with open(COUNTS, 'w', encoding='utf-8') as f:
            json.dump(new, f, indent=1, sort_keys=True)
            f.write('\n')
        print(f'{sum(new.values())} held in {len(new)} files')
        return 0
    if args:
        found = findings({a: t for a, t in texts.items() if a in args})
        for f in args:
            for line, what in found.get(f, []):
                print(f'{f}:{line}: {what}')
        return 0
    over = list(problems(texts))
    print('\n'.join(over + [f'style-lint: {len(over)} line(s) over; {len(unused(texts))} classes no page uses.']))
    return 1 if over else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
