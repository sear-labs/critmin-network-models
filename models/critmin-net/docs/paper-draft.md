---
title: "Policy places the factories, unknowns place the mines: a sourced, backcast-checked network model of the lithium-ion battery supply chain to 2040"
subtitle: "Rough draft, 4 December 2026. Every number is PRELIMINARY."
author: "Erick C. Jones Jr. (University of Texas at Arlington). Other authors to be decided."
---

<!-- Master copy: critmin-network-models, models/critmin-net/docs/paper-draft.md. Built from critmin-net 0.17.0
(DOI 10.5281/zenodo.24568643); the scenario numbers are the 192-run set of 2026-11-25, which 0.16.0 and 0.17.0
left unchanged. Outline: the "critmin-net paper outline" doc of 2026-12-01. Marks: [cite: ...] is a citation to
add; ⚑ is a claim or number to check before submission. -->

**About this draft.** This is a first full pass. Every section is written, but it is rough. Most of the
model description and results are taken from the model's own documentation (`docs/battery-horizon.md`) and put in
paper order. The equations in section 3 are written from the code and still need checking against it. The
literature in section 2 is a list of what to cover, not a finished review. Figures 1, 2, 4, 5 and 7 exist; Figures
3 and 6 are described but not drawn yet. Numbers come from the 192-run scenario set (25 November 2026) and the 2025
backcast. They will be re-run on one pinned release before submission.

# Abstract

China makes most of the world's lithium-ion cells and refines most of its battery minerals. The United States and
its allies are spending heavily to change that, with tax credits, tariffs and local-content rules. Supply-chain
models used to judge these policies often run on fixed projections or numbers whose sources are not given, and are
rarely checked against a year they were not fitted to. We present critmin-net, an open network model of the
lithium-ion battery supply chain from mines to end uses and back through recycling. It covers five minerals
(lithium, nickel, cobalt, manganese, graphite) and five regions (China, the United States, US allies, the rest of
the world, and the Democratic Republic of the Congo) from 2023 to 2040. Every market is a calibrated supply, demand
or cost curve rather than a fixed path, every input carries its source, and capacity arrives after each region's
own lead time. Calibrated to 2023-2024, the model's 2025 matches 55 observed regional shares to 2.9 percentage
points on average. A 192-run full factorial over demand, policy, new-mine costs, foresight, the persistence of
2024's patterns and cost paths shows a split. Where cells, anode and refined lithium are made is decided almost
entirely by policy (policy explains 98% of the variance in China's 2040 share of cells, which falls from 92% to 75%
only with onshoring floors). Where lithium is mined is decided by three things nobody publishes: what new mines
really cost, how long today's production patterns last, and how far ahead investors plan. Its 2040 range is 7-69%
for the allies and 3-64% for China, and most of that spread comes from those axes acting together.

# 1. Introduction

**The problem.** Lithium-ion batteries are the largest new use of several minerals, and the chain that makes them
is concentrated. China refines most of the world's lithium, cobalt and graphite and makes most of its cathode,
anode and cells [cite: IEA Global Critical Minerals Outlook 2025]. In 2025 China made 82% of the world's cells and
refined 74% of its lithium (the observed shares the backcast in section 5 uses). The United States has answered with the advanced manufacturing
production credit (45X) and its foreign-entity rules, Section 301 tariffs on Chinese goods, and a forced-labour
duty. Its allies have local-content targets such as the EU's Critical Raw Materials Act [cite: CRMA; NZIA]. China,
for its part, announced export controls on graphite and battery technology in 2025 [cite: MOFCOM 2025
announcements]. The DRC, which mines most of the world's cobalt, set an export quota in 2025 [cite].

**What a model has to do to judge these policies.** It must know where each stage of the chain can be built, at
what cost and how fast; how demand answers to price; and what each policy does to costs and trade. It must also be
checked: a model that reproduces the years it was fitted to has shown only that it can be fitted.

**The gap.** Supply-chain models of battery minerals tend to fall into three groups [cite: review]. Material-flow
and demand models project how much of each mineral is needed, but not where it is made [cite: Xu et al. 2020;
IEA]. Cost models give the cost of a stage in a place [cite: Argonne BatPaC; EverBatt; GREET] but no network.
Network optimisation models do place production and trade [cite: Jones 2024, Energies; others], but usually run
on fixed demand paths and flat prices, with inputs drawn from a few studies whose numbers are not traced, and they
are seldom tested out of sample. ⚑ Check this characterisation against the literature in section 2 before it
stays.

