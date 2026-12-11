"""The rare-earths network against what is known about 2023-2024 (ree.observed()): mine output by region, China's
shares of separation and magnets, swarf recycled, oxide prices, and unmet magnet demand, for both demand sources
(Iluka's consultant average, the default, and IEA's), with each oxide's surplus bought on a curve through the
observed years' mean surplus and price (ree.load()'s stock_anchor). PRELIMINARY: a check of the inputs and the
network's shape, not a result.

Then the forward run (ree.forward(), IEA's STEPS) in its first projected year against 2025's published prices
(CHECK_2025: USGS's, the series the 2023-2024 checks use, and Lynas's China domestic NdPr for June). 2025 is not an
input anywhere, so this is a check of the forward structure, not a fit. And Tb's price over Dy's, the forward run's
2025-2040 against USGS's 2016-2025 (TB_DY_ROWS): the lowest, mean and highest yearly ratio. Free Dy-Tb substitution
at TB_PER_DY would hold the ratio near it; the observed ratio is not held anywhere. And the Tb/Dy ratio of what is
made, against China's separated output (TB_DY_OUTPUT, Baiinfo via Xiamen Tungsten).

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
CHECK_2025 = [('NdPr', 'D3'), ('Dy', 'D22'), ('Tb', 'D23'), ('NdPr', 'D33')]   # (oxide, costs_prices_policy row)
TB_DY_ROWS = {2016: ('D143', 'D150'), 2017: ('D144', 'D151'), 2018: ('D145', 'D152'), 2019: ('D146', 'D153'),
              2020: ('D147', 'D154'), 2021: ('D148', 'D155'), 2022: ('D149', 'D156'), 2023: ('D16', 'D18'),
              2024: ('D20', 'D21'), 2025: ('D22', 'D23')}          # USGS's Dy and Tb oxide, latest edition per year
TB_DY_OUTPUT = {2023: ('B131', 'B137'), 2024: ('B132', 'B138'), 2025: ('B133', 'B139')}   # China's Dy, Tb oxide output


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
    o = R.forward(inputs, scenario='STEPS')
    if "price" in o:
        d, m = R._read("costs_prices_policy.csv"), R._read("midstream.csv")
        for g, i in CHECK_2025:
            model = o["price"].get((('separate', g), 'CHN', 2025))
            observed = R._num(d, i)
            allrows.append(dict(source="forward_STEPS", metric="price_USD_per_kg", key=f"{g} ({i})", year=2025,
                                model=model, observed=observed, ratio=model / observed if observed else None))
        obs_r = [R._num(d, t) / R._num(d, y) for y, t in ((dy, tb) for dy, tb in TB_DY_ROWS.values())]
        mod_r = [o["price"][('separate', 'Tb'), 'CHN', y] / o["price"][('separate', 'Dy'), 'CHN', y]
                 for y in range(2025, max(o["years"]) + 1)]
        for stat, f in (("lowest", min), ("mean", lambda v: sum(v) / len(v)), ("highest", max)):
            allrows.append(dict(source="forward_STEPS", metric="Tb_over_Dy_price", key=f"{stat} yearly ratio",
                                year="model 2025-2040, USGS 2016-2025", model=f(mod_r), observed=f(obs_r),
                                ratio=f(mod_r) / f(obs_r)))
        for y, (dy, tb) in TB_DY_OUTPUT.items():          # the mines' fixed ratio against China's separated output
            allrows.append(dict(source="forward_STEPS", metric="Tb_over_Dy_output", key="world made (China's, Baiinfo)",
                                year=y, model=o["made"][('Tb', y)] / o["made"][('Dy', y)],
                                observed=R._num(m, tb) / R._num(m, dy),
                                ratio=(o["made"][('Tb', y)] / o["made"][('Dy', y)]) / (R._num(m, tb) / R._num(m, dy))))
    else:
        print("forward not solved, status", o["status"])
    df = pd.DataFrame(allrows)
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "check.csv"
    df.to_csv(f, index=False)
    with pd.option_context("display.max_rows", None, "display.width", 140, "display.float_format", "{:.3g}".format):
        print(df.to_string(index=False))
    print(f"written {f}")


if __name__ == "__main__":
    main()
