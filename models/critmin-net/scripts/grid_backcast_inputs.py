"""The transformer chain's backcast inputs and checks (critmin_net.grid), from the frozen rows in
data/grid_2023_2024/, read by id: writes data/grid_backcast/anchors.csv, one row per (group, key, region, year) with
its role (input, or a check held out of the inputs), method (direct, derived or stand-in), the row ids used and a
note saying how. Inputs use no 2023-2024 trade, import shares or lead times, and no price but as a cost (revenue per
kVA from makers' filings, trade unit values of steel); nothing is set to reproduce an observed share. The second
collection (2026-12-09: plants, capacity and revenue per kVA outside the US, tariffs outside the US, GOES producers,
freight by origin) replaces the first run's stand-ins where it gives a value. The third (2026-12-10: national output,
makers and plants; installed transformer fleets and generation capacity) gives capacity outside the US from output
over utilisation, and demand outside the US from what grids install. Run: python scripts/grid_backcast_inputs.py, then scripts/freeze_raw.py.

critmin-net is built on Erick C. Jones Jr.'s formulation, from an early six-stage lithium prototype by Sara Alavi.
"""
import csv
import math
import re
import statistics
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
                   "demand.csv", "costs_prices_policy.csv", "plants_mexico.csv", "plants_allies.csv",
                   "plants_row_china.csv", "policy_outside_us.csv", "goes_producers.csv",
                   "us_plants_freight.csv", "national_output.csv", "makers.csv", "plant_facts.csv",
                   "installed_fleet_major.csv", "installed_fleet_other.csv", "qualification.csv", "orders.csv",
                   "doe_certification.csv", "plants_canada.csv", "lead_times_origin.csv", "us_imports_by_partner.csv",
                   "makers_destinations.csv", "plants_distribution.csv"]]).set_index("id")


def v(i):
    """value_std of a row as float (first number of a range)."""
    s = rows.loc[i, "value_std"].replace(",", "")
    return float(s.split("-")[0]) if s else float("nan")


def vmid(i):
    """value_std of a row as float, the midpoint of a range."""
    a = [float(x) for x in rows.loc[i, "value_std"].replace(",", "").split("-")]
    return sum(a) / len(a)


def vnote(i):
    """the last number in a row's note, for rows whose value is written there (the PPI annual means)."""
    return float(re.findall(r"[0-9]+(?:\.[0-9]+)?", rows.loc[i, "note"].replace(",", ""))[-1])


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

# ---------------------------------------------------------------- demand (outside the US): what grids install
# Network transformers (distribution, substation) from published fleets: the year's stock change plus the retirements
# a fleet of its growth implies, or the gross additions where a grid publishes them. Countries with no published fleet
# take the median fleet per GW of generation and the median fleet growth. Step-ups (padmount, gsu) from generation
# added. No trade and no output enter; world demand is checked against IEA's range and against the makers' output.
def iea(y):
    return 2400 + (3500 - 2400) * (y - 2016.5) / (2026 - 2016.5)


LIFE = 40  # years: grid components (M121), LPT use-life (M98)


def ret(g):
    """retirements per unit of stock, for a fleet grown at rate g over a lifetime: g / (e^(gL) - 1), 1/L at g = 0."""
    g = min(max(g, 0.0), 0.12)
    return 1 / LIFE if g < 1e-9 else g / (math.exp(g * LIFE) - 1)


EMBER = {"total": "total generation capacity (all sources)", "wind": "wind capacity", "solar": "solar PV capacity"}
_em = rows[rows.source_title.str.contains("Ember") & rows.good.isin(list(EMBER.values()))]


def eid(country, y, s="total"):
    """the Ember yearly row (installed_fleet_other.csv) for a country's capacity at year end, or None."""
    m = _em[(_em.country == country) & (_em.good == EMBER[s]) & (_em.year == str(y))]
    assert len(m) <= 1, (country, y, s)
    return m.index[0] if len(m) else None


def gen(country, y, s="total"):
    """year-end generation capacity, GW (Ember). Ember has no 2024 row for Turkey: 2023 grown as in 2023 (stand-in)."""
    i = eid(country, y, s)
    if i is None:
        assert y == 2024, (country, y, s)
        return gen(country, 2023, s) ** 2 / gen(country, 2022, s)
    return v(i)


ALLY_C = ["EU", "Japan", "South Korea", "Canada", "Australia", "United Kingdom", "Taiwan (China)"]  # the tariffs'
# MEMB["ALLY"] and Taiwan: its makers (Fortune) are in the allies' capacity and its exports in their trade checks, so
# its demand is theirs too (in the rest of the world until 2026-12-11)
REG_C = {"US": ["United States"], "MEX": ["Mexico"], "CHN": ["China"], "ALLY": ALLY_C}


def gen_r(r, y, s="total"):
    """a region's generation capacity, GW; ROW is the world less the other four."""
    if r == "ROW":
        return gen("World", y, s) - sum(gen_r(q, y, s) for q in REG_C)
    return sum(gen(c, y, s) for c in REG_C[r])


def gids(r, y):
    return ";".join(i for i in (eid(c, k) for c in (REG_C.get(r, []) + (["World"] + sum(REG_C.values(), []) if r == "ROW" else [])) for k in (y - 1, y)) if i)


cn_g24 = float(re.search(r"增长([0-9.]+)%", rows.loc["Y116", "note"]).group(1)) / 100   # NEA: 35 kV+ capacity +6.7% in 2024
cn_d22 = v("Y122") / (v("Y122") / v("Y120")) ** (1 / 4)                                 # 2022 between 2019 and 2023
HV_SH = v("Y117") / v("Y116")   # China 2024 (NEA, one report): 220 kV+ public over 35 kV+ substation capacity
# (Ember country, region, class, year-end stock MVA by year, gross additions MVA by year, coverage multiplier,
#  long-run growth if a longer series gives it, row ids, what it is)
FLEET = [
    ("China", "CHN", "substation", {2022: v("Y52"), 2023: v("Y53"), 2024: v("Y53") * (1 + cn_g24)}, {}, 1.0,
     (v("Y53") / v("Y49")) ** (1 / 4) - 1, "Y49;Y52;Y53;Y116", "CEC yearbook 35 kV+ (AC and DC); 2024 = 2023 x NEA's +6.7%"),
    ("China", "CHN", "distribution", {2022: cn_d22, 2023: v("Y122"), 2024: v("Y124")}, {}, 1.0,
     (v("Y124") / v("Y120")) ** (1 / 5) - 1, "Y120;Y122;Y124", "NEA 10 kV users' transformer capacity; 2022 interpolated 2019-2023 (stand-in)"),
    ("South Korea", "ALLY", "substation", {2022: v("Y201") + v("Y202") + v("Y203"), 2023: v("Y205") + v("Y206") + v("Y207"),
     2024: v("Y209") + v("Y210") + v("Y211")}, {}, 1.0, None, "Y201;Y202;Y203;Y205;Y206;Y207;Y209;Y210;Y211", "KEPCO 765/345/154 kV"),
    ("South Korea", "ALLY", "distribution", {2022: v("Y232"), 2023: v("Y234"), 2024: v("Y236")}, {}, 1.0,
     (v("Y236") / v("Y218")) ** (1 / 9) - 1, "Y218;Y232;Y234;Y236", "KEPCO distribution"),
    ("Italy", "ALLY", "substation", {2024: v("Z14")}, {}, 1.0, None, "Z14", "Terna (June 2024)"),
    ("Italy", "ALLY", "substation", {2023: v("Z16"), 2024: v("Z20")}, {}, 1.0, None, "Z16;Z20", "e-Distribuzione HV/MV"),
    ("Italy", "ALLY", "distribution", {2023: v("Z18"), 2024: v("Z22")}, {}, 1.0, None, "Z18;Z22", "e-Distribuzione MV/LV"),
    ("Spain", "ALLY", "substation", {2023: v("Z1"), 2024: v("Z2")}, {}, 1 / HV_SH, None, "Z1;Z2;Y116;Y117", "REE transmission, scaled to all voltages"),
    ("Germany", "ALLY", "substation", {2022: v("Z29"), 2023: v("Z30"), 2024: v("Z33")}, {}, 1 / HV_SH, None, "Z29;Z30;Z33;Y116;Y117", "TSOs, scaled to all voltages"),
    ("Mexico", "MEX", "substation", {2023: v("Y261") + v("Y264"), 2024: v("Y259") + v("Y263")}, {}, 1.0, None, "Y259;Y261;Y263;Y264", "CFE transmission and distribution power transformers"),
    ("Mexico", "MEX", "distribution", {2023: v("Y266"), 2024: v("Y265")}, {}, 1.0, None, "Y265;Y266", "CFE distribution"),
    ("Türkiye", "ROW", "substation", {2022: v("Y240"), 2023: v("Y243"), 2024: v("Y246")}, {}, 1.0, None, "Y240;Y243;Y246", "TEİAŞ 400/154/66 kV"),
    ("Türkiye", "ROW", "distribution", {2023: v("Y253")}, {}, 1.0, None, "Y253", "TEDAŞ, all owners"),
    ("Saudi Arabia", "ROW", "substation", {2023: v("Z62"), 2024: v("Z63")}, {}, 1.0, None, "Z62;Z63", "SEC transmission"),
    ("Saudi Arabia", "ROW", "distribution", {2023: v("Z69"), 2024: v("Z70")}, {}, 1.0, None, "Z69;Z70", "SEC distribution"),
    ("Pakistan", "ROW", "substation", {2023: v("Z286") + v("Z291") + v("Z301"), 2024: v("Z287") + v("Z292") + v("Z302")}, {}, 1.0, None,
     "Z286;Z287;Z291;Z292;Z301;Z302", "NGC, DISCO grid stations, K-Electric (30 June)"),
    ("Pakistan", "ROW", "distribution", {2022: v("Z306"), 2023: v("Z308"), 2024: v("Z310")}, {}, 1.0, None, "Z306;Z308;Z310", "DISCO distribution (30 June)"),
    ("South Africa", "ROW", "substation", {2022: v("Z89"), 2023: v("Z86")}, {}, 1.0, None, "Z86;Z89", "Eskom transmission (31 March after)"),
    ("South Africa", "ROW", "distribution", {2023: v("Z87")}, {}, 1.0, None, "Z87", "Eskom distribution"),
    ("Viet Nam", "ROW", "substation", {2023: v("Z193"), 2024: v("Z194")}, {}, 1.0, None, "Z193;Z194", "EVN 500/220/110 kV"),
    ("Indonesia", "ROW", "substation", {2023: v("Z239")}, {2023: v("Z238"), 2024: v("Z224")}, 1.0, None, "Z224;Z238;Z239", "PLN, gross additions"),
    ("Indonesia", "ROW", "distribution", {2022: v("Z232"), 2023: v("Z233"), 2024: v("Z234")}, {}, 1.0, None, "Z232;Z233;Z234", "PLN distribution"),
    ("Brazil", "ROW", "substation", {2022: v("Y287"), 2023: v("Y288"), 2024: v("Y289")}, {2023: v("Y281"), 2024: v("Y282")}, 1 / HV_SH, None,
     "Y281;Y282;Y287;Y288;Y289;Y116;Y117", "ONS Rede Básica 230 kV+, gross additions, scaled to all voltages"),
    ("India", "ROW", "substation", {2023: v("Y177") * 1000}, {2023: v("Y161"), 2024: v("Y166")}, 1 / HV_SH, (v("Y177") / v("Y176")) ** (1 / 10) - 1,
     "Y161;Y166;Y176;Y177;Y116;Y117", "CEA 220 kV+, gross additions FY Apr-Mar, scaled to all voltages"),
    ("Thailand", "ROW", "substation", {2024: v("Z252")}, {}, 1.0, None, "Z252", "EGAT 500-115 kV"),
    ("The Philippines", "ROW", "substation", {2024: v("Z256")}, {}, 1.0, None, "Z256", "NGCP 69-500 kV"),
]
NETC = ("distribution", "substation")


