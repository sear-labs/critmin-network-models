"""Texas fleet retirement forecast (tool #6): when ERCOT's generators and storage reach physical end of life, by year,
county, weather zone and technology, to 2050, in an early, a central and a late case.

    from critmin_net import retire as RT
    df = RT.forecast()                                        # the EIA-860 2025 stock, all three cases
    df = RT.forecast(buildout=RT.read_buildout("cem_export.csv"))   # with what the CEM builds layered on

Each unit retires by a Weibull lifetime (`network.retire_share`'s {'mean', 'shape'} or {'scale', 'shape'}
forms), counted from its online year and **conditional on its being in service at the end of 2025**: a 1998 wind
farm still running has outlived the early part of its distribution, so its retirements come from the hazard at its
age, not from the start. A planned retirement year from EIA-860 is honoured: what is still in service then retires
that year. Amounts are expected values (MW and MWh, fractional), so a 200 MW plant spreads its retirement over the
years its lifetime allows. That is right for material flows (recycling inflow) and wrong for a single plant's date.

Lifetimes are in `data/texas_fleet/lifetimes.csv`, one row per technology and case, each naming its source; `life=`
overrides any of them, as a scenario knob. The lifetime is the knob, and the shape stays as published or derived. The
lifetimes are physical end of life (decommissioning, or full repowering, which removes the same equipment). Two things
are not modelled in v0.1:

- **Partial repowering of wind** (new blades and nacelles on old towers, common in Texas after about ten years
  because it renews the production tax credit). It sends blades to waste long before the plant retires. It needs a
  repowering share by vintage, not a lifetime.
- **Economic retirement of thermal plants.** Gas, coal and oil plants close when they stop paying, which the CEM
  decides (its export's `retired` rows). Their rows here are age-based only and marked so in the lifetimes file.

The CEM's buildout (`read_buildout`) is layered on by vintage and zone: a unit built in year v starts its lifetime in
v, unconditioned, and has no county (the CEM works by zone).
"""
import math

import numpy as np
import pandas as pd

from . import network as N

DATA = N.RAW / "texas_fleet"
CASES = ("early", "central", "late")
START, END = 2025, 2050
NOT_EQUIPMENT = {"load_shed", "demand-response"}            # CEM technologies that are not physical plant
CEM_NAMES = {"battery_new": "battery", "h2": "h2_storage"}  # CEM buildout name -> technology here; h2 is the energy
#                                                            layer's statewide hydrogen Store (MWh), not an electrolyser
THERMAL = ("CCGT", "OCGT", "gas_steam", "gas_engine", "coal", "oil", "biomass")   # retired by the CEM on economics


def lifetimes():
    """{(technology, case): {'mean' or 'scale': years, 'shape': k}} from lifetimes.csv (IRENA's PV lifetimes are
    Weibull scales, the rest means)."""
    t = pd.read_csv(DATA / "lifetimes.csv")
    return {(r.technology, r.case): {r.param: float(r.years), "shape": float(r.shape)} for r in t.itertuples()}


# EIA-860 county names the county table does not hold, corrected at load (the frozen file is unchanged):
# Mozart Wind Farm is listed in "Kent & Stonewall" (it straddles the line; Stonewall is in WEST), and Kiamichi Energy
# Facility is in Pittsburg County, Oklahoma, an out-of-state plant in ERCOT's balancing authority.
COUNTY_FIX = {"Kent & Stonewall": ("Stonewall", "WEST"), "Pittsburg": ("Pittsburg (OK)", "OUT_OF_STATE")}


def licences():
    """{(plant_id, generator_id): {case: retirement year}} for nuclear units: their NRC licence expiry in the early
    and central cases, and a subsequent 20-year renewal in the late case (none applied for as of 2026-12-01)."""
    t = pd.read_csv(DATA / "nuclear_licences.csv", dtype={"generator_id": str})
    return {(int(r.plant_id), str(r.generator_id)): {"early": int(r.licence_expiry_year), "central": int(r.licence_expiry_year),
                                                    "late": int(r.slr_expiry_year)} for r in t.itertuples()}


def fleet():
    """ERCOT's operable generators and storage, EIA-860 2025 (one row per generator), with COUNTY_FIX applied and the
    planned retirement year per case (`planned_<case>`; nuclear units at their licence dates). `dated` marks a unit that
    retires only on its date, with no age hazard (a nuclear licence, or a CEM retirement, see apply_cem_retirements)."""
    u = pd.read_csv(DATA / "eia860_2025_ercot_units.csv", dtype={"generator_id": str})
    for bad, (county, zone) in COUNTY_FIX.items():
        m = u.county == bad
        u.loc[m, "county"], u.loc[m, "zone"] = county, zone
    lic = licences()
    u["dated"] = [(int(p), str(g)) in lic for p, g in zip(u.plant_id, u.generator_id)]
    for c in CASES:
        u[f"planned_{c}"] = [lic[int(p), str(g)][c] if (int(p), str(g)) in lic else y
                             for p, g, y in zip(u.plant_id, u.generator_id, u.planned_retirement_year)]
    return u


def _prep(u):
    """Fill the columns forecast() and transformers() group by, for frames that lack them (buildouts, test frames)."""
    u = u.assign(county=u.county.fillna(""), zone=u.zone.fillna(""), mwh=u.mwh.fillna(0.0))
    if "dated" not in u:
        u["dated"] = False
    for c in CASES:
        if f"planned_{c}" not in u:
            u[f"planned_{c}"] = u.planned_retirement_year
    return u


GROUP = ["technology", "zone", "county", "online_year", "dated"] + [f"planned_{c}" for c in CASES]


def _h(spec, age):
    """Cumulative hazard of the Weibull at this age: survival = exp(-h)."""
    if spec is None or age <= 0:                   # None: no hazard (a unit that retires only on its date)
        return 0.0
    k = float(spec["shape"])
    lam = float(spec["scale"]) if "scale" in spec else float(spec["mean"]) / math.gamma(1.0 + 1.0 / k)
    return (age / lam) ** k


