"""The transformer chain's backcast inputs and checks (critmin_net.grid), from the frozen rows in
data/grid_2023_2024/, read by id: writes data/grid_backcast/anchors.csv, one row per (group, key, region, year) with
its role (input, or a check held out of the inputs), method (direct, derived or stand-in), the row ids used and a
note saying how. Inputs use no 2023-2024 trade, import shares, prices or lead times; nothing is set to reproduce an
observed share. Run: python scripts/grid_backcast_inputs.py, then scripts/freeze_raw.py.

critmin-net is built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium prototype by Sara Alavi.
"""
import csv
import math
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
DATA = Path(__file__).resolve().parents[1] / "src" / "critmin_net" / "data"
D = str(DATA / "grid_2023_2024") + "/"
OUT = str(DATA / "grid_backcast") + "/"
Path(OUT).mkdir(exist_ok=True)
rows = pd.concat([pd.read_csv(D + f, dtype=str).fillna("") for f in
                  ["electrical_steel.csv", "cores_wire_components.csv", "transformer_supply.csv",
                   "demand.csv", "costs_prices_policy.csv"]]).set_index("id")


def v(i):
    """value_std of a row as float (first number of a range)."""
    s = rows.loc[i, "value_std"].replace(",", "")
    return float(s.split("-")[0]) if s else float("nan")


A = []


def add(group, key, region, year, value, unit, role, method, ids, note):
    if isinstance(value, float):
        value = round(value, 4) if abs(value) < 100 else round(value, 1)
    A.append(dict(group=group, key=key, region=region, year=year, value=value, unit=unit,
                  role=role, method=method, ids=ids, note=note))


YRS = [2023, 2024]
REG = ["US", "MEX", "ALLY", "CHN", "ROW"]
CLS = ["distribution", "padmount", "substation", "gsu", "reactor"]

# ---------------------------------------------------------------- recipe
# EPD material shares for oil distribution transformers (Al windings)
core_sh = [v("H245") / v("H251"), v("H252") / v("H258"), v("H259") / v("H265")]
al_sh = [v("H246") / v("H251"), v("H253") / v("H258"), (v("H262") + v("H263")) / v("H265")]
CORE_SH, AL_SH = sum(core_sh) / 3, sum(al_sh) / 3
# DOE EL0 designs, total t/MVA, mapped to NREL capacity shares (M10..M34)
lpt_kva = math.sqrt(75 * 500)  # D129-D130 range, geometric mean
RU = dict(RU1=v("H159"), RU2=v("H160"), RU3=v("H161"), RU4=v("H162"), RU5=v("H163"), RU17=v("H164"))
ru_500_3ph = RU["RU4"] * (RU["RU5"] / RU["RU4"]) ** (math.log(500 / 150) / math.log(1500 / 150))
buckets = [  # (capacity share, t/MVA total, NREL id)
    (v("M10"), RU["RU2"], "M10"), (v("M12"), RU["RU3"], "M12"), (v("M14"), RU["RU3"], "M14"),
    (v("M16"), RU["RU1"], "M16"), (v("M18"), RU["RU3"], "M18"), (v("M20"), RU["RU3"], "M20"),
    (v("M22"), RU["RU4"], "M22"), (v("M24"), RU["RU4"], "M24"), (v("M26"), RU["RU4"], "M26"),
    (v("M28"), RU["RU4"], "M28"), (v("M30"), ru_500_3ph, "M30"),
    (v("M32"), (RU["RU5"] + RU["RU17"]) / 2, "M32"), (v("M34"), RU["RU17"], "M34")]
wsum = sum(b[0] for b in buckets)
dist_mass = sum(b[0] * b[1] for b in buckets) / wsum
pad_mass = (RU["RU5"] + RU["RU17"]) / 2
AL2CU = 2.0
lpt_core = (v("H171") + v("H179") + (77.1 + 99.8) / 2 / 400) / 3
lpt_cu = (v("H172") + v("H180") + v("H181")) / 2
mpt_core = (v("H200") + v("H190") + v("H214")) / 3
mpt_cu = (v("H201") + v("H191") + v("H192") + v("H217")) / 3
gsu_mass = (v("H128") + v("H129") + v("H130") + v("H131")) / 4
am_f = (509 / 512 + 2759 / 2603 + 10200 / 9668) / 3

# demand construction pieces needed for the substation blend
lpt19 = v("T245")
SUBSH, GSUSH = 0.75, 0.25
mpt_units19 = (v("T66") - v("T173")) / v("T232")
mpt_mva = math.sqrt(10 * 100)
lpt_sub19 = lpt19 * SUBSH * lpt_kva / 1000  # GVA
mpt19 = mpt_units19 * mpt_mva / 1000
gsu19 = lpt19 * GSUSH * lpt_kva / 1000
w_lpt = lpt_sub19 / (lpt_sub19 + mpt19)
sub_core = w_lpt * lpt_core + (1 - w_lpt) * mpt_core
sub_cu = w_lpt * lpt_cu + (1 - w_lpt) * mpt_cu

