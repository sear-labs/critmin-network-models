"""Backcast from 2020: the battery horizon started on 2019-2020, its 2025 against what was observed. The rules, set
before any result, are in docs/backcast-2020.md. Needs a full Gurobi licence.

The 2019-2020 inputs are read from a folder outside this repository (--data): several are paid data quoted at second
hand. The folder holds inputs.csv (table, stage, good, region, year, value, source) and check/shares_2019_2020_2025.csv
(the shares compared). Demand, policy and costs from 2023 on are this repository's own.

    PYTHONPATH=src PYTHONHASHSEED=0 python scripts/battery_backcast_2020.py --data <folder> [--runs headline ...]
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from battery_backcast import model_shares
from critmin_net import backcast_start as S
from critmin_net import battery as B
from critmin_net import horizon as H

START, END = [2019, 2020], 2025
NONE, FIT = dict(fit=False), dict(fit=True)
RUNS = {                                        # docs/backcast-2020.md: name: (calibration, wedge_carry, view, costs)
    "headline": (NONE, {2020: 1.0}, 5, "then"),
    "papers_method": (FIT, {2020: 1.0, 2021: 0.8, 2026: 0.0}, 5, "then"),
    "dropped": (FIT, {2020: 1.0, 2021: 0.0}, 5, "then"),
    "kept": (FIT, {2020: 1.0}, 5, "then"),
    "short_view": (NONE, {2020: 1.0}, 3, "then"),
    "present_costs": (NONE, {2020: 1.0}, 5, "present"),
}


def load(folder, costs="then"):
    """(horizon inputs for START, nameplate cell capacity): inputs.csv over this repository's inputs. Nothing about
    where production was after 2020 is taken from the latter (its mine, share, refined and capacity tables are
    replaced, not extended)."""
    d = pd.read_csv(Path(folder) / "inputs.csv", keep_default_na=False)
    base = H.load("STEPS")                      # called outside S.use(): the usual start's
    t = {k: g for k, g in d.groupby("table")}

    def table(name, key):
        return {key(r): float(r.value) for r in t[name].itertuples()}
    demand = {k: v for k, v in base["demand"].items() if k[3] >= 2023}
    demand.update(table("demand", lambda r: (r.stage, r.good, r.region, r.year)))
    other = table("other", lambda r: ((r.stage, r.good), r.region, r.year))
    last = max(y for (_, _, y) in other)
    other.update({(g, r, y): v for (g, r, yy), v in list(other.items()) if yy == last for y in range(last + 1, H.YEARS[-1] + 1)})
    refined = {}
    for (m, y), v in table("refined", lambda r: (r.good, r.year)).items():
        refined.setdefault(m, {})[y] = v
    if costs == "then":
        cost, price = table("cost", lambda r: (r.stage, r.region, r.year)), {}
        for r in t["base_price"].itertuples():
            price.setdefault(r.good, {})[r.year] = float(r.value)
    else:                                       # 2023 and 2024's in 2019 and 2020
        cost = {(k, r, y - 4): v for (k, r, y), v in base["costs"].items()}
        price = {m: {y - 4: v for y, v in by.items()} for m, by in B.base_prices(base["costs"]).items()}
    losses = dict(base["losses"])
    losses["cell"] = {y: H._line(H.CELL_SCRAP, y) for y in range(START[0], H.YEARS[-1] + 1)}
    inp = dict(intensity=base["intensity"], demand=demand, other=other, refined=refined, costs=cost, base_prices=price,
               history=table("history", lambda r: (r.stage, r.good, r.region, r.year)),
               mine=table("mine", lambda r: (r.good, r.region, r.year)),
               share=table("share", lambda r: (r.stage, r.good, r.region, r.year)),
               reserves=base["reserves"], losses=losses, lifecycle=base["lifecycle"], scenario="STEPS")
    return inp, {("cell", r.region): float(r.value) for r in t["nameplate"].itertuples()}


def run(name, folder, until=END):
    """One of RUNS: its shares of every group in START's last year and up to `until`, as a table."""
    cal_kw, carry, view, costs = RUNS[name]
    inp, plate = load(folder, costs)
    with S.use(START, NAMEPLATE=plate, OPERATIONS={}, QUOTA_OPS={}):
        k = {"wedge_carry": carry}
        cal = H.calibrate(inp, knobs=k, **cal_kw)
        r = H.run("cost", inputs=inp, cal=cal, knobs=k, foresight=view, until=until, policy=S.known_policy)
        if "prod" not in r:
            raise RuntimeError(f"{name}: a solve ended with status {r}")
        out = pd.concat([model_shares(r, y) for y in range(START[-1], until + 1)], ignore_index=True)
        info = dict(run=name, status=r["status"], rounds=cal["rounds"], miss=cal["miss"], short=sum(r["short"].values()),
                    served=sum(v for (g, _, y), v in r["served"].items() if g[0] == "use" and y == until),
                    demand=sum(v for (_, _, _, y), v in inp["demand"].items() if y == until))
    return out.assign(run=name), info


