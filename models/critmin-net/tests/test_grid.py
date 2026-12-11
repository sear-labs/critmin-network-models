"""The transformer chain (critmin_net.grid): its inputs load from the anchors, its network hangs together, and the
2023-2024 backcast solves with every demand met, rules of origin kept and the Texas part reported at the US price.
These test the mechanism, not the backcast's agreement with observed trade, which grid.check() reports.
"""
import pytest

from critmin_net import grid as G
from critmin_net import network as N


def test_inputs_load_from_the_anchors():
    I = G.load()
    assert set(I["recipe"]) == set(G.CLASSES)
    assert all(v["core"] > 0 and v["conductor"] > 0 for v in I["recipe"].values())
    for k in ("goes", "amorphous", "core", "winding", *G.CLASSES):
        assert all((k, r, y) in I["capacity"] for r in G.REGIONS for y in G.YEARS)
    assert all(v >= 0 for v in I["demand"].values()) and sum(I["demand"].values()) > 0
    assert I["tariffs"][('transformer', 'distribution', 'CHN', 'US')] == {2023: 0.25, 2024: 0.25}    # Section 301
    assert I["tariffs"][('esteel', 'amorphous', 'CHN', 'US')] == I["tariffs"][('esteel', 'goes', 'CHN', 'US')]
    assert I["tariffs"][('transformer', 'substation', 'US', 'MEX')] == {2023: 0.0, 2024: 0.0}         # USMCA
    assert I["tariffs"][('esteel', 'goes', 'ALLY', 'CHN')][2023] > 0.4                                  # China's AD duties
    assert all(k[0] == 'transformer' and k[3] == 'US' for k in I["freight"])
    assert all(0 <= v < 0.2 for f in I["freight"].values() for v in f.values())


def test_costs_outside_the_us_come_from_the_second_collection():
    """No region's assembly cost is the US's by rule any more: each is derived, and China's is below the rest."""
    a = G.anchors()
    rows = a[(a.role == "input") & a.key.str.startswith("assembly_adder_usd_per_mva|")]
    assert set(rows[rows.region != "US"].method) == {"derived"}
    cost = G.load()["cost"]
    for y in G.YEARS:
        s = {r: cost["assembly_substation", r, y] for r in G.REGIONS}
        assert s["CHN"] < s["ROW"] < s["US"] and s["MEX"] < s["US"]
        d = {r: cost["assembly_distribution", r, y] for r in G.REGIONS}
        assert d["ALLY"] < 0.6 * d["US"]                  # by class: Japan's distribution band, not its large units
        assert cost["assembly_gsu", "ALLY", y] / cost["assembly_gsu", "US", y] > 0.9


def test_inputs_use_no_check_rows():
    """The backcast's inputs are separate from the checks it is compared with (no row is both)."""
    a = G.anchors()
    assert set(a.role) == {"input", "check"}
    assert not a.duplicated(["group", "key", "region", "year"]).any()
    assert set(a[a.role == "check"].group) <= {"trade", "production", "lead_time", "demand"}
    dc = a[(a.role == "check") & (a.group == "demand")]
    assert set(dc.key) == {"demand_mva|total"} and set(dc.region) == {"WORLD"}  # the world total checks the regions' sum


def test_demand_outside_the_us_is_what_grids_install():
    """Third collection: network demand outside the US comes from published fleets (ids Y, Z), step-ups from
    generation added (M298); China's demand is not its output (T485, T486), and no demand input uses trade."""
    a = G.anchors()
    d = a[(a.group == "demand") & (a.role == "input") & a.region.isin(["MEX", "ALLY", "CHN", "ROW"])]
    net = d[d.key.isin(["demand_mva|distribution", "demand_mva|substation"])]
    assert len(net) == 16 and net.ids.str.contains(r"\b[YZ][0-9]+").all()
    assert d[d.key.isin(["demand_mva|padmount", "demand_mva|gsu"])].ids.str.contains(r"\bM298\b").all()
    assert not d.ids.str.contains(r"\bT48[56]\b").any()
    assert (d[d.key != "demand_mva|total"].value > 0).all()


def test_network_hangs_together():
    net, params, bkw = G.network(G.load(), texas={(c, y): 0.1 for c in G.CLASSES for y in G.YEARS})
    N.check_net(net)
    assert params["no_transship"] is True and net["lumpy"] is False
    assert len(bkw["pools"]) == 2 * len(G.REGIONS)
    assert len(bkw["demand_parts"]) == len(G.CLASSES) * len(G.YEARS)
    assert bkw["freight"] and all(k[3] == 'US' for k in bkw["freight"])