R = {  # class: (core t/MVA, conductor t/MVA as metal, route, Cu-eq t/MVA)
    "distribution": (dist_mass * CORE_SH, dist_mass * AL_SH, "aluminium", dist_mass * AL_SH * AL2CU),
    "padmount": (pad_mass * CORE_SH, pad_mass * AL_SH, "aluminium", pad_mass * AL_SH * AL2CU),
    "substation": (sub_core, sub_cu, "copper", sub_cu),
    "gsu": (gsu_mass * v("H111"), gsu_mass * v("H112"), "copper", gsu_mass * v("H112")),
    "reactor": (lpt_core, lpt_cu, "copper", lpt_cu),
}
for y in YRS:
    c, al, rt, cueq = R["distribution"]
    add("recipe", "core_t_per_mva|distribution", "ALL", y, c, "t core steel/MVA", "input", "derived",
        "H159-H164;M10-M34;H245;H251;H252;H258;H259;H265",
        f"DOE EL0 lowest-cost designs (total mass, t/MVA: RU2 25kVA pole {RU['RU2']:.3f}, RU1 50kVA pad {RU['RU1']:.3f}, RU4 150kVA {RU['RU4']:.3f}, RU3 500kVA {RU['RU3']:.3f}, RU5 1500kVA {RU['RU5']:.3f}, RU17 3750kVA {RU['RU17']:.3f}; 3ph 250-1000kVA log-interpolated RU4-RU5 at 500kVA = {ru_500_3ph:.3f}) weighted by NREL capacity shares M10-M34 (sum {wsum:.3f}) = {dist_mass:.3f} t/MVA total; x core share of mass {CORE_SH:.4f} (mean of 3 Al-wound oil DT EPDs: {core_sh[0]:.3f} H245/H251, {core_sh[1]:.3f} H252/H258, {core_sh[2]:.3f} H259/H265). GOES or amorphous (wound core). 2016 standard (EL0) designs, in force 2023-24.")
    add("recipe", "conductor_t_per_mva|distribution", "ALL", y, al, "t Al/MVA", "input", "derived",
        "H159-H164;M10-M34;H246;H253;H262;H263",
        f"{dist_mass:.3f} t/MVA total x Al share {AL_SH:.4f} (EPDs: {al_sh[0]:.3f} H246/H251, {al_sh[1]:.3f} H253/H258, {al_sh[2]:.3f} (H262+H263)/H265; H263 Al sheet taken as LV foil winding). Route aluminium: DOE lowest-cost designs are -AA- (H159-H164) and all DT EPDs are Al-wound; Cu content in those EPDs is 0.03 t/MVA (H247, H254).")
    add("recipe", "cueq_t_per_mva|distribution", "ALL", y, cueq, "t Cu-eq/MVA", "input", "derived",
        "H246;H253;H262;H263", f"Al mass x {AL2CU} = Cu-eq. Basis (no row): equal conductance; EC aluminium has ~61% of copper's conductivity, so 1.64x the cross-section, at 2.70/8.9 the density -> Al mass ~0.50x Cu mass. Physical constants, not data rows.")
    c, al, rt, cueq = R["padmount"]
    add("recipe", "core_t_per_mva|padmount", "ALL", y, c, "t core steel/MVA", "input", "derived",
        "H163;H164;H245-H265;H238",
        f"Mean DOE total mass of RU5 1500kVA and RU17 3750kVA liquid pad-mounts ({pad_mass:.3f} t/MVA) x EPD core share {CORE_SH:.4f}. Upper bound: Hitachi 1.6 MVA dry inverter step-up EPD core {v('H238'):.3f} t/MVA (H238). Liquid-immersed assumed for plant pad-mounts (no row says which).")
    add("recipe", "conductor_t_per_mva|padmount", "ALL", y, al, "t Al/MVA", "input", "derived",
        "H163;H164;H246;H253;H262;H263;H240", f"{pad_mass:.3f} x Al share {AL_SH:.4f}; H240 dry unit Al {v('H240'):.3f} t/MVA as upper bound. Route aluminium.")
    add("recipe", "cueq_t_per_mva|padmount", "ALL", y, cueq, "t Cu-eq/MVA", "input", "derived", "", f"Al x {AL2CU}")
    add("recipe", "core_t_per_mva|substation", "ALL", y, sub_core, "t core steel/MVA", "input", "derived",
        "H171;H179;D137;H190;H200;H214;T245;T66;T173;T232",
        f"MVA-weighted blend of LPT-type ({lpt_core:.4f} = mean of ABB 500MVA H171 {v('H171'):.4f}, ABB 250MVA H179 {v('H179'):.4f}, DOE 300-500MVA core 77.1-99.8 t at 400MVA {88.45/400:.4f} D137) and medium power 10-100MVA ({mpt_core:.4f} = mean of H200 16MVA, H190 40MVA, H214 63MVA). Weight LPT {w_lpt:.3f} = share of LPT in 2019 US substation MVA as built in the demand group. Range {lpt_core:.3f} (LPT only) to {mpt_core:.3f} (MPT only). Excluded: H222 Sieyuan (core+structural not split, H227 total inconsistent), H228-H237 (16.7 Hz railway).")
    add("recipe", "conductor_t_per_mva|substation", "ALL", y, sub_cu, "t Cu/MVA", "input", "derived",
        "H172;H180;H181;H191;H192;H201;H217",
        f"Same blend: LPT {lpt_cu:.4f} (H172; H180+H181) and MPT {mpt_cu:.4f} (H201; H191+H192; H217). Cross-check: DOE LPT total mass 0.426-0.608 t/MVA (H124-H127) x copper 16% of weight (H112) = 0.068-0.097. Route copper (CTC for large units, H100).")
    add("recipe", "cueq_t_per_mva|substation", "ALL", y, sub_cu, "t Cu-eq/MVA", "input", "derived", "", "copper route: Cu-eq = Cu")
    add("recipe", "core_t_per_mva|gsu", "ALL", y, R["gsu"][0], "t core steel/MVA", "input", "derived",
        "H128;H129;H130;H131;H111;G75",
        f"No GSU EPD (GAPS). Mean DOE 2011 GSU total mass (75MVA {v('H128'):.3f}, 300MVA {v('H129'):.3f}, 300MVA 1ph {v('H130'):.3f}, 500MVA 1ph {v('H131'):.3f}) = {gsu_mass:.4f} t/MVA x GOES 40% of LPT weight (H111/G75). Range {0.4*v('H129'):.3f}-{0.4*v('H128'):.3f}. Check: same rule on DOE transmission units (H124-H127) gives 0.17-0.24, matching LPT EPDs 0.20-0.27.")
    add("recipe", "conductor_t_per_mva|gsu", "ALL", y, R["gsu"][1], "t Cu/MVA", "input", "derived",
        "H128-H131;H112", f"{gsu_mass:.4f} x copper 16% of weight (H112). Route copper.")
    add("recipe", "cueq_t_per_mva|gsu", "ALL", y, R["gsu"][1], "t Cu-eq/MVA", "input", "derived", "", "copper route")
    add("recipe", "core_t_per_mvar|reactor", "ALL", y, lpt_core, "t core steel/MVAr", "input", "stand-in",
        "H171;H179;D137;H266;H173;H184",
        "No row gives reactor steel or copper (GAPS). Rule: same as LPT-type per MVA. Support: H266 ester oil 15,000 L per 66.67 MVAr (225 L/MVAr, ~0.21 t/MVAr at ~0.92 kg/L) vs LPT oil 0.126-0.192 t/MVA (H173, H184): similar mass per rating.")
    add("recipe", "conductor_t_per_mvar|reactor", "ALL", y, lpt_cu, "t Cu/MVAr", "input", "stand-in", "H172;H180;H181", "Same as LPT-type copper per MVA. Route copper.")
    add("recipe", "amorphous_vs_goes_core_mass", "ALL", y, am_f, "t amorphous per t GOES core", "input", "stand-in",
        "H165;H166;H167;H168;H169;H170",
        "No row gives core-only mass by material. Rule: ratio of total mass of lowest-cost amorphous vs GOES designs at equal efficiency (EL2): RU2 509/512, RU4 2759/2603, RU5 10200/9668, mean; assumes core share of mass equal. Wound cores only (distribution, padmount).")
    add("recipe", "slab_t_per_t_goes", "ALL", y, 1 / (1 - v("G70")), "t steel slab per t GOES", "input", "derived", "G70;G71;G72;G73;G74",
        "1/(1-0.073): mill yield loss slab->coated GOES 7.3% (G70; hot rolling 3.5% G71, trimming 1.5% G72, pickling 0.5% G73, cold rolling <0.025% G74).")
    add("recipe", "core_building_scrap", "ALL", y, "", "fraction", "input", "stand-in", "G70;G78;G79;D111",
        "Stand-in needed: no row gives core cutting/building scrap. G70's 7.3% is mill yield (above), not core building. Suggest 0 until a source is found.")

# ---------------------------------------------------------------- demand (US)
dist24 = (62.5 + 105) / 2
g_dist = (1 + v("T262")) ** (1 / 6)
g_pow = (1 + v("T261")) ** (1 / 6)
g_gsu = (1 + v("T268")) ** (1 / 6)
dist = {2024: dist24, 2023: dist24 / g_dist}
pad = 2000 / 27
sub = {y: (lpt_sub19 + mpt19) * g_pow ** (y - 2019) for y in YRS}
lptsub = {y: lpt_sub19 * g_pow ** (y - 2019) for y in YRS}
gsu = {y: gsu19 * g_gsu ** (y - 2019) for y in YRS}
mvar_per_mva = (v("M229") + v("M230")) / v("M228")
rea = {y: mvar_per_mva * lptsub[y] for y in YRS}
US = {y: dict(distribution=dist[y], padmount=pad, substation=sub[y], gsu=gsu[y], reactor=rea[y]) for y in YRS}
for y in YRS:
    add("demand", "demand_mva|distribution", "US", y, dist[y] * 1000, "MVA", "input", "derived", "M38;M39;T262",
        f"NREL 2024: 1.5-2.4 million units, 62.5-105 GW a year (M38, M39; NREL's GW equal units x ~42 kVA nameplate, so read as GVA). Midpoint 83,750 MVA for 2024, range 62,500-105,000. 2023 = 2024 / {g_dist:.4f} (CAGR of +41% distribution demand 2019-2025, T262 SECONDARY). Utility and C&I distribution; plant pad-mounts are a separate class.")
    add("demand", "demand_mva|padmount", "US", y, pad * 1000, "MVA", "input", "stand-in", "M42;M43;M61;M298",
        "No row gives 2023-24 wind/solar/storage additions. Rule: NREL ~2 TW of 0.5-5 MVA step-up transformers needed by 2050 (M42, M61) spread evenly over 2024-2050 (27 yr) = 74,074 MVA/yr. Consistent with >1.7 TW generation x 1.18 MVA/MW (M43, M298).")
    add("demand", "demand_mva|substation", "US", y, sub[y] * 1000, "MVA", "input", "derived", "T245;T66;T173;T232;D129;D130;T261",
        f"2019 base: LPT >=100 MVA apparent consumption 750 units (T245) x {SUBSH} substation share (stand-in, no row splits LPT into substation/GSU) x {lpt_kva:.1f} MVA average (stand-in: geometric mean of DOE's 75-500 MVA LPT range D129-D130) = {lpt_sub19*1000:,.0f} MVA; plus 10-100 MVA units: (HS850423 imports 2020 1,475 units T66 - LPT imports 2019 617 T173) / 28% import penetration (T232) = {mpt_units19:,.0f} units x {mpt_mva:.1f} MVA (stand-in geometric mean of 10-100) = {mpt19*1000:,.0f} MVA. Grown at {g_pow:.4f}/yr (power transformer demand +116% 2019-2025, T261 SECONDARY). Uses 2019-2020 trade only to size the base year; the 2023-24 trade checks are not used.")
    add("demand", "demand_mva|gsu", "US", y, gsu[y] * 1000, "MVA", "input", "stand-in", "T245;D129;D130;T268",
        f"2019 base: 750 LPT units (T245) x {GSUSH} GSU share (stand-in: no row) x {lpt_kva:.1f} MVA = {gsu19*1000:,.0f} MVA; grown at {g_gsu:.4f}/yr (GSU demand +274% 2019-2025, T268 SECONDARY). GSUs <100 MVA sit in the 10-100 MVA pool counted under substation.")
    add("demand", "demand_mvar|reactor", "US", y, rea[y] * 1000, "MVAr", "input", "stand-in", "M228;M229;M230",
        f"No US reactor demand row. Rule: ERCOT 765-kV Eastern Backbone ratio (1,500+1,800 MVAr per 26,433 MVA of autotransformers = {mvar_per_mva:.4f} MVAr/MVA; M228-M230) x LPT-type substation MVA ({lptsub[y]*1000:,.0f}). Upper bound: 765-kV lines need far more compensation than 345 kV.")