def own_g(f):
    if f[6] is not None:
        return f[6]
    ys = sorted(f[3])
    return (f[3][ys[-1]] / f[3][ys[0]]) ** (1 / (ys[-1] - ys[0])) - 1 if len(ys) > 1 else None


GMED = {c: statistics.median(own_g(f) for f in FLEET if f[2] == c and f[1] != "CHN" and own_g(f) is not None) for c in NETC}


def fleet_d(f, y):
    """a fleet's demand in year y, MVA: gross additions if published, else the stock change plus retirements; a fleet
    without the year before grows at its own growth (or the median) from its stock."""
    c, S_, G_, cov = f[2], f[3], f[4], f[5]
    g = own_g(f)
    g = GMED[c] if g is None else g
    if y in G_:
        d = G_[y]
    elif y in S_ and y - 1 in S_:
        d = S_[y] - S_[y - 1] + S_[y - 1] * ret(g)
    else:
        d = S_[max((k for k in S_ if k <= y), default=min(S_))] * (g + ret(g))
    return max(d, 0.0) * cov


_ks = {}
for f in FLEET:
    if f[1] != "CHN":
        y_ = max(f[3])
        _ks.setdefault((f[0], f[2]), []).append((f[3][y_] * f[5], gen(f[0], y_)))
KPG = {c: statistics.median(sum(s for s, _ in L) / L[0][1] for (_, cc), L in _ks.items() if cc == c) for c in NETC}  # MVA per GW
NET = {}
for y in YRS:
    for r in ["MEX", "ALLY", "CHN", "ROW"]:
        for c in NETC:
            fs = [f for f in FLEET if f[1] == r and f[2] == c]
            meas = sum(fleet_d(f, y) for f in fs)
            gm = sum(gen(cty, y) for cty in {f[0] for f in fs})
            gr = gen_r(r, y)
            un = 0.0 if r in ("MEX", "CHN") else KPG[c] * max(gr - gm, 0.0) * (GMED[c] + ret(GMED[c]))
            NET[r, c, y] = (meas, un, gm, gr, fs)
# step-ups: NREL's 1.18 MVA per MW (M298) on wind and utility solar (padmount) and on every plant but distributed
# solar (the main or generator step-up); distributed solar's share from the US (EIA utility-scale against Ember's total)
STEP = v("M298")
DSH = {y: 1 - v(u) / (gen("United States", y, "solar") - gen("United States", y - 1, "solar")) for y, u in ((2023, "Y312"), (2024, "Y315"))}


def adds(r, y, s="total"):
    return max(gen_r(r, y, s) - gen_r(r, y - 1, s), 0.0)


def gross(r, y):
    """gross generation added, GW: China's as published (CEC); elsewhere Ember's net plus retirements at the growth."""
    if r == "CHN":
        return v("Y96") if y == 2023 else v("Y112")
    return adds(r, y) + gen_r(r, y - 1) * ret((gen_r(r, 2024) / gen_r(r, 2022)) ** 0.5 - 1)


def wind_solar(r, y):
    if r == "CHN" and y == 2023:
        return v("Y104"), v("Y106")
    if r == "CHN":  # CEC gives 2024's wind and solar together: split as Ember's additions split
        w, s = adds(r, y, "wind"), adds(r, y, "solar")
        return v("Y113") * w / (w + s), v("Y113") * s / (w + s)
    return adds(r, y, "wind"), adds(r, y, "solar")


GENL = {}
for y in YRS:
    for r in ["MEX", "ALLY", "CHN", "ROW"]:
        w, s = wind_solar(r, y)
        gr_ = gross(r, y)
        GENL[r, y] = dict(padmount=STEP * (w + s * (1 - DSH[y])) * 1000, gsu=STEP * (gr_ - DSH[y] * s) * 1000, w=w, s=s, gross=gr_)
DEM = {}
for y in YRS:
    rr = US[y]["reactor"] / US[y]["substation"]
    DEM[y] = {"US": dict(US[y])}
    for r in ["MEX", "ALLY", "CHN", "ROW"]:
        d = {c: (NET[r, c, y][0] + NET[r, c, y][1]) / 1000 for c in NETC}
        d["padmount"], d["gsu"] = GENL[r, y]["padmount"] / 1000, GENL[r, y]["gsu"] / 1000
        d["reactor"] = d["substation"] * rr
        DEM[y][r] = {c: d[c] for c in CLS}
    wtot = sum(DEM[y][r][c] for r in REG for c in CLS if c != "reactor")
    cn_out = v("T485" if y == 2023 else "T486")
    add("demand", "demand_mva|total", "WORLD", y, wtot * 1000, "MVA", "check", "derived", "M101;M102;T485;T486",
        f"Sum of the regions' demand, {wtot:,.0f} GVA. Checks: IEA additions plus replacements 2.4 TVA/yr (2012-21 average; M101) to 3.5 TVA/yr "
        f"(2022-30 APS; M102), linear {iea(y):,.0f} GVA; China's output {cn_out:,.0f} GVA against China's demand {sum(DEM[y]['CHN'][c] for c in CLS if c != 'reactor'):,.0f} GVA.")
    for r in ["MEX", "ALLY", "CHN", "ROW"]:
        tot = sum(DEM[y][r][c] for c in CLS if c != "reactor")
        add("demand", "demand_mva|total", r, y, tot * 1000, "MVA", "input", "derived", "see class rows", f"Sum of the classes, {tot:,.0f} GVA (reactors apart).")
        for c in NETC:
            meas, un, gm, gr, fs = NET[r, c, y]
            ids = ";".join(dict.fromkeys(";".join(f[7] for f in fs).split(";"))) + ";M121;M98;" + gids(r, y)
            parts = "; ".join(f"{f[0]} {f[8]} {fleet_d(f, y):,.0f}" for f in fs)
            un_txt = (f" Countries with no published fleet ({gr - gm:,.0f} of the region's {gr:,.0f} GW, Ember): median {c} fleet per GW "
                      f"{KPG[c]:,.0f} MVA x their GW x (median fleet growth {GMED[c]:.3f} + retirements {ret(GMED[c]):.4f}) = {un:,.0f} MVA (stand-in)."
                      if un else "")
            add("demand", "demand_mva|" + c, r, y, (meas + un), "MVA", "input", "derived" if not un else "stand-in", ids,
                f"Published fleets, the year's stock change plus retirements at g / (e^(40g) - 1) for a fleet grown at g over a 40-year life "
                f"(M121, M98), or gross additions where published: {parts} MVA (sum {meas:,.0f}).{un_txt} Utility fleets: customer-owned "
                f"transformers and unpublished voltage levels are left out, so this is a floor where coverage is partial.")
        G = GENL[r, y]
        src = ("Y96;Y104;Y106" if y == 2023 else "Y112;Y113") if r == "CHN" else gids(r, y)
        add("demand", "demand_mva|padmount", r, y, G["padmount"], "MVA", "input", "stand-in", src + ";M298;Y312;Y315;Z1214;Z1215;Z1216",
            f"Wind {G['w']:,.1f} GW + solar {G['s']:,.1f} GW added x (1 - distributed share {DSH[y]:.2f}) x {STEP} MVA/MW (NREL step-up ratio, M298). "
            f"Distributed share from the US (1 - EIA utility-scale solar / Ember's solar added: Y312, Y315; stand-in for every region). "
            + ("CEC gross additions." if r == "CHN" else "Ember net additions (Wind, Solar)."))
        add("demand", "demand_mva|gsu", r, y, G["gsu"], "MVA", "input", "stand-in", src + ";M298;M121",
            f"Gross generation added {G['gross']:,.1f} GW less distributed solar ({DSH[y]:.2f} x {G['s']:,.1f}) x {STEP} MVA/MW (M298's step-up ratio, applied "
            f"to the main or generator step-up; stand-in: a generator step-up is rated near MW / power factor 0.85-0.9). "
            + ("CEC gross additions." if r == "CHN" else "Ember net additions plus retirements at the region's 2022-24 growth over a 40-year life (stand-in)."))
        add("demand", "demand_mvar|reactor", r, y, DEM[y][r]["reactor"] * 1000, "MVAr", "input", "stand-in", "M228;M229;M230",
            f"Substation demand x the US reactor MVAr per substation MVA ({rr:.4f}).")

