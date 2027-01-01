# Backcast from 2020: rules

**Written 2026-12-30, before the model had produced any 2025 result from this start.** What was observed in 2025 was already
known when these rules were written (it is in `data/battery_horizon/backcast/`); what the model would say was not. Anything
changed after the first result is listed under "Changes" with its reason.

## Question
Started from 2019-2020 and given demand and policy as they happened, does the battery network put 2025's production where it
was, better than assuming that nothing moved after 2020?

## What goes in
- **Observed years 2019 and 2020:** mining, refining, anode, cathode, precursor and cell shares, world output, costs and prices.
- **2021 to 2025, as they happened:** battery demand by use, region and chemistry; the world totals of the minerals' other uses;
  tariffs and production credits. These are inputs because the test is of where things are made, not of how much is bought.
- **Nothing about where anything was made after 2020.** So the other uses keep 2020's regional split (the current model splits
  them as refining is split, which would leak the answer), and no plant announced or built after 2020 is put in.
- **Policy is not foreseen.** In each decision year, that year's tariffs and credits are taken to continue. The US credit of
  August 2022 is first seen in 2023.
- **Costs outside China,** where none was found for 2019-2020: China's cost then, times the model's present ratio to China.
  Costs after 2020 follow the model's own rule (flat, cells on their cost path).
- **Everything else as in the current model:** lead times, capital costs, elasticities, entry share, retirement, royalties,
  expansion room, and the horizon to 2040 over which a plant's capital is charged.
- Known operations' own costs (`OPERATIONS`) and quotas are 2024's, so they are left out.

## Runs
| Run | Offsets | View ahead |
|---|---|---|
| **Headline** | none: nothing is fitted to the start years | 5 years (the paper's limited view) |
| Paper's method | fitted to 2019-2020, fading on the paper's schedule (1.0, then 0.8 a year later, none after six) | 5 years |
| Dropped | fitted, dropped after 2020 | 5 years |
| Kept | fitted, kept | 5 years |
| Short view | none | 3 years |
| Present costs | none; 2023-2024's costs in place of 2019-2020's | 5 years |

The headline decides. The others say why, and none replaces it whatever they score.

## Score
- **Mean absolute miss in percentage points over the 31 regional shares** that are observed in 2025 and have a 2020 value:
  mining 17, refining 10, anode 1, cells 3. Cathode is left out: 2025's figures are by chemistry and 2020's are not.
- **Benchmarks:** nothing changed since 2020 (8.2), and the trend from 2018 to 2020 carried on to 2025 (shares held between
  0 and 100% and rescaled to 100%; from 2019 where there is no 2018 value).
- **Verdict:** the model beats a benchmark if its mean miss is lower by more than 0.5 points, loses if higher by more than
  0.5, and otherwise ties.
- Also reported, not deciding: the largest miss; the miss by stage; of the shares that moved by over 5 points, how many the
  model moved the right way; and the miss when the model's *change* from its own 2020 is added to the observed 2020 share
  (a run with nothing fitted can start in the wrong place and still move the right way).

## Rerun (2026-12-31): the result to quote
A new plant's yearly payments were not discounted from the years they fall in (`battery-horizon.md`, "Building and lead times"). This was
found while checking policy costs, not from this score. With that corrected and a plant's payments counted to 2050:

| | All 31 | Largest | Mining (17) | Refining (10) | Cells (3) | Without cells (28) | Moves over 5 points it got the right way |
|---|---|---|---|---|---|---|---|
| Nothing changed since 2020 | 8.2 | 23.9 | 6.5 | 8.8 | 15.9 | 7.4 | |
| Trend of 2018-2020 | 9.0 | 27.8 | 9.3 | 5.7 | 18.5 | 7.9 | |
| **Headline: nothing fitted** | **6.7** | 23.3 | 5.8 | 9.2 | 3.9 | 7.0 | 13 of 18 |
| Paper's method: fitted, fading | 6.2 | 17.0 | 5.0 | 9.1 | 4.4 | 6.4 | 15 of 18 |
| Fitted, dropped after 2020 | 6.8 | 27.0 | 6.1 | 9.1 | 4.4 | 7.1 | 15 of 18 |
| Fitted, kept | 5.6 | 16.8 | 4.5 | 8.7 | 3.1 | 5.9 | 15 of 18 |
| Short view (3 years) | 6.1 | 19.8 | 6.1 | 8.1 | 1.6 | 6.6 | 13 of 18 |
| Present costs | 6.2 | 16.8 | 4.9 | 9.3 | 3.8 | 6.5 | 13 of 18 |

**The reading is the same.** By the rules the headline beats both benchmarks. Against the stricter one (7.1, with 2020's plant shares for
cells) it still ties, and without cells it ties with no change (7.0 against 7.4). Two of the three fitted runs beat the stricter benchmark,
by 0.9 (fading) and 1.5 points (kept).
- **What it gets wrong:** China's refined lithium (90% against 74%), lithium mining (rest of the world 68% against 44%, China 5% against
  21%), and nickel's move to Indonesia (refining 54% against 60%, mining 70% against 81%).