# ---------------------------------------------------------------- demand (world)
def iea(y):
    return 2400 + (3500 - 2400) * (y - 2016.5) / (2026 - 2016.5)
CHN = {2023: v("T485"), 2024: v("T486")}
km = dict(US=0.5 + 11.1, EU=0.5 + 10.3, CN=1.6 + 7.8, IN=0.5 + 11.3, W=5.3 + 71.7)
rest = km["W"] - km["US"] - km["EU"] - km["CN"] - km["IN"]
ally_km, row_km = km["EU"] + rest / 2, km["IN"] + rest / 2
ALLYSH = ally_km / (ally_km + row_km)
MEXSH = 0.05
DEM = {}
for y in YRS:
    ustot = sum(US[y][c] for c in CLS if c != "reactor")
    resid = iea(y) - ustot - CHN[y]
    tot = dict(US=ustot, CHN=CHN[y], MEX=resid * MEXSH, ALLY=resid * (1 - MEXSH) * ALLYSH, ROW=resid * (1 - MEXSH) * (1 - ALLYSH))
    sh = {c: US[y][c] / ustot for c in CLS}
    DEM[y] = {r: ({c: US[y][c] for c in CLS} if r == "US" else {c: tot[r] * sh[c] for c in CLS}) for r in REG}
    add("demand", "demand_mva|total", "WORLD", y, iea(y) * 1000, "MVA", "input", "derived", "M101;M102",
        f"IEA additions+replacements 2.4 TVA/yr (2012-21 average, centred 2016.5; M101) to 3.5 TVA/yr (2022-30 APS average, centred 2026; M102), linear: {iea(y):,.0f} GVA. Range 2,400-3,500 GVA.")
    add("demand", "demand_mva|total", "CHN", y, CHN[y] * 1000, "MVA", "input", "direct", "T485" if y == 2023 else "T486",
        "China transformer output (Qianzhan, SECONDARY; 2024 a preliminary lower bound) taken as apparent consumption; net exports ignored (China's >10 MVA exports were $1.8-2.5bn of a ~CNY 300bn industry, T456, T464, T487). This makes China's production check non-independent.")
    for r in ["MEX", "ALLY", "ROW"]:
        add("demand", "demand_mva|total", r, y, tot[r] * 1000, "MVA", "input", "stand-in", "M101;M102;M126;M127;M132;M133;M138;M139;M144;M145;M150;M151;T485",
            f"Residual = WORLD {iea(y):,.0f} - US {ustot:,.0f} - CHN {CHN[y]:,.0f} = {resid:,.0f} GVA. MEX {MEXSH:.0%} (stand-in, no row). Rest split ALLY:ROW by 2021 T+D line km: ALLY = EU {km['EU']} + half of unassigned {rest:.1f} Mkm; ROW = India {km['IN']} + half; ALLY share {ALLYSH:.4f}.")
    for r in ["MEX", "ALLY", "CHN", "ROW"]:
        for c in CLS:
            unit = "MVAr" if c == "reactor" else "MVA"
            key = ("demand_mvar|" if c == "reactor" else "demand_mva|") + c
            add("demand", key, r, y, DEM[y][r][c] * 1000, unit, "input", "stand-in", "see demand_mva|total;US class rows",
                f"Region total x US class share {sh[c]:.4f} (stand-in: no row gives class splits outside the US; China's SGCC DT tenders, 67,520 MVA in 2024 (G127, SECONDARY), are a floor for CHN distribution)." if c != "reactor" else
                f"Region total x US reactor MVAr per transformer MVA ({sh[c]:.4f}).")

# ---------------------------------------------------------------- capacity
CAP = {y: {r: {} for r in REG} for y in YRS}
goes_us = v("G1") * v("G21")
goes_row = v("G32") * v("G31") + v("G61")
goes_chn = {2023: v("G43"), 2024: v("G43") + (v("G49") - v("G48"))}
goes_ally = v("G31") - goes_us - goes_row - goes_chn[2023]
for y in YRS:
    add("capacity", "goes_capacity", "US", y, goes_us, "t/yr", "input", "derived", "G1;G21;G5;G30;D156",
        "Cleveland-Cliffs electrical steel capacity 226,796 t (GOES+NOES, G1) x 70% of its electrical steel going to distribution transformer cores (G21, SECONDARY), taken as the GOES share. GOES-only capacity is redacted (G5). US Steel's InduX line is mostly NOES (D156): 0. G30 (+30-40% GOES from under-used capacity, 2026) says output was well below capacity.")
    add("capacity", "goes_capacity", "CHN", y, goes_chn[y], "t/yr", "input", "stand-in", "G43;G48;G49;G53",
        "No row gives China's total GOES capacity. Rule: 2019 output 1.78 Mt (G43) as a capacity floor (no closures reported) + Baosteel's 2024 addition 0.16 Mt (G48->G49). Named producers alone: Baosteel 1.00/1.16 Mt + Shougang HiB output 0.33 Mt in 2024 (G53). If CSM/Qianzhan output is right (2.96 Mt 2023, 3.18 Mt 2024; G44-G46), capacity is at least that: the weakest anchor.")
    add("capacity", "goes_capacity", "ROW", y, goes_row, "t/yr", "input", "derived", "G31;G32;G58;G61",
        "Russia ~10% of 2020 world capacity (G32 x G31 = 380,000; NLMK VIZ alone 170,000, G58) + India thyssenkrupp Nashik 50,000 (G61, before JFE's expansion). Brazil (Aperam) and others: no row, so a lower bound.")
    add("capacity", "goes_capacity", "ALLY", y, goes_ally, "t/yr", "input", "stand-in", "G31;G1;G21;G32;G61;G43;G56",
        "Residual: world 3.8 Mt (2020, G31) - US - ROW - CHN(2023). Japan, Korea, EU, UK makers have no capacity rows; Nippon's +40% (G56) mixes GOES and NOES, so not added.")
    add("capacity", "goes_capacity", "MEX", y, 0, "t/yr", "input", "direct", "G40", "No GOES producer in Mexico among the 13 non-US makers (G40).")
    add("capacity", "goes_capacity", "WORLD", y, goes_us + goes_row + goes_chn[y] + goes_ally, "t/yr", "input", "derived", "G31;G49",
        "Sum of regions; 3.8 Mt 2020 world capacity (G31) + Baosteel 2024 addition.")
    am = dict(US=v("G93"), CHN=v("G106"), ALLY=v("G97") - v("G93") - v("G106"), ROW=0, MEX=0)
    amn = dict(US=("G93;D67;G101", "Metglas installed 45,000 t (G93 SECONDARY; DOE D67), after its 2023 doubling (G101)."),
               CHN=("G106;G109", "Qingdao Yunlu design capacity 105,000 t/yr (G106, 2024 report); 2023 output 87,516 t (G109) fits under it. AT&M's new 10 kt line is 2025 (G114)."),
               ALLY=("G97;G93;G106;G104", "Residual of world ~225,000 t (G97; DOE elsewhere 150,000-250,000) - US - CHN. Proterial/Hitachi Metals Japan (G104 historic)."),
               ROW=("", "No row."), MEX=("", "No row."))
    for r in REG:
        add("capacity", "amorphous_capacity", r, y, am[r], "t/yr", "input", "direct" if r in ("US", "CHN") else "stand-in", amn[r][0], amn[r][1])
    add("capacity", "amorphous_capacity", "WORLD", y, v("G97"), "t/yr", "input", "direct", "G97", "~225,000 t; range 150,000-250,000.")