**What this paper contributes.**

1. **An open, sourced model.** critmin-net (release 0.17.0, DOI 10.5281/zenodo.24568643) describes the battery
   supply chain as data on a general network engine. About 4,400 data rows in 27 files carry their sources, with
   an independent verification file for each folder. Values that are our own assumptions are marked as such in
   the code. Every market is a calibrated curve, and the model refuses to solve while any fixed amount or flat
   price is left without a written reason.
2. **An out-of-sample check.** Calibrated to 2023-2024, the model's 2025 matches 55 observed regional shares
   (11 stages and minerals in 5 regions) to 2.9 percentage points on average, 12.6 at most.
3. **A formal scenario analysis.** A 192-run full factorial over six axes, with each headline result's variance
   attributed to the axes and their interactions.

**The finding.** Policy alone decides where the world's battery cells, anode and refined lithium are made. Where
lithium is mined turns on three things nobody publishes.

The rest of the paper is laid out as follows. Section 2 places the model among others. Section 3 describes the
engine, the battery network, its curves and calibration, policy and foresight. Section 4 covers the data. Section 5
checks the model against 2025. Section 6 sets out the scenario design and section 7 the results. Section 8 lists
the limits, and section 9 concludes.

# 2. Related models

*To write: the main literature task. What each strand does and where critmin-net differs.*

- **Outlooks.** IEA's Global Critical Minerals Outlook and Global EV Outlook project demand and announced
  capacity by region [cite]. They are the model's demand anchor; they do not optimise where capacity goes.
- **Cost models.** Argonne's BatPaC (cells), EverBatt (recycling) and GREET (materials and energy by stage), and
  NREL's battery cost work [cite]. critmin-net takes its stage costs from these and from company reports and
  feasibility studies.
- **The regional map.** LLNL's report on critical-material supply chains (LLNL-TR-859392) supplies the region
  taxonomy. The calibration and everything else here are ours.
- **Network optimisation of mineral supply chains.** Jones (2024, *Energies*) [cite]; multi-stage lithium and
  cobalt network models [cite]; global trade and equilibrium models of critical minerals [cite]. Most run on fixed
  demand and prices and are not backcast.
- **Spatial price equilibrium.** A cost-minimising planner with demand curves maximises the sum of consumer and
  producer surplus, so its solution is a competitive spatial equilibrium (Samuelson 1952; Takayama and Judge
  1971) [cite]. ⚑ That holds only where tariffs and credits are counted as transfers, not costs. Section 3.6 says
  how the model treats them.
- **Calibrating optimisation models to observed outcomes.** Positive mathematical programming (Howitt 1995)
  [cite] sets a cost on each activity so the model reproduces an observed year. critmin-net's offsets are of that
  kind, with a fade over time.
- **Scenario design and attribution.** Full factorials and variance-based attribution (Saltelli et al.) [cite].

**Where critmin-net differs, in one line each:** curves instead of fixed paths; every number sourced, and our own
numbers flagged; a 2025 backcast; lead times by stage and region; current law as of November 2026; recycling and
second life in the same network; and an engine that takes other networks as data.

# 3. The model

## 3.1 The engine: a supply-chain network passed as data

critmin-net separates the engine from the network. A network is a data structure:

- the minerals;
- the goods, each named by the stage that makes it (for example refined lithium, `('refine', 'Li')`);
- the processes, each making one good from its inputs;
- a recipe for each process (output per unit of each input);
- the years, costs and demand.

From that, one function builds every balance, trade arc, capacity and cost as a linear (or mixed-integer)
program in gurobipy. New minerals and stages are new entries in the data, not new constraints. The engine also
supports:

- losses by stage, process or node;
- lifetimes, retirement and recycling;
- co-products;
- reserves;
- stockpiles;
- base materials bought at a price;
- rules of origin;
- capacity by vintage;
- zooming in on part of a network at the whole network's prices.

## 3.2 Formulation