def survival(spec, age):
    """Share of what is placed that is still in service `age` years after its online year (1 - retire_share summed)."""
    return math.exp(-_h(spec, age))


def path(spec, online, start=START, end=END, planned=None):
    """{year: share retiring that year} for start < year <= end, and the share in service at the end of `end`, for
    a unit placed in `online` and in service at the end of max(start, online). A planned retirement year retires what
    is left in that year (or the year after `start`, if it is already past)."""
    c = max(start, online)
    h0 = _h(spec, c - online)
    p = None if planned is None or (isinstance(planned, float) and math.isnan(planned)) else max(int(planned), c + 1)
    out, left = {}, 1.0
    for y in range(c + 1, end + 1):
        if p is not None and y == p:
            out[y], left = left, 0.0
            break
        s = math.exp(-(_h(spec, y - online) - h0))
        out[y], left = left - s, s
    return out, left


def read_buildout(path_or_df, skip=(), spread=True):
    """What the CEM builds, from its export's long format (run_id, scenario, year, technology, zone, metric, value,
    unit): `added` rows (MW) and `energy_added` rows (MWh, storage) as units. Returns a frame in fleet()'s columns
    (technology, zone, county empty, online_year, mw, mwh); CEM names are mapped (battery_new to battery, h2 to
    h2_storage) and technologies that are not plant (load shedding, demand response) are left out, as are those in
    `skip`. The CEM's pathway steps are yearly to 2032 and then five-yearly, a step's build being the whole step's:
    with `spread`, a step's build is spread evenly over the years since the previous step (2033-2035 for 2035), so
    vintages are annual; the first step stays in its own year."""
    d = path_or_df if isinstance(path_or_df, pd.DataFrame) else pd.read_csv(path_or_df)
    d = d[d.metric.isin(["added", "energy_added"]) & ~d.technology.isin(NOT_EQUIPMENT | set(skip))].copy()
    d["technology"] = d.technology.replace(CEM_NAMES)
    w = d.pivot_table(index=["technology", "zone", "year"], columns="metric", values="value", aggfunc="sum").reset_index()
    w = w.rename(columns={"year": "online_year", "added": "mw", "energy_added": "mwh"})
    for c in ("mw", "mwh"):
        w[c] = w[c].fillna(0.0) if c in w else 0.0
    if spread:
        steps = sorted(d.year.unique())
        prev = {y: (steps[i - 1] if i else y - 1) for i, y in enumerate(steps)}
        parts = []
        for r in w.itertuples(index=False):
            ys = list(range(int(prev[r.online_year]) + 1, int(r.online_year) + 1))
            for y in ys:
                parts.append(dict(technology=r.technology, zone=r.zone, online_year=y, mw=r.mw / len(ys), mwh=r.mwh / len(ys)))
        w = pd.DataFrame(parts, columns=["technology", "zone", "online_year", "mw", "mwh"])
    w["county"], w["planned_retirement_year"] = "", float("nan")
    return w[["technology", "zone", "county", "online_year", "mw", "mwh", "planned_retirement_year"]]


def read_cem_retirements(path_or_df):
    """The CEM's own retirements, per unit (export_supply_chain.py's <out>_retired_units.csv: run_id, scenario, year,
    component, name, technology, zone, eia_plant_id, eia_generator_id, mw_retired). Returns plant_id, generator_id,
    year, mw_retired; a retirement can be partial."""
    d = path_or_df if isinstance(path_or_df, pd.DataFrame) else pd.read_csv(path_or_df, dtype={"eia_generator_id": str})
    d = d.rename(columns={"eia_plant_id": "plant_id", "eia_generator_id": "generator_id"})
    d["plant_id"], d["generator_id"] = d.plant_id.astype(int), d.generator_id.astype(str)
    return d.groupby(["plant_id", "generator_id", "year"], as_index=False).mw_retired.sum()


def apply_cem_retirements(units, cem):
    """The stock with the CEM deciding when thermal units retire: each unit the CEM retires is split into the pieces it
    retires (dated to that year) and the rest, and every thermal unit (THERMAL) then retires only on a date, with no
    age hazard: what the CEM keeps stays in service to the end. Nuclear keeps its licence date unless the CEM retires
    it sooner; wind, solar, storage, hydro and the rest keep their lifetimes (the CEM does not retire them)."""
    u = units.copy()
    rows = []
    cem = cem.copy()
    for r in u.itertuples(index=False):
        d = r._asdict()
        mine = cem[(cem.plant_id == int(r.plant_id)) & (cem.generator_id == str(r.generator_id))]
        thermal = r.technology in THERMAL
        left = float(r.mw)
        for c in mine.sort_values("year").itertuples(index=False):
            take = min(left, float(c.mw_retired))
            if take <= 0:
                continue
            piece = dict(d, mw=take, mwh=(r.mwh or 0.0) * take / r.mw if r.mw else 0.0, dated=True)
            for case in CASES:
                piece[f"planned_{case}"] = int(c.year)
            rows.append(piece)
            left -= take
        if left > 1e-9:
            rest = dict(d, mw=left, mwh=(r.mwh or 0.0) * left / r.mw if r.mw else 0.0)
            if thermal:
                rest["dated"] = True
                for case in CASES:
                    rest[f"planned_{case}"] = float("nan")
            rows.append(rest)
    return pd.DataFrame(rows, columns=u.columns)


