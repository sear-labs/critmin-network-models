"""The rare-earths-and-magnets network (critmin_net.ree). PRELIMINARY: these pin the inputs and the network's shape,
not results. The first group needs no solver; the rest solve and are marked solver (a full Gurobi licence)."""
import pytest

from critmin_net import ree as R


@pytest.fixture(scope="module")
def inputs():
    return R.load()


def test_distributions_are_shares(inputs):
    for d, g in inputs["dist"].items():
        assert set(g) == set(R.OXIDES), d
        assert abs(sum(g.values()) - 1) < 1e-9 and min(g.values()) >= 0, d
    assert inputs["dist"]["bastnaesite"]["Dy"] == 0 == inputs["dist"]["bastnaesite"]["Tb"]
    assert inputs["dist"]["ionic_hree"]["Dy"] > 10 * inputs["dist"]["bayan_obo"]["Dy"]


def test_oxide_factors():
    """Element mass per oxide mass, from atomic weights: Nd2O3 is 85.7% Nd, CeO2 81.4% Ce."""
    assert abs(R.OXIDE['Nd'] - 0.857) < 0.002 and abs(R.OXIDE['Ce'] - 0.814) < 0.002


def test_mine_output_is_usgs(inputs):
    """USGS MCS 2025 (2023) and MCS 2026 (2024), kt REO; Myanmar its own region."""
    m = inputs["mine_reg"]
    assert m['CHN', 2023] == 255 and m['CHN', 2024] == 270 and m['MMR', 2024] == 27
    assert 370 < sum(m[r, 2023] for r in R.REGIONS) < 380


def test_shares_and_splits(inputs):
    assert abs(sum(inputs["rshare"].values()) - 1) < 1e-9 and inputs["rshare"]["MMR"] == 0
    for g, s in inputs["split"].items():
        assert set(s) == set(R.METALS) and abs(sum(s.values()) - 1) < 1e-9, g


def test_outlook_grows_by_the_iea(inputs):
    """The source's 2024 magnets, grown by IEA's end-use demand: 2030 over 2024 is IEA's ratio for each grade."""
    o = R.outlook(inputs, 'STEPS')
    c = R._read("demand.csv")
    base = inputs["magnets"][R.DEMAND_SOURCE]
    for g, i24 in dict(ev='C43', wind='C50', other='C57').items():
        assert o[g, 2024] == base[g, 2024]
        assert abs(o[g, 2030] / o[g, 2024] - R._num(c, R.OUTLOOK['STEPS'][g][0]) / R._num(c, i24)) < 1e-9


def test_demand_is_read_into_magnet_making(inputs):
    """Both sources are REE going into magnet making, so magnets made are that times (1 - loss); IEA's magnets are
    60% of its Nd+Pr+Dy+Tb total (C259), and the rest is NdPr's direct use. Iluka's figures need less NdPr than USGS's
    ore supplies (the 2023-2024 surplus); IEA's need more in every reading."""
    loss = inputs["magnet_loss"]
    for s in ('iea', 'iluka'):
        for k, v in inputs["into"][s].items():
            assert abs(inputs["magnets"][s][k] - v * (1 - loss)) < 1e-9
    c = R._read("demand.csv")
    tot = sum(R._num(c, i) for i in ('C43', 'C50', 'C57')) / 1000
    assert abs(sum(inputs["into"]['iea'][g, 2024] for g in R.GRADES) - 0.6 * tot) < 1e-9
    assert inputs["direct"]['iea']['NdPr', 2024] > 0 == inputs["direct"]['iluka']['NdPr', 2024]


