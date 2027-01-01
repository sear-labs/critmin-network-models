"""Read results/battery_scenarios/ (scripts/battery_scenarios.py) and say what each axis does: for every headline
result, its range over the whole set and its mean at each value of each axis.
Writes results/battery_scenarios/headlines.csv, axis_effects.csv and variance_shares.csv (not committed).

variance_shares.csv attributes each result's spread over the full factorial to the axes: an axis's main effect is
the share of the result's total sum of squares explained by its means at each level (first-order, the eta-squared
of a balanced design); what the main effects leave is interactions between axes.

policy_cost_pct is a policy's cost against the same run without it, in percent of that run's resource cost: resources
used plus the value of demand given up, without tariffs, credits and the floors' penalties (battery_scenarios.costs()).
cost_vs_no_policy_pct is the older measure: resource cost alone, penalties in, against the mean no-policy run.

EXCLUDE: runs to leave out, as {axis: value} filters; none since 0.15.1, which fixed the two myopic artefacts the
first full run showed (share floors met by shrinking the market; plants built for a window's last year and
abandoned).

    PYTHONPATH=src python scripts/battery_scenarios_summary.py
    PYTHONPATH=src python scripts/battery_scenarios_summary.py --end 2050     # the set solved to 2050
"""
import argparse
from pathlib import Path

import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "results"
AXES = ["demand", "policy", "newmines", "foresight", "persistence", "costpath"]
# headline: (stage, key, regions summed, year)
HEADLINES = {
    "li_mined_allies_2040": (('mine', 'Li'), ('ALLY',), 2040),
    "li_mined_row_drc_2040": (('mine', 'Li'), ('ROW', 'SPC'), 2040),
    "li_mined_china_2040": (('mine', 'Li'), ('CHN',), 2040),
    "li_refined_china_2040": (('refine', 'Li'), ('CHN',), 2040),
    "ni_refined_china_2040": (('refine', 'Ni'), ('CHN',), 2040),
    "co_refined_china_2040": (('refine', 'Co'), ('CHN',), 2040),
    "anode_china_2040": (('anode', 'anode'), ('CHN',), 2040),
    "cells_china_2040": (('cell', 'cell'), ('CHN',), 2040),
    "cells_us_allies_2040": (('cell', 'cell'), ('US', 'ALLY'), 2040),
    "cells_china_2030": (('cell', 'cell'), ('CHN',), 2030),
}


EXCLUDE = []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", type=int, default=2040, help="battery_scenarios.py's --end")
    end = ap.parse_args().end
    OUT = RESULTS / ("battery_scenarios" if end == 2040 else f"battery_scenarios_{end}")
    S = pd.read_csv(OUT / "summary.csv")
    drop = pd.Series(False, index=S.index)
    for e in EXCLUDE:
        drop |= pd.concat([S[k] == v for k, v in e.items()], axis=1).all(axis=1)
    print(f"excluded {int(drop.sum())} runs: {EXCLUDE}")
    S = S[~drop].copy()
    P = pd.read_csv(OUT / "production.csv")
    for h, ((s, k), regions, y) in HEADLINES.items():
        q = P[(P.stage == s) & (P.key == k) & (P.year == y)]
        tot = q.groupby("name").output.sum()
        part = q[q.region.isin(regions)].groupby("name").output.sum()
        S[h] = S.name.map((part / tot).fillna(0.0) * 100)
    base = S.groupby("demand").resource_cost.transform(
        lambda c: c[(S.loc[c.index, "policy"] == "none")].mean())
    S["cost_vs_no_policy_pct"] = (S.resource_cost / base - 1) * 100
    net = S.resource_cost - S.floor_penalty - S.value_served        # resources used, less what the demand served is worth
    match = [a for a in AXES if a != "policy"]                     # against the same run without policy
    none = S[S.policy == "none"].set_index(match).index
    ref = {k: (n, c) for k, n, c in zip(none, net[S.policy == "none"], S.resource_cost[S.policy == "none"])}
    keys = list(S[match].itertuples(index=False, name=None))
    S["policy_cost_pct"] = [(n - ref[k][0]) / ref[k][1] * 100 for k, n in zip(keys, net)]
    S.to_csv(OUT / "headlines.csv", index=False)
    cols = list(HEADLINES) + ["recycled_2040", "yards_2040", "cost_vs_no_policy_pct", "policy_cost_pct"]
    rows = []
    for c in cols:
        rows.append(dict(result=c, axis="(all runs)", value="min", mean=S[c].min()))
        rows.append(dict(result=c, axis="(all runs)", value="max", mean=S[c].max()))
        for a in AXES:
            for v, g in S.groupby(a):
                rows.append(dict(result=c, axis=a, value=v, mean=g[c].mean()))
    A = pd.DataFrame(rows)
    A.to_csv(OUT / "axis_effects.csv", index=False)
    variance_shares(S, cols).to_csv(OUT / "variance_shares.csv")
    print(f"{len(S)} runs; failed: {int((S.status != 2).sum())}; unmet demand in any run: {S.unmet.max():.3g}")
    for c in cols:
        a = A[A.result == c]
        spread = {ax: a[a.axis == ax]["mean"].max() - a[a.axis == ax]["mean"].min() for ax in AXES}
        top = sorted(spread.items(), key=lambda kv: -kv[1])[:2]
        print(f"{c:24s} range {a[a.value == 'min']['mean'].iloc[0]:7.1f} to {a[a.value == 'max']['mean'].iloc[0]:7.1f};"
              f" moved most by " + ", ".join(f"{ax} ({d:.1f})" for ax, d in top))


def variance_shares(S, cols):
    """Per result: min, max, and the percent of its total sum of squares each axis's main effect explains, the rest
    under "interactions". The design is a balanced full factorial, so the main effects are orthogonal."""
    out = {}
    for c in cols:
        y = S[c]
        sst = float(((y - y.mean()) ** 2).sum())
        row = {"min": y.min(), "max": y.max()}
        for a in AXES:
            g = S.groupby(a)[c].agg(["mean", "size"])
            row[a] = float((g["size"] * (g["mean"] - y.mean()) ** 2).sum()) / sst * 100 if sst else 0.0
        row["interactions"] = 100.0 - sum(row[a] for a in AXES)
        out[c] = row
    return pd.DataFrame(out).T.rename_axis("result")


if __name__ == "__main__":
    main()