def test_supply_curves_are_steps_of_capacity_off_by_default():
    """Each region's assembly as steps: the steps before the emergency step cover its capacity, costs rise step by
    step, and the emergency step is the same share above capacity everywhere. Off by default, so the baseline holds."""
    I = G.load()
    assert set(I["curve"]) == {(c, r, y) for c in G.CLASSES for r in G.REGIONS for y in G.YEARS}
    em = {y: I["curve"]["substation", "US", y][-1][0] for y in G.YEARS}
    for (c, r, y), steps in I["curve"].items():
        assert abs(sum(sh for sh, _ in steps[:-1]) - 1) < 1e-3 and abs(steps[-1][0] - em[y]) < 1e-9
        assert all(b[1] >= a[1] for a, b in zip(steps, steps[1:]))
    assert len(I["curve"]["distribution", "ROW", 2023]) == 6 and len(I["curve"]["distribution", "CHN", 2023]) == 3
    assert all(0.05 < e < 0.3 for e in em.values())
    _, _, flat = G.network(I)
    assert "cost_curve" not in flat
    net, params, bkw = G.network(I, curves=True)
    n = ('transformer', 'stacked', 'copper', 'substation', 'ROW')
    assert params["init_cap"][n][2023] == pytest.approx(I["capacity"]["substation", "ROW", 2023] * (1 + em[2023]), rel=1e-3)
    assert len(bkw["cost_curve"]) == len(G.CLASSES) * len(G.REGIONS) * len(G.YEARS)
    assert all(t[2][0][1] == 0 for t in bkw["cost_curve"])


def test_qualification_splits_capacity_off_by_default():
    """The qualified shares are fractions of capacity, the US and Mexico whole and China none; with qualify, US demand
    is for US-standard goods only, and each class's routes in a region add up to its capacity, the qualified share in
    one pool with the US-standard route. Off by default, so the baseline holds."""
    I = G.load()
    q = I["qualify"]
    assert set(q) == {(c, r, y) for c in G.CLASSES for r in G.REGIONS for y in G.YEARS}
    assert all(0.0 <= v <= 1.0 for v in q.values())
    assert all(q[c, "US", y] == 1.0 and q[c, "MEX", y] == 1.0 and q[c, "CHN", y] == 0.0 for c in G.CLASSES for y in G.YEARS)
    net0, params0, _ = G.network(I)
    assert not any(g[1].endswith(G.US_STD) for g in net0["goods"]) and not params0["short_last"]
    net, params, bkw = G.network(I, qualify=True)
    assert params["short_last"]
    for (g, r, y), v in net["demand"].items():
        if r == "US":
            assert v == 0.0 or g[1].endswith(G.US_STD)
        elif g[1].endswith(G.US_STD):
            assert v == 0.0
    ic = params["init_cap"]
    for c in G.CLASSES:
        core, metal = ('wound', 'aluminium') if c in G.WOUND else ('stacked', 'copper')
        for r in G.REGIONS:
            y = 2024
            base, qn, us = (('transformer', core, metal, c, r), ('transformer', core, metal, 'q', c, r),
                            ('transformer', core, metal, c + G.US_STD, r))
            assert ic[base][y] + ic[qn][y] == pytest.approx(I["capacity"][c, r, y])
            assert ic[qn][y] == pytest.approx(q[c, r, y] * I["capacity"][c, r, y]) and ic[us][y] == 0.0
            assert {qn: 1.0, us: 1.0} in bkw["pools"]
    assert bkw["tariffs"][('transformer', 'substation' + G.US_STD, 'CHN', 'US')] == bkw["tariffs"][('transformer', 'substation', 'CHN', 'US')]


@pytest.mark.solver
def test_qualified_backcast_serves_us_buyers_from_qualified_plants_only():
    pytest.importorskip("gurobipy")
    o = G.solve(qualify=True)
    assert o["status"] == 2
    F = o["by_standard"]["flows"]
    assert not any(g.endswith(G.US_STD) and x == 'CHN' for (s, g, x, b, y), v in F.items())
    for y in G.YEARS:                            # folded results: US use is made at home, imported or unmet
        for c in G.CLASSES:
            got = (o["output"].get(('transformer', c, 'US', y), 0.0)
                   + sum(v for (s, g, x, b, yy), v in o["flows"].items() if (s, g, b, yy) == ('transformer', c, 'US', y))
                   + o["unmet"].get((c, 'US', y), 0.0))
            assert got >= o["demand"][c, 'US', y] - 1e-6


