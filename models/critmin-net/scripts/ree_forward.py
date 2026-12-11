"""The rare-earths network projected to 2040 (ree.forward()) under a small scenario set. PRELIMINARY, and not yet a
projection to report: see forward()'s docstring (nothing calibrated; mines grow by a partial list of named projects,
brownfield room and greenfield mines on a rising cost curve; Dy and Tb substitute in magnets; magnet demand on
demand curves through IEA's quantities).

Scenarios (SCENARIOS): IEA's STEPS, APS and NZE magnet demand with China's mines held to the 2024 quota; STEPS with
no quota; STEPS with Myanmar's mines cut to half from 2026 and to none from 2028; STEPS_open, the earlier open build
(mines anywhere their ore type is, at one capex; no substitution; fixed demand), for comparison. Each writes
results/ree_forward/<name>.csv (long: scenario, kind, key, region, year, value) and a row of summary.csv. Each
solve takes about ten seconds; --jobs runs them in parallel. Needs a full Gurobi licence.

    PYTHONPATH=src PYTHONHASHSEED=0 python scripts/ree_forward.py --list
    PYTHONPATH=src PYTHONHASHSEED=0 python scripts/ree_forward.py --jobs 5
    PYTHONPATH=src PYTHONHASHSEED=0 python scripts/ree_forward.py --only STEPS mmr_cut
"""
import argparse
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from critmin_net import ree as R

OUT = Path(__file__).resolve().parents[1] / "results" / "ree_forward"
SCENARIOS = {
    "STEPS": dict(scenario="STEPS"),
    "APS": dict(scenario="APS"),
    "NZE": dict(scenario="NZE"),
    "STEPS_noquota": dict(scenario="STEPS", china_quota=False),
    "mmr_cut": dict(scenario="STEPS", mmr={2026: 0.5, 2028: 0.0}),
    "STEPS_open": dict(scenario="STEPS", projects=False, substitute=False, magnet_curves=False, carry=False),
}
PRICES = [('separate', 'NdPr'), ('separate', 'Dy'), ('separate', 'Tb'), ('magnet', 'ev'), ('magnet', 'wind'),
          ('magnet', 'other')]


def run(name):
    t = time.time()
    o = R.forward(**SCENARIOS[name])
    if "obj" not in o:
        return name, dict(name=name, status=o["status"])
    rows = [dict(kind="output", key=s, region=r, year=y, value=v) for (s, r, y), v in o["by_stage"].items()]
    rows += [dict(kind="mined", key=d, region=r, year=y, value=v) for (d, r, y), v in o["mined"].items()]
    rows += [dict(kind="made", key=g, region="world", year=y, value=v) for (g, y), v in o["made"].items()]
    rows += [dict(kind="recycled", key=g, region="world", year=y, value=v) for (g, y), v in o["recycled"].items()]
    rows += [dict(kind="unmet", key=g, region=r, year=y, value=v) for (g, r, y), v in o["unmet"].items()]
    rows += [dict(kind="price", key="/".join(g), region=r, year=y, value=v) for (g, r, y), v in o["price"].items()
             if g in PRICES]
    rows += [dict(kind="magnet_demand", key=g, region="world", year=y, value=v) for (g, y), v in o["magnets"].items()]
    rows += [dict(kind="alloy_route", key=k, region="world", year=y, value=v) for (k, y), v in o["alloy_routes"].items()]
    df = pd.DataFrame(rows)
    df.insert(0, "scenario", name)
    df.to_csv(OUT / f"{name}.csv", index=False)
    last = max(o["years"])
    mined = {r: sum(v for (d, rr, y), v in o["mined"].items() if rr == r and y == last) for r in R.REGIONS}
    row = dict(name=name, status=o["status"], seconds=round(time.time() - t, 1), obj=o["obj"],
               unmet_total=sum(o["unmet"].values()),
               first_year_met=min((y for y in o["years"]
                                   if not any(k[2] >= y for k in o["unmet"])), default=None),
               **{f"mined_{r}_{last}": v for r, v in mined.items()},
               **{f"{g}_price_US_{y}": o["price"].get((('separate', g), 'US', y))
                  for g in ('NdPr', 'Dy', 'Tb') for y in (2030, last)})
    return name, row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args()
    todo = a.only or list(SCENARIOS)
    if a.list:
        print("\n".join(f"{n}: {SCENARIOS[n]}" for n in todo))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    rows, t0 = [], time.time()
    if a.jobs > 1:
        with ProcessPoolExecutor(a.jobs) as pool:
            futs = [pool.submit(run, n) for n in todo]
            for f in as_completed(futs):
                name, row = f.result(); rows.append(row); print(name, row, flush=True)
    else:
        for n in todo:
            name, row = run(n); rows.append(row); print(name, row, flush=True)
    f = OUT / "summary.csv"
    pd.DataFrame(rows).to_csv(f, index=False)
    print(f"{len(rows)} runs in {time.time() - t0:.0f} s; {f}")


if __name__ == "__main__":
    main()
