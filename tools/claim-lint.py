#!/usr/bin/env python3
"""Flag unsourced claims in lines a commit adds to the public site.

CLAUDE.md, "No unsourced statistics": every numeric claim carries an inline link to
a named source, a bare scope quantifier is a statistic, and no page may say that an
insurer, plan or program covers anything. Those rules were self-policed by whoever
wrote the page. This check reads only the lines a diff adds (so existing pages do
not have to be re-audited to pass) and reports three kinds of finding:

  number      a percentage, dollar figure or "N in N" with no link nearby
  quantifier  most, many, often, usually, commonly, a lot of, the majority
  coverage    covers / covered / reimburses / pays for, next to a payer word

A number is sourced when an <a href, a markdown link or a statute citation sits on its
line, within three lines either side, or anywhere in the table or figure it belongs to
(whose caption usually carries the source), or when the same figure appears sourced
elsewhere in the file (an FAQ answer repeating the body). A coverage verb is fine on a line that carries its own
source link, in a question, or under a negation ("we never promise", "does not
cover"). Lines inside <script> and <style> blocks are skipped, and so are pages the
build generates from a source file this check reads instead (blog/*.html from
blog/_posts/*.md, the town and planner pages from towns/_data/*.json). A reviewed
exception is marked on the line with an HTML comment: <!-- claim-ok: why -->.

Usage:
  python3 tools/claim-lint.py BASE HEAD     lines added between two commits
  python3 tools/claim-lint.py --staged      lines added in the staged diff
  python3 tools/claim-lint.py --branch      lines this branch adds over origin/main
                                            (run before every push; same check as CI)
Exit 1 when anything is found, so CI shows red; 0 otherwise.
"""
import re
import subprocess
import sys

CONTENT = re.compile(r'(\.html$|^blog/_posts/.*\.md$|^llms\.txt$|^towns/_data/.*\.json$)')
GENERATED = re.compile(r'^(blog/[^/]+\.html|towns/.+\.html|adu-planner/.+\.html|adu-permits/.+\.html)$')
SKIP_TAG = re.compile(r'<(script|style)\b|^\s*[{}\[\]]|"@(context|type|id)"|<meta |<link |<svg|viewBox|\bd="')
LINK = re.compile(r'<a\s[^>]*href=|\]\(https?://|^sources:|^\s*-\s*(url|title):|cite=|"url"\s*:|":\s*"https?://'
                  r'|\b\d+\s+CMR\s+\d|\bc\.\s*\d+[A-Z]?,\s*s\.\s*\d|U\.S\.C\.|C\.F\.R\.|\b\d+\s+CFR\s+\d', re.I)
OK = re.compile(r'claim-ok:', re.I)

NUMBER = re.compile(r'(\d[\d,.]*\s?%|\$\s?\d[\d,.]*\s*(k|million|billion|thousand)?\b|\b\d+\s+(in|out of)\s+\d+\b|\b\d[\d,.]*\s+percent\b)', re.I)
QUANT = re.compile(r'\b(most|many|often|usually|commonly|a lot of|the majority|majority of)\b', re.I)
# First-party commitments and hedges CLAUDE.md says are always fine.
QUANT_FINE = re.compile(r'(how many|usually within one business day|we (usually|typically|often)|estimates vary|most recent|at most|most of all|for the most part of this page|nearly all of that research)', re.I)
COVER_VERB = re.compile(r'\b(covers?|covered|covering|reimburs\w*|pays? for|will pay|insurance[- ]friendly)\b', re.I)
PAYER = re.compile(r'\b(medicare|medicaid|masshealth|insurance|insurer|plan|plans|advantage|va\b|veterans|policy|benefit|program)\b', re.I)
COVER_FINE = re.compile(r"(doesn'?t|does not|do not|won'?t|will not|never|not)\s+(cover|pay)|whether .{0,40}cover|check (whether|if)|ask .{0,30}(cover|pay)|what .{0,20}covers|what insurance is actually covering", re.I)

TAG = re.compile(r'<[^>]+>')


def git(*args):
    return subprocess.run(['git', *args], check=True, capture_output=True, text=True).stdout


