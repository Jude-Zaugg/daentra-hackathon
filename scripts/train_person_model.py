#!/usr/bin/env python3
"""Train the "person" model on the CDC NHANES survey and test it against simple baselines.

    .venv/bin/python scripts/train_person_model.py

What it does, in plain terms:
- NHANES interviews people AND draws their blood. So for every adult we know two things:
  "has a doctor told you that you have diabetes?" and what their blood sugar marker (HbA1c) says.
  Someone with HbA1c of 6.5 or more who answers "no" has diabetes without knowing it: undiagnosed.
- We train two small XGBoost models on those people:
    1. chance of having diabetes at all (diagnosed, or HbA1c >= 6.5)
    2. chance of having undiagnosed diabetes
- The inputs are only things the Census also publishes for neighbourhoods (age, sex, race/ethnicity,
  income relative to the poverty line, education, health insurance, employment, food stamps),
  so the model can later be applied to a neighbourhood's population mix.
- Testing: 5-fold cross-validation. Every person is scored by a model that never saw them.
  We compare with two baselines: "everyone gets the national rate" and "age and sex only".

Outputs (data/model/):
  strata.json   the model's answer for every combination of inputs (what the map uses)
  metrics.json  the honest test results
Needs the NHANES files in data/raw/nhanes (downloaded on first run).
"""
import itertools
import json
import os
import urllib.request

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "nhanes")
OUT = os.path.join(ROOT, "data", "model")
BASE = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public"
ROUNDS = {  # round -> (folder, file-name pattern, exam weight column, years covered)
    "2017-Mar 2020": ("2017", "P_{}", "WTMECPRP", 3.2),
    "Aug 2021-Aug 2023": ("2021", "{}_L", "WTPH2YR", 2.0),
}
FILES = ["DEMO", "GHB", "DIQ", "HIQ", "OCQ", "FSQ"]

# The categories every input is cut into. The same cuts are used for the Census data.
AGE_EDGES = [20, 30, 40, 50, 60, 70, 80, 200]
AGE_LABELS = ["20-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"]
SEX_LABELS = ["Male", "Female"]
RACE_LABELS = ["Hispanic", "White", "Black", "Asian", "Other or multiple"]
POV_LABELS = ["Below poverty line", "1-2x poverty line", "Over 2x poverty line"]
EDU_LABELS = ["No high school diploma", "High school diploma", "Some college", "Bachelor's or more"]
FACTORS = [("age", AGE_LABELS), ("sex", SEX_LABELS), ("race", RACE_LABELS), ("pov", POV_LABELS),
           ("edu", EDU_LABELS), ("ins", ["Uninsured", "Insured"]), ("emp", ["Not working", "Working"]),
           ("snap", ["No food stamps", "Food stamps"])]


def fetch(folder, name):
    os.makedirs(RAW, exist_ok=True)
    path = os.path.join(RAW, name + ".xpt")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        url = f"{BASE}/{folder}/DataFiles/{name}.xpt"
        req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
        with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
            f.write(r.read())
    return pd.read_sas(path)


def load():
    parts = []
    for label, (folder, pattern, wcol, years) in ROUNDS.items():
        d = None
        for name in FILES:
            t = fetch(folder, pattern.format(name))
            d = t if d is None else d.merge(t, on="SEQN", how="left", suffixes=("", "_dup"))
        d["round"] = label
        d["w"] = d[wcol]
        d = d[(d.RIDAGEYR >= 20) & d.LBXGH.notna() & d.DIQ010.isin([1, 2, 3]) & (d.w > 0)].copy()
        d["w"] = d.w / d.w.sum() * years          # each round counts in proportion to the time it covers
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    d["w"] = d.w / d.w.mean()                     # average weight of 1, so the model's settings mean what they say

    d["diagnosed"] = (d.DIQ010 == 1).astype(int)
    d["undiagnosed"] = ((d.DIQ010 != 1) & (d.LBXGH >= 6.5)).astype(int)
    d["diabetes"] = ((d.diagnosed == 1) | (d.undiagnosed == 1)).astype(int)

    x = pd.DataFrame(index=d.index)
    x["age"] = pd.cut(d.RIDAGEYR, AGE_EDGES, right=False, labels=False)
    x["sex"] = d.RIAGENDR - 1
    x["race"] = d.RIDRETH3.map({1: 0, 2: 0, 3: 1, 4: 2, 6: 3, 7: 4})
    x["pov"] = pd.cut(d.INDFMPIR, [-1, 1, 2, 99], right=False, labels=False)        # blank if not reported
    x["edu"] = d.DMDEDUC2.map({1: 0, 2: 0, 3: 1, 4: 2, 5: 3})                        # blank if not reported
    x["ins"] = d.HIQ011.map({1: 1, 2: 0})
    x["emp"] = d.OCD150.map({1: 1, 2: 1, 3: 0, 4: 0})
    # Food stamps in the last 12 months. The question is only asked of households that ever got them.
    x["snap"] = np.where(d.FSQ012 == 1, 1.0, np.where((d.FSQ165 == 2) | (d.FSQ012 == 2), 0.0, np.nan))
    return d, x.astype(float)


