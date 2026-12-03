#!/usr/bin/env python3
"""Build the heat-map layer for one zip code: who lives in each small cell, and what is nearby.

    .venv/bin/python scripts/build_zip_layer.py            (defaults to the zip in demo_zip.py)

What it does, in plain terms:
- Lays a honeycomb of cells (about 170 m across) over the zip code.
- Puts people into cells using the 2020 Census block counts (the finest official head count).
- Describes the adults in each cell with the Census ACS 2020-2024 survey for their block group:
  age and sex, race/ethnicity, income vs the poverty line, education, health insurance, food stamps.
  Employment by age comes from the census tract (it is not published for block groups).
- Counts nearby places (fast food, gyms, supermarkets ...) if data/raw/places/<zip>.json exists.
- Writes zipmap/web/data/<zip>.json, which also carries the model's lookup table
  (data/model/strata.json from train_person_model.py). The web page mixes the two live.

The page, not this script, computes the estimates, so the "what if" sliders respond instantly.

Inputs are downloaded on first run into data/raw/geo and data/raw/acs (public, no account needed).
The ACS files are the Census "table-based summary files"; only this county's rows are kept.
"""
import json
import math
import os
import sys
import urllib.parse
import urllib.request
from datetime import date

import numpy as np

from demo_zip import DEFAULT, ZIPS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.join(ROOT, "data", "raw", "geo")
ACS = os.path.join(ROOT, "data", "raw", "acs")
WEB = os.path.join(ROOT, "zipmap", "web")
TIGER = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb"
ACS_URL = "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-{}.dat"
TABLES = ["b01001", "b03002", "c17002", "b15003", "b27010", "b22010", "b23001", "b25044", "c16002", "b28002"]

HEX_R = 100.0          # metres from a cell's centre to its corners
MIN_ADULTS = 15        # cells with fewer adults are left blank (too few people to say anything)
NEAR_M = 800           # "nearby" = within about a 10-minute walk
UA = {"User-Agent": "research-client"}


def get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def cached_json(path, url):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(get(url))
    with open(path) as f:
        return json.load(f)


def load_geo(zip_code):
    z = cached_json(os.path.join(GEO, f"zcta_{zip_code}.json"),
                    f"{TIGER}/PUMA_TAD_TAZ_UGA_ZCTA/MapServer/1/query?where=ZCTA5%3D%27{zip_code}%27"
                    "&outFields=*&outSR=4326&geometryPrecision=6&f=geojson")["features"][0]
    g = z["geometry"]
    polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    ring = max((p[0] for p in polys), key=len)
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    env = urllib.parse.quote(f"{min(xs) - 0.005},{min(ys) - 0.005},{max(xs) + 0.005},{max(ys) + 0.005}")
    q = f"geometry={env}&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects"
    blocks, off = [], 0
    while True:
        page = cached_json(os.path.join(GEO, f"blocks_{zip_code}_{off}.json"),
                           f"{TIGER}/Tracts_Blocks/MapServer/12/query?where=1%3D1&{q}&outFields=GEOID,POP100,CENTLAT,CENTLON"
                           f"&returnGeometry=false&resultOffset={off}&resultRecordCount=1000&orderByFields=GEOID&f=json")
        blocks += [f["attributes"] for f in page.get("features", [])]
        if not page.get("exceededTransferLimit"):
            break
        off += 1000
    return z, ring, blocks


def load_acs(county):
    """Each table becomes {GEO_ID: {column number: estimate}}."""
    keep = (f"1500000US{county}", f"1400000US{county}")
    out = {}
    for t in TABLES:
        path = os.path.join(ACS, county, t + ".txt")
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            print("downloading ACS table", t, "(large national file; only this county's rows are kept)")
            req = urllib.request.Request(ACS_URL.format(t), headers=UA)
            with urllib.request.urlopen(req, timeout=900) as r, open(path + ".part", "w") as f:
                for raw in r:                                   # read line by line so memory use stays small
                    ln = raw.decode("latin-1")
                    if ln.startswith("GEO_ID") or any(k in ln[:30] for k in keep):
                        f.write(ln)
            os.replace(path + ".part", path)
        with open(path) as f:
            head = f.readline().rstrip("\n").split("|")
            cols = [(i, int(h.split("_E")[1])) for i, h in enumerate(head) if "_E" in h]
            table = {}
            for ln in f:
                p = ln.rstrip("\n").split("|")
                table[p[0]] = {n: float(p[i]) if p[i] not in ("", "null") else 0.0 for i, n in cols}
        out[t] = table
    return out


def inside(x, y, ring):
    hit = False
    for i in range(len(ring) - 1):
        (x0, y0), (x1, y1) = ring[i][:2], ring[i + 1][:2]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def share(v):
    v = np.maximum(np.asarray(v, dtype=float), 0)
    return v / v.sum() if v.sum() > 0 else None


