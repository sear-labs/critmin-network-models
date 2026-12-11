"""The Texas retirement forecast (critmin_net.retire, tool #6): the books balance, survival is conditional on being in
service in 2025, planned retirements are honoured, the cases are ordered, and the CEM's buildout enters by vintage.
No solver needed."""
import math

import pandas as pd
import pytest

from critmin_net import network as N
from critmin_net import retire as RT

SPEC = {"mean": 25.0, "shape": 3.0}


def test_survival_is_one_minus_retire_share():
    for spec in (SPEC, {"scale": 30.0, "shape": 5.3759}):
        for age in (1, 5, 25, 60):
            assert RT.survival(spec, age) == pytest.approx(1 - sum(N.retire_share(spec, a) for a in range(1, age + 1)))


def test_path_conserves_and_conditions_on_age():
    for online in (1990, 2010, 2025, 2031):
        share, left = RT.path(SPEC, online)
        assert sum(share.values()) + left == pytest.approx(1.0)
        assert min(share) == max(RT.START, online) + 1
    share, _ = RT.path(SPEC, 2005)                           # in service at age 20: hazard from age 20 on
    s20, s21 = RT.survival(SPEC, 20), RT.survival(SPEC, 21)
    assert share[2026] == pytest.approx((s20 - s21) / s20)


def test_planned_retirement_takes_what_is_left():
    share, left = RT.path(SPEC, 2000, planned=2030.0)
    assert max(share) == 2030 and left == 0.0
    assert sum(share.values()) == pytest.approx(1.0)
    assert share[2030] == pytest.approx(RT.survival(SPEC, 29) / RT.survival(SPEC, 25))


def test_lifetimes_cover_the_fleet_with_sources():
    t = pd.read_csv(RT.DATA / "lifetimes.csv")
    assert set(RT.fleet().technology) | {"battery"} <= set(t.technology)
    assert t.groupby("technology").case.apply(set).eq(set(RT.CASES)).all()
    assert t.source.notna().all() and (t.source.str.len() > 5).all()
    assert (t.years > 0).all() and (t["shape"] > 0).all() and t.param.isin(["mean", "scale"]).all()


@pytest.fixture(scope="module")
def stock():
    return RT.forecast()


def test_stock_balances(stock):
    units = RT.fleet()
    total = units.mw.sum()
    for case, x in stock.groupby("case"):
        assert x.retired_mw.sum() + x[x.year == RT.END].in_service_mw.sum() == pytest.approx(total, rel=1e-9)
        assert x[x.year == RT.START + 1].in_service_mw.sum() + x[x.year == RT.START + 1].retired_mw.sum() \
            == pytest.approx(total, rel=1e-9)
    mwh = units.mwh.fillna(0).sum()
    x = stock[stock.case == "central"]
    assert x.retired_mwh.sum() + x[x.year == RT.END].in_service_mwh.sum() == pytest.approx(mwh, rel=1e-9)


def test_cases_are_ordered(stock):
    cum = stock.groupby(["technology", "case"]).retired_mw.sum().unstack()
    assert (cum.early >= cum.central - 1e-6).all() and (cum.central >= cum.late - 1e-6).all()


def test_planned_retirements_in_the_fleet_are_honoured():
    u = RT.fleet()
    p = u[u.planned_retirement_year.between(RT.START + 1, RT.END)]
    assert len(p)
    for y, x in p.groupby("planned_retirement_year"):
        df = RT.forecast(units=x, cases=("late",)).groupby("year")[["retired_mw", "in_service_mw"]].sum()
        y = int(y)
        assert df.loc[y - 1].in_service_mw > 0 and df.loc[y].in_service_mw == pytest.approx(0.0, abs=1e-9)
        assert df.loc[y].retired_mw == pytest.approx(df.loc[y - 1].in_service_mw)
        assert df.loc[y + 1:].retired_mw.sum() == 0.0


