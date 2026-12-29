# Decisions

One line per decision: date — decision — why — who decided. Lines are never rewritten; a reversal is a new line
citing the date it changes (code standard, Part 2c). Lines before 2026-12-12 were collected that day from the docs
(`models/critmin-net/docs/`, CHANGELOG) and the working notes of the chats that built the model.

2026-11-06 — Use LLNL's region taxonomy only (cite LLNL-TR-859392); the regional calibration on it is ours — it is not LLNL work and needs no LLNL release review — Jones
2026-11-20 — critmin-net is the lab's one network model, kept here; other repos derive from it, and no new repos are made for networks — one maintained model instead of copies — Jones
2026-11-22 — One engine, many networks: the structure stays fixed and each supply chain is a network passed as data — batteries, rare earths and grid equipment run on the same code — Jones
2026-11-24 — Costs, supply and demand are calibrated curves by stage, region and year, never fixed projections or flat prices — a fixed path cannot answer to a scenario — Jones
2026-11-25 — Release critmin-net publicly (0.16.0) with the six-stage prototype's input data out of the tree — the model is the lab's; the prototype's data is not ours to publish — Jones
2026-11-25 — Retire the six-stage lithium network in 0.16.0; the battery network replaces it — one current model; paper 2 follows it — Jones
2026-12-06 — Rare earths: Myanmar a special mining-only region; NdPr one good; magnet demand from both IEA and the battery network's EVs, compared; the DoD–MP Materials NdPr floor a scenario, not the baseline — the four open questions before the data freeze — Jones
2026-12-07 — Never fit to a year: no holds or wedges tied to a base year; observed years are a backcast check, not a target — a model held to one year's data matches by construction and says nothing — Jones
2026-12-07 — The Texas retirement forecast (tool #6) lives in critmin-net, with a CSV the energy models read — its flows are the networks' recycling inflow; one source — Jones
2026-12-09 — Grid equipment is built as separate chains (transformers first); each chain takes the others' demand as fixed and they are solved in turn — no joint solves across chains — Jones
2026-12-09 — Every network has global, national (US) and state (Texas) levels; build national first, a state reported as its part of national demand — a state probably cannot move prices alone; tested, not assumed — Jones
2026-12-12 — Paper drafts and project writing leave the repository for the lab Drive (rff-trade-exposure/docs/ removed; the battery paper's draft kept out) — the published paper is where the writing becomes public (code standard, 73e1b05) — Jones
2026-12-12 — The battery model is no longer PRELIMINARY; exports carry a note that several costs are price spreads or single projects. Rare earths and transformers stay PRELIMINARY — its structure is final and three papers use it — Jones
2026-12-14 — Take the Bloomberg-derived production workbook and the S&P Capital IQ transaction screen out of rff-trade-exposure — their licences generally forbid redistribution, and this repository is public — Jones
2026-12-15 — Split Europe out of ALLY as an opt-in region set: EUR = EU-27 + UK + Norway, OTHER_ALLY the rest; the default LLNL set is unchanged and EUR runs go to the cluster, not a desktop — coupling with a European energy model needs Europe's own cell price and policy levers (CRMA benchmarks, a reserve) — Jones
2026-12-15 — The CRMA processing benchmark counts refining of recycled black mass (and its co-products) as well as mined feed, so recycled metal counts toward both processing and recycling — a strong recycling industry imports the metal once and reuses it with a virgin top-up, and the model should show that — Jones
