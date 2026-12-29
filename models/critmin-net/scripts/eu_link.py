"""The battery horizon's European region linked to an energy model that buys cells in EUR (0.19.0; critmin_net.eu).

The energy model's purchases replace EUR's own stationary-storage demand from FIRST (eu.without_storage below), so
nothing is counted twice; EVs stay the horizon's unless --evs says the energy model has them too.

Three ways to run it, all on the EUR region set:

  one round, for a loop driven from the energy model's side: read its demand file, solve,
  write the price file. Calibration is done once and kept (--cal), so later rounds solve only.
      python scripts/eu_link.py round --demand eu_demand.csv --price eu_cell_price.csv --cal cal.pkl

  the loop against a stand-in energy model (a constant-elasticity demand for storage cells, IEA's path at the price
  that path itself makes), started from nothing bought, to tune the damping before the energy model is in it; writes
  each round to --out:
      python scripts/eu_link.py toy --out results/eu_link/toy --elasticity 1.0 --damping msa

  the loop on files, the energy model run by a command of its own each round (--energy-cmd, which reads the price
  file and writes the demand file):
      python scripts/eu_link.py files --out <dir> --energy-cmd "<command>"

Damping (a price-maker: EUR's demand moves the price it pays, so an undamped loop can swing): demand(k+1) =
demand(k) + a(k) (response(k) - demand(k)), a(k) = 1/(k+1) (msa, the method of successive averages) or a fixed
share (--damping 0.5). Converged when both the price critmin-net returns differs from the price the energy model
last planned at, and the demand step, are under --tol (a share), in every year and chemistry. The price test is
the one that matters: under successive averages the demand step shrinks as 1/k whether or not the loop has
settled (the first such run with an energy model, on the step alone, stopped at round 5 with a 2.8 $/kWh price gap); the step
test keeps a price that barely responds from stopping the loop while demand is still far off. Not on the demand
residual (what the energy model wants
at the price, less the demand that made it): a perfect-foresight LP answers all-or-nothing between near-equal
years, so at the true split the residual stays large while the prices agree; it is reported as `gap`.
Stops at --max-rounds (50, as paper 2's linked loop) and says so. MSA is the
default because a fixed share can cycle: a perfect-foresight energy model puts a whole build in whichever of two
near-equal years is cheaper, and moves it back and forth each round (found with an energy model at 0.5: period 4). A
round whose demand repeats one 2 to 8 rounds back, without converging, stops the loop as cycling.

Units: GWh of cells a year in, 2024 US dollars per kWh out (the model's), each year in its own dollars (the dual
over the year's discount weight). EUR_PER_USD converts for an energy model in euros; it is written in the price
file's header, and the conversion is the energy model's side's (this script reports dollars).
"""
import argparse
import csv
import json
import pickle
import subprocess
import sys
import time
from pathlib import Path


from critmin_net import eu
from critmin_net import horizon as H
from critmin_net import regions as R

FIRST = 2026                       # the first year the energy model buys (after the observed and backcast years)
EUR_PER_USD = 0.9236               # ECB reference rate, 2024 annual average (1.0824 USD per EUR); stated, not used
CHEMS = ('lfp', 'nmc_hi')          # what stationary storage is bought as here (the horizon's storage mix)


def without_storage(inputs, first=FIRST, region=eu.REGION, evs=False):
    """inputs with `region`'s stationary storage (and EVs, if evs) taken out from `first`: the energy model buys it."""
    uses = ('storage', 'ev') if evs else ('storage',)
    d = {k: v for k, v in inputs["demand"].items() if not (k[0] in uses and k[2] == region and k[3] >= first)}
    return {**inputs, "demand": d}


def base_storage(inputs, first=FIRST, region=eu.REGION):
    """{(chemistry, year): GWh}: the horizon's own storage demand in `region` from `first` (IEA's path)."""
    out = {}
    for (u, c, r, y), v in inputs["demand"].items():
        if u == 'storage' and r == region and y >= first:
            out[c, y] = out.get((c, y), 0.0) + v
    return out


def solve(inputs, cal, demand, env=None, **kw):
    """One round: the horizon with `demand` {(chemistry, year): GWh} added on EUR's cell balance. Returns
    ({(chemistry, year): USD per kWh} for EUR, run()'s output)."""
    xd = {(('cell', f"GWh_{c}"), eu.REGION, y): v for (c, y), v in demand.items()}
    out = H.run("cost", inputs=inputs, cal=cal, env=env, policy=kw.pop("policy", {}), extra_demand=xd, **kw)
    if "cell_price" not in out:
        raise RuntimeError(f"solve: status {out.get('status')}")
    price = {(c, y): v for (c, r, y), v in out["cell_price"].items() if r == eu.REGION and y >= FIRST}
    return price, out


def toy_response(base, p0, elasticity):
    """A stand-in energy model: storage cells bought at price p, base x (p / p0)^-elasticity, year by year."""
    def respond(price):
        return {k: v * (max(price.get(k, p0[k]), 1e-6) / p0[k]) ** (-elasticity) for k, v in base.items()}
    return respond


