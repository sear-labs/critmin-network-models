"""The EUR region set solved (0.19.0): the horizon calibrates and solves on six regions, EUR's cell price is there to
hand an energy model, the benchmarks hold where imposed, and a reserve with nothing to guard against stays empty.
Needs a full Gurobi licence (as test_solver.py); on the cluster, scripts/hpc/eu_horizon.slurm runs these first."""
import pytest

gp = pytest.importorskip("gurobipy")

from critmin_net import eu  # noqa: E402
from critmin_net import horizon as H  # noqa: E402
from critmin_net import regions as R  # noqa: E402
from test_solver import _full_licence  # noqa: E402

pytestmark = [pytest.mark.solver,
              pytest.mark.skipif(not _full_licence(), reason="needs a full Gurobi licence")]


@pytest.fixture(scope="module")
def eur():
    with R.use("EUR"):
        inputs = H.load()
        cal = H.calibrate(inputs)
        runs = {name: H.run("cost", inputs=inputs, cal=cal, policy={}, **kw) for name, kw in (
            ("base", dict(crma={"targets": {}})),
            ("processing", dict(crma={"targets": {"processing": eu.CRMA["processing"]}})),
            ("single", dict(crma={"targets": {"single_country": eu.CRMA["single_country"]}})),
            ("reserve", dict(reserve=eu.reserve(('refine',)))))}
        need = eu.need(inputs)
    return inputs, cal, runs, need


def test_eur_solves_and_prices_cells(eur):
    runs = eur[2]
    for name, r in runs.items():
        assert r["status"] == gp.GRB.OPTIMAL, name
    p = runs["base"]["cell_price"]
    for c in ('lfp', 'nmc_hi'):
        assert 20.0 < p[c, 'EUR', 2030] < 300.0
    assert runs["base"]["crma_short"] == {}


def test_processing_benchmark_holds(eur):
    """EUR refines at least 40% of what its batteries hold, or reports the shortfall. Refining counts every route,
    black mass included, and the co-products it yields (eu._made)."""
    r, need = eur[2]["processing"], eur[3]
    d = r["detail"]
    made = {}
    for (n, y), v in d["prod"].items():
        if n[-1] == 'EUR' and n[0] == 'refine':
            made[n[2], y] = made.get((n[2], y), 0.0) + v
            for (_, x), k in d["coproducts"].get(n[:-1], {}).items():
                made[x, y] = made.get((x, y), 0.0) + k * v
    for m in ('Li', 'Ni', 'Co'):
        short = r["crma_short"].get(('processing', m, 2035), 0.0)
        assert made.get((m, 2035), 0.0) + short >= eu.CRMA["processing"] * need[m, 2035] * (1 - 1e-6)
    assert r["obj"] >= eur[2]["base"]["obj"] - 1e-6


def test_single_country_cap_costs_something_or_nothing(eur):
    assert eur[2]["single"]["obj"] >= eur[2]["base"]["obj"] - 1e-6


def test_a_reserve_is_an_option(eur):
    """A reserve can only lower the cost (it may hold nothing); what it holds is EUR's refined metal, and with no
    closure it pays for little (under 0.1% of the objective)."""
    r, b = eur[2]["reserve"], eur[2]["base"]
    assert r["obj"] <= b["obj"] + 1e-6 * abs(b["obj"])
    assert abs(r["obj"] - b["obj"]) < 1e-3 * abs(b["obj"])
    assert all(k[0] == 'refine' and k[2] == 'EUR' for k in r["stock"])
