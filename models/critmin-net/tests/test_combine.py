"""combine() and byproducts of hosts outside the network (0.18.0), on toy networks with round numbers, solved.

Not data; every number is chosen so the answer can be worked out by hand. Two small rare-earth chains (EV motors,
wind) share neodymium from mine to magnet; examples.byproduct() takes gallium from alumina and germanium and indium
from zinc, hosts whose output is set outside the network.
"""
import pytest

gp = pytest.importorskip("gurobipy")
from critmin_net import examples as E  # noqa: E402
from critmin_net import network as N  # noqa: E402
from test_lifecycle import toy as battery_toy  # noqa: E402

R, Y = ["US", "CHN"], [2023, 2024, 2025, 2026]       # the battery toy's
MAG = ("magnet", "NdFeB")


def magnets(use, demand=6.0, us_mine=10.0):
    """Nd mined, refined and made into magnets that an end use takes. US mines cost 1 and hold 10 a year; China's
    cost 2 and hold 100; refining and magnets cost 1 everywhere. One unit of each per unit of the next."""
    out_t = {"mine": ["Nd"], "refine": ["Nd"], "magnet": ["NdFeB"], "use": [use]}
    recipe = {("mine", "Nd"): {}, ("refine", "Nd", "Nd"): {("mine", "Nd"): 1.0},
              ("magnet", "Nd", "NdFeB"): {("refine", "Nd"): 1.0}, ("use", "NdFeB", use): {MAG: 1.0}}
    procs, stages = list(recipe), list(out_t)
    unit = {"mine": {"US": 1.0, "CHN": 2.0}, "refine": {"US": 1.0, "CHN": 1.0}, "magnet": {"US": 1.0, "CHN": 1.0},
            "use": {"US": 0.0, "CHN": 0.0}}
    cost = {}
    for s in stages:
        pc = {p[1:] + (r, y): unit[s][r] for p in procs if p[0] == s for r in R for y in Y}
        cost[s] = (pc, {k: 0.0 for k in pc}, {k: 0.0 for k in pc})
    goods = [(s, g) for s in stages for g in out_t[s]]
    net = dict(minerals=["Nd"], stages=stages, goods=goods,
               mineral_of={g: ("Nd" if g[0] in ("mine", "refine", "magnet") else None) for g in goods},
               processes=procs, recipe=recipe, out_t=out_t, max_cap={s: 1e9 for s in stages},
               init_capacity={s: 0.0 for s in stages}, init_active=1, max_new_units=0, short_stages=(),
               value_alone=(), short_gwh={}, years=Y, cost=cost, no_trade=("use", "eol", "scrap"),
               demand={(("use", use), "US", y): demand for y in Y})
    cap = {("mine", "Nd", "US"): us_mine, ("mine", "Nd", "CHN"): 100.0}
    params = dict(regions=R, alpha={r: 1.0 for r in R}, import_coef={r: 1.0 for r in R},
                  region_share={r: 0.0 for r in R},
                  init_cap={p + (r,): cap.get(p + (r,), 1e6) for p in procs for r in R},
                  ship_value_share=N.SHIP_VALUE_SHARE, shortage_mult=None, build_every=1)
    return net, params


def solve(net, params, **opts):
    m = gp.Model(); m.Params.OutputFlag = 0
    obj, h = N.build(m, params, net=net, **opts)
    m.setObjective(obj, gp.GRB.MINIMIZE); m.optimize()
    return m, h


def mined(h, r, y):
    return sum(v.X for (n, yy), v in h["prod"].items() if n[0] == "mine" and n[-1] == r and yy == y)


# ---- combine()

def test_networks_with_nothing_in_common_solve_as_the_sum():
    """The battery toy and a magnet chain share stage names but no goods: one model's optimum is the two optima
    added, node for node."""
    a, b = battery_toy(), magnets("motor")
    net, params, opts = N.combine([a, b])
    assert opts == {} and net["stages"] == ["mine", "refine", "magnet", "cell", "use", "eol", "scrap", "shred"]
    m, h = solve(net, params)
    ma, ha = solve(*a)
    mb, hb = solve(*b)
    assert m.Status == ma.Status == mb.Status == gp.GRB.OPTIMAL
    assert m.ObjVal == pytest.approx(ma.ObjVal + mb.ObjVal, rel=1e-9)
    for hx in (ha, hb):
        for k, v in hx["prod"].items():
            assert h["prod"][k].X == pytest.approx(v.X, abs=1e-6)


def test_a_shared_good_is_competed_for():
    """EV motors and wind each want 6 magnets a year; alone each is served by US mines (10 a year). Together they
    want 12: US mines run full and China's mines supply 2 a year at 2 plus shipping (2% of its value at China's
    cost, 2), so the model costs 4 years x 2 x (2 - 1 + 0.04) = 8.32 more than the two alone."""
    a, b = magnets("motor"), magnets("wind")
    net, params, _ = N.combine([a, b])
    assert net["processes"].count(("mine", "Nd")) == 1 and ("use", "NdFeB", "motor") in net["processes"]
    m, h = solve(net, params)
    alone = solve(*a)[0].ObjVal + solve(*b)[0].ObjVal
    assert alone == pytest.approx(2 * 4 * 6 * 3.0)
    assert m.ObjVal == pytest.approx(alone + 8.32, abs=1e-6)
    for y in Y:
        assert mined(h, "US", y) == pytest.approx(10.0) and mined(h, "CHN", y) == pytest.approx(2.0)


