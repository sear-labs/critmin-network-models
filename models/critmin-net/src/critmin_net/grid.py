"""The grid's transformer chain on critmin-net's engine (docs/grid-scope.md, chain 1): a 2023-2024 backcast.
PRELIMINARY.

Electrical steel (grain-oriented, GOES, and amorphous ribbon) is cut and stacked or wound into cores; copper and
aluminium are drawn into winding conductor; cores and conductor are assembled into transformers in tool #6's four
classes (distribution, pad-mount at wind, solar and storage plants, substation, generator step-up) and into shunt
reactors. On LLNL's regions with Mexico apart from the rest of the world (MEX), because the data show cores and
transformers made there from Chinese and Japanese GOES serving the US (Mexico imported 120-127 kt of GOES a year in
2023-2024, about 60% from China: G296-G303). Built by network.build(), the network passed as data.

critmin-net is built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium prototype by Sara Alavi.

Units: electrical steel and cores in kt (cores in kt of core steel), conductor in kt of metal, transformers in GVA,
reactors in GVAr. Costs are each stage's own cost per unit made, in million USD per kt (USD per kg) or per GVA (USD
per kVA), so the objective is in million USD. A recipe's "output per unit input" is 1 / (t per MVA).

Inputs (load()): data/grid_backcast/anchors.csv, written by scripts/grid_backcast_inputs.py from the frozen rows in
data/grid_2023_2024/ (by id), one row per (group, key, region, year), with its role (an input, or a check held out),
method (direct, derived, stand-in), source ids and a note. load() turns the input rows into the network's inputs
and makes these choices, each because no row gives better:
  * Electrical steel and conductor are bought whole: GOES at its price (DOE's spot price in the US, trade unit
    values elsewhere), conductor at DOE's strip prices. No row gives slab, cathode or ingot prices, so there is no
    base-materials stage yet.
  * Core making costs DOE's step-lap processing adder (D111) over the steel, for stacked and wound cores alike. The
    assembly cost per MVA was derived as the transformer's value less its core steel and conductor, so it already
    carries the core shop's labour; the larger adder from GOES's share of a core's cost (G82, G83) would count it
    twice. The assembly cost is net of D111's adder, so a transformer's total is unchanged.
  * Amorphous ribbon costs DOE's finished amorphous core price (D100) less the same adder, so an amorphous wound
    core costs what DOE says; it takes 1.04 t of ribbon per t of GOES core it replaces.
  * Distribution and pad-mount units take aluminium conductor and wound cores; substation, generator step-up and
    reactors take copper and stacked cores, as the recipes' sources do. No row gives a copper/aluminium split by
    class, so the routes are fixed, not chosen.
  * Core-building scrap is nil (no row gives it); GOES's mill yield is in its price.
  * Core shops' capacity is one pool for stacked and wound cores in a region, and wire plants' one pool in kt of
    copper equivalent (a tonne of aluminium conductor carries the current of two of copper: anchors' Al-to-Cu 2.0).
  * Trade costs (network.build()'s freight): transformers into the US pay freight and insurance as a share of value
    by origin and class, from US imports' CIF less FOB (Comtrade); every other arc, and steel, cores and conductor,
    the default 2%. Land routes from Mexico show almost nothing, as in the data: the haul to the border is not in it.
  * Assembly cost outside the US (second collection): the US adder scaled by each region's non-material cost per MVA
    against the US's on one price basis (makers' revenue per kVA less core steel and conductor; the US value
    escalated by its producer price index), China from China XD and TBEA, the rest of the world from India's listed
    makers and Turkey's Astor, the allies from Japan's output value by size band, class by class. Mexico: the US adder less the labour
    saved at Mexican pay. Each is in the anchors' notes.
  * Tariffs into every region: the US's as in force, and the other regions' members' MFN rates (unweighted) with the
    EU's and China's anti-dumping duties on GOES; preferential rates are not in the rows.

The backcast (solve()) takes 2023 and 2024 with capacity as the inputs give it (nothing is built), and no
calibration: nothing is held to an observed share, so where the model puts production and trade is its own answer,
compared afterwards with observed trade, prices and lead times (check()). Unmet demand is allowed at network's
shortage penalty (5x China's cost of the good), and reported: 2022-2024 were years of long lead times.

US demand may be split into parts (network.build()'s demand_parts): Texas one part, the rest of the US the other, so
Texas is reported at the US price without a node of its own (docs/levels-scope.md).

Rules of origin (params' no_transship): a region exports only what it makes, so goods from China cannot be relayed
through Mexico duty-free (USMCA's rules of origin); without it the first solve did exactly that.

Qualification (network(qualify=True), off by default): US buyers take US-standard units (IEEE C57 at 60 Hz under
DOE's efficiency rule), a good of their own for each class ('<class>_us'), which only the qualified share of a region's
assembly capacity can make (the anchors' qualify rows: DOE's major makers and their plants, utilities' approved lists,
the RUS lists). Each class's capacity in a region is split: the qualified share makes US-standard or IEC units in one
pool, the rest IEC units only. Results are folded back into the class (solve()), with the split in "by_standard".
"""
from pathlib import Path

