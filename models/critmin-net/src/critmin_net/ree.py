"""Rare earths and magnets on critmin-net's sets, 2023-2024, and forward to 2040. PRELIMINARY.

Mining by deposit type, cracking to a mixed concentrate, separation into oxides (the co-products in proportions set
by the deposit), reduction to metal, magnet alloy and sintered magnets, into three magnet end uses (EV traction
motors, wind generators, everything else) and the oxides' direct uses (catalysts, polishing, glass, alloys...).
Magnet-making scrap (swarf) is recycled to oxides. On LLNL's regions plus Myanmar (MMR), a mining region only,
as the DRC is for cobalt in the battery network. Built by network.build() from data/ree_2023_2024/ (one row per
number with its source; load() says which rows it reads). Jones's decisions of 2026-12-06: Myanmar a special
region, NdPr one good, magnet demand from two sources compared (IEA; and, through the battery network's EVs, later),
the DoD-MP price floor a scenario.

Units: mine and crack goods in kt of rare-earth oxide (REO); separated goods in kt of that oxide; metals in kt of
metal; alloy and magnets in kt of rare-earth element (REE) they contain, the IEA's unit for magnet demand. Oxide to
element is stoichiometry (atomic weights, OXIDE below), not data.

Goods:
  ree_mine  one per deposit type (DEPOSITS): the mixed concentrate as mined, kt REO
  crack     the cracked and leached concentrate of each deposit type (mrec_<deposit>), kt REO
  separate  NdPr (didymium, one good), Dy, Tb, La, Ce and REO_other (Sm, Gd, Y and the rest): separation makes NdPr, the
            value driver, with the rest as co-products in the deposit's proportions, so a deposit's NdPr carries its
            whole cost unless its co-products are bought: each oxide's surplus over its observed use (REO_other's
            aside) is bought on a demand curve anchored at its observed price (stock buyers, network(stock=));
            REO_other's, and anything past those curves, goes unused (La and Ce are oversupplied: Lynas cut their output in FY24
            because their price was below its marginal cost, midstream.csv B10)
  metal     NdPr, Dy and Tb metal
  alloy     NdFeB alloy by end use (GRADES: ev, wind, other), whose Dy and Tb content differs
  magnet    sintered magnets by end use; demand sits here
  use       La, Ce and REO_other in their direct uses. Goods made only as co-products are valued at nothing (network's
            value notes), so their unmet demand would cost nothing; here it must be met, which the oversupply allows.
            NdPr's direct demand (none with Iluka's figures) sits on the separate stage and may go unmet at a penalty.
            NdPr's surplus is bought by stock buyers in 2023-2024 (load()'s stock), as it was then; past them it goes unused
  scrap     what magnet making loses (swarf), recycled to NdPr with Dy and Tb as co-products, or left

Deposit types and where they are (load()): Mountain Pass bastnaesite (US); Bayan Obo (China's rock quota); ionic
clays, HREE-rich and LREE-rich (China's ionic quota, split evenly between the two, a PLACEHOLDER; Myanmar, all
HREE-rich); Mt Weld's distribution for Australia and Thailand ('mtweld', kept out of China: NO_CHINA) and, as
'monazite', for every ROW producer, a PLACEHOLDER for
the mineral sands, carbonatites and loparite outside the named deposits. Distributions are mining.csv's: one sample
or one ore type each, the ionic clays two unnamed Asian head samples (GAPS.md items 1 and 2).

Costs (costs(); USD per kg = million USD per kt), each PRELIMINARY: mining at Mountain Pass's concentrate cost
everywhere; cracking and separation together at Lynas's cost of sales per kg less that mining cost, split evenly
between the two (a PLACEHOLDER); metal at DOE's electrowinning operating cost; alloy and magnet making at nothing
(no source: GAPS.md item 5), so magnet prices here are their materials' only. China's (and Myanmar's) cracking and
separation are inferred from what China paid for Mountain Pass ore (load()'s costs_reg; GAPS.md item 6, which found
no published Chinese costs). Nothing is calibrated (Jones, 2026-12-07: "never fit to a year"): regions differ only
through their sourced costs, capacities and China's quotas, each year's facts (mine output and quotas, reported costs,
demand) are inputs, and what the model makes of them (prices, regional shares, trade) is checked against 2023-2024,
not tuned to it. Where a parameter must come from observed outcomes (China's processing cost, the stock buyers'
curves) it is estimated across the observed years, never anchored to one.

Static by default (YEARS, capacity at the observed level times HEADROOM, nothing built); network(years=, capex=)
projects to later years, building capacity after LEAD at CAPEX (forward(): IEA STEPS magnet demand to 2040). In
forward runs (network(projects=True), forward()'s default) mines grow only by named projects (PROJECTS, from
projects.csv: committed ones from their first year, studied ones built at their own capital cost), by EXPAND_SHARE of
existing mines' 2024 capacity, and by greenfield mines at the median costs of their ore type's studied projects; each
project is a deposit of its own with its published NdPr, Dy and Tb shares. network(substitute=True) lets magnet
alloy swap Dy and Tb (TB_PER_DY).
"""
import numpy as np
import pandas as pd

from . import curves as CV
from . import network as N

REGIONS = N.LLNL_REGIONS + ['MMR']
YEARS = [2023, 2024]
SEP_QUOTA = {2023: 'B6', 2024: 'B7'}             # China's smelting and separation quota, t REO (midstream.csv)
DEPOSITS = ['bastnaesite', 'bayan_obo', 'monazite', 'mtweld', 'ionic_hree', 'ionic_lree']
OXIDES = ['NdPr', 'Dy', 'Tb', 'La', 'Ce', 'REO_other']   # REO_other: Sm, Gd, Y and the rest
METALS = ['NdPr', 'Dy', 'Tb']
GRADES = ['ev', 'wind', 'other']
STAGES = ['ree_mine', 'crack', 'separate', 'metal', 'alloy', 'magnet', 'use', 'scrap']
DIRECT = ['La', 'Ce', 'REO_other']             # oxides used directly, at the use stage (the notes on 'use')
HEADROOM = 1.20                                  # capacity over observed output, as the battery network
OPEN = 1e9
DATA = N.RAW / "ree_2023_2024"

# Element mass per unit of its oxide, from atomic weights (IUPAC): Nd2O3, Pr6O11, Dy2O3, Tb4O7, La2O3, CeO2, Y2O3,
# Sm2O3, Gd2O3, Eu2O3 and the other heavy sesquioxides.
_AW = dict(Nd=144.242, Pr=140.908, Dy=162.500, Tb=158.925, La=138.905, Ce=140.116, Y=88.906, Sm=150.36, Gd=157.25,
           Eu=151.964, Ho=164.930, Er=167.259, Tm=168.934, Yb=173.045, Lu=174.967)
_OX = dict(Pr=(6, 11), Tb=(4, 7), Ce=(1, 2))     # (metal atoms, oxygen atoms); the rest are M2O3
OXIDE = {e: n * a / (n * a + o * 15.999) for e, a in _AW.items() for n, o in [_OX.get(e, (2, 3))]}

# mining.csv's distribution rows, by deposit type (share rows with these routes)
ROUTE = {'bastnaesite': 'Mountain Pass (bastnaesite)',
         'bayan_obo': 'Bayan Obo (bastnaesite-monazite; riebeckite ore type)',
         'monazite': 'Mt Weld (carbonatite laterite; monazite-dominant)',
         'mtweld': 'Mt Weld (carbonatite laterite; monazite-dominant)',
         'ionic_hree': 'ionic clay, Asian sample B1 (HREE/Y-rich type)',
         'ionic_lree': 'ionic clay, Asian sample B2 (LREE/Nd-rich type)'}
IONIC_HREE_SHARE = 0.5                           # PLACEHOLDER: China's ionic quota split between the two samples
CRACK_SHARE = 0.5                                # PLACEHOLDER: cracking's part of Lynas's crack-and-separate cost
MAGNET_LOSS = 'B95'                              # midstream.csv: sintering scrap, 32.5% of alloy input (midpoint)
SEP_RECOVERY = 'A133'                            # mining.csv: Mountain Pass's NdPr separation recovery, 89.7%
CRACK_RECOVERY = {'bastnaesite': 'A135', 'bayan_obo': 'A219', 'monazite': 'A219', 'mtweld': 'A219',  # A219 (Bayan Obo)
                  'ionic_hree': 'A210', 'ionic_lree': 'A210'}                        # (PLACEHOLDER)
RECYCLE_RECOVERY = 'B104'                        # long-loop hydrometallurgy of swarf, NdPr 89%
IEA_MAGNET_SHARE = 'C259'                        # IEA's 'magnet REE' is all demand for Nd, Pr, Dy and Tb; permanent
                                                  # magnets are 60% of it (2024), the rest glass, ceramics, catalysts...
DEMAND_SOURCE = 'iluka'                          # the observed years' base (proposed 2026-12-07; see load())
# Oxide prices (costs_prices_policy.csv): USGS annual averages, each year from the latest edition that has it (MCS 2026
# for 2024's Dy and Tb, D20 and D21, revising MCS 2025's D17 and D19)
PRICE_ROWS = {('NdPr', 2023): 'D1', ('NdPr', 2024): 'D2', ('Dy', 2023): 'D16', ('Dy', 2024): 'D20',
              ('Tb', 2023): 'D18', ('Tb', 2024): 'D21', ('La', 2023): 'D8', ('La', 2024): 'D9',
              ('Ce', 2023): 'D10', ('Ce', 2024): 'D11'}
# Lynas's chain is integrated (D39: Mt Weld, cracking at Kalgoorlie and in Malaysia, separation in Malaysia): no
# Australian ore or concentrate goes to China. ALLY's ore is its own deposit type, 'mtweld' (Mt Weld's distribution,
# as ROW's 'monazite'), so the ban follows the ore through any region: a prohibitive tariff on it and its concentrate
# into China. Thailand's (ALLY, 2-4 kt REO, which does go to China) is kept out with it, a known error.
NO_CHINA = {(st, g, x, 'CHN'): 1000.0 for st, g in (('ree_mine', 'mtweld'), ('crack', 'mrec_mtweld'))
            for x in REGIONS if x != 'CHN'}