# ---------------------------------------------------------------- capacity
CAP = {y: {r: {} for r in REG} for y in YRS}
goes_us = v("G1") * v("G21")
goes_row = v("S85") * 1000 + v("G61") + v("S99") * 1000
goes_chn = {2023: v("S8") * 1000, 2024: v("S7") * 1000}
goes_eu = {2023: v("S52") * 1000, 2024: v("S53") * 1000}
goes_jp, goes_kr = vmid("S78") * 1000, v("S80") * 1000
goes_ally = {y: goes_eu[y] + goes_jp + goes_kr for y in YRS}
for y in YRS:
    add("capacity", "goes_capacity", "US", y, goes_us, "t/yr", "input", "derived", "G1;G21;G5;G30;D156",
        "Cleveland-Cliffs electrical steel capacity 226,796 t (GOES+NOES, G1) x 70% of its electrical steel going to distribution transformer cores (G21, SECONDARY), taken as the GOES share. GOES-only capacity is redacted (G5). US Steel's InduX line is mostly NOES (D156): 0. G30 (+30-40% GOES from under-used capacity, 2026) says output was well below capacity.")
    add("capacity", "goes_capacity", "CHN", y, goes_chn[y], "t/yr", "input", "derived", "S7;S8;S1;S6;G43;G49",
        "China Society for Metals electrical-steel statistics as printed in Wangbian Electric's annual reports: 338 wan t in 2024 (S7); 2023 = 2024 less the printed +64 wan t (S8). Output 2,637 kt (2023, S1) and 2,952 kt (2024, S6) fit under it (utilisation 0.96, 0.87). Replaces the first run's stand-in (2019 output 1.78 Mt + Baosteel's addition, G43, G49).")
    add("capacity", "goes_capacity", "ROW", y, goes_row, "t/yr", "input", "derived", "S85;G61;S99;G58",
        "Russia about 332,000 t (2019-20, Eurofer's estimate in EU Reg. 2022/58, S85; NLMK disputed it; NLMK VIZ alone 170,000, G58) + India thyssenkrupp Nashik 50,000 (G61, before JFE's expansion) + Brazil Aperam Timoteo 60,000 (S99). Others: no row, so a lower bound.")
    add("capacity", "goes_capacity", "ALLY", y, goes_ally[y], "t/yr", "input", "derived", "S52;S53;S78;S80;S50",
        f"EU {goes_eu[y]:,.0f} t (thyssenkrupp and Stalprodukt, 100% of EU output; EU Reg. 2026/2133, S52, S53) + Japan 350,000-410,000 t, midpoint {goes_jp:,.0f} (Nippon Steel and JFE, 2019-20, S78) + Korea {goes_kr:,.0f} t (POSCO, 2019-20, Eurofer's estimate, S80). No GOES mill in Canada, the UK, Taiwan or Australia in the rows. Replaces the residual of a 2020 world total (G31).")
    add("capacity", "goes_capacity", "MEX", y, 0, "t/yr", "input", "direct", "G40", "No GOES producer in Mexico among the 13 non-US makers (G40).")
    add("capacity", "goes_capacity", "WORLD", y, goes_us + goes_row + goes_chn[y] + goes_ally[y], "t/yr", "input", "derived", "S7;S8;S52;S53;S78;S80;S85;G61;S99;G1;G21",
        "Sum of regions. The 2020 world total was 3.8 Mt (G31).")
    am = dict(US=v("G93"), CHN=v("S103") * 1000 if y == 2023 else v("G106"), ALLY=v("G97") - v("G93") - v("G106"), ROW=0, MEX=0)
    amn = dict(US=("G93;D67;G101", "Metglas installed 45,000 t (G93 SECONDARY; DOE D67), after its 2023 doubling (G101)."),
               CHN=("S103;G106;S102", "Qingdao Yunlu design capacity 90,000 t/yr in 2023 (S103, 2023 report) and 105,000 t/yr in 2024 (G106, 2024 report); 2023 output 87,515 t (S102) fits under it. AT&M's new 10 kt line is 2025 (G114)."),
               ALLY=("G97;G93;G106;G104", "Residual of world ~225,000 t (G97; DOE elsewhere 150,000-250,000) - US - CHN. Proterial/Hitachi Metals Japan (G104 historic)."),
               ROW=("", "No row."), MEX=("", "No row."))
    for r in REG:
        add("capacity", "amorphous_capacity", r, y, am[r], "t/yr", "input", "direct" if r in ("US", "CHN") else "stand-in", amn[r][0], amn[r][1])
    add("capacity", "amorphous_capacity", "WORLD", y, v("G97"), "t/yr", "input", "direct", "G97", "~225,000 t; range 150,000-250,000.")

# ---------------------------------------------------------------- production (check)
add("production", "goes_t", "CHN", 2023, v("S1") * 1000, "t", "check", "direct", "S1;S16;G44;G50;G51;G39", "China Society for Metals statistics as printed in Wangbian Electric's annual report (S1); Zhiyan 2,650 kt (S16). Conflicts: Qianzhan 2,960,000 t (G44, SECONDARY), Fastmarkets 620,000 t (G50); IEA's 'about a third of world' (G39) does not fit.")
add("production", "goes_t", "CHN", 2024, v("S6") * 1000, "t", "check", "direct", "S6;G45;G46", "China Society for Metals via Wangbian's report (S6); Qianzhan's preliminary 3,180,000 t (G45).")
add("production", "goes_hib_t|shougang", "CHN", 2024, v("G53"), "t", "check", "direct", "G53", "One firm, HiB only; floor.")
add("production", "amorphous_t", "CHN", 2023, v("S102") * 1000, "t", "check", "direct", "S102;G109", "Yunlu only: amorphous ribbon and its products (S102); replaces G109's derivation.")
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
cn_ratio = cx_adder / adder["substation"]   # the first run's China ratio (China 2024 against the US 2019 basis), kept as a record
# Second collection: each region's non-material cost per MVA against the US's on one price basis. A maker's revenue
# per kVA less core steel and conductor at the year's prices, over the US value of the same class, escalated from its
# 2019 basis by the US transformer PPI (D9, D13, D14), less the same materials at US prices. The ratio scales the US
# adder (2019 basis) of every class. Mexico: the US adder less the labour saved at Mexican wages.
PPI = {y: vnote("D13" if y == 2023 else "D14") / vnote("D9") for y in YRS}
CU = v("D105")


def nonmat(value, c, goes):
    return value - R[c][0] * goes - R[c][1] * (v("D107") if R[c][2] == "aluminium" else CU)


REV = {  # region: (reference class, US basis year, {year: revenue per MVA}, ids, what)
    "CHN": ("substation", None, {2023: (v("W186") + v("W151")) / 2 * 1000, 2024: (v("W187") + v("W152")) / 2 * 1000},
            "W186;W187;W151;W152;D9;D13;D14;D105",
            "China XD (sales basis, W186/W187) and TBEA (output basis, W151/W152), mean"),
    "ROW": ("substation", 2024, {y: sum(v(i) for i in ("W590", "W591", "W592", "W593", "W325")) / 5 * 1000 for y in YRS},
            "W590;W591;W592;W593;W325;D9;D14;D105",
            "TARIL, Voltamp, Indo Tech (FY2024-25), Atlanta (FY2023-24) and Astor's power transformers (2025), mean; against the US 2024 basis, both years"),
}
RATIO = {}
for r, (rc, yb, rev, ids, what) in REV.items():
    for y in YRS:
        yy = yb or y
        RATIO[r, y] = nonmat(rev[y], rc, goes_cost[yy][r]) / nonmat(val[rc] * PPI[yy], rc, goes_cost[yy]["US"])
# The allies by class (2026-12-11): Japan's ex-works production value per kVA by size band (METI, A147-A152), each
# against the US value of the same class at the same year's prices. Distribution and pad-mount units take Japan's
# distribution band; substation units its 10-100 MVA and 100 MVA-and-over bands at the US substation value's weights
# (w_lpt); step-up units and reactors the 100 MVA-and-over band. Until then every class took the large band's ratio.
JPV = {2023: dict(dist="A147", mid="A148", large="A149"), 2024: dict(dist="A150", mid="A151", large="A152")}


def ally_rev(c, y):
    """(reference class, Japan's value per MVA of that class, ids) for the allies' class c in year y."""
    j = JPV[y]
    if c in ("distribution", "padmount"):
        return "distribution", v(j["dist"]) * 1000, j["dist"]
    if c == "substation":
        return "substation", (w_lpt * v(j["large"]) + (1 - w_lpt) * v(j["mid"])) * 1000, j["mid"] + ";" + j["large"]
    return "gsu", v(j["large"]) * 1000, j["large"]


for y in YRS:
    for c in CLS:
        rc, rv, _ = ally_rev(c, y)
        RATIO["ALLY", y, c] = nonmat(rv, rc, goes_cost[y]["ALLY"]) / nonmat(val[rc] * PPI[y], rc, goes_cost[y]["US"])


def rat_c(r, c, y):
    """a region's non-material cost per MVA over the US's, for class c in year y."""
    return RATIO[r, y, c] if r == "ALLY" else RATIO[r, y]
L_SH = v("T214")
WAGE = {2023: v("X198"), 2024: v("X199")}


def regcost(r, c, y):
    """(adder, method, ids, note) for region r, class c, year y."""
    if r == "MEX":
        amt = adder[c] - L_SH * val[c] * (1 - WAGE[y])
        return (amt, "derived", "T214;X190;X191;X192;X193;X198;X199",
                f"US adder {adder[c]:,.0f} less labour saved: labour {L_SH:.2f} of manufacturing cost (US large power transformers, 2019, T214; applied to every class, a stand-in) x value {val[c]:,.0f} x (1 - Mexico/US hourly pay {WAGE[y]:.3f}; INEGI subsector 335 with benefits against BLS NAICS 335 without, X198/X199, so the saving is a lower bound).")
    if r == "ALLY":
        rc, rv, ids = ally_rev(c, y)
        return (adder[c] * rat_c(r, c, y), "derived", ids + ";D9;D13;D14;D105",
                f"US adder x {rat_c(r, c, y):.3f}: Japan's ex-works production value of the {rc} band, {rv:,.0f} USD/MVA (METI, {y}), less {rc} core steel at the allies' GOES cost and conductor at DOE's price = non-material cost, over the US {rc} value {val[rc]:,.0f} (2019 basis) x PPI {PPI[y]:.3f} less the same materials at US prices. Japan only; the yen was weak in 2023-24 (140-151 per USD), and a Japanese distribution unit is smaller than a US one, so more cost per kVA.")
    rc, yb, rev, ids, what = REV[r]
    return (adder[c] * RATIO[r, y], "derived", ids,
            f"US adder x {RATIO[r, y]:.3f}: {what}, {rev[y]:,.0f} USD/MVA, less {rc} core steel at the region's GOES cost and conductor at DOE's price = non-material cost, over the US {rc} value {val[rc]:,.0f} (2019 basis) x PPI {PPI[yb or y]:.3f} less the same materials at US prices. Revenue carries each maker's margin, and the PPI the US's 2022-24 scarcity, so both sides are prices of the same years.")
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
        for r in ("ALLY", "MEX", "CHN", "ROW"):
            amt, meth, ids, why = regcost(r, c, y)
            add("cost", "assembly_adder_usd_per_mva|" + c, r, y, amt, u, "input", meth, ids, why)

# ---------------------------------------------------------------- capacity: transformer assembly (input)
# After the costs: outputs given as values are turned into MVA at the regions' values per MVA.
dist_cap_us = v("T226") * (3000 / 70) / 1e6  # GVA, the 2019 floor
ermco = {2023: v("U33") - v("U31"), 2024: v("U34") - v("U31")}  # units/yr ERMCO added over its stated rate
dist_cap = {y: (v("T226") + ermco[y]) * (3000 / 70) / 1e6 for y in YRS}
CAPNOTE = {}
COMP = {}                                         # each year's capacity parts, for the qualified shares
dist19 = dist24 / g_dist ** 5
pad_cap_us = pad * dist_cap_us / dist19
lpt_cap = v("T174") * lpt_kva / 1000
mpt_cap = mpt_units19 * (1 - v("T232")) * mpt_mva / 1000
IN_FRAC = {y: gen("India", y) / gen_r("ROW", y) for y in YRS}  # India's share of ROW, by generation capacity (Ember)
UT = {"ALLY": {2023: [("A26", .961), ("A45;A47", .9499), ("A64;A67", .989), ("A88;A90", .909), ("A250;A252", .527)],
               2024: [("A27", .962), ("A46;A48", 1.0237), ("A65;A68", .985), ("A74;A77;A82", .8406), ("A89;A91;A99", 1.166)]},
      "ROW": {y: [("W16;W21;W17", .751), ("W16;W19;W22", .802), ("W33;W37;W36", .802), ("W34;W38;W36", .532),
                  ("W35;W39;W36", .894), ("W55;W57;W56;W96", 1.104), ("W94", .2673), ("W93;W94", .5006), ("W95", .8161),
                  ("W110;W111", .7844), ("W116;W117", .693), ("W122;W123", .1667), ("W435;W436", .7863)] for y in YRS},
      "CHN": {y: [("W239;W242", .882), ("W277;W278;W279;W280;W281;W287;W288", .557), ("K136;W141", 1.0)] for y in YRS}}
