#!/usr/bin/env python3
"""Fetch the current "live signals" for the demo zip from official sources and save a snapshot.

    .venv/bin/python scripts/fetch_dynamic.py            (defaults to the zip in demo_zip.py)

In the real tool this runs every time the system starts. For the demo we run it once and the page
loads the saved snapshot (zipmap/web/data/dynamic-<zip>.json), so nothing waits on the internet.

Rules this script follows:
- Every number comes straight from the publisher's own file or API, with its date and a link.
- Nothing is filled in or guessed. If a source cannot be reached, its previous snapshot entry is kept
  and marked as not refreshed; if there is no previous entry, the signal is left out.

Three signals feed the model, because the model has a matching input (work, insurance, food stamps).
For those we compare the latest month with the same series' average over 2020-2024, the years the
Census survey behind the map covers. The others are shown as context only.
"""
import io
import json
import math
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import openpyxl

from demo_zip import DEFAULT, ZIPS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "raw", "dynamic")
ZIP = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
CFG = ZIPS[ZIP]
OUT = os.path.join(ROOT, "zipmap", "web", "data", f"dynamic-{ZIP}.json")   # one snapshot per zip
CITY, COUNTY = CFG["city"], CFG["county_name"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
UA = {"User-Agent": "research-client"}


def get(url, data=None, headers=None, timeout=90):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def bls(series, start, end):
    """Monthly values from the Bureau of Labor Statistics, oldest first: [(year, month, value)]."""
    body = json.dumps({"seriesid": [series], "startyear": str(start), "endyear": str(end)}).encode()
    j = json.loads(get("https://api.bls.gov/publicAPI/v1/timeseries/data/", body, {"Content-Type": "application/json"}))
    rows = [(int(d["year"]), int(d["period"][1:]), float(d["value"])) for d in j["Results"]["series"][0]["data"]
            if d["period"].startswith("M") and d["period"] != "M13" and d["value"] not in ("-", "")]
    return sorted(rows)


def ckan(resource, filters, sort, limit):
    q = urllib.parse.urlencode({"resource_id": resource, "filters": json.dumps(filters), "sort": sort, "limit": limit})
    return json.loads(get("https://data.chhs.ca.gov/api/3/action/datastore_search?" + q))["result"]["records"]


def unemployment():
    year = datetime.now().year
    rows = bls(CFG["laus_city"], year - 6, year)
    base = [v for y, m, v in rows if 2020 <= y <= 2024]
    y, m, v = rows[-1]
    avg = sum(base) / len(base)
    return {
        "id": "unemployment", "label": "Unemployment rate", "input": "unemp", "value": v, "baseline": round(avg, 2),
        "ratio": round(v / avg, 4), "display": f"{v:.1f}%", "period": f"{MONTHS[m - 1]} {y}",
        "geography": f"{CITY} city", "note": f"2020–24 average {avg:.1f}% ({len(base)} months)",
        "publisher": "US Bureau of Labor Statistics, LAUS", "url": "https://data.bls.gov/timeseries/" + CFG["laus_city"],
        "effect": "Moves the share of working-age adults who are working in every cell, in proportion. "
                  "Evidence: unemployment is associated with higher odds of prediabetes and type 2 diabetes "
                  "(Varanka-Ruuska et al., Int J Public Health 2018).",
    }


def medi_cal():
    recs = ckan("55391885-76d4-4fa1-9af8-74844386fc48", {"Zip Code": ZIP}, "Month of Eligibility desc", 60)
    totals = {str(r["Month of Eligibility"])[:7]: int(str(r["Total Eligibles"]).replace(",", ""))
              for r in recs if r["Sex"] == "Total" and r["Total Eligibles"]}
    latest = max(totals)
    y, m, n = int(latest[:4]), int(latest[5:7]), totals[latest]
    # Compare with the same month last year; if the state did not publish that month, use the closest earlier one.
    pk = max((k for k in totals if k <= f"{y - 1}-{m:02d}"), default=None)
    change = (f"{(n / totals[pk] - 1) * 100:+.1f}% since {MONTHS[int(pk[5:7]) - 1]} {pk[:4]} ({totals[pk]:,})" if pk else "no year-earlier figure")
    return {
        "id": "medi_cal", "label": "Health insurance (uninsured rate)", "input": "unins", "value": n, "baseline": None, "ratio": 1.0,
        "display": f"{n:,} on Medi-Cal", "period": f"{MONTHS[m - 1]} {y}", "geography": f"Zip {ZIP}",
        "note": f"{change}; preliminary", "publisher": "California DHCS, Medi-Cal certified eligibles",
        "url": "https://data.chhs.ca.gov/dataset/medi-cal-certified-eligibles-tables-by-zip-code-by-month-of-eligibility",
        "effect": "No agency publishes a monthly local uninsured rate, so the slider starts at the census level and Medi-Cal "
                  "enrollment is shown as the closest current signal. Move the slider to explore. Evidence: having insurance is "
                  "associated with lower odds of undiagnosed diabetes (Mahoney et al., Int J Environ Res Public Health 2020).",
    }


def calfresh():
    """People on CalFresh (food stamps) in the county, monthly, from the state's CF 296 caseload reports."""
    base = "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Research-and-Data/DSSDS/Tables/"
    files = [f"CF296FY{a}-{a + 1}.xlsx" for a in range(19, 25)] + ["CF296 July 2025 and Ongoing.xlsx"]
    os.makedirs(CACHE, exist_ok=True)
    series = {}
    for name in files:
        path = os.path.join(CACHE, name.replace(" ", "_"))
        if name.startswith("CF296 July") or not os.path.exists(path):      # past years never change; the current file does
            with open(path, "wb") as f:
                f.write(get(base + urllib.parse.quote(name)))
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb[next(n for n in wb.sheetnames if "data" in n.lower() and "dictionary" not in n.lower())]
        rows = list(ws.iter_rows(values_only=True))
        head = next(i for i, r in enumerate(rows) if r and r[0] == "Date")
        col = next(c for c in range(len(rows[head])) if any(
            rows[i][c] and "federal persons in item 6a cases" in str(rows[i][c]).lower() for i in range(head)))
        for r in rows[head + 1:]:
            if r and r[1] == COUNTY and isinstance(r[col], (int, float)) and hasattr(r[0], "year"):
                series[(r[0].year, r[0].month)] = float(r[col])
    basevals = [v for (y, m), v in series.items() if 2020 <= y <= 2024]
    (y, m), v = max(series.items())
    avg = sum(basevals) / len(basevals)
    return {
        "id": "calfresh", "label": "Food stamps (CalFresh)", "input": "snap", "value": v, "baseline": round(avg),
        "ratio": round(v / avg, 4), "display": f"{v:,.0f} people", "period": f"{MONTHS[m - 1]} {y}",
        "geography": f"{COUNTY} County", "note": f"2020–24 average {avg:,.0f} ({len(basevals)} months)",
        "publisher": "California Dept of Social Services, CF 296",
        "url": "https://www.cdss.ca.gov/inforesources/research-and-data/calfresh-data-tables/cf296",
        "effect": "Moves the share of households on food stamps in every cell, in proportion to the county change. "
                  "Evidence: food insecurity is associated with diabetes among low-income adults "
                  "(Seligman, Laraia and Kushel, J Nutr 2010).",
    }


def food_prices():
    year = datetime.now().year
    rows = bls(CFG["cpi_food"], year - 2, year)
    y, m, v = rows[-1]
    # Compare with the same month last year; if that month was never published, use the closest earlier one.
    py, pm, prior = max((r for r in rows if (r[0], r[1]) <= (y - 1, m)), default=(None, None, None))
    if prior is None:
        raise RuntimeError("no year-earlier food price figure")
    return {
        "id": "food_prices", "label": "Grocery prices", "input": None, "value": v, "display": f"{(v / prior - 1) * 100:+.1f}%",
        "note": f"food-at-home price index {v:.1f}, change since {MONTHS[pm - 1]} {py}",
        "period": f"{MONTHS[m - 1]} {y}", "geography": CFG["metro"],
        "publisher": "US Bureau of Labor Statistics, CPI", "url": "https://data.bls.gov/timeseries/" + CFG["cpi_food"],
        "evidence": "Higher prices for healthy food are associated with higher blood glucose in adults with type 2 diabetes (Anekwe and Rahkovsky, Am J Public Health 2014).",
    }


def air():
    """Latest hourly fine-particle (PM2.5) reading from the two nearest official monitors."""
    # Find the official PM2.5 monitors within 20 km of the zip, from AirNow's own site list.
    with open(os.path.join(ROOT, "data", "raw", "geo", f"zcta_{ZIP}.json")) as f:
        props = json.load(f)["features"][0]["properties"]
    lat0, lng0 = float(props["CENTLAT"]), float(props["CENTLON"])
    sites = {}
    for ln in get("https://files.airnowtech.org/airnow/today/monitoring_site_locations.dat", timeout=60).decode("latin-1").splitlines():
        p = ln.split("|")
        if len(p) > 9 and p[1] == "PM2.5" and p[4] == "Active":
            km = math.hypot((float(p[9]) - lng0) * 111.32 * math.cos(math.radians(lat0)), (float(p[8]) - lat0) * 110.54)
            if km <= 20:
                sites[p[0]] = f"{p[3]} ({km:.0f} km away)"
    if not sites:
        raise RuntimeError("no active PM2.5 monitor within 20 km")
    for back in range(2, 8):
        t = datetime.now(timezone.utc) - timedelta(hours=back)
        try:
            text = get(f"https://files.airnowtech.org/airnow/today/HourlyData_{t:%Y%m%d%H}.dat", timeout=30).decode("latin-1")
        except Exception:
            continue
        found = {}
        for ln in text.splitlines():
            p = ln.split("|")
            if len(p) > 7 and p[2] in sites and p[5] == "PM2.5":
                found[sites[p[2]]] = float(p[7])
        if found:
            parts = ", ".join(f"{k} {v:g}" for k, v in found.items())
            return {
                "id": "pm25", "label": "Air quality (fine particles)", "input": None, "value": found,
                "display": f"{sum(found.values()) / len(found):.0f} µg/m³", "period": f"{t:%b %-d, %H:00} UTC",
                "geography": f"monitors: {parts}", "note": "hourly PM2.5",
                "publisher": "US EPA AirNow", "url": "https://www.airnow.gov/?city=" + urllib.parse.quote(CITY) + "&state=CA",
                "evidence": "Long-term PM2.5 exposure is linked to new diabetes cases (Bowe et al., Lancet Planetary Health 2018). An hourly reading is context, not a risk input.",
            }
    raise RuntimeError("no recent AirNow hourly file had the nearby monitors")


def layoffs():
    raw = get("https://edd.ca.gov/siteassets/files/jobs_and_training/warn/warn_report1.xlsx")
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    ws = wb[next(n for n in wb.sheetnames if n.strip() == "Detailed WARN Report")]
    rows = list(ws.iter_rows(values_only=True))
    head = next(i for i, r in enumerate(rows) if r and any(str(c).strip().startswith("County") for c in r if c))
    names = [str(c).replace("\n", " ").strip() if c else "" for c in rows[head]]
    ci = next(i for i, n in enumerate(names) if n.startswith("County"))
    ei = next(i for i, n in enumerate(names) if "Employees" in n)
    di = next(i for i, n in enumerate(names) if n.startswith("Processed"))
    mine = [r for r in rows[head + 1:] if r and r[ci] and COUNTY in str(r[ci])]
    dates = [r[di] for r in rows[head + 1:] if r and hasattr(r[di], "year")]
    workers = sum(int(r[ei]) for r in mine if isinstance(r[ei], (int, float)))
    return {
        "id": "layoffs", "label": "Layoff notices", "input": None, "value": len(mine),
        "display": f"{len(mine)} notices, {workers:,} workers", "period": f"processed {min(dates):%b %-d} – {max(dates):%b %-d, %Y}",
        "geography": f"{COUNTY} County", "note": "WARN notices filed by employers",
        "publisher": "California EDD, WARN report", "url": "https://edd.ca.gov/en/jobs_and_training/layoff_services_warn",
        "evidence": "An early sign of job and insurance loss. Evidence specific to layoff notices and diabetes was not found, so this is context only.",
    }


def food_stores():
    q = urllib.parse.urlencode({"where": f"Zip_Code='{ZIP}'", "outFields": "Store_Type", "returnGeometry": "false", "f": "json"})
    j = json.loads(get("https://services1.arcgis.com/RLQu0rK7h4kbsBq5/arcgis/rest/services/snap_retailer_location_data/FeatureServer/0/query?" + q))
    kinds = {}
    for f in j["features"]:
        k = f["attributes"]["Store_Type"]
        kinds[k] = kinds.get(k, 0) + 1
    conv, sup = kinds.get("Convenience Store", 0), kinds.get("Supermarket", 0) + kinds.get("Super Store", 0)
    return {
        "id": "food_stores", "label": "Food store mix", "input": None, "value": kinds,
        "display": f"{conv} convenience, {sup} supermarkets", "period": f"as of {datetime.now():%b %-d, %Y}",
        "geography": f"Zip {ZIP}", "note": f"{sum(kinds.values())} stores authorised to take food stamps",
        "publisher": "USDA SNAP Retailer Locator", "url": "https://www.fns.usda.gov/snap/retailer-locator",
        "evidence": "The local food environment is associated with type 2 diabetes risk (India-Aldana et al., Environ Res 2022).",
    }


def main():
    old = {}
    if os.path.exists(OUT):
        with open(OUT) as f:
            old = {s["id"]: s for s in json.load(f)["signals"]}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    signals = []
    for fn in [unemployment, medi_cal, calfresh, food_prices, air, layoffs, food_stores]:
        try:
            s = fn()
            s["fetched"] = now
            print("ok  ", s["id"], "|", s["display"], "|", s["period"], "|", s.get("note", ""))
        except Exception as e:
            s = next((o for o in old.values() if o.get("fn") == fn.__name__), None)
            print("FAIL", fn.__name__, str(e)[:120], "(keeping previous)" if s else "(left out)")
            if not s:
                continue
            s["stale"] = True
        s["fn"] = fn.__name__
        signals.append(s)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"zip": ZIP, "fetched": now, "signals": signals}, f, indent=1, ensure_ascii=False)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
