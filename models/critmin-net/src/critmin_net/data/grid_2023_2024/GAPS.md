# grid_2023_2024: what the sources do not give

Compiled 2026-12-09 with the data. Each gap names where the collecting passes looked. Stand-ins are chosen when the
transformer network is built, and each will be named here and in the network's docstring. None is fitted to a year.

## Electrical steel

- **Producer GOES capacity and output** for POSCO, JFE's Japanese plants, Nippon Steel (only a combined grain-oriented
  plus non-oriented +40% figure, G56), Stalprodukt, Aperam, ArcelorMittal/Liberty Frydek-Mistek, thyssenkrupp
  (Gelsenkirchen, Isbergues) and Chinese makers other than Baosteel and Shougang. Company sites, press releases and
  trade press looked at.
- **Cleveland-Cliffs' GOES-only tonnage and utilisation**: redacted in the Commerce Section 232 report (G5). Only
  its combined electrical-steel capacity is public (G1).
- **China's total GOES capacity, and a HiB/conventional split**: only a trade-press output figure (G44, SECONDARY),
  which disagrees with IEA's share (G39) and another source (G50, G51).
- **GOES and amorphous ribbon price series in USD/t**: none published free. Trade unit values (G313-G332) and DOE's
  technical support document's five-year averages (D91-D101) stand.
- **Amorphous**: Proterial's current capacity; the amorphous share of distribution transformers in India and Japan.

## Cores, winding wire, components

- **US trade at 10-digit HTS** (laminations and cores separately, 2020-2024): the Census API needs a key and USITC
  DataWeb a login. Trade is at 6 digits (HS 850490, which mixes cores with other parts).
- **Core-making capacity in tonnes** in the US, Mexico and Canada: the Section 232 report's supplier table is
  redacted; Mexican plants give only investment and floor area (H277-H280).
- **Magnet wire**: US and world production, the share used in transformers, and the premium over cathode or ingot.
  The Copper Development Association blocks automated access; market studies are paywalled.
- **Bushings and on-load tap changers**: market shares (paid studies only), lead times after 2021 (not in NIAC 2024
  or IEA 2025), and any announced tap-changer expansion (H269 is for transformer automation, not tap changers).
- **Material intensity of shunt reactors** (t per MVAr): no EPD or LCA found; only an oil volume for one unit
  (H266). Generator step-up material breakdown: the one EPD found returns 404; DOE 2014 gives total weights only.

## Transformer and reactor supply

- **US production by class, 2020-2025, in units or MVA**: the latest free unit counts are 2019 (Commerce, T172-T176)
  and Census shipment values for 2022 (T447-T450). Pad-mount and generator step-up units are not split from the rest.
- **Added capacity of announced plants** in units or MVA: most announcements give dollars or percentages only
  (Hitachi Energy South Boston, Eaton Jonesville, Pennsylvania Transformer, ERMCO, Howard Mexico).
- **Shunt reactor production and lead times**: none published; HS 8504.50 imports are dominated by small inductors.
- **Production by country** for Japan, Mexico and the EU; China only from trade press (T485, SECONDARY).
- **Hitachi Energy orders and backlog** (T359-T360) were read from chart labels in an assumed order: not to be used
  before a check.

## Demand

- **A year-by-year NREL distribution transformer series**: the two NREL fact sheets give ranges only (M1-M60); no
  fuller report was found on NREL, OSTI or by search.
- **US large power transformer fleet from NERC**: no free NERC document; DOE 2022 and 2024 (on 2014 data) stand.
- **IEA transformer additions by region**: shown only in a chart (2025 report, p.15) with no numbers.
- **Shunt reactors on ERCOT's Permian 765 kV paths**: no MVAr published (folded into substation cost); the Eastern
  Backbone's 3,300 MVAr over about 1,109 miles (M229, M230, M240) is the only 765 kV ratio from ERCOT.
