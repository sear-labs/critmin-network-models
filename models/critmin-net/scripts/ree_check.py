"""The rare-earths network against what is known about 2023-2024 (ree.observed()): mine output by region, China's
shares of separation and magnets, swarf recycled, oxide prices, and unmet magnet demand, for both demand sources
(Iluka's consultant average, the default, and IEA's), with each oxide's surplus bought on a curve through the
observed years' mean surplus and price (ree.load()'s stock_anchor). PRELIMINARY: a check of the inputs and the
network's shape, not a result.

Nothing is calibrated: each year's facts are inputs (mine output and China's quotas, reported costs, demand) and
every row below is a check, in both years. Writes results/ree_check/check.csv (source, metric, key, year, model,
observed, ratio) and prints it. Each solve takes seconds; needs a full Gurobi licence.

    PYTHONPATH=src PYTHONHASHSEED=0 python scripts/ree_check.py
"""
from pathlib import Path

import pandas as pd

from critmin_net import ree as R

OUT = Path(__file__).resolve().parents[1] / "results" / "ree_check"
PRICED = ('NdPr', 'Dy', 'Tb', 'La', 'Ce')


def rows(source, o, obs):
    st, out = o["by_stage"], []

    def add(metric, key, y, model, observed=None):
        ratio = model / observed if observed else None
        out.append(dict(source=source, metric=metric, key=key, year=y, model=model, observed=observed, ratio=ratio))

    for y in R.YEARS:
        for r in R.REGIONS:
            add("mine_kt_REO", r, y, st.get(('ree_mine', r, y), 0.0), obs["mine"].get((r, y)))
        add("mine_kt_REO", "world", y, sum(st.get(('ree_mine', r, y), 0.0) for r in R.REGIONS),
            sum(obs["mine"].get((r, y), 0.0) for r in R.REGIONS))
        for s, target in (("separate", obs["sep_china_share"]), ("magnet", obs["magnet_china_share"][y])):
            tot = sum(st.get((s, r, y), 0.0) for r in R.REGIONS)
            add(f"{s}_china_share", "CHN", y, st.get((s, 'CHN', y), 0.0) / tot if tot else 0.0, target)
        add("recycled_kt", "all oxides", y, sum(v for (g, yy), v in o["recycled"].items() if yy == y),
            obs["recycled_ree_2023"] if y == 2023 else None)
        for g in PRICED:
            add("price_USD_per_kg", g, y, o["price"].get((('separate', g), 'CHN', y)), obs["price"].get((g, y)))
        for g in R.STOCKED:                                 # surplus bought by the stock curves (network(stock=))
            add("stocked_kt", g, y, o["stocked"].get((g, y), 0.0))
        for g in R.GRADES:                                  # solve()'s unmet is keyed (good, region, year)
            add("unmet_magnet_kt", g, y, sum(v for k, v in o["unmet"].items() if k[0] == g and k[2] == y))
        add("unmet_kt", "other goods", y, sum(v for k, v in o["unmet"].items() if k[0] not in R.GRADES and k[2] == y))
    return out


def main():
    inputs = R.load()
    obs = R.observed(inputs)
    allrows = []
    for source in ('iea', 'iluka'):
        o = R.solve(inputs, demand_source=source, pad=True)
        if "obj" not in o:
            print(source, "not solved, status", o["status"])
            continue
        allrows += rows(source, o, obs)
    df = pd.DataFrame(allrows)
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "check.csv"
    df.to_csv(f, index=False)
    with pd.option_context("display.max_rows", None, "display.width", 140, "display.float_format", "{:.3g}".format):
        print(df.to_string(index=False))
    print(f"written {f}")


if __name__ == "__main__":
    main()