def forecast(cases=CASES, start=START, end=END, life=None, units=None, buildout=None, by_vintage=False, cem_retired=None):
    """Retirements and what remains in service, by case, year, technology, zone, county and source.

    Returns a long frame: case, year (start+1 .. end), technology, zone, county, source ("stock" or "buildout"),
    retired_mw, retired_mwh (in that year), in_service_mw, in_service_mwh (at the end of that year).
    `life` overrides lifetimes() entry by entry ({(technology, case): {'mean', 'shape'}}). `units` replaces the
    EIA-860 stock (same columns as fleet()). Technologies without a lifetime raise, so nothing is dropped quietly.
    `by_vintage` adds online_year to the keys (material per MW depends on when a unit was built). `cem_retired`
    (read_cem_retirements) hands thermal retirement to the CEM (apply_cem_retirements)."""
    L = lifetimes() | (life or {})
    stock = fleet() if units is None else units
    if cem_retired is not None:
        stock = apply_cem_retirements(_prep(stock), cem_retired)
    parts = [("stock", stock)]
    if buildout is not None:
        parts.append(("buildout", buildout))
    keys = ["case", "year", "technology", "zone", "county", "source"] + (["online_year"] if by_vintage else [])
    rows = {}
    for source, u in parts:
        if not len(u):
            continue
        u = _prep(u)
        missing = sorted({(t, c) for t in u.technology.unique() for c in cases} - set(L))
        if missing:
            raise KeyError(f"no lifetime for {missing}")
        g = u.groupby(GROUP, dropna=False)
        for key, x in g[["mw", "mwh"]].sum().iterrows():
            k = dict(zip(GROUP, key))
            tech, zone, county, online = k["technology"], k["zone"], k["county"], k["online_year"]
            for case in cases:
                spec = None if k["dated"] else L[tech, case]
                share, _ = path(spec, int(online), start, end, k[f"planned_{case}"])
                cum = 0.0
                for y in range(start + 1, end + 1):
                    r = share.get(y, 0.0)
                    cum += r
                    alive_y = 0.0 if y < online else max(0.0, 1.0 - cum)     # built later: not yet in service
                    kk = (case, y, tech, zone, county, source) + ((int(online),) if by_vintage else ())
                    a = rows.setdefault(kk, [0.0, 0.0, 0.0, 0.0])
                    a[0] += r * x.mw; a[1] += r * x.mwh
                    a[2] += alive_y * x.mw; a[3] += alive_y * x.mwh
    out = pd.DataFrame([k + tuple(v) for k, v in rows.items()],
                       columns=keys + ["retired_mw", "retired_mwh", "in_service_mw", "in_service_mwh"])
    return out.sort_values(keys).reset_index(drop=True)


# --- transformers (estimated) ------------------------------------------------------------------------------------
#
# Three classes, each a stock of positions whose transformers fail by their own Weibull and are replaced, and which
# are removed when what they serve goes:
#   tx_distribution  pole and pad-mount distribution transformers: customers (EIA-861 2025, ERCOT) shared out to counties
#                    by population (Texas Demographic Center, vintage 2024), divided by customers per transformer, and
#                    grown with each county's projected population
#   tx_power         generator step-up and main power transformers at the fleet's plants (one per generator, or per
#                    collector substation for wind, solar and storage), removed when the plant retires
#   tx_padmount      the pad-mount transformers inside wind, solar and storage plants (one per turbine or inverter
#                    block), removed when the plant retires
#   tx_substation    transformers at transmission substations (69 kV and up): HIFLD's in-service Texas substations x
#                    ERCOT's share of Texas load x transformers per substation (AEP Texas's FERC Form 1), held constant
# Parameters, each with its source, are in data/texas_fleet/transformers.csv; lifetimes in lifetimes.csv.

TX_CLASSES = ("tx_distribution", "tx_substation", "tx_power", "tx_padmount")
POP_SCENARIOS = ("Low", "Mid", "High")


def tx_params():
    """{key: value} from transformers.csv."""
    t = pd.read_csv(DATA / "transformers.csv")
    return dict(zip(t.key, t.value.astype(float)))


def _survival_array(spec, n):
    return [survival(spec, a) for a in range(n + 1)]


def renewal_age(spec, held):
    """Age distribution (shares, index = age) of the transformer now in a position held for `held` years, where each
    failure is replaced at once by a new one (a discrete renewal process): the original survives with S(held), and
    a replacement made `j` years ago and still in place contributes m(j) S(held - j), m being the renewal density."""
    held = int(held)
    S = _survival_array(spec, held + 1)
    f = [0.0] + [S[t - 1] - S[t] for t in range(1, held + 1)]
    m = [0.0] * (held + 1)
    for t in range(1, held + 1):
        m[t] = f[t] + sum(m[s] * f[t - s] for s in range(1, t))
    p = [0.0] * (held + 1)
    p[held] = S[held]
    for a in range(held):
        p[a] = m[held - a] * S[a]
    return p


def turnover(spec, ages, n_path, start=START, end=END):
    """Stock turnover for one class of positions: `ages` is the count in service by age at the end of `start`,
    `n_path` {year: positions to fill at the end of that year}. Each year every unit ages, fails with its Weibull
    hazard, and the survivors are cut back pro rata if positions have gone (decommissioned) or topped up with new units
    if positions are open (replacements and growth). Returns {year: (failed, decommissioned, added, in_service)}."""
    v = list(map(float, ages))
    out = {}
    for y in range(start + 1, end + 1):
        v = [0.0] + v
        failed = 0.0
        for a in range(1, len(v)):
            if v[a]:
                q = 1.0 - math.exp(-(_h(spec, a) - _h(spec, a - 1)))
                failed += v[a] * q
                v[a] *= 1.0 - q
        tot, target = sum(v), max(0.0, float(n_path.get(y, 0.0)))
        dec = max(0.0, tot - target)
        if dec > 0:
            v = [x * target / tot for x in v]
        add = max(0.0, target - sum(v))
        v[0] += add
        out[y] = (failed, dec, add, sum(v))
    return out


def _interp_pop(scenario):
    p = pd.read_json(DATA / f"tdc_v2024_county_totals_{scenario}.json")
    p = p.set_index("Name")[[f"Pop{y}" for y in (2020, 2030, 2040, 2050, 2060)]]
    p.columns = [2020, 2030, 2040, 2050, 2060]
    return p.reindex(columns=range(2020, 2061)).interpolate(axis=1)