MP_CONCENTRATE = {2023: 'D26', 2024: 'D27'}      # MP's realised price for Mountain Pass concentrate, sold to China
STOCKED = ('NdPr', 'Dy', 'Tb', 'La', 'Ce')       # oxides whose surplus is bought at a price (load()'s stock)
STOCKED_LATER = ('Dy', 'La', 'Ce')               # in projected years: the co-products' chronic surplus, not NdPr and
                                                 # Tb, whose stock building was 2023-2024's (a PLACEHOLDER choice)
STOCK_ELASTICITY = -0.5                          # PLACEHOLDER (no source): those buyers' demand curve
LYNAS_NDPR_SALES = 0.46                          # NdPr's share of Lynas's sales tonnage, FY24 (costs_prices_policy.csv
                                                 # D28-D29's note; FY23's is not in the frozen data, so FY24's for both):
                                                 # turns its cost per kg sold into a cost per kg of Mt Weld REO fed
CHINA_DEMAND_SHARE = 'C266'                      # China's share of magnet REE demand, 60% (2024); the rest split
                                                 # evenly among US, ALLY and ROW, a PLACEHOLDER

# Capital costs for forward runs (USD per t a year of capacity, from costs_prices_policy.csv), each PRELIMINARY:
#   crack, separate  Iluka Eneabba, USD 49,700 per t TREO a year (D55), split by CRACK_SHARE
#   mine             Arafura Nolans' integrated mine-to-oxide capex per t NdPr oxide (D63) less Eneabba's refinery
#                    at Mt Weld's NdPr share, per t REO: a derived PLACEHOLDER (no mine-only capex was found)
#   metal            DOE's 25-cell electrowinning line, USD 8,600 per t metal (D68)
#   magnet           MP's 10X (D59) for the US; Neo Narva (D65, EUR taken as USD) for allies and ROW; China at
#                    DOE's equipment-cost ratio to the West (D69, 0.42) times Narva; per t magnet, divided by the
#                    REE content of an EV magnet (C310-C317, the midpoint of DOE's low and high compositions)
# Lead times (LEAD): mines as the battery horizon's (horizon.LEAD, sourced there; Myanmar as ROW); cracking two years
# (B19), separation five (B44), metal three (B55), magnets three (B71); China and ROW the same (no source differs).
LEAD = {'crack': 2, 'separate': 5, 'metal': 3, 'alloy': 3, 'magnet': 3}

# Named projects for forward runs (projects.csv, ids E: compiled 2026-12-08 from company filings, technical reports
# and exchange announcements; every row used here checked against its source on 2026-12-08, verification.csv). Each:
# kind; region; the model's ore type nearest its published mineralogy (deposit); capacity, t REO a year (cap: a row;
# (row, '*row') for a capacity published in concentrate, times its TREO grade; (row, row) for NdPr oxide over NdPr's
# share of TREO);
# first output (start: a row, its value if it is a start year, else its year; None: the region's mine lead from the
# first projected year); capital (capex: (row, currency), millions) and operating cost (opex: (row, currency), per kg
# REO in concentrate or mixed carbonate; None: the median of its ore type's studied projects). Nolans's published
# operating cost is mine to oxide per kg NdPr (E27), not a mine's, so it takes the median too.
#   committed: operating, ramping, under construction or past FID (Nolans: FID 2026-05-21, first output 2029 by
#     Reuters). Its capacity is there from its first year at no capital cost (spent or committed); it runs if it
#     covers its operating cost.
#   studied: a feasibility study (DFS or PFS) with capacity and capital cost. The model may build it from its first
#     year, at its own capital and operating cost, up to its capacity.
# Each project is a deposit of its own (its own mine, cracking and separation routes), with its ore type's
# distribution (deposit: monazite for monazite and carbonatite-monazite ores, bastnaesite for bastnaesite carbonatites,
# ionic_lree for ionic clays, ionic_hree for xenotime) but its published NdPr, Dy and Tb shares of TREO (shares: a row,
# or (row, row) for a product over its TREO; DyTb split as its ore type's), the rest (La, Ce, other) scaled to fill.
# Peralkaline and eudialyte ores (Tanbreez, Norra Karr, Strange Lake, Nechalacho, Round Top) are left out: the model
# has no ore like them. Not converted, so left out: capacities published only as concentrate or ore with no TREO grade
# (Donald's grade is a lower bound, E636; Colossus's is a Ce- and La-depleted product, E637; Brook), unverified
# (Ngualla: E227, E228 not found by the check of 2026-12-08), or with no year and no study (Mountain Pass's 60 kt
# target: the brownfield room below covers it).
AUD_USD = 0.6532                                 # FY25 average, Lynas Annual Report 2025 p.21 (as D55)
CAD_USD = 1 / 1.3978                             # 2025 average, Bank of Canada (FXUSDCAD annual; the check of 2026-12-08)
PROJECTS = {                                     # each row's status row in the comment
    'kangankunde': dict(kind='committed', region='ROW', deposit='monazite', shares=dict(NdPr='E327'),
                        cap=('E321', '*E634'), start='E322', opex=('E638', 'USD')),        # E323
    'nolans': dict(kind='committed', region='ALLY', deposit='monazite', shares=dict(NdPr='E33'),
                   cap=('E632', 'E33'), start='E30'),                                      # E29
    'pela_ema': dict(kind='committed', region='ROW', deposit='ionic_lree', cap='E124', start='E124'),   # E126; its
    # one published cash cost (E639) is a ramp-up year's, 138 t sold, so it takes the clays' median
    'longonjo': dict(kind='committed', region='ROW', deposit='monazite', shares=dict(NdPr='E240'),
                     cap=('E232', 'E240'), start='E236'),                                  # E237
    'caldeira': dict(kind='studied', region='ROW', deposit='ionic_lree',
                     shares=dict(NdPr='E69', Dy='E70', Tb='E71'), cap='E62', start='E65',
                     capex=('E61', 'USD'), opex=('E72', 'USD')),                           # E66
    'carina': dict(kind='studied', region='ROW', deposit='ionic_lree',
                   shares=dict(NdPr=('E159', 'E156'), Dy=('E157', 'E156'), Tb=('E158', 'E156')),
                   cap='E156', start='E161', capex=('E160', 'USD'), opex=('E167', 'USD')),  # E162
    'songwe': dict(kind='studied', region='ROW', deposit='monazite',
                   shares=dict(NdPr='E214', DyTb=('E213', 'E211')), cap='E211', start=None,
                   capex=('E215', 'USD'), opex=('E219', 'USD')),                           # E216
    'vara_mada': dict(kind='studied', region='ROW', deposit='monazite',
                      shares=dict(NdPr='E118', DyTb='E119'), cap=('E113', '*E633'), start=None,
                      capex=('E115', 'USD')),                                              # E120, stage 1
    'makuutu': dict(kind='studied', region='ROW', deposit='ionic_lree',
                    shares=dict(NdPr='E259', Dy='E260', Tb='E261'), cap='E254', start=None,
                    capex=('E255', 'USD'), opex=('E256', 'USD')),                          # E262
    'browns_range': dict(kind='studied', region='ALLY', deposit='ionic_hree', shares=dict(Dy='E57', Tb='E58'),
                         cap='E52', start='E59', capex=('E53', 'AUD'), opex=('E54', 'AUD')),   # E60
    'yangibana': dict(kind='studied', region='ALLY', deposit='monazite', shares=dict(NdPr='E44'),
                      cap='E41', start=None, capex=('E40', 'AUD'), opex=('E45', 'AUD')),   # E46
    'koppamurra': dict(kind='studied', region='ALLY', deposit='ionic_lree',
                       shares=dict(NdPr='E76', DyTb=('E75', 'E73')), cap='E73', start='E78',
                       capex=('E77', 'AUD'), opex=('E82', 'USD')),                         # E79
    'wicheeda': dict(kind='studied', region='ALLY', deposit='bastnaesite', cap='E178', start=None,
                     capex=('E180', 'USD')),                                               # E182
}
# Separation plants committed after 2024 {name: (region, capacity row in t REO fed a year, start row, total)}:
# total True where the row is the region's whole capacity (Mountain Pass), else an addition. Their capacity is there
# from their first year (each before 2028, inside separation's five-year lead). Lynas's and Energy Fuels' heavy
# rare-earth circuits are not added: the model separates every oxide of a deposit together.
SEP_PROJECTS = {'eneabba': ('ALLY', 'E22', 'E20', False),           # construction (E19)
                'mountain_pass': ('US', 'E92', 'E92', True),        # ramping to 20 kt of separated REO by 2027
                'louisiana_smc': ('US', 'E152', 'E153', False)}     # Ucore, line 1, construction (E155)
