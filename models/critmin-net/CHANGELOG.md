# Changelog

Versions follow SemVer. A change that moves `tests/baseline/` numbers on purpose is at least a minor
version and says why here.

## Unreleased (0.19.0)

The two battery leftovers named after 0.18.0, Europe as an opt-in region, and two deliberate baseline moves.

- **A new plant's payments are discounted from the years they fall in**, and the horizon baseline moves again, on purpose:
  `horizon_cost_steps_objective` goes from -5,333,689.52 to -5,420,996.66 (1.6%), checked on the desktop only so far.
  - **What was wrong:** a plant is paid for in yearly annuities, one per year served. Their sum was weighted at the decision year, so later
    payments were not discounted. A plant decided in 2025 was charged 1.41 times its price over a horizon to 2040 (0.80 is right).
  - **The fix:** `battery.annuities()`, used for every new plant, mine, expansion and recycling plant in the battery network, 25 payments
    at most. The one-period baseline does not move. `ree.py` has the same formula and is not changed here.
  - **Effect,** with no offsets fitted: current US law costs 2.7% of the chain's resource cost, not 0.4%, and the US makes 15% of the
    world's cells in 2030, not 6%. China's share of cells by policy holds (91% without onshoring floors, 75% with them). Policy explains 26% of the
    spread for refined lithium, not 63%; foresight explains 57%.
  - Default exports change too, so cem-impacts' copies are out of date. The European results and paper 2's runs are not redone.
- **The horizon can run past the last year reported:** `--end` on the battery scripts, and `run(cost_to=)`, which counts costs to an
  earlier year (`costs_to()`: a plant's capital for the years it serves by then). In a last year, packs left in a yard cost one
  year's fee and nothing after, so recycling fell in 2040. docs/battery-horizon.md and docs/backcast-2020.md are rerun to 2050
  and reported to 2040. The default stays 2040.

- **The horizon's calibration no longer depends on the solver's path**, and the horizon baseline moves, on purpose:
  `horizon_cost_steps_objective` goes from -5,358,617.70 (0.18.0) to -5,333,689.52 (0.47%).
  - **What was wrong:** calibrate() held every region at exactly its observed share, so any amount added to every
    region's offset was as valid as none, and the solver picked one. The desktop at 1, 4 and 20 threads differed by up
    to 0.3%, the UTA cluster by 0.40% (jobs 328480 and 329204), and `Presolve=2` on the desktop added 1,809 USD/kWh, for
    an objective 4.5 times the default's. In the European set the cluster added 51 USD/kWh to 2023 NMC precursor
    (job 329962).
  - **The fix:** the holds get 0.01% of room when the offsets are read (`horizon.HOLD_SLACK`), so the smallest offsets
    are the answer. The fit to the observed shares is as good as before.
  - **Effect,** against the calibration just before: objective 0.15%; cell prices down by up to 0.3 USD/kWh, mostly before 2030;
    some of 2025-2026's nickel-based precursor moves between China and the allies, which cost nearly the same.
  - Eight solver settings on the desktop now agree to 0.003%, so the baseline is one number for every machine, checked
    to 1e-4. The UTA cluster passes that check, and its European base case is 0.001% from the desktop's (job
    329967).
  - The solves also run on one Gurobi thread (`horizon.CAL_THREADS = 1`, 2026-12-22). The one-period baseline does not
    move.
  - (Numbers in this bullet are superseded by the rerun above.) docs/battery-horizon.md's 13 cases and its figures are rerun with it, and a new section says what not to quote. Its
    192-run scenario set is rerun too: policy now explains less of where lithium (70% to 64% of the spread) and cobalt
    (60% to 44%) are refined; cells, anode and lithium mining hold.
  - scripts/hpc/battery_scenarios.slurm runs that set as a cluster job. Not yet run there.
- **Offsets are a scenario axis.** `battery_scenarios.py`'s persistence axis gains `nooffsets` (`calibrate(fit=False)`), so the set
  is 288 runs; `battery_horizon.py`, `battery_backcast.py` and `battery_horizon_figures.py` take `--offsets`. Defaults and the
  exports are unchanged, and the 192 earlier runs reproduce exactly.
- **A policy's cost counts the demand it prices out, and not our penalty.** It was the change in resource cost alone, which falls
  when dearer batteries cut demand (current law without offsets came out below zero) and held the 100 USD per unit penalty on
  missed onshoring floors (13.9% of the cost in the five-year runs). `battery_scenarios.costs()` separates them and the summary
  writes `policy_cost_pct`: law with floors was about 7% with a five-year view, not 11% (9.3% after the plant charge's fix). docs/battery-horizon.md's costs and its cost
  figure use it.
- **The horizon can start in earlier years** (`backcast_start.use()`), to test it further ahead than one year; the default start and
  its results are unchanged. New options: `calibrate(fit=False)` (no offsets), `run(until=)`, a policy that depends on the
  year a myopic run solves from, and `known_to` (policy taken to continue, nothing later foreseen).
  `scripts/battery_backcast_2020.py` starts in 2020 and compares 2025; its 2019-2020 inputs stay outside this repository
  (paid data at second hand). docs/backcast-2020.md has the rules, set first, and the result: with nothing fitted, no
  better than assuming that 2020's plants and shares stayed put.

- **Europe as a region of its own, opt-in** (`regions.use("EUR")`; docs/eu-split.md). EUR is EU-27 plus the UK and
  Norway, and OTHER_ALLY is the rest of ALLY. Off by default, and the default model is unchanged: load(), network() and
  tariffs() hash the same as 0.18.0's, and the solver baseline is rerun on the cluster.
  - **Where EUR's values come from:** each is split from ALLY, owned by one side, or Europe's own
    (`data/battery_eur/selected.csv`). What is still borrowed from ALLY is listed by `regions.borrowed()`.
    Europe's own so far: cell output and EV demand shares, cell nameplate, Stanford's German operating costs, recycling
    and refining costs, Kevitsa's nickel mining cost, cell capex (median of 14 European plants) and lead time; and
    OTHER_ALLY's own tariffs on China (near zero under RCEP, the Korea-China FTA and ChAFTA). Three collections back
    them (`data/battery_eur/`: capacity, demand and trade, costs and policy), each with an independent check.
  - **The Critical Raw Materials Act's 2030 benchmarks** (`eu.crma_constraints`): extraction, processing, recycling, and
    single country measured against apparent consumption.
  - **A strategic reserve** (`eu.reserve`). network.build()'s stockpile now takes a list of specs on separate
    (stage, region) pairs.
  - **horizon.run()** passes build() options through and, when any is used, reports the cell price by region and the
    benchmarks' shortfalls and duals.
  - **The exchange with a European energy model**: `scripts/eu_link.py`, with demand in and EUR's cell price out, a
    damped loop and a stand-in energy model. It converges when the returned price matches the planned one, and
    stops a cycle rather than running to the cap.
  - **The cluster job** `scripts/hpc/eu_horizon.slurm` runs the solver tests, then `scripts/eu_horizon.py`. First clean
    run 2026-12-29 (job 329951, PRELIMINARY); rerun the same day with Europe's cathode plants and the
    calibration fix (job 329967), which docs/eu-split.md now reports, with its cautions.
  - **Europe's cathode plants** (2026-12-29, after the first run): EUR starts with 1.9% of the world's nickel-based cathode
    and pCAM, taken from OTHER_ALLY, and 40 GWh a year of cathode plants, where it had none (`selected.csv`, EA149,
    EA162, EA435-EA438). `NAMEPLATE` now also takes a capacity pool (`cath_nmc`). EUR set only: the default
    model's inputs hash the same.

- **The battery model is no longer PRELIMINARY** (Jones, 2026-12-12): its structure is final, and three papers use
  it. Exports' `run.json` now carry `preliminary: false` and a `cost_note` (`battery.COST_NOTE`) saying several costs
  are price spreads or single projects, the thinnest inputs; docstrings, README and docs say the same. No number
  changes. Rare earths and transformers stay PRELIMINARY.

- **Table 7's variance split** (`scripts/battery_scenarios_summary.py` also writes `variance_shares.csv`: the share of
  each result's spread each axis's main effect explains, interactions as the remainder), and
  `scripts/hpc/ree_forward.slurm`, the rare-earths check and forward set as one cluster job (a few minutes).
  `.gitattributes` keeps `.sh` and `.slurm` files LF. Paper drafts live in the lab Drive, not here (README).

- **The stockpile's holding cost has a basis** (`STOCKPILE["hold_share"]`, was a 10% placeholder). By default it is
  the capital tied up in the stock: `STOCK_CAPITAL_RATE`, 8% real (the horizon's discount and annuity rate), in an
  undiscounted run, and nothing in a discounted one, where a good made a year early already costs (1 + rate) times
  as much. Physical storage stays `hold_unit`; the README cites the LME's US warehouse rent caps for 2026/27 (notice
  25/187: 60 US cents per tonne a day for cobalt, 59 for nickel, about 0.22 USD per kg a year) for refined metal.
  The toy test's holding cost is now 8% of the good's value; a new test checks that a discounted stock bridges the
  cut at no holding share.
- **The DRC's cobalt from its copper** (`horizon.KNOBS["co_from_cu"]`, off): its cobalt mining, mines and expansions
  together, at most its 2024 output (USGS, 220 kt) times an index of its copper output (`True`: held at 2024).
  Finding: it does not bind with copper held, with or without the export quota: the horizon asks the DRC for at most
  190 kt (2031) without the quota and 96.6 kt with it. A solver test checks both the unchanged plan and a binding
  case (copper at 60% from 2026). No DRC copper path is frozen; the index is the user's.

- **Texas retirement forecast (tool #6, v0.1), `critmin_net.retire`.** When ERCOT's generators and storage reach
  physical end of life, by year (2026-2050), county, weather zone and technology, in early, central and late cases;
  `scripts/texas_retire.py` writes `results/texas_retire/` (MW and MWh retired and in service, a check table, the CEM's
  long format by zone, `run.json`). Each unit retires by a Weibull lifetime from its online year, conditional on being
  in service at the end of 2025; EIA-860's planned retirement years are honoured. A CEM export's buildout is layered
  on by vintage and zone (`--buildout`). Inputs, frozen in `data/texas_fleet/`: the EIA-860 2025 ERCOT fleet (2,185
  generators) and `lifetimes.csv`, every row sourced and checked (IRENA/IEA-PVPS 2016 for PV, NREL ATB 2025, Rand et al.
  2026 for observed wind decommissioning, NREL and PNNL for storage, EIA for coal); gas, nuclear, hydro and the small
  classes are proxies or placeholders and say so. Not modelled: wind's partial repowering, and economic retirement of
  thermal plants (the CEM's). No existing model or baseline changes.
- **Transformers (estimated), `retire.transformers()`.** Stock turnover for three classes: distribution transformers
  (ERCOT's 12.84 M customers, EIA-861 2025, shared to counties by population and grown with the Texas Demographic
  Center's projection, over 2.34 customers per transformer), step-up and main power transformers at the fleet's
  plants, and pad-mounts at wind, solar and storage sites. Each fails by its own Weibull and is replaced; plant
  transformers go when the plant retires. Parameters in `data/texas_fleet/transformers.csv` and lifetimes in
  `lifetimes.csv`, each with its source or marked ours, derived or proxy (NREL 2024 and 2026 transformer demand
  studies, DOE's 2024 efficiency rule, DOE's 2014 and 2024 large power transformer reports, CIGRE data, SMA
  datasheets). Checks, not targets: the installed base comes out younger than NREL's estimate (5-16% of distribution
  units over 33 years against about 55%), and replacements run faster than NREL's 2.5-3%/yr of stock including
  growth, both saying distribution transformers outlive DOE's 32-year mean.
- **Retirement records in place of proxies.** Thermal, hydro and biomass lifetimes are now the capacity-weighted ages
  at which US generators actually retired, 2002-2025 (EIA-860 2025, frozen as `eia860_2025_retired_us.csv`;
  `retire.observed_ages()`): early, central and late at the 25th percentile, mean and 75th percentile, with the
  Weibull shape of the same coefficient of variation. Combined cycle, which has rarely retired, takes its own
  censored mean as early and the combustion-turbine and steam-turbine means as central and late. The four nuclear
  units retire at their NRC licence dates (`nuclear_licences.csv`; units 2 derived, to verify), and in the late case
  after a subsequent 20-year renewal. Two EIA-860 county names are corrected at load (`COUNTY_FIX`), leaving no
  unassigned zone.
- **The CEM's side.** `read_buildout` spreads a pathway step's build (yearly to 2032, then five-yearly) over the years
  since the previous step, and reads the CEM's `h2` as `h2_storage` (its statewide hydrogen Store, MWh, the CEM's
  15-year life). `read_cem_retirements` and `apply_cem_retirements` (`--cem-retired`) hand thermal retirement to the
  CEM's per-unit retirements (export_supply_chain.py's `<out>_retired_units.csv`, by EIA-860 plant and generator,
  partial retirements allowed); nuclear keeps its licence date unless retired sooner. `forecast(by_vintage=True)` adds
  the online year to the keys.