def block_group_mix(acs, bg, county_ref):
    """The adult population mix of one block group, in the same categories the model was trained on."""
    a, tract = acs["b01001"].get(bg), "1400000US" + bg[9:20]
    if not a or a[1] <= 0:
        return None
    bands = [[8, 9, 10, 11], [12, 13], [14, 15], [16, 17], [18, 19, 20, 21], [22, 23], [24, 25]]
    agesex = np.array([[sum(a[c] for c in b), sum(a[c + 24] for c in b)] for b in bands])   # [age band][male, female]
    adults = agesex.sum()
    if adults <= 0:
        return None
    r = acs["b03002"][bg]
    race = share([r[12], r[3], r[4], r[6], r[5] + r[7] + r[8] + r[9]])
    p = acs["c17002"][bg]
    pov = share([p[2] + p[3], p[4] + p[5] + p[6] + p[7], p[8]])
    e = acs["b15003"][bg]
    edu = share([sum(e[c] for c in range(2, 17)), e[17] + e[18], e[19] + e[20] + e[21], e[22] + e[23] + e[24] + e[25]])
    i = acs["b27010"][bg]
    unins_grp = [i[33] / i[18] if i[18] else None, i[50] / i[34] if i[34] else None, i[66] / i[51] if i[51] else None]
    unins_grp = [u if u is not None else county_ref["unins"][k] for k, u in enumerate(unins_grp)]
    # Model age bands vs the three ACS insurance age groups (19-34, 35-64, 65+). 30-39 and 60-69 straddle two.
    m3034, m3539 = a[12] + a[36], a[13] + a[37]
    m6064, m6569 = a[18] + a[19] + a[42] + a[43], a[20] + a[21] + a[44] + a[45]
    w30 = m3034 / (m3034 + m3539) if m3034 + m3539 else 0.5
    w60 = m6064 / (m6064 + m6569) if m6064 + m6569 else 0.5
    unins = [unins_grp[0], w30 * unins_grp[0] + (1 - w30) * unins_grp[1], unins_grp[1], unins_grp[1],
             w60 * unins_grp[1] + (1 - w60) * unins_grp[2], unins_grp[2], unins_grp[2]]
    s = acs["b22010"][bg]
    snap = s[2] / s[1] if s[1] else county_ref["snap"]
    emp, unemp = tract_work(acs["b23001"].get(tract)) or (county_ref["emp"], county_ref["unemp"])
    if any(v is None for v in (race, pov, edu)):
        return None
    # Barriers to getting tested (households): no car, nobody speaks English well, no internet at home.
    v, l, n = acs["b25044"].get(bg), acs["c16002"].get(bg), acs["b28002"].get(bg)
    barriers = {"nocar": (v[3] + v[10]) / v[1] if v and v[1] else None,
                "lep": (l[4] + l[7] + l[10] + l[13]) / l[1] if l and l[1] else None,
                "nonet": n[13] / n[1] if n and n[1] else None}
    return {"barriers": barriers, "adults_share": adults / a[1], "agesex": agesex / adults, "race": race, "pov": pov, "edu": edu,
            "unins": np.array(unins), "emp": np.array(emp), "unemp": unemp, "snap": snap}


def tract_work(t):
    """Share of adults working, by model age band, and the unemployment rate (ages 20-64) for a tract."""
    if not t or t[1] <= 0:
        return None
    # Under 65: groups of 7 columns [total, in labour force, armed forces, civilian, employed, unemployed, not in LF].
    young = {"20-21": 10, "22-24": 17, "25-29": 24, "30-34": 31, "35-44": 38, "45-54": 45, "55-59": 52, "60-61": 59, "62-64": 66}
    old = {"65-69": 73, "70-74": 78, "75+": 83}   # groups of 5 [total, in LF, employed, unemployed, not in LF]
    tot, wrk, lf, un = {}, {}, 0.0, 0.0
    for k, c in young.items():
        tot[k] = t[c] + t[c + 86]
        wrk[k] = t[c + 2] + t[c + 4] + t[c + 86 + 2] + t[c + 86 + 4]
        lf += t[c + 1] + t[c + 86 + 1]
        un += t[c + 5] + t[c + 86 + 5]
    for k, c in old.items():
        tot[k] = t[c] + t[c + 86]
        wrk[k] = t[c + 2] + t[c + 86 + 2]
    def rate(parts):   # parts: [(group, fraction of the group that falls in the band)]
        n = sum(tot[g] * f for g, f in parts)
        return sum(wrk[g] * f for g, f in parts) / n if n else None
    emp = [rate([("20-21", 1), ("22-24", 1), ("25-29", 1)]), rate([("30-34", 1), ("35-44", .5)]),
           rate([("35-44", .5), ("45-54", .5)]), rate([("45-54", .5), ("55-59", 1)]),
           rate([("60-61", 1), ("62-64", 1), ("65-69", 1)]), rate([("70-74", 1), ("75+", .4)]), rate([("75+", .6)])]
    if any(v is None for v in emp) or lf <= 0:
        return None
    return emp, un / lf


