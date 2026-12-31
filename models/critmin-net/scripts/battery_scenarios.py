"""The battery horizon's scenario set: every combination of the axes below (the knobs the sensitivity sweep and the
2025 backcast showed move results), each run exported for cem-impacts and summarised.

Axes (AXES): demand path x policy x new-mine costs x foresight x persistence of 2024's patterns x cost path: 288 runs.
Persistence is what is done with the calibration's offsets (costs the sourced data leave unexplained in 2023-2024):
"nooffsets" fits none (horizon.calibrate(fit=False)); "fade2030" and "kept" fit them, then fade or keep them.
Each run's export goes to results/battery_scenarios/export/<name>/ (critmin_net.export); summary.csv has one row per
run; production.csv the regional output of the main stages. Resumable: a run whose export exists is skipped (pass
--redo to rerun). Needs a full Gurobi licence. Each perfect-foresight run takes seconds, a myopic one about half a
minute; the whole set about three hours one at a time, about 20 minutes with --jobs 8 (to 2050, ten hours, or 45 minutes with --jobs 14).

--end 2050 solves ten years past the last one reported, so that 2040 is not the year the model stops in: in the last
year, retired packs left in a yard cost one year's fee and nothing after, so recycling falls there whatever the end
year is. Demand, costs and floors stay at 2040's after 2040. Results go to results/battery_scenarios_2050/; output,
trade, stocks, prices and costs are reported to 2040 (horizon.costs_to(): a plant's capital for its years to 2040).

    PYTHONPATH=src python scripts/battery_scenarios.py --list          # the runs, nothing solved
    PYTHONPATH=src python scripts/battery_scenarios.py --jobs 4        # all, four at a time
    PYTHONPATH=src python scripts/battery_scenarios.py --only demand=STEPS policy=current
"""
import argparse
import itertools
import json
import pickle
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from critmin_net import export as E
from critmin_net import horizon as H
from critmin_net.battery import COST_NOTE

RESULTS = Path(__file__).resolve().parents[1] / "results"
LAST = 2040                                        # the last year reported


def out_dir(end=LAST):
    return RESULTS / ("battery_scenarios" if end == LAST else f"battery_scenarios_{end}")


# axis -> {value: (run() arguments, knobs)}
AXES = {
    "demand": {"STEPS": {}, "CPS": {}},
    "policy": {"none": dict(scenario="cost", policy=None),
               "current": dict(scenario="cost", policy={}),
               "current+onshore": dict(scenario="onshore", policy={}),
               "current+controls": dict(scenario="cost", policy={"china_controls": {"from_year": 2027}})},
    "newmines": {"studies": {}, "owncost": {"knobs": {"greenfield": {}}}},
    "foresight": {"perfect": {}, "5yr": {"foresight": 5}},
    "persistence": {"nooffsets": {"fit": False}, "fade2030": {}, "kept": {"knobs": {"wedge_carry": {2024: 1.0, 2025: 1.0}}}},
    "costpath": {"mid": {}, "low": {"knobs": {"cost_path": "low"}}, "high": {"knobs": {"cost_path": "high"}}},
}
SHOW = [('mine', 'Li'), ('mine', 'Ni'), ('mine', 'Co'), ('mine', 'graphite'), ('refine', 'Li'), ('refine', 'Ni'),
        ('refine', 'Co'), ('anode', 'anode'), ('cath', 'lfp'), ('cath', 'nmc_hi'), ('cath', 'nmc_lo'), ('cell', 'cell')]


def costs(r, knobs=None):
    """What a run cost, discounted to 2024, million USD: resource_cost (the solve's, without tariffs and credits), the
    onshoring floors' penalties inside it (ours: 100 USD per kg or kWh missed, not a cost anyone pays), the value of the
    demand served, and the floors' shortfall in units. A policy's cost is the change in resource_cost - floor_penalty
    - value_served from the same run without it: resources used, plus demand given up."""
    p = {**H.KNOBS, **(knobs or {})}["floor_penalty"]
    return dict(resource_cost=r["resource_cost"], value_served=r["value"],
                floor_penalty=sum(p * v / 1.08 ** (k[-1] - 2024) for k, v in r["floor_short"].items()),
                floor_short=sum(r["floor_short"].values()))


def runs():
    names = list(AXES)
    for combo in itertools.product(*(AXES[a] for a in names)):
        yield dict(zip(names, combo))


def name_of(spec):
    return "_".join(spec[a] for a in AXES).replace("+", "-")


def arguments(spec):
    kw, knobs = {}, {}
    for a, v in spec.items():
        d = dict(AXES[a][v])
        knobs.update(d.pop("knobs", {}))
        kw.update(d)
    return kw, knobs


def set_end(end):
    """Solve to `end` (in place: the model reads this list). Needed in every worker process."""
    if end < LAST:
        raise ValueError(f"--end: {LAST} or later, got {end}")
    H.YEARS[:] = range(H.YEARS[0], end + 1)


