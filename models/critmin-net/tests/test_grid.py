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