# Existing mines may expand by this share of their 2024 capacity (the battery horizon's EXPANSION share, 0.5); more
# comes only from named projects and greenfield mines. Myanmar's are held at their 2024 output (supply from a conflict
# zone, not a price response; network(policy={'mmr': ...}) cuts it).
EXPAND_SHARE = 0.5
# Greenfield mines beyond the named projects (deposits 'new_<ore type>'): wherever an ore type is mined or a project
# would mine it, outside China and Myanmar (whose output is a quota and a conflict zone's), at the median capital and
# operating cost of its ore type's studied projects (of all studied projects where none is of the type: bastnaesite's
# operating cost), after the region's mine lead, with the median of its ore type's projects' oxide
# shares (the ore type's own where no project gives them). Not Bayan Obo's or Mt Weld's, which are single deposits.
GREENFIELD_TYPES = ('monazite', 'bastnaesite', 'ionic_lree', 'ionic_hree')
# Greenfield mines get dearer the more are built. The studied projects, in order of all-in cost (operating cost plus
# capital annualised by the battery horizon's CRF, USD per kg REO), trace a cost curve A x Q^b over their cumulative
# capacity Q (greenfield_curve(): b fitted in logs across the projects, each at the middle of its own capacity). Past
# them, greenfield output g in a year, every ore type and region together, adds P x (((Qn + g) / Qn)^b - 1) per kg
# to each greenfield mine's own cost (Qn the studied projects' capacity, P their median all-in cost): the next mine
# costs what the curve says the next study would. In blocks of GF_STEP x Qn, GF_BLOCKS of them, then open.
GF_STEP, GF_BLOCKS = 0.1, 50
# Magnet demand in projected years (forward(magnet_curves=True)) sits on a demand curve, as the battery horizon's end
# uses do: IEA's outlook quantity is taken at the observed years' magnet price (the backcast's, by grade and region,
# the mean of 2023 and 2024), more at a lower price and less at a higher one, with the short-run price elasticity of
# demand for the magnet elements, the unweighted mean of Shojaeddini et al. 2025's Nd, Pr, Dy and Tb (C450, C452, C454,
# C456: -0.07, -0.14, -0.11, -0.18; -0.125), as the IMF's WP/2026/072 averages the same four (C480, which prints
# -0.15). Short run, one year, because each year's curve answers that year's price alone, with no lag; the long-run
# values (C451, C453, C455, C457, mean -0.59) would answer a lasting price and cut 2040's demand by a third. With a
# fixed demand and a shortage penalty (5x China's cost) instead, demand went unmet once greenfield costs rose past the
# penalty, and the last year, which may leave none unmet, built for the whole horizon's shortfall.
MAGNET_ELASTICITY_ROWS = ('C450', 'C452', 'C454', 'C456')
# Oxide stocks carried between projected years (network(carry=True), forward()'s default): anyone may hold separated
# oxides from one year to the next, at a cost a year of the cost of capital (the battery horizon's RATE, 8%, the rate
# that annualises capex) on the oxide's observed price (the mean of 2023 and 2024, PRICE_ROWS); storing a compact
# oxide costs little beyond the money tied up, and nothing is added for it. Without stocks, each year's prices answered
# that year alone: in the three years before new mines could open (2025-2027), Dy and Tb ran short and, mined together
# with NdPr, took all the mines' cost, so NdPr fell to 10 USD per kg in 2027 and Dy rose to 1,929. Stocks are held
# with perfect foresight, so they are an upper bound on what holders would do; none is held at the start and the last
# year may draw them all (nothing is worth anything after it).
CARRY_STAGES = ['separate']
# Dy for Tb in magnets: 1 kg of Tb gives the coercivity of TB_PER_DY kg of Dy, by grain-boundary diffusion at 0.4 wt%
# (Durgun et al. 2025, doi:10.1002/adem.202501145, p.3: 568 against 348 kA/m; the ratio is ours). network(substitute=
# True) adds two alloy routes per grade beside the published mix: Tb in place of the Dy, and Dy in place of the Tb, the
# rest NdPr, from the first projected year.
TB_PER_DY = 568.0 / 348.0
# How far and how fast magnets switch (network(substitute=True)). Smith 2018 (PhD thesis, Ch. 3) asked magnet experts
# for a reference magnet's Tb content five years after a sustained change in Tb's price, Dy fixed at $250/kg (C484-C490):
# about 0 at a Tb/Dy price ratio of 2.2, 0.3 wt% at 1.65, 1.4 at 1.1 and 2.2 at 0.55, of about 3.2 wt% heavy rare earth
# (read as the share of a grade's alloy switched, 1:1 by weight). Each route gets that curve as a cost curve on the
# share of each grade's alloy it makes (substitution_blocks(): a block switches once the price ratio passes the point
# that ends it, priced at the reference Dy price), mirrored about TB_PER_DY for Tb replaced by Dy, which the elicitation
# did not ask. And switching is a build-up, as a plant would be: each route's share may grow by at most a rate a
# year (substitution()'s): the first block of the curve (0.3/3.2, what switches by a ratio of 1.65) over the
# elicitation's five years (1.9% a year). Without the build-up, magnets switched at once and held Tb at about 1.4
# times Dy's price in every year, against 2.1-5.4 in USGS's prices for 2016-2025 while China's Tb/Dy output stayed at
# 0.16-0.18 in 2020-2025 (B128-B139). With it, Tb is dear while magnets switch (2025-2027) and returns to about 1.4 times Dy once
# they have; the near years are dearer than 2025's observed price (no stocks are held at the start).
SUB_POINTS = (('C484', 550.0), ('C485', 413.0), ('C486', 275.0), ('C487', 138.0))   # (row, the Tb price asked)
SUB_DY_PRICE, SUB_HRE, SUB_HORIZON = 'C488', 'C489', 'C490'


def substitution(c=None):
    """dict(points=[(Tb/Dy price ratio, share of a grade's alloy switched)], p_ref (USD/kg Dy), rate (share a year)),
    from Smith 2018's elicitation (TB_PER_DY's notes)."""
    c = _read("demand.csv") if c is None else c
    p_ref, hre = _num(c, SUB_DY_PRICE), _num(c, SUB_HRE)
    pts = [(tb / p_ref, _num(c, i) / hre) for i, tb in SUB_POINTS]
    return dict(points=pts, p_ref=p_ref, rate=pts[1][1] / _num(c, SUB_HORIZON))


def substitution_blocks(sub, content, route):
    """[(share of the grade's alloy, USD per kg alloy)] for one route: block k is the share switched between two
    of the elicited points, at the saving that makes switching worth it at the ratio midway between them: per kg of
    alloy, the displaced metal's content times the reference Dy price times (1 - ratio / TB_PER_DY) for Tb in place
    of Dy, or (TB_PER_DY^2 / ratio - TB_PER_DY) for Dy in place of Tb (the mirror). Beyond the last point, none."""
    R_, out = TB_PER_DY, []
    for (r0, s0), (r1, s1) in zip(sub["points"], sub["points"][1:]):
        rm = (r0 + r1) / 2
        f = (1 - rm / R_) if route == 'tb_for_dy' else (R_ * R_ / rm - R_)
        out.append((s1 - s0, content * sub["p_ref"] * max(0.0, f)))
    out.append((None, 1e4))
    return out


def _read(name):
    return pd.read_csv(DATA / name, dtype=str, keep_default_na=False)


def _num(df, i):
    """The standardised value of row i (a number)."""
    return float(df.loc[df.id == i, "value_std"].iloc[0])


def distributions(a=None):
    """{deposit: {oxide good: share of TREO}} from mining.csv. Element-basis samples (the ionic clays) are turned into
    oxide mass by OXIDE and renormalised; 'REO_other' is what NdPr, Dy, Tb, La and Ce leave. Mountain Pass gives no Dy or
    Tb (its heavy REO and Y together are 0.8%, A-rows' grade-class check), so both are zero there."""
    a = _read("mining.csv") if a is None else a
    out = {}
    for d, route in ROUTE.items():
        s = a[(a.basis == "share") & (a.route == route)]
        v = {g.replace("other (", "").rstrip(")"): float(x) for g, x in zip(s.good, s.value_std)}
        if "element" in s.unit_std.iloc[0]:
            v = {e: x / OXIDE[e] for e, x in v.items()}
        tot = sum(v.values())
        sh = {e: x / tot for e, x in v.items()}
        g = {'NdPr': sh.get('Nd', 0) + sh.get('Pr', 0), 'Dy': sh.get('Dy', 0.0), 'Tb': sh.get('Tb', 0.0),
             'La': sh.get('La', 0.0), 'Ce': sh.get('Ce', 0.0)}
        g['REO_other'] = 1.0 - sum(g.values())
        out[d] = g
    return out


