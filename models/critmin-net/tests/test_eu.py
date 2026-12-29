"""The EUR region set (0.19.0; regions.py, eu.py), without solving: the switch restores the default, EUR and
OTHER_ALLY add up to ALLY, what EUR has of its own and what it still borrows, the tariff layers, and the exchange
files. Solves are in test_eu_solver.py."""
import pytest

from critmin_net import battery as B
from critmin_net import eu
from critmin_net import horizon as H
from critmin_net import policy as P
from critmin_net import regions as R


@pytest.fixture(scope="module")
def both():
    a = H.load()
    with R.use("EUR"):
        b = H.load()
        net, params, bkw, need, info = H.network(b)
        borrowed = R.borrowed()
        tf = P.tariffs(H.YEARS)
    return a, b, net, params, borrowed, tf


def test_switch_restores_the_default():
    before = list(B.REGIONS)
    with R.use("EUR"):
        assert B.REGIONS == ['US', 'EUR', 'OTHER_ALLY', 'CHN', 'ROW', 'SPC']
        assert R.allies() == ('US', 'EUR', 'OTHER_ALLY')
    assert B.REGIONS == before == R.SETS["LLNL"] and R.active() == "LLNL"
    with pytest.raises(ValueError):
        with R.use("EU"):
            pass


def test_eur_and_other_allies_add_up_to_ally(both):
    """Every quantity: ALLY's = EUR's + OTHER_ALLY's, except Austria (EU, not NATO), which moves from ROW to EUR,
    and the shares Europe has data of its own for (battery_eur/selected.csv), which move the other regions too."""
    a, b = both[0], both[1]

    def totals(d, merge):                          # region is second to last in every key
        out = {}
        for k, v in d.items():
            r = 'ALLY' if merge and k[-2] in ('EUR', 'OTHER_ALLY') else k[-2]
            kk = k[:-2] + (r, k[-1])
            out[kk] = out.get(kk, 0.0) + v
        return out
    own = {tuple(r["key"].split(":")) for r in eu.values("share")}       # Europe's own shares move others too
    for key in ("demand", "history", "mine", "share", "other"):
        ta, tb = totals(a[key], False), totals(b[key], True)
        for kk in set(ta) | set(tb):
            if key == "share" and kk[:2] in own:
                continue
            if kk[-2] in ('ALLY', 'ROW') and 'graphite' in (kk[0], kk[0][-1]):
                continue                                    # Austria's graphite (and its other uses): ROW -> EUR
            assert tb.get(kk, 0.0) == pytest.approx(ta.get(kk, 0.0), rel=1e-9, abs=1e-9), (key, kk)


def test_eur_has_its_own_capacity_and_borrows_the_rest(both):
    params, borrowed = both[3], both[4]
    ic = params["init_cap"]
    cells = {r: sum(v.get(2030, 0.0) for n, v in ic.items() if n[0] == 'cell' and n[-1] == r)
             for r in ('EUR', 'OTHER_ALLY')}
    assert cells['EUR'] > cells['OTHER_ALLY'] > 0
    assert ('tariffs on China, cath (the EU schedule)', 'OTHER_ALLY') in borrowed     # no Japanese or Korean cathode line yet
    assert ('HYDROMET_CAPEX', 'OTHER_ALLY') in borrowed and ('HYDROMET_CAPEX', 'EUR') not in borrowed
    assert not any(r == 'ALLY' for (_, r) in borrowed)
    assert all(n[-1] != 'ALLY' for n in ic)


def test_eur_starts_with_its_own_cathode_plants(both):
    """IEA's chart names no European cathode; Europe's share and its plants' size are its own (selected.csv)."""
    share, ic = both[1]["share"], both[3]["init_cap"]
    for s in ('cath', 'pcam'):
        for c in ('nmc_hi', 'nmc_lo'):
            assert share[s, c, 'EUR', 2024] == pytest.approx(0.0193)
            assert share[s, c, 'EUR', 2024] + share[s, c, 'OTHER_ALLY', 2024] == pytest.approx(both[0]["share"][s, c, 'ALLY', 2024])
    nmc = {y: sum(v.get(y, 0.0) for n, v in ic.items() if n[0] == 'cath' and n[2].startswith('nmc') and n[-1] == 'EUR')
           for y in (2025, 2030)}
    assert 0.8 * 40 < nmc[2025] <= 40 and 0 < nmc[2030] <= nmc[2025]        # 40 GWh, less retirement
    assert sum(v.get(2030, 0.0) for n, v in ic.items() if n[0] == 'cath' and n[2] == 'lfp' and n[-1] == 'EUR') == 0


