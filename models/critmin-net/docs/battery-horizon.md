# The battery network to 2040

`critmin_net.horizon` projects the lithium-ion battery supply chain, from mines to end uses and back through
recycling, over 2023-2040 in five regions. 2023 and 2024 are observed and calibrated. After that, the model
decides where each stage is made, on supply, demand and cost curves, with each region's own lead times and,
optionally, current policy: US tariffs, the 45X credit and its foreign-entity rules, China's export controls and
the DRC's cobalt export quota. The model's structure is final (Jones, 2026-12-12); several costs are price spreads or single projects (`costs()` says which). The figures are made by
`scripts/battery_horizon_figures.py` from the results that `scripts/battery_horizon.py` writes.

Credit: critmin-net is built on Erick C. Jones Jr.'s formulation; an early six-stage lithium prototype by Sara Alavi
(SEAR Lab) was its starting point, and the model has since been rebuilt. The energy-side context is Raziye
Aghapour's. The regional map and calibration are ours, not LLNL's (LLNL-TR-859392 supplies the regions).

![The battery network](figures/battery_network.svg)

## What is in it

- **Stages:** mining, refining to battery grade, precursor (pCAM for NMC, iron phosphate for LFP), anode
  material, cathode, cells, four end uses, and retired packs. Retired packs either get a second life as
  storage or are shredded into black mass, in one stage. Hydromet+ recovers the metals as refined chemicals and sends
  them back to refining. Pyromet+ smelts NMC black mass to an alloy and refines it to nickel and cobalt, losing the
  lithium and manganese (Argonne's EverBatt costs). Manganese ore, iron and phosphorus are base materials, bought
  rather than mined.
- **Yards:** retired packs and black mass can be held from year to year (from 2025) before reuse or recycling, or
  never processed.
- **Mines** can expand beside existing operations where an expansion's cost is sourced (brownfield, with its own
  capital cost and lead time), or open new mines at greenfield studies' costs. Royalties and government lease
  payments are part of every mining cost.
- **Regions:** China, the US, its allies (EU, UK, Japan, Korea, Canada, Australia...), the rest of the world, and the
  DRC (cobalt). Each box in the diagram is one node per region. Goods trade on every arc between regions except
  end uses and retired products, at a trade cost plus any tariff.
  - **Rules of origin** (every year): a region exports only what it made, so nothing passes through a low-tariff
    region.
  - **The DRC** builds no precursor, cathode, anode or cell plants by default (`no_entry`). It has none, and none is
    announced. Without this, as the one region with no US tariff, it became the US's cathode supplier.
- **Years:** 2023-2040 by default. The results below are solved to 2050 and reported to 2040 (`--end 2050`), so that 2040 is not
  the last year: there, retired packs can be left in a yard for one year's fee, and new plants have few years to pay for. Demand,
  costs and floors stay at 2040's level after 2040, and costs are counted to 2040 (`run(cost_to=2040)`).
  - 2023-2024 are observed. Their regional shares are reproduced within 0.5% of each stage's output (4% for
    graphite mining, whose natural/synthetic anode split is not observed).
  - Capacity built from 2023 decisions serves after each region's lead time.

### Three kinds of curve

Every market is a calibrated curve, never a fixed amount or a flat price, as in the lab's Texas energy-system
model. `horizon.audit()` refuses to solve while anything else is left, unless it has a written reason in `ALLOW`.

| Curve | On what | Anchored at | Knobs (`horizon.KNOBS`) |
|---|---|---|---|
| Supply (cost) | every stage, region, year | observed output, growing with the world's need, plus a 2% entry share | `supply_elasticity`, `entry`, `price_mult`, `retire` |
| Demand | end uses; the minerals' other uses; base materials (a supply curve on the whole market) | IEA's projection and its 2024 price; 2024 levels | `demand_elasticity`, `other_growth`, `base_share`, `base_elasticity` |
| Cost over time | operating and capital costs by stage | 2024's sourced costs | `cost_path` (`low`, `mid`, `high`) |