*Written from `network.py` and `horizon.py`; ⚑ check every term against the code.* Sets: regions $r \in R$,
years $y \in Y = \{2023, \dots, 2040\}$, processes $n$ (each in one region, $r(n)$), goods $g$, and trade arcs
$(g, i, j)$ between regions. Decision variables, all non-negative:

- $x_{n,y}$, output of process $n$;
- $u_{n,g,y}$, its use of input $g$;
- $f_{g,i,j,y}$, trade;
- $K_{n,y}$, capacity, and $B_{n,y}$, capacity added;
- $q^{s}_{k,y}$, output in block $k$ of a supply curve;
- $d_{k,g,r,y}$, demand served in block $k$ of a demand curve;
- $b_{g,r,y}$, base materials bought;
- $s_{g,r,y}$, stock held.

**Balance** of each good in each region and year:

$$\sum_{n:\,out(n)=g,\,r(n)=r} x_{n,y} + \sum_i f_{g,i,r,y} + b_{g,r,y} + s_{g,r,y-1}
= \sum_{n:\,r(n)=r} u_{n,g,y} + \sum_j f_{g,r,j,y} + \sum_k d_{k,g,r,y} + s_{g,r,y}.$$

**Recipes and losses:** $x_{n,y} = (1 - \ell_{n,y})\,a_{n,g,y}\,u_{n,g,y}$ for each input $g$ of $n$. Here
$a_{n,g,y}$ is output per unit of input and $\ell_{n,y}$ the loss share.

**Capacity and lead times:** $x_{n,y} \le K_{n,y}$ and $K_{n,y} \le \rho\,K_{n,y-1} + B_{n,y-L_{s(n),r(n)}}$. Here
$L_{s,r}$ is the lead time of stage $s$ in region $r$ (Table 2), and $\rho$ is what survives retirement (existing
mines and refineries retire at 4% a year; new plants serve 25 years).

**Supply curves:** a node's output is split into blocks, $\sum_k q^{s}_{k,y} = \sum_{n \in \text{node}} x_{n,y}$,
with $q^{s}_{k,y} \le \bar q_k$. Each block costs an adder $c_k$ on top of the node's own unit cost, and the adders
rise block by block, so the program stays linear.

**Demand curves:** $\sum_k d_{k,g,r,y}$ is the demand served, with $d_{k,g,r,y} \le \bar d_k$. Each block is
valued at $v_k$, falling block by block.

**Objective:** minimise discounted cost less the value of demand served,

$$\min \sum_y w_y \Big[ \sum_n (p_{n,y} x_{n,y} + k_{n,y} B_{n,y})
+ \sum_{(g,i,j)} (\kappa + \tau_{g,i,j,y})\,V_{g,y} f_{g,i,j,y}
+ \sum_k c_k q^{s}_{k,y} + \sum_{g,r} \pi_{g,r,y} b_{g,r,y} + \sum_{g,r} h_{g}\,s_{g,r,y}
- \sum_k v_k d_{k,g,r,y} \Big],$$

where:

- $w_y = 1.08^{-(y-2024)}$ discounts each year;
- $p$ is the unit operating cost;
- $k$ is the annualised capital cost (8% over 25 years);
- $\kappa$ is the trade cost as a share of the good's value $V_{g,y}$ (its embedded cost made new);
- $\tau$ is the tariff;
- $\pi$ is the base-material price;
- $h$ is the holding cost.

Credits (45X) enter as negative unit costs on eligible US output.

**Policy constraints** (section 3.6):

- rules of origin: a region exports only what it made;
- onshoring floors: a lower bound on the US and allies' own share at each stage, soft at a penalty;
- the foreign-entity rule: a cap on US plants' inputs from China while a credit is paid;
- export controls: no flow on the controlled arcs;
- the DRC's cobalt quota: a cap on its exports.

With capacity built in any amount, the horizon is a linear program of ⚑ [size] variables. Each case solves in
about three seconds.

## 3.3 The battery network

**Stages:**

- mining;
- refining to battery grade;
- precursor (pCAM for NMC, iron phosphate for LFP);
- anode material (natural and synthetic graphite);
- cathode (NMC and LFP);
- cells.

**End uses and retirement:**

- four end uses: electric vehicles, stationary storage, portable electronics, other;
- packs retire by a lifetime distribution (Xu et al. 2020: most EV packs last 15-20 years) [cite].