import pandas as pd

from . import network as N

REGIONS = ['US', 'MEX', 'ALLY', 'CHN', 'ROW']
YEARS = [2023, 2024]
STAGES = ['esteel', 'core', 'winding', 'transformer']
CLASSES = ['distribution', 'padmount', 'substation', 'gsu', 'reactor']
US_STD = '_us'                                   # suffix of the US-standard goods (qualify=True)
WOUND = ('distribution', 'padmount')             # wound cores and aluminium conductor; the rest stacked and copper
AL_CU_EQ = 2.0                                   # t of copper equivalent per t of aluminium conductor (anchors)
ANCHORS = N.RAW / "grid_backcast" / "anchors.csv"


def anchors(path=None):
    """The anchors table (data/grid_backcast/anchors.csv) as a DataFrame."""
    return pd.read_csv(Path(path or ANCHORS), dtype={"year": str})


def load(path=None):
    """The network's inputs from the anchors' input rows, with the choices in the module's notes:
    dict(recipe {class: {"core": t/MVA, "conductor": t/MVA}}, amorphous (t ribbon per t GOES core), capacity
    {(key, region, year): units}, cost {(key, region, year): million USD per kt or GVA}, demand {(class, region,
    year): GVA}, tariffs and freight {(stage, good, exporter, importer): {year: rate or share}})."""
    a = anchors(path)
    a = a[(a.role == "input") & a.year.isin([str(y) for y in YEARS])]
    val = {(r.key, r.region, int(r.year)): r.value for r in a.itertuples()}

    def get(key, region, y):
        v = val.get((key, region, y), val.get((key, "ALL", y)))
        if v is None or pd.isna(v):
            raise KeyError(f"anchors: no input for {key!r}, {region!r}, {y}")
        return float(v)
    y0 = YEARS[0]
    recipe = {}
    for c in CLASSES:
        u = "mvar" if c == "reactor" else "mva"
        recipe[c] = {"core": get(f"core_t_per_{u}|{c}", "ALL", y0), "conductor": get(f"conductor_t_per_{u}|{c}", "ALL", y0)}
    am = get("amorphous_vs_goes_core_mass", "ALL", y0)
    D111 = 220.5                                 # DOE step-lap core processing adder, USD per t (anchors' notes)
    cap, cost, demand = {}, {}, {}
    for r in REGIONS:
        for y in YEARS:
            cap["goes", r, y] = get("goes_capacity", r, y) / 1e3
            cap["amorphous", r, y] = get("amorphous_capacity", r, y) / 1e3
            cap["core", r, y] = get("core_capacity", r, y) / 1e3
            cap["winding", r, y] = get("wire_capacity", r, y) / 1e3
            for c in CLASSES:
                u = "mvar" if c == "reactor" else "mva"
                cap[c, r, y] = get(f"cap_{u}|{c}", r, y) / 1e3
                demand[c, r, y] = get(f"demand_{u}|{c}", r, y) / 1e3
            goes = get("cost_usd_per_t|goes", r if r != "MEX" else "US", y)   # Mexico makes no GOES (capacity 0)
            am_core = get("cost_usd_per_t|amorphous_core", r if r != "MEX" else "US", y)
            cost["goes", r, y] = goes / 1e3
            cost["amorphous", r, y] = (am_core - D111) / am / 1e3      # per t of ribbon
            cost["core", r, y] = D111 / 1e3
            cost["winding_copper", r, y] = get("cost_usd_per_t|wire_cu", "US", y) / 1e3
            cost["winding_aluminium", r, y] = get("cost_usd_per_t|wire_al", "US", y) / 1e3
            for c in CLASSES:
                adder = get(f"assembly_adder_usd_per_mva|{c}", r, y)
                cost[f"assembly_{c}", r, y] = (adder - recipe[c]["core"] * D111) / 1e3
    curve = {}                                   # supply curves (network(curves=True)): steps as shares of capacity
    for r in a[a.group == "curve"].itertuples():
        kind, c, k = r.key.split("|")
        e = curve.setdefault((c, r.region, int(r.year)), {}).setdefault(int(k), {})
        e["share" if kind == "curve_share" else "cost"] = (float(r.value) if kind == "curve_share"
                                                           else (float(r.value) - recipe[c]["core"] * D111) / 1e3)
    curve = {key: [(b[k]["share"], b[k]["cost"]) for k in sorted(b)] for key, b in curve.items()}
    qualify = {(r.key.split("|")[1], r.region, int(r.year)): float(r.value) for r in a[a.group == "qualify"].itertuples()}
    queue = {(r.key.split("|")[1], r.region): float(r.value) / 1e3 for r in a[a.group == "queue"].itertuples()
             if int(r.year) == YEARS[0]}             # orders owed at the start of the first year, GVA
    home = {}                                    # buyers' rules: (class, exporter, importer, year) -> share of demand
    for r in a[a.group == "home"].itertuples():
        _, c, x = r.key.split("|")              # exporters joined by '+' are capped together
        home[c, tuple(x.split("+")) if "+" in x else x, r.region, int(r.year)] = float(r.value)
    return dict(recipe=recipe, amorphous=am, capacity=cap, cost=cost, demand=demand, tariffs=tariffs(a),
                freight=freight(a), curve=curve, qualify=qualify, queue=queue, home=home)