def test_same_demand_is_counted_once_and_summed_demand_adds_up():
    a = magnets("motor")
    net, params, _ = N.combine([a, magnets("motor")], demand="same")
    assert solve(net, params)[0].ObjVal == pytest.approx(solve(*a)[0].ObjVal)
    net, params, _ = N.combine([a, magnets("motor")])
    assert solve(net, params)[0].ObjVal == pytest.approx(solve(*magnets("motor", demand=12.0))[0].ObjVal)
    with pytest.raises(ValueError, match="demand"):
        N.combine([a, magnets("motor", demand=7.0)], demand="same")


def _with(part, **net_changes):
    net, params = part
    return {**net, **net_changes}, params


@pytest.mark.parametrize("change, match", [
    (lambda b: ({**b[0], "years": Y[:2]}, b[1]), "years"),
    (lambda b: (b[0], {**b[1], "regions": ["CHN", "US"]}), "regions"),
    (lambda b: (b[0], {**b[1], "discount": 0.08}), "discount"),
    (lambda b: _with(b, recipe={**b[0]["recipe"], ("refine", "Nd", "Nd"): {("mine", "Nd"): 2.0}}), "recipe"),
    (lambda b: _with(b, max_cap={**b[0]["max_cap"], "mine": 5.0}), "max_cap"),
    (lambda b: _with(b, lead={"mine": 3}), "lead"),
    (lambda b: _with(b, losses={"refine": 0.1}), "losses"),
    (lambda b: _with(b, no_trade=()), "no_trade"),
    (lambda b: _with(b, stages=["refine", "mine", "magnet", "use"],
                      goods=[("refine", "Nd"), ("mine", "Nd"), MAG, ("use", "wind")]), "order"),
    (lambda b: _with(b, unknown_key=1), "does not merge"),
])
def test_conflicts_are_refused(change, match):
    """Whole-model settings must match; a shared process must be the same process; a setting keyed by a shared
    stage applies to both networks' processes there, so it must be the same in both; nothing is silently dropped."""
    a = magnets("motor")
    with pytest.raises(ValueError, match=match):
        N.combine([a, change(magnets("wind"))])


def test_stage_settings_a_network_does_not_share_are_kept():
    """A stage only one network has keeps its own settings (the battery toy's cell losses and its eol stage)."""
    net, _, _ = N.combine([battery_toy(), magnets("motor")])
    assert net["losses"] == {"cell": 0.1} and "eol" in net["no_trade"] and "magnet" not in net["no_trade"]


def test_build_options_merge():
    """Stage-wide limits on a shared stage must agree; cost curves of a shared process appear once; extra demand
    adds up; a fixed integer solution is refused (it belongs to one model)."""
    a, b = magnets("motor"), magnets("wind")
    curve = [([("mine", "Nd", "US")], 2023, [(5.0, 0.0), (None, 1.0)])]
    xd = {(MAG, "US", 2023): 1.0}
    _, _, opts = N.combine([a + ({"cost_curve": curve, "extra_demand": xd},), b + ({"cost_curve": curve, "extra_demand": xd},)])
    assert opts["cost_curve"] == curve and opts["extra_demand"] == {(MAG, "US", 2023): 2.0}
    with pytest.raises(ValueError, match="limits"):
        N.combine([a + ({"limits": {("mine", "US"): {2023: 5.0}}},), b])
    with pytest.raises(ValueError, match="cost_curve"):
        N.combine([a + ({"cost_curve": curve},), b + ({"cost_curve": [(curve[0][0], 2023, [(None, 9.0)])]},)])
    with pytest.raises(ValueError, match="does not merge"):
        N.combine([a + ({"fix_int": {}},), b])


def test_combine_changes_nothing_given():
    a, b = magnets("motor"), magnets("wind")
    before = repr(a) + repr(b)
    N.combine([a, b])
    assert repr(a) + repr(b) == before


# ---- byproducts of a host outside the network (examples.byproduct)

GA_HOST = {"CHN": 1000.0, "ALLY": 200.0}          # alumina, kt; 0.1 t Ga per kt, half recovered: 50 t and 10 t a year


def gallium(demand=8.0, host=None, **kw):
    """demand: a number every year, or {year: number}."""
    kw.setdefault("recovery_cost", {"US": 0.5, "ALLY": 1.5, "CHN": 1.0})
    d = demand if isinstance(demand, dict) else {y: demand for y in (2025, 2026)}
    return E.byproduct("Ga", "alumina", content=0.1, host_output=host or GA_HOST,
                       demand={("US", y): v for y, v in d.items()}, **kw)