# transformer assembly
dist_cap_us = v("T226") * (3000 / 70) / 1e6  # GVA
dist19 = dist24 / g_dist ** 5
pad_cap_us = pad * dist_cap_us / dist19
lpt_cap = v("T174") * lpt_kva / 1000
mpt_cap = mpt_units19 * (1 - v("T232")) * mpt_mva / 1000
HEAD = 1.15
ind = v("T489")
in_frac = km["IN"] / row_km
for y in YRS:
    CAP[y]["US"] = dict(distribution=dist_cap_us, padmount=pad_cap_us, substation=SUBSH * lpt_cap + mpt_cap, gsu=GSUSH * lpt_cap, reactor=0.0)
    for r in ["MEX", "ALLY", "CHN"]:
        CAP[y][r] = {c: HEAD * DEM[y][r][c] for c in CLS}
    rowtot = sum(DEM[y]["ROW"][c] for c in CLS if c != "reactor")
    rowcap = ind + HEAD * (1 - in_frac) * rowtot
    CAP[y]["ROW"] = {c: rowcap * DEM[y]["ROW"][c] / rowtot for c in CLS}
    notes = dict(
        distribution=("T226;M1;M2", f"Floor: 2019 liquid DT sales 'more than a million' units (T226) x 42.86 kVA mean in-service size (3.0 TVA / 70 million units, midpoints of M2, M1) = {dist_cap_us*1000:,.0f} MVA. Held for 2023-24 (no MVA for later expansions). Likely 20-40% low: ERMCO alone made >494,000 units/yr in 2024 (T342)."),
        padmount=("T226;M1;M2;M38;M39;T262", f"Stand-in: padmount demand x (US distribution capacity / US 2019 distribution demand {dist19*1000:,.0f} MVA) = x {dist_cap_us/dist19:.3f}; no row gives plant pad-mount output (Prolec Shreveport >1,500 units/yr, T309, is one line)."),
        substation=("T174;T175;D129;D130;T66;T173;T232", f"LPT: ~343 units/yr capacity at ~40% utilisation (T174, T175, 2019) x {lpt_kva:.1f} MVA = {lpt_cap*1000:,.0f} MVA, x {SUBSH} substation share; plus 10-100 MVA: 2019 domestic output as floor ({mpt_units19:,.0f} units x 72% domestic, T232, x {mpt_mva:.1f} MVA = {mpt_cap*1000:,.0f} MVA). No MVA for 2020-24 additions. Pool shared with gsu (same plants)."),
        gsu=("T174;T175", f"{GSUSH} x LPT capacity {lpt_cap*1000:,.0f} MVA; same plants as substation (pool)."),
        reactor=("T514;T515", "0: AEP's approved oil-filled shunt reactor factories (230-765 kV) list no US plant (T514, T515)."))
    for c in CLS:
        unit = "MVAr/yr" if c == "reactor" else "MVA/yr"
        key = ("cap_mvar|" if c == "reactor" else "cap_mva|") + c
        add("capacity", key, "US", y, CAP[y]["US"][c] * 1000, unit, "input", "stand-in" if c in ("padmount", "gsu") else "derived", notes[c][0], notes[c][1])
        for r in ["MEX", "ALLY", "CHN"]:
            add("capacity", key, r, y, CAP[y][r][c] * 1000, unit, "input", "stand-in", "see demand rows",
                f"No capacity row. Rule: {HEAD} x own demand (headroom). " + ("MEX: Mexico's capacity is the decisive missing input (it supplies 24-58% of US transformer imports by value, by HS class, check rows); this rule will under-supply it." if r == "MEX" else "") +
                ("CHN: T488 (>half of world capacity, 2025) and firm outputs (TBEA 420 GVA T370, China XD 188 GVA T373) are consistent with it." if r == "CHN" else ""))
        add("capacity", key, "ROW", y, CAP[y]["ROW"][c] * 1000, unit, "input", "stand-in", "T489",
            f"India ~400 GVA (T489, SECONDARY, 2025 article, year not stated) + {HEAD} x non-India ROW demand (India share of ROW by line km {in_frac:.3f}); split by ROW demand shares.")

# core making and winding wire capacity (stand-in 1.2 x need of assembly capacity)
for y in YRS:
    for r in REG:
        need_core = sum(CAP[y][r][c] * R[c][0] for c in CLS) * 1000
        need_wire = sum(CAP[y][r][c] * R[c][3] for c in CLS) * 1000
        add("capacity", "core_capacity", r, y, 1.2 * need_core, "t core/yr", "input", "stand-in", "recipe;cap_mva rows;H62;H63;H77-H78;H277-H280",
            "No tonnage row (GAPS: Section 232 supplier table redacted; Mexican plants give only capex/floor area H277-H280). Rule: 1.2 x core steel needed by the region's assembly capacity. Overstates US (imports were 75% of wound and 54% of stacked core purchases in 2019, H62-H63, check) and understates MEX/Canada core shops.")
        add("capacity", "wire_capacity", r, y, 1.2 * need_wire, "t Cu-eq/yr", "input", "stand-in", "recipe;cap_mva rows",
            "No magnet-wire capacity row (GAPS). Rule: 1.2 x Cu-eq needed by the region's assembly capacity; copper and aluminium routes share it.")

# ---------------------------------------------------------------- production (check)
add("production", "goes_t", "CHN", 2023, v("G44"), "t", "check", "direct", "G44;G50;G51;G39", "Qianzhan SECONDARY. Conflicts: Fastmarkets 620,000 t / 56% of world (G50, G51, likely a high-grade subset); IEA 'about a third of world' (G39, 2024). Model output: GOES production by region.")
add("production", "goes_t", "CHN", 2024, v("G45"), "t", "check", "direct", "G45;G46", "Preliminary; CSM H1 2024 1,385,000 t (G46) corroborates the scale.")
add("production", "goes_hib_t|shougang", "CHN", 2024, v("G53"), "t", "check", "direct", "G53", "One firm, HiB only; floor.")
add("production", "amorphous_t", "CHN", 2023, v("G109"), "t", "check", "derived", "G109", "Yunlu only: 95,751/1.0941.")
add("production", "amorphous_t", "CHN", 2024, v("G107"), "t", "check", "direct", "G107", "Yunlu only.")
add("production", "goes_t", "US", 2023, "", "t", "check", "direct", "G5;G12;G11", "Not public (redacted, G5); Cliffs met 12-20% of US GOES demand 2015-19 (G12), ~20% 2020-21 (G11).")
add("production", "transformer_mva", "CHN", 2023, v("T485") * 1000, "MVA", "check", "direct", "T485", "Not independent: also used as CHN demand. Only CHN net exports are a real check.")
add("production", "transformer_mva", "CHN", 2024, v("T486") * 1000, "MVA", "check", "direct", "T486", "Lower bound; also used as CHN demand.")
add("production", "transformer_mva|tbea", "CHN", 2024, v("T370") * 1000, "MVA", "check", "direct", "T370", "Transformers and reactors, one firm.")
add("production", "transformer_mva|chinaxd", "CHN", 2024, v("T373") * 1000, "MVA", "check", "derived", "T372;T373", "One firm; 2025 output / 1.2481.")
add("production", "lpt_units", "US", 2019, v("T172"), "units", "check", "direct", "T172;T176", "Pre-window reference: 122-153 units/yr 2015-19 (T176).")
add("production", "shipments_usd|naics335311", "US", 2022, v("T447"), "USD", "check", "direct", "T447;T450", "All transformer types; Texas 5.6% (T450). No MVA.")