TARIFF_GOODS = {"goes": [('esteel', 'goes')], "cores": [('core', 'stacked'), ('core', 'wound')],
                "wire_cu": [('winding', 'copper')], **{c: [('transformer', c)] for c in CLASSES}}


def _by_arc(a, group):
    """{(stage, good, exporter, importer): {year: value}} from the anchors' rows of a group keyed 'group|good|exp->imp'."""
    out = {}
    for r in a[(a.group == group) & a.year.isin([str(y) for y in YEARS])].itertuples():
        _, good, route = r.key.split("|")
        exp, imp = route.split("->")
        if good in TARIFF_GOODS and imp in REGIONS and exp in REGIONS and exp != imp and pd.notna(r.value):
            for g in TARIFF_GOODS[good]:
                out.setdefault(g + (exp, imp), {})[int(r.year)] = float(r.value)
    return out


def tariffs(a):
    """{(stage, good, exporter, importer): {year: rate}} from the anchors' tariff rows for the model's years, arc by
    arc. Where the anchors give none (a stand-in each): amorphous ribbon pays GOES's rate, reactors into the US
    (HS 8504.50) the substation rates (8504.23), and copper conductor from outside China and aluminium conductor
    nothing (their MFN rates are not in the rows)."""
    out = _by_arc(a, "tariff")
    for x in REGIONS:
        for m in REGIONS:
            for src, dst in ((('esteel', 'goes'), ('esteel', 'amorphous')), (('transformer', 'substation'), ('transformer', 'reactor'))):
                if src + (x, m) in out and dst + (x, m) not in out:
                    out[dst + (x, m)] = dict(out[src + (x, m)])
    return out


def freight(a):
    """{(stage, good, exporter, importer): {year: share of value}} from the anchors' freight rows (transformers into the
    US by origin); arcs not given take network's default."""
    return _by_arc(a, "freight")


def cls(g):
    """The class of a transformer good or process's last element (a US-standard good's class without its suffix)."""
    return g[:-len(US_STD)] if g.endswith(US_STD) else g