UTIL = {r: {y: statistics.median(x for _, x in UT[r][y]) for y in YRS} for r in UT}   # makers' output / capacity, as tabulated from the rows
U_US_IDS = {2023: "N660;N661;N662;N663", 2024: "N664;N665;N666;N667"}
U_US = {y: sum(v(i) for i in U_US_IDS[y].split(";")) / 4 for y in YRS}
JBAND = {2023: dict(distribution=["A106", "A109", "A112"], padmount=["A115", "A118"], large=["A121", "A124"]),
         2024: dict(distribution=["A127", "A130", "A133"], padmount=["A136", "A139"], large=["A142", "A145"])}
EUV = {2023: dict(distribution="A164", padmount="A168", large="A172"), 2024: dict(distribution="A166", padmount="A170", large="A174")}
KIND = {2023: "N48", 2024: "N59"}
SH_TR = v("T447") / (v("T447") + v("N844"))


def nid(i):
    """the next row id (METI's value row follows its MVA row)."""
    return i[0] + str(int(i[1:]) + 1)


def adder_y(r, c, y):
    """non-material cost per MVA at year y's prices: the US value escalated by the PPI less materials, scaled as the
    cost rows scale it."""
    nm = nonmat(val[c] * PPI[y], c, goes_cost[y]["US"])
    if r == "US":
        return nm
    if r == "MEX":
        return nm - L_SH * val[c] * PPI[y] * (1 - WAGE[y])
    return rat_c(r, c, y) * nm


def vpm(r, c, y):
    """value per MVA in region r at year y's prices: core steel, conductor and the non-material cost."""
    return R[c][0] * goes_cost[y].get(r, goes_cost[y]["US"]) + R[c][1] * (v("D107") if R[c][2] == "aluminium" else CU) + adder_y(r, c, y)


for y in YRS:
    CAP[y]["US"] = dict(distribution=dist_cap[y], padmount=pad_cap_us, substation=SUBSH * lpt_cap + mpt_cap, gsu=GSUSH * lpt_cap, reactor=0.0)
    CAPNOTE["US", "distribution", y] = ("derived", "T226;U31;U33;U34;M1;M2",
        f"2019 floor: liquid distribution transformer sales 'more than a million' units (T226), plus ERMCO's stated additions over its ~450,000 a year (U31, year not stated): to 650,000 in 2023 (U33) and an estimated 1 million in 2024 (U34), +{ermco[y]:,.0f} units, x 42.86 kVA mean in-service size (3.0 TVA / 70 million units, M2, M1) = {dist_cap[y]*1000:,.0f} MVA. Other makers' expansions give no units: a lower bound.")
    u_al, u_ro, u_cn, u_us = UTIL["ALLY"][y], UTIL["ROW"][y], UTIL["CHN"][y], U_US[y]
    ids_al, ids_ro, ids_cn = (";".join(i for i, _ in UT[r][y]) for r in ("ALLY", "ROW", "CHN"))

    def by_dem(r, tot, big_only=False):
        """split a total (GVA) over a region's classes by its demand; reactors with the large units."""
        d = DEM[y][r]
        base = sum(d[c] for c in CLS if c != "reactor")
        return {c: tot * d[c] / base for c in CLS}
    # the allies: Japan's output by band (METI), the EU's output value by band (PRODCOM) and Korea's general industrial
    # transformers (KOSIS) at Japan's own value per MVA of the band, over the makers' utilisation; plus the capacity of
    # Korea's four large makers and Fortune as published
    JB = JBAND[y]
    jp = {b: sum(v(i) for i in JB[b]) for b in JB}
    jv = {b: sum(v(nid(i)) for i in JB[b]) / jp[b] for b in JB}
    eu = {b: v(EUV[y][b]) / jv[b] for b in JB}
    krd = v(KIND[y]) / jv["distribution"]
    kor = sum(v(i) for i in ("P182", "P183", "P184", "P185"))
    # Taiwan: Fortune's capacity (A250) lumps distribution and power units. Its plan for 2023, 15,200 units (J22),
    # against the 12.8 GVA it sold in 2023 (A257, A259): at the US mean in-service distribution size, 42.86 kVA (M1,
    # M2), and the 10-100 MVA mean for power units, units P and D solve P + D = 15,200 and P x 31.6 + D x 0.043 =
    # 12,792 MVA, so distribution is D x 0.043 / 12,792 of its kVA. Taiwan's other makers (Shihlin, Tatung, Chung-Hsin,
    # Allis: no kVA published) from Fortune's share of Taiwan's output value by class (distribution J7, J9; power
    # J12, A261's note): Taiwan's capacity = Fortune's / its share.
    sold23 = v("A257") + v("A259")
    p_units = (sold23 - v("J22") * 3000 / 70 / 1000) / (mpt_mva - 3000 / 70 / 1000)
    fd_sh = (v("J22") - p_units) * 3000 / 70 / 1000 / sold23
    fortune_all = v("A250") / 1000
    fortune_d, fortune = fortune_all * fd_sh, fortune_all * (1 - fd_sh)
    tw_dsh = v("J7" if y == 2023 else "J9")
    tw_lsh = float(re.search(r"電力變壓器佔國內產值([0-9]+)%", rows.loc["J12" if y == 2023 else "A261", "note"]).group(1)) / 100
    tw_d, tw_l = fortune_d / tw_dsh, fortune / tw_lsh
    al_d = (jp["distribution"] + eu["distribution"] + krd) / u_al / 1000
    al_p = (jp["padmount"] + eu["padmount"]) / u_al / 1000
    # Canada (not in METI, PRODCOM or KOSIS): its large-unit plants' published output, units at the demand rules'
    # mean sizes, over the allies' utilisation: Hitachi Energy Varennes 45 a year (E13, 1971-2021 mean), Northern
    # Transformer 500 since 1981 (E51, to 2019: 39 years), Delta Star North's Hydro-Quebec contract 50 over 7 years
    # (E35, a floor for the plant). A lower bound: no plant publishes 2023-2024 output in MVA.
    can_l = (v("E13") * lpt_kva + (v("E51") / 39 + v("E35") / 7) * mpt_mva) / u_al / 1000
    al_l = (jp["large"] + eu["large"]) / u_al / 1000 + kor + tw_l + can_l
    # Canada's distribution plants, a lower bound as for its large units: Cam Tran, the largest, made a million units
    # in 1982-2023 (J101: 24,400 a year) at the US mean in-service size, 42.86 kVA (M1, M2); Pioneer Granby 1,200
    # three-phase pad-mounts a year before its expansion (E36: 2,400 after it, 'about 100 a month' before) at the
    # geometric mean of the bid sizes, 75-2,500 kVA (stand-in). Carte, PTI, CES and Siemens Energy Trois-Rivieres
    # publish no output.
    can_d = v("J101") / 41 * (3000 / 70) / u_al / 1e6
    can_p = v("E36") / 2 * math.sqrt(75 * 2500) / u_al / 1e6
    al_d, al_p = al_d + can_d + tw_d, al_p + can_p
    big = DEM[y]["ALLY"]["substation"] + DEM[y]["ALLY"]["gsu"]
    CAP[y]["ALLY"] = dict(distribution=al_d, padmount=al_p, substation=al_l * DEM[y]["ALLY"]["substation"] / big,
                          gsu=al_l * DEM[y]["ALLY"]["gsu"] / big, reactor=al_l * DEM[y]["ALLY"]["reactor"] / big)
    jvs = ", ".join(f"{b} {jv[b]:,.0f}" for b in JB)
    alids = ";".join(JB["distribution"] + JB["padmount"] + JB["large"]) + ";" + ";".join(EUV[y].values()) + f";{KIND[y]};P182;P183;P184;P185;A250;A257;A259;J22;J7;J9;J12;A261;J101;E36;E13;E51;E35;" + ids_al
    for c in CLS:
        CAPNOTE["ALLY", c, y] = ("derived", alids,
            f"Output over utilisation {u_al:.3f} (median of Korea's makers and Fortune, {y}). Japan (METI) {jp['distribution']:,.0f} / {jp['padmount']:,.0f} / {jp['large']:,.0f} MVA by band (standard and moulded; non-standard to 10 MVA; 10 MVA and over); EU (PRODCOM, <=650 kVA / 650 kVA-10 MVA / >10 MVA) value at Japan's value per MVA of the band ({jvs} USD/MVA) = {eu['distribution']:,.0f} / {eu['padmount']:,.0f} / {eu['large']:,.0f} MVA; Korea's general industrial transformers (KOSIS value, {KIND[y]}) at Japan's distribution value = {krd:,.0f} MVA (distribution). Distribution adds Canada's Cam Tran (J101) and pad-mounts Pioneer Granby (E36), {can_d:,.2f} and {can_p:,.2f} GVA, and Taiwan's {tw_d:,.1f} GVA (Fortune's distribution part {fortune_d:,.2f} GVA, {fd_sh:.3f} of its capacity by its 2023 units and kVA, J22, A257, A259, over its {tw_dsh:.2f} of Taiwan's distribution output, J7/J9). Large units add Korea's four makers' capacity {kor:,.0f} GVA (P182-P185), Taiwan's {tw_l:,.1f} GVA (Fortune's power part {fortune:,.1f} GVA, A250, over its {tw_lsh:.2f} of Taiwan's power output, J12/A261) and Canada's large-unit plants {can_l:,.1f} GVA (Varennes 45 units a year E13, Northern Transformer E51 and Delta Star North E35, at the demand rules' mean sizes, over utilisation: a lower bound). Large split substation:step-up by ALLY demand, reactors with them. Not measured: Korea's utility distribution transformers, Canada, the UK (small; its >10 MVA output is 0), Australia, Taiwan beyond Fortune: a lower bound. EU MVA at Japan's 2023-24 prices (a weak yen): at higher EU prices the EU's MVA would be lower.")
    # China: national output over its makers' utilisation (Sanbian, JSHP, TBEA), split by China's demand
    cn_out = v("T485" if y == 2023 else "T486")
    CAP[y]["CHN"] = by_dem("CHN", cn_out / u_cn)
    for c in CLS:
        CAPNOTE["CHN", c, y] = ("derived", ("T485" if y == 2023 else "T486;N10") + ";" + ids_cn,
            f"China's output {cn_out:,.0f} GVA ({'T485' if y == 2023 else 'T486, a lower bound'}; no NBS series) over utilisation {u_cn:.3f} (median of Sanbian 0.88 in 2024, JSHP 0.56 in 2025 and TBEA about 1.0 in 2025: output over 500 GVA, W141, against capacity about 500 GVA, K136) = {cn_out/u_cn:,.0f} GVA, split by China's demand. China holds 'about 60%' of world capacity and over half of output (N3, N5, N6, N9; no denominator stated); its 2025 output is put at about 3,000 GVA (N1).")
    # Mexico: the census's gross output of transformers and switchgear (class 335312), the transformer share of the
    # same pair in the US census, at the model's Mexican value per MVA, over US utilisation
    mx_v = v("N750") * SH_TR
    d = DEM[y]["MEX"]
    vb = sum(d[c] * vpm("MEX", c, y) for c in CLS if c != "reactor") / sum(d[c] for c in CLS if c != "reactor")
    mx_out = mx_v / vb / 1000
    CAP[y]["MEX"] = by_dem("MEX", mx_out / u_us)
    for c in CLS:
        CAPNOTE["MEX", c, y] = ("derived", "N747;N750;T447;N844;N845;" + U_US_IDS[y] + ";U4;U6;K7",
            f"INEGI's 2024 Economic Census (reference year 2023): gross output of class 335312 (transformers with switchgear) USD {v('N750')/1e9:.2f}bn (N750; 55,605 persons, N747) x the transformer share of transformers plus switchgear in the US 2022 Economic Census by value, {SH_TR:.3f} (T447, N844; 0.403 by employment, N845; a stand-in for Mexico's own split) = USD {mx_v/1e9:.2f}bn, over the model's Mexican value per MVA at Mexico's demand mix ({vb:,.0f} USD/MVA: materials at {y} prices plus Mexico's non-material cost) = {mx_out:,.0f} GVA output; over US utilisation {u_us:.3f} (Census QPC, NAICS 3353-9, {y}; Mexico has none) = {mx_out/u_us:,.0f} GVA, split by Mexico's demand." + (" 2024: the 2023 census output, the latest." if y == 2024 else "") + " Checks: Virginia Transformer's Chihuahua plants alone 22 GVA (U4, U6); Prolec employs 7,643 in Mexico (K7).")
    # rest of the world: India's capacity, Russia's output (Rosstat) and Brazil's (IBGE value at the model's value per
    # MVA) over utilisation, Turkey's plants; the rest of non-India demand made locally
    ind = v("T489")
    rus = v("W498" if y == 2023 else "W499") / 1000
    d = DEM[y]["ROW"]
    vb = sum(d[c] * vpm("ROW", c, y) for c in CLS if c != "reactor") / sum(d[c] for c in CLS if c != "reactor")
    bra = v("N803" if y == 2023 else "N828") / vb / 1000
    tur = (v("W342") + v("W343") / 2 + v("W355") + v("W363") + v("W365")) / 1000
    rowtot = sum(d[c] for c in CLS if c != "reactor")
    # Colombia (DANE's manufacturing survey, all plants): distribution transformers to 34.5 kV and power transformers
    # above it, output value at the model's value per MVA of the class
    col_d = v("J62" if y == 2023 else "J65") / vpm("ROW", "distribution", y) / 1000
    col_lv = float(re.search(r"= USD ([0-9.]+)M", rows.loc["J71" if y == 2023 else "J73", "note"]).group(1)) * 1e6
    col_l = col_lv / vpm("ROW", "substation", y) / 1000      # J71/J73 hold units; their notes the output value
    rest = max(0.0, (1 - IN_FRAC[y]) * rowtot - rus - bra - tur - col_d - col_l)
    rowcap = ind + (rus + bra + col_d + col_l) / u_ro + tur + rest / u_ro
    CAP[y]["ROW"] = by_dem("ROW", rowcap)
    for c in CLS:
        CAPNOTE["ROW", c, y] = ("derived", "T489;" + ("W498" if y == 2023 else "W499") + ";" + ("N803" if y == 2023 else "N828") + ";" + ("J62;J71" if y == 2023 else "J65;J73") + ";W342;W343;W355;W363;W365;" + ids_ro,
            f"India about 400 GVA (T489, SECONDARY, 300 makers organised and not, 2025) + Russia's output {rus:,.1f} GVA (Rosstat) and Brazil's liquid transformers USD {v('N803' if y == 2023 else 'N828')/1e9:.2f}bn (IBGE) at the model's value per MVA ({vb:,.0f} USD/MVA) = {bra:,.1f} GVA, both over utilisation {u_ro:.3f} (median of India's makers and Tirathai, FY2023-24 and FY2024-25) + Colombia's output (DANE: distribution USD {v('J62' if y == 2023 else 'J65')/1e6:,.0f}M and power USD {col_lv/1e6:,.0f}M, J62/J65, J71/J73, at the model's values per MVA) {col_d:,.1f} + {col_l:,.1f} GVA over the same utilisation + Turkey's plants {tur:,.0f} GVA (Astor 32 power and 30 distribution, Europower 32, GE Gebze 40 in 2017, BEST 50 in 2017: W342, W343, W355, W363, W365; years 2017-2026) + the rest of non-India demand made locally {rest:,.1f} GVA / utilisation = {rowcap:,.0f} GVA, split by ROW demand. Not measured: the Middle East, South-East Asia, Africa, the rest of Latin America, Vietnam, Iran, Ukraine (their demand is the 'rest').")
    COMP[y] = dict(jv=jv, u_al=u_al, al_d=al_d, al_p=al_p, al_l=al_l, bra=bra, u_ro=u_ro, rowcap=rowcap, can_l=can_l,
                   jp=jp, eu=eu, krd=krd, kor=kor, fortune=fortune, can_d=can_d, can_p=can_p, col_d=col_d, col_l=col_l,
                   fortune_d=fortune_d, tw_d=tw_d, tw_l=tw_l, fd_sh=fd_sh, tw_dsh=tw_dsh, tw_lsh=tw_lsh)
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
        for r in ["MEX", "ALLY", "CHN", "ROW"]:
            m_, ids_, note_ = CAPNOTE[r, c, y]
            add("capacity", key, r, y, CAP[y][r][c] * 1000, unit, "input", m_, ids_, note_)

