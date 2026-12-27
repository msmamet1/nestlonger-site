#!/usr/bin/env python3
"""How plainly each page is written: sentences over 35 words, and the longest closed answer.

    python3 tools/plain-check.py                 every page over its recorded count
    python3 tools/plain-check.py <page.html>...  the counts, and each long sentence or answer
    python3 tools/plain-check.py --write         record lower counts, and pages with no record

Words inside quotation marks and lines that name a source aren't counted.
tools/plain-counts.json holds each page's two counts. A page may go down, never up:
tools/site-lint.py prints a warning, not a failure, for a page over its record. A page with no
record is held to no long sentence and a 120-word answer.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COUNTS = ROOT / 'tools' / 'plain-counts.json'
SENTENCE_WORDS = 35
ANSWER_WORDS = 120
MAIN = re.compile(r'<main\b.*?</main>', re.S)
SOURCES = re.compile(r'<(section|div|details)\b[^>]*class="[^"]*nl-post-sources.*?</\1>', re.S)
LEFT_OUT = re.compile(r'<!--.*?-->|<(script|style|svg|table|nav|form|template)\b.*?</\1>', re.S)
BLOCK = re.compile(r'<(p|li|dd)\b([^>]*)>((?:(?!<(?:p|li|dd)\b).)*?)</\1>', re.S)  # the innermost one
ANSWER = re.compile(r'<(p|div|ol|ul) class="nl-faq-a[^"]*"[^>]*>(.*?)</\1>', re.S)
QUESTION = re.compile(r'<details class="nl-faq-item"[^>]*?(?:id="([^"]*)")?[^>]*>(.*?)(?:</details>|<div class="nl-rows">)', re.S)
SOURCE_LINE = re.compile(r'nl-faq-src|nl-post-meta|nl-post-note')
SPLIT = re.compile(r'(?<=[.?!])\s+(?=[A-Z“0-9])')


def words(markup):
    """The visible words of a piece of markup, quotations and note numbers left out."""
    text = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<sup\b.*?</sup>', '', markup, flags=re.S)))
    return re.sub(r'\s+', ' ', re.sub(r'“[^”]*?([.?!]?)”|"[^"]*?([.?!]?)"', r' \1\2 ', text)).strip()


def blocks(markup):
    return [words(m[3]) for m in BLOCK.finditer(markup) if not SOURCE_LINE.search(m[2])]


def read(page_text):
    """(long sentences, answers): the sentences over the limit, and {question id: words}."""
    main = MAIN.search(page_text)
    text = LEFT_OUT.sub(' ', SOURCES.sub(' ', main[0] if main else page_text))
    long = [s for b in blocks(text) for s in SPLIT.split(b) if len(s.split()) > SENTENCE_WORDS]
    answers = {}
    for m in QUESTION.finditer(text):
        parts = [b for a in ANSWER.finditer(m[2]) for b in (blocks(a[2]) or [words(a[2])])]
        answers[m[1] or words(m[2])[:60]] = sum(len(b.split()) for b in parts)
    return long, answers


def counts(page_text):
    long, answers = read(page_text)
    return [len(long), max(answers.values(), default=0)]


def recorded():
    return json.loads(COUNTS.read_text(encoding='utf-8')) if COUNTS.exists() else {}


def over(texts):
    """A line for each page of {page: text} that has more than its record."""
    record, lines = recorded(), []
    for page, text in sorted(texts.items()):
        long, answer = counts(text)
        was_long, was_answer = record.get(page, [0, ANSWER_WORDS])
        if long > was_long:
            lines.append(f'{page}: {long} sentences over {SENTENCE_WORDS} words, up from {was_long}')
        if answer > max(was_answer, ANSWER_WORDS):
            lines.append(f'{page}: longest answer {answer} words, up from {was_answer}')
    return lines


def site():
    skip = ('tools/', 'worker/', 'search/')
    found = (p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*.html') if '.git' not in p.parts)
    return {p: (ROOT / p).read_text(encoding='utf-8') for p in found if not p.startswith(skip)}


def main(args):
    if args == ['--write']:
        record, texts = recorded(), site()
        new = {}
        for page, text in sorted(texts.items()):
            now = counts(text)
            new[page] = [min(a, b) for a, b in zip(now, record.get(page, now))]
        COUNTS.write_text('{\n' + ',\n'.join(f'  {json.dumps(p)}: {json.dumps(c)}' for p, c in new.items()) + '\n}\n',
                          encoding='utf-8')
        print(f'plain-check: {len(new)} pages recorded, {sum(c[0] for c in new.values())} long sentences')
        return 0
    if args:
        for page in args:
            long, answers = read((ROOT / page).read_text(encoding='utf-8'))
            print(f'{page}: {len(long)} sentences over {SENTENCE_WORDS} words, '
                  f'{sum(n > ANSWER_WORDS for n in answers.values())} of {len(answers)} answers over {ANSWER_WORDS} words, '
                  f'longest {max(answers.values(), default=0)}')
            for s in long:
                print(f'  {len(s.split())} words: {s}')
            for name, n in answers.items():
                if n > ANSWER_WORDS:
                    print(f'  {n} words: {name}')
        return 0
    lines = over(site())
    print('\n'.join(lines + [f'plain-check: {len(lines)} page(s) over their record.']))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
