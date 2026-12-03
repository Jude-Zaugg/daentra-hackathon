#!/usr/bin/env python3
"""Pull the non-health signals for NYC, already summarised by day and zip code.

Sources (all NYC Open Data, observed counts, no account needed):
  - 311 service requests: 76ig-c548 (2010-2019) and erm2-nwe9 (2020 on)
  - EMS (ambulance) dispatch incidents: 76xm-jjuj
  - Daily weather for Central Park from the Open-Meteo archive (reanalysis)

Each month is requested separately and saved to its own file, so the script
is safe to re-run: finished months are skipped.
"""
import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
START, END = date(2016, 1, 1), date(2026, 11, 30)

COMPLAINTS = [
    "HEAT/HOT WATER", "UNSANITARY CONDITION", "Rodent", "Sewer",
    "Dirty Condition", "Dirty Conditions", "Air Quality", "Indoor Air Quality",
    "Food Poisoning", "Food Establishment", "Water System", "WATER LEAK",
    "PAINT/PLASTER", "Mold", "Standing Water", "Smoking", "Drug Activity",
    "Homeless Person Assistance", "Noise - Residential",
]
CALL_TYPES = [
    "DRUG", "ASTHMB", "ASTHFC", "DIFFBR", "DIFFFC", "RESPIR", "RESPFC",
    "SICK", "SICKFC", "SICPED", "SICMIN", "ABDPN", "ABDPFC", "EDP", "EDPC",
    "ALTMEN", "UNC", "CARD", "ARREST", "ANAPH", "INJURY",
]


def months():
    y, m = START.year, START.month
    while (y, m) <= (END.year, END.month):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        yield f"{y}-{m:02d}", f"{y}-{m:02d}-01T00:00:00", f"{ny}-{nm:02d}-01T00:00:00"
        y, m = ny, nm


def soda(dataset, params):
    url = (f"https://data.cityofnewyork.us/resource/{dataset}.json?"
           + urllib.parse.urlencode(params, quote_via=urllib.parse.quote))
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=240) as resp:
                return json.load(resp)
        except Exception as exc:  # noqa: BLE001 - retry on any network error
            err = exc
            time.sleep(8 * (attempt + 1))
    raise RuntimeError(f"{dataset}: {err}")


def pull(name, dataset_for, date_col, zip_col, type_col, types):
    out_dir = RAW / name
    out_dir.mkdir(parents=True, exist_ok=True)
    in_list = ",".join("'" + t.replace("'", "''") + "'" for t in types)
    for label, lo, hi in months():
        dest = out_dir / f"{label}.csv"
        if dest.exists():
            continue
        rows, offset = [], 0
        while True:
            page = soda(dataset_for(label), {
                "$select": f"date_trunc_ymd({date_col}) as day, {zip_col} as zip, "
                           f"{type_col} as kind, count(*) as n",
                "$where": f"{date_col} >= '{lo}' and {date_col} < '{hi}' "
                          f"and {type_col} in ({in_list})",
                "$group": "day, zip, kind",
                "$order": "day, zip, kind",
                "$limit": 50000, "$offset": offset,
            })
            rows += page
            if len(page) < 50000:
                break
            offset += 50000
        tmp = dest.with_suffix(".tmp")
        with open(tmp, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "zip", "kind", "n"])
            for r in rows:
                w.writerow([r["day"][:10], r.get("zip", ""), r["kind"], r["n"]])
        tmp.rename(dest)
        print(f"{name} {label}: {len(rows)} rows", flush=True)


def weather():
    dest = RAW / "weather_nyc.csv"
    if dest.exists():
        return
    url = ("https://archive-api.open-meteo.com/v1/archive?latitude=40.7794&longitude=-73.9692"
           f"&start_date={START}&end_date={END}&timezone=America%2FNew_York"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,"
           "snowfall_sum,relative_humidity_2m_mean,wind_speed_10m_max")
    with urllib.request.urlopen(url, timeout=120) as resp:
        d = json.load(resp)["daily"]
    cols = list(d)
    with open(dest, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date"] + cols[1:])
        w.writerows(zip(*[d[c] for c in cols]))
    print(f"weather: {len(d['time'])} days", flush=True)


def main():
    which = sys.argv[1:] or ["weather", "ems", "311"]
    if "weather" in which:
        weather()
    if "ems" in which:
        pull("ems", lambda label: "76xm-jjuj", "incident_datetime", "zipcode",
             "final_call_type", CALL_TYPES)
    if "311" in which:
        pull("311", lambda label: "76ig-c548" if label < "2020" else "erm2-nwe9",
             "created_date", "incident_zip", "complaint_type", COMPLAINTS)
    print("signals finished", flush=True)


if __name__ == "__main__":
    main()
