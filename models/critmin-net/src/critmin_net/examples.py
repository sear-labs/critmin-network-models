"""Worked examples of the engine's patterns, small enough to check by hand. Round numbers, not data.

byproduct(): a minor metal whose host is outside the network (0.18.0). Gallium comes from alumina refining
(Bayer liquor), germanium and indium from zinc, rhenium from molybdenum and copper. Nobody refines alumina or
zinc for these metals: the host's output is set by its own market, and the minor metal is whatever of it is
recovered. The pattern, with nothing new in build() (check_net accepts, from 0.18.0, a good that only comes as a co-product):

  host        a process with no recipe that makes the host good (alumina) in each region, at no cost here (its own
              market pays for it), up to the host's output there, given from outside as its capacity by year
              (params["init_cap"]) with a lead as long as the horizon, so the network never builds it. Its good may
              go unused (net["dispose"]): since the host costs nothing here, how much of it the model shows made is
              immaterial; what counts is the content it carries. The rest is the host market's business.
  content     the host's co-product (net["coproducts"]): the minor metal in the host's stream, per unit of host
              output. Nothing else makes it, so it is valued at nothing and is not traded: it is recovered where
              the host is, or lost. Surplus is left unrecovered.
  recovery    a process that takes the content and makes the metal, at a cost per unit made and a yield (its
              recipe: metal out per unit of content in); its capacity is a region's recovery plant.
  demand      final demand on the recovered metal, which trades like any good.

So a region's supply is at most host output x content x yield, and the metal's price is its recovery cost until
that binds. Two networks that take different metals from one host (germanium and indium from zinc) share the host
process when combined (combine()), so its output bounds both.
"""
from . import network as N


def byproduct(metal, host, content, host_output, demand, recovery_cost=1.0, recovery_yield=0.5, recovery_cap=1e9,
              regions=("US", "ALLY", "CHN"), years=(2025, 2026), shortage_mult=None, stages=("host", "refine")):
    """(net, params) for one minor metal recovered from a host outside the network.

    metal, host: names ("Ga", "alumina"). content: metal per unit of host output (t per kt). host_output:
    {region: units, or {year: units}}, given from outside (a region left out has none). demand: {(region, year):
    metal}, final demand on the recovered metal. recovery_cost: per unit of metal made, the same everywhere, or
    {region: cost}. recovery_yield: metal made per unit of content taken. recovery_cap: {region: units} or one
    number for every region. shortage_mult: None (demand must be met) or a multiple of China's cost for unmet
    demand (build() allows none in the horizon's last year). stages: the names of the host's and the recovery's
    stages; name them apart from another network's when combining, unless they are to share its stage settings.
    """
    R, Y = list(regions), list(years)
    sh, sr = stages
    H, C, M = (sh, host), (sh, f"{metal} in {host}"), (sr, metal)
    hp, rp = (sh, host), (sr, f"{metal} in {host}", metal)
    out_t = {sh: [host, f"{metal} in {host}"], sr: [metal]}
    goods = [(s, b) for s in out_t for b in out_t[s]]
    rc = recovery_cost if isinstance(recovery_cost, dict) else {r: recovery_cost for r in R}
    zero = {hp[1:] + (r, y): 0.0 for r in R for y in Y}
    made = {rp[1:] + (r, y): float(rc[r]) for r in R for y in Y}
    net = dict(minerals=[metal], stages=list(out_t), goods=goods, out_t=out_t,
               mineral_of={H: None, C: metal, M: metal}, processes=[hp, rp],
               recipe={hp: {}, rp: {C: float(recovery_yield)}}, coproducts={hp: {C: float(content)}},
               dispose=[H], lead={hp: len(Y)}, max_cap={s: 1e9 for s in out_t}, init_capacity={s: 0.0 for s in out_t}, init_active=1,
               max_new_units=0, short_stages=(sr,) if shortage_mult is not None else (), value_alone=(),
               short_gwh={}, years=Y, units={H: "kt", C: "t", M: "t"},
               cost={sh: (zero, dict(zero), dict(zero)),
                     sr: (made, {k: 0.0 for k in made}, {k: 0.0 for k in made})},
               demand={(M, r, y): float(d) for (r, y), d in demand.items()})
    cap_r = recovery_cap if isinstance(recovery_cap, dict) else {r: recovery_cap for r in R}
    init_cap = {hp + (r,): ({y: float(N.by_year(host_output.get(r, 0.0), y)) for y in Y}) for r in R}
    init_cap |= {rp + (r,): float(cap_r.get(r, 0.0)) for r in R}
    params = dict(regions=R, alpha={r: 1.0 for r in R}, import_coef={r: 1.0 for r in R},
                  region_share={r: 0.0 for r in R}, init_cap=init_cap, ship_value_share=N.SHIP_VALUE_SHARE,
                  shortage_mult=shortage_mult, build_every=1)
    return net, params
