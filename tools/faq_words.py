#!/usr/bin/env python3
"""The answer a search engine or an assistant reads is the one on the page: the text in a
page's FAQPage data has the words of the answer it stands for. tools/site-lint.py fails
on one that differs, and
on a question in the data that the page doesn't ask.

Left out of the comparison: footnote marks, a table's column headings, web addresses, the source at the end of an
answer (the data may name in full what the page gives as a footnote or a short line), and
the sentences in POINTERS, which only send the reader to another part of the page. In
the data those name the page's address, or are left out. "The range above" on the page
is "the range on this page" in the data.

Usage: python3 tools/faq_words.py [page ...]    lists every answer that differs
"""
import difflib
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S | re.I)
# A question may sit inside a topic, which is a <details> too, so each one is read from
# its own opening tag to the first close.
# A row of its own inside the answer, such as a form to fill in, isn't part of the answer's words.
QUESTION = re.compile(r'<details\b[^>]*>\s*<summary[^>]*>((?:(?!<details\b).)*?)</summary>((?:(?!<details\b).)*?)(?:</details>|<div class="nl-rows">)', re.S)
NOT_READ = re.compile(r'<!--.*?-->|<(sup|svg|script)\b.*?</\1>|<p class="nl-faq-src">.*?</p>|<thead>.*?</thead>|'
                      r'<span class="nl-post-note">[^<]*</span>|\[\d+\]', re.S)
BLOCK = re.compile(r'</?(?:p|li|ul|ol|t[dhr]|table|br|div|h\d)\b[^>]*>')
ADDRESS = re.compile(r'https?://\S+')
SOURCE = re.compile(r'\bSources?: .*$', re.S)
ON_THIS_PAGE = re.compile(r'\b(range|calculator|checker) (?:above|on this page)\b')
POINTERS = re.compile(r'(?:(?<=[.?!] )|^)(?:Use the check (?:above|on this page)|Enter a measurement in the checker|'
                      r'Enter the rise in the calculator|See the shower|See it drawn|Compare the kinds of seat)\b'
                      r'(?:[^.]|\.(?=\S))*(?:\.(?=\s|$)|$)')


def words(text):
    """The words of an answer or a question, from the page's HTML or from its data."""
    text = BLOCK.sub(' ', NOT_READ.sub('', text))
    text = html.unescape(re.sub(r'<[^>]+>', '', text)).replace('’', "'")
    text = re.sub(r'\s+', ' ', ADDRESS.sub(' ', text)).strip()
    text = POINTERS.sub(' ', SOURCE.sub('', text))
    text = ON_THIS_PAGE.sub(r'\1 on this page', text)
    found = (w.strip('.,') for w in re.findall(r'[a-z0-9$%.,]+', text.lower().replace("'", '')))
    return [w for w in found if w]


def answers(text):
    """Each question in the page's FAQPage data, with its answer."""
    for block in LD.findall(text):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue  # site-lint.py names it
        for part in data.get('@graph', [data]) if isinstance(data, dict) else data:
            if isinstance(part, dict) and part.get('@type') == 'FAQPage':
                for q in part.get('mainEntity', []):
                    yield q['name'], q['acceptedAnswer']['text']


def problems(page, text):
    """A line for each answer in the data whose words are not the page's."""
    if 'FAQPage' not in text:
        return []
    shown = {' '.join(words(q)): a for q, a in QUESTION.findall(text)}
    out = []
    for name, said in answers(text):
        answer = shown.get(' '.join(words(name)))
        if answer is None:
            out.append(f'{page}: its FAQPage data answers "{name}", which is no question on the page')
            continue
        data, seen = words(said), words(answer)
        for kind, i, j, k, l in difflib.SequenceMatcher(None, data, seen, autojunk=False).get_opcodes():
            if kind != 'equal':
                out.append(f'{page}: the answer to "{name}" is not the same in the page\'s FAQPage data. '
                           f'The page says "{" ".join(seen[max(0, k - 3):l + 3][:14])}", '
                           f'the data "{" ".join(data[max(0, i - 3):j + 3][:14])}"')
                break
    return out


def main(only):
    count = 0
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if not x.startswith(('.', '_')) and x not in ('tools', 'worker', 'node_modules')]
        for f in sorted(files):
            page = os.path.relpath(os.path.join(d, f), ROOT)
            if f.endswith('.html') and (not only or page in only):
                for line in problems(page, open(os.path.join(d, f), encoding='utf-8').read()):
                    print(line)
                    count += 1
    print(f'faq_words: {count} answer(s) differ.')
    return 1 if count else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