def distribution_positions(scenario="Mid", start=START, end=END):
    """Distribution transformer positions by county and year: ERCOT's customers in 2025 shared out by each ERCOT
    county's population, over customers per transformer, then grown with the county's projected population."""
    P = tx_params()
    cz = pd.read_csv(DATA / "county_weather_zone.csv")
    cz["name"] = cz.county_name.str.replace(" County", "", regex=False)
    pop = _interp_pop(scenario).loc[cz.name, list(range(start, end + 1))]
    cust = pd.read_csv(DATA / "ercot_customers_2025.csv").set_index("sector").customers["total"]
    per = cust / pop[start].sum() / P["customers_per_distribution_transformer"]
    n = pop * per
    n.index = pd.MultiIndex.from_arrays([cz.name, cz.zone], names=["county", "zone"])
    return n


def _position_ages(spec, growth, held_max):
    """Age distribution of a stock of positions that grew at `growth` a year before the start, each renewed on
    failure: positions held for A years weigh (1 + growth)^-A, A = 0 .. held_max."""
    w = [(1.0 + growth) ** -A for A in range(held_max + 1)]
    tot = sum(w)
    ages = [0.0] * (held_max + 1)
    for A, wa in enumerate(w):
        for a, p in enumerate(renewal_age(spec, A)):
            ages[a] += wa / tot * p
    return ages


def plant_transformers(units):
    """Transformers per fleet row: (n_power, mva_power, n_padmount, mva_padmount). One step-up transformer per
    generator at thermal and hydro plants, except reciprocating engines and small oil units, which share one per
    block of engines (plant MVA over the block size, at least one per plant); for wind, solar and storage, main power
    transformers at the collector substation (plant MVA over the unit size, at least one per plant, shared over the
    plant's rows by MW) and one pad-mount per turbine (EIA-860's count) or per inverter block."""
    P = tx_params()
    pf = P["power_factor"]
    u = units.copy()
    ibr = u.technology.isin(["onwind", "solar", "battery"])
    plant_mw = u.groupby("plant_id").mw.transform("sum") if "plant_id" in u else u.mw
    n_mpt = (plant_mw / pf / P["main_power_transformer_mva"]).clip(lower=1.0).round().clip(lower=1.0)
    u["n_power"] = (u.mw > 0).astype(float)                # storage sized only in MWh (hydrogen) has no step-up here
    u.loc[ibr, "n_power"] = n_mpt[ibr] * u.mw[ibr] / plant_mw[ibr].where(plant_mw[ibr] > 0, 1.0)
    eng = u.technology.isin(["gas_engine", "oil"])
    n_blk = (plant_mw / pf / P["engine_block_mva"]).round().clip(lower=1.0)
    u.loc[eng, "n_power"] = n_blk[eng] * u.mw[eng] / plant_mw[eng].where(plant_mw[eng] > 0, 1.0)
    u["mva_power"] = u.mw / pf
    block = u.technology.map({"solar": P["solar_block_mw"], "battery": P["battery_block_mw"]})
    turb = u.get("wind_turbines", pd.Series(float("nan"), index=u.index))
    wind_n = turb.where(turb.notna() & (turb > 0), u.mw / P["wind_turbine_mw_default"])
    u["n_padmount"] = 0.0
    u.loc[u.technology == "onwind", "n_padmount"] = wind_n[u.technology == "onwind"]
    sb = u.technology.isin(["solar", "battery"])
    u.loc[sb, "n_padmount"] = (u.mw[sb] / block[sb])
    u["mva_padmount"] = 0.0
    u.loc[ibr, "mva_padmount"] = u.mw[ibr] / pf
    return u


def transformers(cases=CASES, start=START, end=END, scenario="Mid", life=None, units=None, buildout=None,
                 held_max=80, cem_retired=None):
    """Transformer retirements (estimated), by case, year, class, host technology, zone, county and source.

    Returns a long frame: case, year, cls, technology (the host: a plant technology, or "distribution"), zone, county,
    source, failed_n, decommissioned_n, retired_n (= failed + decommissioned), added_n, in_service_n, and the same
    in MVA (count x the class's average size). A plant case and a transformer case are paired (early with early).
    `scenario` is the population projection for distribution (Low, Mid, High)."""
    L = lifetimes() | (life or {})
    P = tx_params()
    growth = P["customer_growth_before_2025"]
    rows = []

    def emit(case, cls, tech, zone, county, source, res, mva_each):
        for y, (fl, dc, ad, ins) in res.items():
            rows.append((case, y, cls, tech, zone, county, source, fl, dc, fl + dc, ad, ins,
                         (fl + dc) * mva_each, ins * mva_each))

    # distribution
    n = distribution_positions(scenario, start, end)
    kva = P["distribution_transformer_kva"] / 1000.0
    for case in cases:
        spec = L["tx_distribution", case]
        ages0 = _position_ages(spec, growth, held_max)
        for (county, zone), row in n.iterrows():
            res = turnover(spec, [a * row[start] for a in ages0], row.to_dict(), start, end)
            emit(case, "tx_distribution", "distribution", zone, county, "stock", res, kva)

    # transmission substations: a constant stock of positions (no public projection of new substations), by zone
    # unknown, so reported as ERCOT-wide; ages from the same renewal model at the customers' past growth
    n_sub = P["texas_substations_ge69kv"] * P["ercot_share_of_texas_load"] * P["transformers_per_substation"]
    for case in cases:
        spec = L["tx_substation", case]
        ages0 = _position_ages(spec, growth, held_max)
        res = turnover(spec, [a * n_sub for a in ages0], {y: n_sub for y in range(start, end + 1)}, start, end)
        emit(case, "tx_substation", "substation", "ERCOT", "", "stock", res, P["substation_transformer_mva"])

    # plants: the stock, and the CEM's buildout if given
    stock = fleet() if units is None else units
    if cem_retired is not None:
        stock = apply_cem_retirements(_prep(stock), cem_retired)
    parts = [("stock", stock)]
    if buildout is not None:
        parts.append(("buildout", buildout))
    for source, u in parts:
        if not len(u):
            continue
        u = plant_transformers(_prep(u))
        agg = u.groupby(GROUP, dropna=False)[["mw", "n_power", "mva_power", "n_padmount", "mva_padmount"]].sum()
        for key, x in agg.iterrows():
            k = dict(zip(GROUP, key))
            tech, zone, county, online = k["technology"], k["zone"], k["county"], int(k["online_year"])
            for case in cases:
                spec = None if k["dated"] else L[tech, case]
                share, _ = path(spec, online, start, end, k[f"planned_{case}"])
                alive, cum = {}, 0.0
                for y in range(start + 1, end + 1):
                    cum += share.get(y, 0.0)
                    alive[y] = 0.0 if y < online else max(0.0, 1.0 - cum)
                for cls, nn, mva in (("tx_power", x.n_power, x.mva_power), ("tx_padmount", x.n_padmount, x.mva_padmount)):
                    if nn <= 0:
                        continue
                    spec = L[cls, case]
                    ages0 = [a * nn for a in renewal_age(spec, start - online)] if online <= start else []
                    res = turnover(spec, ages0, {y: nn * s for y, s in alive.items()}, start, end)
                    emit(case, cls, tech, zone, county, source, res, mva / nn)
    cols = ["case", "year", "cls", "technology", "zone", "county", "source", "failed_n", "decommissioned_n", "retired_n",
            "added_n", "in_service_n", "retired_mva", "in_service_mva"]
    out = pd.DataFrame(rows, columns=cols)
    keys = cols[:7]
    return out.groupby(keys, as_index=False).sum().sort_values(keys).reset_index(drop=True)