def test_stock_is_the_observed_surplus(inputs):
    """Each oxide's stock is what the observed mining makes beyond its observed use; on Iluka's demand every one is a
    surplus (2023-2024's stock building). The curves run through the observed years' mean surplus and mean price (MCS
    2026's for 2024), one curve for every year: no year is an anchor."""
    for (o, y), q in inputs["stock"]["iluka"].items():
        assert 0 < q < inputs["made_obs"][o, y], (o, y)
    assert inputs["stock"]["iea"]["NdPr", 2024] < 0
    assert inputs["oxide_price"]["Dy", 2024] == 257 and inputs["oxide_price"]["Tb", 2024] == 812
    q, P = inputs["stock_anchor"]["iluka"]["Dy"]
    assert P == (330 + 257) / 2 and abs(q - sum(inputs["stock"]["iluka"]["Dy", y] for y in R.YEARS) / 2) < 1e-12
    net, params, bkw = R.network(inputs)
    dc = bkw["demand_curve"]
    assert {g[1] for g, r, y in dc} == set(R.STOCKED)
    assert all(v <= inputs["stock_anchor"]["iluka"][g[1]][1] + 1e-9 for (g, r, y), bl in dc.items() for _, v in bl)
    assert dc[('separate', 'Dy'), 'CHN', 2023] == dc[('separate', 'Dy'), 'CHN', 2024]
    assert "demand_curve" not in R.network(inputs, stock=False)[2]


def test_nothing_is_calibrated(inputs):
    """No calibration (Jones, 2026-12-07: never fit to a year): no PMP holds or wedges, no per-year anchors. Each year's
    reported costs are inputs; China's processing cost is the observed years' mean; China's mines are held to their
    quotas and Myanmar's to its output, with no headroom."""
    import inspect
    assert not hasattr(R, "calibrate") and not hasattr(R, "CAL_YEAR")
    assert not {"quad", "lin", "growth"} & set(inspect.signature(R.network).parameters)
    d = R._read("costs_prices_policy.csv")
    fed = inputs["dist"]["mtweld"]["NdPr"] * inputs["sep_rec"] / R.LYNAS_NDPR_SALES
    for y, i in ((2023, 'D39'), (2024, 'D40')):
        cs = inputs["costs"]["crack", y] + inputs["costs"]["separate", y]
        assert abs(cs - (R._num(d, i) * fed - R._num(d, 'D38'))) < 1e-9
    c = inputs["costs_reg"]["crack", "CHN", 2023] + inputs["costs_reg"]["separate", "CHN", 2023]
    assert c == inputs["costs_reg"]["crack", "CHN", 2024] + inputs["costs_reg"]["separate", "CHN", 2024] and 3.5 < c < 4.5
    net, params, bkw = R.network(inputs)
    for y in R.YEARS:
        chn = sum(v[y] for n, v in params["init_cap"].items() if n[0] == 'ree_mine' and n[-1] == 'CHN')
        assert abs(chn - inputs["mine_reg"]['CHN', y]) < 1e-9
        assert abs(params["init_cap"][('ree_mine', 'ionic_hree', 'MMR')][y] - inputs["mine_reg"]['MMR', y]) < 1e-9


def test_observed_targets(inputs):
    o = R.observed(inputs)
    assert o["price"]["NdPr", 2024] == 55 and o["sep_china_share"] == 0.91


# ---- solves -------------------------------------------------------------------------------------------------------

def _full_licence():
    gp = pytest.importorskip("gurobipy")
    try:
        env = gp.Env(empty=True); env.setParam("OutputFlag", 0); env.start()
        m = gp.Model(env=env); x = m.addVars(2100); m.setObjective(x.sum()); m.optimize()
        return True
    except gp.GurobiError:
        return False


@pytest.fixture(scope="module")
def full():
    if not _full_licence():
        pytest.skip("needs a full Gurobi licence")


@pytest.mark.solver
def test_backcast_2023_2024(inputs, full):
    """Nothing calibrated, so every number is a check (scripts/ree_check.py reports them all). These are regression
    guards on what the structure gave on 2026-12-08, not targets: world mine output within 3% of USGS, China's
    separation share within 3 points of IEA's 91%, no magnets short, NdPr falling from 2023 to 2024 as it did, and
    IEA's demand reading leaving NdPr far dearer than observed (the test that tells the two sources apart)."""
    obs = R.observed(inputs)
    o = R.solve(inputs, demand_source='iluka', pad=True)
    assert o["status"] == 2 and not o["unmet"]
    st = o["by_stage"]
    for y in R.YEARS:
        world = sum(st.get(('ree_mine', r, y), 0) for r in R.REGIONS)
        assert abs(world / sum(obs["mine"][r, y] for r in R.REGIONS) - 1) < 0.03, y
        sep = sum(st.get(('separate', r, y), 0) for r in R.REGIONS)
        assert abs(st[('separate', 'CHN', y)] / sep - obs["sep_china_share"]) < 0.03, y
        assert st.get(('ree_mine', 'US', y), 0) > 0 and st.get(('ree_mine', 'ALLY', y), 0) > 0, y
        assert o["made"]["La", y] > 0 and o["made"]["Ce", y] > 0
    nd = {y: o["price"][('separate', 'NdPr'), 'CHN', y] for y in R.YEARS}
    assert nd[2024] < nd[2023]
    e = R.solve(inputs, demand_source='iea', pad=True)
    assert e["price"][('separate', 'NdPr'), 'CHN', 2023] > 1.5 * obs["price"]["NdPr", 2023]


