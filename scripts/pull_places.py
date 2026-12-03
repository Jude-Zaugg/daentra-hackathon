#!/usr/bin/env python3
"""Download nearby places (fast food, gyms, supermarkets ...) around a zip code from OpenStreetMap.

    .venv/bin/python scripts/pull_places.py            (defaults to the zip in demo_zip.py)

OpenStreetMap is free and public but maintained by volunteers, not a government agency, so some places
will be missing or out of date. The map shows these as context only. Safe to re-run; skips if the file exists.
Writes data/raw/places/<zip>.json.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from demo_zip import DEFAULT

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
KINDS = {  # our name -> OpenStreetMap tag filter
    "fast_food": '["amenity"="fast_food"]', "gym": '["leisure"="fitness_centre"]',
    "supermarket": '["shop"="supermarket"]', "convenience": '["shop"="convenience"]',
    "pharmacy": '["amenity"="pharmacy"]', "clinic": '["amenity"~"^(clinic|doctors|hospital)$"]',
}


def main():
    zip_code = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    out = os.path.join(ROOT, "data", "raw", "places", f"{zip_code}.json")
    if os.path.exists(out):
        print("already have", out)
        return
    gpath = os.path.join(ROOT, "data", "raw", "geo", f"zcta_{zip_code}.json")
    if not os.path.exists(gpath):                 # the zip outline, from the Census Bureau
        os.makedirs(os.path.dirname(gpath), exist_ok=True)
        url = ("https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/PUMA_TAD_TAZ_UGA_ZCTA/MapServer/1/query"
               f"?where=ZCTA5%3D%27{zip_code}%27&outFields=*&outSR=4326&geometryPrecision=6&f=geojson")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client"}), timeout=90) as r, open(gpath, "wb") as f:
            f.write(r.read())
    with open(gpath) as f:
        g = json.load(f)["features"][0]["geometry"]
    ring = max(([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]), key=lambda p: len(p[0]))[0]
    pad = 0.012   # about 1 km, so cells at the edge still see what is just outside the zip
    box = f"{min(p[1] for p in ring) - pad},{min(p[0] for p in ring) - pad},{max(p[1] for p in ring) + pad},{max(p[0] for p in ring) + pad}"
    # One request for everything; each server gets two tries because the public ones are often busy.
    query = "[out:json][timeout:90];(" + "".join(f"nwr{tag}({box});" for tag in KINDS.values()) + ");out center tags;"
    els = None
    for url in MIRRORS * 2:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": query}).encode(), headers={"User-Agent": "research-client"})
            with urllib.request.urlopen(req, timeout=120) as r:
                els = json.load(r)["elements"]
            break
        except Exception as e:
            print("failed on", url.split("/")[2], str(e)[:80])
            time.sleep(8)
    if els is None:
        raise SystemExit("no OpenStreetMap server answered; try again in a few minutes")
    places = []
    for e in els:
        t = e.get("tags", {})
        kind = ("fast_food" if t.get("amenity") == "fast_food" else "gym" if t.get("leisure") == "fitness_centre"
                else "supermarket" if t.get("shop") == "supermarket" else "convenience" if t.get("shop") == "convenience"
                else "pharmacy" if t.get("amenity") == "pharmacy" else "clinic")
        lat, lng = e.get("lat") or e.get("center", {}).get("lat"), e.get("lon") or e.get("center", {}).get("lon")
        if lat is not None:
            places.append({"kind": kind, "name": t.get("name", ""), "lat": round(lat, 6), "lng": round(lng, 6)})
    print({k: sum(p["kind"] == k for p in places) for k in KINDS})
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump({"source": "OpenStreetMap contributors (ODbL), via the Overpass API", "fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "places": places}, f)


if __name__ == "__main__":
    main()
