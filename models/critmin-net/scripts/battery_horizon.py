"""Run the battery horizon (critmin_net.horizon) and write results/battery_horizon/ (not committed): production,
capacity, builds, demand served and recycling by stage group, region and year, and a summary of costs and transfers,
and cem-impacts' export of each case (results/battery_horizon/export/<demand>_<case>/, critmin_net.export),
for each case: no policy after 2024 or current policy (tariffs, 45X), each with and without the onshoring floors,
and current policy with China's export controls on the US from 2027, under stated (STEPS) and current (CPS) policies
demand, with perfect foresight; and, for STEPS, the cost case myopic (five years in view), with today's unexplained
costs (the calibration's offsets) kept after 2024, and with new mines at their region's own cost instead of the
greenfield studies' (the sensitivity lithium's regional split turns on). Needs a full Gurobi licence; about a minute.

--offsets none runs the cases with no offsets fitted to 2023-2024 (horizon.calibrate(fit=False)), beside two with them
(fading and kept), and writes to results/battery_horizon_nooffsets/.

--end 2050 solves past the last year reported (battery_scenarios.py says why) and writes to a folder ending in _2050.

    PYTHONPATH=src python scripts/battery_horizon.py
    PYTHONPATH=src python scripts/battery_horizon.py --offsets none --end 2050
"""
import argparse
from pathlib import Path

import pandas as pd

from critmin_net import export as E
from critmin_net import horizon as H
from critmin_net.battery import COST_NOTE

from battery_scenarios import LAST, costs, reported, set_end

OUT = Path(__file__).resolve().parents[1] / "results" / "battery_horizon"
KEEP = {"wedge_carry": {2024: 1.0, 2025: 1.0}}    # today's unexplained costs (the calibration's offsets) kept
NO_GF = {"greenfield": {}}                        # new mines at the region's own cost, not the greenfield studies'
CONTROLS = {"china_controls": {"from_year": 2027}}   # China's export controls on the US from 2027
CASES = [("no policy", "cost", None, None, None), ("policy", "cost", {}, None, None),
         ("no policy + onshore", "onshore", None, None, None), ("policy + onshore", "onshore", {}, None, None),
         ("policy + China controls", "cost", CONTROLS, None, None),
         ("no policy, myopic", "cost", None, 5, None), ("no policy, offsets kept", "cost", None, None, KEEP),
         ("no policy, new mines at own cost", "cost", None, None, NO_GF)]
# --offsets none: the last field says whether the calibration's offsets are fitted
CASES_NONE = [c + (False,) for c in CASES if c[0] != "no policy, offsets kept"] + [
    ("no policy, offsets fading", "cost", None, None, None, True), ("no policy, offsets kept", "cost", None, None, KEEP, True)]
SHOW = [('mine', 'Li'), ('refine', 'Li'), ('refine', 'Ni'), ('anode', 'anode'), ('cath', 'lfp'), ('cath', 'nmc_hi'),
        ('cell', 'cell')]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offsets", choices=["fading", "none"], default="fading")
    ap.add_argument("--end", type=int, default=LAST, help=f"last year solved (reported to {LAST})")
    a = ap.parse_args()
    none = a.offsets == "none"
    set_end(a.end)
    out = OUT.with_name(OUT.name + ("_nooffsets" if none else "") + ("" if a.end == LAST else f"_{a.end}"))
    out.mkdir(parents=True, exist_ok=True)
    prod, built, served, summary = [], [], [], []
    for demand in ("STEPS", "CPS"):
        inp = H.load(demand)
        cals = {fit: H.calibrate(inp, fit=fit) for fit in ((True, False) if none else (True,))}
        for name, sc, pol, fs, kn, fit in (CASES_NONE if none else [c + (True,) for c in CASES]):
            if (fs or kn or (none and fit)) and demand != "STEPS":
                continue
            r = H.run(sc, inputs=inp, cal=cals[fit], policy=pol, foresight=fs, knobs=kn,
                      cost_to=None if a.end == LAST else LAST)
            assert r["status"] == 2, (demand, name, r["status"])
            unmet = sum(r["short"].values())
            r = reported(r)
            slug = f"{demand}_{name}".replace(" + ", "_").replace(", ", "_").replace(" ", "-")
            E.write(r, out / "export" / slug, scenario=f"{demand}, {name}",
                    meta=dict(demand=demand, case=name, scenario_kind=sc, policy=pol is not None, foresight=fs,
                              knobs=sorted(kn) if kn else [], preliminary=False, cost_note=COST_NOTE,
                              **({} if a.end == LAST else dict(solved_to=a.end))))
            tag = dict(demand=demand, case=name)
            for (s, k, rg, y), v in r["prod"].items():
                prod.append(dict(tag, stage=s, key=k, region=rg, year=y, output=v, capacity=r["cap"][s, k, rg, y]))
            for (s, k, rg, y), v in r["built"].items():
                built.append(dict(tag, stage=s, key=k, region=rg, online=y, built=v))
            for (g, rg, y), v in r["served"].items():
                served.append(dict(tag, good=f"{g[0]}:{g[1]}", region=rg, year=y, served=v))
            summary.append(dict(tag, **costs(r, kn), tariffs_paid=r["tariffs_paid"],
                                credits=r["credits"], unmet=unmet,
                                recycled_2040=sum(v for (q, y), v in r["recycled"].items() if y == 2040)))
    P = pd.DataFrame(prod)
    P.to_csv(out / "production.csv", index=False)
    pd.DataFrame(built).to_csv(out / "built.csv", index=False)
    pd.DataFrame(served).to_csv(out / "served.csv", index=False)
    S = pd.DataFrame(summary)
    S.to_csv(out / "summary.csv", index=False)
    print("Discounted (8%, to 2024) million USD; resource cost excludes tariffs and credits (transfers).")
    print(S.round(0).to_string(index=False))
    for (demand, name), q in P.groupby(["demand", "case"], sort=False):
        print(f"\n{demand}, {name}: share of output, China / US+allies / rest of world and DRC (%)")
        for s, k in SHOW:
            g = q[(q.stage == s) & (q.key == k)]
            cells = []
            for y in (2024, 2030, 2035, 2040):
                gy = g[g.year == y]; t = gy.output.sum()
                sh = {a: gy[gy.region.isin(rs)].output.sum() / t * 100 for a, rs in
                      (('C', ['CHN']), ('U', ['US', 'ALLY']), ('R', ['ROW', 'SPC']))}
                cells.append(f"{y}: {sh['C']:3.0f}/{sh['U']:3.0f}/{sh['R']:3.0f}")
            print(f"  {s:6s} {k:7s}", "  ".join(cells))


if __name__ == "__main__":
    main()