# ---------------------------------------------------------------- cost (input)
FX = 300e9 / v("T487")  # CNY per USD implied by T487
goes_cost = {}
for y in YRS:
    us = (v("D92") + v("D97")) / 2
    ally = {2023: (v("G323") + v("G324") + v("G326")) / 3, 2024: (v("G328") + v("G329") + v("G331")) / 3}[y]
    chn = {2023: v("G325"), 2024: v("G330")}[y]
    goes_cost[y] = dict(US=us, ALLY=ally, CHN=chn, ROW=chn)
    add("cost", "cost_usd_per_t|goes", "US", y, us, "USD/t", "input", "derived", "D92;D97;G320;G322;G327;G332;D91;D96",
        f"Mean of DOE spot at the final rule (2023-24): M3 {v('D92')}, 23hib090 {v('D97')} (D92, D97). Evidence: US export unit value {v('G320') if y==2023 else v('G322')} (G320/G322); Canada's import unit value from US {v('G327') if y==2023 else v('G332')} (G327/G332). 2018-22 averages: M3 3,748, HiB 3,836, 23pdr085 4,674 (D91, D96, D98).")
    add("cost", "cost_usd_per_t|goes", "ALLY", y, ally, "USD/t", "input", "derived", "G323;G324;G326" if y == 2023 else "G328;G329;G331",
        "Mean CIF unit value of ALLY-origin GOES: US imports from Korea and Japan, Mexico imports from Japan (customs value, excludes duty).")
    add("cost", "cost_usd_per_t|goes", "CHN", y, chn, "USD/t", "input", "direct", "G325" if y == 2023 else "G330",
        "CIF unit value of Mexico's imports from China (the only China-origin unit value).")
    add("cost", "cost_usd_per_t|goes", "ROW", y, chn, "USD/t", "input", "stand-in", "G145;G198",
        "No 2023-24 ROW unit value; rule = CHN. 2020 values were Brazil 1,587 and Russia 1,776 USD/t (derived from G144/G145, G197/G198) vs Japan 2,101 (G195/G196): ROW below ALLY then.")
    add("cost", "cost_usd_per_t|amorphous_core", "US", y, v("D101"), "USD/t", "input", "direct", "D101;D100", "DOE spot, finished amorphous cores (ribbon + core making). 2018-22 avg 4,453 (D100).")
    add("cost", "cost_usd_per_t|amorphous_core", "CHN", y, 14755 / FX, "USD/t", "input", "derived", "G110;T487",
        f"Yunlu revenue per t of ribbon and products 14,755 CNY/t (2024, includes cores) / {FX:.3f} CNY/USD (implied by T487's 300bn CNY = $43.54bn).")
    for r in ["ALLY", "ROW"]:
        add("cost", "cost_usd_per_t|amorphous_core", r, y, v("D101") if r == "ALLY" else 14755 / FX, "USD/t", "input", "stand-in", "", f"Rule: {'US' if r=='ALLY' else 'CHN'} value.")
    for r in ["US", "ALLY", "CHN", "ROW", "MEX"]:
        g = goes_cost[y].get(r, goes_cost[y]["US"])
        add("cost", "cost_usd_per_t|stacked_core_adder", r, y, g * (1 / 0.825 - 1), "USD/t over GOES", "input", "derived" if r == "US" else "stand-in", "G82;H74;H99",
            f"GOES is 75-90% of lamination cost (G82): adder = GOES x (1/0.825 - 1) = 0.212 x {g:,.0f}. Stacking is done in-house at LPT plants (H99), so laminations + stacking ~ cutting cost. {'Rule outside US: same ratio on the region GOES cost' + (' (MEX: US GOES cost)' if r=='MEX' else '') + '.' if r!='US' else ''}")
        add("cost", "cost_usd_per_t|wound_core_adder", r, y, g * (1 / 0.55 - 1), "USD/t over GOES", "input", "derived" if r == "US" else "stand-in", "G83;H75;D111",
            f"GOES is 50-60% of core cost (G83): adder = GOES x (1/0.55 - 1) = 0.818 x {g:,.0f}. Low alternative: DOE's step-lap processing adder 220.5 USD/t (D111), which leaves labour in the transformer.")
    add("cost", "cost_usd_per_t|wire_cu", "US", y, v("D105"), "USD/t Cu", "input", "direct", "D105;D103;H139;H140;H141",
        "DOE spot copper strip 2023-24 (D105); 2018-22 avg: rectangular enamelled 10,516, round 10,163, strip 9,767 (D103, H139-H141).")
    add("cost", "cost_usd_per_t|wire_al", "US", y, v("D107"), "USD/t Al", "input", "direct", "D107;D106;D108",
        f"DOE spot aluminium strip 2023-24 (D107) = {v('D107')/AL2CU:,.0f} USD per t Cu-eq; Al rectangular wire 6,878 (2018-22, D108).")
    add("cost", "cost_usd_per_t|wire_premium_over_cathode", "ALL", y, "", "USD/t", "input", "stand-in", "", "Stand-in needed: no cathode or ingot price row (GAPS: magnet wire premium paywalled).")
    add("cost", "price_usd_per_t|copper_cathode", "ALL", y, "", "USD/t", "input", "stand-in", "D45;D46", "Stand-in needed: only the BLS copper mill shapes index (D45 580.0, D46 619.0).")
    add("cost", "price_usd_per_t|aluminium", "ALL", y, "", "USD/t", "input", "stand-in", "", "Stand-in needed: no row.")
    add("cost", "price_usd_per_t|steel", "ALL", y, v("D110"), "USD/t", "input", "direct", "D110;H148", "DOE tank/enclosure steel, 2018-22 average (fabricated input; no slab price row).")
    add("cost", "price_usd_per_t|mineral_oil", "ALL", y, v("D109"), "USD/t", "input", "direct", "D109", "DOE base price.")

# transformer value and non-material adder (US, 2019 basis; held constant: PPI is a check)
p_ru2 = 1456 / 0.025  # USD/MVA
gp, cup, alp = v("D96"), v("D103"), v("D106")
val = dict(distribution=p_ru2 * dist_mass / RU["RU2"], padmount=p_ru2 * pad_mass / RU["RU2"])
lpt_val = 851e6 / (750 * lpt_kva)
mpt_val = v("T230") / mpt_mva
val["substation"] = w_lpt * lpt_val + (1 - w_lpt) * mpt_val
val["gsu"] = lpt_val
val["reactor"] = lpt_val
adder = {c: val[c] - R[c][0] * gp - R[c][1] * (alp if R[c][2] == "aluminium" else cup) for c in CLS}
cx_val = 9.22e9 / FX / (v("T373") * 1e3)
cx_adder = cx_val - R["substation"][0] * goes_cost[2024]["CHN"] - R["substation"][1] * v("D105")
cn_ratio = cx_adder / adder["substation"]
for y in YRS:
    for c in CLS:
        u = "USD/MVAr" if c == "reactor" else "USD/MVA"
        src = dict(distribution="H160;T226;T227;D96;D106", padmount="H160;H163;H164", substation="T245;T246;T230;D129;D130", gsu="T245;T246", reactor="T246;T508")[c]
        nn = dict(distribution=f"DOE MSP of the lowest-cost GOES 25 kVA design $1,456 (H160) = {p_ru2:,.0f}/MVA, scaled by fleet mass {dist_mass:.3f}/{RU['RU2']:.3f} -> {val['distribution']:,.0f}. Cross-check 2019: liquid DT sales $2.5bn / >1M units / 42.86 kVA <= 58,330/MVA (T226, T227).",
                  padmount=f"Rule: RU2 MSP per MVA scaled by mass ({pad_mass:.3f}/{RU['RU2']:.3f}) -> {val['padmount']:,.0f}.",
                  substation=f"LPT: 2019 apparent consumption $851M / 750 units / {lpt_kva:.1f} MVA = {lpt_val:,.0f} (T246, T245); 10-100 MVA: $500,000 average (T230) / {mpt_mva:.1f} MVA = {mpt_val:,.0f}; weights {w_lpt:.3f}/{1-w_lpt:.3f} -> {val['substation']:,.0f}. Conflicts with DOE 2010 $2-7.5M per 75-500 MVA unit (D129-D130: 15,000-26,700/MVA).",
                  gsu=f"Rule: LPT value {lpt_val:,.0f}/MVA (no GSU price row; prices rose 45% for GSU vs 77% power 2019-25, T265-T266, check).",
                  reactor="Rule: LPT value per MVA. CREZ installed cost 55 USD/kVAr = 55,000/MVAr (2010, T508) includes substation works: upper bound.")[c]
        add("cost", "value_usd_per_mva|" + c, "US", y, val[c], u, "input", "derived" if c in ("distribution", "substation") else "stand-in", src, nn + " Price basis 2019 (2018-22 materials for DOE); not escalated: the PPI path (D9-D14) is a check.")
        add("cost", "assembly_adder_usd_per_mva|" + c, "US", y, adder[c], u, "input", "derived", src + ";D96;D103;D106",
            f"Value {val[c]:,.0f} - core {R[c][0]:.4f} t x GOES 3,836 (HiB 2018-22, D96) - conductor {R[c][1]:.4f} t x {'Al 3,968 (D106)' if R[c][2]=='aluminium' else 'Cu 10,516 (D103)'}. Covers labour, tank, oil, insulation, bushings, overhead, margin (materials 48% of shipments, D118).")
        for r, ratio, meth, why in [("ALLY", 1.0, "stand-in", "Rule: US adder (no ALLY cost row)."),
                                    ("MEX", 1.0, "stand-in", "Rule: US adder (no Mexican cost row); Mexico's lower labour cost is not represented."),
                                    ("CHN", cn_ratio, "derived", f"US adder x {cn_ratio:.3f}: China XD 2024 transformer revenue CNY 9.22bn / 187.6 GVA (T374, T373) / {FX:.3f} = {cx_val:,.0f} USD/MVA, less substation materials at CHN GOES and US Cu prices = {cx_adder:,.0f}, vs US substation adder {adder['substation']:,.0f}. China 2024 prices vs US 2019 prices, so understates China's advantage."),
                                    ("ROW", cn_ratio, "stand-in", "Rule: CHN ratio.")]:
            add("cost", "assembly_adder_usd_per_mva|" + c, r, y, adder[c] * ratio, u, "input", meth, "T373;T374;T487" if r in ("CHN", "ROW") else "", why)

# ---------------------------------------------------------------- tariff (input)
d24 = (366 - 270) / 366  # Sep 27 - Dec 31 2024
TAR = []
def tar(good, orig, y, val_, method, ids, note):
    add("tariff", f"tariff|{good}|{orig}->US", orig if orig != "ALL" else "ALL", y, val_, "fraction ad valorem", "input", method, ids, note)