def load():
    """The inputs, from data/ree_2023_2024/:

    mine {(deposit, region, year): kt REO}: USGS mine production (MCS 2025 for 2023, its 2026 revisions for 2024),
      by model region; China's split between Bayan Obo and the ionic clays by its quotas (A89/A90, A100/A101).
    crack_obs, sep_obs {(region, year): kt REO}: observed cracking and separation. Separation: Lynas in Malaysia
      (B11, B10, separated output over SEP_RECOVERY), India (B47, 2022, both years), MP at Mountain Pass (B27, B28),
      Silmet in Estonia (B39, a capacity); China the rest of what is mined and cracked. Cracking where separation
      is, except Myanmar, whose ionic clays are leached in place and leave as mixed carbonate (its whole output).
    metal_share, magnet_share {(region, year): share}: China 90% of metal (B50, 2020, both years: GAPS.md item 3),
      Vietnam's capacity for ROW (B58), allies the rest; sintered magnets China 92%, allies 7%, ROW 1% (2023, B63-B65)
      and 94%, 5%, 1% (2024, B60, B62, the remainder).
    magnets {source: {(grade, year): kt REE in the magnets made}} and direct {source: {(oxide, year): kt}}. Both
      sources are read as REE going INTO magnet making (gross of the swarf, which comes back through separation), so
      magnets made are that times (1 - magnet loss). That reading is the only one in which 2023-2024's mined NdPr
      (USGS ore, the deposits' distributions and the recoveries) covers demand, as falling prices say it did (NdPr
      oxide USD 75 then 55 per kg; MP realised 51): Iluka's NdPr then needs 47 kt of primary NdPr metal against 56-59
      kt supplied, the surplus going to stocks; read as magnet content it needs 70, and IEA's figure 71-94 in every
      reading (scripts/ree_check.py; CHANGELOG). 'iluka' (DEMAND_SOURCE): the consultants' average of NdPr oxide by
      sector (Adamas, Project Blue, Wood Mackenzie; C278/C281/C284, 2024, both years), all of it magnet uses (its
      'other' is automotive, electronics, tools, appliances, robotics), so no direct NdPr. 'iea': IEA's Nd+Pr+Dy+Tb
      by end use (C8/C15/C22, C43/C50/C57), EV and wind wholly magnets, and the rest of magnets so that they are
      IEA_MAGNET_SHARE (60%) of the total; the other 40% is NdPr's direct use. La, Ce and REO_other's direct uses,
      either source: IEA's 194 kt of all REE in 2024 (C268) by NRCan's element shares (C433-C438), REO_other less
      the Dy and Tb in magnets, both years (a PLACEHOLDER for 2023).
    split {grade: {metal: share of REE in the magnet}}: EV and wind from the IEA explorer's 2025 element split
      (C106, C134, C162, C190; C110, C138, C166, C194); other uses NdPr with Iluka's Dy+Tb per NdPr (C290/C287),
      divided as EV's (GAPS.md item 8).
    costs_reg {(stage, region, year): USD per kg REO}: China's cracking and separation (and Myanmar's cracking, the
      same ionic-clay leaching by the same operators), replacing costs()' Lynas-based figure there (GAPS.md item 6,
      'China's costs inferred from prices'): what Mountain Pass concentrate was worth as oxides at the observed prices
      (its distribution and recoveries) less what China paid for it (MP_CONCENTRATE, MP's realised price, sold
      mainly to Shenghe), so a separator buying it broke even: the mean over the observed years (2023 4.3, 2024 4.0:
      4.2 USD per kg REO fed, against Lynas's 5.6 to 6.1; an upper bound: any freight or Chinese tariff paid on top
      lowers it), the same in every year.
    sep_cap_chn {year: kt REO}: China's separation capacity: its separation quota (SEP_QUOTA, an input announced in
      advance) times the ratio of what it separated to its quota, averaged over the observed years.
    oxide_price {(oxide, year): USD per kg}: PRICE_ROWS. made_obs {(oxide, year): kt}: what the observed mining makes
      of each oxide (mine x cracking recovery x SEP_RECOVERY x the deposit's distribution).
    stock {source: {(oxide, year): kt}}: for every oxide but REO_other, what the observed mining makes beyond the
      observed use (NdPr, Dy, Tb: the magnets' content, less what swarf recycling returns, plus NdPr's direct use; La
      and Ce: their direct use); negative where the source's use exceeds it (IEA's NdPr). Those years' prices say the
      surplus was bought, by stockpiles (China's state reserve among them) and uses the demand figures miss, at the
      observed price, not thrown away; network(stock=True) gives it buyers on a demand curve (STOCK_ELASTICITY)
      through the observed years' mean surplus and mean price (stock_anchor), the same curve in every year, so each
      oxide carries its share of the joint mining and separation cost.
    """
    a, b, c, d = _read("mining.csv"), _read("midstream.csv"), _read("demand.csv"), _read("costs_prices_policy.csv")
    reg = {}
    for y, ed in ((2023, "2025"), (2024, "2026")):
        p = a[(a.stage == "ree_mine") & (a.basis == "production") & (a.year == str(y))
              & a.source_title.str.startswith(f"USGS Mineral Commodity Summaries {ed}") & a.region.isin(REGIONS)]
        for r, v in zip(p.region, p.value_std):
            reg[r, y] = reg.get((r, y), 0.0) + float(v) / 1000
    quota = {2023: (_num(a, 'A89'), _num(a, 'A90')), 2024: (_num(a, 'A100'), _num(a, 'A101'))}
    mine = {}
    for y in YEARS:
        rock, ionic = quota[y]
        chn = reg.get(('CHN', y), 0.0)
        mine['bayan_obo', 'CHN', y] = chn * rock / (rock + ionic)
        mine['ionic_hree', 'CHN', y] = chn * ionic / (rock + ionic) * IONIC_HREE_SHARE
        mine['ionic_lree', 'CHN', y] = chn * ionic / (rock + ionic) * (1 - IONIC_HREE_SHARE)
        mine['bastnaesite', 'US', y] = reg.get(('US', y), 0.0)
        mine['ionic_hree', 'MMR', y] = reg.get(('MMR', y), 0.0)
        mine['mtweld', 'ALLY', y] = reg.get(('ALLY', y), 0.0)
        mine['monazite', 'ROW', y] = reg.get(('ROW', y), 0.0)
    dist = distributions(a)
    rec = {k: _num(a, i) / 100 for k, i in CRACK_RECOVERY.items()}
    sep_rec = _num(a, SEP_RECOVERY) / 100
    cracked = {y: sum(v * rec[k[0]] for k, v in mine.items() if k[2] == y) for y in YEARS}
    sep = {('ROW', 2023): _num(b, 'B11') / 1000 / sep_rec + _num(b, 'B47') / 1000,
           ('ROW', 2024): _num(b, 'B10') / 1000 / sep_rec + _num(b, 'B47') / 1000,
           ('US', 2023): _num(b, 'B27') / 1000, ('US', 2024): _num(b, 'B28') / 1000,
           ('ALLY', 2023): _num(b, 'B39') / 1000, ('ALLY', 2024): _num(b, 'B39') / 1000}
    for y in YEARS:
        sep['MMR', y] = 0.0
        sep['CHN', y] = cracked[y] - sum(sep[r, y] for r in ('US', 'ALLY', 'ROW'))
    crack = dict(sep)
    for y in YEARS:
        crack['MMR', y] = mine['ionic_hree', 'MMR', y] * rec['ionic_hree']
        crack['CHN', y] = sep['CHN', y] - crack['MMR', y]
    split = {}
    for g, ids in (('ev', ('C106', 'C134', 'C162', 'C190')), ('wind', ('C110', 'C138', 'C166', 'C194'))):
        nd, pr, dy, tb = (_num(c, i) for i in ids)
        t = nd + pr + dy + tb
        split[g] = {'NdPr': (nd + pr) / t, 'Dy': dy / t, 'Tb': tb / t}
    ndpr_el = OXIDE['Nd'] * 0.87 + OXIDE['Pr'] * 0.13     # NdPr oxide to metal at the explorer's Nd:Pr (about 87:13)
    hv = _num(c, 'C290') / _num(c, 'C287')                # Dy+Tb oxide per NdPr oxide, whole market (Iluka)
    hv_el = hv * (OXIDE['Dy'] * 0.8 + OXIDE['Tb'] * 0.2) / ndpr_el
    ev_dt = split['ev']['Dy'] / (split['ev']['Dy'] + split['ev']['Tb'])
    split['other'] = {'NdPr': 1 / (1 + hv_el), 'Dy': hv_el * ev_dt / (1 + hv_el), 'Tb': hv_el * (1 - ev_dt) / (1 + hv_el)}
    iea = {2023: dict(ev='C8', wind='C15', other='C22'), 2024: dict(ev='C43', wind='C50', other='C57')}
    iluka = dict(ev='C278', wind='C281', other='C284')
    loss, msh = _num(b, MAGNET_LOSS), _num(c, IEA_MAGNET_SHARE)
    into = {'iluka': {(g, y): _num(c, iluka[g]) / 1000 * ndpr_el / split[g]['NdPr'] for g in GRADES for y in YEARS},
            'iea': {}}
    ieatot = {}
    for y in YEARS:
        e = {g: _num(c, iea[y][g]) / 1000 for g in GRADES}
        ieatot[y] = sum(e.values())
        into['iea'].update({('ev', y): e['ev'], ('wind', y): e['wind'],
                            ('other', y): msh * ieatot[y] - e['ev'] - e['wind']})
    magnets = {s: {k: v * (1 - loss) for k, v in d.items()} for s, d in into.items()}
    tot = _num(c, 'C268') / 1000                          # kt REE, all uses, 2024
    el = {'NdPr': _num(c, 'C433') + _num(c, 'C436'), 'Ce': _num(c, 'C434'), 'La': _num(c, 'C435'),
          'other': _num(c, 'C437') + _num(c, 'C438')}
    chn = _num(c, CHINA_DEMAND_SHARE)
    rshare = {'CHN': chn, 'US': (1 - chn) / 3, 'ALLY': (1 - chn) / 3, 'ROW': (1 - chn) / 3, 'MMR': 0.0}
    direct = {'iea': {}, 'iluka': {}}
    for y in YEARS:
        used = {m: sum(into['iea'][g, y] * split[g][m] for g in GRADES) for m in METALS}
        for s in direct:
            direct[s]['La', y] = tot * el['La'] / OXIDE['La']
            direct[s]['Ce', y] = tot * el['Ce'] / OXIDE['Ce']
            direct[s]['REO_other', y] = max(0.0, tot * el['other'] - used['Dy'] - used['Tb']) / OXIDE['Y']
        direct['iluka']['NdPr', y] = 0.0
        direct['iea']['NdPr', y] = (1 - msh) * ieatot[y] * split['other']['NdPr'] / ndpr_el
    rr = _num(b, RECYCLE_RECOVERY)
    made_obs = {(o, y): sum(v * rec[k[0]] * sep_rec * dist[k[0]][o] for k, v in mine.items() if k[2] == y)
                for o in OXIDES for y in YEARS}
    stock = {}
    for s in into:
        for y in YEARS:
            need = {m: sum(into[s][g, y] * split[g][m] for g in GRADES) * (1 - loss * rr)
                    / (ndpr_el if m == 'NdPr' else OXIDE[m]) for m in METALS}
            need.update(La=direct[s]['La', y], Ce=direct[s]['Ce', y])
            need['NdPr'] += direct[s]['NdPr', y]
            stock.setdefault(s, {}).update({(o, y): made_obs[o, y] - need[o] for o in OXIDES[:-1]})
    price = {k: _num(d, i) for k, i in PRICE_ROWS.items()}
    costs_reg = {}                                        # China's crack and separation, from what it paid for ore
    cs = sum(rec['bastnaesite'] * sep_rec * sum(dist['bastnaesite'][o] * price.get((o, y), 0.0) for o in OXIDES)
             - _num(d, MP_CONCENTRATE[y]) for y in YEARS) / len(YEARS)
    for y in YEARS:                                       # the observed years' mean, in every year
        for r in ('CHN', 'MMR'):
            costs_reg['crack', r, y] = cs * CRACK_SHARE
        costs_reg['separate', 'CHN', y] = cs * (1 - CRACK_SHARE)
    sq = {y: _num(b, i) for y, i in SEP_QUOTA.items()}
    k = sum(sep['CHN', y] / sq[y] for y in YEARS) / len(YEARS)
    sep_cap_chn = {y: k * sq[y] for y in YEARS}
    shares = dict(metal={}, magnet={})
    for y in YEARS:
        row_metal = _num(b, 'B58') / 1000                 # Vietnam's capacity, kt
        shares['metal'].update({('CHN', y): _num(b, 'B50'), ('ROW', y): row_metal, ('US', y): 0.0, ('MMR', y): 0.0})
    mag = {2023: (_num(b, 'B63'), _num(b, 'B64'), _num(b, 'B65')),
           2024: (_num(b, 'B60'), _num(b, 'B62'), 1 - _num(b, 'B60') - _num(b, 'B62'))}
    for y, (cn, al, rw) in mag.items():
        shares['magnet'].update({('CHN', y): cn, ('ALLY', y): al, ('ROW', y): rw, ('US', y): 0.0, ('MMR', y): 0.0})
    anchor = {s: {o: (sum(stock[s][o, y] for y in YEARS) / len(YEARS), sum(price[o, y] for y in YEARS) / len(YEARS))
                  for o in OXIDES[:-1]} for s in stock}
    proj, sepp = projects(dist=dist)
    gfc = greenfield_curve(proj)
    return dict(mine=mine, dist=dist, crack_rec=rec, sep_rec=sep_rec, crack_obs=crack, sep_obs=sep, shares=shares,
                projects=proj, sep_projects=sepp, gf_curve=gfc, substitution=substitution(c),
                magnets=magnets, direct=direct, rshare=rshare, split=split, ndpr_el=ndpr_el,
                magnet_loss=loss, into=into, recycle_rec=rr, costs=costs(d, a), made_obs=made_obs, stock=stock,
                stock_anchor=anchor, oxide_price=price, costs_reg=costs_reg, sep_cap_chn=sep_cap_chn,
                capex=capex(d, c, a), mine_reg=reg,
                magnet_elasticity=sum(_num(c, i) for i in MAGNET_ELASTICITY_ROWS) / len(MAGNET_ELASTICITY_ROWS))