# --- observed retirement ages (EIA-860) ------------------------------------------------------------------------
#
# The thermal, hydro and biomass lifetimes in lifetimes.csv come from the ages at which US generators actually retired
# in 2002-2025 (EIA-860 2025, Retired sheet, frozen as eia860_2025_retired_us.csv): early, central and late are the
# capacity-weighted 25th percentile, mean and 75th percentile, and the Weibull shape is the one with the same
# coefficient of variation. Ages at retirement are censored by the fleet still running: a class that is young or has
# rarely retired (combined cycle, nuclear, wind, batteries) reads short, so those classes do not take their lifetimes
# from here (see lifetimes.csv).

EIA_TECH = {"coal": "Conventional Steam Coal", "gas_steam": "Natural Gas Steam Turbine",
            "OCGT": "Natural Gas Fired Combustion Turbine", "gas_engine": "Natural Gas Internal Combustion Engine",
            "oil": "Petroleum Liquids", "hydro": "Conventional Hydroelectric", "biomass": "Wood/Wood Waste Biomass",
            "CCGT": "Natural Gas Fired Combined Cycle"}


def weibull_shape_for_cv(cv):
    """The Weibull shape whose coefficient of variation is cv (bisection on Gamma(1+2/k)/Gamma(1+1/k)^2 - 1)."""
    lo, hi = 0.3, 50.0
    for _ in range(100):
        k = 0.5 * (lo + hi)
        c = math.sqrt(math.gamma(1 + 2 / k) / math.gamma(1 + 1 / k) ** 2 - 1)
        lo, hi = (k, hi) if c > cv else (lo, k)
    return 0.5 * (lo + hi)


def observed_ages(first=2002, last=2025):
    """{technology: dict(n, mw, p25, mean, p75, cv, shape)} of capacity-weighted ages at retirement, US, from EIA-860."""
    r = pd.read_csv(DATA / "eia860_2025_retired_us.csv")
    r = r[r.retirement_year.between(first, last) & (r.retirement_year >= r.online_year) & (r.mw > 0)]
    r = r.assign(age=r.retirement_year - r.online_year)
    out = {}
    for tech, eia in EIA_TECH.items():
        x = r[r.eia_technology == eia].sort_values("age")
        w = x.mw / x.mw.sum()
        mean = float((x.age * w).sum())
        cv = math.sqrt(float(((x.age - mean) ** 2 * w).sum())) / mean
        c = w.cumsum().to_numpy()
        q = {p: int(x.age.to_numpy()[min(len(c) - 1, int((c < p).sum()))]) for p in (0.25, 0.75)}
        out[tech] = dict(n=len(x), mw=float(x.mw.sum()), p25=q[0.25], mean=round(mean, 1), p75=q[0.75], cv=cv,
                         shape=round(weibull_shape_for_cv(cv), 2))
    return out


# --- wind partial repowering -------------------------------------------------------------------------------------
#
# New rotors and drivetrains on existing towers, at ages 8-18, for the production tax credit. Not a retirement: the
# plant runs on, the tower and foundation stay, and blades, hubs and drivetrains go to waste. Rates by case and year,
# the share of each vintage already repowered by 2025, and the age window are in data/texas_fleet/repowering.csv
# (USGS's turbine database for Texas rates and shares; LBNL for ages; P.L. 119-21 and IRS Notice 2025-42 for the end of
# the credit window). The plant's own end of life is unchanged (no life extension: Rand et al. 2026 find its effect
# not yet known), so the components a repowering fits retire with the plant.

def repower_params():
    return pd.read_csv(DATA / "repowering.csv")


def repowering(cases=CASES, start=START, end=END, life=None, units=None):
    """Wind capacity partially repowered, by case, year, zone and county (expected MW and turbines): each year, the
    in-service capacity of a vintage aged within the window and not yet repowered, times the case's rate."""
    L = lifetimes() | (life or {})
    R = repower_params()
    a = R[R.param == "age"].iloc[0]
    amin, amax = int(a["first"]), int(a["last"])
    already = R[R.param == "already"]
    u = (fleet() if units is None else units)
    u = _prep(u[u.technology == "onwind"])
    turb = u.get("wind_turbines", pd.Series(float("nan"), index=u.index))
    u = u.assign(turbines=turb.where(turb > 0, u.mw / tx_params()["wind_turbine_mw_default"]) if len(u) else 0.0)
    rows = {}
    for key, x in u.groupby(GROUP, dropna=False)[["mw", "turbines"]].sum().iterrows():
        k = dict(zip(GROUP, key))
        online = int(k["online_year"])
        sh = already[(already["first"] <= online) & (already["last"] >= online)].value
        left0 = 1.0 - (float(sh.iloc[0]) if len(sh) else 0.0)
        for case in cases:
            rate = {y: 0.0 for y in range(start + 1, end + 1)}
            for r in R[(R.param == "rate") & (R.case == case)].itertuples():
                for y in range(max(int(r.first), start + 1), min(int(r.last), end) + 1):
                    rate[y] = float(r.value)
            share, _ = path(L["onwind", case], online, start, end, k[f"planned_{case}"])
            alive, left = 1.0, left0
            for y in range(start + 1, end + 1):
                alive -= share.get(y, 0.0)
                age = y - online
                rp = left * rate[y] if amin <= age <= amax else 0.0
                left -= rp
                kk = (case, y, k["zone"], k["county"])
                v = rows.setdefault(kk, [0.0, 0.0])
                v[0] += rp * alive * x.mw; v[1] += rp * alive * x.turbines
    out = pd.DataFrame([kk + tuple(v) for kk, v in rows.items()],
                       columns=["case", "year", "zone", "county", "repowered_mw", "repowered_turbines"])
    return out.sort_values(["case", "year", "zone", "county"]).reset_index(drop=True)


