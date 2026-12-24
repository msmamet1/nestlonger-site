#!/usr/bin/env python3
"""Fill the counts and the two town tables on /guides/adult-day-programs-massachusetts/.

    python3 tools/fetch-adult-day-towns.py   # a new state list, by hand
    python3 tools/build-adult-day.py         # then this
    python3 tools/build-sitemap.py           # links the towns that have a page

Reads guides/_data/adult-day-towns.csv (one row for each of the 351 cities and
towns) and the adult_day part of who-helps/_data/*.json (the nearest program to
each town). Writes only between the page's nl-ad markers. Counts only: no
program's name or phone goes on the page.

Stops, writing nothing, if a marker is missing, the rows are not 351, or a town
in the JSON files disagrees with the CSV about how many programs it has.
"""
import csv
import datetime
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "guides" / "adult-day-programs-massachusetts" / "index.html"
OK = "<!-- claim-ok: counted from the state list, dated and linked on the page -->"


def fill(text, name, body):
    new, n = re.subn(rf"(<!-- nl-ad-{name} -->)[\s\S]*?(<!-- /nl-ad-{name} -->)", lambda m: m.group(1) + body + m.group(2), text)
    if not n:
        sys.exit(f"build-adult-day: no nl-ad-{name} marker in {PAGE}")
    return new


def table(heads, rows):
    head = "".join(f'<th scope="col">{h}</th>' for h in heads)
    return ("\n        <table>\n          <thead><tr>" + head + "</tr></thead>\n          <tbody>\n"
            + "".join(f"            <tr>{r}</tr>\n" for r in rows) + "          </tbody>\n        </table>\n        ")


def main():
    towns = list(csv.DictReader((ROOT / "guides/_data/adult-day-towns.csv").open(encoding="utf-8")))
    if len(towns) != 351:
        sys.exit(f"build-adult-day: {len(towns)} rows, expected 351")
    count = {t["city_or_town"]: int(t["programs"]) for t in towns}
    places = {t["city_or_town"]: int(t["licensed_places_a_day"]) for t in towns}
    have = sorted(t for t in count if count[t])
    listed = datetime.date.fromisoformat(towns[0]["state_list_date"])

    near = []
    for f in sorted((ROOT / "who-helps/_data").glob("*.json")):
        t = json.loads(f.read_text(encoding="utf-8"))
        programs = t["adult_day"]["programs"]
        local = sum(not p["miles"] for p in programs)
        if local != count[t["name"]] or t["adult_day"]["list_date"] != listed.isoformat():
            sys.exit(f"build-adult-day: {f.name} does not match the CSV; run tools/fetch-state-care-lists.py")
        first = min(programs, key=lambda p: p["miles"])
        where = (f"In town: {local}" if local else f'{html.escape(first["town"])}, {first["miles"]} miles')
        near.append((t["name"], where))
    near.sort()

    numbers = {
        "programs": f"{sum(count.values()):,}",
        "places": f"{sum(places.values()):,}",
        "have": str(len(have)),
        "none": str(351 - len(have)),
        "date": f"{listed:%B} {listed.day}, {listed.year}",
        "ours": str(len(near)),
    }
    text = PAGE.read_text(encoding="utf-8")
    for name, value in numbers.items():
        text = fill(text, name, value)
    text = fill(text, "near", table(["Town", "Nearest program"], [f'<td>{html.escape(t)}</td><td class="nl-ad-w">{w} {OK}</td>' for t, w in near]))
    text = fill(text, "all", table(["City or town", "Programs", "Licensed places a day"],
                                   [f'<td class="nl-ad-t">{html.escape(t)}</td><td>{count[t]}</td><td>{places[t]:,} {OK}</td>' for t in have]))
    PAGE.write_text(text, encoding="utf-8")
    print(f"adult day: {numbers['programs']} programs, {numbers['have']} towns with one, {len(near)} nearest")


if __name__ == "__main__":
    main()