@pytest.mark.solver
def test_backcast_solves_and_keeps_rules_of_origin():
    pytest.importorskip("gurobipy")
    o = G.solve(texas={(c, y): 0.1 for c in G.CLASSES for y in G.YEARS})
    assert o["status"] == 2
    for y in G.YEARS:
        for r in G.REGIONS:                      # a region exports at most what it makes
            for s, g in (('transformer', c) for c in G.CLASSES):
                out = sum(v for (s2, g2, x, b, yy), v in o["flows"].items() if (s2, g2, x, yy) == (s, g, r, y))
                assert out <= o["output"].get((s, g, r, y), 0.0) + 1e-6
        for c in G.CLASSES:                      # Texas a tenth of US demand, at the US price
            tx = o["parts"][('transformer', c), 'US', y, 'TX']
            rest = o["parts"][('transformer', c), 'US', y, 'rest_US']
            assert tx == pytest.approx(0.1 * (tx + rest))
    chk = G.check(o)
    assert {"China GOES output", "US GOES imports", "US imports, HS 850423 (substation+gsu)"} <= set(chk.metric)


def test_order_queue_starts_from_2022s_lead_times_off_by_default():
    """The queue owed at the start of 2023 is the US's, one per class and positive; with queue, network() passes it to
    build() as params["backlog"] (on the US-standard goods with qualify). Off by default, so the baseline holds."""
    I = G.load()
    assert set(I["queue"]) == {(c, "US") for c in G.CLASSES} and all(v > 0 for v in I["queue"].values())
    _, params0, _ = G.network(I)
    assert "backlog" not in params0
    _, params, _ = G.network(I, qualify=True, queue=True)
    assert params["backlog"]["initial"] == {(c + G.US_STD, "US"): v for (c, _), v in I["queue"].items()}


@pytest.mark.solver
def test_queue_carries_unmet_orders_into_the_next_year():
    pytest.importorskip("gurobipy")
    o = G.solve(qualify=True, queue=True)
    assert o["status"] == 2
    y0, y1 = G.YEARS
    for c in G.CLASSES:                          # delivered = new orders + owed before - owed at the year's end
        owed0 = o["unmet"].get((c, 'US', y0), 0.0)
        assert o["delivered"][c, 'US', y0] == pytest.approx(o["demand"][c, 'US', y0] + o["queue_start"][c, 'US'] - owed0)
        assert o["delivered"][c, 'US', y1] == pytest.approx(o["demand"][c, 'US', y1] + owed0
                                                            - o["unmet"].get((c, 'US', y1), 0.0))
        for y in G.YEARS:                        # and what was delivered was made at home or imported
            got = (o["output"].get(('transformer', c, 'US', y), 0.0)
                   + sum(v for (s, g, x, b, yy), v in o["flows"].items() if (s, g, b, yy) == ('transformer', c, 'US', y))
                   - sum(v for (s, g, x, b, yy), v in o["flows"].items() if (s, g, x, yy) == ('transformer', c, 'US', y)))
            assert got == pytest.approx(o["delivered"][c, 'US', y], abs=1e-6)
    chk = G.check(o)
    assert "US order to delivery, distribution" in set(chk.metric)


@pytest.mark.solver
def test_import_cap_bounds_a_buyers_imports_from_one_exporter():
    pytest.importorskip("gurobipy")
    free = G.solve()
    key = ('transformer', 'substation', 'CHN', 'ALLY')
    assert any(v > 1.0 for (s, g, x, b, y), v in free["flows"].items() if (s, g, x, b) == key)
    o = G.solve(import_cap={key: 0.0, ('transformer', 'gsu', 'CHN', 'ALLY'): {2024: 0.25}})
    assert o["status"] == 2
    assert not any(v > 1e-6 for (s, g, x, b, y), v in o["flows"].items() if (s, g, x, b) == key)
    gsu = o["flows"].get(('transformer', 'gsu', 'CHN', 'ALLY', 2024), 0.0)
    assert gsu <= 0.25 * o["demand"]['gsu', 'ALLY', 2024] + 1e-6


@pytest.mark.solver
def test_allies_buyers_rules_cap_china_and_the_rest_of_the_world_together():
    pytest.importorskip("gurobipy")
    inp = G.load()
    caps = {(c, x, r, y): v for (c, x, r, y), v in inp["home"].items()}
    assert {c for c, *_ in caps} == {"distribution", "substation", "reactor"}      # generators' classes uncapped
    assert all(x == ("CHN", "ROW") and r == "ALLY" and 0 < v < 1 for (c, x, r, y), v in caps.items())
    o = G.solve(inp, home=True)
    assert o["status"] == 2
    for (c, x, r, y), v in caps.items():
        got = sum(o["flows"].get(('transformer', c, e, r, y), 0.0) for e in x)
        assert got <= v * o["demand"][c, r, y] + 1e-6
