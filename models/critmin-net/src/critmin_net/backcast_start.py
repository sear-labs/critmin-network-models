"""Start the battery horizon in earlier years, to test it over more than one year ahead (docs/backcast-2020.md).

The model's observed years are battery.YEARS (2023 and 2024), and what was measured then sits in module tables beside
them (nameplate cell capacity, known operations, quotas). use() swaps both for the length of a with block, as
regions.use() swaps the region set, so the code that reads them builds and solves from the other start; outside the
block nothing changes. The caller brings its own inputs for those years (battery.load()'s structure).

    from critmin_net import backcast_start as S, horizon as H
    with S.use([2019, 2020], NAMEPLATE={("cell", "CHN"): ...}, OPERATIONS={}, QUOTA_OPS={}):
        cal = H.calibrate(inputs, fit=False)
        r = H.run(inputs=inputs, cal=cal, foresight=5, until=2025, policy=S.known_policy)
"""
from contextlib import contextmanager

from . import battery as B
from . import horizon as H

TABLES = ("NAMEPLATE", "OPERATIONS", "QUOTA_OPS")     # what was measured in the observed years


@contextmanager
def use(years, **tables):
    """Observed years `years` (whole, in a row), the horizon from the first of them to its usual end, and the TABLES
    for them. Every table must be given: a table left at 2024's would carry 2024 into an earlier start."""
    years = list(years)
    if not years or years != list(range(years[0], years[-1] + 1)) or years[-1] >= H.YEARS[-1]:
        raise ValueError(f"years: whole years in a row, before {H.YEARS[-1]}, got {years}")
    if set(tables) != set(TABLES):
        raise ValueError(f"tables: exactly {TABLES}, got {sorted(tables)}")
    old = (list(B.YEARS), list(H.YEARS), {t: getattr(H, t) for t in TABLES})
    B.YEARS[:] = years                               # in place: horizon and eu read these lists
    H.YEARS[:] = range(years[0], old[1][-1] + 1)
    for t, v in tables.items():
        setattr(H, t, v)
    try:
        yield
    finally:
        B.YEARS[:], H.YEARS[:] = old[0], old[1]
        for t, v in old[2].items():
            setattr(H, t, v)


def known_policy(year):
    """Policy as a decision-maker in `year` knew it: that year's tariffs and credits, taken to continue (for run()'s
    policy=). The DRC's cobalt quota (from 2026) is left out."""
    return dict(known_to=year, drc_quota=False)