# --- tonnes reaching end of life ---------------------------------------------------------------------------------
#
# Material in what retires: plant retirements (forecast, by vintage), wind repowering (blades, hubs and nacelles) and
# transformers, times material intensities per MW, MWh, MVA or unit (data/texas_fleet/material_intensity.csv, each
# row with its source, and low and high from the sources' ranges). Battery cell minerals come from the battery
# network's intensities (battery_2023_2024/material_intensity.csv, ICCT 2024 Table A4, from GREET) by chemistry, with
# the LFP share by vintage interpolated between the global points in data/texas_fleet/battery_chemistry.csv. Rows with
# `within` set are part of another row (lithium within battery_cells): leave them out of mass totals.

INTENSITY_PROXY = {"gas_steam": "coal", "oil": "coal", "biomass": "coal"}   # steam plants: coal's figures, a proxy
NMC_STANDIN = "NMC811"         # the rest of storage is high-nickel, as in the battery network (battery.py, IEA 2023)
QTY = {"t/MW": "mw", "t/MWdc": "mwdc", "t/MWh": "mwh", "t/MVA": "mva", "t/unit": "n"}


def intensities():
    return pd.read_csv(DATA / "material_intensity.csv")


def lfp_share(year):
    c = pd.read_csv(DATA / "battery_chemistry.csv").sort_values("year")
    return np.interp(np.asarray(year, dtype=float), c.year, c.lfp_share)


def cell_minerals():
    """Cell minerals per MWh (= kg per kWh) for LFP, NMC811 and NMC532, from the battery network's intensities."""
    m = pd.read_csv(N.RAW / "battery_2023_2024" / "material_intensity.csv")
    m = m[(m["item"] == "intensity") & m.country_or_region.isna() & m.year.isna()
          & m.chemistry.isin(["LFP", "NMC811", "NMC532"])]
    return m.pivot_table(index="mineral", columns="chemistry", values="value", aggfunc="first").fillna(0.0)


def solar_module_mass(year):
    """Module mass, t per MW DC, of US utility solar installed in `year`: crystalline silicon and thin-film (CdTe) at
    their masses that year (solar_module_mass.csv), weighted by the thin-film share of that year's additions
    (solar_thin_film_share.csv); between the years given, linear; outside them, the nearest."""
    m = pd.read_csv(DATA / "solar_module_mass.csv").sort_values("year")
    f = pd.read_csv(DATA / "solar_thin_film_share.csv").sort_values("year")
    y = np.asarray(year, dtype=float)
    tf = np.interp(y, f.year, f.thin_film_share)
    return (1 - tf) * np.interp(y, m.year, m.csi_t_per_mw) + tf * np.interp(y, m.year, m.cdte_t_per_mw)


def solar_module_factor(year):
    """The module mass of `year`'s solar over the 2024 crystalline-silicon module that solar_module's intensities
    describe (IEA-PVPS T12-33:2026)."""
    m = pd.read_csv(DATA / "solar_module_mass.csv").sort_values("year")
    return solar_module_mass(year) / float(m.csi_t_per_mw.iloc[-1])


def solar_dc_ratio(units=None):
    """MW DC per MW AC of the fleet's solar (EIA-860 nameplate is AC; module mass goes with DC)."""
    u = fleet() if units is None else units
    s = u[(u.technology == "solar") & (u.get("solar_dc_mw", pd.Series(0.0, index=u.index)) > 0)]
    return float(s.solar_dc_mw.sum() / s.mw.sum()) if len(s) else 1.0