for y in YRS:
    tar("goes", "CHN", y, 0.25 if y == 2023 else 0.25 + 0.25 * d24, "direct" if y == 2023 else "derived", "G135;D85;D201;D208",
        "Section 232 steel 25% (G135, D85); MFN free (D201, D202)." + ("" if y == 2023 else f" Plus Section 301 +25% on Chinese GOES from 2024-09-27 (D208): time-weighted 0.25 + 0.25 x {d24:.3f}; 0.50 at year end."))
    tar("goes", "ROW", y, 0.25, "direct", "G135;D85;D173;D205", "232 steel 25%. Brazil and Argentina had arrangements (quotas) ended in 2025 (D173); Russia's 70% (D205) is in the 2026 HTSUS, start not in rows.")
    tar("goes", "ALLY", y, 0.0, "derived", "G135;D173", "Canada exempt; EU, Japan, UK tariff-rate quotas and Korea's quota (arrangements ended 2025-03-12, D173): in-quota 0. Over-quota 25% (G135). Quota volumes not in rows.")
    tar("goes", "MEX", y, 0.0, "derived", "D173", "Mexico exempt until 2025-03-12 (D173).")
    tar("amorphous", "ALL", y, "", "stand-in", "", "No HTS or 232 row for amorphous ribbon; stand-in: same as GOES by origin.")
    tar("cores", "CHN", y, 0.25, "direct", "D206;H80;D200;D85", "HTS 8504.90.96: MFN free (H80, D200); not under 232 in 2023-24 (D85); Section 301 List 1 +25% (D206, shown in the 2026 HTSUS; List 1 dates from 2018).")
    for o in ["ALLY", "MEX", "ROW"]:
        tar("cores", o, y, 0.0, "direct", "H80;D200;D85", "MFN free; no 232 on cores/laminations until 2025-08-18 (H281, D179-D181).")
    for good, hts, mfn, mid in [("distribution", "8504.21", 0.0, "D194"), ("padmount", "8504.22", 0.0, "D195"), ("substation", "8504.23", 0.016, "D196"), ("gsu", "8504.23", 0.016, "D196")]:
        tar(good, "CHN", y, mfn + 0.25, "derived", f"{mid};D206", f"HTS {hts} MFN {mfn} ({mid}) + Section 301 List 1 25% (D206). No 232 until 2025-08-18 (D85, D177-D178).")
        tar(good, "ALLY", y, mfn, "direct", mid, f"MFN {mfn}. KORUS/Australia FTAs would give 0 (not in rows).")
        tar(good, "ROW", y, mfn, "direct", mid, f"MFN {mfn}.")
        tar(good, "MEX", y, 0.0, "derived", "D217", "USMCA duty-free entry (D217 names it; qualifying goods).")
    tar("reactor", "ALL", y, "", "stand-in", "T155", "HS 8504.50: no MFN/301 row. Stand-in: use the 8504.23 rates by origin.")
    tar("wire_cu", "CHN", y, 0.25, "direct", "D206;D189;H283", "HTS 8544.11 Section 301 List 1 +25% (D206); MFN not in rows; 8544.11 not under 232 copper (H283) nor in the 2026 annexes (D189).")
    tar("wire_cu", "OTHER", y, "", "stand-in", "", "MFN for 8544.11 not in rows (stand-in needed; non-China origins).")
    tar("wire_al", "ALL", y, "", "stand-in", "H282;D182", "MFN for 8544.19 not in rows; 232 aluminium derivative only from 2025-08-18 (H282, D182).")
    tar("steel", "ALL", y, 0.25, "direct", "G135;D173", "232 steel 25%; Canada and Mexico exempt and other arrangements until 2025-03-12 (D173).")
    tar("aluminium", "ALL", y, 0.10, "direct", "G135", "232 aluminium 10%; Canada and Mexico exempt.")
# later measures, marked with their start year
for (good, orig, y, val_, ids, note) in [
    ("steel", "ALL", "2025-03-12", 0.25, "D173", "From 2025-03-12: 25% with no country arrangements (Canada, Mexico, EU, Japan, Korea, UK, Brazil, Argentina, Australia ended)."),
    ("steel", "ALL", "2025-06-04", 0.50, "D174;D175", "From 2025-06-04: 50% (UK stays 25%). Same key, later in 2025: use 0.50 from June."),
    ("cores", "ALL", 2025, 0.50, "H281;D179;D180;D181", "From 2025-08-18: laminations, stacked and wound cores are 232 steel derivatives, 50% on steel content."),
    ("substation", "ALL", 2025, 0.50, "D177", "From 2025-08-18: HTS 8504.23 is a 232 steel derivative, 50% on steel content."),
    ("wire_al", "ALL", 2025, 0.50, "H282;D182", "From 2025-08-18: 8544.19 and 8504.90 aluminium derivatives, 50% on aluminium content."),
    ("copper_semis", "ALL", 2025, 0.50, "D176;H283", "From 2025-08-01: 50% on semi-finished copper (7408 wire rod); copper winding wire 8544.11 not listed."),
    ("goes", "ALL", 2026, 0.50, "D183;D184;D185;D186", "From 2026-04-06: 232 on full customs value; GOES (7225.11, 7226.11) in Annex I-A at 50% (UK 25%; 10% if all-US metal)."),
    ("distribution", "ALL", 2026, 0.25, "D187;D188", "From 2026-04-06: 8504.21/.22/.32/.33 and cores in Annex I-B at 25% of full value (UK 15%)."),
    ("substation", "ALL", 2026, 0.15, "D190;D191", "From 2026-04-06 to 2027-12-31: 8504.23 and 8504.34 in Annex III, MFN + 232 capped at 15%; Annex I-B 25% from 2028-01-01."),
    ("goes", "ROW", 2026, 0.70, "D205", "Russian GOES and copper wire: 70% in lieu of column 2 (2026 HTSUS; start date not in rows)."),
    ("all_non232", "MULTI", 2026, 0.10, "D211;D212;D213;D214;D215;D216;D217", "Section 122 10% 2026-02-24 to 07-24; then Section 301 forced-labour 10-12.5% from 2026-07-24 (Japan/Korea 12.5%, China 12.5%); 232 goods and USMCA duty-free goods exempt."),
]:
    add("tariff", f"tariff|{good}|{orig}->US", orig, y, val_, "fraction ad valorem", "input", "direct", ids, note + " Not in force in 2023-24.")

# ---------------------------------------------------------------- trade (check)
def tr(key, reg, y, val_, unit, ids, note):
    add("trade", key, reg, y, val_, unit, "check", "derived" if "+" in ids or ";" in ids else "direct", ids, note)
tr("import_t|goes|WORLD->US", "WORLD", 2023, v("G156") + v("G211"), "t", "G156;G211", "HS 722511 + 722611, US imports.")
tr("import_t|goes|ALLY->US", "ALLY", 2023, v("G158") + v("G160") + v("G213") + v("G215"), "t", "G158;G160;G213;G215", "Korea 12,437 + Japan 632+13,337 + Canada 1,693.")
tr("import_t|goes|MEX->US", "MEX", 2023, v("G217"), "t", "G217", "")
tr("import_t|goes|ROW->US", "ROW", 2023, v("G161"), "t", "G161", "Brazil (>=600 mm); 1,250 t of the total unattributed.")
tr("import_t|goes|WORLD->US", "WORLD", 2024, v("G162") + v("G219"), "t", "G162;G219", "")
tr("import_t|goes|ALLY->US", "ALLY", 2024, v("G164") + v("G166") + v("G221") + v("G168") + v("G223") + v("G224") + v("G225"), "t", "G164;G166;G221;G168;G223;G224;G225", "Korea, Japan, Czechia, Germany, Canada, Poland; 1,274 t unattributed.")
tr("export_t|goes|US->ALLY", "ALLY", 2023, v("G185") + v("G240"), "t", "G185;G240", "US exports to Canada.")
tr("export_t|goes|US->MEX", "MEX", 2023, v("G186") + v("G239"), "t", "G186;G239", "")
tr("export_t|goes|US->WORLD", "WORLD", 2023, v("G183") + v("G237"), "t", "G183;G237", "")
tr("export_t|goes|US->ALLY", "ALLY", 2024, v("G189") + v("G244"), "t", "G189;G244", "")
tr("export_t|goes|US->MEX", "MEX", 2024, v("G190") + v("G245"), "t", "G190;G245", "")
tr("export_t|goes|US->WORLD", "WORLD", 2024, v("G187") + v("G242"), "t", "G187;G242", "")
tr("import_t|goes|WORLD->MEX", "WORLD", 2023, v("G296") + v("G309"), "t", "G296;G309", "Mexico's imports.")
tr("import_t|goes|CHN->MEX", "CHN", 2023, v("G298"), "t", "G298", "")
tr("import_t|goes|ALLY->MEX", "ALLY", 2023, v("G299"), "t", "G299", "Japan.")
tr("import_t|goes|WORLD->MEX", "WORLD", 2024, v("G300") + v("G311"), "t", "G300;G311", "")
tr("import_t|goes|CHN->MEX", "CHN", 2024, v("G302"), "t", "G302", "")
tr("import_t|goes|ALLY->MEX", "ALLY", 2024, v("G303"), "t", "G303", "Japan.")
tr("import_t|goes|WORLD->CAN", "WORLD", 2023, v("G262") + v("G279"), "t", "G262;G279", "Canada's imports (Canada is ALLY).")
tr("import_t|goes|US->CAN", "US", 2023, v("G264"), "t", "G264", "")
tr("import_t|goes|CHN->CAN", "CHN", 2023, v("G266"), "t", "G266", "")
tr("import_t|goes|ALLY->CAN", "ALLY", 2023, v("G265") + v("G267"), "t", "G265;G267", "Japan + Korea.")
tr("import_t|goes|WORLD->CAN", "WORLD", 2024, v("G268") + v("G281"), "t", "G268;G281", "")
tr("import_t|goes|US->CAN", "US", 2024, v("G271"), "t", "G271", "")
tr("import_t|goes|CHN->CAN", "CHN", 2024, v("G272"), "t", "G272", "")
tr("import_t|goes|ALLY->CAN", "ALLY", 2024, v("G270"), "t", "G270", "Japan.")
for y, ids in [(2023, ("G341", "G342", "G333", "G334", "G337", "G338", "G353", "G354", "G347", "G348", "G351", "G352", "G355", "G356")),
               (2024, ("G343", "G344", "G335", "G336", "G339", "G340", "G345", "G346", "G349", "G350", None, None, "G357", "G358"))]:
    tr("export_t|goes|CHN->WORLD", "CHN", y, v(ids[0]) + v(ids[1]), "t", f"{ids[0]};{ids[1]}", "China's GOES exports.")
    tr("export_t|goes|JPN->WORLD", "ALLY", y, v(ids[2]) + v(ids[3]), "t", f"{ids[2]};{ids[3]}", "Japan.")
    tr("export_t|goes|KOR->WORLD", "ALLY", y, v(ids[4]) + v(ids[5]), "t", f"{ids[4]};{ids[5]}", "Korea.")
    tr("export_t|goes|DEU->WORLD", "ALLY", y, v(ids[6]) + v(ids[7]), "t", f"{ids[6]};{ids[7]}", "Germany.")
    tr("export_t|goes|POL->WORLD", "ALLY", y, v(ids[8]) + v(ids[9]), "t", f"{ids[8]};{ids[9]}", "Poland.")
    if ids[10]:
        tr("export_t|goes|IND->WORLD", "ROW", y, v(ids[10]) + v(ids[11]), "t", f"{ids[10]};{ids[11]}", "India.")
    tr("import_t|goes|WORLD->IND", "ROW", y, v(ids[12]) + v(ids[13]), "t", f"{ids[12]};{ids[13]}", "India's imports.")