def score(shares, observed, trend):
    """Per run: mean and largest miss in points, by stage, and the direction and change measures of the rules."""
    o = observed.dropna(subset=["2020"]).set_index(["stage", "good", "region"])
    move = o["2025"] - o["2020"]
    big = move.abs() > 5
    out, detail = [], o[["2020", "2025"]].copy()

    def line(name, m, m0=None):
        e = (m - o["2025"]).abs()
        d = dict(run=name, mean=e.mean(), largest=e.max(), **{f"mean_{s}": x for s, x in e.groupby(level=0).mean().items()})
        if m0 is not None:
            d.update(right_way=int(((m - m0) * move > 0)[big].sum()), of=int(big.sum()), start_miss=(m0 - o["2020"]).abs().mean(),
                     change_added=(o["2020"] + m - m0 - o["2025"]).abs().mean())
        out.append(d)
        detail[name] = m
    line("nothing_changed", o["2020"])
    line("trend", trend.reindex(o.index))
    for name, g in shares.groupby("run", sort=False):
        s = g.set_index(["stage", "good", "model_region", "year"]).model_share * 100
        at = {y: s.xs(y, level="year").reindex(o.index) for y in (START[-1], END)}
        line(name, at[END], at[START[-1]])
    return pd.DataFrame(out), detail


def trend(folder):
    """2025's shares if 2018-2020's yearly change (2019-2020's where 2018 is not known) had gone on: held to 0-100%, then
    rescaled to 100% within each group."""
    d = pd.read_csv(Path(folder) / "inputs.csv", keep_default_na=False)
    m = d[d.table == "mine"].copy()
    m["value"] = m.value.astype(float) / m.groupby(["good", "year"]).value.transform(lambda v: v.astype(float).sum())
    s = pd.concat([m, d[d.table == "share"]])
    p = s.assign(value=s.value.astype(float) * 100).pivot_table(index=["stage", "good", "region"], columns="year", values="value")
    known = p.groupby(level=[0, 1])[2018].transform(lambda v: v.notna().any())
    p = p.fillna(0.0)
    step = ((p[2020] - p[2018]) / 2).where(known, p[2020] - p[2019])
    x = (p[2020] + step * (END - 2020)).clip(0, 100)
    return x / x.groupby(level=[0, 1]).transform("sum") * 100


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--data", required=True)
    a.add_argument("--runs", nargs="*", default=list(RUNS), choices=list(RUNS))
    a.add_argument("--until", type=int, default=END, help="stop earlier, to check that it solves without seeing 2025")
    a.add_argument("--end", type=int, default=2040, help="last year a new plant's payments are counted to")
    a.add_argument("--out", help="default: <data>/results")
    a = a.parse_args()
    H.YEARS[:] = range(H.YEARS[0], a.end + 1)
    out = Path(a.out or Path(a.data) / "results")
    out.mkdir(parents=True, exist_ok=True)
    for name in a.runs:
        t, info = run(name, a.data, a.until)
        t.to_csv(out / f"shares_{name}_{a.until}.csv", index=False)
        (out / f"info_{name}_{a.until}.json").write_text(json.dumps(info, indent=1))
        print(info, flush=True)
    if a.until == END:
        obs = pd.read_csv(Path(a.data) / "check" / "shares_2019_2020_2025.csv")
        shares = pd.concat([pd.read_csv(f) for f in (out / f"shares_{n}_{END}.csv" for n in RUNS) if f.is_file()])
        s, detail = score(shares, obs, trend(a.data))
        s.round(2).to_csv(out / "score.csv", index=False)
        detail.round(1).to_csv(out / "detail.csv")
        print(s.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