- **Transformer gaps closed (estimated).** Transmission substation transformers are a fourth class (`tx_substation`):
  HIFLD's 3,317 in-service Texas substations at 69 kV and up x ERCOT's 90% share of Texas load x 2.1 transformers per
  substation (AEP Texas's FERC Form 1, 2023), about 6,270 at 51 MVA, held constant, with the large-power-transformer
  lifetimes. Reciprocating engines and small oil units share one step-up per 120 MVA block (SPP facilities studies)
  rather than one each. The distribution transformers' Weibull shape is 3.08, fitted to DOE's own lifetime table (89 FR
  29947, Table IV.20). Check, not a target: the modelled substation base averages 20-24 years against DOE's 38-40 for
  US large power transformers, which, like the distribution checks, says transformers last longer than the central
  case.
- **Wind partial repowering, `retire.repowering()`.** New blades, hubs and nacelles on old towers, at ages 8-18 (LBNL
  wind market reports), as a flow of its own and not a retirement: the plant's end of life is unchanged (Rand et al.
  2026: the effect on lifespan is not yet known). Rates from USGS's turbine database for Texas: about 8% a year of the
  eligible, not yet repowered capacity in 2017-2020 (early case, to 2028, tapering in 2029) and about 2.5% in 2021-2025
  (central, to 2028); none in the late case. The credit window closes with P.L. 119-21 and IRS Notice 2025-42
  (construction by 4 July 2026, service within four years). About 39% of the 2005-2014 vintages and 90% of 2000-2004
  were already repowered by 2025. Central 1,180 MW in 2026-2028; early 4,250 MW.
- **Tonnes reaching end of life, `retire.tonnes()`.** Material in what retires (plants by vintage, repowered rotors and
  nacelles, transformers, EV packs), from per-MW, per-MWh, per-MVA and per-unit intensities in
  `data/texas_fleet/material_intensity.csv`, each row with its source and location and a low and high from the
  sources' ranges: NREL/TP-6A20-81483 (2023), JRC EUR 30095 EN (2020) and Cooperman et al. (2021) for wind; IEA-PVPS
  T12-33:2026 for solar, per MW DC (the fleet's DC/AC ratio, 1.30); Jasper et al. (2026) for grid batteries, its
  supplementary enclosure and balance-of-system split itemised; ABB's 250 MVA EPD and IEA-PVPS Table 49 for power and
  pad-mount transformers, and DOE's 2024 distribution transformer rule (Table IV.17, 482 lb for the 25 kVA overhead
  unit) with its 2012 TSD's design report for the split; Argonne (2010) and IEA (2021) for coal, combined cycle and
  nuclear plants, IEA's copper, nickel, chromium, cobalt and molybdenum digitized from its figure; NREL (2015) via the
  battery network's yard cost for EV pack modules. Gas steam, oil and biomass plants use coal's figures (a proxy);
  simple-cycle turbines take package masses for steel (Baker Hughes LM6000PF, Siemens SGT-8000H) and the combined-cycle
  metals (proxy), gas engines the Wartsila 34SG and 50SG leaflets' masses, and hydro Sullivan et al. (2010) and IEA
  (2021) for steel, copper and aluminium, with dam concrete only in the high case (dams are rarely removed). Solar is split into the module (scaled by install
  year to that year's module mass: crystalline silicon and CdTe at their masses, ITRPV efficiencies and IEA-PVPS LCI
  reports, weighted by LBNL's thin-film share of US utility additions; 129 t/MW in 2008 to 58 in 2024) and the plant
  (cabling, structure, foundations). Battery cell minerals reuse the battery network's ICCT/GREET intensities: grid
  storage with the LFP share by vintage interpolated between global points (10% in 2015, 33% in 2020, 65% in 2022,
  80% in 2023, 90% in 2025: Wood Mackenzie, IEA) and NMC811 standing in for NMC; EV packs by model-year chemistry.
  Central, 2026-2050: about 37.6 Mt, of which 22.6 Mt is concrete (mostly wind foundations, often left partly in
  place) and 8.7 Mt steel; 0.51 Mt of blade composite; 3.1 Mt of EV pack modules holding 32 kt of lithium, 199 kt of
  nickel and 26 kt of cobalt; 21 kt of graphite and 1.7 kt of lithium in grid battery cells.
- **EV battery packs, `retire.ev_packs()`.** Texas light-duty EVs reaching end of life, statewide, 2026-2050: the
  registered stock by model year (Atlas EV Hub's copy of the Texas DMV file, snapshot 2026-06-01: 380,554 BEV and
  74,687 PHEV, taken as in service at the end of 2025) and future sales (EIA AEO2026, West South Central, times Texas's
  share of that division's EVs from AFDC/Experian 2025: 0.863 BEV, 0.668 PHEV; 2026 less the model-2026 vehicles
  already registered; cases CB2026 by default, ALTTRNP and HM2026 by `--ev-sales`), each vintage retiring at a
  vehicle survival curve (Weibull fits to Lu (2006) NHTSA for early, Greene and Leard (2022) via ORNL TEDB for central
  and late), times the pack kWh and US chemistry of its model year (DOE FOTW and IEA Global EV Outlook). Packs retire
  with the vehicle (failure replacement under 0.5% for model years 2016 on). Checks: AEO2026's 2025 WSC BEV sales
  times Texas's share give 92 k, against the observed 2025 stock gain of 92.7 k. Central: 355 GWh (4.9 M vehicles)
  retired 2026-2050, 1,265 GWh in service in 2050; early 575 GWh, late 270.
- **The battery network's terms, `retire.network_eol()` and `retire.network_check()`.** Texas packs reaching end of
  life by year, use (storage, ev) and the network's chemistry groups (lfp, nmc_hi, nmc_lo), and Texas's share of the
  network's own US retirements to 2040 (its US placements retired at `battery.LIFECYCLE` lifetimes). Texas is inside
  the network's US region, so this is a check, not an addition. Central: about 9-10% of US EV pack retirements from
  2030, 2-3% of storage. The two lifetimes differ: the network retires storage at a 10-year mean (tool #6's central is
  15) and EVs at Xu et al. (2020); at the network's 10 years Texas would be 11-12% of US storage retirements to 2030.
  `scripts/texas_retire.py` writes `ev_packs.csv`, `ev_check.csv`, `network_eol.csv` and `network_check.csv`.

- **Rare earths and magnets, PRELIMINARY (`critmin_net.ree`)**: a second network on the engine, from the frozen
  `data/ree_2023_2024/` inputs. Five deposit types, crack, separation (NdPr one good; Dy, Tb, La, Ce and the rest as
  co-products), metal, alloy, sintered magnets by grade (EV, wind, other), and swarf recycling, over LLNL's regions
  plus Myanmar's mines. `solve()` for 2023-2024 on either demand source (IEA's magnet REE or Iluka's NdPr),
  `forward()` to 2040 on IEA's outlook with named projects, China's mine quota and a Myanmar cut. Nothing else
  moves: the battery model and its baseline are unchanged.
- `scripts/ree_check.py` (the network against 2023-2024: USGS mine output, separation and magnet shares, recycling,
  prices), `scripts/ree_forward.py` (six scenarios), `tests/test_ree.py` (inputs and projects without a solver; the
  2023-2024 backcast and the forward solve with one).
- **Demand (proposed 2026-12-07, confirmed by Jones 2026-12-08): Iluka's consultant average (Adamas, Project Blue, Wood Mackenzie) is the base,
  read as REE going into magnet making**, with IEA's scenarios for growth only. Checked by NdPr mass balance against
  USGS ore: Iluka's reading needs 47 kt of primary NdPr metal a year against 56-59 kt supplied (a surplus, as the
  halving of NdPr prices in 2023-2024 says there was; it is bought by stock buyers, below). IEA's
  'magnet REE' is all demand for Nd, Pr, Dy and Tb, only 60% of it magnets (C259), and needs 71-94 kt in every
  reading: it cannot be met from what was mined.
