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

## Decisions

- Grid equipment as separate chains on one engine, coupled by fixed demand and iterated; transformers first;
  power electronics and HVDC as their own networks (Jones, 2026-12-09).
- Shunt reactors in the transformer chain; bushings and tap changers as its component stages (Jones, 2026-12-09).
- National chain first, Texas as a subset of US demand; levels global, national, state for every network (Jones,
  2026-12-09).
- Proposed 2026-12-08, not objected to: copper, aluminium and steel from the base-materials layer; horizon to
  2050 (the other networks run to 2040; published outlooks thin out after 2040).
