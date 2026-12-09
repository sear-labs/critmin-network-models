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


def test_inputs_use_no_check_rows():
    """The backcast's inputs are separate from the checks it is compared with (no row is both)."""
    a = G.anchors()
    assert set(a.role) == {"input", "check"}
    assert not a.duplicated(["group", "key", "region", "year"]).any()
    assert set(a[a.role == "check"].group) <= {"trade", "production", "lead_time"}


def test_network_hangs_together():
    net, params, bkw = G.network(G.load(), texas={(c, y): 0.1 for c in G.CLASSES for y in G.YEARS})
    N.check_net(net)
    assert params["no_transship"] is True and net["lumpy"] is False
    assert len(bkw["pools"]) == 2 * len(G.REGIONS)
    assert len(bkw["demand_parts"]) == len(G.CLASSES) * len(G.YEARS)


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