def projects(e=None, dist=None):
    """({name: dict(kind, region, deposit, cap kt REO a year, start, capex USD per kg a year, opex USD per kg REO,
    dist {oxide: share of TREO})}, {name: dict(region, cap kt REO fed, start, total)}) from projects.csv (PROJECTS,
    SEP_PROJECTS). A project with no operating cost takes the median of the studied projects of its ore type (of all
    studied projects where none is of its type). 'new_<ore type>': the greenfield mines (GREENFIELD_TYPES), at the same
    medians, region and capacity None."""
    e = _read("projects.csv") if e is None else e
    dist = distributions() if dist is None else dist
    fx = {'USD': 1.0, 'AUD': AUD_USD, 'CAD': CAD_USD}

    def row(i):
        r = e[e.id == i]
        if len(r) != 1:
            raise KeyError(f"projects.csv: no single row {i}")
        return r.iloc[0]

    def start(i):
        r = row(i)
        return int(float(r.value_std)) if r.basis == 'start_year' else int(r.year)

    def cap(c):
        if isinstance(c, str):
            return _num(e, c) / 1000
        a, b = c                                          # '*row': times a grade; 'row': over a share of TREO
        return _num(e, a) * (_num(e, b[1:]) if b.startswith('*') else 1.0 / _num(e, b)) / 1000
    def share(c):
        return _num(e, c) if isinstance(c, str) else _num(e, c[0]) / _num(e, c[1])

    def pdist(t, sh):                                     # the ore type's distribution, the published shares in it
        d0 = dist[t]
        got = {o: share(c) for o, c in sh.items() if o != 'DyTb'}
        if 'DyTb' in sh:
            dt = share(sh['DyTb'])
            got.update(Dy=dt * d0['Dy'] / (d0['Dy'] + d0['Tb']), Tb=dt * d0['Tb'] / (d0['Dy'] + d0['Tb']))
        rest = [o for o in OXIDES if o not in got]
        left = 1.0 - sum(got.values())
        if left <= 0:
            raise ValueError(f"projects.csv: NdPr, Dy and Tb shares of {t} sum past 1")
        tot = sum(d0[o] for o in rest)
        return {**got, **{o: d0[o] * left / tot for o in rest}}
    out = {}
    for n, P in PROJECTS.items():
        if any(fx[v[1]] is None for v in (P.get('capex'), P.get('opex')) if v):
            continue                                       # a currency with no rate
        k = cap(P['cap'])
        out[n] = dict(kind=P['kind'], region=P['region'], deposit=P['deposit'], cap=k,
                      start=start(P['start']) if P['start'] else None,
                      capex=(_num(e, P['capex'][0]) * fx[P['capex'][1]] / k if P.get('capex') else 0.0),   # M USD per kt
                      opex=(_num(e, P['opex'][0]) * fx[P['opex'][1]] if P.get('opex') else None),
                      dist=pdist(P['deposit'], P.get('shares', {})))
    def median(t, k):                                     # the studied projects' median, of the ore type where any
        vs = [v[k] for v in out.values() if v['kind'] == 'studied' and v[k] is not None]
        own = [v[k] for v in out.values() if v['kind'] == 'studied' and v[k] is not None and v['deposit'] == t]
        return float(np.median(own or vs))
    for v in out.values():
        if v['opex'] is None:
            v['opex'] = median(v['deposit'], 'opex')
    for t in GREENFIELD_TYPES:
        ds = [v['dist'] for n, v in out.items() if v['deposit'] == t and PROJECTS[n].get('shares')]
        gd = {o: float(np.median([d[o] for d in ds])) for o in OXIDES} if ds else dict(dist[t])
        gd = {o: v / sum(gd.values()) for o, v in gd.items()}
        out[f"new_{t}"] = dict(kind='greenfield', region=None, deposit=t, cap=None, start=None, dist=gd,
                               capex=median(t, 'capex'), opex=median(t, 'opex'))
    sepp = {n: dict(region=r, cap=_num(e, c) / 1000, start=start(t), total=tot)
            for n, (r, c, t, tot) in SEP_PROJECTS.items()}
    return out, sepp


def greenfield_curve(proj, crf=None):
    """dict(b, Qn, P, blocks): the studied projects' cost curve (GREENFIELD_TYPES' notes): b, the slope of log
    all-in cost on log cumulative capacity; Qn, their capacity, kt REO a year; P, their median all-in cost, USD per kg
    REO; blocks, [(size, adder)] for build()'s cost_curve on greenfield output."""
    if crf is None:
        from .horizon import CRF as crf
    st = sorted((v['opex'] + v['capex'] * crf, v['cap']) for v in proj.values() if v['kind'] == 'studied')
    cost = np.array([c for c, _ in st])
    size = np.array([k for _, k in st])
    mid = np.cumsum(size) - size / 2
    b = float(np.polyfit(np.log(mid), np.log(cost), 1)[0])
    Qn, P = float(size.sum()), float(np.median(cost))
    step = GF_STEP * Qn
    blocks = [(step, P * (((Qn + (k + 0.5) * step) / Qn) ** b - 1)) for k in range(GF_BLOCKS)]
    blocks.append((None, P * (((Qn + GF_BLOCKS * step) / Qn) ** b - 1)))
    return dict(b=b, Qn=Qn, P=P, blocks=blocks)


def greenfield_where():
    """{deposit: regions} where a greenfield mine of that ore type may be built: where it was mined in 2024 or a
    named project would mine it, outside China and Myanmar."""
    w = {d: [r for r in _where(('ree_mine', d)) if r not in ('CHN', 'MMR')] for d in GREENFIELD_TYPES}
    for P in PROJECTS.values():
        if P['region'] not in w[P['deposit']]:
            w[P['deposit']].append(P['region'])
    return w


def costs(d=None, a=None):
    """{(stage, year): USD per kg made} for the observed years (costs_prices_policy.csv), the same in every region:
    mine D38 (Mountain Pass 2023, both years: no 2024 figure); crack and separate: Lynas's cost of sales per kg REO
    sold in each year (D39, D40), per kg of Mt Weld REO fed (times NdPr's recovered share of the feed over its share of
    what Lynas sold, LYNAS_NDPR_SALES: Lynas sells about 0.46 kg per kg fed, having cut La and Ce), less the mining
    cost, x CRACK_SHARE and its complement, per kg REO fed; metal D46 + D47 + D48
    (DOE's electrowinning: graphite, maintenance, power), per kg metal; alloy and magnet none (no source)."""
    d = _read("costs_prices_policy.csv") if d is None else d
    a = _read("mining.csv") if a is None else a
    mine = _num(d, 'D38')
    fed = distributions(a)['mtweld']['NdPr'] * _num(a, SEP_RECOVERY) / 100 / LYNAS_NDPR_SALES   # kg sold per kg fed
    out = {}
    for y, i in ((2023, 'D39'), (2024, 'D40')):          # each year's reported cost, an input
        cs = _num(d, i) * fed - mine
        out.update({('ree_mine', y): mine, ('crack', y): cs * CRACK_SHARE, ('separate', y): cs * (1 - CRACK_SHARE),
                    ('metal', y): _num(d, 'D46') + _num(d, 'D47') + _num(d, 'D48'),
                    ('alloy', y): 0.0, ('magnet', y): 0.0, ('use', y): 0.0})
    return out


def capex(d=None, c=None, a=None):
    """{(stage, region): USD per kg a year of capacity, in the stage's units} (the notes above LEAD)."""
    d = _read("costs_prices_policy.csv") if d is None else d
    c = _read("demand.csv") if c is None else c
    a = _read("mining.csv") if a is None else a
    cs = _num(d, 'D55') / 1000                            # USD per kg TREO a year, crack and separate
    ndpr_mtw = distributions(a)['monazite']['NdPr']
    mine = max(0.0, _num(d, 'D63') / 1000 * ndpr_mtw - cs)
    ree_in_magnet = sum(_num(c, i) for i in ('C310', 'C311', 'C312', 'C313', 'C314', 'C315', 'C316', 'C317')) / 2
    us, ally = _num(d, 'D59') / 1000 / ree_in_magnet, _num(d, 'D65') / 1000 / ree_in_magnet
    mag = {'US': us, 'ALLY': ally, 'ROW': ally, 'CHN': ally * _num(d, 'D69'), 'MMR': ally}
    out = {}
    for r in REGIONS:
        out.update({('ree_mine', r): mine, ('crack', r): cs * CRACK_SHARE, ('separate', r): cs * (1 - CRACK_SHARE),
                    ('metal', r): _num(d, 'D68') / 1000, ('alloy', r): 0.0, ('magnet', r): mag[r], ('use', r): 0.0})
    return out