def test_buildout_enters_by_vintage():
    cem = pd.DataFrame([dict(run_id="t", scenario="t", year=2030, technology="battery_new", zone="COAST",
                             metric="added", value=100.0, unit="MW"),
                        dict(run_id="t", scenario="t", year=2030, technology="battery_new", zone="COAST",
                             metric="energy_added", value=400.0, unit="MWh"),
                        dict(run_id="t", scenario="t", year=2030, technology="load_shed", zone="COAST",
                             metric="added", value=999.0, unit="MW")])
    b = RT.read_buildout(cem)
    assert list(b.technology) == ["battery"] and b.mw.iloc[0] == 100.0 and b.mwh.iloc[0] == 400.0
    df = RT.forecast(units=b.iloc[:0], buildout=b, cases=("central",))
    x = df.set_index("year")
    assert x.loc[2029].in_service_mw == 0.0 and x.loc[2030].in_service_mw == 100.0
    assert x.loc[:2030].retired_mw.sum() == 0.0
    spec = RT.lifetimes()["battery", "central"]
    assert x.loc[2045].in_service_mw == pytest.approx(100.0 * RT.survival(spec, 15))
    assert x.loc[2045].in_service_mwh == pytest.approx(400.0 * RT.survival(spec, 15))
    assert not math.isnan(x.retired_mw.sum())


def test_unknown_technology_refused():
    u = RT.fleet().head(1).assign(technology="fusion")
    with pytest.raises(KeyError):
        RT.forecast(units=u)


# --- transformers (estimated): skipped until their parameters and lifetimes are in the data folder ---

needs_tx = pytest.mark.skipif(not (RT.DATA / "transformers.csv").exists()
                              or not {("tx_power", "central")} <= set(RT.lifetimes()),
                              reason="transformer parameters not frozen yet")

def test_renewal_age_is_a_distribution():
    for held in (0, 5, 30, 70):
        p = RT.renewal_age(SPEC, held)
        assert len(p) == held + 1 and sum(p) == pytest.approx(1.0) and min(p) >= 0
    assert RT.renewal_age(SPEC, 5)[5] == pytest.approx(RT.survival(SPEC, 5))   # young: mostly the original


def test_turnover_balances_and_fills_positions():
    ages = [0.0] * 20 + [100.0]
    n = {y: 100.0 + 2 * (y - RT.START) for y in range(RT.START, RT.END + 1)}
    n[2040] = 50.0                                         # positions cut: some decommissioned
    res = RT.turnover(SPEC, ages, n)
    prev = 100.0
    for y, (fl, dc, ad, ins) in res.items():
        assert ins == pytest.approx(n[y]) and prev - fl - dc + ad == pytest.approx(ins)
        prev = ins
    assert res[2040][1] > 0


@needs_tx
def test_transformers_follow_customers_and_plants():
    t = RT.transformers(cases=("central",))
    P = RT.tx_params()
    d = t[(t.cls == "tx_distribution") & (t.year == RT.START + 1)].in_service_n.sum()
    cust = pd.read_csv(RT.DATA / "ercot_customers_2025.csv").set_index("sector").customers["total"]
    pos = RT.distribution_positions()
    assert d == pytest.approx(pos[RT.START + 1].sum()) and pos[RT.START].sum() == pytest.approx(
        cust / P["customers_per_distribution_transformer"])
    for cls in ("tx_power", "tx_padmount"):
        x = t[t.cls == cls]
        assert (x.retired_n >= 0).all() and x.decommissioned_n.sum() > 0
    gone = RT.fleet()
    gone = gone[gone.planned_retirement_year == 2027]
    g = RT.transformers(cases=("central",), units=gone)
    g = g[g.cls.isin(["tx_power", "tx_padmount"])].groupby("year").in_service_n.sum()
    assert g.loc[2026] > 0 and g.loc[2027] == pytest.approx(0.0, abs=1e-9)


# --- records: nuclear licences, observed retirement ages, county fixes ---

def test_nuclear_retires_at_its_licence():
    u = RT.fleet()
    nuc = u[u.technology == "nuclear"]
    assert nuc.dated.all() and len(nuc) == 4
    df = RT.forecast(units=nuc).groupby(["case", "year"]).retired_mw.sum()
    for case in ("early", "central"):
        x = df.loc[case]
        assert set(x[x > 0].index) == {2047, 2048, 2050} and x.sum() == pytest.approx(nuc[nuc.planned_central <= 2050].mw.sum())
    assert df.loc["late"].sum() == 0.0                    # a subsequent renewal carries all four past 2050


