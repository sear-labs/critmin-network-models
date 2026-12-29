"""Region sets for the battery network, and the switch between them.

LLNL (the default): US, ALLY, CHN, ROW and SPC (the DRC), LLNL's regions (LLNL-TR-859392). Every committed result
uses it.

EUR (0.19.0, opt-in): ALLY split in two. EUR is the EU-27 with the United Kingdom and Norway (Jones, 2026-12-15);
OTHER_ALLY is the rest of ALLY (Australia, Canada, Japan, Korea, New Zealand, the Philippines, Turkey and the other
treaty allies). Austria, in the EU but not NATO, moves from ROW to EUR. Countries map by regions.csv's region_eur.

    from critmin_net import regions
    with regions.use("EUR"):
        ...                                    # battery and horizon build and solve on the six regions

The switch changes the battery model's region list in place (battery.REGIONS), so code that loops over it sees
the active set. Region-keyed constants (costs, lead times, capacities) are read through get(): a value given for a
split region is used; otherwise the parent region's (ALLY's) is, and the key is recorded in BORROWED, so what EUR
still takes from ALLY is listed rather than hidden (borrowed()). The grid and REE chains keep LLNL's regions.
"""
from contextlib import contextmanager

SETS = {
    "LLNL": ['US', 'ALLY', 'CHN', 'ROW', 'SPC'],
    "EUR": ['US', 'EUR', 'OTHER_ALLY', 'CHN', 'ROW', 'SPC'],
}
PARENT = {'EUR': 'ALLY', 'OTHER_ALLY': 'ALLY'}
COLUMN = {"LLNL": "region", "EUR": "region_eur"}          # regions.csv's column for each set
ALLIES = {"LLNL": ('US', 'ALLY'), "EUR": ('US', 'EUR', 'OTHER_ALLY')}   # the US and its allies (onshoring)

_active = ["LLNL"]
BORROWED = set()                                          # {(what, region)}: values a split region took from ALLY


def active():
    """The active set's name."""
    return _active[0]


def names():
    """The active set's regions, in order."""
    return list(SETS[_active[0]])


def allies():
    """The US and its allies in the active set."""
    return ALLIES[_active[0]]


def column():
    """regions.csv's column for the active set."""
    return COLUMN[_active[0]]


def get(d, r, what=None, default=KeyError):
    """d[r], or for a split region without its own value, its parent's (recorded in BORROWED under `what`)."""
    if r in d:
        return d[r]
    p = PARENT.get(r)
    if p is not None and p in d:
        BORROWED.add((what or "?", r))
        return d[p]
    if default is KeyError:
        raise KeyError(r)
    return default


def expand(d, what=None):
    """A copy of a region-keyed dict with every region of the active set, split regions taking their parent's value
    where they have none of their own (recorded in BORROWED). Keys of regions not in the set are kept."""
    out = dict(d)
    for r in names():
        if r not in out and PARENT.get(r) in d:
            out[r] = d[PARENT[r]]
            BORROWED.add((what or "?", r))
    return out


def borrowed():
    """Sorted list of (what, region) the split regions took from ALLY since the set was switched on."""
    return sorted(BORROWED)


def select(name):
    """Switch to region set `name` and stay there (a worker process that runs only that set); returns the set
    it replaced. Inside one process, prefer use()."""
    if name not in SETS:
        raise ValueError(f"region set {name!r}: one of {sorted(SETS)}")
    from critmin_net import battery as B
    prev = _active[0]
    _active[0] = name
    B.REGIONS[:] = SETS[name]
    BORROWED.clear()
    return prev


@contextmanager
def use(name):
    """Switch to region set `name` for the block, then back. (A context manager: keep it in a with block; one
    entered by hand and dropped switches back when it is garbage-collected.)"""
    from critmin_net import battery as B
    prev = select(name)
    try:
        yield
    finally:
        _active[0] = prev
        B.REGIONS[:] = SETS[prev]
