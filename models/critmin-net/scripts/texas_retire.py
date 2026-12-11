"""Run the Texas retirement forecast (critmin_net.retire, tool #6) and write results/texas_retire/ (not committed).

    python scripts/texas_retire.py                         # the EIA-860 2025 stock, early, central and late
    python scripts/texas_retire.py --buildout FILE.csv     # with a CEM export's buildout layered on

Writes:
    retirements.csv   case, year, technology, zone, county, source, retired_mw, retired_mwh, in_service_mw,
                      in_service_mwh (one row per case, year 2026-2050, technology, zone, county and source)
    retirements_cem.csv  the same by zone, in the CEM export's long format (run_id, scenario = case, year,
                      technology, zone, metric = retired_eol | in_service_eol, value, unit), for readers of that format
    transformers.csv  case, year, cls (tx_distribution, tx_power, tx_padmount), technology (host), zone, county, source,
                      failed_n, decommissioned_n, retired_n, added_n, in_service_n, retired_mva, in_service_mva (estimated)
    transformers_check.csv  by case and class: in service 2026 and 2050, retired by decade, failed and decommissioned
    repowering.csv    case, year, zone, county, repowered_mw, repowered_turbines (wind partial repowering: new blades,
                      hubs and nacelles on old towers; not a retirement)
    ev_packs.csv      case, year, drivetrain, chemistry, source (stock or sales), retired_n, retired_gwh, in_service_n,
                      in_service_gwh (Texas light-duty EV battery packs, statewide)
    ev_check.csv      by case and drivetrain: vehicles and GWh in service 2025 and 2050, retired by decade
    network_eol.csv   case, year, use (storage, ev), chemistry (the battery network's lfp, nmc_hi, nmc_lo), gwh: Texas
                      packs reaching end of life in the battery network's terms
    network_check.csv case, year, use, texas_gwh, us_gwh, texas_share: against the network's own US retirements (to 2040)
    tonnes.csv        case, year, zone, county, item (technology, onwind_repower, solar_module, transformer class or
                      ev_pack), material, within (set for a part of another row: leave out of mass totals), tonnes_low,
                      tonnes, tonnes_high
    tonnes_check.csv  by case, item and material: tonnes by decade, with low and high for 2026-2050
    check.csv         by case and technology: MW in service at the end of 2025, retired 2026-2030, 2031-2040,
                      2041-2050, in service at the end of 2050, and whether the books balance
    run.json          critmin-net version and commit, input checksums, the lifetimes used, the buildout file if any
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import pandas as pd

from critmin_net import __version__
from critmin_net import retire as RT

OUT = Path(__file__).resolve().parents[1] / "results" / "texas_retire"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check(df, units, buildout=None):
    """Per case and technology: the stock at the start, retirements by decade, what is left, and the balance."""
    rows = []
    base = units.groupby("technology").mw.sum()
    built = buildout.groupby("technology").mw.sum() if buildout is not None else pd.Series(dtype=float)
    for (case, tech), x in df.groupby(["case", "technology"]):
        r = x.groupby("year").retired_mw.sum()
        left = x[x.year == RT.END].in_service_mw.sum()
        start, add = base.get(tech, 0.0), built.get(tech, 0.0)
        rows.append(dict(case=case, technology=tech, in_service_2025_mw=start, built_mw=add,
                         retired_2026_2030_mw=r.loc[2026:2030].sum(), retired_2031_2040_mw=r.loc[2031:2040].sum(),
                         retired_2041_2050_mw=r.loc[2041:2050].sum(), in_service_2050_mw=left,
                         balance_mw=start + add - r.sum() - left))
    return pd.DataFrame(rows).round(1)


def tx_check(t):
    rows = []
    for (case, cls), x in t.groupby(["case", "cls"]):
        r = x.groupby("year")[["retired_n", "retired_mva"]].sum()
        ins = x.groupby("year")[["in_service_n", "in_service_mva"]].sum()
        rows.append(dict(case=case, cls=cls, in_service_2026_n=ins.in_service_n.iloc[0],
                         in_service_2050_n=ins.in_service_n.iloc[-1], in_service_2050_mva=ins.in_service_mva.iloc[-1],
                         retired_2026_2030_n=r.retired_n.loc[2026:2030].sum(),
                         retired_2031_2040_n=r.retired_n.loc[2031:2040].sum(),
                         retired_2041_2050_n=r.retired_n.loc[2041:2050].sum(), retired_2026_2050_mva=r.retired_mva.sum(),
                         failed_n=x.failed_n.sum(), decommissioned_n=x.decommissioned_n.sum(), added_n=x.added_n.sum()))
    return pd.DataFrame(rows).round(0)


def tonnes_check(t):
    rows = []
    for (case, item, material, within), x in t.groupby(["case", "item", "material", "within"]):
        r = x.groupby("year")[["tonnes_low", "tonnes", "tonnes_high"]].sum()
        rows.append(dict(case=case, item=item, material=material, within=within,
                         t_2026_2030=r.tonnes.loc[2026:2030].sum(), t_2031_2040=r.tonnes.loc[2031:2040].sum(),
                         t_2041_2050=r.tonnes.loc[2041:2050].sum(), t_2026_2050=r.tonnes.sum(),
                         t_2026_2050_low=r.tonnes_low.sum(), t_2026_2050_high=r.tonnes_high.sum()))
    return pd.DataFrame(rows).round(1)


def ev_check(e):
    rows = []
    for (case, dt), x in e.groupby(["case", "drivetrain"]):
        r = x.groupby("year")[["retired_n", "retired_gwh"]].sum()
        ins = x.groupby("year")[["in_service_n", "in_service_gwh"]].sum()
        st = x[x.source == "stock"]
        rows.append(dict(case=case, drivetrain=dt,
                         in_service_2025_n=st.retired_n.sum() + st[st.year == RT.END].in_service_n.sum(),
                         in_service_2050_n=ins.in_service_n.iloc[-1], in_service_2050_gwh=ins.in_service_gwh.iloc[-1],
                         retired_2026_2030_n=r.retired_n.loc[2026:2030].sum(),
                         retired_2031_2040_n=r.retired_n.loc[2031:2040].sum(),
                         retired_2041_2050_n=r.retired_n.loc[2041:2050].sum(), retired_2026_2050_gwh=r.retired_gwh.sum()))
    return pd.DataFrame(rows).round(1)


def cem_long(df, run_id):
    z = df.groupby(["case", "year", "technology", "zone"])[["retired_mw", "retired_mwh", "in_service_mw",
                                                             "in_service_mwh"]].sum().reset_index()
    out = []
    for col, metric, unit in (("retired_mw", "retired_eol", "MW"), ("retired_mwh", "retired_eol_energy", "MWh"),
                              ("in_service_mw", "in_service_eol", "MW"), ("in_service_mwh", "in_service_eol_energy", "MWh")):
        t = z[["case", "year", "technology", "zone", col]].rename(columns={"case": "scenario", col: "value"})
        t = t[t.value.abs() > 1e-9]
        out.append(t.assign(metric=metric, unit=unit))
    return pd.concat(out).assign(run_id=run_id)[["run_id", "scenario", "year", "technology", "zone", "metric", "value", "unit"]]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--buildout", help="a CEM export (long format) whose 'added' rows are layered on")
    ap.add_argument("--cem-retired", help="the CEM's per-unit retirements (<out>_retired_units.csv)")
    ap.add_argument("--skip", nargs="*", default=[], help="CEM technologies to leave out of the buildout (no lifetime yet)")
    ap.add_argument("--population", default="Mid", choices=RT.POP_SCENARIOS,
                    help="Texas Demographic Center projection that grows distribution transformers")
    ap.add_argument("--ev-sales", default="CB2026", choices=RT.EV_SALES_CASES, help="AEO2026 case for future EV sales")
    ap.add_argument("--no-ev", action="store_true")
    ap.add_argument("--no-network", action="store_true", help="skip the check against the battery network's US retirements")
    ap.add_argument("--no-transformers", action="store_true")
    ap.add_argument("--no-tonnes", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    units = RT.fleet()
    b = RT.read_buildout(a.buildout, skip=a.skip) if a.buildout else None
    cr = RT.read_cem_retirements(a.cem_retired) if a.cem_retired else None
    dv = RT.forecast(buildout=b, cem_retired=cr, by_vintage=True)
    vals = ["retired_mw", "retired_mwh", "in_service_mw", "in_service_mwh"]
    df = dv.groupby([c for c in dv.columns if c not in vals + ["online_year"]], as_index=False)[vals].sum()
    df.to_csv(out / "retirements.csv", index=False)
    run_id = f"critmin_net_{__version__}_texas_retire"
    cem_long(df, run_id).to_csv(out / "retirements_cem.csv", index=False)
    ck = check(df, units, b)
    ck.to_csv(out / "check.csv", index=False)
    rp = RT.repowering()
    rp.to_csv(out / "repowering.csv", index=False)
    tk, t = None, False
    if not a.no_transformers and (RT.DATA / "transformers.csv").exists():
        t = RT.transformers(buildout=b, scenario=a.population, cem_retired=cr)
        t.to_csv(out / "transformers.csv", index=False)
        tk = tx_check(t)
        tk.to_csv(out / "transformers_check.csv", index=False)
    ev, ek = False, None
    if not a.no_ev:
        ev = RT.ev_packs(sales=a.ev_sales)
        ev.to_csv(out / "ev_packs.csv", index=False)
        ek = ev_check(ev)
        ek.to_csv(out / "ev_check.csv", index=False)
    ne = RT.network_eol(retired=dv, ev=ev if ev is not False else None)
    ne.to_csv(out / "network_eol.csv", index=False)
    nk = None
    if not a.no_network:
        nk = RT.network_check(ne)
        nk.to_csv(out / "network_check.csv", index=False)
    mk = None
    if not a.no_tonnes:
        mt = RT.tonnes(buildout=b, cem_retired=cr, retired=dv, repowered=rp, tx=t, ev=ev)
        mt.to_csv(out / "tonnes.csv", index=False)
        mk = tonnes_check(mt)
        mk.to_csv(out / "tonnes_check.csv", index=False)
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                cwd=Path(__file__).parent).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True,
                                    cwd=Path(__file__).parent).stdout.strip())
    except OSError:
        commit, dirty = None, None
    meta = dict(model="critmin-net", model_version=__version__, run_id=run_id, commit=commit, dirty=dirty,
                cases=list(RT.CASES), years=[RT.START + 1, RT.END],
                inputs={p.name: sha(p) for p in sorted(RT.DATA.iterdir()) if p.is_file()},
                population=a.population, solar_dc_ratio=RT.solar_dc_ratio(), nmc_standin=RT.NMC_STANDIN,
                ev_sales=None if a.no_ev else a.ev_sales, tx_share_of_wsc=RT.TX_SHARE_OF_WSC,
                intensity_proxy=RT.INTENSITY_PROXY, transformers=RT.tx_params() if tk is not None else None,
                lifetimes={f"{t}|{c}": v for (t, c), v in RT.lifetimes().items()},
                buildout=dict(file=a.buildout, sha256=sha(a.buildout), skipped=a.skip) if a.buildout else None,
                cem_retired=dict(file=a.cem_retired, sha256=sha(a.cem_retired)) if a.cem_retired else None)
    (out / "run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    pd.set_option("display.width", 200)
    print(ck.to_string(index=False))
    if tk is not None:
        print("\ntransformers (estimated)\n" + tk.to_string(index=False))
    if ek is not None:
        print("\nEV packs, Texas light-duty (" + a.ev_sales + ")\n" + ek.to_string(index=False))
    if nk is not None:
        w = nk[nk.case == "central"].pivot_table(index="year", columns="use", values="texas_share")
        print("\nTexas share of the battery network's US pack retirements (central)\n" + w.round(3).to_string())
    rpc = rp.groupby("case").repowered_mw.sum()
    print("\nrepowered MW by case: " + ", ".join(f"{c} {v:,.0f}" for c, v in rpc.items()))
    if mk is not None:
        m = mk[(mk.case == "central") & (mk.within == "")].groupby("material").t_2026_2050.sum()
        print("\ncentral tonnes 2026-2050 (parts of other rows left out)\n" + m.sort_values(ascending=False).round(0).to_string())
    print(f"\nwrote {out} ({len(df)} rows)")


if __name__ == "__main__":
    main()