def tonnes(cases=CASES, start=START, end=END, life=None, units=None, buildout=None, cem_retired=None, scenario="Mid",
           retired=None, repowered=None, tx=None, ev=None, ev_sales="CB2026"):
    """Tonnes of each material reaching end of life, by case, year, zone, county, item (a technology, onwind_repower,
    solar_module, a transformer class or ev_pack) and material: tonnes_low, tonnes, tonnes_high. Pass `retired`
    (forecast by_vintage), `repowered` (repowering), `tx` (transformers) or `ev` (ev_packs) to reuse frames already
    computed; tx=False or ev=False leaves them out. EV packs are Texas-wide (zone TEXAS, no county)."""
    if retired is None:
        retired = forecast(cases, start, end, life, units, buildout, by_vintage=True, cem_retired=cem_retired)
    if repowered is None:
        repowered = repowering(cases, start, end, life, units)
    if tx is None:
        tx = transformers(cases, start, end, scenario, life, units, buildout, cem_retired=cem_retired)
    if ev is None:
        ev = ev_packs(cases, start, end, ev_sales, life)
    I = intensities()
    dc = solar_dc_ratio(units)
    keys = ["case", "year", "zone", "county"]
    r = retired[retired.retired_mw.abs() + retired.retired_mwh.abs() > 0]
    q = [pd.DataFrame({**{k: r[k] for k in keys}, "item": r.technology.replace(INTENSITY_PROXY),
                       "online_year": r.online_year, "mw": r.retired_mw, "mwdc": r.retired_mw * dc,
                       "mwh": r.retired_mwh, "mva": 0.0, "n": 0.0}),
         pd.DataFrame({**{k: repowered[k] for k in keys}, "item": "onwind_repower", "online_year": 0,
                       "mw": repowered.repowered_mw, "mwdc": 0.0, "mwh": 0.0, "mva": 0.0, "n": 0.0})]
    s = r[r.technology == "solar"]
    if len(s):
        q.append(pd.DataFrame({**{k: s[k] for k in keys}, "item": "solar_module", "online_year": s.online_year, "mw": 0.0,
                               "mwdc": s.retired_mw * dc * solar_module_factor(s.online_year.to_numpy()), "mwh": 0.0,
                               "mva": 0.0, "n": 0.0}))
    if ev is not False and len(ev):
        e = ev.groupby(["case", "year"], as_index=False).retired_gwh.sum()
        q.append(pd.DataFrame({"case": e.case, "year": e.year, "zone": "TEXAS", "county": "", "item": "ev_pack",
                               "online_year": 0, "mw": 0.0, "mwdc": 0.0, "mwh": e.retired_gwh * 1000.0, "mva": 0.0, "n": 0.0}))
    if tx is not False and len(tx):
        q.append(pd.DataFrame({**{k: tx[k] for k in keys}, "item": tx.cls, "online_year": 0, "mw": 0.0, "mwdc": 0.0,
                               "mwh": 0.0, "mva": tx.retired_mva, "n": tx.retired_n}))
    q = pd.concat(q, ignore_index=True)
    q = q.groupby(keys + ["item", "online_year"], as_index=False)[list(QTY.values())].sum()
    x = q.merge(I[["item", "material", "within", "low", "central", "high", "unit"]], on="item")
    amount = x.apply(lambda row: row[QTY[row.unit]], axis=1) if len(x) else pd.Series(dtype=float)
    out = [x[keys + ["item", "material", "within"]].assign(tonnes_low=amount * x.low, tonnes=amount * x.central,
                                                           tonnes_high=amount * x.high)]
    b = q[(q["item"] == "battery") & (q.mwh > 0)]
    if len(b):
        cm = cell_minerals()
        s = lfp_share(b.online_year.to_numpy())
        for mineral, v in cm.iterrows():
            t = b.mwh * (s * v.get("LFP", 0.0) + (1 - s) * v.get(NMC_STANDIN, 0.0))
            out.append(b[keys + ["item"]].assign(material=mineral, within="battery_cells", tonnes_low=t, tonnes=t,
                                                 tonnes_high=t))
    if ev is not False and len(ev):
        cm = cell_minerals()
        e = ev.groupby(["case", "year", "chemistry"], as_index=False).retired_gwh.sum()
        icct = {v: k for k, v in NET_CHEM.items()}
        for mineral, v in cm.iterrows():
            t = e.retired_gwh * 1000.0 * e.chemistry.map(lambda c: v.get(icct[c], 0.0))
            out.append(pd.DataFrame({"case": e.case, "year": e.year, "zone": "TEXAS", "county": "", "item": "ev_pack",
                                     "material": mineral, "within": "battery_modules", "tonnes_low": t, "tonnes": t,
                                     "tonnes_high": t}))
    out = pd.concat(out, ignore_index=True)
    out["within"] = out.within.fillna("")
    out = out.groupby(keys + ["item", "material", "within"], as_index=False)[["tonnes_low", "tonnes", "tonnes_high"]].sum()
    return out[out.tonnes_high > 0].sort_values(keys + ["item", "material"]).reset_index(drop=True)


# --- the battery network's view: Texas packs reaching end of life, in its goods and units ---------------------------
#
# The battery network (horizon) retires its own US placements at battery.LIFECYCLE's lifetimes, and Texas is inside its
# US region, so tool #6 cannot be added to it without counting Texas twice. What it gives the network instead: Texas's
# retiring packs in the network's terms (GWh by end use and chemistry: storage at LFP or high-nickel NMC, as the
# network's storage), and their share of the network's own US retirements, a check on both.

NET_CHEM = {"LFP": "lfp", "NMC811": "nmc_hi", "NMC532": "nmc_lo"}


def network_eol(retired=None, ev=None, cases=CASES, start=START, end=END, life=None, units=None, buildout=None,
                cem_retired=None):
    """GWh of Texas packs reaching end of life, by case, year, use ('storage'; 'ev' when `ev` is given: ev_packs()'s
    frame, or one with case, year, chemistry and gwh) and chemistry (the network's 'lfp', 'nmc_hi', 'nmc_lo')."""
    if retired is None:
        retired = forecast(cases, start, end, life, units, buildout, by_vintage=True, cem_retired=cem_retired)
    b = retired[(retired.technology == "battery") & (retired.retired_mwh > 0)]
    s = lfp_share(b.online_year.to_numpy())
    rows = [b[["case", "year"]].assign(use="storage", chemistry="lfp", gwh=b.retired_mwh.to_numpy() * s / 1000.0),
            b[["case", "year"]].assign(use="storage", chemistry=NET_CHEM[NMC_STANDIN],
                                       gwh=b.retired_mwh.to_numpy() * (1 - s) / 1000.0)]
    if ev is not None and len(ev):
        e = ev.rename(columns={"retired_gwh": "gwh"}).groupby(["case", "year", "chemistry"], as_index=False).gwh.sum()
        rows.append(e.assign(use="ev"))
    out = pd.concat(rows, ignore_index=True)
    return out.groupby(["case", "year", "use", "chemistry"], as_index=False).gwh.sum()


def network_us_retirements(years=range(START + 1, 2041), scenario="STEPS"):
    """The battery network's own US retirements, GWh by year, use and chemistry: its US placements (history and demand
    path, horizon.load) at battery.LIFECYCLE's lifetimes, as the network retires them. Its horizon ends in 2040."""
    from . import battery as B
    from . import horizon as H
    inp = H.load(scenario)
    placed = {}
    for src in ("history", "demand"):
        for (u, c, r, y), v in inp.get(src, {}).items():
            if r == "US" and u in ("storage", "ev"):
                placed[u, c, y] = placed.get((u, c, y), 0.0) + v
    life = B.LIFECYCLE["life"]
    rows = {}
    for (u, c, a), v in placed.items():
        spec = life.get((u, c), life[u])
        for y in years:
            if y > a:
                rows[y, u, c] = rows.get((y, u, c), 0.0) + v * N.retire_share(spec, y - a)
    return pd.DataFrame([(y, u, c, v) for (y, u, c), v in rows.items()], columns=["year", "use", "chemistry", "gwh"])


