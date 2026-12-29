"""The battery horizon on the EUR region set (0.19.0): the first runs of the European split, for the cluster.

Runs (RUNS), each from one calibration on the EUR set, current policy, perfect foresight:
  base                  no EU-specific constraint
  crma_<kind>           one Critical Raw Materials Act benchmark (eu.CRMA): extraction, processing, recycling,
                        single_country
  crma_all              all four
  reserve_li            a strategic reserve of EUR's refined metals (eu.reserve(('refine',))), sized by the model,
                        with no closure: it holds only what foreseen price changes pay for
  crma_all_reserve      both
and the stand-in link (scripts/eu_link.py toy) at three demand elasticities and two dampings.

Writes results/eu_horizon/<run>.json (EUR's cell price by chemistry and year, regional output of the main stages,
the benchmarks' shortfalls and duals, stock held, objective, seconds) and summary.csv, plus calibration.json: the
observed-year targets against what the calibrated network makes, by region, and every value EUR or OTHER_ALLY still
borrows from ALLY (regions.borrowed()).

    PYTHONPATH=src python scripts/eu_horizon.py --list
    PYTHONPATH=src python scripts/eu_horizon.py --jobs 8           (on the cluster: scripts/hpc/eu_horizon.slurm)
    PYTHONPATH=src python scripts/eu_horizon.py --smoke            (before submitting: base, crma_all, reserve_li
                                                                     and a two-round link, one process, to --out)
"""
import argparse
import csv
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from critmin_net import eu
from critmin_net import horizon as H
from critmin_net import regions as R

OUT = Path(__file__).resolve().parents[1] / "results" / "eu_horizon"
ALL4 = dict(eu.CRMA)
RUNS = {
    "base": {},
    **{f"crma_{k}": {"crma": {"targets": {k: v}}} for k, v in eu.CRMA.items()},
    "crma_all": {"crma": {"targets": ALL4}},
    "reserve_li": {"reserve": eu.reserve(('refine',))},
    "crma_all_reserve": {"crma": {"targets": ALL4}, "reserve": eu.reserve(('refine',))},
}
LINKS = [(e, d) for e in (0.5, 1.0, 2.0) for d in ("msa", "0.5")]
SHOW = [('mine', 'Li'), ('mine', 'Ni'), ('refine', 'Li'), ('refine', 'Ni'), ('refine', 'Co'), ('anode', 'anode'),
        ('cath', 'lfp'), ('cath', 'nmc_hi'), ('cath', 'nmc_lo'), ('cell', 'cell')]

_CAL = {}


def _setup():
    if not _CAL:
        R.select("EUR")                            # this worker stays on the EUR set
        inputs = H.load()
        _CAL["inputs"], _CAL["cal"] = inputs, H.calibrate(inputs)
    return _CAL["inputs"], _CAL["cal"]


def _key(k):
    return "|".join(str(x) for x in (k if isinstance(k, tuple) else (k,)))


def one(name):
    inputs, cal = _setup()
    t0 = time.time()
    out = H.run("cost", inputs=inputs, cal=cal, policy={}, **RUNS[name])
    secs = round(time.time() - t0, 1)
    if "cell_price" not in out:
        res = dict(run=name, status=out.get("status"), seconds=secs)
    else:
        prod = {}
        for (s, g, r, y), v in out["prod"].items():
            if (s, g) in SHOW or s == 'cell':
                key = (s, 'cell' if s == 'cell' else g, r, y)
                prod[key] = prod.get(key, 0.0) + v
        res = dict(run=name, status=out["status"], seconds=secs, obj=out["obj"],
                   eur_cell_price={_key((c, y)): v for (c, r, y), v in out["cell_price"].items() if r == 'EUR'},
                   production={_key(k): v for k, v in prod.items()},
                   crma_short={_key(k): v for k, v in out["crma_short"].items()},
                   crma_dual={_key(k): v for k, v in out["crma_dual"].items() if abs(v) > 1e-9},
                   stock={_key(k): v for k, v in out["stock"].items()},
                   borrowed=[list(b) for b in R.borrowed()])
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1))
    return res


def link(e, d, max_rounds=50):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import eu_link as L
    inputs, cal = _setup()
    base = {k: v for k, v in L.base_storage(inputs).items() if k[0] in L.CHEMS}
    inp = L.without_storage(inputs)
    p0, _ = L.solve(inp, cal, base)
    out = OUT / f"link_e{e}_d{d}"
    r = L.loop(inp, cal, L.toy_response(base, p0, e), out, damping=d, start={k: 0.0 for k in base},
               max_rounds=max_rounds)                # from nothing bought, so the loop has somewhere to go
    return dict(run=f"link_e{e}_d{d}", rounds=r["rounds"], converged=r["converged"],
                seconds=sum(h["seconds"] for h in r["history"]))


def calibration_report():
    inputs, cal = _setup()
    out = dict(borrowed=[list(b) for b in R.borrowed()],
               target={_key(k): v for k, v in cal["target"].items() if k[1] in ('EUR', 'OTHER_ALLY')})
    (OUT / "calibration.json").write_text(json.dumps(out, indent=1))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--no-link", action="store_true")
    ap.add_argument("--smoke", action="store_true", help="three runs and a two-round link, in this process")
    ap.add_argument("--out", help="results folder (default results/eu_horizon)")
    a = ap.parse_args(argv)
    if a.list:
        print("\n".join(list(RUNS) + [f"link_e{e}_d{d}" for e, d in LINKS]))
        return 0
    global OUT
    if a.out:
        OUT = Path(a.out)
    OUT.mkdir(parents=True, exist_ok=True)
    calibration_report()
    if a.smoke:
        for n in ("base", "crma_all", "reserve_li"):
            r = one(n)
            print(json.dumps({k: r.get(k) for k in ("run", "status", "seconds", "obj")}), flush=True)
        r = link(1.0, "msa", max_rounds=2)
        print(json.dumps(r), flush=True)
        return 0
    rows = []
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(one, n) for n in RUNS] + ([] if a.no_link else [ex.submit(link, e, d) for e, d in LINKS])
        for f in as_completed(futs):
            r = f.result()
            print(json.dumps({k: r.get(k) for k in ("run", "status", "seconds", "obj", "rounds", "converged")}),
                  flush=True)
            rows.append(r)
    with open(OUT / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["run", "status", "seconds", "obj", "rounds", "converged", "crma_short_n"])
        for r in sorted(rows, key=lambda r: r["run"]):
            w.writerow([r["run"], r.get("status"), r.get("seconds"), r.get("obj"), r.get("rounds"), r.get("converged"),
                        len(r.get("crma_short", {}))])
    return 0


if __name__ == "__main__":
    sys.exit(main())