**Recycling and second life:**

- Retired packs get a second life as storage, or are shredded into black mass.
- Hydromet+ recovers the metals as refined chemicals and returns them to refining.
- Pyromet+ smelts NMC black mass to an alloy, losing the lithium and manganese (Argonne EverBatt costs).
- Retired packs and black mass can be held in yards from year to year, at a holding cost.

**Base materials and co-products:** manganese ore, iron and phosphorus are bought rather than mined. Cobalt is a
co-product of nickel and of the DRC's copper-cobalt mines.

**Regions:**

- China, the United States, US allies (EU, UK, Japan, Korea, Canada, Australia and others), the rest of the
  world, and the DRC.
- Goods trade on every arc except end uses and retired products.
- The DRC builds no midstream plants by default. It has none, and none is announced. Without that limit, as the
  one region with no US tariff, it became the US's cathode supplier.

Figure 1 shows the network.

![Figure 1. The battery network: stages, flows and the recycling loop, one node per region per box.](figures/battery_network.png)

## 3.4 Curves and calibration

**Every market is a calibrated curve, never a fixed amount or a flat price.** Table 1 lists the three kinds.

| Curve | On what | Anchored at |
|---|---|---|
| Supply (cost) | every stage, region and year | observed output, growing with the world's need, plus a 2% entry share |
| Demand | end uses; the minerals' other uses; base materials | IEA's projection and its 2024 price; 2024 levels |
| Cost over time | operating and capital costs by stage | 2024's sourced costs, on low, mid and high paths |

*Table 1. The model's curves.*

**How a curve is built.** A curve is anchored at a point $(Q_0, P)$ and follows
$Q(p) = Q_0 (p/P)^{\varepsilon}$, cut into blocks at fixed price ratios. The blocks are 0.2% apart near the
anchor, so a calibrated region lands within a fraction of a percent of its observed output.

- **Observed years.** Known operations sit below the anchor at their own costs. Australia's four lithium mines,
  for example, run from Greenbushes (7.8 USD per kg Li) to Wodgina (23.0).
- **Later years.** The curve is a merit order: existing operations at their own size and cost; new capacity up to
  the anchor at the region's sourced cost; then steps rising beyond the anchor. Figure 2 shows examples.

![Figure 2. A supply curve and a demand curve.](figures/curves_examples.png)

**Calibration.** In 2023-2024 the model sets an offset on each curve so the network makes the observed regional
shares. This is positive mathematical programming [cite: Howitt 1995]. An offset is a cost that the sourced data
leave unexplained: policy, contracts, logistics, or plants run at a loss in a price slump. Australian lithium's
2024 offset is +20 USD per kg, since at its operations' costs it would have mined far more than it did. After 2024
the offsets fade to nothing by 2030, so from then on where things are made is the model's decision. Section 5
shows that the fade fits 2025 better than dropping the offsets at once or keeping them.

**Mines.**

- Mines can expand beside existing operations where an expansion's cost is sourced (brownfield, with its own
  capital cost and lead time), or open new mines at greenfield studies' costs. Royalties are part of every mining
  cost.
- Chile's Atacama operations are held at their CORFO quotas.
- An Australian expansion costs more per unit than a new Australian mine (48 against 28 USD per kg a year of
  capacity), but takes two years instead of five.

## 3.5 Building and lead times

Capacity serves after a lead time from the decision, by stage and region (Table 2). US and allied plants take
longer than China's.

| Stage | China | Rest of world | DRC | US | Allies |
|---|---|---|---|---|---|
| Mines | 5 | 2 | 3 | 10 | 5 |
| Refining (and hydromet) | 2 | 2 | 2 | 5 | 6 |
| Precursor, cathode | 1 | 2 | 2 | 4 | 4 |
| Anode | 2 | 2 | 2 | 3 | 3 |
| Cells | 1 | 2 | 2 | 3 | 4 |

*Table 2. Lead times, years from decision to output. ⚑ Sources by cell to go in the supplement.*

- Existing cell capacity from 2025 is IEA's 2024 nameplate (China 2.8 TWh).
- One plant serves both anode routes, any cell chemistry, both NMC grades, and any black mass.
- Chemistry is chosen within 10 points of IEA's mix in each region.

