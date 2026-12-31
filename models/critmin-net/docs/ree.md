# Rare earths and magnets (`critmin_net.ree`), PRELIMINARY

A second network on critmin-net's engine: rare-earth mining to sintered NdFeB magnets, 2023-2040. It is
calibrated to nothing. Every parameter comes from a published source or is estimated across projects or years,
and the observed years (2023-2024, plus 2025 prices) are checks. Results are preliminary, and are labelled so
wherever they appear.

critmin-net is built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium prototype by Sara Alavi.

## The network

- **Stages:** `ree_mine` → `crack` (to a mixed rare-earth concentrate) → `separate` → `metal` → `alloy` →
  `magnet` (grades `ev`, `wind`, `other`), plus `scrap` (swarf recycled back to separation).
- **Separation is co-production.** Each route makes NdPr, the one good tracked by name. Dy, Tb, La, Ce and the rest
  come out with it, in the proportions of the deposit that was mined.
- **Regions:** LLNL's US, ALLY, CHN and ROW, plus MMR for Myanmar's mines. LLNL-TR-859392 defines the regions.
- **Data:** the frozen inputs are in `src/critmin_net/data/ree_2023_2024/`, with their sources in `SOURCES.md`.
  Each row carries an id (A…, B…, C…, D…, E…) that the code cites, and `verification.csv` records which rows were
  checked against their source.

## Running it

```
PYTHONPATH=src PYTHONHASHSEED=0 python scripts/ree_check.py          # 2023-2024 and 2025 checks
PYTHONPATH=src PYTHONHASHSEED=0 python scripts/ree_forward.py        # every scenario in SCENARIOS
PYTHONPATH=src PYTHONHASHSEED=0 python scripts/ree_forward.py --only STEPS NZE
```

Every solve needs a full Gurobi licence and takes a few seconds. `PYTHONHASHSEED=0` makes ties between equally
cheap plans come out the same way on every run.

From Python:

```python
from critmin_net import ree as R
o = R.forward(scenario="STEPS")                  # the base case
o["price"][("separate", "NdPr"), "US", 2030]      # USD per kg, the dual of the NdPr balance
o["mined"]                                       # {(deposit or project, region, year): kt REO}
o["magnet_taken"], o["magnets"]                  # magnets bought, against IEA's quantity
```

## The base case

`forward()` with no options:

| Piece | What it is | Source |
|---|---|---|
| Magnet demand | IEA's STEPS outlook, on a demand curve through IEA's quantity at the backcast's mean 2023-2024 magnet price, with an elasticity of -0.125 | Shojaeddini et al. 2025, short-run Nd, Pr, Dy and Tb (C450-C456) |
| Named projects | 4 committed, 9 studied, each with its own capacity, first year, costs and oxide shares | `projects.csv` (E rows) |
| Existing mines | can grow 50% above their 2024 capacity (`EXPAND_SHARE`); Myanmar is held at its 2024 output | |
| New mines | the median costs of their ore type, plus a supply curve fitted across the studied projects: cost rises about 35% for each doubling of capacity | `greenfield_curve()` |
| China | mine output capped at its 2024 quota of 270 kt REO | A98 |
| Substitution | Tb can replace Dy in magnets, and Dy can replace Tb, on magnet experts' five-year curve, and built up by at most 1.9% of a grade's alloy a year | `TB_PER_DY`; Smith 2018 (C484-C490) |
| Stocks | separated oxides can be stored between years, at 8% a year of the oxide's observed price | the battery horizon's `RATE`; `CARRY_STAGES` |

**Base case results, USD per kg in the US (IEA's STEPS; China's prices are within 1 USD):**

| | 2025 | 2028 | 2030 | 2035 | 2040 |
|---|---|---|---|---|---|
| NdPr | 65 | 81 | 91 | 117 | 143 |
| Dy | 294 | 319 | 366 | 408 | 421 |
| Tb | 2,586 | 774 | 730 | 576 | 581 |
| World mining, kt REO | 402 | 445 | 462 | 536 | 563 |

**2025 check** (`scripts/ree_check.py`; 2025 is not an input anywhere):

| Oxide | Model | Observed | Source |
|---|---|---|---|
| NdPr | 65 | 69 (USGS); 55 (China domestic price, June) | D3, D33 |
| Dy | 294 | 239 | D22 |
| Tb | 2,586 | 1,010 | D23 |

**Tb, and how fast magnets switch.** Mines make Dy and Tb in fixed proportions, set by each deposit: the model's
Tb/Dy output is 0.19-0.20 in 2023-2025, against China's 0.17-0.18 (Baiinfo, B128-B139; `scripts/ree_check.py`
reports both). Fixed supply alone does not set Tb's price: that depends on how far and how fast magnet makers can
change recipes. The two substitute routes swap Dy for Tb at `TB_PER_DY` (1.63 kg of Dy for 1 kg of Tb), in either
direction:

- **How far:** Smith (2018) asked magnet experts what a reference magnet's Tb content would be five years after a
  sustained change in Tb's price (C484-C490). Each route gets that curve as a cost curve on the share of each
  grade's alloy it makes (`substitution()`, `substitution_blocks()`); the Dy-for-Tb direction is its mirror, which
  the experts were not asked.