How a supply curve is built:
- **In the observed years,** known operations sit below the anchor at their own costs (`OPERATIONS`), for example
  Australia's four lithium mines from Greenbushes (7.8 USD per kg Li) to Wodgina (23.0). Then the curve rises.
- **In later years** the curve is a merit order:
  - existing operations, at their own size (retiring) and their own costs;
  - new capacity up to the anchor, at the region's sourced cost;
  - steps rising beyond the anchor.

![A supply curve and a demand curve](figures/curves_examples.png)

The calibration sets each curve's **offset** in 2023-2024 so the network makes the observed shares. An offset is
a cost the sourced data leave unexplained: policy, contracts, logistics, or plants run at a loss in a price
slump. Australian lithium's 2024 offset is +21 USD per kg: at its operations' costs it would have mined far more
than it did. After 2024 the offsets fade to nothing by 2030 (`wedge_carry`), so from then where things get made
is the model's decision. The fade fits observed 2025 better than dropping the offsets at once (see the backcast
below).

Demand is fixed in the observed years, so mostly the differences between regions' offsets decide who produces; an
amount added to every region alike moves only prices. Until 2026-12-29 nothing chose that amount, and the solver could
return any (51 USD/kWh for 2023 NMC precursor on the UTA cluster). Now each region is held 0.01% above its share when
the offsets are read (`HOLD_SLACK`), which leaves the smallest offsets that reproduce the shares.

### Building and lead times

Capital costs are annualised at 8% over 25 years, and every cost is discounted at 8%. A new plant is charged one payment for each
year it serves within the horizon, each discounted from the year it is paid (`battery.annuities()`). Until 2026-12-31 every payment
was weighted at the year of the decision, which charged a 2025 plant 1.4 times its price over a horizon to 2040, where 0.8 is right.
All results below were rerun with the correction. Lead times are years from decision to output, by stage and region:

| Stage | China | Rest of world | DRC | US | Allies |
|---|---|---|---|---|---|
| Mines | 5 | 2 | 3 | 10 | 5 |
| Refining (and hydromet) | 2 | 2 | 2 | 5 | 6 |
| Precursor, cathode | 1 | 2 | 2 | 4 | 4 |
| Anode | 2 | 2 | 2 | 3 | 3 |
| Cells | 1 | 2 | 2 | 3 | 4 |

- **Existing cell capacity** from 2025 is IEA's 2024 nameplate (China 2.8 TWh).
- **Retirement:** existing mines and refineries retire at 4% a year; new plants serve 25 years.
- **Shared plants:** one plant serves both anode routes, any cell chemistry, both NMC grades, and any black mass.
- **Chemistry** is a choice within 10 points of IEA's mix in each region.
- **Cobalt** is mined as a co-product of nickel, plus the DRC's copper-cobalt mines. Those are copper mines, so
  `co_from_cu` (0.19.0, off) caps the DRC's cobalt mining at its 2024 output times an index of its copper output.
  It does not bind with copper held at 2024: even without the export quota the horizon asks the DRC for at most
  190 kt (2031), under the 220 kt it mined in 2024, as LFP takes over. No copper path for the DRC is frozen yet.
- **Recycling:** shredding is open but costed. Hydromet+ starts from IEA's 2023 capacity and is built only where it
  pays.
- **Second life:** in 2023-2024, 5% of retired packs (little was reused). After that, up to 80% of retired EV packs
  are viable (`second_life`), on a cost curve anchored at 20% of them. The anchor and the curve's slope are ours.

### Mines: expansions, new mines and royalties

From `battery_horizon/mining/` (165 rows, each checked against its source). USD per kg contained.

