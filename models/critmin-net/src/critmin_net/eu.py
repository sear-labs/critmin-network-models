"""The European region (EUR: the EU-27, the UK and Norway) in the battery horizon, 0.19.0, on the EUR region set
(regions.use("EUR")): the EU's Critical Raw Materials Act benchmarks as constraints, a strategic reserve as a design
choice, and the file exchange with an outside energy model that buys cells in EUR.

Design and uncertainty. What this module adds are choices a planner makes (design variables): the benchmarks'
levels, whether each binds, the reserve's size and stages; with horizon.build()'s tariffs, onshoring floor and
capacity caps. Demand, closures and costs stay the uncertain side (horizon.KNOBS, scenarios).

Critical Raw Materials Act (Regulation (EU) 2024/1252, Article 5(1)), benchmarks for 2030, each a share of the
Union's annual consumption of strategic raw materials, here of the minerals in the batteries placed in EUR that year
(the model's consumption; the Act's covers every use, so these are the battery chain's share of it):
    extraction       EUR's mines (and expansions) make at least 10% of it, mineral by mineral
    processing       EUR's refining (primary and recycled; graphite: anode material) makes at least 40%
    recycling        EUR's recycling (hydromet+ and pyromet+, main metal and co-products) makes at least 25%
    single_country   at most 65% of EUR's apparent consumption of each good of a processing stage (made plus
                     imported less exported) comes from one third country: China, and the DRC (the two regions
                     that are single countries). (network.build()'s import_cap measures against final demand,
                     which intermediate goods lack, so this is its own constraint.)
All four are soft (a shortfall costs `penalty` per kg or kWh; reported in h["crma_short"]), or hard with penalty
None. From `from_year` (2030) and held after; none in the observed years. The Act's benchmarks are not binding
on firms, so each is a scenario switch, not current law: none is on by default.

Not yet modelled: the Batteries Regulation's recycled-content minimums (Regulation (EU) 2023/1542, Article 8) need
the origin of the metal in each cell placed in EUR, which the network does not trace.

The exchange (one round of a soft link; eu_link.py runs the loop):
    demand file   CSV year, chemistry, gwh: cells the energy model adds in EUR that year (GWh of cells, new
                  capacity, not the stock), chemistry one of the horizon's (lfp, nmc_hi, nmc_lo, ...);
                  read_demand() makes horizon.build()'s extra_demand of it, on EUR's cell balance.
    price file    CSV year, chemistry, usd_per_kwh: EUR's cell price, the dual of EUR's cell balance divided by the
                  year's discount weight, so each year is in its own 2024 US dollars (the model's); write_price().
Currency and technology names stay on the energy model's side of the link: eu_link.py's EUR_PER_USD and TECH map
them, each stated in the files' headers.
"""
import csv
from pathlib import Path

from . import battery as B
from . import network as N
from . import regions as R

REGION = 'EUR'
SELECTED = N.RAW / "battery_eur" / "selected.csv"
CRMA = dict(extraction=0.10, processing=0.40, recycling=0.25, single_country=0.65)
CRMA_FROM = 2030
CRMA_PENALTY = 100.0           # USD per kg short (as the onshoring floor's, horizon.KNOBS floor_penalty)
CRMA_STAGES = ('refine', 'pcam', 'cath', 'anode', 'cell')     # the single-country cap's stages
THIRD_COUNTRIES = ('CHN', 'SPC')                               # the regions that are one country each


