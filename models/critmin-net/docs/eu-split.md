# The European split of the battery model (0.19.0)

The battery horizon's ALLY region was a blend: Australian and Canadian mining, Korean and Japanese cells, and the
EU's tariff schedule. To couple critmin-net with a European energy model, Europe needs a
region of its own whose cell price an energy model can buy at and whose demand moves that price.

## Regions

Turn it on with `regions.use("EUR")`. Leave it off and the model is the LLNL set, byte for byte as before (checked
by hashing load(), network() and tariffs() against main).

| Set | Regions |
|---|---|
| LLNL (default) | US, ALLY, CHN, ROW, SPC |
| EUR | US, **EUR**, **OTHER_ALLY**, CHN, ROW, SPC |

- **EUR is EU-27 plus the UK and Norway** (Jones, 2026-12-15). Austria moves from ROW to EUR. Its graphite mine is the
  only quantity that leaves ROW.
- **OTHER_ALLY** is the rest of ALLY: Australia, Canada, Japan, Korea, Chile, New Caledonia and the others LLNL
  counts as allied.
- `data/battery_2023_2024/regions.csv` gains a `region_eur` column. Each row says where a source's country or group
  goes, with a note where a group is not one country:
  - "Belgium and Japan combined" (HPMSM) goes to EUR, since Belgium holds 3.4 of its 5.4 points.
  - IEA's "Other AEs" goes to OTHER_ALLY, which leaves the UK and Norway there until the demand data moves them.

## Where EUR's numbers come from

Three kinds, in this order:

1. **Split.** A quantity sourced for ALLY as a whole is divided between EUR and OTHER_ALLY by the countries behind it
   (`horizon.EUR_SPLIT`: cell nameplate, hydrometallurgical recycling). Every split adds up to ALLY's total, and
   `tests/test_eu.py` checks it.
2. **Owned.** A value that came from one side's projects belongs to that side (`horizon.EUR_OWN`). For example,
   Australian mine operations go to OTHER_ALLY, and European cathode lead times go to EUR. The other side borrows it
   only where nothing better exists, and the borrowing is recorded.
3. **Europe's own.** `data/battery_eur/selected.csv` holds one row per value, with its sources in that folder's
   collections and the arithmetic. These rows override both of the above.

**Every value EUR or OTHER_ALLY still takes from ALLY** is listed by `regions.borrowed()`, and each run writes the list
with its results. That list is the data still to collect.

**Europe's own values so far** (`selected.csv`, 2026-12-15):

- *Shares and capacity:* EUR's share of world cell output and of EV battery demand, and its cell nameplate (JRC/BMI,
  IEA, plus the UK's and Norway's plants).
- *Operating costs:* Stanford GSB's German labour and electricity for pCAM, cathode and cells (13.5 USD/kWh for cells
  against Korea's 6.6 and China's 3.2), and its German/Chinese pCAM ratio (4.0) for refining, iron phosphate and anode;
  Europe/China recycling ratios; lithium refining from a German study; Kevitsa's nickel mining cost (Finland).
  OTHER_ALLY keeps Korea's.
- *Capital and lead time:* cells at 82 USD per kWh a year, the median of 14 European plants (against IEA's 98.9 for the
  allies), and four years from decision to output.
- *Tariffs:* the EU's on China were already the model's. OTHER_ALLY now has its own on China, nearly zero: Japan,
  Korea and Australia let Chinese battery goods in free under RCEP, their FTA and ChAFTA, and Canada's EV-cell lines
  are free. Its pCAM, cathode and shredding rates are still the EU's (no lines collected).
- *Left out on purpose:* Skaland's graphite cash cost (Norway, 1.17 USD/kg against China's 0.49 price). It priced
  EUR's mine below its 2023-2024 output and the calibration drifted, so EUR borrows the allies' graphite cost.
  Lithium mining is borrowed too: Europe mines none for batteries yet.

With these, EUR's 2030 cell price in the smoke run rose from about 48 to 52 USD/kWh (NMC) and 32 to 36 (LFP), and
converges with the borrowed-cost run by 2035.

## What Europe can do in the model: design levers and uncertainties

Design levers are what EU policy chooses:

- **The Critical Raw Materials Act's 2030 benchmarks** (Regulation (EU) 2024/1252, Art. 5), on EUR's consumption of
  each strategic mineral in batteries (`eu.crma_constraints`):
  - extraction 10%;
  - processing 40%. This counts every refining route, recycled black mass included, with the co-products it yields.
    The same metal can count toward recycling as well (Jones, 2026-12-15): a strong recycling industry means Europe
    imports the metal once and reuses it, topped up with virgin metal, and the model should show that;
  - recycling 25%;
  - at most 65% of each processed good from any one third country (China; the DRC).

  They apply from 2030 and hold after. Each is soft at 100 USD per kg short (`eu.CRMA_PENALTY`), with the shortfall
  reported, or hard with `penalty=None`.
- **A strategic reserve** (`eu.reserve`): network.py's stockpile, now able to take several specs, so it sits beside
  the retired-pack yards. It is an option, so it can only lower the cost. With no closure it holds little, only what a foreseen price change pays for (`tests/test_eu_solver.py`).
- **Tariffs:** EUR imposes the EU schedule (`policy._EU_CHN`).
- **Onshore floors and capacity caps:** horizon.build()'s existing options, by region.

Uncertainties are what EU policy doesn't choose: demand paths, cost paths, China's export controls and the DRC's
cobalt. These are the scenario axes, as for the US.

**Not modelled.** The Battery Regulation's recycled-content minimums ((EU) 2023/1542, Art. 8: 16% cobalt, 6% lithium
and 6% nickel from 2031) need the origin of the metal in each cell. The network pools metal by region, so it cannot
trace that. The CRMA recycling benchmark is the nearest thing in the model.

## Coupling with an energy model

`scripts/eu_link.py` exchanges two files:

| File | Columns | Direction |
|---|---|---|
| `eu_demand.csv` | year, chemistry, gwh | energy model to critmin-net: cells it buys in EUR, per year |
| `eu_cell_price.csv` | year, chemistry, usd_per_kwh | critmin-net to energy model: EUR's cell price, 2024 USD, each year in its own dollars |

- **No double counting.** The energy model's purchases replace EUR's stationary storage from 2026 (and EUR's EVs too,
  with `--evs`).
- **The price is the dual of EUR's cell balance** divided by the year's discount weight.
- **Europe moves the price** it pays, unlike ERCOT in paper 2, so the loop damps its demand updates (successive
  averages by default, or a fixed share) and stops at 50 rounds, saying whether it converged.
- **It converges on the price**, not on the step: the price returned must match the price the energy model planned
  at (and the demand step must be small). Under successive averages the step shrinks whatever happens. A
  perfect-foresight energy model moves a whole build between near-equal years, and a fixed share then cycles;
  the loop stops a cycle and says so (found with a toy link, 2026-12-15).
- `eu_link.py toy` runs the loop against a constant-elasticity stand-in, to tune the damping before the energy model is in
  the loop. `eu_link.py round` is one exchange, for a loop driven from the energy model's side.

## Running it

It runs on the cluster, not a desktop (Jones, 2026-12-15): `scripts/hpc/eu_horizon.slurm` (one node, one Gurobi
slot). The job does three things in order:

1. runs the solver tests (the default model's objectives against `tests/baseline`, then the EUR set's own);
2. runs the base case, each CRMA benchmark alone and all together, the reserve, and the reserve with all four
   benchmarks;
3. runs the stand-in link at three elasticities and two dampings.

Results go to `results/eu_horizon/`. Ask Jones before submitting, and the HPC coordinator which slot.