def network_check(eol, scenario="STEPS"):
    """Texas's share of the network's US retirements, by case, year and use (to 2040, where the horizon ends)."""
    us = network_us_retirements(scenario=scenario).groupby(["year", "use"]).gwh.sum().rename("us_gwh")
    tx = eol.groupby(["case", "year", "use"]).gwh.sum().rename("texas_gwh").reset_index()
    out = tx.merge(us.reset_index(), on=["year", "use"], how="inner")
    return out.assign(texas_share=out.texas_gwh / out.us_gwh.where(out.us_gwh > 0))



# --- electric-vehicle battery packs in Texas ---------------------------------------------------------------------
#
# Light-duty EVs registered in Texas (Atlas EV Hub's copy of the Texas DMV file, by model year, snapshot 2026-06-01) and
# future sales (EIA AEO2026, West South Central, times Texas's share of that division's EVs: AFDC/Experian 2025), each
# vintage retiring at a vehicle survival curve (packs retire with the vehicle: failure replacement is under 0.5% for
# model years 2016 on), times the average pack kWh and the battery chemistry of its model year. Texas-wide, not ERCOT:
# the DMV file is statewide. The snapshot's vehicles are taken as in service at the end of 2025; 2026's sales are AEO's
# less the model-2026 and later vehicles already registered.

TX_SHARE_OF_WSC = {"BEV": 0.863, "PHEV": 0.668}   # Texas / West South Central EV stock, end of 2025 (AFDC/Experian
                                                  # Vehicle Registration Counts by State: TX 387,400 and 79,900 BEV, PHEV)
EV_SALES_CASES = ("CB2026", "ALTTRNP", "HM2026")  # AEO2026 counterfactual baseline, alternative transportation, high growth


def _by_model_year(df, years, cols):
    """For each year, the row of df with the greatest model_year at or before it (the first row before them all)."""
    d = df.sort_values("model_year").reset_index(drop=True)
    i = np.searchsorted(d.model_year.to_numpy(), np.asarray(years), side="right") - 1
    return d.loc[np.clip(i, 0, len(d) - 1), cols].reset_index(drop=True)


def ev_vintages(sales="CB2026", start=START, end=END):
    """Texas light-duty EVs by model year and drivetrain: the registered stock and AEO2026's future sales, with each
    vintage's pack kWh. Columns: model_year, drivetrain, vehicles, kwh, source (stock or sales)."""
    st = pd.read_csv(DATA / "ev_stock_by_model_year.csv")
    rows = [(int(r.model_year), dt, float(getattr(r, dt.lower())), "stock") for r in st.itertuples() for dt in ("BEV", "PHEV")]
    a = pd.read_csv(DATA / "ev_sales_aeo2026_wsc.csv")
    a = a[a.case == sales]
    if not len(a):
        raise KeyError(f"no AEO2026 sales case {sales!r}; one of {EV_SALES_CASES}")
    for dt in ("BEV", "PHEV"):
        x = a[a.drivetrain == dt].set_index("year").wsc_sales_thousand
        already = st.loc[st.model_year > start, dt.lower()].sum()
        for y in range(start + 1, end + 1):
            n = 1000.0 * float(x.get(y, x.iloc[-1])) * TX_SHARE_OF_WSC[dt]
            if y == start + 1:
                n = max(0.0, n - already)
            rows.append((y, dt, n, "sales"))
    v = pd.DataFrame(rows, columns=["model_year", "drivetrain", "vehicles", "source"])
    v = v[v.vehicles > 0].reset_index(drop=True)
    k = _by_model_year(pd.read_csv(DATA / "ev_pack_kwh.csv"), v.model_year, ["bev_kwh", "phev_kwh"])
    v["kwh"] = np.where(v.drivetrain == "BEV", k.bev_kwh, k.phev_kwh)
    return v


def ev_packs(cases=CASES, start=START, end=END, sales="CB2026", life=None):
    """Texas EV packs reaching end of life, by case, year, drivetrain, chemistry (the battery network's lfp, nmc_hi,
    nmc_lo) and source: retired_n (vehicles), retired_gwh, in_service_n, in_service_gwh."""
    L = lifetimes() | (life or {})
    v = ev_vintages(sales, start, end)
    ch = _by_model_year(pd.read_csv(DATA / "ev_chemistry.csv"), v.model_year, ["nmc_hi", "nmc_lo", "lfp"])
    rows = {}
    for i, r in v.iterrows():
        for case in cases:
            share, _ = path(L["ev", case], int(r.model_year), start, end)
            cum = 0.0
            for y in range(start + 1, end + 1):
                ret = share.get(y, 0.0)
                cum += ret
                alive = 0.0 if y < r.model_year else max(0.0, 1.0 - cum)
                for c in ("nmc_hi", "nmc_lo", "lfp"):
                    f = float(ch.loc[i, c])
                    if f <= 0:
                        continue
                    kk = (case, y, r.drivetrain, c, r.source)
                    t = rows.setdefault(kk, [0.0, 0.0, 0.0, 0.0])
                    t[0] += ret * r.vehicles * f; t[1] += ret * r.vehicles * f * r.kwh / 1e6
                    t[2] += alive * r.vehicles * f; t[3] += alive * r.vehicles * f * r.kwh / 1e6
    out = pd.DataFrame([kk + tuple(t) for kk, t in rows.items()],
                       columns=["case", "year", "drivetrain", "chemistry", "source", "retired_n", "retired_gwh",
                                "in_service_n", "in_service_gwh"])
    return out.sort_values(["case", "year", "drivetrain", "chemistry", "source"]).reset_index(drop=True)
