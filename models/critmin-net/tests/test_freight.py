"""Trade cost by arc (build()'s freight): an arc's trade cost as a share of the traded good's value, in place of
ship_value_share there. On test_combine.py's magnet toy with US demand above its mines, so the US imports from China.
"""
import pytest

gp = pytest.importorskip("gurobipy")
from critmin_net import network as N  # noqa: E402
from test_combine import Y, magnets  # noqa: E402


def arcs(net, rate):
    return {(s, "CHN", "US"): rate for s in net["stages"]}


def test_default_share_on_every_arc_changes_nothing():
    net, params = magnets("motor", demand=12.0)
    base = N.solve(params, net=net)
    same = N.solve(params, net=net, freight=arcs(net, N.SHIP_VALUE_SHARE))
    assert same["obj"] == pytest.approx(base["obj"], rel=1e-9)


def test_freight_is_a_tariff_with_the_default_taken_off():
    """Trade cost and a tariff are both shares of the good's value, so freight of ship_value_share + t on an arc is
    the same objective as a tariff t there; a year without a share keeps the default."""
    net, params = magnets("motor", demand=12.0)
    t = 0.3
    tar = N.solve(params, net=net, tariffs=arcs(net, t))
    fr = N.solve(params, net=net, freight=arcs(net, N.SHIP_VALUE_SHARE + t))
    assert fr["obj"] == pytest.approx(tar["obj"], rel=1e-9)
    assert fr["obj"] > N.solve(params, net=net)["obj"] + 1e-6
    by_year = N.solve(params, net=net, freight=arcs(net, {Y[0]: N.SHIP_VALUE_SHARE + t}))
    tar1 = N.solve(params, net=net, tariffs=arcs(net, {y: (t if y == Y[0] else 0.0) for y in Y}))
    assert by_year["obj"] == pytest.approx(tar1["obj"], rel=1e-9)


@pytest.mark.parametrize("bad", [{("nope", "CHN", "US"): 0.1}, {("x",): 0.1}])
def test_bad_freight_is_refused(bad):
    net, params = magnets("motor", demand=12.0)
    if list(bad)[0][0] == "x":
        bad = {(net["stages"][0],): 0.1}
    with pytest.raises(ValueError, match="freight"):
        N.solve(params, net=net, freight=bad)


def test_combine_carries_freight():
    """combine() unites freight like tariffs: a good's own key passes through."""
    a, b = magnets("motor", demand=12.0), magnets("wind")
    fr = {("magnet", "NdFeB", "CHN", "US"): 0.5}
    _, _, opt = N.combine([(*a, {"freight": fr}), b])
    assert opt["freight"] == fr
