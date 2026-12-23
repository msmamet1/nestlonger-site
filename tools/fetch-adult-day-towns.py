#!/usr/bin/env python3
"""Count the state's licensed adult day health programs by city and town.

    python3 tools/fetch-adult-day-towns.py

Run by hand at build time, not by CI (it needs openpyxl), and commit the CSV it
writes. Reads the same Department of Public Health list as
tools/fetch-state-care-lists.py and writes guides/_data/adult-day-towns.csv, one
row for each of the 351 cities and towns: programs, licensed places a day, and
the date of the state's list. A program counts for the town of its street
address. No program name or phone goes in the file.

Stops, writing nothing, if a town in the list is not one of the 351, if a
program is listed twice, or if the rows do not add up to the list.
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "guides" / "_data" / "adult-day-towns.csv"
PLACES = ROOT / "adu-permits" / "_data" / "places.json"  # the state's own 351 names
SPELLED = {"north attleboro": "north attleborough"}  # the list's spelling, then the 351's

_spec = importlib.util.spec_from_file_location("care_lists", ROOT / "tools" / "fetch-state-care-lists.py")
lists = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lists)


def main():
    towns = {p["name"].lower(): [p["name"], 0, 0] for p in json.loads(PLACES.read_text())["places"]}
    if len(towns) != 351:
        sys.exit(f"fetch-adult-day-towns: {len(towns)} cities and towns in places.json, expected 351")
    list_date, programs = lists.adult_day_programs()
    if len({p["id"] for p in programs}) != len(programs):
        sys.exit("fetch-adult-day-towns: a program is listed twice; check the state's list")
    for p in programs:
        key = SPELLED.get(p["town"].lower(), p["town"].lower())
        if key not in towns:
            sys.exit(f"fetch-adult-day-towns: {p['town']} is not one of the 351; add its spelling")
        towns[key][1] += 1
        towns[key][2] += p["capacity"]
    rows = sorted(towns.values())
    places = sum(r[2] for r in rows)
    if sum(r[1] for r in rows) != len(programs) or places != sum(p["capacity"] for p in programs):
        sys.exit("fetch-adult-day-towns: the rows do not add up to the list")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["city_or_town", "programs", "licensed_places_a_day", "state_list_date"])
        w.writerows([*r, list_date] for r in rows)
    none = sum(not r[1] for r in rows)
    print(f"{list_date}: {len(programs)} programs, {places} places, {351 - none} towns with one, {none} with none")


if __name__ == "__main__":
    main()