def sets(dist, sep_rec, split, ndpr_el, recycle_rec, substitute=False, deposits=None):
    """The network's sets. Separation makes NdPr from each deposit's cracked concentrate, the other oxides its
    co-products; the separation node's output is NdPr, and pools() put a region's separation on one REO basis.
    substitute: add the Dy-for-Tb alloy routes (TB_PER_DY). deposits: DEPOSITS, or more (network(projects=))."""
    DEP = list(deposits or DEPOSITS)
    out_t = {'ree_mine': DEP, 'crack': [f"mrec_{d}" for d in DEP], 'separate': list(OXIDES),
             'metal': list(METALS), 'alloy': list(GRADES), 'magnet': list(GRADES), 'use': list(DIRECT),
             'scrap': list(GRADES)}
    procs, recipe, coprod = [], {}, {}

    def add(p, r):
        procs.append(p); recipe[p] = r
    for d in DEP:
        add(('ree_mine', d), {})
    for d in DEP:
        add(('crack', d, f"mrec_{d}"), {('ree_mine', d): 1.0})
    for d in DEP:
        y = dist[d]['NdPr'] * sep_rec                     # kt NdPr oxide per kt REO fed
        p = ('separate', f"mrec_{d}", 'NdPr')
        add(p, {('crack', f"mrec_{d}"): y})
        coprod[p] = {('separate', o): dist[d][o] / dist[d]['NdPr'] for o in OXIDES[1:] if dist[d][o] > 0}
    for g in GRADES:                                      # swarf to oxides, per kt REE of scrap
        p = ('separate', f"swarf_{g}", 'NdPr')
        add(p, {('scrap', g): split[g]['NdPr'] * recycle_rec / ndpr_el})
        coprod[p] = {('separate', m): split[g][m] / split[g]['NdPr'] * ndpr_el / OXIDE[m] for m in ('Dy', 'Tb')}
    for m in METALS:
        add(('metal', m, m), {('separate', m): ndpr_el if m == 'NdPr' else OXIDE[m]})
    for g in GRADES:
        add(('alloy', 'metals', g), {('metal', m): 1.0 / split[g][m] for m in METALS if split[g][m] > 0})
        if substitute:                                    # same coercivity, the mass made up with NdPr
            sh = split[g]
            for name, mix in (('tb_for_dy', {'NdPr': sh['NdPr'] + sh['Dy'] * (1 - 1 / TB_PER_DY), 'Dy': 0.0,
                                             'Tb': sh['Tb'] + sh['Dy'] / TB_PER_DY}),
                              ('dy_for_tb', {'NdPr': sh['NdPr'] - sh['Tb'] * (TB_PER_DY - 1),
                                             'Dy': sh['Dy'] + sh['Tb'] * TB_PER_DY, 'Tb': 0.0})):
                add(('alloy', name, g), {('metal', m): 1.0 / mix[m] for m in METALS if mix[m] > 0})
    for g in GRADES:
        add(('magnet', g, g), {('alloy', g): 1.0})
    for o in DIRECT:
        add(('use', o, o), {('separate', o): 1.0})
    for o in OXIDES[1:]:                                  # co-product goods are traded on their makers' arcs, and
        add(('separate', 'trade', o), {})                 # have none: a trade-only process gives them arcs
    goods = [(s, g) for s in STAGES for g in out_t[s]]
    mineral_of = {g: (g[1] if g[0] in ('separate', 'metal') else None) for g in goods}
    units = {g: ('kt REO' if g[0] in ('ree_mine', 'crack') else 'kt oxide' if g[0] == 'separate'
                 else 'kt metal' if g[0] == 'metal' else 'kt oxide' if g[0] == 'use' else 'kt REE') for g in goods}
    return dict(minerals=list(OXIDES), stages=list(STAGES), goods=goods, mineral_of=mineral_of, processes=procs,
                recipe=recipe, out_t=out_t, units=units, max_cap={s: 1e12 for s in STAGES},
                init_capacity={s: 0.0 for s in STAGES}, init_active=1, max_new_units=0,
                short_stages=('magnet', 'separate'), value_alone=(), short_gwh={}, coproducts=coprod,
                scrap={'magnet': 'scrap'}, no_trade=('scrap', 'use'),
                dispose=[('separate', o) for o in OXIDES] + [('scrap', g) for g in GRADES],
                trade_only=[('separate', 'trade', o) for o in OXIDES[1:]])


def _where(p):
    """The regions where process p can have capacity (None: every region but Myanmar)."""
    s = p[0]
    if s == 'ree_mine' and p[1].startswith('new_'):      # a greenfield mine, or a named project
        return greenfield_where()[p[1][4:]]
    if s == 'ree_mine' and p[1] in PROJECTS:
        return [PROJECTS[p[1]]['region']]
    if s == 'ree_mine':
        return {'bastnaesite': ['US'], 'bayan_obo': ['CHN'], 'monazite': ['ROW'], 'mtweld': ['ALLY'],
                'ionic_hree': ['CHN', 'MMR'], 'ionic_lree': ['CHN']}[p[1]]
    if s == 'crack':
        return [r for r in REGIONS if r != 'MMR'] + (['MMR'] if p[1] == 'ionic_hree' else [])
    return [r for r in REGIONS if r != 'MMR']