def test_thermal_lifetimes_are_the_observed_ages():
    o, L = RT.observed_ages(), RT.lifetimes()
    for t in ("coal", "gas_steam", "OCGT", "gas_engine", "oil", "hydro", "biomass"):
        assert L[t, "early"]["mean"] == o[t]["p25"] and L[t, "late"]["mean"] == o[t]["p75"]
        assert L[t, "central"]["mean"] == pytest.approx(o[t]["mean"]) and L[t, "central"]["shape"] == pytest.approx(o[t]["shape"])
    assert RT.weibull_shape_for_cv(0.2) == pytest.approx(5.8, abs=0.1)


def test_county_fixes_leave_no_unmatched_zone():
    u = RT.fleet()
    assert not (u.zone == "TX").any() and not u.county.isin(list(RT.COUNTY_FIX)).any()


# --- the CEM's side: pathway steps, its own retirements, hydrogen storage ---

def test_buildout_steps_are_spread_and_h2_is_storage():
    cem = pd.DataFrame([dict(run_id="t", scenario="t", year=y, technology=t, zone="COAST", metric=m, value=v, unit="")
                        for y, t, m, v in ((2032, "solar", "added", 100.0), (2035, "solar", "added", 300.0),
                                           (2035, "h2", "energy_added", 900.0))])
    b = RT.read_buildout(cem)
    s = b[b.technology == "solar"].set_index("online_year").mw
    assert s.to_dict() == {2032: 100.0, 2033: 100.0, 2034: 100.0, 2035: 100.0}
    h = b[b.technology == "h2_storage"]
    assert h.mwh.sum() == pytest.approx(900.0) and (h.mw == 0).all() and set(h.online_year) == {2033, 2034, 2035}
    t = RT.transformers(cases=("central",), units=b.iloc[:0], buildout=h)
    assert t[t.cls.isin(["tx_power", "tx_padmount"])].in_service_n.sum() == 0.0


def test_cem_retirements_take_over_thermal():
    u = RT.fleet()
    coal = u[(u.technology == "coal")].head(2)
    p0, g0, mw0 = int(coal.plant_id.iloc[0]), str(coal.generator_id.iloc[0]), float(coal.mw.iloc[0])
    cem = RT.read_cem_retirements(pd.DataFrame([dict(eia_plant_id=p0, eia_generator_id=g0, year=2030, mw_retired=mw0 / 2)]))
    df = RT.forecast(units=coal, cases=("central",), cem_retired=cem).groupby("year")[["retired_mw", "in_service_mw"]].sum()
    assert df.retired_mw.sum() == pytest.approx(mw0 / 2) and df.loc[2030].retired_mw == pytest.approx(mw0 / 2)
    assert df.loc[2050].in_service_mw == pytest.approx(coal.mw.sum() - mw0 / 2)


# --- wind partial repowering ---

def test_repowering_follows_the_credit_window():
    r = RT.repowering().groupby(["case", "year"]).repowered_mw.sum()
    assert r.loc["late"].sum() == 0.0
    assert r.loc["central"].loc[2029:].sum() == 0.0 and r.loc["central"].loc[2026:2028].min() > 0
    assert r.loc["early"].loc[2030:].sum() == 0.0 and r.loc["early"].sum() > r.loc["central"].sum()


def test_repowering_takes_only_what_is_left():
    u = RT.fleet()
    w = u[(u.technology == "onwind") & (u.online_year == 2012)].head(1)
    mw = float(w.mw.iloc[0])
    r = RT.repowering(units=w, cases=("central",)).set_index("year").repowered_mw
    share, _ = RT.path(RT.lifetimes()["onwind", "central"], 2012, planned=w.planned_central.iloc[0])
    assert r.loc[2026] == pytest.approx(mw * (1 - 0.39) * 0.025 * (1 - share.get(2026, 0.0)))
    assert r.sum() <= mw * (1 - 0.39)


# --- tonnes reaching end of life ---