def recovered(h, r):
    return {y: sum(v.X for (n, yy), v in h["prod"].items() if n[0] == "refine" and n[-1] == r and yy == y)
            for y in (2025, 2026)}


def test_a_coproduct_alone_is_a_source():
    """Gallium in Bayer liquor comes only as alumina's co-product, which check_net accepts (0.18.0); without the
    co-product nothing would supply it, which it refuses."""
    net, _ = gallium()
    N.check_net(net)
    with pytest.raises(ValueError, match="co-product"):
        N.check_net({**net, "coproducts": {}})


def test_gallium_is_recovered_where_the_host_is():
    """US demand of 8 t a year is recovered in China, not in the US: the US has no alumina refining, and gallium in
    liquor is not traded, so the cheapest recovery (the US's, 0.5) cannot be used. The cost is China's recovery,
    1 a tonne, plus 2% shipping on that value: 2 x 8 x 1.02 = 16.32. The host costs nothing here."""
    m, h = solve(*gallium())
    assert m.Status == gp.GRB.OPTIMAL and m.ObjVal == pytest.approx(16.32)
    assert recovered(h, "CHN") == {2025: pytest.approx(8.0), 2026: pytest.approx(8.0)}
    assert recovered(h, "US") == {2025: 0.0, 2026: 0.0}


def test_supply_is_host_output_times_content_times_yield():
    """China's host can give 50 t a year, the allies' 10 t: demand of 60 is met (10 from the allies, at 1.5), 61 is
    not (no shortage allowed), and with a shortage price the 1 t goes unmet. (build() allows no shortage in the
    horizon's last year, so the excess is in the first.)"""
    m, h = solve(*gallium(demand=60.0))
    assert m.Status == gp.GRB.OPTIMAL
    assert recovered(h, "CHN")[2025] == pytest.approx(50.0) and recovered(h, "ALLY")[2025] == pytest.approx(10.0)
    m, _ = solve(*gallium(demand=61.0))
    assert m.Status in (gp.GRB.INFEASIBLE, gp.GRB.INF_OR_UNBD)
    m, h = solve(*gallium(demand={2025: 61.0, 2026: 8.0}, shortage_mult=5.0))
    assert m.Status == gp.GRB.OPTIMAL
    assert sum(v.X for v in h["short"].values()) == pytest.approx(1.0)


def test_the_host_output_is_set_outside_and_bounds_the_byproduct():
    """Host output is data from outside, by year: China's alumina falling to 40 kt in 2026 leaves it 2 t of
    gallium, and the allies supply the other 6, at their dearer recovery."""
    m, h = solve(*gallium(host={"CHN": {2025: 1000.0, 2026: 40.0}, "ALLY": 200.0}))
    assert m.Status == gp.GRB.OPTIMAL
    assert recovered(h, "CHN") == {2025: pytest.approx(8.0), 2026: pytest.approx(2.0)}
    assert recovered(h, "ALLY")[2026] == pytest.approx(6.0)


def test_one_host_bounds_two_byproducts_once_combined():
    """Germanium and indium both come from zinc. Each network has the same zinc host; combined, the host is one
    process carrying both co-products, and the model is the two added (the host is free and makes both at once).
    Cutting China's zinc in 2025 (a limit on the host stage there) leaves both metals short at once."""
    zinc = {"CHN": 1000.0, "ALLY": 100.0}
    ge = E.byproduct("Ge", "zinc", content=0.05, host_output=zinc, demand={("US", y): 3.0 for y in (2025, 2026)})
    ind = E.byproduct("In", "zinc", content=0.2, host_output=zinc, demand={("US", y): 20.0 for y in (2025, 2026)})
    net, params, _ = N.combine([ge, ind])
    assert net["processes"].count(("host", "zinc")) == 1
    assert set(net["coproducts"][("host", "zinc")]) == {("host", "Ge in zinc"), ("host", "In in zinc")}
    m, h = solve(net, params)
    assert m.ObjVal == pytest.approx(solve(*ge)[0].ObjVal + solve(*ind)[0].ObjVal, rel=1e-9)
    cut = {("host", "CHN"): {2025: 0.0}}
    net_s, params_s, _ = N.combine([E.byproduct("Ge", "zinc", content=0.05, host_output=zinc, shortage_mult=5.0,
                                                demand={("US", y): 3.0 for y in (2025, 2026)}),
                                    E.byproduct("In", "zinc", content=0.2, host_output=zinc, shortage_mult=5.0,
                                                demand={("US", y): 20.0 for y in (2025, 2026)})])
    m, h = solve(net_s, params_s, limits=cut)
    assert m.Status == gp.GRB.OPTIMAL
    short = {g: sum(v.X for (gg, r, y), v in h["short"].items() if gg == g) for g in ("Ge", "In")}
    assert short["Ge"] == pytest.approx(3.0 - 100 * 0.05 * 0.5)      # the allies' zinc gives 2.5 t of 3
    assert short["In"] == pytest.approx(20.0 - 100 * 0.2 * 0.5)      # and 10 t of 20