- **How fast:** like a build rate on power plants in a capacity-expansion model, each route's share may grow by at
  most 1.9% of the grade's alloy a year: the curve's first block (what switches by a Tb/Dy price ratio of 1.65) over
  the experts' five years. Switching is closed in the observed years, so 2023-2024 are the backcast's.

Without the build-up, magnets switched at once, and Tb sat at about 1.4 times Dy's price in every year. USGS's
prices for 2016-2025 (D143-D156, D16-D23) put the ratio between 2.1 and 5.4 (mean 3.2). With it, Tb is dear while
magnets switch (a ratio of about 8.8 in 2025-2027), falls once new mines open in 2028 (2.4) and returns to about 1.4
by 2035, with 10% of alloy switched. The mean ratio over 2025-2040 is 2.9.

Two cautions. First, 2025 overshoots: Tb at 2,586 against 1,010 observed. The run starts with no stocks, and in
2025 holders really did have them. Second, the result turns on the rate and is sharp: at 2% a year Tb is dear in
2025-2027, while at 5% it is already pinned at 1.4. The rate is a reading of an elicitation, not a measurement. No
published figure for how fast magnet output can switch was found.

## Adding a scenario

A scenario is a name and a set of `forward()` options in `SCENARIOS`, at the top of `scripts/ree_forward.py`:

```python
SCENARIOS = {
    "STEPS": dict(scenario="STEPS"),
    ...
    "slow_mines": dict(scenario="STEPS", lead={"ree_mine": 8}),     # every new mine takes 8 years
}
```

Then run `python scripts/ree_forward.py --only slow_mines`. It writes `results/ree_forward/<name>.csv` (the scenario by
year) and `summary.csv` (one row per scenario run).

**`forward()` options:**

| Option | Default | What it does |
|---|---|---|
| `scenario` | `"STEPS"` | IEA's demand outlook: `"STEPS"`, `"APS"` or `"NZE"` |
| `demand_source` | `"iluka"` | the observed years' demand base: Iluka's NdPr or IEA's magnet REE |
| `china_quota` | `True` | caps China's mines at their 2024 quota |
| `mmr` | `None` | `{year: share of Myanmar's 2024 output still available}`, e.g. `{2026: 0.5, 2028: 0.0}` |
| `lead` | `None` | years from deciding to build to capacity: `{stage: years}` or `{stage: {region: years}}`. Mines default to the battery horizon's leads (US 10, CHN and ALLY 5, ROW and MMR 2); the other stages to `LEAD` |
| `projects` | `True` | the named projects, brownfield room and greenfield supply curve; `False` lets mines be built anywhere their ore type is, without limit |
| `substitute` | `True` | the Dy↔Tb substitution routes, on Smith's curve and built up at its rate |
| `magnet_curves` | `True` | magnet demand on curves; `False` fixes it at IEA's quantity, with unmet demand at the shortage penalty |
| `carry` | `True` | oxide stocks carried between years |
| `years` | 2023-2040 | the years solved |

The `slow_mines` example puts Dy at about 1,310 USD per kg in 2025 and 1,430 in 2030, against 294 and 366 in
the base case; by 2035 it is back to the base case's. NdPr moves much less (58 in 2025, 84 in 2030).

**What a scenario cannot set yet.** These need code in `network()`, not just a new scenario entry:

- China's export controls or a US tariff (the engine's `tariffs` hook exists; `network()` sets only the Mt Weld ore
  ban through it);
- the US Department of Defense's NdPr price floor for MP Materials;
- a path for China's quota after 2024;
- recycling beyond swarf.

## Known gaps

- **New plants are charged too much:** their yearly payments are not discounted from the years they fall in. The battery horizon had the
  same error until 2026-12-31 (`battery.annuities()`); here it is not fixed yet, and its effect is not measured.
- **The project list is partial.** Projects without a TREO basis for their capacity are left out, projects run at
  full capacity from their first year, and reserves are not limited.
- **Stocks are held with perfect foresight.** In the base case NdPr stocks build to about 30 kt (about three months'
  output) and NdPr's price rises steadily by the holding cost each year. That is an upper bound on what holders would
  do.
- **Three defaults are judgment calls** (Jones confirmed them, 2026-12-08): Iluka's demand base rather than IEA's,
  the stock buyers' price cap at the mean 2023-2024 price, and the short-run demand elasticity rather than the
  long-run one. The long-run value (-0.59) would cut 2040's demand by about a third; each is a scenario to try.
- **The forward run starts with no oxide stocks,** so 2025 is dearer than observed (Tb 2,586 against 1,010). No
  published estimate of 2024's stocks was found, and choosing one to match 2025 would be fitting to a year.
- **Tb's price turns on how fast magnets can switch** (above), a rate read from an expert elicitation: Tb is
  dear in 2025-2027 at 1.9% a year and pinned at 1.4 times Dy's price at 5%.
- **Ties depend on the hash seed** (see above).