def test_intensities_have_sources_and_ranges():
    t = RT.intensities()
    assert ((t.low <= t.central + 1e-12) & (t.central <= t.high + 1e-12)).all() and (t.high > 0).all()
    assert t.unit.isin(list(RT.QTY)).all() and (t.source.str.len() > 5).all() and t.url.str.startswith("http").all()
    known = {k for k, _ in RT.lifetimes()}
    assert set(t["item"]) - {"onwind_repower", "solar_module", "ev_pack"} <= known
    assert set(RT.INTENSITY_PROXY.values()) <= set(t["item"])
    c = pd.read_csv(RT.DATA / "battery_chemistry.csv")
    assert c.year.is_monotonic_increasing and c.lfp_share.is_monotonic_increasing and c.lfp_share.between(0, 1).all()


def test_tonnes_are_quantity_times_intensity():
    u = RT.fleet()
    w = u[(u.technology == "onwind") & (u.online_year == 2012)].head(1)
    t = RT.tonnes(cases=("central",), units=w, tx=False, ev=False)
    ret = RT.forecast(units=w, cases=("central",)).retired_mw.sum()
    rep = RT.repowering(units=w, cases=("central",)).repowered_mw.sum()
    I = RT.intensities().set_index(["item", "material"])
    st = t[t.material == "steel"].groupby("item").tonnes.sum()
    assert st["onwind"] == pytest.approx(ret * I.loc[("onwind", "steel"), "central"])
    assert st["onwind_repower"] == pytest.approx(rep * I.loc[("onwind_repower", "steel"), "central"])
    s = u[(u.technology == "solar") & (u.planned_retirement_year.between(2026, 2050))].head(3)
    if len(s):
        ts = RT.tonnes(cases=("central",), units=s, tx=False, ev=False)
        f = RT.forecast(units=s, cases=("central",), by_vintage=True)
        mod = (f.retired_mw * RT.solar_module_factor(f.online_year.to_numpy())).sum()
        assert ts[ts.material == "glass"].tonnes.sum() == pytest.approx(
            mod * RT.solar_dc_ratio(s) * I.loc[("solar_module", "glass"), "central"])
        assert ts[ts.material == "steel"].tonnes.sum() == pytest.approx(
            f.retired_mw.sum() * RT.solar_dc_ratio(s) * I.loc[("solar", "steel"), "central"])


def test_battery_minerals_follow_chemistry_by_vintage():
    u = RT.fleet()
    b = u[u.technology == "battery"]
    f = RT.forecast(units=b, cases=("central",), by_vintage=True)
    t = RT.tonnes(cases=("central",), units=b, tx=False, ev=False)
    cm = RT.cell_minerals()
    s = RT.lfp_share(f.online_year.to_numpy())
    li = (f.retired_mwh * (s * cm.loc["lithium", "LFP"] + (1 - s) * cm.loc["lithium", RT.NMC_STANDIN])).sum()
    assert t[t.material == "lithium"].tonnes.sum() == pytest.approx(li)
    assert (t[t.material == "lithium"].within == "battery_cells").all()
    assert RT.lfp_share(2012) < RT.lfp_share(2024) <= 0.9
    co = t[t.material == "cobalt"].tonnes.sum()
    assert 0 < co < f.retired_mwh.sum() * cm.loc["cobalt", RT.NMC_STANDIN]


# --- the battery network's view ---

def test_network_eol_is_the_storage_mwh_by_chemistry():
    u = RT.fleet()
    b = u[u.technology == "battery"]
    f = RT.forecast(units=b, cases=("central",), by_vintage=True)
    e = RT.network_eol(retired=f)
    assert e.gwh.sum() == pytest.approx(f.retired_mwh.sum() / 1000.0)
    assert set(e.chemistry) <= {"lfp", "nmc_hi", "nmc_lo"} and set(e.use) == {"storage"}
    lfp = (f.retired_mwh * RT.lfp_share(f.online_year.to_numpy())).sum() / 1000.0
    assert e[e.chemistry == "lfp"].gwh.sum() == pytest.approx(lfp)