def sets(inputs, qualify=False):
    """The transformer chain's sets: processes and recipes from inputs["recipe"] and inputs["amorphous"].
    qualify: a US-standard good per class, made by a route of its own, and IEC units by a second route in qualified
    plants (('transformer', core, metal, 'q', class)), so the two can share the qualified capacity (network())."""
    R = inputs["recipe"]
    out_t = {'esteel': ['goes', 'amorphous'], 'core': ['stacked', 'wound'], 'winding': ['copper', 'aluminium'],
             'transformer': list(CLASSES) + ([c + US_STD for c in CLASSES] if qualify else [])}
    procs, recipe = [], {}

    def add(p, r):
        procs.append(p); recipe[p] = r
    add(('esteel', 'goes'), {})                  # bought whole (see the notes): a source, like a mine
    add(('esteel', 'amorphous'), {})
    add(('core', 'goes', 'stacked'), {('esteel', 'goes'): 1.0})
    add(('core', 'goes', 'wound'), {('esteel', 'goes'): 1.0})
    add(('core', 'amorphous', 'wound'), {('esteel', 'amorphous'): 1.0 / inputs["amorphous"]})
    add(('winding', 'copper'), {})
    add(('winding', 'aluminium'), {})
    for c in CLASSES:
        core, metal = ('wound', 'aluminium') if c in WOUND else ('stacked', 'copper')
        rc = {('core', core): 1.0 / R[c]["core"], ('winding', metal): 1.0 / R[c]["conductor"]}
        add(('transformer', core, metal, c), rc)
        if qualify:
            add(('transformer', core, metal, 'q', c), dict(rc))
            add(('transformer', core, metal, c + US_STD), dict(rc))
    goods = [(s, g) for s in STAGES for g in out_t[s]]
    units = {g: ('GVAr' if g[0] == 'transformer' and cls(g[1]) == 'reactor' else 'GVA' if g[0] == 'transformer' else 'kt')
             for g in goods}
    return dict(minerals=[], stages=list(STAGES), goods=goods, mineral_of={g: None for g in goods}, processes=procs,
                recipe=recipe, out_t=out_t, units=units, max_cap={s: 1e12 for s in STAGES},
                init_capacity={s: 0.0 for s in STAGES}, init_active=1, max_new_units=0,
                short_stages=('transformer',), value_alone=(), short_gwh={})


def cap_key(p):
    """The capacity key of process p in inputs["capacity"]."""
    s = p[0]
    return cls(p[-1]) if s in ('esteel', 'transformer') else s     # core and winding: one pool per region


def cost_key(p):
    """The cost key of process p in inputs["cost"]."""
    s = p[0]
    if s == 'esteel':
        return p[-1]
    if s == 'core':
        return 'core'
    if s == 'winding':
        return f"winding_{p[1]}"
    return f"assembly_{cls(p[-1])}"