def test_tariff_layers_follow_the_set(both):
    tf = both[5]
    assert ('cell', 'EUR', 'US') in tf and ('cell', 'OTHER_ALLY', 'US') in tf and ('cell', 'ALLY', 'US') not in tf
    y = max(H.YEARS)
    assert tf['cell', 'OTHER_ALLY', 'US'][y] > tf['cell', 'EUR', 'US'][y]       # forced labour: 12.5% against 10%
    assert tf['cell', 'CHN', 'EUR'][y] == pytest.approx(P._EU_CHN['cell'] / 100)
    llnl = P.tariffs(H.YEARS)
    assert ('cell', 'ALLY', 'US') in llnl and ('cell', 'EUR', 'US') not in llnl


def test_need_and_exchange_files(both, tmp_path):
    b = both[1]
    nd = eu.need(b)
    assert nd['Li', 2030] > 0 and nd['graphite', 2030] > nd['Li', 2030]
    p = tmp_path / "eu_demand.csv"
    p.write_text("# from the energy model\nyear,chemistry,gwh\n2030,lfp,10.5\n2030,lfp,1.5\n2031,nmc_hi,3\n")
    xd = eu.read_demand(p)
    assert xd == {(('cell', 'GWh_lfp'), 'EUR', 2030): 12.0, (('cell', 'GWh_nmc_hi'), 'EUR', 2031): 3.0}
    q = eu.write_price(tmp_path / "price.csv", {('lfp', 2031): 61.25, ('lfp', 2030): 62.5}, header=["2024 USD/kWh"])
    lines = q.read_text().splitlines()
    assert lines[0].startswith("# ") and lines[1] == "year,chemistry,usd_per_kwh" and lines[2].startswith("2030,lfp")


def test_eu_needs_the_eur_set():
    with pytest.raises(ValueError):
        eu.crma_constraints(None, {}, {}, {"demand": {}, "intensity": {}})


def test_reserve_spec_is_a_stockpile_spec():
    from critmin_net import network as N
    sp = eu.reserve(('refine',), max={('refine', 'EUR'): 5.0})
    assert set(sp) == set(N.STOCKPILE) and sp["regions"] == ['EUR']


def _eu_link():
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "scripts" / "eu_link.py"
    spec = importlib.util.spec_from_file_location("eu_link", p)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def test_link_loop_converges_with_msa_and_stops_a_cycle(tmp_path, monkeypatch):
    """No solver: a stand-in price that rises with demand. A responder that flips a build between two years cycles
    under a fixed 0.5 (stopped as cycling, as a perfect-foresight model did); successive averages converge."""
    L = _eu_link()
    monkeypatch.setattr(L, "solve", lambda inputs, cal, d, env=None, **kw: (
        {k: 50.0 + 0.01 * v for k, v in d.items()}, {"obj": 0.0}))
    start = {('lfp', 2027): 0.0, ('lfp', 2028): 0.0}

    def flip(price):                               # the whole 100 GWh in whichever year is cheaper
        a, b = price[('lfp', 2027)], price[('lfp', 2028)]
        return {('lfp', 2027): 100.0 if a <= b else 0.0, ('lfp', 2028): 0.0 if a <= b else 100.0}
    fixed = L.loop({}, {}, flip, tmp_path / "fixed", damping="0.5", max_rounds=50, start=start)
    assert not fixed["converged"] and fixed["cycle"] and fixed["rounds"] < 50
    smooth = L.loop({}, {}, lambda p: {k: 40.0 * 50.0 / p[k] for k in p}, tmp_path / "msa", damping="msa",
                    max_rounds=50, start=start)
    assert smooth["converged"] and smooth["cycle"] is None