def network(inputs, years=None, demand_source=DEMAND_SOURCE, capex=None, crf=None, lead=None,
            demand=None, policy=None, pad=False, headroom=HEADROOM, stock=True, projects=False, substitute=False,
            magnet_curve=None, carry=False):
    """(net, params, build options) for build() from the inputs (load()).

    years: YEARS and any after them; later years take 2024's costs and capacity, which grows only by building
      (capex). demand_source: 'iluka' (DEMAND_SOURCE) or 'iea' for the observed years' demand (load()).
    capex: {(stage, region): USD per kg a year} (capex()), with crf; None builds nothing. lead: {stage: years or
      {region: years}} over LEAD and the mine leads.
    demand: {(good, region, year): units} replacing the projected years' demand (forward() makes it).
    policy: {'china_mine_quota': kt REO a year (China's mines' ceiling in projected years), 'mmr': {year: share of
      Myanmar's 2024 output its mines may produce from that year}}; none by default.
    headroom: capacity over observed output in the observed years (HEADROOM), a stand-in where no nameplate is
      published. None where the ceiling is a fact: China's mines are held to their quotas (USGS reports China's
      output as the quota) and Myanmar's to its recorded output (supply from a conflict zone, not a price response);
      China's separation to its quota-scaled capacity (load()'s sep_cap_chn: the quota covers domestic ore, and
      imported ore is separated outside it).
    stock: give each oxide's surplus buyers on a demand curve through the observed years' mean surplus and mean price
      (load()'s stock_anchor): STOCKED in the observed years, STOCKED_LATER in later ones; or a tuple of oxides for
      every year. False leaves surplus unused at no value, as before 2026-12-07 (Dy, La and Ce's prices then about 0,
      and NdPr and Tb carried the whole joint cost).
    pad: add a year after the last with no demand, so the last real year's demand may go unmet (build() allows
      none in the horizon's last year): how a static check measures a shortfall rather than reporting infeasible.
    projects: with capex, mines grow only as named projects (PROJECTS: committed ones from their first year at no
      capital cost, studied ones built at their own), existing mines by EXPAND_SHARE of their 2024 capacity, and
      greenfield mines at their ore type's median costs, dearer the more are built (greenfield_curve()); committed
      separation plants (SEP_PROJECTS) join their
      region's capacity. False (the default): mines are built anywhere their ore type is, without limit, at capex().
    substitute: the Dy-for-Tb alloy routes (TB_PER_DY), open from the first projected year, on Smith's curve and built
      up at substitution()'s rate a year (TB_PER_DY's notes). Off by default.
    magnet_curve: {(('magnet', grade), region, year): (kt REE, USD per kg)}: that demand on a demand curve through the
      point (MAGNET_ELASTICITY_ROWS), in place of a fixed demand (forward() makes it).
    carry: oxide stocks carried between projected years (CARRY_STAGES' notes, build()'s
      stockpile). Off by default; nothing changes in the observed years.
    """
    I = inputs
    PJ = {n: P for n, P in I["projects"].items() if P['region'] or greenfield_where()[P['deposit']]} if projects else {}
    dist = {**I["dist"], **{n: P['dist'] for n, P in PJ.items()}}   # projects and greenfield mines: deposits
    crec = {**I["crack_rec"], **{n: I["crack_rec"][P['deposit']] for n, P in PJ.items()}}   # of their own
    DEP = DEPOSITS + list(PJ)
    net = sets(dist, I["sep_rec"], I["split"], I["ndpr_el"], I["recycle_rec"], substitute, DEP)
    Y = list(years or YEARS)
    if Y[:len(YEARS)] != YEARS or Y != sorted(set(Y)):
        raise ValueError(f"years: YEARS ({YEARS}) and then later years in order, got {Y}")

    def b(y):
        return y if y in YEARS else max(YEARS)
    C, CR = I["costs"], I.get("costs_reg", {})
    curve_m = {}
    net["losses"] = {('crack', d, f"mrec_{d}"): 1.0 - crec[d] for d in DEP}
    net["losses"]['magnet'] = I["magnet_loss"]
    # what each stage needs, for sizing capacity: magnet demand back through scrap to alloy and metal
    mg = I["magnets"][demand_source]
    alloy_in = {(g, y): mg[g, b(y)] / (1 - I["magnet_loss"]) for g in GRADES for y in Y}
    metal_need = {y: sum(alloy_in[g, y] * I["split"][g][m] for g in GRADES for m in METALS) for y in Y}
    init_cap, cap_max, pools = {}, {}, []
    for r in REGIONS:
        for s in STAGES[:-1]:
            nodes = [p + (r,) for p in net["processes"] if p[0] == s]
            for n in nodes:
                ok = r in _where(n[:-1])
                if s == 'ree_mine':
                    v = {y: I["mine"].get((n[1], r, y), 0.0) for y in YEARS}
                elif s == 'separate' and n[1].startswith('swarf'):
                    v = {y: OPEN / HEADROOM for y in YEARS}
                elif s == 'separate' and n[1] == 'trade':      # trade arcs only: they make nothing
                    v = {y: 0.0 for y in YEARS}
                elif s == 'use':
                    v = {y: OPEN / HEADROOM for y in YEARS}
                elif s in ('crack', 'separate'):           # a region's REO capacity, shared by its deposit routes
                    k = sum(1 for q in nodes if q[1].startswith('mrec_') or s == 'crack')
                    obs = I["crack_obs" if s == 'crack' else "sep_obs"]
                    conv = 1.0 if s == 'crack' else net["recipe"][n[:-1]][('crack', n[1])]
                    v = {y: obs.get((r, y), 0.0) * conv / k for y in YEARS}
                    if s == 'separate' and r == 'CHN':
                        v = {y: I["sep_cap_chn"][y] * conv / k for y in YEARS}
                elif s == 'metal':
                    sh = I["shares"]["metal"]
                    def mshare(y):
                        if r == 'ALLY':
                            return max(0.0, 1 - sh['CHN', y] - sh['ROW', y] / metal_need[y])
                        return sh[r, y] / metal_need[y] if r == 'ROW' else sh.get((r, y), 0.0)
                    v = {y: mshare(y) * metal_need[y] / len(nodes) for y in YEARS}
                else:                                      # alloy and magnets, by the magnet shares
                    base_n = [q for q in nodes if s != 'alloy' or q[1] == 'metals']
                    v = {y: (I["shares"]["magnet"].get((r, y), 0.0) * sum(mg[g, y] for g in GRADES)
                             * (1 / (1 - I["magnet_loss"]) if s == 'alloy' else 1.0) / len(base_n)
                             if n in base_n else 0.0) for y in YEARS}
                hr = {y: 1.0 if y in YEARS and ((r == 'CHN' and s in ('separate', 'ree_mine'))
                                                 or (r == 'MMR' and s == 'ree_mine')) else headroom for y in Y}
                init_cap[n] = {y: (hr[y] * v[b(y)] if ok else 0.0) for y in Y}
                if s == 'separate' and n[1].startswith('mrec_') and projects:   # committed separation plants
                    k = sum(1 for q in nodes if q[1].startswith('mrec_'))
                    conv = net["recipe"][n[:-1]][('crack', n[1])]
                    for P in I["sep_projects"].values():
                        if P['region'] != r:
                            continue
                        if P['start'] >= min(Y) + _lead(lead, s, r):
                            raise ValueError(f"SEP_PROJECTS: a plant starting {P['start']} is past separation's lead")
                        for y in Y:
                            if y > max(YEARS) and y >= P['start']:
                                init_cap[n][y] = (max(init_cap[n][y], P['cap'] * conv / k) if P['total']
                                                  else init_cap[n][y] + P['cap'] * conv / k)
                if not ok:
                    cap_max[n] = 0.0
                elif projects and s == 'ree_mine' and n[1] in DEPOSITS:     # brownfield room on existing mines
                    room = 0.0 if r == 'MMR' else EXPAND_SHARE         # Myanmar: held at its 2024 output
                    cap_max[n] = {y: (OPEN if y in YEARS else (1 + room) * init_cap[n][max(YEARS)]) for y in Y}
                    init_cap[n] = {y: min(v, cap_max[n][y]) for y, v in init_cap[n].items()}   # a mine lead past
                    # the observed years holds starting capacity in early projected years: within the ceiling
                elif projects and s == 'ree_mine' and PJ[n[1]]['region']:   # a named project, from its first year
                    P = PJ[n[1]]
                    y0 = P['start'] or max(YEARS) + 1 + _lead(lead, s, r)
                    cap_max[n] = {y: (P['cap'] if y >= y0 else 0.0) for y in Y}
            if s in ('crack', 'metal', 'alloy', 'magnet'):
                pools.append({n: 1.0 for n in nodes if r in _where(n[:-1])})
            elif s == 'separate':                          # on an REO-fed basis: NdPr out over its yield
                pools.append({n: 1.0 / net["recipe"][n[:-1]][('crack', n[1])] for n in nodes
                              if n[1].startswith('mrec_') and r in _where(n[:-1])})
    pools = [p for p in pools if len(p) > 1]
    limits = {}
    if policy and policy.get("china_mine_quota") is not None:   # an output ceiling on China's mines (build()'s limits)
        limits[('ree_mine', 'CHN')] = {y: float(policy["china_mine_quota"]) for y in Y if y > max(YEARS)}

    if policy and policy.get("mmr"):
        n = ('ree_mine', 'ionic_hree', 'MMR')
        base = I["mine"].get(n[1:] + (max(YEARS),), 0.0)
        steps = sorted(policy["mmr"].items())
        cap_max[n] = {y: (base * [v for yy, v in steps if yy <= y][-1] if any(yy <= y for yy, _ in steps) else OPEN)
                      for y in Y}

    def unit_cost(p, r, y):
        s = p[0]
        if s == 'separate' and p[1] == 'trade':
            return 0.0
        if s == 'separate':                                # per kt NdPr: the cost per kt fed (REO, or REE of swarf,
            return CR.get((s, r, y), C[s, y]) / next(iter(net["recipe"][p].values()))  # a PLACEHOLDER) over NdPr per kt
        if s == 'ree_mine' and p[1] in PJ:                 # a named project's own, or the greenfield median
            return PJ[p[1]]['opex']
        return CR.get((s, r, y), C[s, y])
    cost = {}
    for s in STAGES[:-1]:
        pc = {p[1:] + (r, y): unit_cost(p, r, b(y)) for p in net["processes"] if p[0] == s for r in REGIONS for y in Y}
        vc = {k: 0.0 for k in pc}
        if capex is not None:
            for p in net["processes"]:
                if p[0] != s or (s == 'separate' and not p[1].startswith('mrec_')):
                    continue
                for r in REGIONS:
                    L = _lead(lead, s, r)
                    unit = capex[s, r] * (1.0 / net["recipe"][p][('crack', p[1])] if s == 'separate' else 1.0)
                    if s == 'ree_mine' and p[1] in PJ:     # a project's own (committed: none), or the median
                        unit = PJ[p[1]]['capex']
                        L = 0 if PJ[p[1]]['region'] else _lead(lead, s, r)
                    for y in Y:
                        vc[p[1:] + (r, y)] = unit * crf * max(0, max(Y) - (y + L) + 1)
        cost[s] = (pc, vc, {k: 0.0 for k in pc})
    cost['scrap'] = ({}, {}, {})
    dem = {}
    rs = I["rshare"]
    for y in Y:
        for r in REGIONS:
            for g in GRADES:
                dem[('magnet', g), r, y] = mg[g, b(y)] * rs[r]
            for o in ('NdPr',) + tuple(DIRECT):
                dem[('separate' if o == 'NdPr' else 'use', o), r, y] = I["direct"][demand_source][o, b(y)] * rs[r]
    for k, v in (demand or {}).items():
        dem[k] = v
    for k, (q, V) in (magnet_curve or {}).items():        # demand on a curve, none fixed
        dem[k] = 0.0
        if q > 0 and V > 0:
            curve_m[k] = CV.demand_blocks(q, V, I["magnet_elasticity"])
    curve = {}
    if stock:
        for y in Y:
            for o in ((STOCKED if y in YEARS else STOCKED_LATER) if stock is True else stock):
                q0, P = I["stock_anchor"][demand_source][o]
                if q0 <= 0:
                    continue
                for r in REGIONS:
                    if rs[r] > 0:                                # stockpiles buy at or below the mean price,
                        curve[('separate', o), r, y] = [(sz, min(v, P)) for sz, v in   # never outbidding users
                                                        CV.demand_blocks(q0 * rs[r], P, STOCK_ELASTICITY)]
    if pad:                                                # the padding year: capacity as the last, no demand
        yp = max(Y) + 1
        Y = Y + [yp]
        for n in init_cap:
            init_cap[n][yp] = init_cap[n][max(Y[:-1])]
        for n, v in cap_max.items():
            if isinstance(v, dict):
                v[yp] = v[max(Y[:-1])]
        for s, (pc, vc, fc) in cost.items():
            for d in (pc, vc, fc):
                for k in [k for k in d if k[-1] == max(Y[:-1])]:
                    d[k[:-1] + (yp,)] = d[k] if d is pc else 0.0
    net.update(years=Y, cost=cost, demand=dem)
    params = dict(regions=list(REGIONS), alpha={r: 1.0 for r in REGIONS}, import_coef={r: 1.0 for r in REGIONS},
                  region_share={r: 0.0 for r in REGIONS}, init_cap=init_cap, cap_max=cap_max,
                  ship_value_share=N.SHIP_VALUE_SHARE, shortage_mult=N.SHORTAGE_MULT, build_every=1)
    if capex is not None:
        if crf is None:
            raise ValueError("capex needs crf, the capital recovery factor that annualises it")
        net.update(lumpy=False, lead={s: _lead_map(lead, s) for s in STAGES[:-1]})
        for q in [q for q in net["processes"] if q[0] == 'ree_mine' and q[1] in PJ and PJ[q[1]]['region']]:
            net["lead"][q] = 0                             # a named project: its first year is cap_max's
        params["observed_to"] = max(YEARS)
    bkw = dict(pools=pools, limits=limits, tariffs=dict(NO_CHINA))
    if substitute:                                         # Dy and Tb swapped in magnets: closed in the observed
        sub, cc = I["substitution"], list(bkw.get("cost_curve", []))   # years (pooled, so capacity cannot close
        A = {}                                             # them), on Smith's curve, built up at its rate
        for (g, r, y), v in {**(demand or {}), **{k: q for k, (q, _) in (magnet_curve or {}).items()}}.items():
            if g[0] == 'magnet':
                A[g[1], y] = A.get((g[1], y), 0.0) + v / (1 - I["magnet_loss"])
        gl, rp = [], []
        for g in GRADES:
            rec = net["recipe"][('alloy', 'metals', g)]
            for route, el in (('tb_for_dy', 'Dy'), ('dy_for_tb', 'Tb')):
                nodes = [n for n in init_cap if n[:3] == ('alloy', route, g)]
                gl.append((nodes, {y: 0.0 for y in Y if y in YEARS}))
                ys = [y for y in Y if y > max(YEARS)]
                rp.append((nodes, {y: sub["rate"] * A.get((g, y), alloy_in[g, y]) for y in ys}))
                bl = substitution_blocks(sub, 1.0 / rec[('metal', el)], route)
                for y in ys:
                    a = A.get((g, y), alloy_in[g, y])
                    cc.append((nodes, y, [(None if z is None else z * a, v) for z, v in bl]))
        bkw.update(group_limits=gl, ramp=rp, cost_curve=cc)
    if carry and max(Y) > max(YEARS):                      # oxide stocks between projected years
        from .horizon import RATE
        po = I["oxide_price"]
        bkw["stockpile"] = dict(regions='all', stages=list(CARRY_STAGES), hold_share=0.0, from_year=max(YEARS) + 1,
                                end_at_least_start=False,
                                hold_unit={(CARRY_STAGES[0], o): RATE * sum(po[o, y] for y in YEARS) / len(YEARS)
                                           for o in OXIDES[:-1]})
    if projects and capex is not None:                     # greenfield mines dearer the more are built
        gf = [n for n in init_cap if n[0] == 'ree_mine' and n[1].startswith('new_') and n[-1] in _where(n[:-1])]
        bkw["cost_curve"] = bkw.get("cost_curve", []) + [(gf, y, list(I["gf_curve"]["blocks"])) for y in Y if y > max(YEARS)]
    curve.update(curve_m)
    if curve:
        bkw["demand_curve"] = curve
    return net, params, bkw