def values(kind=None):
    """The rows of battery_eur/selected.csv (the values EUR and OTHER_ALLY have of their own, each with its sources
    in battery_eur/'s collections and the arithmetic), as dicts with value and year as numbers; of one kind if
    given. Kinds: cost (battery.costs()'s keys), share (stage:key, a region's share of the world's output, taken
    from take_from's regions in proportion), ev_share (a region's share of world EV battery demand, taken from
    take_from), table (horizon's region-keyed tables: NAMEPLATE, LEAD:<stage>, HYDROMET_MT, HYDROMET_CAPEX,
    GREENFIELD, ROYALTY, PYRO_CAP, CAPEX), tariff (key stage, take_from the exporter: an importer's rate)."""
    if not SELECTED.exists():
        return []
    out = []
    with open(SELECTED, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if kind is None or row["kind"] == kind:
                row = dict(row, value=float(row["value"]), year=int(row["year"]) if row["year"] else None)
                out.append(row)
    return out


def _check():
    if REGION not in R.names():
        raise ValueError("eu: switch to the EUR region set first (regions.use('EUR'))")


def need(inputs, region=REGION):
    """{(mineral, year): kt} in the batteries placed in `region` (demand x intensity)."""
    I = inputs["intensity"]
    out = {}
    for (u, c, r, y), gwh in inputs["demand"].items():
        if r == region:
            for m, kg in I[c].items():
                out[m, y] = out.get((m, y), 0.0) + gwh * kg
    return out


def _made(h, net, kind, region):
    """{(mineral, year): linear expression}: what `region` makes of each mineral by `kind` (extraction, processing,
    recycling), co-products included."""
    co = net.get("coproducts", {})
    out = {}

    def add(m, y, e):
        out[m, y] = out[m, y] + e if (m, y) in out else e
    for (n, y), v in h["prod"].items():
        if n[-1] != region:
            continue
        p = n[:-1]
        if kind == 'extraction':
            if p[0] == 'mine' and (len(p) == 2 or p[1] == 'expand'):
                add(p[-1], y, v)
        elif kind == 'processing':
            if p[0] == 'refine':
                add(p[2], y, v)
                for (s, x), k in co.get(p, {}).items():
                    add(x, y, k * v)
            elif p[0] == 'anode':
                add('graphite', y, v)
        elif kind == 'recycling':
            if (p[0] == 'refine' and p[1].startswith('bm_')) or (p[0] == 'mine' and p[1].startswith('pyro_')):
                add(p[2], y, v)
                for (s, x), k in co.get(p, {}).items():
                    add(x, y, k * v)
    return out


def crma_constraints(m, h, net, inputs, targets=None, penalty=CRMA_PENALTY, from_year=CRMA_FROM, region=REGION):
    """The extraction, processing and recycling benchmarks on gurobipy model m (horizon.build()'s handles h).
    targets: {kind: share or {year: share}} for the kinds to impose (CRMA's levels by default, every kind given);
    penalty: USD per kg short, or None for hard. Returns ({(kind, mineral, year): constraint}, penalty expression);
    the shortfalls are h["crma_short"]."""
    from gurobipy import quicksum
    _check()
    targets = dict(CRMA if targets is None else targets)
    sc = targets.pop('single_country', None)
    use = need(inputs, region)
    out, short = {}, h.setdefault("crma_short", {})
    for kind, share in targets.items():
        made = _made(h, net, kind, region)
        for (mn, y), kt in use.items():
            f = share.get(y, share.get(max(k for k in share if k <= y), 0.0) if any(k <= y for k in share)
                          else 0.0) if isinstance(share, dict) else share
            if y < from_year or y in B.YEARS or kt <= 0 or f <= 0:
                continue
            if kind == 'recycling' and mn == 'graphite':       # graphite is not recovered in the network
                continue
            s = m.addVar() if penalty is not None else 0.0
            if penalty is not None:
                short[kind, mn, y] = s
            out[kind, mn, y] = m.addConstr(made.get((mn, y), 0.0) + s >= f * kt)
    if sc:
        for (s, b, x, y), c in single_country(m, h, net, sc, penalty, from_year, region).items():
            out['single_country', (s, b, x), y] = c
    pen = (quicksum(penalty * h["weight"](y) * s for (_, _, y), s in short.items()) if penalty is not None
           else 0.0)
    return out, pen


def single_country(m, h, net, share=CRMA["single_country"], penalty=CRMA_PENALTY, from_year=CRMA_FROM,
                   region=REGION, exporters=THIRD_COUNTRIES, stages=CRMA_STAGES):
    """Imports into `region` from each exporter of each good of `stages` at most `share` of the region's apparent
    consumption of it (made + imported - exported), from from_year. Shortfalls (soft) join h["crma_short"] under
    ('single_country', (stage, good, exporter), year). Returns {(stage, good, exporter, year): constraint}."""
    from gurobipy import quicksum
    _check()
    short, out = h.setdefault("crma_short", {}), {}
    for s in stages:
        for b in net["out_t"][s]:
            nodes = [n for n in h["N"][s] if n[-1] == region and n[-2] == b]
            arcs = [(k, a) for k, a in enumerate(h["trade"][s]) if a[-3] == b and region in a[-2:]]
            for y in h["Y"]:
                if y < from_year or y in B.YEARS:
                    continue
                made = quicksum(h["prod"][n, y] for n in nodes if (n, y) in h["prod"])
                imp = {x: quicksum(h["flow"][s][k, y] for k, a in arcs if a[-1] == region and a[-2] == x)
                       for x in {a[-2] for _, a in arcs if a[-1] == region}}
                exp = quicksum(h["flow"][s][k, y] for k, a in arcs if a[-2] == region)
                apparent = made + quicksum(imp.values()) - exp
                for x in exporters:
                    if x not in imp:
                        continue
                    v = m.addVar() if penalty is not None else 0.0
                    if penalty is not None:
                        short['single_country', (s, b, x), y] = v
                    out[s, b, x, y] = m.addConstr(imp[x] - v <= share * apparent)
    return out


def reserve(stages=('refine',), region=REGION, max=None, initial=None, from_year=2025, hold_share=None):
    """A strategic reserve held by `region` (a design variable): a network.build() stockpile spec for its own
    stages, beside the horizon's yards. max: {(stage, region): ceiling, every good summed} (kt or GWh); None leaves
    the size to the model (it holds stock only where that pays: against a closure or a price step it foresees)."""
    return dict(regions=[region], stages=list(stages), max=dict(max or {}), initial=dict(initial or {}),
                from_year=from_year, hold_share=hold_share, hold_unit={}, end_at_least_start=True)


# ---- the exchange
def read_demand(path, region=REGION):
    """horizon.build()'s extra_demand from a demand file: {(('cell', 'GWh_<chemistry>'), region, year): GWh}."""
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(line for line in f if not line.startswith("#")):
            key = (('cell', f"GWh_{row['chemistry']}"), region, int(row['year']))
            out[key] = out.get(key, 0.0) + float(row['gwh'])
    return out


def cell_price(h, region=REGION, years=None):
    """{(chemistry, year): USD per kWh}: the dual of `region`'s cell balance over the year's discount weight."""
    out = {}
    for (g, r, y), c in h["bal_all"].items():
        if r == region and g[0] == 'cell' and (years is None or y in years):
            out[g[1][4:], y] = c.Pi / h["weight"](y)
    return out


def write_price(path, price, header=()):
    """Write {(chemistry, year): USD per kWh} as the price file; header: comment lines (the units, the run)."""
    path = Path(path)
    with open(path, "w", newline="", encoding="utf-8") as f:
        for line in header:
            f.write(f"# {line}\n")
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["year", "chemistry", "usd_per_kwh"])
        for (c, y), v in sorted(price.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            w.writerow([y, c, f"{v:.6f}"])
    return path