def network(inputs, years=None, texas=None, curves=False, qualify=False, queue=False, home=False):
    """(net, params, build options) for network.build(), from inputs (load()'s).

    texas: {(class, year): Texas's share of US demand} (or None): US demand split into parts 'TX' and 'rest_US'
      (demand_parts), sharing the US balance and price.
    curves: each region's transformer assembly as a stepped supply curve (inputs["curve"], from the anchors' curve
      rows): a step per maker whose revenue per kVA is in the rows, cheapest first, then an emergency step above
      capacity at the overtime premium. The node's own cost becomes the cheapest step's, its capacity the steps'
      sum, and network.build()'s cost_curve adds each step's cost over it. Off by default (one cost per region).
    qualify: US demand is for US-standard units, made only in the qualified share of each region's capacity
      (inputs["qualify"]); the qualified share makes them or IEC units in one pool, the rest IEC units only. With
      curves, a class's routes in a region share its steps. Off by default (any plant serves any buyer).
    queue: an order queue (network.build()'s params["backlog"]): demand unmet in a year is still owed the next, at the
      shortage penalty for each year it waits, starting from the queue owed at the start of the first year
      (inputs["queue"], the anchors' queue rows: a year's demand times 2022's lead time over 2019's). Off by default
      (unmet demand is lost).
    home: buyers' rules outside the US (network.build()'s import_cap): a region's imports of a class from an exporter
      at most the share of its demand its rules leave open to that exporter (inputs["home"], the anchors' home rows).
      Off by default (every buyer imports from anywhere at cost)."""
    Y = list(years or YEARS)
    net = sets(inputs, qualify)
    qs = inputs.get("qualify", {})

    def share(p, r, y):                          # the part of a class's capacity on route p
        if not qualify or p[0] != 'transformer':
            return 1.0
        q = qs[cls(p[-1]), r, y]
        return 0.0 if p[-1].endswith(US_STD) else q if p[-2] == 'q' else 1.0 - q
    cap, cost = inputs["capacity"], inputs["cost"]
    init_cap, pools = {}, []
    for r in REGIONS:
        for s, coef in (('core', {}), ('winding', {'aluminium': AL_CU_EQ})):
            nodes = [p + (r,) for p in net["processes"] if p[0] == s]
            pools.append({n: coef.get(n[1], 1.0) for n in nodes})
            for i, n in enumerate(nodes):        # the pool's capacity on its first node (coef 1); the rest none
                init_cap[n] = {y: (cap[s, r, y] if i == 0 else 0.0) for y in Y}
        for p in net["processes"]:
            if p[0] in ('esteel', 'transformer'):
                init_cap[p + (r,)] = {y: cap[cap_key(p), r, y] * share(p, r, y) for y in Y}
        if qualify:                              # the qualified share: US-standard and IEC units in one pool
            for p in net["processes"]:
                if p[0] == 'transformer' and p[-2] == 'q':
                    pools.append({p + (r,): 1.0, p[:-2] + (p[-1] + US_STD, r): 1.0})
    costs = {}
    for s in STAGES:
        pc = {p[1:] + (r, y): float(cost[cost_key(p), r, y]) for p in net["processes"] if p[0] == s
              for r in REGIONS for y in Y}
        costs[s] = (pc, {k: 0.0 for k in pc}, {k: 0.0 for k in pc})
    curve_terms = []
    if curves:
        for c in CLASSES:
            ps = [p for p in net["processes"] if p[0] == 'transformer' and cls(p[-1]) == c]
            for r in REGIONS:
                for y in Y:
                    steps = inputs["curve"][c, r, y]
                    base = cap[c, r, y]
                    for p in ps:
                        init_cap[p + (r,)][y] = base * share(p, r, y) * sum(sh for sh, _ in steps)
                        costs['transformer'][0][p[1:] + (r, y)] = steps[0][1]
                    curve_terms.append(([p + (r,) for p in ps], y, [(base * sh, cst - steps[0][1]) for sh, cst in steps]))
    dem = {(('transformer', c), r, y): v for (c, r, y), v in inputs["demand"].items() if y in Y}
    if qualify:                                  # US buyers take US-standard units only
        for (c, r, y), v in inputs["demand"].items():
            if y in Y:
                dem[('transformer', c + US_STD), r, y] = v if r == 'US' else 0.0
                if r == 'US':
                    dem[('transformer', c), r, y] = 0.0
    net.update(years=Y, cost=costs, lumpy=False, demand=dem)
    params = dict(regions=list(REGIONS), alpha={r: 1.0 for r in REGIONS}, import_coef={r: 1.0 for r in REGIONS},
                  region_share={r: 0.0 for r in REGIONS}, init_cap=init_cap, observed_to=max(Y),
                  ship_value_share=N.SHIP_VALUE_SHARE, shortage_mult=N.SHORTAGE_MULT, build_every=1,
                  no_transship=True,              # rules of origin: no relaying China's goods via Mexico
                  short_last=qualify)             # unmet demand in 2024 too (nothing is built); with qualify only, so
                                                  # the default backcast is as it was
    if queue:                                     # orders owed at the start: the US's, by class
        params["backlog"] = {"initial": {(c + (US_STD if qualify else ''), r): v
                                         for (c, r), v in inputs.get("queue", {}).items()}}
    bkw = dict(pools=pools, tariffs={k: {y: v for y, v in t.items() if y in Y} for k, t in inputs["tariffs"].items()},
               freight={k: {y: v for y, v in t.items() if y in Y} for k, t in inputs.get("freight", {}).items()})
    if qualify:                                  # US-standard units pay their class's tariffs and freight
        for k in ("tariffs", "freight"):
            bkw[k].update({(s, g + US_STD, *rest): dict(t) for (s, g, *rest), t in list(bkw[k].items())
                           if s == 'transformer' and g in CLASSES})
    if curve_terms:
        bkw["cost_curve"] = curve_terms
    if home:                                      # buyers' rules: imports from an exporter <= a share of demand
        cap_ = {}
        for (c, x, r, y), v in inputs.get("home", {}).items():
            if y in Y:
                cap_.setdefault(('transformer', c + (US_STD if qualify and r == 'US' else ''), x, r), {})[y] = v
        bkw["import_cap"] = cap_
    if texas:
        bkw["demand_parts"] = {(('transformer', c + (US_STD if qualify else '')), 'US', y):
                               {'TX': {"share": s}, 'rest_US': {"share": 1.0 - s}}
                               for (c, y), s in texas.items() if y in Y}
    return net, params, bkw


