# critmin-net: where it stands

A running summary, updated as work lands. Last updated **2026-12-29**: the European split's results, now with
Europe's cathode plants.
The details live in each network's own doc and in `CHANGELOG.md`; this page says where things are and what is next.

critmin-net is built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium prototype by Sara Alavi.

## The engine

One engine (`network.build`); each supply chain is data passed to it. Released 0.1 to 0.18.0, each with a Zenodo
DOI; main now holds the unreleased 0.19.0. It has:
- recipes, co-products and byproducts of hosts outside the network;
- lifetimes, recycling and repurposing;
- mines within reserves;
- supply, demand and cost curves;
- tariffs, 45X, rules of origin, export controls, stockpiles;
- zoom (one mineral studied with the rest fixed) and `combine()` (several networks as one model);
- a projection horizon to 2040;
- since 0.19.0 (unreleased): an order queue, buyers' rules (import caps), freight by arc, demand split into parts,
  output ceilings on groups of nodes and ramp limits.

## The models

| Model | State | Main sources |
|---|---|---|
| **Batteries** (lithium, nickel, cobalt, manganese, graphite to cells) | Calibrated to 2023-2024; forward to 2040 under policy. What paper 2 runs on. | USGS Mineral Commodity Summaries; IEA EV and critical-minerals outlooks; BNEF, Argonne BatPaC and NREL costs; company filings and feasibility studies; HTSUS and the Federal Register |
| **Batteries, European split** (`regions.use("EUR")`, opt-in) | EUR (EU-27, UK, Norway) and OTHER_ALLY in place of ALLY; CRMA benchmarks, a reserve, and an exchange with a European energy model. Latest cluster run 2026-12-29 (PRELIMINARY); results in `eu-split.md`. | As batteries, plus the European sources in `data/battery_eur/` |
| **Base materials** (copper, aluminium, steel, manganese, phosphate) | Simple supply at a price. | USGS Mineral Commodity Summaries |
| **Rare earths and magnets** (`ree.py`, PRELIMINARY) | Backcast 2023-2024 with nothing fitted to a year; forward to 2040, six scenarios. | USGS; IEA; Iluka's consultant averages; Lynas, MP Materials and other company reports; China's quotas |
| **Texas retirement forecast** (tool #6, `retire.py`) | Materials leaving Texas's generators, storage, EVs and solar, 2026-2050, with estimated transformers. | EIA-860, AEO 2026, EV stock data, material intensities |
| **Transformers** (grid chain 1, `grid.py`, PRELIMINARY) | Backcast 2023-2024 only. US large-unit imports match by origin within 0.02. | DOE supply-chain review and distribution efficiency rule; Commerce's Section 232 report; NREL; IEA; ERCOT and PUCT; UN Comtrade; US Census; makers' annual reports (Korea, Taiwan, Colombia's DANE survey); utilities' supplier lists |

Each model's inputs are frozen, one row per number with its source (`src/critmin_net/data/SOURCES.md`), and
checked by a second reader (`verification_*.csv`). Observed 2023-2024 outcomes are checks, never inputs.

Docs: `battery-horizon.md`, `eu-split.md`, `ree.md`, `grid-scope.md`, `networks-outline.md`.

## First European results (2026-12-29, PRELIMINARY)

Cluster job 329958, from main at c5fc2bc. The table and all the cautions are in `eu-split.md`. This run includes
Europe's existing cathode plants, which the first one (job 329951) left out.

- **Processing 40% at home is the expensive benchmark:** 25.0 billion USD to 2040 on its own, against 28.4 for
  all four together (worldwide, discounted, 2024 USD). It barely moves Europe's cell price.
- **The 65% single-country limit is what raises the price:** LFP cells cost 1.7 USD/kWh more in 2035, and the limit
  adds 3.0 billion USD.
- **Recycling 25% adds 5.5 billion USD** with almost no change in the cell price.
- **Mining 10% at home is missed for manganese** every year from 2030 to 2040, even at a 100 USD/kg penalty.
- **Without the benchmarks Europe's cathode output stays small:** 23 GWh a year in 2030, 33 in 2035 and 11 in 2040.
  With all four it reaches 299 GWh in 2040.
- **Don't quote this run's 2023 price for Europe's nickel-based cells** (130 USD/kWh). It came from the calibration, since
  fixed; the desktop now gives 72.5.

## What is left in the existing models

- **Transformers:**
  - a forward run to 2040, with plants built over time and Texas demand from tool #6 and ERCOT's plans;
  - the stages below assembly (GOES, cores, bushings, tap changers) as bottlenecks;
  - distribution imports: Mexico against the allies is decided by cost, and what buyers value beyond cost is not
    modelled;
  - US waits are about half the quoted lead times (nothing is built in a two-year backcast).
- **Batteries, European split:** rerun with the fixed calibration (below); replace what is still
  borrowed from the allies (`regions.borrowed()`: mostly lead times, lithium and cobalt mining costs, some capital
  costs).
- **Rare earths:** separation and magnet capacity by country are thin in public sources; the stockpile buyers'
  price response is a placeholder.
- **Batteries:** the structure is final (no longer PRELIMINARY, 2026-12-12); several costs are price spreads or single projects (`costs()` says which), the thinnest
  inputs, and the next to improve.
- **Engine:** recipes that change by year; a unit for every good; lead times by stage are partly done.
- **Calibration: fixed on the desktop, to be confirmed on the cluster** (2026-12-29). calibrate() could add any shared
  amount to every region's 2023-2024 cost, so machines and solver settings disagreed (0.40% between desktop and cluster).
  It now returns the smallest offsets. Eight solver settings agree on the objective to 0.003%, and one baseline serves
  every machine.
- **Batteries, 2025-2029:** where nickel-based precursor is made in these years is close to a tie in cost, so the split
  between regions can swing by half the world's low-nickel output between solver settings. It did before the
  calibration fix too. From 2030 the splits agree to 0.2%. Don't quote a region's precursor output for 2025-2029.
- **Release:** 0.19.0 (grid, REE, tool #6, battery leftovers) is on main but not released or archived.

## New models, in the agreed order

1. Grid chain 2: breakers, switchgear and reactive-power equipment.
2. Grid chain 3: conductor, cable, towers and insulators.
3. Power electronics: SiC and GaN devices, modules, inverters; gallium and germanium as byproducts.
4. Gas turbines: superalloys, castings and forgings (the hardest data: casting capacity is mostly private).
5. Wind and solar as assemblies of the above. Data centres are demand in every network, not a model of their own.

## The kinds of work this supports

- **Policy analysis:** tariffs, 45X and its foreign-entity rules, export controls, stockpiles, onshoring. Where US
  supply comes from, at what price, and how fast it can change.
- **Bottlenecks and timing:** which stage binds, and how long a buildout takes.
- **Coupling to energy models:** an energy model sends equipment demand and gets back price and availability (paper
  2 does this for batteries; the same link can carry transformers or magnets).
- **Competition across chains:** magnets for EVs and wind, copper for everything, once networks are combined.
- **Texas and ERCOT studies:** retirements plus the buildout, and whether equipment arrives in time.
- **Backcasts as validation:** every model is checked against observed trade, prices and shares without fitting to a
  year, which makes results defensible in papers and proposals.

## Next

1. **The European split**: rerun with the fixed calibration, fill what EUR still borrows from ALLY, then couple it
   with a European energy model (docs/eu-split.md).
1. **Transformer forward run to 2040** (local build first): builds with lead times, Texas and US demand, scenarios
   on tariffs, qualification, a domestic GOES expansion and amorphous cores.
2. **Release 0.19.0** with its DOI.
3. **Scenario sweeps on the cluster** once a forward model exists: the transformer scenarios, a wider rare-earth set,
   and batteries with rare earths combined.
4. Then grid chain 2.