- **Utility transformer counts**: CenterPoint (its sites and EDGAR returned 403; Utility Dive as SECONDARY,
  M288-M289); Oncor gives breakers and transformers combined (M284).
- **DOE shipment data** for distribution transformers: not readable from the rule's Federal Register text.

## Costs, prices, policy

- **Transformer prices in USD/kVA or per unit by class, 2019-2025**: not in a free primary source; DOE's modelled
  selling prices are in the rule's engineering spreadsheets (regulations.gov), not yet parsed. The one large power
  transformer price is from 2010 (D129-D130). The BLS producer price index (D1-D58) gives the trend.
- **Electrical steel PPI**: BLS has no series; cold-rolled sheet (WPU101707) is a proxy.
- **Capital cost per unit of capacity** for transformer plants and GOES or amorphous lines: only totals without
  capacities (D160, D228, D230) and stakeholder statements (D80, D81).
- **Buy America rules for utilities, and other countries' GOES or transformer restrictions** (China, the EU steel
  safeguard, India's quality control orders): not collected.

## Sources that disagree (both rows kept)

- Distribution transformers older than 33 years: about 55% and about 50% in the same NREL document (M7, M8).
- Large power transformer definition: 100 MVA and up (M76) against over 60 MVA (M96) for the same 750 units.
- Core import shares: Commerce's 2019 survey (H62, H63: about 75% wound, 54% stacked) against DOE 2024 (H118, H119:
  100% and 80%), after the one domestic stacked-core supplier left in February 2020. Not one series.
- Copper winding wire imports in 2020: DOE 2022 (H102, H103) against Comtrade (H21, H22), probably a 10-digit subset.
- Import dependence for GOES: 44% (G6), about 80% (G13), 88% for laminations (G14), on different definitions.
- Distribution transformer lead times before and during 2022-2024 vary by source (T391, T418, T421, T425, T431, T440,
  T443).
- ERCOT line miles and costs: Eastern Backbone 1,213 (M215) against 1,108.8 miles (M225); Permian 1,255 (M178)
  against about 1,329 miles (M244); Permian cost $9.06B (July 2024) against $10.114B (March 2025, M209), an update.
- ERCOT 2031 load: the transmission utilities' 218 GW (M248) against ERCOT's adjusted 145 GW (M253).
- The Sieyuan EPD's printed total does not match its listed materials (H227); the Hitachi Energy Finland EPDs
  (H228-H237) are 16.7 Hz railway units and are not for grid transformers.

## Second collection (2026-12-09): what it still does not give

Six passes (ids X Mexico, A allies, W rest of the world and China, P policy outside the US, S GOES producers, U US
plants and freight), aimed at the stand-ins the first backcast missed on; `verification_2.csv` checks 168 of their
1,591 rows (166 confirmed, 2 corrected and applied in the rows, marked "Check 2026-12-09").

- **Plant capacity in MVA is rare.** Published: Virginia Transformer by plant (U1-U7, X139), India's listed makers
  (W1-W130), Astor (W304-W345), Fortune (A250), Tirathai (W433), and Korean makers' own GVA figures in a Canadian
  case (P182-P185, the parties' submissions). Not published: Prolec GE, WEG, Siemens Energy, Hitachi Energy (it says
  it does not disclose by facility), Japanese makers (METI industry totals only, A120-A161), EU makers (PRODCOM
  units and value only, A171-A232), Howard, Eaton, Pennsylvania Transformer, GE Vernova T&D India, BHEL. Korean
  filings give capacity in units or won, never MVA. No core plant gives tonnage anywhere.
- **Recent GOES capacity by plant** outside China and the EU: Nippon Steel, JFE, POSCO and Cleveland-Cliffs publish
  none; national figures are 2019-2020 (S78-S86, partly Eurofer estimates). Baosteel gives capacity, not output.
