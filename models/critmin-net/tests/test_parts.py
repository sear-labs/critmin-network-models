"""Demand parts (build()'s demand_parts): a region's final demand split into named parts in one balance at one price,
the state level as a part of national demand (docs/levels-scope.md). On test_combine.py's magnet toy, solved.

The toy: the US wants 6 magnets a year; US mines cost 1 and hold 10 a year, China's cost 2; refining and magnets cost
1 everywhere, so a US magnet costs 3 and one from China about 4.04. Every number can be worked out by hand.
"""
import pytest

gp = pytest.importorskip("gurobipy")
from critmin_net import network as N  # noqa: E402
from test_combine import MAG, Y, magnets, solve  # noqa: E402

MOTOR = ("use", "motor")
CURVE = {(MOTOR, "US", y): [(3.0, 5.0), (3.0, 3.5), (None, 0.1)] for y in Y}   # 3 more worth 5, 3 more worth 3.5


def split(parts):
    return {(MOTOR, "US", y): parts for y in Y}


def test_shares_alone_reproduce_the_unsplit_solve():
    """Texas a quarter of US demand and of its curve: the same objective and the same US price. The curve takes the
    first block (5 > 3) and one unit of the second, where US mines run out (3.5 > 3 but < 4.04), so the price is the
    second block's value, 3.5. The parts' served demand adds up to the 10 the US takes."""
    net, params = magnets("motor")
    dp = split({"TX": {"share": 0.25}, "rest": {"share": 0.75}})
    p0, b0 = N.price([MOTOR], "US", params=params, net=net, demand_curve=CURVE)
    p1, b1 = N.price([MOTOR], "US", params=params, net=net, demand_curve=CURVE, demand_parts=dp)
    assert b1["obj"] == pytest.approx(b0["obj"], rel=1e-9)
    assert "served_parts" not in b0
    for y in Y:
        assert p0[MOTOR, y] == pytest.approx(3.5) and p1[MOTOR, y] == pytest.approx(p0[MOTOR, y])
        sp = {q: b1["served_parts"][MOTOR, "US", y, q] for q in ("TX", "rest")}
        assert sum(sp.values()) == pytest.approx(10.0)
        assert sp["TX"] >= 0.25 * 6 + 0.25 * 3 - 1e-6 and sp["TX"] <= 0.25 * 6 + 0.25 * 6 + 1e-6


def test_units_replace_a_share_or_add_on_top():
    """Texas's half of the 6 replaced by 1 unit: the US wants 4, as if its demand were 4. Units with no share add to
    the region's demand, as extra_demand does."""
    net, params = magnets("motor")
    out = N.solve(params, net=net, demand_parts=split({"TX": {"share": 0.5, "units": 1.0}, "rest": {"share": 0.5}}))
    net4, params4 = magnets("motor", demand=4.0)
    assert out["obj"] == pytest.approx(N.solve(params4, net=net4)["obj"])
    assert out["obj"] == pytest.approx(len(Y) * 4 * 3.0)
    for y in Y:
        assert out["served_parts"][MOTOR, "US", y, "TX"] == pytest.approx(1.0)
        assert out["served_parts"][MOTOR, "US", y, "rest"] == pytest.approx(3.0)
    on_top = N.solve(params, net=net, demand_parts=split({"TX": {"units": 2.0}, "rest": {"share": 1.0}}))
    extra = N.solve(params, net=net, extra_demand={(MOTOR, "US", y): 2.0 for y in Y})
    assert on_top["obj"] == pytest.approx(extra["obj"]) and on_top["obj"] == pytest.approx(len(Y) * 8 * 3.0)


def test_units_part_takes_nothing_from_the_curve():
    """Texas's quarter replaced by 1 unit: the rest keeps three quarters of each block, so the curve takes at most
    2.25 + 2.25 more, and Texas's served demand is its 1 unit."""
    net, params = magnets("motor")
    dp = split({"TX": {"share": 0.25, "units": 1.0}, "rest": {"share": 0.75}})
    out = N.solve(params, net=net, demand_curve=CURVE, demand_parts=dp)
    for y in Y:
        assert out["served_parts"][MOTOR, "US", y, "TX"] == pytest.approx(1.0)
        rest = out["served_parts"][MOTOR, "US", y, "rest"]
        assert 4.5 + 2.25 - 1e-6 <= rest <= 4.5 + 4.5 + 1e-6


def test_units_may_be_a_linear_expression():
    """An energy model's purchases are variables: Texas's part is 2 x a variable fixed at 1.5, so 3 units."""
    net, params = magnets("motor")
    m = gp.Model(); m.Params.OutputFlag = 0
    x = m.addVar(lb=1.5, ub=1.5)
    obj, h = N.build(m, params, net=net, demand_parts=split({"TX": {"units": 2 * x}, "rest": {"share": 1.0}}))
    m.setObjective(obj, gp.GRB.MINIMIZE); m.optimize()
    assert m.Status == gp.GRB.OPTIMAL and m.ObjVal == pytest.approx(len(Y) * 9 * 3.0)
    sp = N.parts_served(h)
    assert all(sp[MOTOR, "US", y, "TX"] == pytest.approx(3.0) for y in Y)


@pytest.mark.parametrize("dp, match", [
    (split({"TX": {"share": 0.25}, "rest": {"share": 0.65}}), "add to"),
    (split({"TX": {"share": 1.5}}), "between 0 and 1"),
    (split({"TX": {"size": 1.0}, "rest": {"share": 1.0}}), "takes a share"),
    (split({}), "one part"),
    ({(MOTOR, "XX", Y[0]): {"all": {"share": 1.0}}}, "not a good, region and year"),
    ({(MAG, "US", 1999): {"all": {"share": 1.0}}}, "not a good, region and year"),
])
def test_bad_parts_are_refused(dp, match):
    net, params = magnets("motor")
    with pytest.raises(ValueError, match=match):
        solve(net, params, demand_parts=dp)


def test_combine_carries_demand_parts():
    """combine() unites demand_parts like the other keyed options; a key two networks give must agree."""
    dp = split({"TX": {"share": 0.25}, "rest": {"share": 0.75}})
    a, b = magnets("motor"), magnets("wind")
    _, _, opts = N.combine([(*a, {"demand_parts": dp}), b])
    assert opts["demand_parts"] == dp
    with pytest.raises(ValueError, match="demand_parts"):
        N.combine([(*a, {"demand_parts": dp}), (*b, {"demand_parts": split({"all": {"share": 1.0}})})])