def solve(inputs=None, years=None, texas=None, env=None, curves=False, qualify=False, queue=False, home=False,
          **changes):
    """Solve the network as an LP (capacity as given in every year: nothing is built), returning dict(status, obj,
    output {(stage, good, region, year): units}, flows {(stage, good, from, to, year): units}, price {(good, region,
    year): the balance's dual}, unmet {(good name, region, year): units}, parts (demand_parts' served, by part),
    demand (the inputs')).
    curves, qualify, queue, home: network()'s (supply curves, US-standard units, the order queue, buyers' rules
      outside the US; off by default). With
      queue, unmet is the queue at each year's end (still owed), out["queue_start"] the queue owed at the start, and
      out["delivered"] {(class, region, year): units} what was delivered. With qualify, output, flows and
      unmet are summed over each class's goods and the US price of a class is its US-standard good's; the unsummed
      output and flows are in "by_standard".
    changes: build() options over network()'s (tariffs=, extra_demand=, ...)."""
    import gurobipy as gp
    inputs = inputs or load()
    net, params, bkw = network(inputs, years=years, texas=texas, curves=curves, qualify=qualify, queue=queue,
                               home=home)
    bkw.update(changes)
    m = gp.Model('grid', env=env) if env is not None else gp.Model('grid')
    m.Params.OutputFlag = 0
    obj, h = N.build(m, params, net=net, **bkw)
    m.setObjective(obj, gp.GRB.MINIMIZE); m.optimize()
    if m.Status != gp.GRB.OPTIMAL:
        return dict(status=m.Status)
    out = dict(status=m.Status, obj=m.ObjVal, output={}, flows={}, parts=N.parts_served(h))
    for (n, y), v in h["prod"].items():
        if v.X > 1e-9:
            k = (n[0], n[-2], n[-1], y)
            out["output"][k] = out["output"].get(k, 0.0) + v.X
    for s in net["stages"]:
        for (k, y), v in h["flow"][s].items():
            if v.X > 1e-9:
                a = h["trade"][s][k]
                key = (s, a[-3], a[-2], a[-1], y)
                out["flows"][key] = out["flows"].get(key, 0.0) + v.X
    out["price"] = {k: c.Pi for k, c in h["bal_all"].items()}
    out["unmet"] = {k: v.X for k, v in h["short"].items() if v.X > 1e-9}
    out["demand"] = dict(inputs["demand"])
    if queue:
        out["queue_start"] = {(cls(g), r): v for (g, r), v in params["backlog"]["initial"].items()}
    if qualify:
        out["by_standard"] = dict(output=dict(out["output"]), flows=dict(out["flows"]))
        for part in ("output", "flows", "unmet"):
            folded = {}
            for k, v in out[part].items():
                k2 = _fold(k)
                folded[k2] = folded.get(k2, 0.0) + v
            out[part] = folded
        for ((s, g), r, y), pi in list(out["price"].items()):
            if s == 'transformer' and g.endswith(US_STD) and r == 'US':
                out["price"][(s, cls(g)), r, y] = pi
    if queue:                                     # delivered = new orders + owed at the start - owed at the end
        Ys = sorted(net["years"])
        out["delivered"] = {}
        for (c, r, y), d in inputs["demand"].items():
            if y in Ys:
                before = (out["queue_start"].get((c, r), 0.0) if y == Ys[0]
                          else out["unmet"].get((c, r, Ys[Ys.index(y) - 1]), 0.0))
                out["delivered"][c, r, y] = d + before - out["unmet"].get((c, r, y), 0.0)
    return out


def _fold(k):
    """A result key with any US-standard good named by its class."""
    return tuple(_fold(e) if isinstance(e, tuple) else cls(e) if isinstance(e, str) else e for e in k)


HS_CLASSES = {"850421": ('distribution',), "850422": ('padmount',), "850423": ('substation', 'gsu')}


