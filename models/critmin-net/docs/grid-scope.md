# Grid equipment networks: the transformer chain first (scope, revised 2026-12-09)

Grid equipment for the US, with Texas as a subset, built as several chains on the one engine, the transformer
chain first. This is the networks outline's section 3.3 (electrical steel and transformers), widened to the rest of
the grid's equipment.
critmin-net is built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium prototype by Sara Alavi.

## The questions

1. Can Texas get the transformers it needs, both to replace its ageing fleet (tool #6) and to build (the 100 GW
   buildout, load growth, ERCOT's transmission plans, whose 765 kV lines need shunt reactors)? By when, at what
   price, and from where?
2. Where is the bottleneck: grain-oriented electrical steel (GOES), core making, winding wire, bushings and tap
   changers, or transformer assembly? How long do builds take at each?
3. What changes it: tariffs on GOES, cores and transformers; a domestic GOES expansion; amorphous cores for
   distribution transformers; aluminium against copper windings; DOE's efficiency rule.

Later chains ask the same questions of breakers and switchgear, and of lines.

## Chains, and how they talk to each other

| Chain | Products | When |
|---|---|---|
| 1. Transformers | distribution, pad-mount at plants, substation power, generator step-up, shunt reactors | now |
| 2. Substation switching and reactive power | HV circuit breakers, gas-insulated and MV switchgear, reclosers, regulators, capacitor banks, SVCs and STATCOMs | after 1 |
| 3. Lines | conductor (ACSR, ACSS, composite core), MV and HV cable, towers and poles, insulators | after 2 |
| Power electronics (separate) | semiconductors, inverters, relays and control | later, its own network |
| HVDC (separate) | converter valves, converter transformers, HVDC cable | later, its own network |

**Each chain takes the others' demand for its products as fixed demand (Jones, 2026-12-09).** Converter
transformers that the HVDC chain needs are fixed demand in the transformer chain; the power transformers inside a
STATCOM are fixed demand there too; copper magnet wire bought by the transformer chain is fixed demand wherever
copper rod is modelled. The chains are then solved in turn, each taking the others' latest quantities (and prices,
where a chain buys from another), until those stop changing. No chain is solved jointly with another. This is how
paper 2 already couples the energy model to the battery network.

## Chain 1: transformers

