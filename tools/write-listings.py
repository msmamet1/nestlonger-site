#!/usr/bin/env python3
"""Write who-helps/_listings.json from the D1 `listings` rows that are verified.

    python3 tools/write-listings.py rows.json

rows.json is the result of this query on the nestlonger-leads D1 database, as a
JSON list of objects (the Cloudflare API's result[0].results):

    SELECT id, business, trade, towns, phone, site_url, license_no, record_type,
           record_status, record_read_at, confirmed_at
    FROM listings WHERE status = 'verified'

Only the fields a town page shows are written. The submitter's name and email,
and the person's name on the state record, never leave D1: a listing names the
business, not a person. The file is sorted by business name, so the page order
is alphabetical and nothing is ranked. tools/build-who-helps-towns.py reads it.
Standard library only.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "who-helps" / "_listings.json"
TRADES = {"contractor", "handyman", "other"}


def clean(s, n=200):
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    rows = json.loads(Path(sys.argv[1]).read_text())
    if isinstance(rows, dict):
        rows = rows.get("results", rows.get("result", []))
    towns_known = {p.stem for p in (ROOT / "who-helps" / "_data").glob("*.json")}
    out = []
    for r in rows:
        towns = [t for t in clean(r.get("towns"), 1000).split(",") if t in towns_known]
        site = clean(r.get("site_url"), 300)
        if site and not re.match(r"^https?://[^\s<>\"]+\.[^\s<>\"]+$", site, re.I):
            site = ""
        if not towns or clean(r.get("trade")) not in TRADES or not r.get("record_read_at"):
            continue
        out.append({
            "id": int(r["id"]),
            "business": clean(r.get("business")),
            "trade": clean(r.get("trade")),
            "towns": sorted(set(towns)),
            "phone": clean(r.get("phone"), 40),
            "site_url": site,
            "license_no": clean(r.get("license_no"), 40),
            "license_type": clean(r.get("record_type"), 120),
            "license_status": clean(r.get("record_status"), 60),
            "read": clean(r.get("record_read_at"))[:10],
        })
    out.sort(key=lambda x: (x["business"].lower(), x["id"]))
    OUT.write_text(json.dumps({"listings": out}, indent=2) + "\n")
    print(f"listings: {len(out)} verified written to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