# transformers to the US by HS and origin region
TMAP = {"850421": {2023: dict(WORLD=("T7", "T8"), MEX=("T9", "T10"), ALLY=[("T11", "T12"), ("T15", "T16"), ("T17", "T18")], ROW=[("T13", "T14")], CHN=("T19", "T20")),
                   2024: dict(WORLD=("T21", "T22"), MEX=("T25", "T26"), ALLY=[("T23", "T24"), ("T29", "T30"), ("T31", "T32")], ROW=[("T27", "T28")], CHN=("T33", "T34"))},
        "850422": {2023: dict(WORLD=("T41", "T42"), MEX=("T43", "T44"), ALLY=[("T45", "T46"), ("T49", "T50")], ROW=[("T47", "T48")], CHN=("T51", "T52")),
                   2024: dict(WORLD=("T53", "T54"), MEX=("T55", "T56"), ALLY=[("T57", "T58"), ("T61", "T62")], ROW=[("T59", "T60")], CHN=("T63", "T64"))},
        "850423": {2023: dict(WORLD=("T71", "T72"), MEX=("T73", "T74"), ALLY=[("T75", "T76"), ("T77", "T78"), ("T79", "T80"), ("T85", "T86")], ROW=[("T81", "T82")], CHN=("T83", "T84")),
                   2024: dict(WORLD=("T87", "T88"), MEX=("T89", "T90"), ALLY=[("T91", "T92"), ("T95", "T96"), ("T97", "T98"), ("T101", "T102")], ROW=[("T93", "T94")], CHN=("T99", "T100"))},
        "850434": {2023: dict(WORLD=("T129", "T130"), MEX=("T131", "T132"), ALLY=[("T133", "T134"), ("T135", "T136"), ("T137", "T138"), ("T139", "T140")], CHN=("T141", "T142")),
                   2024: dict(WORLD=("T143", "T144"), MEX=("T145", "T146"), ALLY=[("T147", "T148"), ("T149", "T150"), ("T153", "T154")], CHN=("T151", "T152"))}}
cls_of = {"850421": "distribution (<=650 kVA liquid)", "850422": "650-10,000 kVA liquid (padmount, large DT, small power)", "850423": ">10 MVA liquid (substation, gsu)", "850434": "dry >500 kVA"}
for hs, yd in TMAP.items():
    for y, d in yd.items():
        for reg, ids in d.items():
            ids = ids if isinstance(ids, list) else [ids]
            usd = sum(v(a) for a, b in ids); un = sum(v(b) for a, b in ids)
            idstr = ";".join(a + ";" + b for a, b in ids)
            tr(f"import_usd|{hs}|{reg}->US", reg, y, usd, "USD", idstr, cls_of[hs] + ("; ALLY = listed partners only (Korea, Canada, Taiwan, Austria, Netherlands, Germany, Switzerland as shown)" if reg == "ALLY" else ""))
            tr(f"import_units|{hs}|{reg}->US", reg, y, un, "units", idstr, cls_of[hs] + ("; quantities partly estimated (isQtyEstimated)" if hs == "850422" else ""))
for y, ids in [(2023, dict(WORLD="T158", CHN="T159", MEX="T160", ALLY="T161;T162")), (2024, dict(WORLD="T163", CHN="T164", MEX="T165", ALLY="T166;T167"))]:
    for reg, i in ids.items():
        tr(f"import_usd|850450|{reg}->US", reg, y, sum(v(x) for x in i.split(";")), "USD", i, "Inductors incl. reactors; dominated by small electronic inductors: not a shunt-reactor flow.")
for y, ids in [(2023, dict(WORLD="H13", MEX="H14", ALLY="H15", CHN="H16")), (2024, dict(WORLD="H17", MEX="H18", ALLY="H19", CHN="H20"))]:
    for reg, i in ids.items():
        tr(f"import_usd|850490|{reg}->US", reg, y, v(i), "USD", i, "HS 850490 transformer/inductor/converter parts: cores are only part of it (10-digit not available, GAPS). ALLY = Canada.")
for y, ids in [(2023, dict(WORLD="H36", MEX="H37", ALLY="H38;H40", CHN="H39")), (2024, dict(WORLD="H41", MEX="H42", ALLY="H43;H45", CHN="H44"))]:
    for reg, i in ids.items():
        kg = sum(float(rows.loc[x, "note"].split("net weight ")[1].split(" kg")[0].replace(",", "")) for x in i.split(";"))
        tr(f"import_t|wire_cu|{reg}->US", reg, y, kg / 1000, "t", i, "HS 854411 copper winding wire, all uses (motors too). ALLY = Canada + Germany.")
for y, ids in [(2023, dict(WORLD="H52", MEX="H53")), (2024, dict(WORLD="H54", MEX="H55"))]:
    for reg, i in ids.items():
        kg = float(rows.loc[i, "note"].split("net weight ")[1].split(" kg")[0].replace(",", ""))
        tr(f"import_t|wire_al|{reg}->US", reg, y, kg / 1000, "t", i, "HS 854419 winding wire other than copper, all uses.")
for y, ids in [(2023, dict(CHN="T456", ALLY="T457;T459;T460;T461;T462", ROW="T458", MEX="T463")), (2024, dict(CHN="T464", ALLY="T465;T467;T470;T471", ROW="T466;T469", MEX="T468"))]:
    for reg, i in ids.items():
        tr(f"export_usd|850423|{reg}->WORLD", reg, y, sum(v(x) for x in i.split(";")), "USD", i, "Top exporters reporting to Comtrade (US not returned); ALLY = Korea, Italy, Austria, Germany, Croatia as listed.")
tr("export_usd|850423|WORLD->WORLD", "WORLD", 2023, v("T400"), "USD", "T400;T401;T402", "Global >10 MVA trade USD 13.5bn; China 25%, top four 50%.")
# import shares (check)
for key, reg, y, val_, ids, note in [
    ("import_share|lpt", "US", 2019, v("T177"), "T177;T245;T246", "82% of LPT units (73% by value, T246). Pre-window reference."),
    ("import_share|lpt", "US", 2024, 1 - v("T221"), "T221;T300", "Domestic ~20% (NIAC; Siemens Energy) -> imports ~80%."),
    ("import_share|power", "US", 2025, v("T259"), "T259", "Wood Mackenzie estimate, SECONDARY."),
    ("import_share|distribution", "US", 2025, v("T260"), "T260", "Wood Mackenzie estimate, SECONDARY."),
    ("import_share|distribution", "US", 2024, 0.275, "D152", "25-30% (CRS), midpoint."),
    ("import_share|distribution_liquid", "US", 2024, 1 - v("D71"), "D71", "85% domestic manufacturing (DOE)."),
    ("import_share|lvdt", "US", 2024, 1 - v("D72"), "D72", "Low-voltage dry-type: 15% domestic."),
    ("import_share|mvdt", "US", 2024, 1 - v("D73"), "D73", ""),
    ("import_share|mpt_10_100", "US", 2019, v("T232"), "T232", "Unit and value basis. Pre-window; used to size 2019 demand base."),
    ("import_share|liquid_le10mva", "US", 2019, v("T228"), "T228;T229", "18% sales basis; 20.6% production basis."),
    ("import_share|all_transformers", "US", 2019, v("T211"), "T211;D169", ""),
    ("import_share|wound_core", "US", 2019, v("H62"), "H62;H119", "Commerce survey 75%; DOE 2024 says 100% (H119): not one series."),
    ("import_share|stacked_core", "US", 2019, v("H63"), "H63;H118", "54%; DOE 2024 says 80% (H118) after the domestic supplier left in 2020."),
    ("import_share|cores", "US", 2024, 0.625, "D153", "Half to three-quarters (CRS), midpoint."),
    ("import_share|goes", "US", 2019, v("G6"), "G6;G13;G14;D164", "44% counting GOES in imported cores; 80% (G13), 88% laminations (G14), <20% raw strip by tonnage (D164): different definitions."),
]:
    add("trade", key, reg, y, val_, "fraction", "check", "direct" if ";" not in ids else "derived", ids, note)

