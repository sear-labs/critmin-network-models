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
    g = g[g.cls != "tx_distribution"].groupby("year").in_service_n.sum()
    assert g.loc[2026] > 0 and g.loc[2027] == pytest.approx(0.0, abs=1e-9)
