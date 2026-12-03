#!/usr/bin/env python3
"""Download the tracked neighbourhood features for the demo zip from their official sources.

    .venv/bin/python scripts/pull_context.py            (defaults to the zip in demo_zip.py)

These features are shown next to the model's estimate. They are NOT inputs to the model: the blood-test
survey the model learns from has no locations, so it cannot learn what a neighbourhood feature does.

What is pulled, and from where:
- Short sleep, loneliness, lack of transport, routine checkups, uninsured, obesity by census tract:
  CDC PLACES. These are the CDC's own model-based ESTIMATES, not counts.
- Long-term air pollution (yearly average PM2.5) by census tract: CDC Environmental Public Health Tracking.
- Health center sites (federally funded, low-cost care) and primary-care shortage designations: HRSA.
- Food stores authorised for food stamps, with names and locations: USDA SNAP Retailer Locator.
- Diabetes specialists and primary-care doctors registered in the zip: the federal NPI Registry (CMS).
  The Medicare "Doctors and Clinicians" API blocks automated requests, so the registry stands in for it.

Writes data/raw/context/<zip>.json. Always re-downloads, so running it again refreshes the figures.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from demo_zip import DEFAULT, ZIPS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "research-client"}
PLACES = {"SLEEP": "sleep", "LONELINESS": "lonely", "LACKTRPT": "transport", "CHECKUP": "checkup", "ACCESS2": "uninsured", "OBESITY": "obesity",
          "DIABETES": "dx"}   # dx = the CDC's own estimate of diagnosed diabetes, used only as a cross-check
HRSA = "https://gisportal.hrsa.gov/server/rest/services"


def get_json(url, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return json.load(r)


def main():
    zip_code = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    cfg = ZIPS[zip_code]
    state, county = cfg["county"][:2], cfg["county"][2:]
    with open(os.path.join(ROOT, "data", "raw", "geo", f"zcta_{zip_code}.json")) as f:
        g = json.load(f)["features"][0]["geometry"]
    ring = max(([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]), key=lambda p: len(p[0]))[0]
    pad = 0.012
    box = f"{min(p[0] for p in ring) - pad},{min(p[1] for p in ring) - pad},{max(p[0] for p in ring) + pad},{max(p[1] for p in ring) + pad}"
    env = {"geometry": box, "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects", "outSR": 4326, "f": "json"}
    out = {"zip": zip_code, "fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sources": {}}

    # CDC PLACES, by census tract (model-based estimates).
    rows = get_json("https://data.cdc.gov/resource/cwsq-ngmh.json", {
        "$select": "locationid,measureid,data_value,year", "countyfips": cfg["county"],
        "$where": "measureid in (" + ",".join(f"'{m}'" for m in PLACES) + ")", "$limit": 50000})
    tracts = {}
    for r in rows:
        if r.get("data_value") is not None:
            tracts.setdefault(r["locationid"], {})[PLACES[r["measureid"]]] = float(r["data_value"]) / 100
    out["places_by_tract"] = tracts
    out["sources"]["places"] = f"CDC PLACES 2025 release, census tracts (model-based estimates; data years {', '.join(sorted({r['year'] for r in rows}))})"
    print("PLACES tracts:", len(tracts))

    # Long-term air pollution: average of the daily PM2.5 estimates over the latest year, by tract.
    year = max(r["year"] for r in get_json("https://data.cdc.gov/resource/vpk8-vfhm.json", {"$select": "year", "$group": "year"}))
    rows = get_json("https://data.cdc.gov/resource/vpk8-vfhm.json", {
        "$select": "ctfips,avg(ds_pm_pred) as pm", "$where": f"statefips='{state}' and countyfips='{county}' and year='{year}'",
        "$group": "ctfips", "$limit": 50000})
    out["pm25_by_tract"] = {r["ctfips"]: round(float(r["pm"]), 2) for r in rows}
    out["sources"]["pm25"] = f"CDC Environmental Public Health Tracking, modelled daily PM2.5 by census tract, {year} average"
    print("PM2.5 tracts:", len(rows), "year", year)

    # HRSA health center sites (points) and primary-care shortage designations that touch the zip.
    sites = get_json(f"{HRSA}/HealthCareFacilities/PrimaryHealthCareFacilities_FS/MapServer/0/query",
                     {**env, "where": "HCC_STATUS_DESC='Active'", "outFields": "SITE_NM,SITE_ADDRESS,SITE_CITY,HCC_TYP_DESC"})["features"]
    out["health_centers"] = [{"name": s["attributes"]["SITE_NM"], "address": f"{s['attributes']['SITE_ADDRESS']}, {s['attributes']['SITE_CITY']}",
                              "lat": round(s["geometry"]["y"], 6), "lng": round(s["geometry"]["x"], 6)} for s in sites if s.get("geometry")]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    zbox = {**env, "geometry": f"{min(xs)},{min(ys)},{max(xs)},{max(ys)}"}
    feats = []                                   # 9 = single sites, 10 and 11 = area outlines
    for sub in (9, 10, 11):
        feats += get_json(f"{HRSA}/Shortage/HealthProfessionalShortageAreas_FS/MapServer/{sub}/query",
                          {**zbox, "where": "1=1", "outFields": "*", "returnGeometry": "false"}).get("features", [])
    def pick(a, *names):
        return next((a[n] for n in names if a.get(n) not in (None, "")), "")
    out["shortage_areas"] = [{"name": pick(f["attributes"], "HPSA_NM", "HpsNm"), "type": pick(f["attributes"], "HPSA_TYP_DESC", "HpsTypDes"),
                              "status": pick(f["attributes"], "HPSA_STATUS_DESC", "HpsSttDes")} for f in feats]
    out["shortage_areas"] = [s for s in out["shortage_areas"] if not s["status"] or s["status"] == "Designated"]
    out["sources"]["hrsa"] = "HRSA Data Warehouse: active Health Center service delivery sites; primary-care Health Professional Shortage Areas"
    print("health centers:", len(out["health_centers"]), "| shortage designations:", len(out["shortage_areas"]))

    # USDA food-stamp retailers, with names so dollar stores can be told apart.
    stores = get_json("https://services1.arcgis.com/RLQu0rK7h4kbsBq5/arcgis/rest/services/snap_retailer_location_data/FeatureServer/0/query",
                      {**env, "where": "1=1", "outFields": "Store_Name,Store_Type,Zip_Code,Latitude,Longitude", "returnGeometry": "false", "resultRecordCount": 2000})["features"]
    def kind(a):
        name = a["Store_Name"].upper()
        if any(k in name for k in ("DOLLAR", "99 CENT", "99CENT", "FIVE BELOW")):
            return "dollar"
        return {"Convenience Store": "convenience", "Supermarket": "supermarket", "Super Store": "supermarket", "Grocery Store": "grocery"}.get(a["Store_Type"], "other")
    out["food_stores"] = [{"name": s["attributes"]["Store_Name"], "kind": kind(s["attributes"]), "zip": str(s["attributes"]["Zip_Code"])[:5],
                           "lat": s["attributes"]["Latitude"], "lng": s["attributes"]["Longitude"]} for s in stores if s["attributes"].get("Latitude")]
    out["sources"]["food_stores"] = "USDA SNAP Retailer Locator (stores authorised to accept food stamps); dollar stores identified by name"
    print("food stores:", len(out["food_stores"]), {k: sum(s["kind"] == k for s in out["food_stores"]) for k in ("dollar", "convenience", "supermarket", "grocery", "other")})

    # Doctors registered with a practice address in the zip (federal NPI Registry).
    counts = {"endocrinology": 0, "primary_care": 0}
    seen = set()
    for desc in ("Internal Medicine*", "Family Medicine*", "General Practice*"):
        skip = 0
        while True:
            j = get_json("https://npiregistry.cms.hhs.gov/api/", {"version": "2.1", "postal_code": zip_code, "taxonomy_description": desc,
                                                                   "enumeration_type": "NPI-1", "limit": 200, "skip": skip})
            res = j.get("results", [])
            for p in res:
                here = any(a["address_purpose"] == "LOCATION" and a["postal_code"][:5] == zip_code for a in p["addresses"])
                active = p["basic"].get("status") == "A"
                primary = next((t["desc"] for t in p["taxonomies"] if t["primary"]), "")
                if not here or not active or p["number"] in seen:
                    continue
                seen.add(p["number"])
                if "Endocrinology" in primary:
                    counts["endocrinology"] += 1
                elif primary in ("Internal Medicine", "Family Medicine", "General Practice"):
                    counts["primary_care"] += 1
            if len(res) < 200:
                break
            skip += 200
    out["clinicians"] = counts
    out["sources"]["clinicians"] = "CMS NPI Registry: active individual clinicians whose practice address is in the zip (primary care = family medicine, general internal medicine, general practice)"
    print("clinicians:", counts)

    path = os.path.join(ROOT, "data", "raw", "context", f"{zip_code}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(out, f)
    print("wrote", path)


if __name__ == "__main__":
    main()
