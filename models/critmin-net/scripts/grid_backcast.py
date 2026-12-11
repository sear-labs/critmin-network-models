"""Run the transformer chain's 2023-2024 backcast (critmin_net.grid) and write results/grid_backcast/ (not committed):
check.csv (the model against the anchors' held-out checks: GOES output and trade, US transformer imports by HS
heading and origin, import shares, unmet demand against observed lead times), output.csv and flows.csv. Prints the
checks. Run with PYTHONHASHSEED=0 when tables must repeat (ties between equally cheap plans). With --curves, the
assembly stages are stepped supply curves (grid.network(curves=True)), written to results/grid_backcast_curves/; with
--qualify, US buyers take US-standard units from qualified plants only (grid.network(qualify=True)), to
results/grid_backcast_qualify/ (or _curves_qualify with both).

critmin-net is built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium prototype by Sara Alavi.
"""
import sys
from pathlib import Path

import pandas as pd

from critmin_net import grid as G

OUT = Path(__file__).resolve().parents[1] / "results" / "grid_backcast"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    curves = "--curves" in sys.argv[1:]
    qualify = "--qualify" in sys.argv[1:]
    out = OUT.with_name(OUT.name + ("_curves" if curves else "") + ("_qualify" if qualify else ""))
    out.mkdir(parents=True, exist_ok=True)
    o = G.solve(curves=curves, qualify=qualify)
    if o["status"] != 2:
        raise SystemExit(f"grid backcast: solve status {o['status']}")
    chk = G.check(o)
    chk.to_csv(out / "check.csv", index=False)
    pd.DataFrame([dict(stage=s, good=g, region=r, year=y, units=v) for (s, g, r, y), v in sorted(o["output"].items())]
                 ).to_csv(out / "output.csv", index=False)
    pd.DataFrame([dict(stage=s, good=g, origin=a, destination=b, year=y, units=v)
                  for (s, g, a, b, y), v in sorted(o["flows"].items())]).to_csv(out / "flows.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(chk.drop(columns="note").round(3).to_string(index=False))
    print(f"objective {o['obj']:,.0f} million USD; written to {out}")


if __name__ == "__main__":
    main()