Same regions as the other networks (US, ALLY, CHN, ROW), plus Mexico if the data show cores and transformers made
there serve the US. **The chain is national first, with Texas as a subset of US demand (Jones, 2026-12-09).** Texas
probably cannot move prices on its own: equipment moves freely between Texas and the rest of the US, so a Texas node
would carry the US price anyway, and Texas would only show up through what it adds to US demand. So US demand is
built from parts, one of which is Texas (tool #6's replacements, the buildout, ERCOT's plans), and results are
reported for Texas as that part. Whether Texas moves the US price is then a test, not an assumption: solve with and
without Texas's growth and compare prices. It may matter for 765 kV autotransformers and shunt reactors, where
ERCOT's plan could be a large share of US demand for a few years. A separate Texas node is added only if something
separates it from the US market (Texas-only plants or rules, or limits on moving very large units).

The same levels apply to every network: global (the world regions), national (US), state (Texas). The battery
network already has the first two, and paper 2 adds ERCOT's demand to the US cell balance, where ERCOT is a price
taker (about 1% of world cell demand).

| Stage | Goods | Notes |
|---|---|---|
| Base materials | steel slab, copper cathode, aluminium, mineral oil, pressboard | the base-materials layer (`net["base"]`): bought at a price curve, not mined here |
| Electrical steel | GOES (conventional and high-permeability), amorphous ribbon | few producers in the world; the likely bottleneck |
| Core | stacked cores (power, reactors), wound cores (distribution) | imported laminations and cores are a known tariff route |
| Winding wire | copper and aluminium magnet wire; continuously transposed conductor for large units | |
| Components | bushings, on-load tap changers | few makers; data collected now, stages added once the base chain works |
| Transformer | distribution (pole and pad-mount), pad-mount at wind, solar and storage plants, substation power, generator step-up | in MVA, matching tool #6's four classes; amorphous against GOES as bounded route shares |
| Shunt reactor | oil-immersed shunt reactors for EHV lines | in MVAr; same steel, wire and plants as power transformers |

### Demand

- **Texas replacement (part of US demand):** tool #6's transformer retirements by class and year, replaced like
  for like.
- **Texas growth (part of US demand):** the 100 GW buildout once it is layered on tool #6 (PR #23); ERCOT's
  transmission plans (the Permian Basin plan, 765 kV), which set the shunt reactors and substation transformers;
  load growth.
- **The rest of the US and the world:** published outlooks by equipment where they exist (IEA, NREL, DOE);
  otherwise grid investment scaled by intensity. The world matters because US buyers, Texas among them, compete
  with every other buyer for the same plants.
- **Other chains:** fixed demand, as above (none until those chains exist).

Demand sits on curves, not fixed quantities, as in the other networks.

### Sources (one frozen folder, `grid_2023_2024/`, as for REE)

- US DOE: the 2022 grid supply-chain deep dive (large power transformers, electrical steel), the 2024 distribution
  transformer rule and its technical support document.
- NREL: distribution transformer demand and supply studies (2024).
- IEA: grid and equipment supply reports (2023 to 2025).
- USITC and Census trade data: GOES, laminations and cores, transformers by size, reactors, bushings, tap changers.
- USGS: copper, aluminium, iron and steel.
- Company filings: GOES and amorphous makers (Cleveland-Cliffs, Nippon Steel, JFE, POSCO, Baowu, thyssenkrupp,
  NLMK, Metglas and others), transformer makers (Hitachi Energy, Siemens Energy, GE Vernova, Hyundai, HD Hyosung,
  WEG, Prolec GE, Eaton and others), bushing and tap changer makers (Maschinenfabrik Reinhausen and others).
  Announced expansions become projects, as REE's did.
- Paid market studies (Wood Mackenzie, others) only as quoted in free documents, marked SECONDARY.

### Order of work

1. Collect and freeze the inputs, with an independent check of a sample.
2. Backcast 2023-2024 with no calibration; check against observed trade, prices and lead times.
3. Forward to 2050 on named projects, with build lead times by stage and region.
4. Scenarios: tariffs, domestic GOES, amorphous cores, a faster Texas buildout.

### Backcast 2023-2024: first run (2026-12-09)

`critmin_net.grid` (`scripts/grid_backcast.py`): the chain on five regions (US, MEX, ALLY, CHN, ROW), inputs from
`data/grid_backcast/anchors.csv` (sourced rows by id; stand-ins named there and in `GAPS.md`), capacity as given,
rules of origin on, no calibration. It solves with all demand met. Against the checks no input used:

| Check | Model | Observed |
|---|---|---|
| China's GOES output, 2023 | 1,780 kt (its capacity input) | 2,960 kt (G44, SECONDARY) |
| US GOES imports, 2023 / 2024 | 55 / 0 kt | 32 / 35 kt |
| Mexico's GOES imports, 2023 | 2 kt | 134 kt, 74 kt from China |
| US imports of HS 8504.23 (over 10 MVA), 2024, by origin | ROW 88%, ALLY 7%, MEX 6% | ALLY 33%, MEX 24%, ROW 9%, CHN 3% |
| US imports of HS 8504.21 (distribution), 2024, by origin | ROW 100% | ALLY 47%, MEX 31%, ROW 10%, CHN 3% |
| US import share, substation and step-up, 2024 | 73% | about 80% (large power transformers) |
| US import share, distribution, 2024 | 63% | 25-30% |
| US demand unmet | none | lead times of 2 years (distribution) to 3 (large power) |

What the misses say, each traced to a stand-in rather than tuned away:

- **China sells everywhere but the US.** Section 301 keeps Chinese transformers out of the US, as observed (2-3% of
  imports), but no tariff into any other region was collected, so China, cheapest, supplies Mexico, the allies and the
  rest of the world, and the allies make little.
- **The rest of the world, not Mexico and the allies, serves the US.** Its assembly cost is China's (stand-in) and
  Mexico's and the allies' the US's (stand-in), so the rest of the world is the cheapest region the US does not tax.
  Mexico's real advantage (wages, USMCA, plants built for the US market) is not in the inputs. With Mexico assembling
  little, its GOES imports vanish.
- **The US distribution import share is twice what is observed** because US distribution capacity (from 2019 unit
  sales) is below 2023-2024 demand; ERMCO alone made 494,000 units a year (T342).
- **No shortage appears**, while lead times doubled to tripled: capacity outside the US is its own demand x 1.15, so
  the world has room. Lead times will need capacity that is sourced, and builds that take time (step 3).
- **US GOES output is nil**, because the US GOES price input is DOE's spot price and the allies' is a customs unit
  value: different bases, the US's higher.

The next inputs to source, in order of what they move: assembly cost and capacity in Mexico and the allies; tariffs
and local-content rules outside the US (the EU, India's quality-control orders, Mexico's own); China's GOES capacity;
US distribution capacity in 2023-2024. Each is a stand-in now, not a fit.

### Backcast 2023-2024: second run, on the second collection (2026-12-09)

The second collection (1,591 rows, `grid_2023_2024/`) replaces the stand-ins it gives values for (`GAPS.md` lists
which), and trade costs become route-specific (network.build()'s new `freight`). Still uncalibrated; all demand met.

| Check | First run | Second run | Observed |
|---|---|---|---|
| US imports of HS 8504.23, 2024, by origin | ROW 88%, ALLY 7%, MEX 6% | ROW 85%, MEX 11%, ALLY 3% | ALLY 33%, MEX 24%, ROW 9%, CHN 3% |
| US imports of HS 8504.21, 2024, by origin | ROW 100% | ROW 63%, ALLY 33%, MEX 4% | ALLY 47%, MEX 31%, ROW 10%, CHN 3% |
| US import share, substation and step-up, 2024 | 73% | 74% | about 80% |
| US import share, distribution, 2024 | 63% | 100% | 25-30% |
| Mexico's GOES imports, 2023 | 2 kt | 17 kt | 134 kt |
| China's GOES output, 2023 | 1,780 kt (capacity) | 1,887 kt | 2,637 kt (S1) |

The sourced costs put China's non-material cost per MVA at 0.23-0.27 of the US's, the rest of the world's at 0.53,
the allies' at 1.00, and Mexico's at 0.56-0.59 (its pay is 23% of the US's). Section 301 still keeps China out of the
US, as observed. What the run says:

- **The miss is now capacity, not cost.** China fills its headroom (its own demand x 1.15, a stand-in) and supplies
  the allies, Mexico and the rest of the world; the allies' plants then sell to the US, and the rest of the world,
  with India's 400 GVA and little demand of its own, has the most room. US plants, the dearest, stand idle in
  distribution. In 2023-2024 lead times of two to four years say the world had no such room; plants ran full (Astor
  99% in 2025, W305 and W341; HD Hyundai 96% of man-hours, A26-A27; TARIL 72% in FY2024-25, W36). Utilisation is in the second collection; plant capacity for most
  large makers is not.
- **One cost per region makes every answer all or nothing.** The cheapest region with room takes a class whole; the
  observed spread across suppliers needs supply curves from plants (and utilities' vendor lists: AEP's approved
  factories for 230-765 kV units are all in the allies and the US, T512-T515).
- **Mexico gains** (11% of 8504.23 against 24% observed) from its pay and nearness, held back by capacity: only
  Virginia Transformer's Chihuahua plants give MVA.

Next, in order: capacity from plants with their utilisation in place of the 1.15 rule, where the rows give it (China's
leading makers, India's, Turkey's, Korea's); demand outside the US and China (China's demand is its output, exports
included); then supply curves (structure).

### Backcast 2023-2024: third run, capacity and demand from the third collection (2026-12-10)

The third collection (`national_output.csv`, `makers.csv`, `plant_facts.csv`, `installed_fleet_*.csv`; 2,775
rows, 359 checked) replaces the two stand-ins the second run's misses traced to (`GAPS.md`). Capacity outside the
US is output over makers' utilisation, or published plant capacity. Demand outside the US is what grids install:
fleets' stock change plus retirements, or published gross additions; the median fleet per GW where no fleet is
published; step-ups from generation added. Still uncalibrated; all demand met.

| GVA, 2023 | US | MEX | ALLY | CHN | ROW | World |
|---|---|---|---|---|---|---|
| Demand, second run | 585 | 25 | 230 | 2,075 | 238 | 3,153 |
| Demand, third run | 585 | 17 | 407 | 1,702 | 695 | 3,405 |
| Capacity, third run | 238 | 148 | 731 | 2,353 | 1,080 | 4,550 |

World demand, 3,405 GVA in 2023 and 3,791 in 2024, sits above IEA's additions plus replacements (2.4 TVA a year over
2012-21, 3.5 over 2022-30; 3,153 and 3,268 on a line between) and below capacity at each region's utilisation
(about 3,900 GVA). China's demand from
its grid, 1,702 GVA, is 373 GVA under its output (2,075, T485), which would be its net exports: a check, not an input.

| Check | Second run | Third run | Observed |
|---|---|---|---|
| US imports of HS 8504.23, 2024, by origin | ROW 85%, MEX 11%, ALLY 3% | ROW 72%, MEX 28% | ALLY 33%, MEX 24%, ROW 9%, CHN 3% |
| US imports of HS 8504.22, 2024, by origin | | ROW 82%, MEX 18% | MEX 45%, ALLY 29%, ROW 10%, CHN 5% |
| US imports of HS 8504.21, 2024, by origin | ROW 63%, ALLY 33%, MEX 4% | ROW 100% | ALLY 47%, MEX 31%, ROW 10%, CHN 3% |
| US import share, substation and step-up, 2024 | 74% | 77% | about 80% |
| US import share, distribution, 2024 | 100% | 100% | 25-30% |
| Mexico's GOES imports, 2023 | 17 kt | 47 kt | 134 kt |

What the run says:

- **Data no longer explain the misses.** Every region now has room to spare at its sourced utilisation (world
  capacity 4,550 GVA, demand 3,405), as the makers' utilisation says (0.76-0.95). Mexico's share of large US imports
  is right (28% against 24%) and the US import share for large units is close (77% against 80%).
- **One cost per region still makes every answer all or nothing.** The rest of the world, at 0.53 of the US's
  non-material cost and with spare room, takes all US distribution imports and US plants stand idle in distribution;
  the allies, at the US's cost, sell nothing. The observed spread needs cost to rise with output within a region
  (supply curves from the plants and makers rows) or qualification rules (AEP's approved factories for 230-765 kV
  units are all in the allies and the US, T512-T515).
- **The rest of the world's capacity is partly a rule:** beyond India, Russia, Brazil and Turkey it makes its own
  demand at the median utilisation, which gives it spare room in proportion to its demand.

Next: supply curves by region from the plant and maker rows (cost rising with utilisation), then the check again.

### Supply curves (2026-12-11)

`grid.solve(curves=True)` makes each region's assembly a stepped supply curve. The steps are:

- **One step per maker** whose revenue per kVA is in the rows, cheapest first. Each is sized by the maker's MVA and
  costed as the region's cost is.
  - The rest of the world has five: TARIL, Indo Tech, Atlanta, Astor and Voltamp. Distribution in 2023 runs from
    8,400 to 20,700 USD/MVA.
  - China has two: China XD and TBEA, from 4,300 to 7,500.
  - The US, Mexico and the allies have one step each, because the rows give one cost source.
- **An emergency step** above capacity:
  - its size is the US Census's emergency capacity over full capacity (QPC, NAICS 335): 19% in 2023 and 11% in 2024,
    applied to every region as a stand-in;
  - its cost is the dearest step plus half of labour's cost (labour is 36% of manufacturing cost, T214).

These are cross-sectional facts from makers' accounts; no 2023-24 share or trade enters.

The checks, with curves against one cost per region:

| Check | Year | Observed | One cost | Curves |
|---|---|---|---|---|
| HS 850421 (distribution) imports, share from MEX | 2024 | 0.31 | 0 | 0.21 |
| HS 850421, share from ROW | 2024 | 0.10 | 1.00 | 0.79 |
| HS 850422 (pad-mount) imports, share from CHN | 2023 | 0.05 | 0 | 0.35 |
| HS 850423 (substation and GSU) imports, share from MEX | 2024 | 0.24 | 0.28 | 0.23 |
| Any HS heading, share from ALLY | 2023-24 | 0.21-0.47 | 0 | 0 |
| US import share, substation and GSU | 2024 | 0.80 | 0.77 | 1.00 |
| US import share, distribution | 2024 | 0.275 | 1.00 | 1.00 |

**Findings:**

- Curves do what curves can: the cheapest maker fills first, then the next, so imports split among Mexico, China
  and the rest of the world rather than going to one region whole.
- They don't close the gap that matters. US and allied plants make almost nothing in either run, because every
  foreign step, with freight and tariffs, is below the US's and the allies' one cost. The US's substation cost is
  6,700 USD/MVA, against 5,400 for the dearest rest-of-world step. The emergency step adds room abroad, so the US
  loses even the substation units it made with one cost.
- Observed, the allies supply 21-47% of US imports at a cost equal to the US's, and US plants make about 70% of US
  distribution units. Buyers choose by something other than cost. Two candidates:
  - **Standards and qualification:** the DOE's efficiency rules and US (ANSI/IEEE) designs against IEC, and
    utilities' approved-supplier lists (T512-T515).
  - **Lead times**, as a queue with a cost of waiting.
- Two costs are suspect:
  - the allies' cost, which applies Japan's large-unit value to every class (fixed below);
  - the rest of the world's maker steps, which carry each maker's size mix: smaller units cost more per kVA.

**Next:** decide the qualification rule (which capacity can serve the US, from what source), then rerun with curves on.

### The allies' cost by class (2026-12-11)

The allies' assembly cost now comes from Japan's ex-works production value per kVA in the matching size band (METI,
A147-A152), each against the US value of the same class at the same year's prices:

- distribution and pad-mount units: Japan's distribution band ($34.9 per kVA in 2023);
- substation units: its 10-100 MVA and 100 MVA-and-over bands, at the US substation value's weights;
- step-up units and reactors: the 100 MVA-and-over band, as before.

Until now every class took the large band's ratio, 1.00 of the US.

| Allied assembly cost, USD/MVA | 2023 before | 2023 now |
|---|---|---|
| Distribution | 26,023 | 10,832 |
| Pad-mount | 12,635 | 5,259 |
| Substation | 6,735 | 5,067 |
| Step-up | about 3,330 | about 3,250 |

**Results** (one cost per region unless stated):

- The allies make 203 GVA in 2023 and 302 in 2024, up from almost nothing. Observed output is about 690 GVA.
- Their share of US large-unit imports (HS 850423) is 26% in 2024, against 32.5% observed.
- Their share of US distribution imports is 100%, against 36-47% observed. Distribution is still won whole, now by
  the allies instead of the rest of the world. Pad-mount splits between the allies (62-69%) and the rest of the world.
- Mexico's GOES now comes from China in 2023 (47 kt, against 74 observed), where before it came from nowhere.
- US plants still make nothing, in either run.

**Caveats:** this rests on Japan alone. Japan's distribution units are smaller than US ones, so they carry more cost
per kVA, and the yen was weak in 2023-24.

### Qualification: who may sell to US buyers (2026-12-11)

Until now any plant could serve any buyer, and world capacity exceeds demand, so no queue could form and US plants
lost on cost. US buyers in fact take units built to US standards (IEEE C57 at 60 Hz under DOE's efficiency rule;
most of the world builds to IEC at 50 Hz), and utilities buy large units from approved factories only.

With `grid.network(qualify=True)` (off by default):
- each class has a US-standard good (`<class>_us`), and all US demand is for it;
- in each region, the qualified share of a class's capacity makes US-standard or IEC units in one pool, and the rest
  makes IEC units only;
- US-standard units pay their class's tariffs and freight;
- unmet demand is allowed in 2024 too (`params["short_last"]`, a new engine option, off by default), since nothing is
  built in a backcast.

The qualified shares (the anchors' `qualify` rows) come from DOE's major makers and their plants, utilities'
approved-supplier lists and the cooperatives' (RUS) lists in `qualification.csv` (ids Q). No trade is used.

| Qualified share | Distribution, pad-mount | Substation, step-up, reactor |
|---|---|---|
| US | 1 | 1 |
| Mexico | 1 (DOE's majors' Mexican plants) | 1 (Prolec GE, Siemens Energy on the lists) |
| Allies | 0.08 (Korea's Sanil and Jeryong) | 1 (stand-in: an upper bound) |
| China | 0 (stand-in) | 0 (no factory on any list) |
| Rest of the world | 0 (stand-in) | 0.08-0.10 (Brazil's capacity) |

**Results**, each against the default run:

| Check | Default | Qualified | Qualified, with curves | Observed |
|---|---|---|---|---|
| US import share, distribution, 2024 | 1.00 | 0.32 | 0.35 | 0.275 |
| US distribution imports (HS 850421), 2023, $M | 1,895 | 1,092 | 1,304 | 1,080 |
| Allied share of those imports, 2024 | 1.00 | 0.40 | 0.40 | 0.47 |
| Allied share of pad-mount imports (850422), 2024 | 0.69 | 0.30 | 0.30 | 0.29 |
| Mexico's share of large-unit imports (850423), 2024 | 0.21 | 0.22 | 0.24 | 0.24 |
| Allied share of large-unit imports, 2024 | 0.26 | 0.66 | 0.62 | 0.33 |
| US import share, substation and step-up, 2024 | 1.00 | 0.97 | 0.97 | 0.80 |
| US demand unmet, 2024, GVA | 0 | 9.4 | 2.2 | not measured |

- US plants make about two-thirds of US distribution units, as observed, where before they made none.
- US pad-mount plants run full. About 9 GVA of US pad-mount demand goes unmet each year, 12% of it, which is in the
  range of the shortages reported for distribution units (6-10%, Wood Mackenzie). With supply curves the emergency
  step covers most of it.
- US plants make step-up units (16.6 GVA, all of their capacity) but no substation units: the allies are cheaper, and
  every allied plant counts as qualified. Their share of large-unit imports is twice the observed.

**Caveats:**
- China's and the rest of the world's distribution shares are 0 for want of DOE's certification database, which
  refused automated access; observed, they supply 13-14% of US distribution imports.
- Canada's plants are qualified, but Canada's capacity is not in the allies' (not measured), so US-serving
  distribution capacity is understated.
- The allies' large-unit share of 1 is an upper bound: the lists give factories, not capacity.
- Qualification applies to US buyers only. Other regions' buyers also favour their own makers (Korea's KEPCO, the
  EU), which would leave less allied capacity for the US.
- The lists for FirstEnergy and Dominion are 2026 revisions; no 2023-24 copies were found.

The orders collection (`orders.csv`, ids B: makers' order books and US buyers' queues, 2020-2025) is frozen for the
order queue, which is next; nothing reads it yet.

### The order queue, the allies' share and buyers' rules (2026-12-11)

A fifth collection, checked and frozen the same day (`SOURCES.md`): DOE's certification database (brands only),
Canada's plants, lead times by origin, and buyers' rules outside the US. 93 of its rows were checked: 88 confirmed,
5 corrected (`verification_6.csv`).

**The order queue** (`grid.solve(queue=True)`, off by default; the engine's `params["backlog"]`):
- orders not delivered in a year are owed the next year, and each year of waiting costs the shortage penalty;
- the queue at the start of 2023 is 2022's demand times the lengthening of lead times from 2019 to 2022 (distribution
  2.5 to 12 months, large units 12 to 24): 59 GVA of distribution units and 373 GVA of substation and step-up units;
  pad-mount and reactors are stand-ins;
- the 2023-2024 lead times stay checks: the queue's wait, by Little's law, is 2019's lead time plus 12 x the queue at
  the year's end over what was delivered.

**The allies' large-unit qualified share**: 0.62 (2023) and 0.60 (2024), from 1. Korea's four makers, Taiwan's
Fortune, Siemens Energy's Weiz and Linz and SGB Regensburg (on US lists with published output) and Canada's plants,
over the allies' large capacity. Listed plants without published output are left out: a lower bound.

**Canada** joins the allies' large-unit capacity: about 9.5-9.8 GVA from Varennes (45 units a year), Northern
Transformer and Delta Star North, at the demand rules' mean sizes; a lower bound. No Canadian distribution plant
publishes output in MVA, so its distribution capacity is still left out. The default run does not move ($64,497M):
the allies' large capacity had room to spare.

**Buyers' rules outside the US** (`grid.solve(home=True)`, off by default; the engine's `import_cap`): the allies'
imports of distribution, substation units and reactors from China and the rest of the world together are capped at
the share of their demand held by utilities with no rule against them.
- EU and UK utilities may reject tenders over 50% from countries outside the procurement agreement and the EU's trade
  deals (China, India, Turkey among them) and must prefer agreement goods within 3%; TenneT's framework went to four
  European and US makers. KEPCO buys from makers with a Korean factory. Japan, Canada and Australia have no rule.
- Open share: Japan's, Canada's and Australia's part of the unpublished demand, by generation: 0.31 of distribution
  and 0.35 of substation demand. A stand-in: it takes covered buyers to use the discretion the rules give.
- Step-up and pad-mount units are generators' purchases, mostly outside these rules: not capped. Nor is the rest of
  the world's demand: India's bar on bordering countries' bidders binds its central utilities, whose share is unknown.

**Results** (2024 unless marked; the queue runs include qualification):

| Check | Default | Qualified | + queue | + queue, home | + queue, home, curves | Observed |
|---|---|---|---|---|---|---|
| US import share, distribution | 1.00 | 0.32 | 0.29 | 0.29 | 0.29 | 0.275 |
| US import share, substation and step-up | 1.00 | 0.84 | 0.76 | 0.76 | 0.81 | 0.80 |
| Allied share of large-unit imports (850423) | 0.26 | 0.61 | 0.62 | 0.62 | 0.60 | 0.56 |
| Mexico's share of large-unit imports | 0.21 | 0.25 | 0.24 | 0.24 | 0.25 | 0.24 |
| Rest of the world's share of large-unit imports | 0.53 | 0.14 | 0.14 | 0.14 | 0.15 | 0.17 |
| US order to delivery, distribution, months | | | 8.9 | 8.9 | 5.3 | 24 |
| US order to delivery, pad-mount, months | | | 16.7 | 16.7 | 12.0 | 24 (distribution's) |
| US order to delivery, substation and step-up, months | | | 14.2 | 14.2 | 12.0 | 36 |
| US orders owed at the year's end, GVA | 0 | 13 | 253 | 253 | 97 | not measured |
| Allies' substation imports from China and the rest, GVA | 167 | 167 | 167 | 58 | 58 | |

- With the queue, the US import shares are against what was delivered (new orders plus the backlog), so they include
  the backlog's imports; the import share for distribution is now within the observed 25-30%.
- The queue holds, but the wait is a third to a half of the quoted lead times. The starting queue counts only the
  lengthening of lead times to 2022, and US plants run full with nothing built in a backcast, so the queue does not
  grow as observed; quoted lead times also include engineering and test slots the model does not have.
- **The observed shares by origin were wrong until now.** The checks summed only the partners the first collection
  listed (four for the allies' large units: Korea, Austria, the Netherlands, Canada), so the allies' observed share of
  US large-unit imports read 0.33; with every partner (`us_imports_by_partner.csv`, ids V) it is 0.56 in 2024 and 0.59
  in 2023, and the rest of the world's 0.17. The model's 0.60-0.62 is close. Every earlier table in this document that
  gives an observed allied or rest-of-world share by origin has the same fault.
- The caps work as designed: the allies' utilities buy 109 GVA of substation units at home instead of from China. But
  the US results do not move. The home demand is met from the allied capacity that is not on US lists (40% of it,
  which can make IEC units only), so the listed plants stay free for US buyers. Observed, the listed plants (Korea's
  four makers, Siemens Energy) also serve KEPCO and EU utilities, and were booked to 2027 (L23).
- Distribution by origin, 2024, observed with every partner: Mexico 0.31, the allies 0.49 (Korea 0.31, Canada 0.08,
  Taiwan 0.08), China 0.03, the rest 0.17 (Brazil 0.10, Colombia 0.05); the model gives Mexico 0.60, the allies 0.40,
  the rest 0. The allies' qualified distribution share (Korea's Sanil and Jeryong) leaves out Canada and Taiwan, and the
  rest of the world's (0) leaves out Brazil's and Colombia's plants.
- With the queue, US plants run full in every class, substation units included (without it they made none): qualified
  capacity is scarce, so the US substation cost no longer decides whether US plants produce, only the US price.

### Taiwan, Colombia, Canada's distribution plants and the listed plants' home buyers (2026-12-11)

A sixth collection, checked and frozen the same day (`SOURCES.md`): distribution plants in Taiwan, Canada, Brazil and
Colombia (`plants_distribution.csv`, ids J) and the US-listed allied makers' sales and backlog by destination
(`makers_destinations.csv`, ids O). 58 of its rows were checked: 57 confirmed, 1 corrected (a wording fix, applied in the row; `verification_7.csv`).

**Why the buyers' rules changed nothing.** Two reasons. The allies are one region, so the model met Korea's and
Taiwan's home demand from Japan's and the EU's plants that are not on US lists (they can make IEC units only), which
left the listed plants free for US buyers. And the observed shares it was compared against counted four partners
(previous section); with every partner the model was already close for large units.

**Changes** (all inputs; nothing fitted to a year):
- **Taiwan joins the allies' demand.** Its makers (Fortune) were already in the allies' capacity and its exports in
  their trade checks, but its demand sat in the rest of the world's: about 15 GVA a year moves. The default run moves
  by $6M, to $64,503M.
- **Listed plants serve home buyers first** where utilities buy at home under a rule (KEPCO, Taipower, EU utilities):
  each country's demand is met by its own plants in proportion to their capacity, so its listed plants make the
  listed share of it, and that much qualified capacity is not open to US buyers: 37-44 GVA of substation units, 26-30
  of step-up units, 1.5 of distribution. The allies' large-unit qualified share falls from 0.60-0.62 to 0.47-0.52.
- **Canada's distribution plants** join the allies' capacity, all qualified: Cam Tran (a million units over 1982-2023)
  and Pioneer Granby (1,200 three-phase units a year), about 2 GVA. A lower bound: Carte, PTI, CES and Siemens Energy
  Trois-Rivieres publish no output.
- **Colombia's plants** are named in the rest of the world's capacity (DANE's manufacturing survey: distribution
  transformers USD 221-353M, power transformers USD 133-170M a year), out of the unmeasured remainder, so the total does
  not change. All of them count as qualified: Colombian plants are on the RUS pad-mount list and in US municipal bids,
  and Siemens Energy Tenjo builds to ANSI/IEEE and DOE's efficiency levels. The rest of the world's qualified
  distribution share goes from 0 to 0.02-0.03; its large-unit share from 0.08-0.10 to 0.10-0.12.

**Tried and not used:**
- **The makers' own order books** as the hold: each Korean maker's 2022 sales outside North America, for the years
  its end-2022 backlog covers (HD Hyundai Electric 0.79 of sales and 1.68 years; Hyosung Changwon 0.95 and 1.92). It
  cut the allies' share of US large-unit imports to 0.42 and raised US orders owed to 504 GVA. Its inputs do not fit
  together: the sales splits are whole-company (HD Hyundai Electric consolidated, LS Electric's parent includes
  automation), and Korea's capacities (CBSA, P182-P185) carry no year. The data are frozen for a later, per-product
  version.
- **Brazil as qualified for distribution** (an upper bound, as for large units): it gave the rest of the world 0.51 of
  US distribution imports (0.17 observed). No Brazilian distribution plant is on a list or in a bid read, so Brazil is
  not counted.

**Results** (2024; the queue runs include qualification):

| Check | Default | Qualified | + queue | + queue, home | + queue, home, curves | Observed |
|---|---|---|---|---|---|---|
| US import share, distribution | 1.00 | 0.41 | 0.34 | 0.34 | 0.34 | 0.275 |
| US import share, substation and step-up | 1.00 | 0.78 | 0.74 | 0.74 | 0.74 | 0.80 |
| Distribution imports (850421): Mexico | 0 | 0.47 | 0.47 | 0.47 | 0.47 | 0.31 |
| the allies | 1.00 | 0.30 | 0.30 | 0.30 | 0.30 | 0.49 |
| the rest of the world | 0 | 0.24 | 0.24 | 0.24 | 0.24 | 0.17 |
| China | 0 | 0 | 0 | 0 | 0 | 0.03 |
| Large-unit imports (850423): Mexico | 0.21 | 0.28 | 0.26 | 0.26 | 0.26 | 0.24 |
| the allies | 0.28 | 0.53 | 0.55 | 0.55 | 0.55 | 0.56 |
| the rest of the world | 0.51 | 0.19 | 0.19 | 0.19 | 0.19 | 0.17 |
| China | 0 | 0 | 0 | 0 | 0 | 0.03 |
| US order to delivery, distribution / pad-mount / large, months | | | 6.9 / 14.8 / 15.8 | same | 3.5 / 10.3 / 12.7 | 24 / 24 / 36 |
| US orders owed at the year's end, GVA | 0 | 12 | 302 | 302 | 114 | not measured |
| Objective, $M | 64,503 | 67,710 | 91,374 | 91,900 | 82,708 | |

- Large units now match by origin within 0.02-0.03.
- Distribution does not yet. Colombia alone (12 GVA of capacity) takes 0.24 against the rest of the world's 0.17
  observed (Colombia 0.05, Brazil 0.10), and the allies get 0.30 against 0.49. The missing allied plants are Taiwan's:
  Fortune's capacity is not split by class (it is all in the large units) and Allis gives units only. Taiwan shipped
  0.08 of US distribution imports and Canada 0.08, against Canada's 2 GVA here.
- US distribution plants make less than observed (import share 0.34 against 0.275), because Colombia's capacity is
  all counted as qualified (an upper bound: 69% of its 2024 distribution sales were exported, J66).

**Refined the same day: Taiwan's distribution plants and Colombia's exporters.**
- **Fortune split by class.** Its 2023 plan of 15,200 units (J22) against the 12.8 GVA it sold (A257, A259), at the
  US mean distribution size (42.86 kVA) and the 10-100 MVA mean for power units, puts 5% of its kVA in distribution:
  1.2 GVA, qualified (its US pole and pad-mount units meet DOE's efficiency and IEEE C57.12, J30-J32).
- **Taiwan's other makers** (Shihlin, Tatung, Chung-Hsin, Allis: no kVA published) from Fortune's share of Taiwan's
  output value: distribution 22% (2023) and 30% (2024), power 45% and 60% (J7, J9, J12, A261). Taiwan's capacity is
  3.9 GVA of distribution units and 22 GVA of large units; only Fortune's part is qualified. The default run moves to
  $64,494M.
- **Colombia's qualified part** is now the share of each class its plants exported in 2022 (DANE: 41% of distribution
  and 71% of power-transformer sales; J60, J70), the year before the backcast, instead of all its capacity: the
  exporters are the plants building to foreign buyers' standards.

| Share of US imports, 2024 (queue and buyers' rules) | Before | Refined | Observed |
|---|---|---|---|
| Distribution: Mexico / allies / rest of the world | 0.47 / 0.30 / 0.24 | 0.54 / 0.35 / 0.11 | 0.31 / 0.49 / 0.17 |
| Large units: Mexico / allies / rest of the world | 0.26 / 0.55 / 0.19 | 0.26 / 0.56 / 0.18 | 0.24 / 0.56 / 0.17 |
| US import share, distribution / large | 0.34 / 0.74 | 0.31 / 0.74 | 0.275 / 0.80 |
| US orders owed at the year's end, GVA | 302 | 313 | not measured |

- Large units match by origin within 0.02.
- Distribution's remaining miss is Mexico against the allies, and it is cost, not capacity: Korea's qualified makers
  have room, but Mexico's units reach US buyers cheaper in the model, while observed Korea supplies 0.31 of US
  distribution imports. Mexico's capacity is all counted as qualified (an upper bound), and nothing in the model
  prices what buyers value beyond cost and wait (supplier relationships, US-standard product ranges by maker).

## Decisions

- Grid equipment as separate chains on one engine, coupled by fixed demand and iterated; transformers first;
  power electronics and HVDC as their own networks (Jones, 2026-12-09).
- Shunt reactors in the transformer chain; bushings and tap changers as its component stages (Jones, 2026-12-09).
- National chain first, Texas as a subset of US demand; levels global, national, state for every network (Jones,
  2026-12-09).
- Proposed 2026-12-08, not objected to: copper, aluminium and steel from the base-materials layer; horizon to
  2050 (the other networks run to 2040; published outlooks thin out after 2040).
