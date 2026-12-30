"""backcast_start.use(): the start years are swapped for the block only, and nothing measured in 2024 is left in it."""
import pytest

from critmin_net import backcast_start as S
from critmin_net import battery as B
from critmin_net import horizon as H
from critmin_net import policy as P

T = dict(NAMEPLATE={("cell", "CHN"): 1.0}, OPERATIONS={}, QUOTA_OPS={})


def test_start_years_swap_and_come_back():
    before = (list(B.YEARS), list(H.YEARS), H.NAMEPLATE, H.OPERATIONS, H.QUOTA_OPS)
    with pytest.raises(RuntimeError):
        with S.use([2019, 2020], **T):
            assert B.YEARS == [2019, 2020] and H.YEARS == list(range(2019, 2041))
            assert H._tables()["NAMEPLATE"] == T["NAMEPLATE"] and H._tables()["OPERATIONS"] == {}
            raise RuntimeError                        # and after an error inside
    assert (B.YEARS, H.YEARS, H.NAMEPLATE, H.OPERATIONS, H.QUOTA_OPS) == before


def test_every_table_must_be_given():
    with pytest.raises(ValueError):
        with S.use([2019, 2020], NAMEPLATE={}):
            pass
    with pytest.raises(ValueError):
        with S.use([2019, 2021], **T):
            pass


def _applied(year):
    """US credits on cells and China's cell tariff, by year, as the network built for `year` has them."""
    inp = H.load("STEPS")
    net, _, bkw, _, _ = H.network(inp, years=H.YEARS[:6], cal=None, policy=None if year is None else S.known_policy(year))
    return ({y: net.get("credit", {}).get((('cell', 'cath_anode', 'GWh_lfp', 'US'), y), 0.0) for y in H.YEARS[:6]},
            bkw["tariffs"]['cell', 'CHN', 'US'])


def test_known_policy_foresees_nothing():
    years = H.YEARS[:6]
    actual = P.tariffs(years)['cell', 'CHN', 'US']
    assert actual[2025] != actual[2026]
    credit, tariff = _applied(2025)
    assert tariff[2024] == actual[2024] and tariff[2025] == actual[2025]
    assert all(tariff[y] == actual[2025] for y in years if y >= 2025)      # 2026's change is not seen
    assert credit[2025] > 0


def test_known_policy_needs_a_model_year():
    with pytest.raises(ValueError):
        _applied(2019)


def test_policy_by_year_needs_a_limited_view():
    with pytest.raises(ValueError):
        H.run(inputs={"x": 1}, cal={"x": 1}, policy=S.known_policy)