for e in A:                                       # second-collection notes over the stand-in rule's
    if e["group"] == "capacity" and e["key"].startswith(("cap_mva|", "cap_mvar|")):
        k = (e["region"], e["key"].split("|")[1], e["year"])
        if k in CAPNOTE:
            e["method"], e["ids"], e["note"] = CAPNOTE[k]

# core making and winding wire capacity (stand-in 1.2 x need of assembly capacity)
for y in YRS:
    for r in REG:
        need_core = sum(CAP[y][r][c] * R[c][0] for c in CLS) * 1000
        need_wire = sum(CAP[y][r][c] * R[c][3] for c in CLS) * 1000
        add("capacity", "core_capacity", r, y, 1.2 * need_core, "t core/yr", "input", "stand-in", "recipe;cap_mva rows;H62;H63;H77-H78;H277-H280",
            "No tonnage row (GAPS: Section 232 supplier table redacted; Mexican plants give only capex/floor area H277-H280). Rule: 1.2 x core steel needed by the region's assembly capacity. Overstates US (imports were 75% of wound and 54% of stacked core purchases in 2019, H62-H63, check) and understates MEX/Canada core shops.")
        add("capacity", "wire_capacity", r, y, 1.2 * need_wire, "t Cu-eq/yr", "input", "stand-in", "recipe;cap_mva rows",
            "No magnet-wire capacity row (GAPS). Rule: 1.2 x Cu-eq needed by the region's assembly capacity; copper and aluminium routes share it.")

# ---------------------------------------------------------------- supply curve (input; grid.solve(curves=True))
# Each region's assembly capacity in steps, cheapest first, then an emergency step above it. A step per maker whose
# revenue per kVA is in the rows (the rest of the world: India's listed makers and Turkey's Astor; China: China XD
# and TBEA), sized by its MVA made or sold and costed as the region's cost is (the US adder x the maker's
# non-material cost per MVA against the US's); one step where the region has one cost source (US, MEX, ALLY). The
# emergency step: output above capacity up to the US Census's emergency capacity (QPC: capacity utilisation over the
# national emergency rate, NAICS 335), at the dearest step's cost plus the overtime premium (half of labour's cost,
# labour 36% of manufacturing cost, T214). Cross-sectional and from makers' accounts: no 2023-24 share or trade.
def mva_of(i):
    """MVA behind a maker's revenue per kVA, from the derived row's note ('/ 29,118 MVA', '/ sales 18,322 <wan>kVA')."""
    n = rows.loc[i, "note"].replace(",", "")
    m = re.search("/ (?:sales |output )?([0-9.]+) ?(万|亿)?(kVA|MVA)", n)
    x = float(m.group(1))
    return x if m.group(3) == "MVA" else x * {"万": 1e4, "亿": 1e8}[m.group(2)] / 1e3


MAKERS = {"ROW": {y: [("TARIL", "W590"), ("Voltamp", "W591"), ("Indo Tech", "W592"), ("Atlanta", "W593"), ("Astor", "W325")]
                  for y in YRS},
          "CHN": {2023: [("China XD", "W186"), ("TBEA", "W151")], 2024: [("China XD", "W187"), ("TBEA", "W152")]}}
EM_IDS = {2023: ["N660", "N661", "N662"], 2024: ["N665", "N666", "N667"]}      # quarters with an emergency rate
EMERG = {y: sum(v(i) for i in EM_IDS[y]) / sum(float(re.search("national emergency rate ([0-9.]+)", rows.loc[i, "note"]).group(1)) / 100
                                                for i in EM_IDS[y]) for y in YRS}
OT = 0.5                                          # overtime premium on labour (time and a half)


def labour(r, c, y):
    """labour cost per MVA (2019 basis): L_SH of the US value; Mexico at its pay; elsewhere scaled as the cost is."""
    base = L_SH * val[c]
    return base if r == "US" else base * WAGE[y] if r == "MEX" else base * rat_c(r, c, y)


for y in YRS:
    for r in REG:
        for c in CLS:
            u = "USD/MVAr" if c == "reactor" else "USD/MVA"
            if r in MAKERS:
                rc, yb, _, _, _ = REV[r]
                yy = yb or y
                steps = []
                for name, i in MAKERS[r][y]:
                    ratio = nonmat(v(i) * 1000, rc, goes_cost[yy][r]) / nonmat(val[rc] * PPI[yy], rc, goes_cost[yy]["US"])
                    steps.append((adder[c] * ratio, mva_of(i), name, i, ratio))
                steps.sort()
                tot = sum(s[1] for s in steps)
                rows_ = [(a, m / tot, "derived", f"{i};D9;D13;D14;D105",
                          f"{name}: revenue {v(i):.2f} USD/kVA on {m:,.0f} MVA ({m / tot:.3f} of the named makers' MVA, applied to the region's capacity); "
                          f"non-material cost {ratio:.3f} x the US's, x the US adder {adder[c]:,.0f}. A maker's revenue per kVA also carries its size mix: "
                          "smaller units cost more per kVA.") for a, m, name, i, ratio in steps]
            else:
                amt = adder[c] if r == "US" else regcost(r, c, y)[0]
                rows_ = [(amt, 1.0, "derived", "", "The region's one cost (the cost rows); no maker-level revenue per kVA in the rows.")]
            top = rows_[-1][0]
            em = EMERG[y] - 1
            rows_.append((top + OT * labour(r, c, y), em, "stand-in" if r != "US" else "derived",
                          "T214;" + ";".join(EM_IDS[y]) + (";X198;X199" if r == "MEX" else ""),
                          f"Emergency step: {em:.3f} of capacity above it (US Census QPC {y}, NAICS 335: utilisation / national emergency rate, quarters "
                          f"{'/'.join(EM_IDS[y])}; the US ratio for every region), at the dearest step {top:,.0f} + {OT} x labour {labour(r, c, y):,.0f} "
                          f"(T214's 36% of the US value{', at Mexican pay' if r == 'MEX' else ', scaled as the cost is' if r != 'US' else ''})."))
            for k, (a, sh, meth, ids, note) in enumerate(rows_):
                add("curve", f"curve_share|{c}|{k}", r, y, sh, "fraction of capacity", "input", meth, ids, note)
                add("curve", f"curve_adder_{'usd_per_mvar' if c == 'reactor' else 'usd_per_mva'}|{c}|{k}", r, y, a, u, "input", meth, ids, note)