## 3.6 Policy

The years 2023 and 2024 always carry the policy then in force. After them a run keeps current law or drops it.
Current law is as of 24 November 2026:

- **US tariffs by good, exporter and year:**
  - MFN rates.
  - Section 301 on China, 25% across the chain.
  - The forced-labour Section 301 duty from 24 July 2026: China 12.5%, others about 10%, minerals and refined
    chemicals exempt.
  - IEEPA and Section 122 tariffs as history only, since IEEPA ended with the Supreme Court's ruling of
    20 February 2026.
  - 40.9% on Chinese cells from 2027.
- **45X:** cells 35 USD per kWh; active materials and refined minerals 10% of production cost, recycled feed
  included. Under PL 119-21, components phase out over 2030-32 and minerals over 2031-33. Its foreign-entity rule
  caps US plants' inputs from China in each year a credit is paid.
- **The DRC's cobalt export quota:** 96.6 kt a year from 2026.
- **Two scenario policies:** China's export controls (no graphite, anode, cathode, precursor or cells from China
  to the US from 2027), and onshoring floors (the US and allies make 40% of their own demand at every processing
  and manufacturing stage from 2030, rising to 60% in 2040). The floors are soft, at 100 USD per kg or kWh short,
  which is above their shadow prices with perfect foresight.
- **Rules of origin** every year: a region exports only what it made, so nothing passes through a low-tariff
  region.

**Costs and transfers.** Tariffs are costs to the importing region in the objective, and credits are negative
costs. Results report resource cost, which excludes both as transfers. ⚑ For the equilibrium reading (section 2),
check whether a planner that counts tariffs as costs reproduces the tariff-distorted equilibrium.

## 3.7 Foresight

- **Perfect foresight:** the model plans 2023-2040 at once.
- **Myopic (five years):** it plans in rolling windows that see five years ahead. A new plant's capital is still
  charged to 2040, so a plant built in a window's last year is not undercharged. That fixed an early artefact,
  where the US built half the world's cells for 45X's last full year.

# 4. Data

**Every number is sourced.** The inputs are part of the package, one row per number with its source. A
`SOURCES.md` lists the files, and each folder's `verification.csv` is an independent check of the rows the model
uses. A test checks every input byte against a frozen manifest. The data are released under CC BY 4.0 with the
code (MIT).

| Folder | What | Main sources |
|---|---|---|
| `battery_2023_2024/` | the observed years: output by stage and region, losses, lifetimes | USGS Mineral Commodity Summaries, IEA, company reports; 62 published loss values |
| `battery_costs/` | operating and capital costs by stage and region | company reports, feasibility studies, the Stanford GSB cost model, IEA, Argonne |
| `battery_horizon/` | demand to 2040, lead times | IEA STEPS and CPS |
| `battery_horizon/curves/` | cost paths, elasticities, operations' output and costs | Argonne BatPaC, NREL, BNEF; ours where marked |
| `battery_horizon/mining/` | expansions, greenfield costs, royalties, quotas, pyrometallurgy (165 rows) | feasibility studies, state and national royalty law, CORFO, EverBatt |
| `battery_horizon/policy/` | tariffs and credits | the statutes and official texts as of 24 November 2026 |

