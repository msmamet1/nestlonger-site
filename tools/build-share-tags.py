#!/usr/bin/env python3
"""Name each page's own picture in its head, so a link sent in a message arrives with it.

Writes og:image with its width, height and alt (the page's <h1>), twitter:card and twitter:image,
in place of any the page or its generator had. The picture is assets/share/<page>.jpg when it is
in the repo, drawn by tools/build-share-pictures.py, else nestlonger.jpg; tools/site-lint.py names
the public pages that still have that one. The forms and 404.html name none.

A second run changes no byte. Run by tools/build-sitemap.py after the page generators.
"""
import html
import re

import share_pictures as share

TAGS = re.compile(r'[ \t]*<meta (?:property="og:image(?::\w+)?"|name="twitter:(?:card|image)(?::\w+)?")[^>]*>\n?')
PLACE = re.compile(r'[ \t]*<meta name="twitter:title"|[ \t]*</head>')


def tags(page, raw):
    name = share.name_of(page)
    if not (share.own_picture(page, raw) and (share.FOLDER / f"{name}.jpg").exists()):
        name = share.PLAIN
    address = f"{share.SITE}assets/share/{name}.jpg"
    alt = html.escape(share.words_of(raw), quote=True)
    return (f'  <meta property="og:image" content="{address}" />\n'
            f'  <meta property="og:image:width" content="{share.SIZE[0]}" />\n'
            f'  <meta property="og:image:height" content="{share.SIZE[1]}" />\n'
            f'  <meta property="og:image:alt" content="{alt}" />\n'
            f'  <meta name="twitter:card" content="summary_large_image" />\n'
            f'  <meta name="twitter:image" content="{address}" />\n')


def main():
    changed = 0
    for page, path in share.pages():
        raw = path.read_text(encoding="utf-8")
        bare = TAGS.sub("", raw)
        place = PLACE.search(bare)
        new = bare[: place.start()] + tags(page, raw) + bare[place.start():]
        if new != raw:
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"build-share-tags: {changed} file(s) changed")


if __name__ == "__main__":
    main()