# ---------------------------------------------------------------- lead time
LT = [
    ("lead_time", "build_yr|goes_plant", "ALL", 2023, 4.0, "yr", "input", "derived", "G38;D82;G27;G57;G66", "3-5 yr (IEA G38); 3-4 (D82); Nippon 3.5-4 (G57); JFE India 3-5 (G66); Cliffs furnaces ~5 (G27). Midpoint 4."),
    ("lead_time", "build_yr|amorphous_line", "ALL", 2023, 37 / 12, "yr", "input", "direct", "G96;G103", "Metglas +75,000 t in <37 months (G96, upper bound); a doubling inside an existing plant took ~4 months (G103)."),
    ("lead_time", "build_yr|core_line", "ALL", 2023, 1.5, "yr", "input", "derived", "H120;G78;G79", "Winding machines and core tables 1-2 yr (H120); a lamination line is $1.5-2M per ~2,500 t/yr (G78, G79)."),
    ("lead_time", "build_yr|transformer_plant_new", "ALL", 2023, 2.65, "yr", "input", "derived", "T390;T299;T333;T388;T386", "New US plants 2-3.3 yr announcement to first output (T299, T333, T388); BIS 2020: at least 4 yr to establish LPT capability (T386). Midpoint of 2-3.3."),
    ("lead_time", "build_yr|transformer_line_existing", "ALL", 2023, 1.1, "yr", "input", "direct", "T312;T341;T389", "New line in an existing plant 1.1 yr (Prolec Shreveport T312); range 0.3 (T341) to 1.1."),
    ("lead_time", "order_to_delivery_wk|goes", "US", 2019, 5, "weeks", "check", "direct", "G133", ""),
    ("lead_time", "order_to_delivery_wk|goes", "US", 2021, 12, "weeks", "check", "direct", "G134", ""),
    ("lead_time", "order_to_delivery_mo|lpt", "US", 2019, 12, "months", "check", "direct", "T209;T186;T187", "<1 yr (T209); 2014: 5-12 domestic, 6-20 non-domestic (T186, T187)."),
    ("lead_time", "order_to_delivery_mo|lpt", "US", 2022, 24, "months", "check", "direct", "T393", ">2 yr, lower bound."),
    ("lead_time", "order_to_delivery_mo|lpt", "US", 2023, 36, "months", "check", "direct", "T207;T208;T424;T445", "36 commonly quoted, max 60 (T207, T208); transmission 3 yr (T424); up to ~4 yr (T445)."),
    ("lead_time", "order_to_delivery_mo|lpt", "US", 2024, 36, "months", "check", "derived", "T215;T216;T396", "2-4 yr (T215), midpoint; one plant 5 yr (T216); IEA up to 4 yr (T396)."),
    ("lead_time", "order_to_delivery_wk|substation_gsu", "US", 2021, 50, "weeks", "check", "direct", "T217", "Wood Mackenzie SECONDARY."),
    ("lead_time", "order_to_delivery_wk|substation_gsu", "US", 2024, 120, "weeks", "check", "direct", "T218;T219", "Average; range 80-210 (T219). SECONDARY."),
    ("lead_time", "order_to_delivery_wk|gsu", "US", 2025, 143, "weeks", "check", "direct", "T269", "Q2 2025; power 128 (T270)."),
    ("lead_time", "order_to_delivery_mo|power_50mva", "WORLD", 2019, 11, "months", "check", "direct", "T414", ""),
    ("lead_time", "order_to_delivery_mo|power_50mva", "WORLD", 2023, 18, "months", "check", "direct", "T415", ">18, lower bound."),
    ("lead_time", "order_to_delivery_mo|distribution", "US", 2019, 2.5, "months", "check", "derived", "T425;T429;T418;T391", "2-3 (T425); 3 median 2018 (T429); 2-4 (T418); 3-6 (T391)."),
    ("lead_time", "order_to_delivery_mo|distribution", "US", 2022, 12, "months", "check", "direct", "T430;T426;T392;T394;T419", "12 median (T430, T426); 12-24 (T392)."),
    ("lead_time", "order_to_delivery_mo|distribution", "US", 2023, 24, "months", "check", "derived", "T421;T431;T432;T438;T440;T443;T254", "18-24 (T431); >24 (T421); 24-48 (T438, T440); 130-134 wk (T432); 188 wk (T443). Sources disagree; 24 as central."),
    ("lead_time", "order_to_delivery_mo|distribution", "US", 2024, 24, "months", "check", "direct", "T433;D150", ">2 yr (T433); ~2 yr (D150); 30 weeks by Q2 2025 (D151)."),
    ("lead_time", "order_to_delivery_mo|bushings", "US", 2021, 5, "months", "check", "direct", "H109;D146;T377", "Up to 5; up to 2 yr in 2026 (T377)."),
    ("lead_time", "shipping_mo|lpt", "WORLD", 2023, 6, "months", "input", "direct", "T420;T188", "Up to 6 months international shipping (T420); last 5-10 miles 1-3 months (T188). Transit for imports."),
    ("lead_time", "manufacture_wk|lpt", "US", 2021, 14, "weeks", "input", "derived", "T185", "12-16 weeks if materials available, midpoint."),
]
for r in LT:
    add(*r)

df = pd.DataFrame(A)
df.to_csv(OUT + "anchors.csv", index=False, quoting=csv.QUOTE_MINIMAL)
print(len(df), "rows"); print(df.groupby(["group", "role"]).size())

# ---------------------------------------------------------------- consistency check
print("\nrecipes:", {c: tuple(round(x, 4) if isinstance(x, float) else x for x in R[c]) for c in CLS})
print("dist_mass", dist_mass, "CORE_SH", CORE_SH, "AL_SH", AL_SH, "w_lpt", w_lpt)
for y in YRS:
    print(y, "US demand GVA", {c: round(US[y][c], 1) for c in CLS}, "tot", round(sum(US[y][c] for c in CLS if c != 'reactor'), 1))
    for r in REG:
        core = sum(DEM[y][r][c] * R[c][0] for c in CLS) * 1000
        print(y, r, "dem GVA", round(sum(DEM[y][r][c] for c in CLS if c != 'reactor'), 1), "core t", round(core), "cap GVA", round(sum(CAP[y][r][c] for c in CLS if c != 'reactor'), 1))
    wcore = sum(DEM[y][r][c] * R[c][0] for r in REG for c in CLS) * 1000
    print(y, "WORLD core t", round(wcore), "intensity t/MVA", round(wcore / (iea(y) * 1000), 4))
    uscore = {c: US[y][c] * R[c][0] * 1000 for c in CLS}
    print(y, "US core by class", {c: round(x) for c, x in uscore.items()})
print("values", {c: round(val[c]) for c in CLS}, "adders", {c: round(adder[c]) for c in CLS}, "cn_ratio", round(cn_ratio, 3), "cx_val", round(cx_val), "FX", round(FX, 3))
print("goes caps", goes_us, goes_chn, goes_row, goes_ally)

for y in YRS:
    capcore = {c: CAP[y]["US"][c] * R[c][0] * 1000 for c in CLS}
    print(y, "US core need at US assembly capacity", {c: round(x) for c, x in capcore.items()}, round(sum(capcore.values())))
    print(y, "US cap GVA by class", {c: round(CAP[y]["US"][c], 1) for c in CLS})
alt = (1 + v("T261")) / (1 + v("T266"))
print("real power growth if T261 is value", alt, "US sub 2023 alt", (lpt_sub19 + mpt19) * alt ** (4 / 6))
print("lpt_sub19", lpt_sub19, "mpt19", mpt19, "gsu19", gsu19, "dist19", dist19, "dist_cap", dist_cap_us, "pad_cap", pad_cap_us)
