#!/usr/bin/env python3
"""Would other inputs predict diabetes better? A test on the CDC NHANES survey.

    .venv/bin/python scripts/explore_features.py

Adds candidate inputs to the current eight, one group at a time, and scores each version the same way as
train_person_model.py: 5-fold cross-validation, so every adult is scored by a model that never saw them.
It changes nothing in the map. It only prints a table, so the team can decide what is worth adding.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

import train_person_model as t

EXTRA_FILES = ["BMX", "HUQ"]      # body measures; where people go for health care


def extras(d):
    """Candidate inputs. Each is something a public source also describes for neighbourhoods (see the notes printed)."""
    more = None
    for label, (folder, pattern, _, _) in t.ROUNDS.items():
        part = None
        for name in EXTRA_FILES:
            f = t.fetch(folder, pattern.format(name))
            part = f if part is None else part.merge(f, on="SEQN", how="outer")
        more = part if more is None else pd.concat([more, part], ignore_index=True)
    d = d.merge(more, on="SEQN", how="left", suffixes=("", "_x"))
    x = pd.DataFrame(index=d.index)
    x["foreign_born"] = d.DMDBORN4.map({1: 0.0, 2: 1.0})
    x["married"] = d.DMDMARTZ.map({1: 1.0, 2: 0.0, 3: 0.0})
    x["household_size"] = d.DMDHHSIZ
    x["medicaid"] = np.where(d.HIQ032D == 4, 1.0, np.where(d.HIQ011.isin([1, 2]), 0.0, np.nan))
    x["obese"] = np.where(d.BMXBMI.isna(), np.nan, (d.BMXBMI >= 30).astype(float))
    x["bmi"] = d.BMXBMI
    x["usual_place_for_care"] = d.HUQ030.map({1: 1.0, 2: 0.0, 3: 1.0})
    return x


def auc(X, y, w):
    p = np.zeros(len(y))
    for train, test in StratifiedKFold(5, shuffle=True, random_state=7).split(X, y):
        p[test] = t.make_model().fit(X.iloc[train], y[train], sample_weight=w[train]).predict_proba(X.iloc[test])[:, 1]
    return roc_auc_score(y, p, sample_weight=w)


def main():
    d, x = t.load()
    d = d.reset_index(drop=True)
    base, w, e = t.design(x).reset_index(drop=True), d.w.values, extras(d)
    sets = [("Current eight inputs", []), ("+ born outside the US", ["foreign_born"]), ("+ married, household size", ["married", "household_size"]),
            ("+ on Medicaid", ["medicaid"]), ("+ usual place for care", ["usual_place_for_care"]), ("+ obese (yes/no)", ["obese"]),
            ("+ BMI (exact)", ["bmi"]), ("+ everything except exact BMI", ["foreign_born", "married", "household_size", "medicaid", "usual_place_for_care", "obese"])]
    print(f"{'inputs':36s} {'diabetes':>9s} {'undiagnosed':>12s}")
    for name, cols in sets:
        X = pd.concat([base, e[cols]], axis=1)
        print(f"{name:36s} {auc(X, d.diabetes.values, w):9.3f} {auc(X, d.undiagnosed.values, w):12.3f}")
    print("\nshare of adults with an answer:", e.notna().mean().round(2).to_dict())
    print("undiagnosed rate, weighted:", {c: {int(v): round(float(np.average(d.undiagnosed[e[c] == v], weights=w[e[c] == v])), 4) for v in [0, 1]}
                                         for c in ["foreign_born", "medicaid", "usual_place_for_care", "obese"]})


if __name__ == "__main__":
    main()