def check(out, path=None):
    """The backcast against the anchors' check rows, which no input used: a DataFrame of (metric, year, model,
    observed, unit, note). The model's import values are its flows at the US price (2019-basis prices, so values
    read low against 2023-2024's); HS 850421 is compared with distribution, 850422 with pad-mount (it also holds
    large distribution and small power units) and 850423 with substation and step-up units."""
    a = anchors(path)
    a = a[a.role == "check"]
    obs = {(r.key, r.region, r.year): r.value for r in a.itertuples()}
    rows = []

    def add(metric, y, model, observed, unit, note=""):
        rows.append(dict(metric=metric, year=y, model=model, observed=observed, unit=unit, note=note))
    F, O, P = out["flows"], out["output"], out["price"]
    for y in YEARS:
        ys = str(y)
        add("China GOES output", y, O.get(('esteel', 'goes', 'CHN', y), 0.0), obs.get(("goes_t", "CHN", ys), float("nan")) / 1e3,
            "kt", "G44, G45 (SECONDARY); China's GOES capacity input is below them")
        us_goes = {x: F.get(('esteel', 'goes', x, 'US', y), 0.0) for x in REGIONS if x != 'US'}
        add("US GOES imports", y, sum(us_goes.values()), obs.get(("import_t|goes|WORLD->US", "WORLD", ys), float("nan")) / 1e3, "kt")
        add("US GOES imports from ALLY", y, us_goes['ALLY'], obs.get(("import_t|goes|ALLY->US", "ALLY", ys), float("nan")) / 1e3, "kt")
        mex = {x: F.get(('esteel', 'goes', x, 'MEX', y), 0.0) for x in REGIONS if x != 'MEX'}
        add("Mexico GOES imports", y, sum(mex.values()), obs.get(("import_t|goes|WORLD->MEX", "WORLD", ys), float("nan")) / 1e3, "kt")
        add("Mexico GOES imports from China", y, mex['CHN'], obs.get(("import_t|goes|CHN->MEX", "CHN", ys), float("nan")) / 1e3, "kt")
        add("US GOES output", y, O.get(('esteel', 'goes', 'US', y), 0.0), float("nan"), "kt",
            "not public (G5); Cliffs met 12-20% of US GOES demand in 2015-2019 (G12)")
        for hs, cs in HS_CLASSES.items():
            tot = obs.get((f"import_usd|{hs}|WORLD->US", "WORLD", ys), float("nan"))
            model = {x: sum(F.get(('transformer', c, x, 'US', y), 0.0) * P[('transformer', c), 'US', y] for c in cs)
                     for x in REGIONS if x != 'US'}
            mt = sum(model.values())
            add(f"US imports, HS {hs} ({'+'.join(cs)})", y, mt, tot / 1e6, "million USD")
            for x in ('MEX', 'ALLY', 'CHN', 'ROW'):
                o = obs.get((f"import_usd|{hs}|{x}->US", x, ys), float("nan"))
                add(f"  share from {x}", y, model[x] / mt if mt else float("nan"), o / tot, "share of HS imports")
        for cs, key in ((('distribution',), "import_share|distribution"), (('substation', 'gsu'), "import_share|lpt")):
            use = out.get("delivered", out["demand"])   # with the queue, US use is what was delivered
            dem = sum(use[c, 'US', y] for c in cs)
            imp = sum(F.get(('transformer', c, x, 'US', y), 0.0) for c in cs for x in REGIONS if x != 'US')
            add(f"US import share, {'+'.join(cs)}", y, imp / dem if dem else float("nan"),
                obs.get((key, "US", ys), float("nan")), "share of US use",
                "observed: distribution 25-30% (CRS); large power transformers about 80% (NIAC)")
        un = sum(v for (g, r, yy), v in out["unmet"].items() if r == 'US' and yy == y)
        add("US demand unmet", y, un, float("nan"), "GVA",
            f"observed lead times: distribution {obs.get(('order_to_delivery_mo|distribution', 'US', ys))} months, "
            f"large power {obs.get(('order_to_delivery_mo|lpt', 'US', ys))} months (2019: 2.5 and 12)")
        if "delivered" in out:                    # queue=True: the wait the queue implies (Little's law), against
            D = out["delivered"]                  # the lead times quoted; 2019's lead time is the time to make
            for cs, key in ((('distribution',), "distribution"), (('padmount',), "distribution"),
                            (('substation', 'gsu'), "lpt")):
                q = sum(out["unmet"].get((c, 'US', y), 0.0) for c in cs)
                d = sum(D.get((c, 'US', y), 0.0) for c in cs)
                base = obs.get((f"order_to_delivery_mo|{key}", "US", "2019"), float("nan"))
                add(f"US order to delivery, {'+'.join(cs)}", y, base + 12 * q / d if d else float("nan"),
                    obs.get((f"order_to_delivery_mo|{key}", "US", ys), float("nan")), "months",
                    f"model: 2019's {base} months + 12 x queue at year end / delivered; observed: {key}'s")
    return pd.DataFrame(rows)
