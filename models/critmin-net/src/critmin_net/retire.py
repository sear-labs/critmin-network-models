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

import pandas as pd

from . import network as N

DATA = N.RAW / "texas_fleet"
CASES = ("early", "central", "late")
START, END = 2025, 2050
NOT_EQUIPMENT = {"load_shed", "demand-response"}            # CEM technologies that are not physical plant
CEM_NAMES = {"battery_new": "battery"}                     # CEM buildout name -> fleet technology


def lifetimes():
    """{(technology, case): {'mean' or 'scale': years, 'shape': k}} from lifetimes.csv (IRENA's PV lifetimes are
    Weibull scales, the rest means)."""
    t = pd.read_csv(DATA / "lifetimes.csv")
    return {(r.technology, r.case): {r.param: float(r.years), "shape": float(r.shape)} for r in t.itertuples()}


def fleet():
    """ERCOT's operable generators and storage, EIA-860 2025 (one row per generator)."""
    return pd.read_csv(DATA / "eia860_2025_ercot_units.csv")


def _h(spec, age):
    """Cumulative hazard of the Weibull at this age: survival = exp(-h)."""
    if age <= 0:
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


def read_buildout(path_or_df, skip=()):
    """What the CEM builds, from its export's long format (run_id, scenario, year, technology, zone, metric, value,
    unit): `added` rows (MW) and `energy_added` rows (MWh, storage) as units with online year = year. Returns a frame
    in fleet()'s columns (technology, zone, county empty, online_year, mw, mwh); CEM names are mapped (battery_new to
    battery) and technologies that are not plant (load shedding, demand response) are left out, as are those in
    `skip` (say, a CEM technology with no lifetime here yet)."""
    d = path_or_df if isinstance(path_or_df, pd.DataFrame) else pd.read_csv(path_or_df)
    d = d[d.metric.isin(["added", "energy_added"]) & ~d.technology.isin(NOT_EQUIPMENT | set(skip))].copy()
    d["technology"] = d.technology.replace(CEM_NAMES)
    w = d.pivot_table(index=["technology", "zone", "year"], columns="metric", values="value", aggfunc="sum").reset_index()
    w = w.rename(columns={"year": "online_year", "added": "mw", "energy_added": "mwh"})
    for c in ("mw", "mwh"):
        w[c] = w[c].fillna(0.0) if c in w else 0.0
    w["county"], w["planned_retirement_year"] = "", float("nan")
    return w[["technology", "zone", "county", "online_year", "mw", "mwh", "planned_retirement_year"]]


def forecast(cases=CASES, start=START, end=END, life=None, units=None, buildout=None):
    """Retirements and what remains in service, by case, year, technology, zone, county and source.

    Returns a long frame: case, year (start+1 .. end), technology, zone, county, source ("stock" or "buildout"),
    retired_mw, retired_mwh (in that year), in_service_mw, in_service_mwh (at the end of that year).
    `life` overrides lifetimes() entry by entry ({(technology, case): {'mean', 'shape'}}). `units` replaces the
    EIA-860 stock (same columns as fleet()). Technologies without a lifetime raise, so nothing is dropped quietly."""
    L = lifetimes() | (life or {})
    parts = [("stock", fleet() if units is None else units)]
    if buildout is not None:
        parts.append(("buildout", buildout))
    keys = ["case", "year", "technology", "zone", "county", "source"]
    rows = {}
    for source, u in parts:
        u = u.assign(county=u.county.fillna(""), zone=u.zone.fillna(""), mwh=u.mwh.fillna(0.0))
        missing = sorted({(t, c) for t in u.technology.unique() for c in cases} - set(L))
        if missing:
            raise KeyError(f"no lifetime for {missing}")
        g = u.groupby(["technology", "zone", "county", "online_year", "planned_retirement_year"], dropna=False)
        for (tech, zone, county, online, planned), x in g[["mw", "mwh"]].sum().iterrows():
            for case in cases:
                share, _ = path(L[tech, case], int(online), start, end, planned)
                cum = 0.0
                for y in range(start + 1, end + 1):
                    r = share.get(y, 0.0)
                    cum += r
                    alive_y = 0.0 if y < online else max(0.0, 1.0 - cum)     # built later: not yet in service
                    k = (case, y, tech, zone, county, source)
                    a = rows.setdefault(k, [0.0, 0.0, 0.0, 0.0])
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
# Parameters, each with its source, are in data/texas_fleet/transformers.csv; lifetimes in lifetimes.csv. Transmission
# substation transformers (large power transformers away from plants) are not counted: no public Texas count was found.

TX_CLASSES = ("tx_distribution", "tx_power", "tx_padmount")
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
    generator at thermal and hydro plants; for wind, solar and storage, main power transformers at the collector
    substation (plant MVA over the unit size, at least one per plant, shared over the plant's rows by MW) and one
    pad-mount per turbine (EIA-860's count) or per inverter block."""
    P = tx_params()
    pf = P["power_factor"]
    u = units.copy()
    ibr = u.technology.isin(["onwind", "solar", "battery"])
    plant_mw = u.groupby("plant_id").mw.transform("sum") if "plant_id" in u else u.mw
    n_mpt = (plant_mw / pf / P["main_power_transformer_mva"]).clip(lower=1.0).round().clip(lower=1.0)
    u["n_power"] = 1.0
    u.loc[ibr, "n_power"] = n_mpt[ibr] * u.mw[ibr] / plant_mw[ibr].where(plant_mw[ibr] > 0, 1.0)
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
                 held_max=80):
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

    # plants: the stock, and the CEM's buildout if given
    parts = [("stock", fleet() if units is None else units)]
    if buildout is not None:
        parts.append(("buildout", buildout))
    for source, u in parts:
        u = plant_transformers(u.assign(county=u.county.fillna(""), zone=u.zone.fillna("")))
        g = u.groupby(["technology", "zone", "county", "online_year", "planned_retirement_year"], dropna=False)
        agg = g[["mw", "n_power", "mva_power", "n_padmount", "mva_padmount"]].sum()
        for (tech, zone, county, online, planned), x in agg.iterrows():
            online = int(online)
            for case in cases:
                share, _ = path(L[tech, case], online, start, end, planned)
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