def main():
    zip_code = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    info = ZIPS[zip_code]
    z, ring, blocks = load_geo(zip_code)
    acs = load_acs(info["county"])
    with open(os.path.join(ROOT, "data", "model", "strata.json")) as f:
        strata = json.load(f)
    with open(os.path.join(ROOT, "data", "model", "metrics.json")) as f:
        metrics = json.load(f)

    # County-wide figures stand in where a block group has nobody in an age group.
    cw = tract_work({n: sum(t[n] for g, t in acs["b23001"].items() if g.startswith("1400000US")) for n in range(1, 174)})
    ci = {n: sum(t[n] for g, t in acs["b27010"].items() if g.startswith("1500000US")) for n in range(1, 67)}
    cs = {n: sum(t[n] for g, t in acs["b22010"].items() if g.startswith("1500000US")) for n in (1, 2)}
    county_ref = {"emp": cw[0], "unemp": cw[1], "unins": [ci[33] / ci[18], ci[50] / ci[34], ci[66] / ci[51]], "snap": cs[2] / cs[1]}

    lat0, lng0 = float(z["properties"]["CENTLAT"]), float(z["properties"]["CENTLON"])
    mx, my = 111320 * math.cos(math.radians(lat0)), 110540

    # People -> cells. Each census block's residents go to the cell its centre point falls in.
    cells, mixes = {}, {}
    for b in blocks:
        lat, lng, pop = float(b["CENTLAT"]), float(b["CENTLON"]), b["POP100"]
        if pop <= 0 or not inside(lng, lat, ring):
            continue
        bg = "1500000US" + b["GEOID"][:12]
        if bg not in mixes:
            mixes[bg] = block_group_mix(acs, bg, county_ref)
        m = mixes[bg]
        if m is None:
            continue
        x, y = (lng - lng0) * mx, (lat - lat0) * my
        r = round(y / (HEX_R * 1.5))
        q = round(x / (HEX_R * math.sqrt(3)) - r / 2)
        best = min(((qq, rr) for qq in (q - 1, q, q + 1) for rr in (r - 1, r, r + 1)),
                   key=lambda c: (HEX_R * math.sqrt(3) * (c[0] + c[1] / 2) - x) ** 2 + (HEX_R * 1.5 * c[1] - y) ** 2)
        c = cells.setdefault(best, {"pop": 0, "adults": 0.0, "parts": {}})
        c["pop"] += pop
        c["adults"] += pop * m["adults_share"]
        c["parts"][bg] = c["parts"].get(bg, 0) + pop * m["adults_share"]

    # Tracked neighbourhood features (context only; see pull_context.py).
    cpath, ctx = os.path.join(ROOT, "data", "raw", "context", f"{zip_code}.json"), None
    if os.path.exists(cpath):
        with open(cpath) as f:
            ctx = json.load(f)
    cxy = {}
    if ctx:
        for k, rows in (("health_center", ctx["health_centers"]), *((kk, [s for s in ctx["food_stores"] if s["kind"] == kk]) for kk in ("dollar", "convenience", "supermarket"))):
            cxy[k] = np.array([[(p["lng"] - lng0) * mx, (p["lat"] - lat0) * my] for p in rows]).reshape(-1, 2)

    places = []
    ppath = os.path.join(ROOT, "data", "raw", "places", f"{zip_code}.json")
    if os.path.exists(ppath):
        with open(ppath) as f:
            places = json.load(f)["places"]
    kinds = sorted({p["kind"] for p in places})
    pxy = {k: np.array([[(p["lng"] - lng0) * mx, (p["lat"] - lat0) * my] for p in places if p["kind"] == k]) for k in kinds}

    out_cells = []
    keys = ["agesex", "race", "pov", "edu", "unins", "emp"]
    for (q, r), c in sorted(cells.items()):
        if c["adults"] < MIN_ADULTS:
            continue
        w = {bg: a / c["adults"] for bg, a in c["parts"].items()}
        mix = {k: sum(mixes[bg][k] * wt for bg, wt in w.items()) for k in keys}
        x, y = HEX_R * math.sqrt(3) * (q + r / 2), HEX_R * 1.5 * r
        near = {}
        for k in kinds:
            d = np.hypot(pxy[k][:, 0] - x, pxy[k][:, 1] - y)
            near[k] = [int((d <= NEAR_M).sum()), int(round(d.min()))]
        out_cells.append({
            "lat": round(lat0 + y / my, 6), "lng": round(lng0 + x / mx, 6),
            "pop": int(c["pop"]), "adults": round(c["adults"], 1),
            "bg": max(w, key=w.get)[9:],
            "agesex": [round(float(v), 4) for v in mix["agesex"].ravel()],
            "race": [round(float(v), 4) for v in mix["race"]], "pov": [round(float(v), 4) for v in mix["pov"]],
            "edu": [round(float(v), 4) for v in mix["edu"]], "unins": [round(float(v), 4) for v in mix["unins"]],
            "emp": [round(float(v), 4) for v in mix["emp"]],
            "unemp": round(sum(mixes[bg]["unemp"] * wt for bg, wt in w.items()), 4),
            "snap": round(sum(mixes[bg]["snap"] * wt for bg, wt in w.items()), 4),
            "near": near,
        })
        # Tracked features for this cell: weighted by where its adults live.
        def wavg(get):
            vals = [(get(bg), wt) for bg, wt in w.items()]
            vals = [(v, wt) for v, wt in vals if v is not None]
            return round(sum(v * wt for v, wt in vals) / sum(wt for _, wt in vals), 4) if vals else None
        t = {k: wavg(lambda bg, k=k: mixes[bg]["barriers"][k]) for k in ("nocar", "lep", "nonet")}
        if ctx:
            for k in ("sleep", "lonely", "transport", "checkup", "uninsured", "obesity", "dx"):
                t[k] = wavg(lambda bg, k=k: ctx["places_by_tract"].get(bg[9:20], {}).get(k))
            t["pm25"] = wavg(lambda bg: ctx["pm25_by_tract"].get(bg[9:20]))
            for k, pts in cxy.items():
                d = np.hypot(pts[:, 0] - x, pts[:, 1] - y) if len(pts) else np.array([])
                t[k] = [int((d <= NEAR_M).sum()), int(round(d.min())) if len(d) else None]
        out_cells[-1]["track"] = t

    layer = {
        "zip": zip_code, "name": info["name"], "place": info["place"], "built": date.today().isoformat(),
        "hexRadiusM": HEX_R, "nearM": NEAR_M, "center": [lat0, lng0],
        "model": {"factors": strata["factors"], "diabetes": strata["diabetes"], "undiagnosed": strata["undiagnosed"],
                  "source": strata["source"], "metrics": metrics},
        "placeKinds": kinds, "places": places, "cells": out_cells,
        "context": ctx and {"fetched": ctx["fetched"], "sources": ctx["sources"], "clinicians": ctx["clinicians"],
                            "shortage_areas": ctx["shortage_areas"],
                            "health_centers": [h for h in ctx["health_centers"] if inside(h["lng"], h["lat"], ring)],
                            "food_stores": {k: sum(s["kind"] == k and s["zip"] == zip_code for s in ctx["food_stores"])
                                            for k in ("dollar", "convenience", "supermarket", "grocery", "other")}},
        "sources": {
            "people": "US Census Bureau, 2020 Census block population counts (observed)",
            "mix": "US Census Bureau, American Community Survey 2020-2024 5-year, block groups; employment by age from census tracts (survey estimates with margins of error)",
            "model": strata["source"],
        },
    }
    os.makedirs(os.path.join(WEB, "data"), exist_ok=True)
    with open(os.path.join(WEB, "data", f"{zip_code}.json"), "w") as f:
        json.dump(layer, f, separators=(",", ":"))

    # Tell the map this zip has a layer. Its outline is added only if the map doesn't already have one.
    zpath = os.path.join(WEB, "zips.json")
    with open(zpath) as f:
        zj = json.load(f)
    found = [ft for ft in zj["features"] if ft["properties"]["zip"] == zip_code]
    for ft in found:
        ft["properties"]["layer"] = True
    if not found:
        zj["features"].append({"type": "Feature", "properties": {"zip": zip_code, "name": info["name"], "city": info["city"],
                               "landKm2": round(z["properties"]["AREALAND"] / 1e6, 2), "layer": True},
                               "geometry": {"type": "Polygon", "coordinates": [[[round(p[0], 6), round(p[1], 6)] for p in ring]]}})
    with open(zpath, "w") as f:
        json.dump(zj, f, separators=(",", ":"))

    adults = sum(c["adults"] for c in out_cells)
    print(f"{zip_code}: {len(out_cells)} cells, {sum(c['pop'] for c in out_cells):,} residents, {adults:,.0f} adults 20+, "
          f"{len(mixes)} block groups, {len(places)} places")


if __name__ == "__main__":
    main()