def loop(inputs, cal, respond, out, damping="msa", tol=0.005, max_rounds=50, start=None, env=None, **kw):
    """The damped loop. Returns dict(rounds, converged, demand, price, history)."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    demand = dict(start)
    history, price, prev_price, seen, cycle = [], None, None, [], None
    for k in range(max_rounds):
        t0 = time.time()
        price, res = solve(inputs, cal, demand, env=env, **kw)
        resp = respond(price)
        a = 1.0 / (k + 2) if damping == "msa" else float(damping)
        new = {key: demand[key] + a * (resp.get(key, 0.0) - demand[key]) for key in demand}
        dd = max((abs(new[key] - demand[key]) / max(demand[key], 1e-6) for key in demand), default=0.0)
        gap = max((abs(resp.get(key, 0.0) - demand[key]) / max(demand[key], resp.get(key, 0.0), 1e-6)
                   for key in demand), default=0.0)   # the fixed-point residual, before damping
        dp = (max((abs(price[key] - prev_price.get(key, price[key])) / max(abs(prev_price.get(key, 1.0)), 1e-6)
                   for key in price), default=0.0) if prev_price else float("inf"))
        history.append(dict(round=k, seconds=round(time.time() - t0, 1), gap=gap, demand_change=dd, price_change=dp,
                            obj=res["obj"], eur_storage_gwh=sum(demand.values())))
        print(f"round {k}: gap {gap:.4f}, demand moved {dd:.4f}, price moved {dp:.4f}, {history[-1]['seconds']} s",
              flush=True)
        eu.write_price(out / f"price_{k:02d}.csv", price, header=[f"round {k}", "2024 USD per kWh of cells"])
        _write_demand(out / f"demand_{k:02d}.csv", demand)
        converged = dp < tol and dd < tol
        seen.append(dict(demand))
        demand, prev_price = new, price
        if converged:
            break
        for lag in range(2, 9):                    # back where it was `lag` rounds ago, having gone well away in
            if len(seen) >= lag and _diff(demand, seen[-lag]) < tol and \
                    max(_diff(s, seen[-lag]) for s in seen[-lag + 1:]) > max(10 * tol, 0.05):   # between: a cycle
                cycle = lag
                break
        if cycle:
            print(f"cycling with period {cycle}: stopped at round {k}, not converged (try --damping msa)", flush=True)
            break
    else:
        converged = False
        print(f"stopped at the cap: {max_rounds} rounds, not converged", flush=True)
    summary = dict(rounds=len(history), converged=converged, cycle=cycle, damping=damping, tol=tol, max_rounds=max_rounds,
                   history=history, borrowed=[list(b) for b in R.borrowed()])
    (out / "loop.json").write_text(json.dumps(summary, indent=1))
    return dict(summary, demand=demand, price=price)


def _diff(x, y):
    """The largest relative difference between two demand dicts over y's keys."""
    return max((abs(x.get(k, 0.0) - v) / max(abs(v), abs(x.get(k, 0.0)), 1e-6) for k, v in y.items()), default=0.0)


def _write_demand(path, demand):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["year", "chemistry", "gwh"])
        for (c, y), v in sorted(demand.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            w.writerow([y, c, f"{v:.6f}"])


def _read_demand(path):
    return {(k[0][1][4:], k[2]): v for k, v in eu.read_demand(path).items()}


def _calibrated(path, inputs, env=None):
    if path and Path(path).exists():
        return pickle.loads(Path(path).read_bytes())
    cal = H.calibrate(inputs, None, env)
    if path:
        Path(path).write_bytes(pickle.dumps(cal))
    return cal


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=["round", "toy", "files"])
    ap.add_argument("--demand"); ap.add_argument("--price")
    ap.add_argument("--cal", help="calibration pickle, made on the first call and reused")
    ap.add_argument("--out", default="results/eu_link/toy")
    ap.add_argument("--elasticity", type=float, default=1.0)
    ap.add_argument("--damping", default="msa")
    ap.add_argument("--tol", type=float, default=0.005)
    ap.add_argument("--max-rounds", type=int, default=50)
    ap.add_argument("--evs", action="store_true", help="the energy model buys EUR's EV cells too")
    ap.add_argument("--energy-cmd")
    a = ap.parse_args(argv)
    with R.use("EUR"):
        full = H.load()
        inputs = without_storage(full, evs=a.evs)
        cal = _calibrated(a.cal, full)                 # calibrated on the observed years, which nothing here changes
        if a.mode == "round":
            price, _ = solve(inputs, cal, _read_demand(a.demand))
            eu.write_price(a.price, price, header=["2024 USD per kWh of cells (each year in its own dollars)",
                                                   f"EUR per USD {EUR_PER_USD} (ECB 2024 average), not applied"])
            return 0
        base = {k: v for k, v in base_storage(full).items() if k[0] in CHEMS}
        p0, _ = solve(inputs, cal, base)
        if a.mode == "toy":
            respond = toy_response(base, p0, a.elasticity)
        else:
            def respond(price, out=Path(a.out)):
                eu.write_price(out / "eu_cell_price.csv", price)
                subprocess.run(a.energy_cmd, shell=True, check=True)
                return _read_demand(out / "eu_demand.csv")
        res = loop(inputs, cal, respond, a.out, a.damping, a.tol, a.max_rounds,
                   start=base if a.mode == "files" else {k: 0.0 for k in base})
        print(json.dumps({k: res[k] for k in ("rounds", "converged")}))
    return 0 if res["converged"] else 2


if __name__ == "__main__":
    sys.exit(main())
