#!/usr/bin/env python3
"""Pull daily ER visits by zip code and syndrome from NYC's EpiQuery tool.

Source: NYC Dept. of Health syndromic surveillance (observed counts, 2016 on).
The export only works one zip code and one syndrome at a time, so this loops
over the zip codes the source covers (data/raw/er_zips.txt, taken from the
yearly export). A zip code the source does not know makes the server try to
return everything and time out, so only listed zip codes are requested.
Safe to re-run: finished files are skipped.

Output: data/raw/er/<syndrome>_<zip>.csv with columns date,zip,syndrome,count
"""
import csv
import io
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "er"
BASE = ("https://a816-healthtableau.nyc.gov/t/HDI-EPIQUERY/views/"
        "HDISurveillanceModules_syndromic/IndicatorbyNeighborhood.csv")
# Only the syndromes whose zip-level counts match citywide totals (94-97%).
SYNDROMES = {
    "asthma": "Asthma",
    "ili": "Influenza-like illness (ILI)",
    "vomiting": "Vomiting",
}
WORKERS = 3  # keep load on the city's server light


def fetch(job):
    key, name, zip_code = job
    dest = OUT / f"{key}_{zip_code}.csv"
    if dest.exists():
        return "skip"
    query = urllib.parse.urlencode({
        "Aggregate by": "Day", "Ind1Name": name,
        "Zip": zip_code, "Dim2Value": "All age groups",
    }, quote_via=urllib.parse.quote)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{BASE}?{query}", timeout=90) as resp:
                text = resp.read().decode("utf-8-sig")
            rows = list(csv.reader(io.StringIO(text)))
            header = [h.strip() for h in rows[0]]
            i_date, i_count = header.index("Min. Yeardate"), header.index("Count")
            out = [(r[i_date], zip_code, key, r[i_count].replace(",", "") or "0")
                   for r in rows[1:] if len(r) == len(header)]
            tmp = dest.with_suffix(".tmp")
            with open(tmp, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["date", "zip", "syndrome", "count"])
                w.writerows(out)
            if not out:
                raise ValueError("no rows returned")
            tmp.rename(dest)
            return f"ok {len(out)}"
        except Exception as exc:  # noqa: BLE001 - retry on any network error
            err = exc
            time.sleep(10 * (attempt + 1))
    return f"FAILED {err}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    zips = [z for z in (ROOT / "data" / "raw" / "er_zips.txt").read_text().split()
            if z.isdigit() and z != "88888"]
    jobs = [(k, n, z) for z in zips for k, n in SYNDROMES.items()]
    done = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for job, result in zip(jobs, pool.map(fetch, jobs)):
            done += 1
            print(f"[{done}/{len(jobs)}] {job[0]} {job[2]}: {result}", flush=True)
    failed = [j for j in jobs if not (OUT / f"{j[0]}_{j[2]}.csv").exists()]
    print(f"finished; {len(failed)} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