def added_lines(diff_args, new_rev):
    files = [f for f in git('diff', '--name-only', '--diff-filter=AM', *diff_args).splitlines()
             if CONTENT.search(f) and not GENERATED.search(f)]
    out = []
    for f in files:
        new_text = git('show', f'{new_rev}:{f}') if new_rev else open(f, encoding='utf-8').read()
        new_lines = new_text.split('\n')
        diff = git('diff', '-U0', *diff_args, '--', f)
        lineno = 0
        for line in diff.splitlines():
            m = re.match(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@', line)
            if m:
                lineno = int(m.group(1))
                continue
            if line.startswith('+') and not line.startswith('+++'):
                out.append((f, lineno, line[1:], new_lines, blocks_for(f, new_lines)))
                lineno += 1
    return out


def blocks_for(f, lines, _cache={}):
    """Per line: 'skip' inside script/style, or the (start, end) of its table/figure."""
    key = (f, len(lines))
    if key in _cache:
        return _cache[key]
    info = [None] * len(lines)
    if True:
        stack = []
        for i, l in enumerate(lines):
            for m in re.finditer(r'<(/?)(script|style|table|figure)\b', l, re.I):
                closing, tag = m.group(1), m.group(2).lower()
                if not closing:
                    stack.append((tag, i))
                elif stack:
                    t, start = stack.pop()
                    for j in range(start, i + 1):
                        if t in ('script', 'style'):
                            info[j] = 'skip'
                        elif info[j] is None:
                            info[j] = (start, i)
            if stack and stack[-1][0] in ('script', 'style'):
                info[i] = 'skip'
    if not f.endswith('.html'):
        i = 0
        while i < len(lines):
            if info[i] is None and lines[i].lstrip().startswith('|'):
                j = i
                while j + 1 < len(lines) and lines[j + 1].lstrip().startswith('|'):
                    j += 1
                for k in range(i, j + 1):
                    info[k] = (i, j)
                i = j + 1
            else:
                i += 1
    _cache[key] = info
    return info


def near_link(lines, i, blocks):
    lo, hi = max(0, i - 4), min(len(lines), i + 4)
    if any(LINK.search(l) for l in lines[lo:hi]):
        return True
    b = blocks[i]
    if isinstance(b, tuple):
        start, end = b
        return any(LINK.search(l) for l in lines[max(0, start - 4):min(len(lines), end + 5)])
    return False


def sourced_elsewhere(token, lines, blocks, skip):
    """A figure repeated from the body (an FAQ answer, a summary) is sourced where the body sources it."""
    token = token.strip()
    for i, l in enumerate(lines):
        if i != skip and token in l and near_link(lines, i, blocks):
            return True
    return False


NEGATION = re.compile(r"\b(never|not|no|cannot|excludes?|isn't|aren't|doesn't|don't|won't)\b", re.I)


def check(f, n, raw, lines, blocks):
    if OK.search(raw) or SKIP_TAG.search(raw) or blocks[n - 1] == 'skip':
        return []
    text = TAG.sub(' ', raw)
    found = []
    m = NUMBER.search(text)
    if m and not near_link(lines, n - 1, blocks) and not sourced_elsewhere(m.group(0), lines, blocks, n - 1):
        found.append(('number', NUMBER.search(text).group(0).strip()))
    q = QUANT.search(text)
    if q and not QUANT_FINE.search(text):
        found.append(('quantifier', q.group(0)))
    if (COVER_VERB.search(text) and PAYER.search(text) and not COVER_FINE.search(text)
            and not LINK.search(raw) and not NEGATION.search(text) and not text.rstrip(' "\'').endswith('?')):
        found.append(('coverage', COVER_VERB.search(text).group(0)))
    return found


def main(argv):
    if argv[:1] == ['--staged']:
        rows = added_lines(['--cached'], None)
    elif argv[:1] == ['--branch']:
        base = git('merge-base', 'origin/main', 'HEAD').strip()
        rows = added_lines([base, 'HEAD'], 'HEAD')
    elif len(argv) == 2:
        base = argv[0]
        if subprocess.run(['git', 'cat-file', '-e', f'{base}^{{commit}}'], capture_output=True).returncode:
            # BASE was rewritten away (a force-push or rebase), so diff from where the
            # branch left main instead of crashing on an unknown commit.
            base = git('merge-base', 'origin/main', argv[1]).strip()
            print(f'claim-lint: {argv[0][:12]} is not in this clone; checking from merge-base {base[:12]}.')
        rows = added_lines([base, argv[1]], argv[1])
    else:
        print(__doc__)
        return 2
    problems = 0
    for f, n, raw, lines, blocks in rows:
        for kind, what in check(f, n, raw, lines, blocks):
            problems += 1
            snippet = re.sub(r'\s+', ' ', TAG.sub(' ', raw)).strip()[:140]
            print(f'{f}:{n}: {kind} "{what}" - {snippet}')
    print(f'claim-lint: {problems} finding(s) in {len(rows)} added line(s).')
    if problems:
        print('Fix each line (source link, real figure, or rewrite), or mark a reviewed exception with <!-- claim-ok: why -->.')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
