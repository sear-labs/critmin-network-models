# ree_2023_2024: what the sources do not give, and what the network does instead

Compiled 2026-12-06 from the four collecting passes' gap notes (mining, midstream, demand, costs/prices/policy).
Each item says what was looked for, what stands in for it, and where it bites. Anything the network takes from a
stand-in is a **placeholder**: `ree.py` names it in a comment and a test, and a scenario can move it.

## Placeholders the calibration needs

1. **Ionic-clay oxide distribution** (sets Dy and Tb per tonne for CHN ionic clay and for MMR). No named producing
   district has a free distribution. Stand-in: two unnamed Asian head samples (mining.csv A177-A208, Papangelakis and
   Moldoveanu 2014), one HREE-rich and one LREE-rich. MMR takes the HREE-rich sample; CHN ionic clay a blend
   calibrated so China's Dy and Tb output is consistent with its separation quota. Weakest number set in the network.
2. **Bayan Obo distribution** (half of world mine output). Stand-in: one ore type (riebeckite, Heliyon 2023). Nd and
   Pr may be off by a few points against the blended concentrate.
3. **China's metal and alloy share** (2023-2024). Only DOE's 2020 capacity share (about 90%) and Section 232's "no
   other country above 3%". Stand-in: 90%, bounded by separation (91%) and sintered magnets (94%, IEA 2024).
4. **Magnet tonnes by region.** Shares exist (IEA: China 94% sintered, 80% bonded; Japan about 5%); tonnes only for
   China and only SECONDARY, on two definitions (SMM 240 kt 2023, 280 kt blanks 2024). Stand-in: world total derived
   from China's tonnes over its share, flagged derived.
5. **Metal and magnet prices and unit costs.** No free 2023-2024 NdPr metal or NdFeB magnet price, and no magnet
   unit opex. Stand-ins: DOE's metal premium over contained oxide (2019) and metal-making costs (DOE 2022 deep dive);
   magnet conversion cost as a margin over metal, calibrated to the IEA's magnet trade value if one is found, else
   a stated assumption.
6. **Chinese unit costs at every stage.** None published. Stand-in: China's cost curve inferred from 2024 prices
   (prices near China's marginal cost, as Lynas says La and Ce were below it).
7. **Non-EV, non-wind magnet demand** (about 72 of 91 kt REE in 2024). No end-use split in free sources; it enters as
   one exogenous block with IEA's growth.
8. **Element split of 2023-2024 demand.** The IEA explorer splits Nd, Pr, Dy and Tb from 2025, and only for EVs and
   wind. Stand-in: the 2025 ratios applied to 2023-2024.

## Conflicts to resolve before calibrating a region

- **Myanmar tonnage and basis.** USGS 43,000 t (2023) and 27,000 t (2024, revised from 31,000), and Global Witness
  41,700 t (2023), are both built from Chinese import data, so they are not independent; gross or REO-contained is
  unclear. The network uses USGS and states the basis as REO, as USGS does for the table.
- **Brazil (Serra Verde).** USGS 560 t (2024) against Brazil ANM's 150 t TREO in concentrate (seen only in search
  text; the ANM file was too large to open). USGS is used; ROW is small either way.
- **Brazil reserves** in MCS 2026 read 11 Mt, down from 21 Mt; not checked against the official PDF.
- **Dy and Tb prices for 2025** (costs_prices_policy.csv D22-D23) were first taken from search-engine text of the
  MCS 2026 Heavy chapter; on 2026-12-08 they were read from the official PDF and confirmed (verification.csv).
- **How fast magnet output can swap Dy and Tb.** How far is Smith 2018's expert elicitation (C484-C490), five
  experts on one reference magnet, read from a figure; how fast is not published. The network builds switching up
  by the curve's first block over the experts' five years (1.9% of a grade's alloy a year), and Tb's price is
  sharp in that rate (docs/ree.md).

## Looked for, not found (no rows, and the network does without)

- Output by operation, 2023-2024: Bayan Obo (only the first 2024 quota batch), Mt Weld concentrate tonnes and
  grade, IREL, Laos (inside USGS "Other").
- China's separated output in tonnes (quotas only: 243,850 t 2023 and 254,000 t 2024, SECONDARY).
- Industrial cracking recoveries for Bayan Obo and monazite (one lab figure, over 95%).
- Short-loop (HPMS) magnet recycling recovery (a 95% abstract was blocked); an end-of-life magnet recycling rate
  (IEA: "very low").
- A magnet-specific price elasticity; a dated Dy and Tb content series (only point estimates and potential cuts).
- FID or construction dates for several plants (Solvay's new line, USAR Stillwater, Noveon, Vulcan, VTRE, IREL).
- Capex for MP Independence, Mountain Pass Stage II, Lynas Seadrift.
- China's provincial rare-earth resource-tax rates. Two rows (Sichuan 9.5%, Shandong 7.5%) were removed after the
  independent check: the cited Argus article gives only the national 7-12% range for light rare earths. The network
  uses the national range until the provincial notices are read.
- China's later magnet-technology export ban (press only, not verified); MOFCOM's November 2026 extension number.
- US IEEPA tariffs on China and the Kuala Lumpur arrangement: outside the brief; they stack on Section 301 for magnets
  and are taken from `battery_horizon/policy/` where the measure is the same.

## Blocked during collection

pubs.usgs.gov (403 for every MCS PDF to the collecting passes, which read the developmentaid.org copies and name the
mirror on each row; the independent check later loaded the official PDFs and found the copies byte-identical, same MD5), ScienceBase and data.usgs.gov, MDPI, BusinessWire, defense.gov, federalregister.gov (govinfo.gov PDFs used),
MOFCOM's English site (translations used), the IEA dataset download (needs an account; the explorer's public API
was used), the IEA GCMO 2025 rare-earth chapter URL (404; the IEA's April 2026 rare-earth report replaced it).