*Table 3. The data. ⚑ To compile: sources by stage for every value the model uses (the outline's Table 2).*

**Our own assumptions** are marked "ours" in the code (about twenty values). They include:

- the demand elasticities of EV and storage batteries;
- supply elasticities for refining, components, cells and graphite;
- the second-life anchor and slope;
- expansion room (half a region's 2024 capacity);
- the 60% onshoring floor for 2040;
- the high cost path's 15% rise in mining costs.

⚑ To compile: a table of every such value, its setting and what moves if it changes.

# 5. Does it reproduce 2025?

**The test.** The model is calibrated on 2023-2024. Its 2025 is then compared with what was observed, using 258
checked rows with one source per stage: USGS for mining, IEA for cells, refining, cathode and anode. Demand in
2025 is an input, so the test is where things were made. It compares 55 regional shares: 11 stages and minerals
in 5 regions.

| 2025 | Mean miss (points) | Largest miss |
|---|---|---|
| Offsets fading to 2030 (the model) | 2.9 | 12.6 (China's share of NMC cathode: 54% against 67%) |
| Offsets dropped at once | 4.3 | 18.9 (cobalt refining) |
| Offsets kept | 3.4 | |

*Table 4. The 2025 backcast: regional shares, modelled against observed. ⚑ Fill the last cell.*

**By stage** (mean miss over five regions, points; fading offsets):

- graphite mining 1.0;
- refined lithium 1.2;
- lithium mining 2.0;
- refined cobalt 2.4;
- cobalt mining 2.6;
- LFP cathode 2.9;
- refined nickel 2.9;
- anode 3.1;
- cells 4.5;
- nickel mining 4.6;
- NMC cathode 12.6.

**Closest:**

- refined lithium (China 75% against 74%);
- graphite mining;
- LFP cathode;
- China's cells (80% against 82%).

**Furthest:**

- nickel mining (allies 24% against 15%);
- cobalt from nickel mines (rest of world 15% against 22%);
- the US's cells (12% against 6%). The model reads 45X as building more US cells in 2025 than were built.

Dropping the offsets at once cut the allies' cells to 2%, against 12% observed. With the fade they are 7%.

*Figure 3 (to draw): the 2025 backcast, modelled against observed regional share, one point per stage and region, from `battery_backcast.py`.*

**What it shows.** The fade is the best of the three rules, and the model places 2025's production within about
3 points on average without being told where it went. The largest misses sit where a policy or a
company decision moved one stage in one year (NMC cathode, US cells). An annual-cost model would not see those.

# 6. Scenario design

**The six axes.** The sensitivity runs (one knob at a time) and the backcast pointed to the axes that matter.
`battery_scenarios.py` runs every combination: $2 \times 4 \times 2 \times 2 \times 2 \times 3 = 192$ runs
(Table 5).

| Axis | Levels | Source |
|---|---|---|
| Demand | IEA STEPS; IEA CPS | IEA outlooks |
| Policy | none; current law; current law + onshoring floors; current law + China's export controls from 2027 | the statutes; floors at 40% by 2030 from the EU's CRMA and NZIA, 60% by 2040 ours; China's 2025 controls |
| New-mine costs | the greenfield studies' costs; each region's own existing cost | published mine studies |
| Foresight | perfect; five years ahead | modelling choice |
| Persistence of 2024's patterns | offsets fade by 2030; kept | modelling choice (calibration offsets) |
| Cost path | low; mid; high | cells: Argonne BatPaC, NREL, BNEF; cathode, anode: Argonne; refining and mining flat (no projection found), the high path's 15% mining rise ours |

*Table 5. The scenario axes.*

**Why a full factorial.** With six axes and 192 runs, every interaction can be estimated. The set solves in about
20 minutes on one machine, six runs at a time (about two hours of solver time). Every run solves with no unmet
demand.

**Attribution.** For each headline result, the share of its total variance explained by each axis's main effect
is computed. In a balanced full factorial these shares are orthogonal; what they leave is interactions between
axes [cite: Saltelli et al.].

**Cost.** Cost is the discounted 2023-2040 resource cost (excluding tariffs and credits), relative to the no-policy
run with the same demand.

# 7. Results

## 7.1 The central case

With IEA's stated-policies demand and perfect foresight:

| Cells made, 2040 | China | US | Allies | Rest of world + DRC |
|---|---|---|---|---|
| no policy | 92% | 3% | 4% | 1% |
| current law | 92% | 3% | 4% | 1% |
| current law + China's controls | 92% | 3% | 4% | 1% |
| no policy + onshoring floors | 76% | 11% | 13% | 1% |
| current law + onshoring floors | 76% | 11% | 12% | 1% |

*Table 6. Where the world's cells are made in 2040 (STEPS demand, perfect foresight, offsets fading, mid costs).*

![Figure 4. Where cells are made, by case.](figures/cells_by_case.png)

- **45X moves cells early, then fades.** With current law, the US makes 12% of the world's cells in 2025, 6% in
  2030 and 5% in 2033, as the credit phases out.
- **Policy changes who supplies the US, not where cells are made.** With tariffs, the US buys cathode, anode and
  cells from its allies and the rest of the world instead of China. China's export controls stop its remaining
  sales to the US. The foreign-entity rule adds little beyond the tariffs: it cuts China's anode to the US by up to
  a quarter in 2030-2032, while the credit is paid.
- **Onshoring floors bind.** The US and allies make 24% of cells, cathode, anode and refined lithium in 2040.
- **China keeps refining.** Refined lithium is 87% Chinese in 2040 without floors and 71% with them.
- **Recycling grows.** Hydromet+ feed reaches about 1,380 GWh-equivalent in 2040, against 250 in 2025. Yards
  buffer rather than hoard, holding about 170 GWh of retired packs in 2040. Pyromet+ is never chosen, since
  hydromet+ also recovers the lithium and manganese it loses.

**The cost of policy.** Onshoring adds about 44 B USD (2.8%) to the discounted 2023-2040 resource cost, or 67 B USD
with current law as well. Current law alone adds 14 B USD and pays 40 B USD in credits. China's export controls add
under 1 B USD more (Figure 7).

![Figure 7. Resource cost by case.](figures/cost_by_case.png)

## 7.2 What drives each result

Table 7 and Figure 6 attribute each result's spread over the 192 runs to the axes.

| Result, 2040 | Range | Policy | Mines | Foresight | Persist. | Costs | Demand | Inter. |
|----------------------|---------|-------|------|---------|--------|------|-------|------|
| China's share of cells | 73-95% | **98** | 0 | 0 | 0 | 1 | 1 | 1 |
| US and allies' share of cells | 4-25% | **96** | 0 | 0 | 2 | 0 | 1 | 1 |
| China's share of anode | 74-99% | **100** | 0 | 0 | 0 | 0 | 0 | 0 |
| China's share of refined lithium | 63-87% | **70** | 0 | 8 | 2 | 0 | 0 | 20 |
| China's share of refined cobalt | 61-81% | **60** | 0 | 18 | 3 | 0 | 1 | 19 |
| China's share of refined nickel | 12-18% | 17 | 0 | 1 | **56** | 0 | 1 | 25 |
| Allies' share of lithium mining | 7-69% | 0 | 18 | 4 | 11 | 0 | 0 | **67** |
| China's share of lithium mining | 3-64% | 0 | 0 | **33** | **34** | 0 | 0 | 33 |
| Rest of world + DRC's share of lithium mining | 19-88% | 0 | 7 | **50** | 13 | 0 | 0 | 30 |
| Recycling (GWh-equivalent) | 920-1,580 | 0 | 0 | 1 | 9 | **29** | 24 | 37 |
| Cost against no policy | -18% to +31% | 5 | 0 | 0 | **48** | **45** | 0 | 2 |

*Table 7. Share of each result's variance explained by each axis (percent), 192 runs: policy, new-mine costs,
foresight, persistence of 2024's patterns, cost path, demand. Main effects; "Inter." is what they leave. From `scripts/battery_scenarios_summary.py` (`variance_shares.csv`).*

*Figure 6 (to draw): the shares in Table 7 as stacked bars, one bar per result.*

**Policy decides the factories.** For cells and anode, policy explains 96-100% of the spread. Nothing else in the
set moves them. Demand, cost paths, foresight and the unexplained costs of 2024 change totals, not shares. Refined
lithium and cobalt are mostly policy too, with foresight second.

**Mining turns on unknowns, and on how they combine.** No single axis explains where lithium is mined:

- **The allies' share** depends on new-mine costs only for a planner who looks far ahead. With the studies' costs
  and perfect foresight, the allies (Australia) mine 39% of the world's lithium in 2040 on average. With a
  five-year view the share is 19%, and with each region's own costs 12-19%. This interaction is the 67% left over
  in Table 7.
  - New Australian mines cost little to run (14.5 USD per kg), little to build (28 per kg a year) and pay a low
    royalty (2.41).
  - New rest-of-world supply costs about as much to run but twice as much to build (55), and pays twice the
    royalty.
  - A planner with a five-year view favours the rest of the world's two-year lead time over the allies' five.
- **China's share** rises only when 2024's unexplained costs persist and the planner sees to 2040 (60% on average,
  against about 3% otherwise).

So where lithium is mined turns on three things no one publishes: what new mines will really cost, how long
today's production patterns last, and how far ahead investors plan.

![Figure 5. Where lithium is mined: the central case and the cases that reverse it.](figures/lithium_mining.png)

**Cost depends on costs.** The cost of policy relative to none spans -18% to +31%. That spread is mostly the cost
path and the persistence of 2024's offsets, which also move the no-policy reference. Within any one setting of
those, onshoring floors add about 7% and current law about 1%.

**Recycling depends on demand and costs:** 920-1,580 GWh-equivalent in 2040, moved by the cost path and demand.

# 8. Limitations

- **Elasticities nobody publishes:**
  - EV and storage demand with respect to battery price (the EV one derived from vehicle prices);
  - supply for refining, components and cells;
  - graphite supply.

  They are stated values, marked "ours". The factorial does not vary them. ⚑ Decide whether to add a sensitivity
  run on the "ours" values; reviewers will ask.
- **Cost paths:** none were found for refining, mining or components, so they are held flat (mining 15% dearer in
  the high path, ours).
- **Capacity data:** nameplate capacity is in hand only for cells and recycling.
- **Mining medians** rest on three to five projects each, some of them studies rather than outturns. Lithium's
  regional split turns on them, which is why the paper reports it as an open question rather than a forecast.
- **Royalties** are held at 2024 values; ad valorem royalties do not follow prices.
- **The foreign-entity rule works by location, not ownership.** Chinese firms' plants elsewhere are not modelled.
- **Regions are large.** Country-level questions, such as who in "the rest of the world" supplies the US, need a
  finer map. Alavi's trade-exposure work takes that up [cite].
- **One planner.** The model minimises total cost. It does not represent firms' strategy, contracts or market
  power. The offsets stand in for these in the observed years, and fade.

# 9. Conclusions and policy implications

**Policy can move the factories.** Where cells, anode and refined minerals are made in 2040 is set by policy and
almost nothing else in this set. Tariffs and 45X reroute who supplies the US, but they do not move the world's
production. Only onshoring floors do, at about 7% more resource cost. China's export controls change little once
tariffs are in place.

**The mining question needs data nobody publishes yet.** Where lithium is mined depends on new mines' real costs,
how long 2024's patterns last, and how far ahead investors plan, and above all on how these combine. A model can
bound the answer, but it cannot settle it until those are measured. Better data would sharpen the answer most:
outturn costs for new mines, and how quickly regional shares have moved in the past.

**The model is open, sourced and checked against a year it was not fitted to.** Other studies can pin a release,
change a number with its source, and rerun. The lab's coupling of this model to a grid capacity-expansion model
(paper 2, in preparation) uses it as its supply-chain half.

# Code and data availability

critmin-net 0.17.0: https://github.com/sear-labs/critmin-network-models (public), DOI 10.5281/zenodo.24568643.
Code MIT; data CC BY 4.0. The scenario set: `python scripts/battery_scenarios.py`, then
`python scripts/battery_scenarios_summary.py`. A full Gurobi licence is needed.

# Acknowledgements and credit

critmin-net is built on Erick C. Jones Jr.'s formulation. An early six-stage lithium prototype by Sara Alavi
(SEAR Lab) was its starting point; the model has since been rebuilt. Raziye Aghapour's energy-side work gives the
context. LLNL-TR-859392 supplies the region taxonomy only. ⚑ Funding statement; generative-AI declaration (the
journal's wording: Claude was used to write and run the model code and to draft the text).

# Notes for revision

- **Re-run the 192 scenarios on one pinned release with `PYTHONHASHSEED=0`** and regenerate every number here
  from that run, including the central-case tables, which come from the horizon's own cases.
- **Variance attribution is first-order.** Table 7 gives main effects and leaves interactions as one remainder. A
  second-order breakdown (pairs of axes) would name the interactions: for allies' mining, new mines × foresight.
  ⚑ Add it.
- **Figures 3 and 6** are to draw. Figure 1 exists as SVG in `docs/figures/`; the docx uses a PNG made from it.
- **Section 2** is a list: the main literature task. Check the gap claim in section 1 against it.
- **Open decisions from the outline:**
  - venue (Environmental Modelling & Software, Resources Policy or Energy Policy);
  - authors;
  - which release to write against;
  - the planner versus equilibrium framing;
  - the 60% floor;
  - a sensitivity run on the values marked "ours".
- **Units and dollars:** state the dollar year once, and check every cost in the text against it.