def design(x):
    """Race has no order, so it becomes one yes/no column per group. Everything else is ordered."""
    m = x.drop(columns="race").copy()
    for i, name in enumerate(RACE_LABELS):
        m["race_" + name] = (x.race == i).astype(float)
    return m


def make_model():
    # Small and cautious on purpose: only 437 undiagnosed people in the data.
    return xgb.XGBClassifier(n_estimators=250, max_depth=3, learning_rate=0.04, subsample=0.8,
                             colsample_bytree=0.8, min_child_weight=20, reg_lambda=5.0,
                             tree_method="hist", n_jobs=2, random_state=7)


def score(y, p, w):
    return {"auc": round(float(roc_auc_score(y, p, sample_weight=w)), 3),
            "log_loss": round(float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6), sample_weight=w)), 4),
            "brier": round(float(brier_score_loss(y, p, sample_weight=w)), 4)}


def cross_validate(X, y, w):
    """Every person gets a prediction from a model trained without them."""
    p_model, p_rate, p_age = np.zeros(len(y)), np.zeros(len(y)), np.zeros(len(y))
    age_sex = pd.get_dummies(X.age.astype(int), prefix="a").astype(float).assign(sex=X.sex.values)
    for train, test in StratifiedKFold(5, shuffle=True, random_state=7).split(X, y):
        m = make_model().fit(X.iloc[train], y[train], sample_weight=w[train])
        p_model[test] = m.predict_proba(X.iloc[test])[:, 1]
        p_rate[test] = np.average(y[train], weights=w[train])
        lr = LogisticRegression(max_iter=500).fit(age_sex.iloc[train], y[train], sample_weight=w[train])
        p_age[test] = lr.predict_proba(age_sex.iloc[test])[:, 1]
    return {"model": score(y, p_model, w), "baseline_age_sex": score(y, p_age, w),
            "baseline_national_rate": {k: v for k, v in score(y, p_rate, w).items() if k != "auc"}}, p_model


def main():
    os.makedirs(OUT, exist_ok=True)
    d, x = load()
    X, w = design(x), d.w.values
    print(f"{len(d):,} adults with a blood test; {d.diagnosed.sum():,} diagnosed, {d.undiagnosed.sum():,} undiagnosed")

    metrics = {"n_adults": int(len(d)), "n_diagnosed": int(d.diagnosed.sum()), "n_undiagnosed": int(d.undiagnosed.sum()),
               "weighted_rate": {k: round(float(np.average(d[k], weights=w)), 4) for k in ["diabetes", "diagnosed", "undiagnosed"]},
               "test": "5-fold cross-validation: each person is scored by a model trained without them",
               "targets": {}}
    models = {}
    for target in ["diabetes", "undiagnosed"]:
        y = d[target].values
        res, p = cross_validate(X, y, w)
        # Calibration check: within ten groups from lowest to highest predicted risk, predicted vs seen.
        order = pd.qcut(pd.Series(p).rank(method="first"), 10, labels=False).values
        res["calibration_deciles"] = [
            {"predicted": round(float(np.average(p[order == k], weights=w[order == k])), 4),
             "observed": round(float(np.average(y[order == k], weights=w[order == k])), 4)} for k in range(10)]
        metrics["targets"][target] = res
        print(target, json.dumps({k: res[k] for k in ["model", "baseline_age_sex", "baseline_national_rate"]}))
        models[target] = make_model().fit(X, y, sample_weight=w)
        gain = models[target].get_booster().get_score(importance_type="total_gain")
        total = sum(gain.values())
        group = {}
        for k, v in gain.items():
            g = "race" if k.startswith("race_") else k
            group[g] = group.get(g, 0) + v / total
        res["importance_share_of_gain"] = {k: round(v, 3) for k, v in sorted(group.items(), key=lambda kv: -kv[1])}

    # The model's answer for every combination of inputs. The map mixes these by who lives where.
    combos = np.array(list(itertools.product(*[range(len(labels)) for _, labels in FACTORS])), dtype=float)
    grid = design(pd.DataFrame(combos, columns=[name for name, _ in FACTORS]))[X.columns]
    p_dm = models["diabetes"].predict_proba(grid)[:, 1]
    p_un = np.minimum(models["undiagnosed"].predict_proba(grid)[:, 1], p_dm)   # can't be undiagnosed without having it
    strata = {"factors": [{"key": k, "labels": labels} for k, labels in FACTORS],
              "order": "row-major over factors in the order listed (last factor changes fastest)",
              "diabetes": [round(float(v), 5) for v in p_dm], "undiagnosed": [round(float(v), 5) for v in p_un],
              "source": "XGBoost trained on CDC NHANES 2017-Mar 2020 and Aug 2021-Aug 2023 (adults 20+, HbA1c blood test)"}
    with open(os.path.join(OUT, "strata.json"), "w") as f:
        json.dump(strata, f, separators=(",", ":"))
    with open(os.path.join(OUT, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