def reported(r):
    """A run without the years after LAST: in what is exported and, from run(cost_to=LAST), in its costs."""
    d = r["detail"]
    keep = lambda t: {k: v for k, v in t.items() if k[-1] <= LAST}
    d = dict(d, **{k: keep(d[k]) for k in ("prod", "stock", "price", "short")}, years=[y for y in d["years"] if y <= LAST])
    to = {k: v for k, v in r.get("to", {}).items() if k != "year"}
    return dict({**r, **to}, detail=d, **{k: keep(r[k]) for k in ("prod", "trade", "recycled", "built", "served")})


def calibration(demand, fit=True, end=LAST):
    """The calibration for a demand path, cached (it does not depend on the later years' knobs); fit=False: no offsets."""
    f = out_dir(end) / (f"cal_{demand}.pkl" if fit else f"cal_{demand}_nooffsets.pkl")
    if f.is_file():
        return pickle.loads(f.read_bytes())
    cal = H.calibrate(H.load(demand), fit=fit)
    f.write_bytes(pickle.dumps(cal))
    return cal


def solve(spec, redo=False, end=LAST):
    set_end(end)
    name = name_of(spec)
    folder = out_dir(end) / "export" / name
    if (folder / "run.json").is_file() and not redo:
        return name, None
    kw, knobs = arguments(spec)
    inp = H.load(spec["demand"])
    fit = kw.pop("fit", True)
    t = time.time()
    r = H.run(kw.pop("scenario", "cost"), inputs=inp, cal=calibration(spec["demand"], fit, end), knobs=knobs or None,
              cost_to=None if end == LAST else LAST, **kw)
    if r["status"] != 2:
        return name, dict(spec, name=name, status=r["status"])
    solved_to = {} if end == LAST else dict(solved_to=end)
    unmet = sum(r["short"].values())
    r = reported(r)
    E.write(r, folder, scenario=name, meta=dict(axes=spec, knobs=sorted(knobs), preliminary=False, cost_note=COST_NOTE,
                                                **solved_to))
    row = dict(spec, name=name, status=2, seconds=round(time.time() - t, 1), **costs(r, knobs),
               tariffs_paid=r["tariffs_paid"], credits=r["credits"], unmet=unmet,
               recycled_2040=sum(v for (q, y), v in r["recycled"].items() if y == 2040),
               yards_2040=sum(v for k, v in r["detail"]["stock"].items() if k[3] == 2040))
    prod = [dict(name=name, stage=s, key=k, region=rg, year=y, output=v) for (s, k, rg, y), v in r["prod"].items()
            if (s, k) in SHOW and y in (2025, 2030, 2035, 2040)]
    pd.DataFrame(prod).to_csv(folder / "production_summary.csv", index=False)
    (folder / "summary.json").write_text(json.dumps(row, default=str) + "\n", encoding="utf-8")
    return name, row


def collect(end=LAST):
    OUT = out_dir(end)
    rows, prod = [], []
    for f in sorted((OUT / "export").glob("*/summary.json")):
        rows.append(json.loads(f.read_text(encoding="utf-8")))
        prod.append(pd.read_csv(f.parent / "production_summary.csv"))
    if rows:
        pd.DataFrame(rows).to_csv(OUT / "summary.csv", index=False)
        pd.concat(prod, ignore_index=True).to_csv(OUT / "production.csv", index=False)
    return len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--only", nargs="*", default=[], help="axis=value filters")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--end", type=int, default=LAST, help=f"last year solved (reported to {LAST})")
    a = ap.parse_args()
    set_end(a.end)
    want = dict(x.split("=", 1) for x in a.only)
    todo = [s for s in runs() if all(s[k] == v for k, v in want.items())]
    if a.list:
        for s in todo:
            print(name_of(s))
        print(f"{len(todo)} runs")
        return
    out_dir(a.end).mkdir(parents=True, exist_ok=True)
    for d, fit in sorted({(s["demand"], s["persistence"] != "nooffsets") for s in todo}):   # once each, before any workers
        calibration(d, fit, a.end)
    t0 = time.time()
    if a.jobs > 1:
        with ProcessPoolExecutor(a.jobs) as pool:
            futs = [pool.submit(solve, s, a.redo, a.end) for s in todo]
            for k, f in enumerate(as_completed(futs), 1):
                name, row = f.result()
                print(f"[{k}/{len(todo)}] {name} {'skipped' if row is None else row.get('seconds', row)}", flush=True)
    else:
        for k, s in enumerate(todo, 1):
            name, row = solve(s, a.redo, a.end)
            print(f"[{k}/{len(todo)}] {name} {'skipped' if row is None else row.get('seconds', row)}", flush=True)
    print(f"{collect(a.end)} runs collected in {out_dir(a.end)}; {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