@pytest.mark.solver
def test_forward_solves(inputs, full):
    """The projection solves, holds China's mines to the quota and Myanmar's to 2024's output, keeps each named project
    within its capacity and first year and each existing mine within its brownfield room (PRELIMINARY)."""
    o = R.forward(inputs, scenario='STEPS')
    assert o["status"] == 2 and not o["unmet"]
    taken = {y: sum(o["magnet_taken"].get((g, y), 0.0) for g in R.GRADES) for y in (2030, 2040)}
    iea = {y: sum(o["magnets"][g, y] for g in R.GRADES) for y in (2030, 2040)}
    assert all(0.5 * iea[y] < taken[y] <= 1.05 * iea[y] for y in taken)     # on the curve, near IEA's quantity
    nd = [o["price"][('separate', 'NdPr'), 'US', y] for y in (2028, 2034, 2040)]
    assert nd[0] < nd[1] < nd[2]                                              # not flat: greenfield gets dearer
    for g in ('NdPr', 'Dy'):                                                  # no year-to-year swings (stocks carried;
        p = [o["price"][('separate', g), 'US', y] for y in range(2025, 2041)]     # Tb falls once magnets have switched)
        assert all(0.75 < b2 / b1 < 1.33 for b1, b2 in zip(p, p[1:])), (g, [round(x) for x in p])
    b = R.solve(inputs, pad=True)                                             # substitution closed in the observed years
    for g in ('NdPr', 'Dy', 'Tb'):
        assert abs(o["price"][('separate', g), 'US', 2024] / b["price"][('separate', g), 'US', 2024] - 1) < 0.02
    sub, mag = inputs["substitution"], o["magnets"]                          # switching built up at its rate
    for route in ('tb_for_dy', 'dy_for_tb'):
        q = [o["alloy_routes"].get((route, y), 0.0) for y in range(2024, 2041)]
        cap = [sub["rate"] * sum(mag[g, y] for g in R.GRADES) / (1 - inputs["magnet_loss"]) for y in range(2025, 2041)]
        assert q[0] < 1e-6 and all(q2 - q1 <= c + 1e-6 for q1, q2, c in zip(q, q[1:], cap))


@pytest.mark.solver
def test_forward_longer_mine_leads_solve(inputs):
    """Longer mine leads keep early projected years on starting capacity, within each mine's ceiling (Myanmar's is
    its 2024 output)."""
    o = R.forward(inputs, scenario='STEPS', lead={'ree_mine': 8})
    assert o["status"] == 2
    later = {k: v for k, v in o["mined"].items() if k[2] > 2024}
    assert max(sum(v for (d, r, y), v in later.items() if r == 'CHN' and y == t) for t in range(2025, 2041)) <= 270 + 1e-6
    assert max(v for (d, r, y), v in later.items() if r == 'MMR') <= inputs["mine"]['ionic_hree', 'MMR', 2024] + 1e-6
    for (d, r, y), v in later.items():
        P = inputs["projects"].get(d)
        if P and P['region']:
            y0 = P['start'] or 2025 + R._lead(None, 'ree_mine', r)
            assert v <= (P['cap'] if y >= y0 else 0.0) + 1e-6, (d, y, v)
        elif d in R.DEPOSITS and v > 1e-6:
            assert v <= (1 + R.EXPAND_SHARE) * R.HEADROOM * inputs["mine"][d, r, 2024] + 1e-6, (d, r, y, v)