def _lead_map(lead, s):
    from .horizon import LEAD as HLEAD                    # mines: the battery horizon's sourced leads
    if lead and s in lead:
        return lead[s]
    if s == 'ree_mine':
        m = dict(HLEAD['mine'])
        m.pop('SPC', None)
        m['MMR'] = m['ROW']
        return m
    return LEAD.get(s, 5)


def _lead(lead, s, r):
    v = _lead_map(lead, s)
    return int(v.get(r, 5) if isinstance(v, dict) else v)


def solve(inputs=None, env=None, **kw):
    """Solve and summarise: by year, what is mined by region and deposit, cracked and separated by region, each
    oxide made, used and left, metal and magnets by region, scrap recycled, unmet demand, and prices (the duals of
    each good's balance, USD per kg, by region). kw: network()'s."""
    import gurobipy as gp
    from gurobipy import GRB
    inputs = inputs or load()
    net, params, bkw = network(inputs, **kw)
    fix = None
    for _ in range(2):                                     # a MIP (whole plants) is re-solved with its integers fixed,
        m = gp.Model(env=env); m.Params.OutputFlag = 0     # so the duals (prices) exist
        obj, h = N.build(m, params, net=net, fix_int=fix, **bkw)
        m.setObjective(obj, GRB.MINIMIZE); m.optimize()
        if m.SolCount == 0:
            return dict(status=m.Status)
        if not m.IsMIP:
            break
        fix = dict(inv={k: round(v.X) for k, v in h["inv"].items()}, act={k: round(v.X) for k, v in h["act"].items()})
    Y = net["years"]
    out = dict(status=m.Status, obj=m.ObjVal, years=Y, by_stage={}, mined={}, made={}, unmet={}, price={},
               recycled={}, cap={}, alloy_routes={})
    for (n, y), v in h["prod"].items():
        x = v.X
        out["by_stage"][n[0], n[-1], y] = out["by_stage"].get((n[0], n[-1], y), 0.0) + (
            x / net["recipe"][n[:-1]][('crack', n[1])] if n[0] == 'separate' and n[1].startswith('mrec_') else x)
        if n[0] == 'ree_mine':
            out["mined"][n[1], n[-1], y] = x
        if n[0] == 'alloy':                                # by route: the published mix or a Dy/Tb substitute
            out["alloy_routes"][n[1], y] = out["alloy_routes"].get((n[1], y), 0.0) + x
        if n[0] == 'separate' and n[1] != 'trade':
            q = n[:-1]
            for g, k in {('separate', 'NdPr'): 1.0, **net["coproducts"][q]}.items():
                out["made"][g[1], y] = out["made"].get((g[1], y), 0.0) + k * x
                if n[1].startswith('swarf'):
                    out["recycled"][g[1], y] = out["recycled"].get((g[1], y), 0.0) + k * x
    out["unmet"] = {k: v.X for k, v in h["short"].items() if v.X > 1e-6}
    out["stocked"], out["magnet_taken"] = {}, {}          # bought by the stock curves (network(stock=)); magnets
    for (g, r, y, k), v in h["served"].items():           # taken on their demand curves (network(magnet_curve=))
        d = out["magnet_taken"] if g[0] == 'magnet' else out["stocked"]
        d[g[1], y] = d.get((g[1], y), 0.0) + v.X
    if not m.IsMIP:
        out["price"] = {k: c.Pi for k, c in h["bal_all"].items()}
    return out


def observed(inputs=None):
    """What the model is checked against (scripts/ree_check.py): USGS mine output by region, the shares of
    separation and magnets, oxide prices (USGS, Argus as quoted), swarf recycled (B100), and magnet demand."""
    inputs = inputs or load()
    d, b = _read("costs_prices_policy.csv"), _read("midstream.csv")
    price = {k: _num(d, i) for k, i in PRICE_ROWS.items()}
    return dict(mine=inputs["mine_reg"], price=price, sep_china_share=_num(b, 'B1'),
                magnet_china_share={2023: _num(b, 'B63'), 2024: _num(b, 'B60')},
                recycled_ree_2023=_num(b, 'B100') / 1000)


# IEA Global Critical Minerals Outlook 2025's magnet REE by end use (demand.csv), 2030 and 2040, by scenario
OUTLOOK = {'STEPS': dict(ev=('C44', 'C45'), wind=('C51', 'C52'), other=('C58', 'C59')),
           'APS': dict(ev=('C46', 'C47'), wind=('C53', 'C54'), other=('C60', 'C61')),
           'NZE': dict(ev=('C48', 'C49'), wind=('C55', 'C56'), other=('C62', 'C63'))}
FORWARD_YEARS = list(range(2023, 2041))
CHINA_QUOTA_2024 = 'A98'                          # China's 2024 mining quota, 270 kt REO (mining.csv)


def outlook(inputs, scenario='STEPS', years=None, demand_source=DEMAND_SOURCE):
    """{(grade, year): kt REE in magnets made}: the source's observed values (load()'s), then grown by IEA's outlook
    for the scenario (OUTLOOK): each grade times IEA's 2030 and 2040 demand for that end use over its 2024 value,
    linear between and flat after 2040. IEA's 'other' includes the non-magnet uses, whose share IEA has falling
    slowly (60% magnets now, about 70% by 2050), so 'other' magnets grow a little slower here than they would."""
    c = _read("demand.csv")
    Y = list(years or FORWARD_YEARS)
    base = inputs["magnets"][demand_source]
    iea24 = {g: _num(c, i) / 1000 for g, i in dict(ev='C43', wind='C50', other='C57').items()}
    out = {}
    for g in GRADES:
        pts = [(2024, base[g, 2024])] + [(yr, base[g, 2024] * _num(c, i) / 1000 / iea24[g])
                                         for yr, i in zip((2030, 2040), OUTLOOK[scenario][g])]
        for y in Y:
            if y <= 2024:
                out[g, y] = base[g, y if y in YEARS else 2024]
                continue
            for (y0, v0), (y1, v1) in zip(pts, pts[1:]):
                if y0 <= y <= y1:
                    out[g, y] = v0 + (v1 - v0) * (y - y0) / (y1 - y0)
            out.setdefault((g, y), pts[-1][1])
    return out


def forward(inputs=None, env=None, scenario='STEPS', years=None, china_quota=True, mmr=None,
            lead=None, demand_source=DEMAND_SOURCE, projects=True, substitute=True, magnet_curves=True, carry=True):
    """The network projected to 2040: magnet demand on IEA's outlook (outlook()), the oxides' direct uses flat at
    2024's, capacity built after LEAD at capex() annualised by the battery horizon's CRF, and China's mines held to
    its 2024 quota (china_quota; 270 kt REO, A98: the 2025 quota was not published, so the output ceiling stays).
    mmr: {year: share of Myanmar's 2024 output still available}, a disruption (Myanmar's mines capped from then).
    Returns solve()'s summary.

    Regions differ only by their sourced costs, capacities and policies: nothing is calibrated (the module's notes).

    projects (network()'s, on by default): mines grow by named projects, brownfield room and greenfield mines on a
    rising cost curve (greenfield_curve()); substitute (on): Dy for Tb in magnets. projects=False, substitute=False is
    the earlier open build, for comparison. magnet_curves (on): magnet demand on demand curves through IEA's
    quantity at the backcast's mean 2023-2024 magnet price (MAGNET_ELASTICITY_ROWS' notes); False: fixed, with
    unmet demand at the shortage penalty. carry (on): oxide stocks carried between years (network()'s).

    PRELIMINARY: the project list is partial (projects whose capacity has no TREO basis are left out), projects run
    at full capacity from their first year, reserves are not limited (no named reserve binds by 2040 at its project's
    capacity), the substitution ratio is one paper's, and China's quota and export controls are held at 2024's.
    """
    from .horizon import CRF
    inputs = inputs or load()
    Y = list(years or FORWARD_YEARS)
    mag = outlook(inputs, scenario, Y, demand_source)
    rs = inputs["rshare"]
    demand = {(('magnet', g), r, y): mag[g, y] * rs[r] for g in GRADES for r in REGIONS for y in Y if y > max(YEARS)}
    policy = {'china_mine_quota': _num(_read("mining.csv"), CHINA_QUOTA_2024) / 1000} if china_quota else {}
    if mmr:
        policy['mmr'] = mmr
    mc = None
    if magnet_curves:                                      # the observed years' magnet prices, from the backcast
        o0 = solve(inputs, env, demand_source=demand_source, pad=True)
        if "price" not in o0:
            raise RuntimeError(f"forward: the backcast did not solve (status {o0.get('status')})")
        V = {(g, r): sum(o0["price"][('magnet', g), r, y] for y in YEARS) / len(YEARS) for g in GRADES for r in REGIONS
             if all((('magnet', g), r, y) in o0["price"] for y in YEARS)}
        mc = {k: (q, V.get((k[0][1], k[1]), V.get((k[0][1], 'CHN')))) for k, q in demand.items()}
        demand = None
    kw = dict(years=Y, demand_source=demand_source, capex=inputs["capex"], crf=CRF, lead=lead, demand=demand,
              policy=policy or None, projects=projects, substitute=substitute, magnet_curve=mc, carry=carry)
    out = solve(inputs, env, **kw)
    out.update(scenario=scenario, magnets=mag)
    return out

