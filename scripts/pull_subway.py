#!/usr/bin/env python3
"""Pull daily subway ridership by station complex from the MTA's open data.

Source: MTA Subway Hourly Ridership on data.ny.gov (observed tap-ins),
datasets t69i-h2me (2017-2019), wujg-7c2s (2020-2024), 5wq4-mkjj (2025 on).
Summarised server-side to one row per station per day. Safe to re-run.

Output: data/raw/subway/<YYYY-MM>.csv  (date, station_id, riders)
        data/raw/subway_stations.csv   (station_id, name, borough, lat, lon)
"""
import csv
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "subway"


def dataset(label):
    return "t69i-h2me" if label < "2020" else "wujg-7c2s" if label < "2025" else "5wq4-mkjj"


def soda(ds, params):
    url = (f"https://data.ny.gov/resource/{ds}.json?"
           + urllib.parse.urlencode(params, quote_via=urllib.parse.quote))
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=300) as resp:
                return json.load(resp)
        except Exception as exc:  # noqa: BLE001 - retry on any network error
            err = exc
            time.sleep(8 * (attempt + 1))
    raise RuntimeError(f"{ds}: {err}")


def months():
    y, m = 2017, 1
    while (y, m) <= (2026, 11):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        yield f"{y}-{m:02d}", f"{y}-{m:02d}-01T00:00:00", f"{ny}-{nm:02d}-01T00:00:00"
        y, m = ny, nm


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    stations = ROOT / "data" / "raw" / "subway_stations.csv"
    if not stations.exists():
        seen = {}
        for ds in ("t69i-h2me", "wujg-7c2s", "5wq4-mkjj"):
            for r in soda(ds, {
                "$select": "station_complex_id, max(station_complex) as name, "
                           "max(borough) as borough, avg(latitude) as lat, avg(longitude) as lon",
                "$where": "transit_mode='subway'",
                "$group": "station_complex_id", "$limit": 5000,
            }):
                seen[r["station_complex_id"]] = r
        with open(stations, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["station_id", "name", "borough", "lat", "lon"])
            for sid, r in sorted(seen.items()):
                w.writerow([sid, r.get("name"), r.get("borough"), r.get("lat"), r.get("lon")])
        print(f"stations: {len(seen)}", flush=True)
    for label, lo, hi in months():
        dest = OUT / f"{label}.csv"
        if dest.exists():
            continue
        rows = soda(dataset(label), {
            "$select": "date_trunc_ymd(transit_timestamp) as day, station_complex_id, "
                       "sum(ridership) as riders",
            "$where": f"transit_timestamp >= '{lo}' and transit_timestamp < '{hi}' "
                      "and transit_mode='subway'",
            "$group": "day, station_complex_id", "$limit": 50000,
        })
        tmp = dest.with_suffix(".tmp")
        with open(tmp, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "station_id", "riders"])
            for r in rows:
                w.writerow([r["day"][:10], r["station_complex_id"], round(float(r["riders"]))])
        tmp.rename(dest)
        print(f"subway {label}: {len(rows)} rows", flush=True)
    print("subway finished", flush=True)


if __name__ == "__main__":
    main()