- **Freight**: no free heavy-lift or breakbulk rates per tonne or unit, no container rates by year on Asia-US lanes,
  no units per container, no Monterrey-Laredo trucking rate (a USDA refrigerated-truck rate stands in, U71-U80), no
  insurance rate but a broker's illustration (U87). Comtrade's CIF minus FOB gives freight to the first US port by
  origin (U89-U209); for land imports from Mexico and Canada it is near zero because both ports are at the border,
  so the haul to the border is not in it. Comtrade weights are estimates: no freight per tonne from them.
- **Preferential rates on Chinese goods** (RCEP, China's FTAs with Australia and Korea): not collected; MFN overstates
  the barrier there. Applied MFN for 2024 outside the EU and UK is not in TRAINS yet (2023 used, P1-P110).
- **India's** transformer quality-control order and item-by-item local-content order: seen only as scans or snippets.
  **China's** export VAT rebate on GOES: not confirmed. **Mexico's** April 2024 decree: not read (it has no 8504 or
  GOES lines by the consolidated law, X120-X131).
- **Costs**: no cost of sales per MVA anywhere; revenue per kVA (W590-W593, W185-W188, W325-W330, A149, A258-A260,
  X59-X67) stands in for price. Wages are national averages for the industry in Mexico and the US (X181-X199) and
  employee cost per head from filings elsewhere.

### Where the second collection disagrees with the first, or with itself

- **China's GOES output, 2023**: 2,637 kt (CSM via Wangbian's filing, S1) and 2,650 kt (S16) against Qianzhan's
  2,960 kt (G44) and Fastmarkets' 620 kt (G50). China's capacity: 2,740 kt in 2023 and 3,380 kt in 2024 (S7, S8).
  IEA's "about a third of world output" (G39) would put the world near 9 Mt, which no capacity list supports.
- **US and partner trade**: the US and Mexico report different numbers for the same flows (HS 850423, 2023: US
  $502.4M and 1,355 units, T73/T74; Mexico $286.2M and 691 units, X28/X29); likewise Brazil (W403/W404 against
  T81/T82) and Indonesia (W519 against W512). Checks use the US side. T463 and T468 equal Mexico's exports to the US.
- **EU GOES capacity** 331 kt (2019-2020, S87) against 394-427 kt (2021-2024, S50-S54): the later regulation counts
  Frydek-Mistek. **Schnabel cars** in North America: about 30 (U60, 2012) against about 3 (U61, 2024).
- **Transport share** of a large power transformer's cost: 3-20% logistics (U58) against 25-30% transport,
  installation and other (D131); not the same measure.

## Stand-ins chosen for the backcast (2026-12-09)

`critmin_net.grid` and `data/grid_backcast/anchors.csv` (method `stand-in`, 206 of 573 rows, each with its rule) fill
the gaps above. The ones the backcast's misses trace to:

- **Assembly cost outside the US and China**: Mexico and the allies at the US cost per MVA, the rest of the world at
  China's (no cost row for either). Mexico's lower labour cost is not represented.
- **Assembly capacity outside the US**: each region's own demand x 1.15, the rest of the world with India's 400 GVA
  (T489). No row gives Mexico's, Japan's, Korea's or the EU's capacity by class.
- **Core-shop and wire-plant capacity**: 1.2 x what each region's assembly capacity needs (no tonnage row).
- **China's GOES capacity**: 2019 output plus Baosteel's addition (G43, G48, G49), below 2023-2024 output (G44, G45).
- **US power-transformer demand**: 2019 units x a 193.6 MVA average and a 75/25 substation/step-up split, grown at
  growth rates whose basis is not stated (T261, T268). Plant pad-mounts: NREL's 2 TW by 2050 spread evenly.
- **Shunt reactors**: the large power transformer's recipe and value per MVAr, demand at ERCOT's 765 kV MVAr per MVA.
- **Tariffs into regions other than the US**: none (not collected), so Chinese goods reach Mexico, the allies and
  the rest of the world duty-free in the model.
- **Prices as costs**: GOES at DOE's US spot price and at trade unit values elsewhere, so the US and the others are
  priced on different bases (a spot price against customs values).