# ---------------------------------------------------------------- qualification (input; grid.solve(qualify=True))
# US buyers take US-standard units (IEEE C57 at 60 Hz under DOE's efficiency rule, where most of the world builds to
# IEC at 50 Hz: Q29-Q34) from plants qualified to make them. The share of each region's assembly capacity at such
# plants, from DOE's major makers and their plants, utilities' approved-supplier lists and the RUS lists: no trade.
KRW = {2023: 1306.7637, 2024: 1363.4381}          # Fed G.5A annual means, as the rows use


def dem_country(k, y):
    """an allied country's demand by class, GVA: the region's demand shared out as its demand rules share it (a
    published fleet where the country has one, else its share of the unpublished countries' generation; step-ups and
    pad-mounts by its own generation added), scaled so the countries sum to the region's demand."""
    def raw(k_, c):
        if c in NETC:
            meas, un, gm, gr, fs = NET["ALLY", c, y]
            own = [f for f in fs if (f[0] not in ALLY_C) == (k_ == "EU") and (k_ == "EU" or f[0] == k_)]
            g_un = gen(k_, y) - sum(gen(cty, y) for cty in {f[0] for f in own})
            return sum(fleet_d(f, y) for f in own) + un * g_un / (gr - gm)
        w, s_ = (max(gen(k_, y, t) - gen(k_, y - 1, t), 0.0) for t in ("wind", "solar"))
        if c == "padmount":
            return w + s_ * (1 - DSH[y])
        gr_ = max(gen(k_, y) - gen(k_, y - 1), 0.0) + gen(k_, y - 1) * ret((gen(k_, 2024) / gen(k_, 2022)) ** 0.5 - 1)
        return gr_ - DSH[y] * s_
    out = {}
    for c in ("distribution", "substation", "padmount", "gsu"):
        tot = sum(raw(q, c) for q in ALLY_C)
        out[c] = DEM[y]["ALLY"][c] * raw(k, c) / tot
    out["reactor"] = out["substation"] * DEM[y]["ALLY"]["reactor"] / DEM[y]["ALLY"]["substation"]
    return out


# Listed plants serve their home buyers too. The allies are one region, so without this the model meets Korea's and
# Taiwan's home demand from Japan's and the EU's unlisted plants and leaves the listed ones free for US buyers. In the
# countries whose utilities buy at home under a rule (KEPCO: a Korean factory, R41, R44; Taipower's domestic policy,
# R33, R34, R38; EU utilities, R1, R2, R4), each country's demand is met by its own plants in proportion to their
# capacity, so its listed plants make the listed share of it (up to their capacity): that much of the allies'
# qualified capacity is held for home and is not open to US buyers. Japan, Canada and Australia have no such rule (R25,
# R81-R84, R88-R92): nothing held. The makers' own 2022 sales by destination (makers_destinations.csv) would hold
# more (third markets too), but they are whole-company sales, not transformers' (O11, O147), and Korea's capacities
# carry no year (P182-P185): tried on 2026-12-11 and not used (docs/grid-scope.md).
RULE_HOME = ("South Korea", "Taiwan (China)", "EU")
HOLD_IDS = "R1;R2;R4;R25;R33;R34;R38;R41;R44"
HOLD = {}
for y in YRS:
    c_ = COMP[y]
    u = c_["u_al"]
    eu_l_ = ((v("K77") + v("K86")) * lpt_kva + v("K124") * mpt_mva) / 1000 / u
    big = DEM[y]["ALLY"]["substation"] + DEM[y]["ALLY"]["gsu"]
    sanil_ = 334000e6 / KRW[2024] / c_["jv"]["distribution"] / u / 1e3
    jery_ = (262700e6 if y == 2024 else 183900e6) / KRW[y] / c_["jv"]["distribution"] / u / 1e3
    krd_cap = c_["krd"] / u / 1000
    # (capacity, listed capacity) by country, GVA: large units (split over the classes as the allies' capacity is),
    # distribution (Korea's KOSIS output over utilisation; Sanil and Jeryong listed)
    CAPK = {"South Korea": dict(large=(c_["kor"], c_["kor"]), distribution=(krd_cap, min(krd_cap, sanil_ + jery_))),
            "Taiwan (China)": dict(large=(c_["tw_l"], c_["fortune"]), distribution=(c_["tw_d"], c_["fortune_d"])),
            "EU": dict(large=(c_["eu"]["large"] / u / 1000, eu_l_))}
    for c in CLS:
        held, parts = 0.0, []
        for k in RULE_HOME:
            d = dem_country(k, y)[c]
            if c in ("substation", "gsu", "reactor"):
                ck, qk = CAPK[k]["large"]
                ck, qk = ck * DEM[y]["ALLY"][c] / big, qk * DEM[y]["ALLY"][c] / big
            elif c == "distribution" and "distribution" in CAPK[k]:
                ck, qk = CAPK[k]["distribution"]
            else:
                continue
            h = qk / ck * min(d, ck) if ck > 0 else 0.0
            held += h
            parts.append(f"{k} demand {d:,.1f} GVA, capacity {ck:,.1f}, listed {qk:,.1f}, held {h:,.1f}")
        HOLD[c, y] = (held, held / CAP[y]["ALLY"][c] if CAP[y]["ALLY"][c] > 0 else 0.0,
                      "held for home buyers under a rule (each country's demand met by its own plants in proportion to "
                      "their capacity: listed share x min(demand, capacity)): " + "; ".join(parts) if parts else "")