| | Allies | Rest of world | China | US |
|---|---|---|---|---|
| Lithium expansion, capital per kg a year | 47.9 (Pilgangoora, Greenbushes; 2 years) | 18.5 (Mali, Brazil, Argentina) | 115 (Qarhan) | 310 (Thacker Pass 2) |
| Lithium new mine, operating cost | 14.5 | 14.1 | own cost | 15.4 |
| Lithium royalty | 2.41 (Western Australia 5%) | 4.77 (Chile's CORFO payments, Argentina, Africa, Brazil) | 2.91 (provincial resource taxes by its mix) | none |
| Nickel expansion, capital per kg a year | 72.7 (Crawford) | 27.3 (Indonesian HPAL) | none | none |
| Nickel royalty | 0.42 | 0.27 (2% on MHP) | none added | none |

- Expansions have room for half of a region's 2024 capacity (ours).
- An Australian expansion costs more per unit than IEA's figure for a new Australian mine (48 against 28). Its edge
  is its lead time: 2 years against 5.
- **Chile's Atacama operations are held at their CORFO quotas** and do not retire (`QUOTA_OPS`, knob `quotas`):
  - Albemarle: 15.9 kt Li a year to 2043.
  - SQM: 32.5 a year over 2026-2030, the rest of its 406 kt.
  - The SQM-Codelco venture: 62.0 a year from 2031.

  Other new rest-of-world supply comes at greenfield cost.

### Policy

`critmin_net.policy`. 2023-2024 always carry the policy then in force. After them a run keeps current law
(`policy={}`) or drops it (`policy=None`).

- **US tariffs by good, exporter and year**, from official texts as of 2026-11-24:
  - MFN rates.
  - Section 301 on China: 25% across the chain.
  - The forced-labour Section 301 duty from 2026-07-24: China 12.5%, allies and others about 10%; minerals and
    refined chemicals exempt.
  - IEEPA and Section 122, as history only: IEEPA ended with the Supreme Court's ruling of 2026-02-20.
  - Chinese cells into the US pay 40.9% from 2027.
- **45X:** cells 35 USD per kWh; active materials and refined minerals 10% of production cost, recycled feed
  included. Under PL 119-21 components phase out over 2030-32 and minerals over 2031-33.
- **45X's foreign-entity rules** (`policy={"feoc": True}`): in each year a credit is paid, US plants take at most
  (1 - threshold) of their inputs from China.
- **China's export controls** (`policy={"china_controls": {"from_year": 2027}}`): no graphite, anode, cathode,
  precursor or cells from China to the US from that year. This is a scenario. The 2025 controls are suspended to
  2027-01-10.
- **The DRC's cobalt export quota:** 96.6 kt a year from 2026, on by default with policy (`drc_quota`).
- **Onshoring floors** (`run("onshore")`): the US and allies make 40% of their own demand at every processing and
  manufacturing stage from 2030, rising to 60% in 2040.

## Running it

```python
from critmin_net import horizon as H

inp = H.load("STEPS")                 # or "CPS": IEA's current policies demand
cal = H.calibrate(inp)                # curve offsets for 2023-2024
r = H.run("cost", inputs=inp, cal=cal)                     # no policy after 2024
r = H.run("cost", inputs=inp, cal=cal, policy={})          # current law kept
r = H.run("onshore", inputs=inp, cal=cal, policy={})       # plus onshoring floors
r = H.run("cost", inputs=inp, cal=cal, foresight=5)        # myopic, five years in view
r = H.run("cost", inputs=inp, cal=cal, policy={"feoc": True, "china_controls": {"from_year": 2027}})
r = H.run("cost", inputs=inp, cal=cal,
          knobs={"cost_path": "low", "supply_elasticity": {**H.KNOBS["supply_elasticity"], 'cell': 2.0}})
r["prod"][('cell', 'cell', 'US', 2030)], r["trade"], r["expanded"], r["resource_cost"], r["audit"]
```

`scripts/battery_horizon.py` runs every case and writes `results/battery_horizon/` (not committed);
`scripts/battery_horizon_figures.py` draws the figures here. `--end 2050` on
both gives the results below, in `results/battery_horizon_2050/`. A full Gurobi licence is needed; solved to 2050, a case with
perfect foresight takes about ten seconds and a myopic one a few minutes.

## What it shows

These are STEPS demand, solved to 2050 and counted to 2040, discounted to 2024, with 2024's offsets fading by 2030 (the default). `--offsets none` runs the same cases
with no cost fitted to 2023-2024; "The scenario set" below shows what that changes. A policy's cost is what it adds to the same run
without it: resources used plus the value of the demand given up, without tariffs and credits (transfers).
Nothing is unmet in any case.

![Where cells are made](figures/cells_by_case.png)

| Cells, 2040 | China | US | Allies | Rest of world + DRC |
|---|---|---|---|---|
| no policy | 92% | 3% | 4% | 1% |
| policy | 90% | 5% | 4% | 1% |
| policy + China controls | 90% | 5% | 4% | 1% |
| no policy + onshore | 76% | 9% | 14% | 1% |
| policy + onshore | 76% | 10% | 14% | 1% |

- **45X builds US cells, and some of them stay.** With policy, the US makes 12% of the world's cells in 2025, 9% in 2030, 7% in 2033,
  as the credit phases out, and 5% in 2040. Without it, 6% in 2030 and 3% in 2040. With no offsets fitted the response is far larger:
  24% in 2026 and 15% in 2030, about half of it exported. Nothing but lead times limits how much can be built in a year, so read
  the speed of that response as a limit of the model.
- **Policy changes who supplies the US.** With tariffs, the US buys cathode and cells from its own plants, its allies and
  the rest of the world instead of China. China's export controls stop its remaining sales to the US.
- **The foreign-entity rule** cuts China's anode to the US by about 40% in 2030-2032, while the credit is paid, and US cells by under
  1%. With no offsets fitted it cuts that anode by 59% in 2030.
- **Onshoring floors bind.** The US and allies make 24% of cells, LFP cathode, anode and refined lithium in 2040.
- **China keeps refining.** Refined lithium is 85% Chinese in 2040 without policy, and 66% with policy and floors.
- **Recycling** reaches about 1,580 GWh-equivalent of hydromet+ feed in 2040, from 250 in 2025, and no retired packs are left in the
  yards. (Solved only to 2040, about 170 GWh stayed there: an effect of the last year.) Holding costs Argonne's 150 USD per tonne a
  year (`yard_cost`).
- **Pyromet+ is never chosen,** not even Umicore's existing plant. Hydromet+ also recovers the lithium and manganese
  that pyromet+ loses to slag. It is there for scenarios, such as limits on hydromet+ or a low lithium price.

![Cost by case](figures/cost_by_case.png)

- **Current policy alone** costs 29 B USD over 2023-2040 (1.9% of the no-policy resource cost) and pays 47 B USD more in credits than
  without it. China's export controls do not add to the cost.
- **Onshoring** costs 49 B USD (3.3%), or 91 B USD (6.1%) with current policy as well.
- With no offsets fitted, current policy costs 2.7%, onshoring 3.7%, and both 8.6%. Solving to 2055 or 2060 leaves current policy
  at 2.7% and moves both together to 8.8%.
- Totals include 2024's offsets while they fade (to 2030).

### The sensitive result: where lithium is mined

![Lithium mining](figures/lithium_mining.png)

| Lithium mined, 2040 | China | US | Allies | Rest of world + DRC |
|---|---|---|---|---|
| no policy | 3% | 2% | 66% | 28% |
| no policy, new mines at own cost | 7% | 3% | 10% | 80% |
| no policy, myopic | 3% | 0% | 18% | 79% |
| no policy, 2024's offsets kept | 60% | 6% | 13% | 22% |

- **With the mining data, the allies (Australia) take the growth.** New mines there cost little to run (14.5 USD
  per kg), little to build (IEA's 28 per kg a year) and pay a low royalty (2.41). New rest-of-world supply costs
  about as much to run but twice as much to build (55), and pays twice the royalty. Chile's cheap brine grows only
  as its quotas allow (from 2031 the SQM-Codelco venture's 62 kt a year).
- **Three choices reverse it:**
  - pricing new mines at each region's existing cost (0.12.1's rule; the rest of the world's is 11.4, held down by
    Chile's brine);
  - planning only five years ahead, which favours the rest of the world's 2-year lead over the allies' 5;
  - keeping 2024's unexplained costs, which favours China.
- Rest-of-world expansions fill their room (61 kt) from 2025. Australian expansions are not built, since a new
  Australian mine is cheaper per unit.
- With the offsets fading, new mines' costs move China's shares of refining, cathode and cells in 2040 by a point at most. The
  five-year view raises its share of refined lithium to 94% (from 85%). Keeping the offsets lowers it to 78%, and its share of
  high-nickel cathode to 78% (from 88%). That case also counts the offsets as costs, so its total is not comparable with the others.

### What not to quote

The calibration fix of 2026-12-29 moved some details far more than the totals, which shows how weakly they are held
(numbers from the runs of that day):
- **Which chemistry a region makes in one year.** Regions swap chemistries while their total cells differ by 0.4% or
  less overall, in every case but the offsets-kept one (0.6%). With no policy, the US's high-nickel cells in 2037 went
  from 200 to 74 GWh and its LFP cells from 0 to 126.
- **Where precursor is made when 2024's offsets are kept.** China's share of nickel-based precursor in 2040 went from
  85% to 24%, most of it to the rest of the world (3% to 55%). The fix gives China's high-nickel precursor an offset of
  1.1 USD/kWh where it had none, and the rest of the world none.
- **Where nickel-based precursor and cathode are made in 2025-2029,** in any case (see `status.md`).

### Does it reproduce 2025?

Calibrated on 2023-2024, the model's 2025 is compared with what was observed (`scripts/battery_backcast.py`; 258
checked rows in `data/battery_horizon/backcast/`, one source per stage: USGS for mining, IEA for cells, refining,
cathode and anode). 2025 demand is an input, so the test is where things were made.

- With the offsets fading to 2030, the regional shares miss by 3.3 percentage points on average, and by 13.0 at
  most (cobalt mining in the rest of the world: 9% against 22%).
- Dropping the offsets at once in 2025 misses by 4.8 on average and 19.0 at most (cobalt refining). Keeping them forever misses by 3.5.
- With no offsets at all (`--offsets none`) it misses by 5.0, and 20.4 at most (cobalt refining, rest of world).
- Assuming nothing changed from 2024 misses by 1.9, better than any of these: the model compares scenarios, it does not forecast.
  `backcast-2020.md` tests it over five years.
- Close: graphite mining, refined lithium (China 73% against 74%), China's cells (80% against 82%).
- Furthest: cobalt from nickel mines (rest of world 9% against 22%), nickel-based cathode (China 54% against 67%), nickel mining
  (allies 24% against 15%), the US's cells (12% against 6%: 45X).

### The scenario set

`scripts/battery_scenarios.py` runs every combination of the axes the sensitivity sweep and the backcast showed
matter:

| Axis | Values |
|---|---|
| Demand | IEA STEPS, CPS |
| Policy | none; current law; current law plus onshoring floors; current law plus China's export controls |
| New mines | the greenfield studies' costs; each region's own cost |
| Foresight | perfect; five years (myopic) |
| Persistence of 2024's patterns | no offsets fitted; fade by 2030; kept |
| Cost path | low, mid, high |

That is 288 runs, 45 minutes on one machine with fourteen at a time (2026-12-31, `--end 2050`). Each run is
exported for cem-impacts, and `scripts/battery_scenarios_summary.py` reads across them. All 288 solve with no unmet
demand.

| Result, 2040 | Range over the 288 runs | What moves it |
|---|---|---|
| China's share of cells | 72-95% | policy: 91% without floors, 75% with them |
| US and allies' share of cells | 4-25% | policy: 8% without floors, 24% with them |
| China's share of refined lithium | 56-94% | foresight (57%), then policy (26%): without floors 91% with five years in view, 81% with perfect foresight; with them 87% and 63% |
| Allies' share of lithium mining | 7-68% | about 61% with the studies' costs, perfect foresight and offsets not kept; 9-23% in every other combination |
| China's share of lithium mining | 3-60% | 57% with offsets kept and perfect foresight; 3-6% otherwise |
| Recycling (GWh-equivalent) | 1,190-1,710 | foresight, demand, cost path |
| A policy's cost | 0-14.5% | policy: current law 1.6% on average; with floors 5.9% with perfect foresight, 9.3% with five years |

Where cells and anode are made turns on policy alone: it explains 92-99% of the spread. Refining is less clear-cut:
policy explains 67% of the spread in China's share of refined cobalt, 26% for lithium and 5% for nickel. Where lithium
is mined turns on what nobody publishes (new mines' costs, how long today's patterns last, how far ahead investors
look). The set leaves out the foreign-entity rule.

**A five-year view is shorter than some lead times.** A refinery takes 5 years in the US and 6 in the allies, so with that view the
refining floors are mostly missed (95% of the lithium they require in 2040, 77% of the nickel, 59% of the cobalt, in the central
case without offsets); with seven years all three are met by 2040. The allies' share of lithium mining moves the same way: 20% with
five years in view, 27% with seven, 32% with eight and 65% with ten. The floors' penalty (`floor_penalty`) is in `resource_cost` but not
in a policy's cost.

Myopic runs had two artefacts until 0.15.1, both fixed:
- A window charged a new plant's capital only to the window's end. A plant built in its last year then cost a
  year's annuity, so the US built half the world's cells for 45X's last full year. Capital is now charged
  to the last year solved in every window.
- The onshoring floors are shares of output. With plants unable to arrive in time, the model met them by shrinking
  the market (cells in 2040 fell to about a quarter). They are now soft: a shortfall costs 100 USD per kg or kWh
  (`floor_penalty`). That is above their shadow prices with perfect foresight, so there they are met in full.

## What is still weak

- **Nothing limits how fast plants can be built** beyond lead times, so the model answers a credit faster and more strongly than
  firms could. A limit from announced plants or past build rates is the next thing to add.
- **Elasticities nobody publishes:**
  - EV and storage demand with respect to battery price (the EV one is derived from vehicle prices);
  - supply for refining, components and cells;
  - graphite supply.

  Those are stated values, marked "ours" in `horizon.py`.
- **Cost paths:** none were found for refining, mining or components, so they are held flat (mining 15% dearer in
  the high path, ours).
- **Nameplate capacity** is in hand only for cells and recycling.
- **Mining medians** rest on three to five projects each, some of them studies, not outturns. Lithium's regional
  split turns on them.
- **Royalties:**
  - They are held at 2024 values; ad valorem royalties do not rise and fall with prices.
  - Jiangxi's 6.5% comes from its miners' reports, not the provincial decision.
  - Indonesia's ore royalty is taken to be in the HPAL plants' ore costs.
  - Zimbabwe's 7% rests on a secondary source.
- **Pyromet+ costs** are model runs of EverBatt (2017 equipment, US, China and Korea), not plant outturns. China's
  and Korea's operating costs are derived from their totals with the US's capital charges (ours).
- **Chile's quotas** are annual averages of cumulative limits.
- **The foreign-entity rule treats China as the foreign entity by location.** Ownership (Chinese firms' plants
  elsewhere) is not modelled.
- **The DRC's no-entry default** is a hard limit, as a knob (`no_entry=[]` lets it build on its curves).
- **The supply curves' share persistence** (anchors growing with each region's 2024 output) and the 2% entry share
  are knobs to test.

## Data

All data are in `src/critmin_net/data/`, one row per number with its source; `SOURCES.md` lists them, and each
folder's `verification.csv` is an independent check of the rows the model uses.
- `battery_horizon/`: demand and lead times.
- `battery_horizon/policy/`: tariffs and credits.
- `battery_horizon/curves/`: cost paths, elasticities, and operations' output and costs.
- `battery_horizon/mining/`: expansions, greenfield costs, royalties, quotas, pyrometallurgy.
- `battery_costs/`: operating and capital costs.
- `battery_2023_2024/`: the observed years.