def test_projects_are_read(inputs):
    """Named projects: capacity in kt REO, capital in USD per kg a year, each a deposit whose shares sum to one with
    its published NdPr share; greenfield mines at their ore type's median costs."""
    P = inputs["projects"]
    assert abs(P['caldeira']['cap'] - 12.5) < 1e-9 and abs(P['caldeira']['capex'] - 498.4 / 12.5) < 1e-9
    assert abs(P['longonjo']['cap'] - 2.4 / 0.214) < 1e-6                     # NdPr over its share of TREO
    assert abs(P['caldeira']['dist']['Dy'] - 0.0085) < 1e-9
    for n, v in P.items():
        assert abs(sum(v['dist'].values()) - 1) < 1e-9, n
        assert v['opex'] > 0 and (v['kind'] == 'committed') == (v['capex'] == 0.0), n
    assert {n for n in P if n.startswith('new_')} == {f"new_{t}" for t in R.GREENFIELD_TYPES}
    assert all(r not in ('CHN', 'MMR') for rs in R.greenfield_where().values() for r in rs)


def test_greenfield_curve_rises(inputs):
    """Greenfield mines get dearer the more are built: the studied projects' cost curve slopes up, its blocks' adders
    start near nothing and rise, and the last block is open."""
    g = inputs["gf_curve"]
    assert 0 < g["b"] < 1 and g["Qn"] > 0 and g["P"] > 0
    adders = [a for _, a in g["blocks"]]
    assert adders[0] < 0.05 * g["P"] and all(b2 > b1 for b1, b2 in zip(adders, adders[1:]))
    assert g["blocks"][-1][0] is None


def test_magnet_elasticity_is_short_run(inputs):
    """Magnet demand's elasticity: Shojaeddini et al.'s short-run Nd, Pr, Dy and Tb, averaged (-0.125)."""
    assert abs(inputs["magnet_elasticity"] - (-0.07 - 0.14 - 0.11 - 0.18) / 4) < 1e-9


def test_carry_costs_capital_on_observed_price(inputs):
    """Oxide stocks between projected years cost the battery horizon's RATE on each oxide's mean 2023-2024 price,
    and are off unless asked for."""
    from critmin_net.horizon import RATE
    _, _, bkw = R.network(inputs, years=R.FORWARD_YEARS, carry=True)
    sp, po = bkw["stockpile"], inputs["oxide_price"]
    assert sp["stages"] == ['separate'] and sp["hold_share"] == 0 and sp["from_year"] == max(R.YEARS) + 1
    for o in ('NdPr', 'Dy', 'Tb'):
        assert abs(sp["hold_unit"][('separate', o)] - RATE * (po[o, 2023] + po[o, 2024]) / 2) < 1e-9
    assert "stockpile" not in R.network(inputs, years=R.FORWARD_YEARS)[2]


def test_substitution_from_smith(inputs):
    """Smith 2018's elicited curve: ratios from the Tb prices asked over the reference Dy price, shares of the 3.2 wt%
    heavy rare earth, rising; the build-up is the first block over five years; blocks for both routes are priced from
    nothing up, and the last is closed."""
    sub = inputs["substitution"]
    assert [round(r, 2) for r, _ in sub["points"]] == [2.2, 1.65, 1.1, 0.55]
    sh = [z for _, z in sub["points"]]
    assert sh[0] == 0 and all(b > a for a, b in zip(sh, sh[1:])) and abs(sub["rate"] - 0.3 / 3.2 / 5) < 1e-12
    for route in ('tb_for_dy', 'dy_for_tb'):
        bl = R.substitution_blocks(sub, 0.05, route)
        assert bl[0][1] == 0 and all(b[1] > a[1] for a, b in zip(bl, bl[1:])) and bl[-1][0] is None


def test_projects_off_by_default(inputs):
    """network() without projects or substitution is the network of the backcast: no project deposits, no Dy/Tb
    routes."""
    net, params, bkw = R.network(inputs)
    assert all(p[1] in R.DEPOSITS for p in net["processes"] if p[0] == 'ree_mine')
    assert all(p[1] == 'metals' for p in net["processes"] if p[0] == 'alloy')
    net, params, bkw = R.network(inputs, projects=True, substitute=True)
    assert {p[1] for p in net["processes"] if p[0] == 'alloy'} == {'metals', 'tb_for_dy', 'dy_for_tb'}