def test_network_check_compares_with_the_networks_us_retirements():
    from critmin_net import battery as B
    spec = B.LIFECYCLE["life"]["storage"]
    e = RT.network_eol(cases=("central",), life={("battery", "central"): spec})
    c = RT.network_check(e).set_index("year")
    assert c.index.max() == 2040 and (c.us_gwh > 0).all()
    # at the network's own storage life, Texas's share of US retirements to 2030 is near its share of US storage
    # placed in 2023-2025 (EIA-860 against the network's IEA-based US demand)
    assert 0.05 < c.loc[2026:2030].texas_share.mean() < 0.25



# --- solar module mass by install year ---

def test_solar_module_mass_follows_efficiency_and_thin_film():
    m = pd.read_csv(RT.DATA / "solar_module_mass.csv")
    f = pd.read_csv(RT.DATA / "solar_thin_film_share.csv")
    c24, t24 = m.set_index("year").loc[2024, ["csi_t_per_mw", "cdte_t_per_mw"]]
    tf = f.set_index("year").thin_film_share[2024]
    assert RT.solar_module_mass(2024) == pytest.approx((1 - tf) * c24 + tf * t24)
    assert RT.solar_module_mass(2030) == pytest.approx(RT.solar_module_mass(2024))
    assert RT.solar_module_factor(2024) == pytest.approx(RT.solar_module_mass(2024) / c24)
    assert RT.solar_module_mass(2010) > RT.solar_module_mass(2020) > RT.solar_module_mass(2024)
    assert m.csi_t_per_mw.is_monotonic_decreasing


# --- EV battery packs ---

def test_ev_vintages_take_the_stock_and_aeo_sales():
    v = RT.ev_vintages("CB2026")
    st = pd.read_csv(RT.DATA / "ev_stock_by_model_year.csv")
    stock = v[v.source == "stock"]
    assert stock[stock.drivetrain == "BEV"].vehicles.sum() == st.bev.sum()
    a = pd.read_csv(RT.DATA / "ev_sales_aeo2026_wsc.csv")
    a = a[(a.case == "CB2026") & (a.drivetrain == "BEV")].set_index("year").wsc_sales_thousand
    sales = v[(v.source == "sales") & (v.drivetrain == "BEV")].set_index("model_year").vehicles
    assert sales[2030] == pytest.approx(1000 * a[2030] * RT.TX_SHARE_OF_WSC["BEV"])
    assert sales[2026] == pytest.approx(1000 * a[2026] * RT.TX_SHARE_OF_WSC["BEV"] - st.loc[st.model_year > 2025, "bev"].sum())
    assert set(v[v.model_year >= 2025].kwh) <= {85.0, 15.0}
    with pytest.raises(KeyError):
        RT.ev_vintages("NOPE")


def test_ev_packs_balance_and_follow_chemistry():
    e = RT.ev_packs(cases=("central",))
    v = RT.ev_vintages()
    end = e[e.year == RT.END]
    assert e.retired_n.sum() + end.in_service_n.sum() == pytest.approx(v.vehicles.sum(), rel=1e-9)
    gwh = (v.vehicles * v.kwh).sum() / 1e6
    assert e.retired_gwh.sum() + end.in_service_gwh.sum() == pytest.approx(gwh, rel=1e-9)
    assert set(e.chemistry) <= {"lfp", "nmc_hi", "nmc_lo"}
    t = RT.tonnes(cases=("central",), units=RT.fleet().iloc[:0], tx=False, ev=e)
    cm = RT.cell_minerals()
    by = e.groupby("chemistry").retired_gwh.sum()
    icct = {"lfp": "LFP", "nmc_hi": "NMC811", "nmc_lo": "NMC532"}
    li = sum(g * 1000 * cm.loc["lithium", icct[c]] for c, g in by.items())
    x = t[(t["item"] == "ev_pack") & (t.material == "lithium")]
    assert x.tonnes.sum() == pytest.approx(li) and (x.within == "battery_modules").all() and (x.zone == "TEXAS").all()
    n = RT.network_eol(retired=RT.forecast(units=RT.fleet().iloc[:0], cases=("central",), by_vintage=True), ev=e)
    assert n[n.use == "ev"].gwh.sum() == pytest.approx(e.retired_gwh.sum())