QLIST = "Q37;Q38;Q39;Q41;Q42;Q43;Q45;Q46;Q47;T512;T513;T514"
QDIST = "Q12;Q17;Q22;Q24;Q25;Q26;Q27;Q35;Q50;Q51;Q55;C5;C23;C29"
for y in YRS:
    c_ = COMP[y]
    jvd = c_["jv"]["distribution"]
    sanil = 334000e6 / KRW[2024] / jvd / c_["u_al"] / 1e3        # GVA of capacity: 2024 sales (Q141's note) for both years
    jeryong = (262700e6 if y == 2024 else 183900e6) / KRW[y] / jvd / c_["u_al"] / 1e3
    q_al_d = (sanil + jeryong + c_["can_d"] + c_["can_p"] + c_["fortune_d"]) / (c_["al_d"] + c_["al_p"])
    bra_cap = c_["bra"] / c_["u_ro"]
    def exp_sh(i):
        a, b = re.search(r"Export share of sales value ([0-9]+)/([0-9]+)", rows.loc[i, "note"]).groups()
        return float(a) / float(b)
    xd, xl = exp_sh("J60"), exp_sh("J70")                              # 2022: the year before the backcast
    col_dc, col_lc = c_["col_d"] / c_["u_ro"] * xd, c_["col_l"] / c_["u_ro"] * xl
    q_ro_l = (bra_cap + col_lc) / c_["rowcap"]
    dp = CAP[y]["ROW"]["distribution"] + CAP[y]["ROW"]["padmount"]
    q_ro_d = col_dc / dp
    kor_l = sum(v(i) for i in ("P182", "P183", "P184", "P185"))       # Korea's four makers, all on US lists
    fort_l = c_["fortune"]                                            # Fortune's power part (Taiwan), on US lists
    eu_l = ((v("K77") + v("K86")) * lpt_kva + v("K124") * mpt_mva) / 1000 / c_["u_al"]   # listed EU plants with output
    q_al_l = (kor_l + fort_l + eu_l + c_["can_l"]) / c_["al_l"]
    q_al_l0, q_al_d0 = q_al_l, q_al_d
    for c in CLS:
        large = c in ("substation", "gsu", "reactor")
        held, hq, htxt = HOLD[c, y]
        q_al_l, q_al_d = max(0.0, q_al_l0 - hq), max(0.0, q_al_d0 - hq)
        hold_txt = (f" Not open to US buyers, {htxt}; together {held:,.1f} GVA = {hq:.3f} of the capacity, taken off "
                    f"{q_al_l0 if large else q_al_d0:.3f}.") if htxt else ""
        Q = {"US": (1.0, "derived", "Q29;Q30;Q32;Q33;Q34",
                    "US plants build to IEEE C57 at 60 Hz under DOE's efficiency rule (Q29, Q30, Q32); all of their capacity."),
             "MEX": (1.0, "derived", (QLIST + ";Q149") if large else QDIST,
                     ("Every Mexican plant on a US utility's list or named in the rows for large units serves US buyers: GE "
                      "Prolec Monterrey and Apodaca, Siemens Energy Guanajuato (Q37-Q39, Q42, Q46, Q47); WEG's Voltran serves "
                      "North America (Q149). All of Mexico's capacity: an upper bound.") if large else
                     ("DOE's major makers' Mexican plants build to US standards (Prolec GE, Nuevo Leon, Q24; 8 of 11 low-voltage "
                      "dry-type majors, Q25); Prolec GE makes 'the vast majority' of US distribution imports (Q17); Mexico's "
                      "NMX-J-351 matches DOE's levels (Q35). All of Mexico's capacity: an upper bound.")),
             "CHN": (0.0, "derived" if large else "stand-in", QLIST if large else QDIST,
                     ("No Chinese factory on any US utility list read (95 factory locations, Q37-Q47, T512-T514). A Chinese "
                      "maker reports about 250 medium-to-large units installed in North America over 2006-2020 (Q158), and "
                      "Nantong Hyosung, a Korean-owned plant in China, exports 67.8% of its output to the Americas (Q136): 0 is "
                      "a lower bound.") if large else
                     ("No China-based plant among DOE's major makers' plants (JST, the one China-based major, serves the US from "
                      "Florida and Nogales, Q22) nor on the RUS lists, 2023 or 2024 (Q55). Minor makers' certified Chinese plants "
                      "are not counted. DOE's certification database (read 2026-12-11, a current snapshot, not 2023-2024's) names brands, not plants: about 20 for US distribution units, one with a plant abroad named in its model numbers (Toshiba's India plant, 31 models of 10-75 kVA, C5) and none identifiably China-based (Wasion Americas, a Chinese group's US arm, plant not stated, C23, C29). A stand-in.")),
             "ALLY": ((q_al_l, "derived", QLIST + ";Q98;Q122;Q124;Q132;Q138;P182;P183;P184;P185;A250;K77;K86;K124;" + HOLD_IDS,
                       f"Capacity at allied plants on US lists, where a number is published: Korea's four makers {kor_l:,.0f} GVA "
                       f"(P182-P185; HICO Changwon, HD Hyundai Ulsan on lists Q39, Q42, Q47, T512; LS Electric Q132; Iljin "
                       f"Q138; Korean makers qualified with 10 of 17 US buyers, Q98), Fortune's power part {fort_l:,.1f} GVA (A250; Q45, "
                       f"Q47), and the listed EU plants with output: Siemens Energy Weiz 150 large units a year (K77, 2017) "
                       f"and Linz 120 (K86, 2020) at the large-unit mean {lpt_kva:.1f} MVA, SGB Regensburg 300 medium units "
                       f"(K124, 2022) at {mpt_mva:.1f} MVA, over utilisation {c_['u_al']:.3f} = {eu_l:,.1f} GVA; Canada's plants "
                       f"{c_['can_l']:,.1f} GVA (built to US standards, Varennes ships to US buyers: E13, E15, E51, E35); together "
                       f"{kor_l + fort_l + eu_l + c_['can_l']:,.1f} of the allies' large capacity {c_['al_l']:,.1f} GVA = {q_al_l:.3f}. A "
                       f"lower bound: listed plants with no published output (Hitachi Energy Ludvika and Cordoba, SMIT "
                       f"Nijmegen, Koncar Zagreb's large units, Siemens Energy Nuremberg, Mitsubishi Ako: Q42, Q43, Q45, "
                       f"Q47, T512-T514) are not counted; until 2026-12-11 this was 1.0, the upper bound." + hold_txt) if large else
                      (q_al_d, "derived", "Q141;Q142;Q143;" + QDIST + ";" + HOLD_IDS,
                       f"Korea's distribution makers selling to US buyers by their own reports: Sanil (sales KRW 334.0bn in 2024, "
                       f"65.7% to the US, Q141; also 2023) and Jeryong (KRW {262.7 if y == 2024 else 183.9:.1f}bn, in the US market, "
                       f"Q143), at Japan's distribution value per MVA ({jvd:,.0f} USD) over utilisation {c_['u_al']:.3f} = "
                       f"{sanil + jeryong:,.1f} GVA, and Canada's plants (Cam Tran, Pioneer Granby, as in the capacity rows: Q24, Q26, "
                       f"Q52) {c_['can_d'] + c_['can_p']:,.2f} GVA, and Fortune's distribution part {c_['fortune_d']:,.2f} GVA (its US "
                       f"pole and pad-mount units meet DOE's efficiency and IEEE C57.12, J30-J32), over the allies' distribution and pad-mount capacity "
                       f"{c_['al_d'] + c_['al_p']:,.1f} GVA = {q_al_d:.3f}. No EU or Japanese distribution plant is among DOE's "
                       f"majors' plants or on the RUS lists (Q24-Q27, Q50, Q51). Canada's plants (Hammond, Hitachi and ERMCO in "
                       f"Quebec, Powersmiths, Cam Tran: Q24, Q26, Q52) are qualified; only Cam Tran's and Pioneer Granby's output is "
                       f"published, so US-serving capacity is understated. Taiwan's other distribution makers are not listed "
                       f"(Allis makes dry-type units for Taiwan's fabs, J37, J44)." + hold_txt)),
             "ROW": ((q_ro_l, "derived", QLIST + ";Q48;J85;J97;J70;" + ("N803;J71" if y == 2023 else "N828;J73"),
                      f"Brazil's plants are the rest of the world's on US lists (TSEA Belo Horizonte, Siemens Energy Jundiai: "
                      f"Q42, Q43, Q46-Q48); Brazil's capacity {bra_cap:,.1f} GVA (IBGE output over utilisation, as in the "
                      f"capacity rows), and Colombia's power-transformer plants' exporting part {col_lc:,.1f} GVA (DANE's capacity, "
                      f"as in the capacity rows, x {xl:.3f} of 2022's power-transformer sales exported, J70; Siemens Energy Tenjo builds to ANSI/IEEE and DOE's efficiency for the US and Canada, J85; "
                      f"Hitachi Energy Dosquebradas's main export market is the US, J97), over the rest of the world's "
                      f"{c_['rowcap']:,.0f} GVA = {q_ro_l:.3f}: an upper bound for "
                      f"Brazil (WEG's Brazilian plants are not on the lists). No Indian or Turkish plant on the lists read; "
                      f"Astor's backlog was 69-72% US by late 2026 (outside these years).") if large else
                     (q_ro_d, "derived", QDIST + ";J60;J85;J95;J96;J99;L56;L70;L126;" + ("J62" if y == 2023 else "J65"),
                      f"Colombia's distribution plants serve US buyers: on the RUS pad-mount list (Magnetron S.A.S., Q51) and in "
                      f"US municipal bids (Magnetron L70, Rymel L126), Siemens Energy Tenjo to ANSI/IEEE and DOE's efficiency "
                      f"(J85); Rymel and Magnetron export 60-70% (J96, J99). The exporting part of Colombia's distribution "
                      f"capacity: {c_['col_d'] / c_['u_ro']:,.1f} GVA (DANE, as in the capacity rows) x {xd:.3f} of 2022's "
                      f"distribution sales exported (J60; 2022, the year before the backcast: its exporters are the plants "
                      f"building to US and other foreign buyers' standards) = {col_dc:,.1f} GVA, over the rest of the world's "
                      f"distribution and pad-mount capacity {dp:,.1f} GVA = {q_ro_d:.3f}. Brazil's plants are not "
                      f"counted: no Brazilian distribution plant is on a list or in a bid read (WEG's pad-mounts for US buyers "
                      f"come from Brazil, Mexico or the US, not stated which, L56), so Brazil's share of US imports (a check) "
                      f"is not reachable: a lower bound. No plant in the rest of the world among DOE's major makers' plants; "
                      f"DOE's certification database (2026 snapshot) names one plant here: Toshiba's in India, 31 small models "
                      f"(10-75 kVA, C5) against 43,000 liquid-filled models certified; no capacity is published."))}
        for r in REG:
            val_, meth, ids, note = Q[r]
            add("qualify", f"qualified_share|{c}", r, y, float(val_), "fraction of capacity", "input", meth, ids, note)

# ---------------------------------------------------------------- buyers' rules outside the US (input; grid.solve(home=True))
# The allies' utilities under rules that let them turn away Chinese units: EU and UK utilities may reject a supply
# tender over 50% from countries outside the WTO procurement agreement, which China has not joined, and must prefer
# agreement-origin goods within 3% (R1, R2, R4, R8); TenneT's 2023 framework went to four makers, none China-based
# (R15-R21); KEPCO registers only makers with a Korean factory and its tenders draw Korean bidders only (R41, R44).
# Japan (R25), Canada (R81-R84) and Australia (R88-R92) have no such rule. The EU and UK rule covers every country
# outside the agreement and the EU's trade deals, so China and the rest of the world are capped together. The allies' distribution and substation
# demand is their utilities' (published fleets, and the unpublished countries' share by generation), so the share
# open to China is the demand of utilities in Japan, Canada and Australia: their part of the unpublished demand, by
# generation (none of the three has a published fleet). Step-up and pad-mount units are generators' purchases,
# mostly outside these rules: not capped. A stand-in: covered buyers are taken to use the discretion the rules give.
HOME_IDS = "R1;R2;R4;R6;R8;R12;R15;R16;R17;R20;R21;R25;R41;R42;R44;R81;R82;R83;R84;R88;R89;R92"
OPEN_C = ("Japan", "Canada", "Australia")
for y in YRS:
    for c in ("distribution", "substation", "reactor"):
        meas, un, gm, gr, fs = NET["ALLY", "substation" if c == "reactor" else c, y]
        assert not set(OPEN_C) & {f[0] for f in fs}, "an open country has a published fleet: count it as measured"
        gw_open = sum(gen(cty, y) for cty in OPEN_C)
        open_mva = un * gw_open / (gr - gm)
        sh = open_mva / (meas + un)
        add("home", f"import_cap|{c}|CHN+ROW", "ALLY", y, sh, "share of demand", "input", "stand-in",
            HOME_IDS + ";" + gids("ALLY", y),
            f"Allies' {'substation (reactors with it)' if c == 'reactor' else c} demand {(meas + un) / 1000:,.1f} GVA: published "
            f"fleets {meas / 1000:,.1f} GVA (" + ", ".join(sorted({f[0] for f in fs})) + f", all under a rule) and the unpublished "
            f"countries' {un / 1000:,.1f} GVA, of which Japan, Canada and Australia's share by generation ({gw_open:,.0f} of "
            f"{gr - gm:,.0f} GW, Ember) = {open_mva / 1000:,.1f} GVA, open to China and the rest of the world together: {sh:.3f} "
            f"of demand. The rest is EU and UK utilities (R1, R2, R4: may reject tenders over 50% from countries outside "
            f"the procurement agreement and the EU's trade deals, China R8, Turkey, India and Brazil among them; TenneT's "
            f"framework four European and US makers, none China-based, R15-R21) and KEPCO (a Korean factory needed, "
            f"Korean bidders only: R41, R44, trade press). Mexico (EU-Mexico agreement) and the US are not capped.")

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

# ---------------------------------------------------------------- freight (input)
# Freight and insurance to the first US port, (CIF - FOB) / FOB of US imports from each region's partners in the rows
# (UN Comtrade), by HS heading: 8504.21 distribution, 8504.22 pad-mount, 8504.23 substation and step-up (and reactors,
# a stand-in). Land partners (Mexico, Canada) show almost nothing, as both ports are at the border: the haul to the
# border is not in it, as US plants' delivery is not charged either. Arcs not given keep network's default (2%).
FR_HS = {"distribution transformer": ("distribution",), "distribution/medium power transformer": ("padmount",),
         "power transformer >10 MVA": ("substation", "gsu", "reactor")}
FR = {}
for i, r_ in rows[rows.index.str.fullmatch(r"U[0-9]+")].iterrows():
    if r_["basis"] != "share" or r_["good"] not in FR_HS or r_["region"] not in REG or r_["year"] not in ("2023", "2024"):
        continue
    m = re.search(r"\(([0-9,]+)-([0-9,]+)\)/([0-9,]+)", r_["note"])
    cif, fob = float(m.group(1).replace(",", "")), float(m.group(2).replace(",", ""))
    acc = FR.setdefault((r_["good"], r_["region"], int(r_["year"])), [0.0, 0.0, [], []])
    acc[0] += cif - fob
    acc[1] += fob
    acc[2].append(i)
    acc[3].append(r_["country"])
for (g, reg, y), (d, f, ids, ctry) in sorted(FR.items()):
    for c in FR_HS[g]:
        add("freight", f"freight|{c}|{reg}->US", reg, y, d / f, "fraction of value", "input",
            "stand-in" if c == "reactor" else "derived", ";".join(ids),
            f"(CIF - FOB) / FOB summed over {', '.join(ctry)}: {d:,.0f} / {f:,.0f} USD ({g})." + (" Reactors take HS 8504.23's share (stand-in)." if c == "reactor" else "")
            + (" Land border: the haul to the border is not in it." if reg == "MEX" else ""))