- **Demand served in 2025:** the headline 93%, the short view 72% (so its score is still not usable). With demand a tenth as responsive
  to price the headline serves 99% and misses by 7.0.

## First result (2026-12-30), before the plant charge was corrected
Mean miss in points against observed 2025, 31 shares; the "without cells" column was added after the result.
The one anode share is in the average but not shown on its own, because its 2020 value comes from a paid report.

| | All 31 | Largest | Mining (17) | Refining (10) | Cells (3) | Without cells (28) | Moves over 5 points it got the right way |
|---|---|---|---|---|---|---|---|
| Nothing changed since 2020 | 8.2 | 23.9 | 6.5 | 8.8 | 15.9 | 7.4 | |
| Trend of 2018-2020 | 9.0 | 27.8 | 9.3 | 5.7 | 18.5 | 7.9 | |
| **Headline: nothing fitted** | **7.3** | 22.0 | 6.6 | 9.8 | 3.5 | 7.7 | 12 of 18 |
| Paper's method: fitted, fading | 6.3 | 17.0 | 5.1 | 9.1 | 3.9 | 6.5 | 14 of 18 |
| Fitted, dropped after 2020 | 6.6 | 22.7 | 5.7 | 9.1 | 3.9 | 6.9 | 14 of 18 |
| Fitted, kept | 5.7 | 16.6 | 4.7 | 8.4 | 3.5 | 5.9 | 14 of 18 |
| Short view (3 years) | 5.6 | 20.3 | 5.6 | 6.2 | 4.0 | 5.8 | 12 of 18 |
| Present costs | 6.9 | 19.8 | 5.9 | 9.7 | 3.4 | 7.2 | 11 of 18 |

**By the rules, the headline beats both benchmarks,** by 0.96 and 1.7 points.

**That win should not be claimed** (checked after the result, with a script kept beside the data). It comes from cells, and the cells come from an input:
the model was given 2020's cell plants, whose regional shares were already close to 2025's output,
while the benchmark carries 2020's output, which was not. With plant shares for cells the benchmark misses by 7.1,
and the headline (7.3) ties with it. Without cells the headline is no better than no change (7.7 against 7.4).
Adding the model's own changes to the observed 2020 shares misses by 8.7, also no better.

**With offsets fitted to 2019-2020 the model does beat the stricter benchmark,** by 0.8 (paper's method) and 1.4 points (kept).

**What it gets wrong:** China's refined lithium (90% against 74%), nickel's move to Indonesia (rest of the world's refining 41%
against 60%, mining 62% against 81%), and Australia's lithium share.

**Cautions.**
- The short view's score is not usable: it meets 46% of 2025's battery demand (too few plants are built).
- The headline meets 88%. With demand a tenth as responsive to price it meets 99% and misses by 7.1, so the reading holds.
- One start and one end year; 31 shares that are not independent.

## Changes to the rules after the first result
The horizon over which a plant's capital is charged is 2050, not 2040, and its payments are discounted from the years they fall in
(2026-12-31, all runs redone; both results are above). No other change. The "without cells" column and the plant-share benchmark are checks added afterwards, labelled as such.