- **Stock buyers (2026-12-07, Jones: "update the Dy, La and Ce prices")**: each oxide's surplus over its observed
  use (what the observed mining makes, less magnets' content net of recycling and direct use) is bought on a demand
  curve (`load()`'s `stock` and `stock_anchor`, `network(stock=True)`, elasticity -0.5 a PLACEHOLDER) through the
  observed years' mean surplus and mean price, one curve for every year, buying at most at that mean price
  (stockpiles do not outbid users): NdPr, Dy, Tb, La and Ce in 2023-2024, the co-products Dy, La and Ce in later
  years. Before, surplus went unused at no value, so Dy, La and Ce priced at nothing and NdPr and Tb carried the
  whole joint cost. 2024's Dy and Tb prices are MCS 2026's (257, 812). `stock=False` gives the network without them.
- **Nothing is calibrated (2026-12-08; Jones, 2026-12-07: "never fit to a year ... use curves or equations that use
  dynamics to get close to real data")**. The first version calibrated 2023 by positive mathematical programming
  (each mine held at its USGS level, the holds' duals turned into quadratic costs and carried to every year) and
  held 2024 out; that fits a year, so `calibrate()`, its wedges and `CAL_YEAR` are gone. Each year's facts are
  inputs: mine output and China's quotas, reported costs, demand. China's mines are held to their quotas (USGS
  reports China's output as the quota) and Myanmar's to its recorded output, with no headroom; elsewhere capacity is
  observed output x HEADROOM (1.2), a stand-in where no nameplate is published. Parameters that only observed
  outcomes give are estimated across both years, never anchored to one: China's processing cost (below), China's
  separation capacity (its quota times the mean ratio of separation to quota), the stock curves.
- **Lynas's cost per kg fed, not per kg sold** (a units error): its cost of sales per kg REO sold (D39 2023, D40 2024,
  each year's) is turned into a cost per kg of Mt Weld REO fed by NdPr's recovered share of the feed over its share
  of Lynas's sales (46% in FY24, D28's note), about 0.46 kg sold per kg fed, since Lynas cut La and Ce: crack and
  separate USD 5.6 (2023) and 6.1 (2024) per kg fed, where 14.8 had stood. This one correction is what brings Mt
  Weld and Mountain Pass into production without wedges.
- **China's processing cost** (GAPS.md item 6's "inferred from prices"): what Mountain Pass ore was worth as oxides at
  each year's prices less what China paid for it (MP's realised price), averaged over 2023 (4.3) and 2024 (4.0):
  USD 4.2 per kg REO fed, in every year.
- **Australian ore stays out of China**: Lynas's chain is integrated (Mt Weld, Kalgoorlie, Malaysia). Australia's ore
  is its own deposit type, `mtweld` (Mt Weld's distribution), with a prohibitive tariff into China on it and its
  concentrate, so the ban follows the ore through other regions; Thailand's 2-4 kt, which does go to China, is
  kept out with it (a known error).
- **The backcast (`scripts/ree_check.py`), Iluka's base, model / observed; every number a check, nothing held**:
  - Mines, kt REO: world 379 / 376 (2023) and 387 / 384 (2024); US 37.7 / 41.6 and 45.9 / 45.5; Australia 23.5 /
    19.6 and 31.5 / 31.1; China and Myanmar at their quotas and output, as inputs. Australia and ROW sit at their
    capacity stand-ins.
  - China's share of separation 91% and 92% (IEA: 91%); of magnets 90% and 99% (92%, 94%).
  - Prices, USD per kg: NdPr 64 / 75 and 39 / 55 (falls 39% against 27%, levels 14-28% low); La 0.97 / 0.96 and
    0.72 / 0.97; Ce 1.12 / 1.03 and 0.84 / 1.21; Dy 97 / 330 and 294 / 257; Tb 348 / 1,298 and 1,055 / 812. In 2024
    Dy and Tb sit at the stock curves' ceiling (the two years' mean price), so those buyers, not the network, set
    them: the remaining anchor, kept by Jones 2026-12-08.
  - IEA's demand reading prices NdPr at 138 in both years (75, 55): it cannot be met from what was mined, so Iluka's
    reading stays the base.
  - Physical records behind the misses, before any parameter: Iluka's demand is 2024's in both years (2023's would
    move NdPr's level); the ionic-clay distribution is two unnamed head samples (GAPS.md item 1), which sets Dy and
    Tb; Dy and Tb per magnet are fixed (no thrifting or substitution).
- **Forward runs on named projects (2026-12-08; `forward()`'s default, `network(projects=, substitute=)`, both off
  by default so the backcast is unchanged)**. New frozen input `data/ree_2023_2024/projects.csv` (639 rows, ids E:
  about 160 projects from company filings, technical reports and exchange announcements, and IEA's outlook by
  country); every row the network reads checked against its source (55: 50 confirmed, 3 corrected, 2 not found;
  `verification.csv`), plus Kangankunde's and Pela Ema's operating costs (E638, E639). Mines now grow only by:
  - committed projects (operating, ramping, building or past FID) from their first year at no capital cost:
    Kangankunde, Serra Verde's Pela Ema, Longonjo, Nolans;
  - studied projects (DFS or PFS), built from their first year at their own capital and operating cost up to their
    capacity: Caldeira, Carina, Songwe, Vara Mada, Makuutu, Browns Range, Yangibana, Koppamurra, Wicheeda;
  - existing mines' brownfield room, half their 2024 capacity (the battery horizon's EXPANSION share); Myanmar held
    at its 2024 output;
  - greenfield mines of each ore type outside China and Myanmar, at the median capital and operating cost of that
    type's studied projects (monazite 55 USD per kg a year and 18 USD per kg; ionic clays 78 and 32), after the
    region's mine lead, dearer the more are built (below).
  Each project is a deposit of its own with its published NdPr, Dy and Tb shares of TREO (the ore type's sample for
  the rest): with China's ionic-clay sample, every clay mine was Dy-rich and greenfield clays won everywhere.
  Separation plants committed for 2027 join their regions: Eneabba, Mountain Pass to 20 kt, Ucore's Louisiana line.
  Left out, and why, in `PROJECTS`' notes: no TREO basis (Donald, Colossus), unverified (Ngualla), ores the model
  has no type for (peralkaline and eudialyte).
- **Dy for Tb in magnets** (`TB_PER_DY`, 1.63 kg of Dy per kg of Tb at equal coercivity: Durgun et al. 2025's
  grain-boundary diffusion at 0.4 wt%, 568 against 348 kA/m; the ratio is ours, and no peer-reviewed ratio was
  found): two alloy routes per grade beside the published mix, from the first projected year.
- **Greenfield mines dearer the more are built** (`greenfield_curve()`): the studied projects, in order of all-in cost
  (operating cost plus capital at the battery horizon's CRF), trace a cost curve over their cumulative capacity,
  cost rising about 35% for each doubling (slope 0.43, fitted across the nine projects, not to any year). Greenfield
  output past them, all ore types and regions together, adds what that curve says the next mine would cost, on top
  of each greenfield mine's own (build()'s cost_curve). Before, every greenfield mine cost the same, so prices went
  flat after 2028 in every scenario.
- **Magnet demand on demand curves in projected years** (`forward(magnet_curves=True)`, as the battery horizon's end
  uses): IEA's outlook quantity at the backcast's mean 2023-2024 magnet price by grade and region, with the
  short-run elasticity of demand for the magnet elements, Shojaeddini et al. 2025's Nd, Pr, Dy and Tb averaged
  (-0.125, C450-C456; the IMF's WP/2026/072 averages the same four). Short run because each year's curve answers that
  year's price alone; the long-run mean (-0.59) would cut 2040's demand by a third. With fixed demand and the
  shortage penalty (5x China's cost), demand went unmet once greenfield costs passed the penalty, and the last year
  (which may leave none unmet) built for the whole shortfall.
- **Kangankunde's operating cost** (E638, US$2.92 per kg TREO FOB, its 2024 feasibility study as Lindian's annual
  report restates it): it runs from 2026, where on the monazite median it stood idle. Pela Ema's one published cash
  cost (E639) is a ramp-up year's, 138 t sold, so it keeps the clays' median.
- **Oxide stocks carried between projected years** (`network(carry=True)`, on in `forward()`): anyone may hold
  separated oxides from one year to the next at 8% a year (the battery horizon's `RATE`) of the oxide's mean
  2023-2024 price. Without them each year's prices answered that year alone: in 2025-2027, before new mines could
  open, Dy and Tb ran short and, mined with NdPr, took all the mines' cost (NdPr 10 USD per kg in 2027, Dy 1,929,
  Tb 3,066). Stocks are held with perfect foresight, an upper bound; NdPr stocks build to about 30 kt.
- **Engine: `build(stockpile=...)`'s `hold_unit` takes (stage, good) keys** as well as stages, for a holding cost per
  good. Stage keys work as before.
- **Engine: `build(group_limits=, ramp=)`**: a ceiling on a set of nodes' summed output in a year, and a limit on how
  much it may grow over the year before (a build-up time for what needs no plant of its own). Both bind on pooled
  nodes, whose own capacity does not. `combine()` merges them. None adds nothing.
- **2025 check** (`scripts/ree_check.py`): the forward run's 2025 prices against USGS's (D3, D22, D23) and Lynas's
  China NdPr (D33). 2025 is not an input. NdPr 65 against 69 and 55; Dy 294 against 239; Tb 2,586 against 1,010
  (no stocks at the start; see the switching entry). Also the Tb/Dy ratio of what is made against China's
  separated output (Baiinfo via Xiamen Tungsten, B128-B139): 0.19-0.20 against 0.17-0.18.
- **USGS prices for 2016-2025** (D143-D163, from the Mineral Commodity Summaries 2021, 2025 and 2026 PDFs at
  pubs.usgs.gov): Dy and Tb oxide every year, Nd oxide 2016-2020, NdPr 2021-2022. D20-D23 (2024-2025 Dy and Tb), until
  now taken from search text, were read from the source and confirmed. Checks only: the check script compares Tb's
  price over Dy's, the model's 2025-2040 (1.38-1.46) against USGS's 2016-2025 (2.1-5.4, mean 3.2).
- **Dy-Tb switching on an expert curve, built up over years** (`substitution()`, `substitution_blocks()`; C484-C490,
  Smith 2018's elicitation): free in both directions, the substitution routes held Tb at about 1.4 times Dy in every
  year, against 2.1-5.4 in USGS's 2016-2025 prices. Each route now has the experts' five-year curve as a cost curve
  on the share of each grade's alloy it makes (mirrored for Dy in place of Tb), and its share may grow by at most
  1.9% of the alloy a year: the curve's first block over the experts' five years, as a build rate limits plants.
  Switching is closed in the observed years (pooled, so `cap_max` had not closed it: the forward run's 2024 Tb was
  443 against the backcast's 1,055; now both are 1,055). Tb/Dy is about 8.8 in 2025-2027, 2.4 in 2028, 1.4 from
  2035; the mean over 2025-2040 is 2.9. The result is sharp in the rate: 5% a year pins Tb at 1.4 times Dy.
- **Longer mine leads solve**: a mine lead past the observed years held starting capacity, headroom included, above
  Myanmar's ceiling (its 2024 output), so `forward(lead={'ree_mine': 8})` was infeasible. Starting capacity is now
  within the ceiling; the base case is unchanged.
- **`docs/ree.md`**: the network, how to run it, the base case and its sources, `forward()`'s options and how to
  add a scenario, and what a scenario cannot set yet (export controls, the DoD price floor, a quota path).
- **Base case defaults confirmed** (Jones, 2026-12-08): Iluka's demand base, the stock buyers' cap at the mean
  2023-2024 price, and the short-run elasticity (-0.125). Every other option is a scenario.
- **Base case, IEA STEPS, PRELIMINARY**: NdPr 65 (2025), 81 (2028), 91 (2030), 117 (2035) and 143 (2040) USD per kg;
  Dy 294 to 421; Tb 2,586 in 2025, 774 in 2028, 581 in 2040. Nothing is unmet; magnets taken fall from 94% of IEA's
  quantity in 2025 to 87% in 2040. Mines in 2040: allies 118 kt, ROW 66, US 82 (Mountain Pass at its brownfield ceiling), China at its 2024
  quota, Myanmar at its 2024 output. APS and NZE reach NdPr 175 and 202 by 2040; without China's quota, 81.
  `STEPS_open` keeps the earlier open build (fixed demand, no substitution, no stocks) for comparison.

- **Grid equipment, the transformer chain: frozen inputs** (`src/critmin_net/data/grid_2023_2024/`, 1,696 rows in five
  files, ids G, H, T, M, D), for the network scoped in `docs/grid-scope.md`: electrical steel, cores, winding wire,
  bushings and tap changers, transformers in tool #6's classes and shunt reactors, for the US with Texas as a part of
  US demand. An independent check of 184 rows (181 confirmed, 3 corrected, applied in the rows); `GAPS.md` lists what
  the sources do not give. No model reads them yet; nothing else changes.
- **`docs/grid-scope.md`**: grid equipment as separate chains on the one engine (transformers first, then switching
  and reactive power, then lines; power electronics and HVDC as their own networks), each taking the others' demand
  as fixed and solved in turn; national first with Texas as a subset; levels global, national, state (Jones,
  2026-12-09).
- **`docs/levels-scope.md`**: the state level as demand parts of a region's demand, sharing its balance and price,
  off by default; a test of whether a state moves the national price; paper 2's Texas bookkeeping moved into it.
- **`build(demand_parts=...)`**, step 1 of that scope: `{(good, region, year): {part: {"share": s} or {"units": q} or
  both}}` splits a region's final demand (with its extra demand) and its demand curve into named parts in the one
  balance, at one price; no node, region or arc is added. A share takes that share of the demand and of each curve
  block; units are fixed demand (a number or a linear expression), replacing the part's share if it has one; shares
  must add to one. `parts_served(h)`, and `results()["served_parts"]`, give each part's demand served. `combine()`
  unites it like the other keyed options. Off unless used: `h["served"]` keeps its keys, and nothing else moves
  (`tests/test_parts.py`: shares alone reproduce the unsplit objective and price on a toy worked by hand).
- **`critmin_net.grid`: the transformer chain and its 2023-2024 backcast** (step 2 of `docs/grid-scope.md`).
  GOES and amorphous ribbon, stacked and wound cores, copper and aluminium conductor, and transformers in tool #6's
  classes plus shunt reactors, on US, MEX, ALLY, CHN and ROW, with rules of origin and US tariffs as in force. Inputs
  from `data/grid_backcast/anchors.csv`, new, written by `scripts/grid_backcast_inputs.py` from `grid_2023_2024/`'s
  rows by id: each input or held-out check with its method (direct, derived, stand-in) and source ids.
  `grid.solve()` (an LP, capacity as given), `grid.check()` (the model against the checks),
  `scripts/grid_backcast.py`. No calibration: the first run misses Mexico's and the allies' share of US imports and
  Mexico's GOES imports, each traced to a named stand-in (`docs/grid-scope.md`, `GAPS.md`). Texas can be a demand
  part of the US. Nothing else changes; `tests/test_grid.py`.
- **Grid transformer chain: a second collection of frozen inputs** in `grid_2023_2024/` (1,591 rows in six
  files, ids X, A, W, P, S, U), for the stand-ins the first backcast missed on: plants, capacity and revenue per kVA in
  Mexico, the allies, the rest of the world and China; tariffs, anti-dumping duties and procurement rules outside the
  US; GOES capacity and output by producer (China's from the China Society for Metals); US plants; freight to the
  first US port by origin. An independent check of 168 rows (166 confirmed, 2 corrected, applied in the rows);
  `GAPS.md` adds what is still missing and where sources disagree. The backcast does not read them yet.
- **`build(freight=...)`**: an arc's trade cost as a share of the traded good's value, keyed like tariffs
  (`{(stage, [good,] exporter, importer): share or {year: share}}`), in place of `ship_value_share` there; a year
  without a share keeps the default. Off unless used (`tests/test_freight.py`: the default share on every arc changes
  nothing; freight of the default plus t equals a tariff t). `combine()` unites it like tariffs.
- **The transformer backcast on the second collection**: `scripts/grid_backcast_inputs.py` reads the new files and
  replaces the stand-ins they give values for (GOES capacity by region, assembly cost outside the US on one price
  basis, Mexico's by its pay, US distribution capacity, part of Mexico's and the allies' assembly capacity), and adds
  tariffs into every region and freight into the US by origin; `grid.load()` reads both, `grid.network()` passes
  freight. `anchors.csv` now 837 rows (642 inputs, 172 stand-ins). Still uncalibrated: the misses move from cost to
  capacity (`docs/grid-scope.md`, second run).
- **Grid transformer chain: a third collection of frozen inputs** in `grid_2023_2024/` (2,775 rows in five files,
  ids N, F, K, Y, Z): national transformer output and utilisation, makers and plants (capacity, staff, floor area);
  installed transformer fleets and additions by voltage (China's CEC and NEA, KEPCO, TEİAŞ and TEDAŞ, CFE, ONS, CEA,
  Terna, REE, SEC, NEPRA, Eskom, EVN, PLN and others) and Ember's generation capacity. Independent checks of 359 rows
  (353 confirmed, 6 corrected, applied in the rows).
- **The transformer backcast on the third collection**: capacity outside the US is output over makers' utilisation,
  or published plant capacity, in place of demand x 1.15; demand outside the US is what grids install (published
  fleets' stock change plus retirements over a 40-year life, or gross additions; the median fleet per GW of
  generation where no fleet is published; step-ups from generation added), in place of the IEA total less US and
  Chinese output. China's demand is no longer its output. `anchors.csv` 837 rows (126 stand-ins). Still
  uncalibrated: the misses now trace to one cost per region (`docs/grid-scope.md`, third run).
- **Supply curves for the transformer backcast** (`grid.network(curves=True)`, `grid.solve(curves=True)`,
  `scripts/grid_backcast.py --curves`; off by default, so the default run is unchanged at 65,769 million USD). Each
  region's assembly is a stepped curve through the engine's `cost_curve`. There is a step per maker whose revenue per
  kVA is in the rows: India's listed makers and Turkey's Astor for the rest of the world, China XD and TBEA for China.
  Each step is sized by the maker's MVA and costed as the region's cost is. Then comes an emergency step above
  capacity, the US Census's emergency capacity over full capacity (11-19%), at the overtime premium. The new
  anchors rows are in group `curve` (300 rows). Result: imports into the US split among Mexico, China and the rest of
  the world, but US and allied plants still make almost nothing. Every foreign step is below their one cost, so the
  gap is not one curves close (`docs/grid-scope.md`, supply curves).
- **The allies' assembly cost by class:** Japan's production value per kVA in the matching size band (METI,
  A147-A152), against the US value of the same class, in place of its large-unit band for every class. Allied
  distribution falls from 26,023 to 10,832 USD/MVA (2023) and substation from 6,735 to 5,067. The allies now make
  200-300 GVA a year in the backcast and supply 26% of US large-unit imports in 2024 (32.5% observed). Default
  objective 64,497 million USD (was 65,769) (`docs/grid-scope.md`, the allies' cost by class).
- **Qualification for the transformer backcast** (`grid.network(qualify=True)`, `grid.solve(qualify=True)`,
  `scripts/grid_backcast.py --qualify`; off by default): US buyers take a US-standard good per class, made only in the
  qualified share of each region's capacity (the anchors' new `qualify` rows, from DOE's makers and plants and
  utilities' and the RUS approved lists). US plants now make about two-thirds of US distribution units (observed about
  70%), and about 9 GVA of US pad-mount demand goes unmet each year. New engine option `params["short_last"]` (unmet
  demand in the last year too; off by default). Two frozen collections: `qualification.csv` (159 rows, ids Q) and
  `orders.csv` (401 rows, ids B, for the order queue; not read yet), with `verification_5.csv` (143 rows checked, 134
  confirmed, 8 corrected, 1 not reached). The default backcast is unchanged (`docs/grid-scope.md`, qualification).
- **The order queue and buyers' rules for the transformer backcast** (`grid.solve(queue=True, home=True)`; off by
  default). Engine: `params["backlog"]` (unmet orders owed the next year at the shortage penalty per year waited, from
  a starting queue) and `build(import_cap=...)` (an importer's imports from one or several exporters at most a share
  of its demand). The grid's starting US queue comes from the lengthening of lead times from 2019 to 2022; the
  2023-2024 lead times stay checks (the queue's wait by Little's law). The allies' imports of distribution, substation
  units and reactors from China and the rest of the world are capped at the share of their demand held by utilities
  under no rule (Japan, Canada, Australia; stand-in). The allies' large-unit qualified share is 0.60-0.62, from 1, and
  Canada's large-unit plants (about 9.5 GVA) join the allies' capacity. With the queue, US plants run full in every
  class and the US distribution import share is 0.29 (observed 0.275); the wait is a third to a half of the quoted
  lead times, and the allies' share of US large-unit imports stays about twice the observed. With the queue, the
  import-share checks divide by what was delivered. A fifth collection: `doe_certification.csv` (50 rows, ids C),
  `plants_canada.csv` (85, E), `lead_times_origin.csv` (229, L), `buyers_rules.csv` (117, R), with
  `verification_6.csv` (93 checked, 88 confirmed, 5 corrected). The default backcast is unchanged at $64,497M
  (`docs/grid-scope.md`, the order queue).
- **Fixed: the transformer backcast's import checks by origin** counted only the partners the first collection
  listed, so the allies' and the rest of the world's observed shares were too low (the allies' share of US large-unit
  imports read 0.33; with every partner it is 0.56). They now sum every partner (`us_imports_by_partner.csv`, 280
  rows, ids V, UN Comtrade). Checks only; no input moves.
- **The transformer backcast: Taiwan's demand with the allies, home buyers first, Canada's and Colombia's
  distribution plants.** Taiwan's demand moves from the rest of the world to the allies, where its makers' capacity
  and its exports already were (about 15 GVA a year; the default backcast moves from $64,497M to $64,503M). Where
  utilities buy at home under a rule (Korea, Taiwan, the EU), each country's listed plants make their share of its
  demand, and that much of the allies' qualified capacity is not open to US buyers (the large-unit qualified share
  falls from 0.60-0.62 to 0.47-0.52). Canada's distribution plants (Cam Tran, Pioneer Granby; about 2 GVA) join the
  allies' capacity, and Colombia's plants (DANE) are named in the rest of the world's, all qualified. With
  qualification, the queue and buyers' rules, US large-unit imports by origin match within 0.03 (the allies 0.55
  against 0.56); distribution does not yet (the allies 0.30 against 0.49, the rest of the world 0.24 against 0.17), and
  Taiwan's distribution capacity was missing (refined below). A hold from the makers' own 2022 sales by destination and Brazil as
  qualified for distribution were tried and not used (`docs/grid-scope.md`). A sixth collection:
  `plants_distribution.csv` (111 rows, ids J) and `makers_destinations.csv` (269, O), with `verification_7.csv`
  (58 checked, 57 confirmed, 1 corrected).
  Refined the same day: Fortune split by class from its unit plan and kVA sold (5% distribution), Taiwan's other
  makers from Fortune's share of Taiwan's output by class, and Colombia's qualified part as the share its plants
  exported in 2022 (DANE). US imports by origin: large units within 0.02 of observed; distribution the allies 0.35
  (0.49 observed), Mexico 0.54 (0.31), the rest of the world 0.11 (0.17). Default backcast $64,494M.


## 0.18.0 (2026-12-05)

The last two engine additions in `docs/networks-outline.md` (section 2), before the next networks. Off unless used:
the battery model's objectives and tables are unchanged.

- **`network.combine(parts, demand="sum")`**: several networks as one model, from `[(net, params, build options),
  ...]` to `(net, params, options)` for `build()`. Goods with the same (stage, name) are one good and processes with
  the same key one process; a shared process's co-products are united good by good. Keys by good, process or node
  are united and must agree where shared. Settings keyed by a stage (plant size, starting capacity, lead, losses,
  stage-wide tariffs and limits, cost multipliers, build lives, the stockpile's stages, short/no-trade/value-alone
  stages) apply to every process at the stage, so a stage two networks share must carry them alike, or it refuses.
  Years, regions and whole-model settings must be identical. Final demand and extra demand on a shared good add up
  (`demand="same"`: counted once). Unknown keys are refused rather than dropped.
- **Byproducts of hosts outside the network:** `check_net` accepts a good that only comes as a co-product (gallium in
  Bayer liquor). `critmin_net.examples.byproduct()` is the worked pattern (host output from outside, at no cost here
  and free to go unused; the content a co-product, not traded and valued at nothing; recovery at a cost and a yield),
  with a `stages` argument to name its stages apart from another network's.
- Tests (`tests/test_combine.py`, solved by the pip wheel): networks with nothing in common solve to the sum of their
  optima, node for node; two magnet chains compete for one mine, at the hand-computed cost; demand adds or is
  counted once; conflicts are refused; gallium is recovered only where alumina is refined, up to host output x
  content x yield, with host output by year; germanium and indium share one zinc host once combined. Solver tests:
  the battery network and its horizon combined with themselves solve to their own optima; the battery network plus
  gallium solves to the two added.

## 0.17.0 (2026-11-26)

- **Repository:** the prototype's folders (`models/six-stage-mineralnet/`, `archive/lithiumsc-experiments/`) are
  removed; Sara Alavi's own model is in her repository. Credit is one factual line wherever the model's origin appears:
  built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium prototype by Sara Alavi, since rebuilt.
  `pyproject.toml` lists the author of this code.

- **`horizon.build(m, ...)`** adds the horizon to a model another model can share (an energy model, in a joint
  solve): returns (objective, handles, info). On top of the horizon's own options it takes `extra_demand` (another
  model's purchases, as numbers or linear expressions), `limits` (the lower ceiling wins), `cap_max` (replaces a node's
  ceiling) and `tariffs` (the higher rate wins; a new arc has no tariff in years not given). `run()` now builds through it; its results are unchanged (the same
  objectives and, at a fixed `PYTHONHASHSEED`, byte-identical export tables).
- **Ties depend on Python's hash seed.** Where the horizon has equally cheap plans, which one the solver returns can
  change from one Python process to the next (set iteration order), with the objective unchanged. Set
  `PYTHONHASHSEED` (e.g. 0) when tables must repeat exactly, as for scenario sets and cluster runs.
- Tests: `horizon.build()` alone solves to `run()`'s objective, and one more GWh of US LFP cells a year costs what the
  cell balances' duals say; its options merge as documented.

## 0.16.1 (2026-11-25)

- The repository is public (Jones, 2026-11-25) and archived on Zenodo: `.zenodo.json` gives the deposit's metadata
  (MIT, open access, the author's ORCID and affiliation), and each GitHub release now makes a Zenodo version with its
  own DOI. No model change.

## 0.16.0 (2026-11-25)

**The lithium network is retired.** critmin-net began as a port of Alavi's six-stage lithium network; the battery
network replaced it, and every test now runs on the current model. The lithium network remains in history (0.15.x).
The battery model's numbers are unchanged: the same objectives and exported tables for the battery network, its
calibration, and the horizon's cases, before and after.

- **Removed from `network.py`:** Alavi's table readers (`load_data`, `data`, `CRITMIN_ALAVI_DATA`, `HAS_ALAVI`), the
  lithium sets (`LITHIUM`, `GOODS`, `PROCESSES`, `RECIPE` and the rest), her parameters (`NOTEBOOK`, `PUBLISHED`),
  `check_agreement()`, the lithium calibration (`calibrated()`, `shares_2024()`, `pipeline_shares()`, `ramp_rates()`,
  `grid_demand()`), paper 2's cell prices (`us_cell_price()`, `us_cell_prices()`), and the hooks only the lithium
  network used: `extra_cell_demand`, `tactics`, `yields`, `cobalt`, `ev_scale`, and the params `fixed_cap`, `pipeline`,
  `ramp`, `ramp_floor`, `grid_demand`, `tariff_advalorem` and `shortage_mult_region`. `extra_demand` and `tariffs` do
  what the first and fourth did, on any network.
- **build() needs a network and its params** (no default network). `ship_value_share` defaults to
  `SHIP_VALUE_SHARE` (it was her per-unit shipping cost). The stockpile's `stages` default to every stage of the
  network. `results()` keeps the generic results (cost, unmet demand, stock, purchases, output by stage, duals) and
  drops the lithium summaries (cell shares, US imports, coupled-year cell output, the build pattern, cell duals).
- **Removed data:** Alavi's inputs and reference solution (already out of the tree) and five of six calibration
  tables (`capacity_pipeline`, `grid_storage`, `regional_shares_2024`, `stage_costs_us_china`, `us_tariffs_2024`).
  `country_shares_2024.csv`, which the battery network reads, stays. The manifest lists 33 files.
- **Tests:** the 13 lithium tests and their baseline (`working_repo_5c3616a.json`) are gone, with
  `scripts/reference_sara_network.py`, the `alavi` marker and `tests/conftest.py`. The engine checks they carried
  (one balance per good, region and year; losses checked and costing more; the stockpile's options, its bridging a cut
  it sees coming, its holding cost, and its end condition) now run on the toy network in `test_lifecycle.py`, which
  the pip wheel's licence solves. New: `test_battery_numbers_unchanged` compares the battery network's and the
  horizon's objectives with `tests/baseline/battery_0.16.0.json`.
- **For the working repository** (critmin-energy-surrogatecoupling): paper 2's code calls `calibrated()` and
  `us_cell_price()`, so its pin must stay on 0.15.x until it moves to the battery network.

## 0.15.1 (2026-11-25)

- **The scenario set** (`scripts/battery_scenarios.py`, `scripts/battery_scenarios_summary.py`): 192 runs.
  - Axes: demand x policy x new-mine costs x foresight x persistence of 2024's patterns x cost path.
  - Each run is exported for cem-impacts. The runner can be resumed and run in parallel, and takes about 20 minutes
    on one machine.
  - All 192 solve with no unmet demand.
  - Cells and refining move with policy only. Lithium mining moves with new-mine costs, persistence and foresight.
- **Two myopic artefacts fixed,** found by the first full run (perfect-foresight results unchanged):
  - A myopic window charged a plant's capital only to its own end, so the US built half the world's cells for 45X's
    last full year and abandoned them. Capital is now charged to the horizon's end in every window
    (`battery.network(charge_to=)`).
  - Onshoring floors are soft (`KNOBS["floor_penalty"]`, 100 USD per kg or kWh short; ours, above their shadow
    prices, under 30). Before, a myopic run met the share by shrinking world output, with 2040 cells falling to about
    a quarter. `run()` returns `floor_short`.
- Tests: a myopic run builds no stranded US cells for 2030; myopic floors do not shrink the market; with perfect
  foresight every floor is met.

## 0.15.0 (2026-11-24)

- **The cem-impacts export** (`critmin_net.export`): `write(run, folder, scenario)` writes one folder per solved run
  in the format cem-impacts' critmin-net reader takes (`cem_impacts.adapters.critmin`, its Flows contract):
  - `run.json` and `production.csv`: what each process made, co-products as their own rows, the process tuple
    joined by ":";
  - `trade.csv`, `shortfall.csv`, `stock.csv` (the yards) and `price.csv` (balance duals, undiscounted).

  Names and units are critmin-net's own. `run()` returns the node-level `detail` this needs.
  `scripts/battery_horizon.py` writes every case's export to `results/battery_horizon/export/`. A test checks the
  format and that the amounts add up to the run's; it runs cem-impacts' own reader when that is installed. It passed
  with the local clone at c17a8e7.
- **Rules of origin in every year** (`KNOBS["rules_of_origin"]=True`). From 2025 only, the US had bought China's cells
  and anode through the DRC in 2023-2024, so it paid no tariff. Graphite mining's calibration tolerance goes from 2%
  to 4%, since its natural/synthetic split is not observed. 2040 results do not change.
- **Yards cost to hold** (`KNOBS["yard_cost"]`, engine `stockpile["hold_unit"]`, a cost per unit held a year):
  - The cost is Argonne's 150 USD per tonne a year (X165; an uncited assumption of theirs, for hybrid batteries, no
    dollar year). That is 1.30 USD per kWh for retired packs (module mass) and 0.75 for black mass (cell mass).
  - Holding had been free, since these goods carry no value: retired packs piled up to 3,200 GWh by 2040 and 2040
    recycling fell to 1,035 GWh-equivalent. With the cost, about 170 GWh remain and 1,390 is recycled.
  - Legal storage limits are recorded (X172-X178: a year in the US and China, three years in the EU), not imposed.
  - The data are 14 rows, X165-X178, all checked (9 confirmed, 5 corrected).
- `scripts/battery_sensitivity.py`: one knob at a time, low and high, against the default (not a Morris screen).
  China's cell and refining shares hold under every knob. Lithium mining moves only with greenfield costs,
  foresight and kept offsets. Cost moves with the discount rate, cost paths and supply elasticities.
- **The 2025 backcast** (`scripts/battery_backcast.py`, `data/battery_horizon/backcast/`): 258 observed rows for
  2024-2025 (cells, mining, refining, cathode, anode, capacity, prices), all checked (249 confirmed, 9 region
  assignments corrected). The model's 2025 shares miss the observed by 4.3 points on average. The large misses are
  the allies' cells (2% against 12%) and cobalt refining (allies 3% against 15%): 2024's offsets are dropped at once
  in 2025. Fading them to zero by 2030 cuts the mean miss to 2.9 points, with 2040 unchanged.
- **2024's offsets fade to zero by 2030** (`KNOBS["wedge_carry"]={2024: 1, 2025: 0.8, 2030: 0}`), not dropped at
  once in 2025 (Jones, 2026-11-24, on the backcast).
  - The allies' 2025 cells come out at 7% (12% observed), and 250 GWh-equivalent is recycled in 2025, not none.
  - Totals now count the offsets while they fade: 1.54 M M$ (STEPS, no policy), not comparable with 0.14.0's 1.43.
  - Onshoring adds 44 B USD (2.8%); current policy adds 14 B USD and pays 40 B USD of credits.
  - Lithium mined in 2040: allies 69%, rest of world and DRC 28% (new mines at own cost: 11% and 84%; myopic: 17% and
    79%).
  - Cells are still 92% Chinese in 2040.

## 0.14.0 (2026-11-24)

The battery model's last pieces. Horizon results move again (PRELIMINARY); the lithium model is unchanged (all 12
fingerprinted cases), and so is the battery network's 2023-2024 calibration.
- **Chile's Atacama held at its CORFO quotas** (`QUOTA_OPS`, `KNOBS["quotas"]`). Albemarle runs at 15.9 kt Li a year
  to 2043, SQM at 32.5 over 2026-2030, and the SQM-Codelco venture at 62.0 from 2031. They do not retire, and the
  region keeps their capacity. `curves.supply_blocks` takes a step (size, cost, size_2024) that keeps its size.
- **Pyromet+ on** (`PYRO`, `KNOBS["pyro"]`), as a refining route beside hydromet+ (one pooled plant):
  - NMC black mass to refined nickel and cobalt at 98%; lithium and manganese lost.
  - Costs from Argonne's EverBatt 2019, run at its defaults for the US, China and Korea. Its scope includes refining
    the alloy, and an independent check reproduced it from the workbook's formulas.
  - Converted at 3.7 kg of cells per kWh and to 2024 dollars by CPI-U.
  - China's and Korea's operating costs are derived from their totals (ours).
  - Existing capacity: Umicore Hoboken. At these costs it is never chosen, since hydromet+ also recovers lithium
    and manganese.
- **China's lithium royalty** from the provinces' rates by its mix: Jiangxi 6.5%, Qinghai 6%, Sichuan 4.5%. That is
  2.91 USD per kg, against 2.89 at the old midpoint.
- **Second life** cited:
  - The 80% viable share agrees with NREL's 80-90%.
  - The 20% anchor is the JRC's 2030 scenario.
  - Repurposing's 30 USD per kWh sits in NREL's 20-49.
- **Indonesia's nickel ore benchmark** is sourced (about 3.06 USD per kg Ni). Its royalty stays out of the cost,
  since it is in the HPAL plants' ore costs.
- Data: 37 rows added to `battery_horizon/mining/` (X128-X164), all confirmed by an independent check.
- `run()` returns `pyro` (GWh-equivalents of black mass by region and year).
- What it shows (STEPS, no policy):

  | Lithium mined, 2040 | Allies | Rest of world + DRC |
  |---|---|---|
  | Default (0.13.0 had 76% / 20%) | 70% | 27% |
  | New mines at their region's own cost | 15% | 81% |
  | Myopic | 23% | 74% |

## 0.13.0 (2026-11-24)

Committed together with 0.12.1: the two were developed in the same files. 0.12.1's horizon results are superseded;
the lithium model is unchanged (all 12 fingerprinted cases), and so is the battery network's 2023-2024 calibration.

Engine (`build()`): lead times by process; `params["cap_max"]`; reserves shared by several nodes; a stockpile that
opens in a given year; `no_transship` from a given year.


Structural fixes found when the foreign-entity rule and export controls showed no effect:
- **Rules of origin in the horizon** (`KNOBS["rules_of_origin"]`, from 2025): a region exports only what it made.
  Without it the US bought China's cathode and anode through the DRC, the one region with no US tariff, so tariffs,
  45X's foreign-entity rule and export controls all missed. Not in 2023-2024: trade there is not observed, and with
  the rule graphite mining calibrates to 3.5%, not 2%. `build(no_transship=)` takes a first year as well as True.
- **The DRC's costs**: `battery.costs()` gave the DRC China's cost at every stage without a number of its own (every
  stage but mining). It now takes the rest of the world's. The lithium model and the 2023-2024 calibration tests are
  unchanged.
- **No new DRC midstream by default** (`KNOBS["no_entry"]`): with rest-of-world costs and no US tariff, the DRC
  became the US's cathode and cell supplier from 2030 (230 GWh-eq of cathode), though it has no such plants and
  none is announced. Precursor, cathode, anode and cells there are held at 2024's (none); refining stays open.
  `no_entry=[]` lets it build.
- `run()` returns `trade` {(stage, good, exporter, importer, year): units}.
- Tests: regions export only what they make; the DRC builds no midstream; China's export controls stop its sales to
  the US; the foreign-entity cap holds and costs no less.

Mining realism (data: `battery_horizon/mining/`, 128 rows, ids X, every row checked independently: 114 confirmed, 14
corrected):
- **Brownfield expansions** (`EXPANSION`) where one is sourced:
  - lithium in Australia (47.9 USD per kg a year, 2-year lead), the rest of the world (18.49), China (115.11) and the
    US (309.74);
  - nickel in the allies (72.73) and the rest of the world (27.3).

  Each is a process beside the region's mines, at their operating cost, with room for half of 2024's capacity (ours).
- **Greenfield operating costs** (`GREENFIELD`) price new capacity on later years' lithium curves: allies 14.52, rest
  of the world 14.11, US 15.35. Chile's cheap Atacama brine cannot grow, since it has quotas.
- **Royalties and lease payments** (`ROYALTY`), added to every year's mining cost (calibration absorbs them in
  2023-2024):
  - lithium: allies 2.41, rest of the world 4.77 (Chile's CORFO payments 6.92), China 2.89;
  - nickel: allies 0.42, rest of the world 0.27;
  - graphite: rest of the world 0.015.
- **The DRC's cobalt export quota** (96.6 kt a year from 2026; `policy.drc_cobalt_quota()`) with policy on.
  `drc_quota=False` turns it off.
- `run()` counts expansions as their mineral's mining, returns `expanded`, and reports their builds at their own
  lead.
- U58 (Matawinie capex) was converted at the 2023 exchange rate; now 2022's (3.6905, was 3.5561).
- Pyrometallurgy stays off: recoveries are sourced, but no operating cost is.
- What it does (PRELIMINARY; STEPS, no policy after 2024):
  - Lithium mining in 2040:

    | Region | 0.12.1 | Now |
    |---|---|---|
    | Allies | 6% | 76% |
    | Rest of world | 87% | 17% |

    The flip comes from the greenfield costs and royalties: new rest-of-world supply no longer comes at Chile's brine
    cost.
  - Rest-of-world lithium expansions fill their room (61 kt) by 2030.
  - Nickel grows from 3.56 Mt (2024) to 4.25 Mt (2040), mostly through Indonesian HPAL expansions.

Policy, recycling and docs:
- 45X's foreign-entity rules (`policy={"feoc": True}`) and China's export controls (`china_controls`), as scenarios.
- Yards for retired packs and black mass (from 2025), and second life on a cost curve (up to 80% of retired EV packs
  viable). Pyromet+ is built but off.
- `KNOBS["greenfield"]`: `{}` prices new mines at their region's own cost (0.12.1's rule).
- `scripts/battery_horizon.py` adds two cases: China's export controls, and new mines at their region's own cost.
- `docs/battery-horizon.md`, its figures and the network diagram are redrawn: shredding and black mass as one stage,
  yards, hydromet+ and pyromet+, expansions and royalties.
- What it shows (PRELIMINARY; STEPS):
  - Policy changes who supplies the US (allies and the rest of the world instead of China), not where cells are made
    (China 92% in 2040).
  - The foreign-entity rule cuts China's anode to the US by up to a quarter in 2030-2032.
  - Onshoring adds 44 B USD (3.0%).
  - Lithium mining's regional split turns on the greenfield costs and on foresight:

    | Lithium mined, 2040 | Allies | Rest of world + DRC |
    |---|---|---|
    | Default | 76% | 20% |
    | New mines at their region's own cost | 8% | 88% |
    | Myopic | 19% | 78% |

## 0.12.1 (2026-11-24)

Fixes to the horizon's supply curves, found while drawing them, and visual docs. 0.12.0's horizon results are
superseded; the lithium model and the battery network's 2023-2024 are unchanged.
- Later years' supply curves are a merit order (`curves.supply_blocks(steps_total=)`):
  - existing operations at their own size (retiring) and costs;
  - new capacity up to the anchor at the region's sourced cost;
  - the curve's steps above the anchor.

  0.12.0 scaled known operations with world demand, so Greenbushes-cost lithium grew about sixfold by 2035. A first
  fix priced growth at each region's dearest operation instead, which set China's at Jiangte's lepidolite
  (43.6 USD per kg). Neither is what new capacity costs.
- The curve anchors for mining and refining now grow with the minerals' other uses as well as the batteries' need
  (about 3.4x to 2040, not 6x).
- `scripts/battery_horizon.py`: a case keeping 2024's offsets after 2024 (`wedge_carry`), the sensitivity the
  lithium result turns on.
- `docs/battery-horizon.md`: what the horizon is, how to run it, the knobs, results and what is weak. Figures
  (`docs/figures/`) are drawn by `scripts/battery_horizon_figures.py`, plus a network diagram
  (`battery_network.svg`).
- What it shows (PRELIMINARY; STEPS, discounted):
  - Resource cost:

    | Case | M M$ |
    |---|---|
    | No policy after 2024 | 1.423 |
    | Current policy | 1.430 |
    | Onshoring | 1.468 (+3.1%) |
    | Policy and onshoring | 1.506 |

  - Lithium mining by default goes 90% to the rest of the world by 2040, the cheapest new capacity (11.4 USD per kg).
    Keeping 2024's offsets reverses it (China 74%). It is the one result that turns on a choice; refining, cathode,
    cells and onshoring's cost barely move.
  - Cells: China 92% in 2040 (75% with onshoring floors). The US makes 11% in 2025 with 45X, falling to 5% by 2033.
  - Hydromet feed is about 1,650 GWh-equivalent in 2040, built almost all in China.

## 0.12.0 (2026-11-24)

The battery horizon on curves, with recycling built where it pays, US tariffs and 45X (Jones, 2026-11-24: "costs
should be curves just like supply and demand ... fixed projections are terrible for scenarios"). The lithium model is
unchanged (12 cases, identical fingerprints, results and prices), and so is the battery network's 2023-2024 (same
fingerprint, 142,530 M$). The 0.11.0 horizon's results are superseded.
- Engine (`build()`), each off by default:
  - `cost_curve`: stepped supply curves on a group of nodes, or on a base material's purchases (`("buy", good, region)`).
  - `demand_curve`: stepped demand curves on any good, valued in the objective.
  - `params["discount"]`: every year's terms are discounted.
  - `params["capacity_rule"] = "cumulative"`: capacity is starting capacity by year (so it can retire) plus builds still within `build_life`.
  - `pools`: capacity shared by nodes of one region, with unit coefficients.
  - `tariffs`: by (stage[, good], exporter, importer) and year.
  - Route shares by region.
  - Handles `served`, `curve_x` and `weight` are returned.
- `curves.py`: `ladder()`, `supply_blocks()` (with known operations below the anchor, rising from the dearest one
  above it) and `demand_blocks()`. These are the Texas model's stepped constant-elasticity curves, with 0.2% steps near a supply anchor.
- `battery.sets()` and `network()`, both off by default:
  - `chem_choice`: one good per end use, met by any chemistry; each chemistry retires into its own good.
  - `co_per_ni`: cobalt as a co-product of nickel mining.
- `horizon.py` rebuilt on curves (`KNOBS`):
  - Supply curves on every stage in every region and year. They are anchored at observed output, growing with the world's need, plus an entry share of 2%.
  - Known operations below each anchor, from operations' 2024 output and costs:
    - Australia's four lithium mines: Greenbushes 7.81 to Wodgina 23.04 USD per kg Li.
    - South American and Chinese lithium, Indonesian and Canadian nickel.
  - Demand curves after 2024 for every end use, anchored at IEA's projection and its 2024 price, which moves with the cell cost path. The minerals' other uses and the base materials (anchored at their whole markets) are curves too.
  - Cost curves over time (`COST_PATHS`, low, mid and high):
    - Cells: BatPaC to 2035, then NREL; mid -24% by 2030, -42% by 2040.
    - Cathode processing: no learning.
    - Refining and mining: flat; high case has mining +15% by 2040.
  - Calibration (`calibrate()`): curve offsets put 2023-2024 on the observed shares, refined until within 0.5% of each stage's output (graphite mining 2%). After 2024 the offsets are dropped (`wedge_carry`).
  - Discounted at 8%.
  - Capacity:
    - Nameplate cell capacity from 2025 (IEA 2024).
    - Mines and refining retire at 4% of 2024's capacity a year; builds serve 25 years.
    - Plants are shared: anode routes, cell chemistries, NMC precursor and cathode, hydromet.
  - Chemistry within 10 points of IEA's mix by region.
  - Cobalt mined as a co-product of nickel (0.019 kt per kt outside the DRC, 2024), with primary cobalt mines in the DRC only.
  - Recycling:
    - Shredding is open but costed.
    - Hydromet starts from IEA's 2023 capacity (China 1.78 Mt cell-equivalent) and is built at its capital cost, so only where it pays.
    - Capital cost, USD per kWh a year: US 26.9, allies 16.7, China 2.5.
  - `audit()` refuses to solve while a fixed amount or flat price has no reason in `ALLOW`.
  - `run(foresight=)` gives myopic runs.
  - Costs are reported as resource cost, tariffs paid and credits received.
- `policy.py`, applied in the observed years always and after them by scenario (`run(policy={})` or `None`).
  - US tariffs by good, exporter and year:
    - MFN.
    - Section 301 on China: 25% on chemicals, cathode, anode and nickel ore; cobalt ore from 2024-09; EV cells from 2024-09; other cells and natural graphite from 2026.
    - IEEPA, 2025-02 to 2026-02, ended by the Supreme Court.
    - Section 122, 2026-02 to 07.
    - The forced-labour Section 301 duty from 2026-07-24: China 12.5%, allies about 10% (cells 12.5%), others 10%; minerals and refined chemicals exempt.
    - Rates in force on 2026-11-24 are held after. Chinese cells into the US pay 40.9% from 2027.
  - The EU's on China stands for the allies'.
  - Not applied: Section 232 on vehicle batteries (`s232=True`; contested), the graphite AD/CVD (no orders: the ITC found no injury), China's export controls (licences).
  - 45X: cells 35 USD per kWh; cathode and anode 10% and refined minerals 10% of production cost, recycled feed included. Phase-out under PL 119-21: components 2030-32, minerals 2031-33. The foreign-entity thresholds are read (`feoc_thresholds()`) but not yet applied.
- Data (`data/battery_horizon/policy/`, `curves/`):
  - `tariffs.csv` (129 rows, R), `credits.csv` (407, C), `paths_elasticities.csv` (312, E), `operations_capacity.csv` (464, S).
  - Independent checks: policy 376 rows, 372 confirmed, 4 corrected in wording; curves 87 rows, 85 confirmed, 2 corrected (Pilgangoora 17.76 USD per kg Li, not 17.42; the EV elasticity's source).
  - The checks' notes changed the allies' hydromet capital cost (per t of capacity, not of throughput) and the allies' cells tariff (KORUS's zero MFN).
- What it shows (PRELIMINARY; STEPS, discounted to 2024, resource cost excluding transfers). Nothing unmet in any case.
  - Resource cost:

    | Case | M M$ |
    |---|---|
    | No policy after 2024 | 1.423 |
    | Current policy | 1.429 |
    | Onshoring | 1.467 (+3.1%) |
    | Policy and onshoring | 1.506 |
    | Myopic (5 years in view) | 1.451 |

    45X pays 39.5 B$ (discounted) under current policy. CPS: 1.329 with no policy, 1.371 onshoring.
  - Lithium mining: Australia's share rises to 48% in 2030. Greenbushes sits low on its curve; 0.11.0 had Australia out by 2027. Myopic runs move mining to the rest of the world (76% by 2040), whose short lead time suits short sight.
  - China: 92% of cells in 2040, 87% of refined lithium, all LFP cathode.
  - Current policy: the US's cell share rises to 11% in 2025, fading as 45X phases out.
  - Onshoring: the US and allies make 24% of cells, cathode, anode and refined lithium in 2040.
  - Hydromet rises to about 1,470 GWh-equivalent in 2040, all of it built in China. The US builds none, even with 45X.
- Still weak:
  - No elasticities found: EV and storage demand by battery price, refining, components and cells, graphite supply. The EV one is derived; the rest are ours.
  - No cost paths for refining, mining or components.
  - No nameplate capacity outside cells and recycling.
  - The foreign-entity rules are not applied.
  - The 2% entry anchor and the curves' share persistence are knobs to test.

## 0.11.0 (2026-11-24)

The battery network to 2040 (`horizon.py`), with lead times by stage and region. The lithium model is unchanged (12
cases, identical fingerprints, results and prices), and so is the battery network over 2023-2024 (same fingerprint,
142,530 M$).
- Engine (`build()`), each off by default:
  - `lead` may give a stage's years by region, `{stage: {region: years}}` (5 for a region not given).
  - A network with `lumpy` False builds capacity in any amount, priced by its cost's `var` per unit added, with no
    plants (`inv` stays 0) and no plant ceiling; the model stays an LP (or QP).
  - `params["observed_to"]` keeps capacity at the starting capacity through that year whatever the lead, so observed
    years stay observed while builds are still decided from the first year.
  - Handles `cap` and `newc` are returned.
- `battery.network(years=, capex=, lead=, crf=)`: years after 2024 take 2024's costs and capacity, and with `capex`
  capacity is built (continuous, from 2023 decisions) at capex x crf for each year a plant serves to the last year.
  `battery.capex_key()` names a process's capital cost. Without them, nothing changes.
- `horizon.py` (PRELIMINARY):
  - `load("STEPS" | "CPS")`: demand to 2040 from IEA's Global EV Outlook 2026 and Global Critical Minerals Outlook
    2025. EVs are world deployment by mode and regional shares, each region's 2025 chemistry moved as IEA's world mix
    moves, with sodium-ion left out. Storage is anchored in 2025, at IEA's 2030 additions, and IEA's installed power in
    2035 and 2040 at 3 hours, plus replacements. Electronics, other applications and the minerals' other uses are
    held at 2024. Manufacturing scrap falls to 6% in 2030.
  - `CAPEX`, by stage and region, from the cost tables and IEA:
    - IEA GCMO 2025's top producer and rest-of-world capital intensities for lithium, nickel and refining;
    - IEA's ACTM per-kWh costs for cathode, anode and cells;
    - single projects for graphite, manganese and cobalt.
    Annualised at 8% over 25 years.
  - `LEAD`, by stage and region (Jones: US and allied plants long, China short, the rest of the world shorter still
    for mines). Mines: China 5, ROW 2, DRC 3, US 10, allies 5. Cells: China 1, ROW 2, US 3, allies 4.
  - `run("cost" | "onshore")`: the observed years calibrated, and from 2025 the model's decision (Jones). "onshore"
    is a floor on the US's and allies' share of their own demand at every processing and manufacturing stage:
    40% from 2030 (the EU's 2030 benchmarks), rising to 60% in 2040 (ours). Mines have no floor.
  - The anode's 2024 capacity is split between its routes in later years as the observed solve uses them.
  - Solved by dual simplex (barrier stalls on the open capacities beside the retirement tails).
- `data/battery_horizon/`:
  - `demand.csv` (385 rows, D), `pipeline_capex.csv` (224, P: IEA's supply outlook, announced recycling capacity,
    capital costs) and `lead_times.csv` (91, T), one row per number with its source;
  - `verification.csv`: an independent check of 188 rows (184 confirmed, 4 corrected, the corrections applied in the
    rows: two chart reads, and IEA's manganese sulphate chart labelled kt where it means Mt).
- `scripts/battery_horizon.py` writes `results/battery_horizon/` (not committed).
- What it shows (PRELIMINARY; STEPS, then CPS in brackets). Nothing unmet in any case.
  - The four cases cost 3.15 M M$ for 2023-2040 (2.83), and onshoring adds 141 B$, 4.5% (129 B$, 4.6%).
  - Cost-based, China makes 97% of cells in 2040 and 87% of refined lithium. The rest of the world mines 93% of
    lithium, its new mines (11.4 USD per kg plus 5.2 annualised capital) undercutting Australia's existing ones
    (17.6). Without the calibration's costs after 2024, the US and allies' existing cell and pCAM plants run little,
    as the 2024 wedges said they would at sourced costs.
  - Onshoring, the floors bind: the US and allies make 24% of cells, cathode, anode and refined lithium in 2040. The
    US builds most of the midstream, being cheaper to run and quicker to build than the allies. The allies build
    most of the cells.
  - Against IEA's supply outlook (the comparison, not a constraint), nickel mining and refining are close: 4.0 Mt
    against IEA's 4.5 in 2030, refining about 35% China in both. Anode and natural graphite are not: IEA's outlook
    is announced projects, flat after 2030, while here anode follows demand and is made from synthetic graphite,
    whose feed is not modelled.
- Still weak:
  - The storage path (3 hours, and 2035-40 from installed power).
  - Capital costs from single projects (graphite, manganese, cobalt).
  - Cobalt mining is priced alike everywhere, so its new mines sit near refining, within reserves.
  - Recycling capacity is open.
  - Costs are held at 2024 (no learning).
  - Australia's mines against new ROW mines are within 1 USD per kg.
  - The policy cases (US tariffs, the 45X credit) need a sourcing pass.

## 0.10.0 (2026-11-23)

Lithium's battery-network costs re-sourced: the calibration's largest wedges (0.9.0) were lithium's, and China's mining
cost was a 2019 concentrate price. The lithium model is unchanged (12 cases, identical fingerprints, results and
prices).
- `data/battery_costs/`: 136 new source rows (U181-U316) from three searches: China's lithium mining (its miners'
  annual reports and investor-relations records), mining in the rest of the world and the US (SEC and NI 43-101
  technical reports, company results), and conversion (a Chinese converter's annual report, studies, NRGI). The 29
  rows the selection names were checked against their sources: all confirmed; the check's notes on basis (CIF or
  plant gate, what is excluded, the denominator) are in the rows and in `verification.csv`.
- Refining, USD per kg Li: China 15.6 (2023) and 16.4 (2024), spodumene to lithium salt excluding concentrate
  (Chengxin; CIFCO and NRGI agree); the rest of the world 16.7 (Albemarle's La Negra brine plant, Chile); the US 17.9
  (Piedmont Tennessee study); the allies 28.7 (Rock Tech Guben study). Each region's own, no longer China's by a ratio.
- Mining, USD per kg Li, as each region's mix of resources by output, an integrated cost split as the integrated cost
  less the region's conversion (so mining plus refining is what the operation costs): China 18.8 (2023) and 14.8
  (2024), from lepidolite (Yongxing), brine (Qinghai Salt Lake, Zangge) and spodumene (Rongjie's Jiajika mine) at
  Fastmarkets' 2023 split (was 32.3); the rest of the world 13.0 and 11.4, from Chilean brine (Albemarle Atacama's
  salar costs, 7.55), Argentine brine (Olaroz, Cauchari-Olaroz) and hard rock (Sigma; no Zimbabwe mine cost was
  found) at USGS output (was 14.8, one Brazilian mine); the US 16.9, from Thacker Pass and Silver Peak (was 4.8,
  Thacker Pass's mining area alone). The allies' Australian median is unchanged.
- What it shows (PRELIMINARY): the battery network costs 142,530 M$ (was 143,264), nothing unmet. Calibrated, lithium
  mining's wedges fall to 6.1 USD per kg in the rest of the world (was 16.9), 3.0 in China and under 0.05 in the
  allies (was 14.1). Refining's stay large (China 12.1, the rest of the world 11.4, the US 9.9): the allies' study
  cost, 28.7, is the marginal refiner's, and the allies refined 2.5% of lithium in 2024 at that cost or more (IGO's
  Kwinana reports cash costs of 108-183 while ramping up), so the wedge measures plants run at a loss, not a missing
  cost.
- `battery.TIE` 0.001 -> 0.01 USD per kg or kWh. With the new costs, splits that only `TIE` pins (pCAM between China
  and the allies) moved by up to 0.5% between the whole calibrated network and a zoomed one, the solver's price
  tolerance divided by a nearly flat slope; at 0.01 they match to 0.01% (the solver's floor; 0.05 does no better), and
  prices rise by about 0.05 USD per kg or kWh (0.1%). The calibrated zoom test asserts 0.1% node by node. Wedges are
  step 1's, so `TIE` does not change them.
- Still weak: China's costs are accounting cost of sales (with depreciation) where Australia's are cash costs;
  lepidolite's dearer conversion sits in China's mining share; Zimbabwe, the rest of the world's second producer, has no
  mine cost.

## 0.9.0 (2026-11-23)

The battery network calibrated to the observed regional shares (docs/networks-outline.md 3.1). Off by default: the
lithium model is unchanged (12 cases, identical fingerprints, results and prices), and so is the battery network
uncalibrated.
- `battery.calibrate()`: positive mathematical programming (Howitt 1995). Step 1 holds each region's output at each
  stage with an observed regional split (mining, primary refining, anode, pCAM and cathode by chemistry, cells) at
  its observed share of the model's output, recomputing the targets until the totals settle (two solves); each
  hold's dual, its wedge, is what the sourced costs leave unexplained. Step 2 replaces the holds with a cost rising
  with output, 0.5 * gamma * x^2, gamma = (wedge + `TIE`) / target, which reproduces step 1's plan without them.
  `TIE` (0.001 USD per kg or kWh) splits regions with equal costs (cobalt mines) by their observed shares. Prices are
  step 1's to within a few thousandths of a dollar, except in regions that only import a good, where the LP's price
  was not unique (up to 0.3 USD per kg higher).
- `run(calibrated=True)` and `zoom(..., calibrated=True)`; `network(..., quad=)` takes calibrate()'s costs.
- Engine: `build(..., quad_cost=[(nodes, year, gamma)])`, a cost of 0.5 * gamma * (the nodes' output)^2 per term.
  None by default. zoom() carries it: zoomed on lithium, or on nickel and cobalt, the calibrated battery network
  matches the whole one node by node to the solver's tolerance (2e-6), with no perturbation, since the rising costs
  make the plan unique.
- What it shows (PRELIMINARY): every share matches, each region and year (to 1e-4), with nothing unmet; cells in 2024
  are China 85%, the allies 9% and the US 6% (100% China uncalibrated). The largest wedges, USD per kg contained, 2024:
  lithium mining in the rest of the world 16.9 and in the allies 14.1 (China's mining cost is roughly a 2019
  concentrate price, 32.3, so these largely measure that number), lithium refining in China 13.4, nickel mining in the
  rest of the world 5.4, cobalt refining in China 4.7; cells in China 3.7 USD per kWh. A large wedge marks a cost
  worth re-sourcing or a policy the network leaves out.
- For 2023 and 2024 only: projecting needs a rule for gamma as capacity grows (the horizon work).

## 0.8.0 (2026-11-23)

Battery network costs, sourced (docs/networks-outline.md 3.1: "real costs"). The lithium model is unchanged (12 cases,
identical fingerprints, results and prices).
- `data/battery_costs/`: two compiled source tables (`sources_upstream.csv`, 181 rows: mining, refining and 2023-24
  prices; `sources_midstream.csv`, 141 rows: precursor, cathode, anode, cells, packs, repurposing, shredding and
  recycling), one row per published number with its URL, table or page, and conversion; and `selected.csv`, the 57
  numbers the network uses, each naming its source rows and its arithmetic. `verification.csv`: every source row the
  selection names was checked against its source (57 confirmed, 4 corrected: two rounding slips, and natural anode's
  spread, 2.6 USD/kg rather than 0.95, as IEA's flake price is per tonne of anode); the check's notes on bases
  (price vs cost, mixed stages, exchange rates) are in the rows.
- `battery.costs()`: each stage's own cost per unit made (purchased inputs counted where they are made), by region
  and year, in USD per kg contained or per kWh. Mines by region from each region's operations; refining, iron
  phosphate and anode costed in China, other regions by the Stanford GSB precursor ratio (labour and electricity);
  precursor, cathode and cell processing from the Stanford GSB model for China, the US and Korea (the allies), plus
  bought cell materials; recycling by IEA's and BNEF's US/China and Europe/China ratios; the rest of the world halfway
  between China and the US, the DRC at China's. Cobalt, a by-product, is priced (hydroxide payables x LME), not
  costed; anode costs are price spreads (natural anode then costs more than synthetic, as IEA's prices show). Capital costs are in the source tables but unused (capacity is fixed).
- `battery.base_prices()`: manganese and iron at USGS's prices per tonne contained; phosphorus derived from iron
  phosphate's price less its conversion and iron. The placeholders (`UNIT_COST`, `SYNTHETIC_COST`, `REPURPOSE_COST`,
  `SHRED_COST`, `RECYCLE_COST`, `BASE_PRICE`) and the US/China `cost_ratio` input are gone; `alpha_stage` is 1.
- What it shows (PRELIMINARY): with capacity at observed output x 1.2, the cheapest region fills its headroom, so
  China makes all cells in 2024; matching observed shares needs a calibration like the lithium model's
  (`network.calibrated()`), for the projection-horizon work.
- Engine: `net["trade_only"]`, processes kept only for their trade routes (no recipe, nothing made). A good is traded
  on its makers' arcs, so `cut()` keeps a cut good's removed makers this way; `zoom()`'s cap is now what each region
  made in the removed chain. Without it a co-product such as recycled cobalt could not leave the region it was
  recovered in, once the primary refinery was cut: the placeholder costs had hidden this. The battery zoom test now
  matches to 1e-12 on sourced costs (perturbed 1% where regions share a cost, as the DRC shares China's).
- Engine: under `no_transship` (calibration's rule of origin), what a region buys of a base good counts as its own
  supply, so a bought good can be exported. Without it the zoomed lithium model could not ship the lithium
  chemicals it buys, once their makers were kept as trade routes. The lithium model has no base goods, so its
  fingerprints, results and cell prices are identical to 0.7.0's.

## 0.7.0 (2026-11-22)

The base-materials layer (docs/networks-outline.md, section 5: Jones's decision). The lithium model is unchanged
(12 cases, identical fingerprints, results and prices).
- `net["base"]` and `build(base=)`: goods bought in each region at a price (a number, by year, or by region),
  with optional regional and world ceilings, and no mines, capacity or trade behind them. They may also have
  makers; what is bought adds to them. Valued at China's price, or at `value` if given (a good cut from a
  larger network keeps its value there, so trade costs downstream are unchanged). `results()` reports `bought`;
  the build handle carries `value`, the engine's valuation of any good.
- `critmin_net.base`: USGS MCS 2025 prices (USD per tonne contained: iron ore, manganese, copper, aluminium) and
  world output, frozen in `data/base_materials/usgs_mcs2025.csv`. Phosphate rock and steel have no contained price
  there yet.
- Battery network: manganese is bought (its mines, reserves and other uses are gone from the network), and
  battery-grade iron phosphate is made from bought iron and phosphorus by mass (37% and 21%). Base prices are
  placeholders in the network's placeholder unit, like its other costs. `network(base=)` and `run(base=)` change
  one; `run()` reports `bought`. Every other quantity is as in 0.6.0.
- `cut(net, goods)` and `zoom(goods, params, net=..., caps=True)`: a network cut at some goods, each bought at its
  marginal price in the whole network (LP duals with the integers fixed), valued as there, and capped at what each
  region got from the removed chain. Price and value alone keep the whole network's plan optimal at the same cost;
  the caps pin the quantities where plans tie. Tests: the lithium model (calibrated, cobalt add-on) cut at lithium
  chemicals reproduces every node's output and every build; the battery network zoomed on lithium reproduces every
  node (costs perturbed 1% to break the placeholder costs' ties); the toy, in CI. Battery: `CUT`, `zoom(focus)`,
  `run(focus=)`.

## 0.6.0 (2026-11-22)

Engine additions from the networks outline (docs/networks-outline.md), each off by default; the lithium model is
unchanged (12 cases, identical fingerprints, results and prices).
- `build(lead=)` and `net["lead"]`: build lead time by stage (5, Alavi's, wherever unset).
- Recipe and co-product coefficients may be `{year: number}`: intensities that change over time.
- `build(route_share=)` and `net["route_share"]`: a route's share of its good's output between bounds, per region
  or world-wide, optionally by year (technology or chemistry choice).
- `build(extra_demand=)`: demand on any good, region and year (numbers or linear expressions), and `price()`: the
  marginal cost of any good by year, from the balance duals after fixing the integers. `results()` with duals adds
  `dual` and `dual_total` for every good.
- `net["units"]`: a unit per good (the battery network has one).

## 0.5.0 (2026-11-22)

- Lifecycle in the engine, all optional and none in lithium: lifetimes (`net["life"]`, `history`, `build(life=)`,
  `retire_share()`), end-of-life goods, repurposing caps (`route_caps`), collection (`collect`), scrap from
  losses (`scrap`), co-products with free disposal (`coproducts`, `dispose`), and stages kept from trade
  (`no_trade`). `results`' handle adds `retire`.
- Reserves: `build(reserves=)`, extraction to date within reserves growing up to resources (`reserves_available`).
- Goods are valued at their cost made new: routes fed by waste count only where nothing else makes a good.
- The battery network covers every lithium-ion end use (EVs, storage, electronics, other) with retirement by age,
  repurposing (5%, low on purpose), and recycling of retired products and manufacturing scrap. Mines have their
  whole output, within growing reserves; the minerals' other uses are demand where they leave the chain. New
  frozen inputs in `data/battery_2023_2024/`: `battery_demand_by_use.csv`, `mineral_demand_by_use.csv`,
  `refined_production.csv`, `reserves.csv` (with resources and the 2015 edition's reserves), `lifecycle.csv`;
  `regions.csv` gains 11 names.
- No change to the lithium model (12 cases, fingerprints identical; results and prices identical).

## 0.4.0 (2026-11-21)

- The network is described as sets: `MINERALS` (lithium only for now), `GOODS` (with `MINERAL_OF`),
  `PROCESSES` and `RECIPE` (inputs per process, output per unit input), and `build()` makes every balance,
  trade arc and input variable from them. A process may now take several inputs. `IN_T` and `OUT_T` move to
  module level; the input variables are keyed (node, input good, year).
- `build(..., net=...)`: the network is an argument, its sets and optionally its own years, costs and demand
  (`network.LITHIUM`, the default, documents the format; `check_net()` checks a network's sets). Embedded
  values follow the recipes; levers, the stockpile and results read the network's stages and goods.
- `critmin_net.battery`: a multi-mineral test network (Li, Ni, Co, Mn, graphite; mining, refining, pCAM,
  anode, cathode, cells; LLNL's regions plus Special) for 2023-2024 on sourced quantities
  (`data/battery_2023_2024/`, new frozen inputs) and placeholder costs. Both years are supplied with nothing
  unmet and each mineral is taken in exactly demand x intensity. A test of the mechanism, PRELIMINARY.
- `build(..., losses=...)`: a loss per stage, process or node, optionally by year (output = (1 - loss) x
  recipe x input), over a network's own defaults (`net["losses"]`); `check_losses()` validates them. Off for
  lithium. The battery network's defaults, `battery.LOSSES`, are chosen from `data/battery_2023_2024/stage_losses.csv`
  (new frozen input: published losses by stage with sources); with them both years are still supplied. The
  synthetic graphite placeholder cost rises from 3.0 to 4.0 so natural flake, after its spheronisation loss,
  is still used first.
- The battery network's LFP cathode takes battery-grade iron phosphate, a pCAM good with capacity and cost and no
  mined input.
- No change to the lithium model: across Alavi's parameters, the calibration and every hook (12 cases), `build()`
  makes the same Gurobi model as 0.3.0 (same fingerprint, variables, constraints and nonzeros). The baseline
  numbers are unchanged.

## 0.3.0 (2026-11-21)

- The stockpile hook (`build(stockpile=...)`, options and defaults in `STOCKPILE`): stock carried between
  years by stage, good and region, at a holding cost, with no drawdown in the last year and an end at least
  at the start. Off by default, and off it adds no variables or constraints: the baseline numbers are
  unchanged. The holding cost (10% of value a year) is a placeholder with no source yet.
- Results gain `stock` and `hold_cost`. The pack balance's local `sp` is renamed `spk`; no behaviour change.

## 0.2.0 (2026-11-20)

- The frozen inputs move from `data/raw/` into the package (`src/critmin_net/data/`), so `pip install
  git+...` ships them; a project using the model no longer keeps a copy. Byte-identical; same checksums.
- `network.data_dir()`: `$CRITMIN_NET_DATA` names another inputs folder (used or refused, never replaced
  by the shipped copy); otherwise the shipped copy. The baseline numbers are unchanged.

## 0.1.0 (2026-11-20)

- Moved here from critmin-energy-surrogatecoupling (`src/surrogatecoupling/sara_net.py` at `5c3616a`)
  as the lab's network model. Only the module's opening lines and its data path changed; the
  calibrated model's objective and US cell prices are identical to that repo's.
- Inputs frozen from there: Alavi's network data (mineralnet-optsc @ `18e67de`), her notebook's
  reference solution, and the published-source calibration.