# ---------------------------------------------------------------- tariffs into the other regions (input)
# Each region's members' applied MFN rates in the rows, unweighted (2023; the EU and UK 2023-2024), with the
# anti-dumping duties on GOES (the EU's, China's) and Canada's surtax on Chinese GOES, each on its share of members.
# Preferential rates (FTAs, RCEP) are not in the rows, so MFN overstates some barriers; Mexico's on US goods is 0
# (USMCA). Copper and aluminium conductor: no rows.
MFNID = {"Canada": 1, "Japan": 12, "Korea": 23, "Australia": 34, "India": 45, "Brazil": 56, "Turkey": 67,
         "Vietnam": 78, "Mexico": 89, "China": 100, "EU": 111, "UK": 122}
OFF = {"goes": 0, "distribution": 2, "padmount": 3, "substation": 4, "gsu": 4, "reactor": 9, "cores": 10}
MEMB = {"ALLY": ["Canada", "Japan", "Korea", "Australia", "EU", "UK"], "ROW": ["India", "Brazil", "Turkey", "Vietnam"],
        "MEX": ["Mexico"], "CHN": ["China"]}
can24 = (366 - 295) / 366  # Canada's surtax from 2024-10-22
for y in YRS:
    for imp, mem in MEMB.items():
        for good, off in OFF.items():
            ids = [f"P{MFNID[m] + off}" for m in mem]
            mfn = sum(v(i) for i in ids) / len(ids)
            for exp in REG:
                if exp == imp:
                    continue
                rate, idl = mfn, list(ids)
                note = f"MFN of {', '.join(mem)}" + (", unweighted mean" if len(mem) > 1 else "") + f" = {mfn:.4f}."
                if imp == "MEX" and exp == "US":
                    rate, idl, note = 0.0, ["D217"], "USMCA: duty-free between the US and Mexico."
                if imp == "ALLY" and good == "goes" and exp in ("CHN", "US", "ROW"):
                    ad = {"CHN": "P145", "US": "P149", "ROW": "P148"}[exp]
                    extra = v(ad) / len(mem)
                    if exp == "CHN" and y == 2024:
                        extra += v("P188") * can24 / len(mem)
                        idl.append("P188")
                    rate += extra
                    idl.append(ad)
                    note += (f" Plus the EU's anti-dumping duty cap on {exp} GOES ({v(ad):.3f}, {ad}; a minimum import price below which it applies, P135-P137)"
                             + (" and Canada's 25% surtax on Chinese GOES from 2024-10-22 (P188)" if exp == "CHN" and y == 2024 else "")
                             + f", each on one of {len(mem)} members: +{extra:.4f}." + (" Russia's rate stands for the rest of the world." if exp == "ROW" else ""))
                if imp == "CHN" and good == "goes" and exp == "ALLY":
                    ad = (v("P192") + v("P194") + v("P195")) / 3
                    rate += ad
                    idl += ["P192", "P194", "P195", "P196"]
                    note += f" Plus China's anti-dumping duties on Japanese, Korean and EU GOES (others' rates 0.457, 0.373, 0.463), mean {ad:.3f}, extended to 2027 (P196)."
                if good == "reactor":
                    note += " HS 8504.50 (inductors)."
                add("tariff", f"tariff|{good}|{exp}->{imp}", exp, y, rate, "fraction ad valorem", "input",
                    "derived" if len(idl) > 1 else "direct", ";".join(idl), note)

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
VSUM = {}                                        # US imports by origin region, from every partner (V rows)
for i, r in rows[rows.index.str.match(r"^V\d+$")].iterrows():
    hs = next(k for t, k in {"<=650 kVA": "850421", "650-10,000": "850422", ">10,000": "850423", "dry, >500": "850434"}.items() if t in r.route)
    k = (hs, int(r.year), r.region)
    a = VSUM.get(k, (0.0, ""))
    VSUM[k] = (a[0] + float(r.value_std), (a[1] + ";" if a[1] else "") + i)
cls_of = {"850421": "distribution (<=650 kVA liquid)", "850422": "650-10,000 kVA liquid (padmount, large DT, small power)", "850423": ">10 MVA liquid (substation, gsu)", "850434": "dry >500 kVA"}
for hs, yd in TMAP.items():
    for y, d in yd.items():
        for reg, ids in d.items():
            ids = ids if isinstance(ids, list) else [ids]
            usd = sum(v(a) for a, b in ids); un = sum(v(b) for a, b in ids)
            idstr = ";".join(a + ";" + b for a, b in ids)
            if reg in ("WORLD", "MEX"):                        # same totals as before; the region checks now count every partner
                assert abs(usd - VSUM[hs, y, reg][0]) < 1, (hs, y, reg)
            vs = VSUM[hs, y, reg]
            tr(f"import_usd|{hs}|{reg}->US", reg, y, vs[0], "USD", vs[1], cls_of[hs] + (
                "; every partner: the EU, Japan, Korea, Canada, Australia, the UK, Taiwan, Switzerland and Norway" if reg == "ALLY" else
                "; every partner not in MEX, ALLY or CHN" if reg == "ROW" else "; China and Hong Kong" if reg == "CHN" else ""))
            tr(f"import_units|{hs}|{reg}->US", reg, y, un, "units", idstr, cls_of[hs] + ("; quantities partly estimated (isQtyEstimated)" if hs == "850422" else "")
               + ("; units from the listed partners only (the T rows), not every partner" if reg in ("ALLY", "ROW") else ""))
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
    ("lead_time", "order_to_delivery_mo|lpt_us_made", "US", 2023, v("L1"), "months", "check", "direct", "L1", "US producers' lead times averaged three years in 2023 (USITC); against importers' 1.5 years (L2): US plants were the more booked."),
    ("lead_time", "order_to_delivery_mo|lpt_imported", "US", 2023, v("L2"), "months", "check", "direct", "L2", "US importers' lead times averaged 1.5 years in 2023 (USITC), Korea and other sources together."),
    ("lead_time", "order_to_delivery_wk|padmount3_us_made", "US", 2024, v("L94"), "weeks", "check", "direct", "L94;L57;L58;L64", "Fayetteville PWC bid, March 2024, 750 kVA: Sunbelt (Temple TX) 52-54 weeks; Howard 52-72 weeks and ERMCO 12-16 months in 2023 bids (L57, L58, L64)."),
    ("lead_time", "order_to_delivery_wk|padmount3_chn", "US", 2024, v("L92"), "weeks", "check", "direct", "L92", "Same bid: Eaglerise (China) 18-20 weeks, 16% below Sunbelt's price; Korean makers 36-40 weeks (L96, L100). China's units are not US-qualified in the model (Q rows); this bid shows some reached US buyers."),
]
for r in LT:
    add(*r)

# ---------------------------------------------------------------- order queue (input; grid.solve(queue=True))
# Orders owed at the start of 2023: a year of 2022's demand times the wait 2022's lead time added to 2019's (the
# queue that wait implies, Little's law). 2022's and 2019's lead times are the check rows above; 2023-2024's stay checks.
LTD = {(r[1], r[3]): r[4] for r in LT}
ex_d = (LTD["order_to_delivery_mo|distribution", 2022] - LTD["order_to_delivery_mo|distribution", 2019]) / 12
ex_l = (LTD["order_to_delivery_mo|lpt", 2022] - LTD["order_to_delivery_mo|lpt", 2019]) / 12
d22 = dict(distribution=dist[2023] / g_dist, padmount=pad, substation=(lpt_sub19 + mpt19) * g_pow ** 3,
           gsu=gsu19 * g_gsu ** 3, reactor=mvar_per_mva * lpt_sub19 * g_pow ** 3)
QD = "T425;T429;T418;T391;T430;T426;T392;T394;T419"
QL = "T209;T186;T187;T393"
for c, ex, meth, ids, why in (
        ("distribution", ex_d, "derived", QD + ";M38;M39;T262",
         f"2022 demand {d22['distribution']:,.1f} GVA (2023's / {g_dist:.4f}) x (12 - 2.5 months)/12 = {ex_d:.3f} yr"),
        ("padmount", ex_d, "stand-in", QD + ";M42;M61",
         f"No 2022 pad-mount lead time; distribution's wait ({ex_d:.3f} yr) x {d22['padmount']:,.1f} GVA (the class's demand rule)"),
        ("substation", ex_l, "derived", QL + ";T245;T66;T173;T232;T261",
         f"2022 demand {d22['substation']:,.1f} GVA (the demand rule at 2022) x (24 - 12 months)/12 = {ex_l:.3f} yr; 24 is a lower bound (>2 yr, T393). Agrees with 'extended by a full year' (orders B338)"),
        ("gsu", ex_l, "derived", QL + ";T245;T268",
         f"2022 demand {d22['gsu']:,.1f} GVA (the demand rule at 2022) x (24 - 12 months)/12 = {ex_l:.3f} yr (large power's lead times)"),
        ("reactor", ex_l, "stand-in", QL + ";M228;M229;M230",
         f"No reactor lead time; large power's wait ({ex_l:.3f} yr) x 2022 demand {d22['reactor']:,.1f} GVAr")):
    u = "mvar" if c == "reactor" else "mva"
    add("queue", f"queue_{u}|{c}", "US", 2023, d22[c] * ex * 1000, "MVAr" if c == "reactor" else "MVA", "input", meth, ids,
        "Orders owed at the start of 2023: " + why + ".")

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
    print(y, "WORLD core t", round(wcore), "intensity t/MVA", round(wcore / (sum(DEM[y][r][c] for r in REG for c in CLS if c != 'reactor') * 1000), 4))
    uscore = {c: US[y][c] * R[c][0] * 1000 for c in CLS}
    print(y, "US core by class", {c: round(x) for c, x in uscore.items()})
print("values", {c: round(val[c]) for c in CLS}, "adders", {c: round(adder[c]) for c in CLS}, "cn_ratio", round(cn_ratio, 3), "cx_val", round(cx_val), "FX", round(FX, 3))
print("goes caps", goes_us, goes_chn, goes_row, goes_ally)
print("PPI", PPI, "RATIO", {k: round(x, 3) for k, x in RATIO.items()})

for y in YRS:
    capcore = {c: CAP[y]["US"][c] * R[c][0] * 1000 for c in CLS}
    print(y, "US core need at US assembly capacity", {c: round(x) for c, x in capcore.items()}, round(sum(capcore.values())))
    print(y, "US cap GVA by class", {c: round(CAP[y]["US"][c], 1) for c in CLS})
alt = (1 + v("T261")) / (1 + v("T266"))
print("real power growth if T261 is value", alt, "US sub 2023 alt", (lpt_sub19 + mpt19) * alt ** (4 / 6))
print("lpt_sub19", lpt_sub19, "mpt19", mpt19, "gsu19", gsu19, "dist19", dist19, "dist_cap", dist_cap_us, "pad_cap", pad_cap_us)
