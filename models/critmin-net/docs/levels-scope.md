# Global, national and state levels in every network (scope, draft 2026-12-09)

Jones, 2026-12-09: every network has three levels, global (the world regions), national (the US) and state (Texas).
Build national first; a state is a part of national demand, reported as its part, because a state probably cannot
move prices on its own. Whether it does is a test, not an assumption. This note says what the battery network has
now, the smallest engine change that makes the state level general, and what it does to paper 2. Paper 2 is working
data, so its committed numbers may move (Jones, 2026-12-09); they are regenerated and the change said, as for any
Part 1 rule 2 change. critmin-net is built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium
prototype by Sara Alavi.

## What the battery network has now

- **Global:** five regions (US, ALLY, CHN, ROW and SPC, the DRC), trade between them with tariffs (`policy.py`), and
  demand by end use and region on demand curves (`horizon.network()`: `bkw["demand_curve"]`, keyed by good, region
  and year). World totals are sums over the regions; there is no separate world node (Jones, 2026-12-09).
- **National:** the US is one of the regions. Its cell price is the dual of its cell balance.
- **State:** not in critmin-net. Texas exists only in paper 2 (critmin-energy-surrogatecoupling,
  `src/surrogatecoupling/network.py`): over 2025-2035 it takes Texas's share of US storage out of the horizon's US
  demand (`ERCOT_SHARE` = 0.1504, EIA-860M December 2024) and puts the energy model's cells in instead (the fixed
  fleet's, then the purchases over `COUPLED_YEARS`, as `extra_demand` on the US cell goods). Texas pays the US cell
  price. So paper 2 already treats Texas as a part of US demand; it is just done by hand, outside the engine.

## The change: demand parts

One engine option, off by default: **`demand_parts`**, `{(good, region, year): {part: {"share": s} or {"units": q} or
both}}` (built 2026-12-09, `tests/test_parts.py`). It splits
a region's final demand (and its demand curve, if it has one) into named parts that share the region's balance and
its price. No node, region or trade arc is added.

- A part given as a share takes that share of every block of the demand curve, at the same values. With shares that
  add to one, the model is the same LP with its demand blocks cut into pieces: the same objective and prices (ties
  aside, as always with `PYTHONHASHSEED`). That is the test that it changes nothing by itself.
- A part given as a quantity (or a linear expression, like paper 2's purchases) is fixed demand in the region's
  balance and takes nothing from the curve. With a share too, the quantity replaces that share, which is paper 2's
  Texas (its 15% of US storage replaced by the energy model's cells). Shares must add to one, so nothing is dropped
  except what a quantity part replaces.
- Results gain served quantities by part (`parts_served(h)`, `results()["served_parts"]`), so Texas is reported as
  its own row at the US price. Unmet demand stays the region's, not split by part.
- `combine()` merges `demand_parts` like the other keyed options.

A separate state node, with its own balance and price, is added only if something separates the state from the
national market: state-only rules or plants, or limits on moving goods (very large transformers, for example). None
is known for cells.

## The test: does the state move the national price?

`state_effect(net, part, without)`: solve twice, once as given and once with the part's growth taken out (its
demand held at its first projected year, or set to a stated alternative), and report the change in the national
price and quantities by year. For cells, paper 2's finding is that ERCOT is a price taker (about 1% of world cell
demand), so the expected answer is "barely". For transformers it may matter for 765 kV autotransformers and shunt
reactors, where ERCOT's plans could be a large share of US demand for a few years (`grid-scope.md`).

## What it does to paper 2

- Its Texas bookkeeping (`ERCOT_SHARE`, the fleet's cells, the purchases) becomes a Texas part of US storage demand
  in critmin-net, and `surrogatecoupling.network` passes it through instead of editing demand itself.
- If the port is exact, paper 2's numbers do not change. They may change anyway where the port fixes something (for
  example, Texas's part could come from the energy model's own fleet data instead of a 2024 share), and that is
  allowed: regenerate `tests/baseline/paper2_testbed_metrics.json` and say why. Runs that need the cluster are asked
  for first, as always.

## Order

1. Built 2026-12-09. Engine: `demand_parts` and `served_parts` in `network.build()` and `combine()`, off by default;
   tests: shares that add to one reproduce the unsplit solve (objective and duals); a quantity part is fixed demand;
   parts are reported. The battery baseline does not move.
2. The transformer chain uses it from the start: US demand is built from parts, Texas one of them.
3. `state_effect()` and its test on a small network.
4. Paper 2: move the Texas bookkeeping into a part; rerun locally; compare with job 326861; regenerate if it moves.

## Decided

- Global is the world regions as they are now; no separate world node (Jones, 2026-12-09).
