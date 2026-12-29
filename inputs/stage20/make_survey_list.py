#!/usr/bin/env python3
"""Stage 20 (Brief 46), Part A0 item 2: the second survey's search list, written and pushed before any search is run.
Writes inputs/stage20/survey.json. The record of what each search returned is added to that file afterwards, under
`searches_run`, and never changes `searches_planned`. Usage: python3 -I inputs/stage20/make_survey_list.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "survey.json")

GROUPS = [
    ("named", "The documents the brief names, each at its own record", [
        "Fransson \"4D insights into lithium-ion battery sidewall rupture during thermal runaway\" Cell Reports Physical Science 2026 103095",
        "\"Sidewall Rupture Characterization: Thicker Can\" NASA technical reports server 20250008706",
        "Fransson thesis \"Insights into Lithium-ion Battery Failure Using High-Speed X-ray Imaging\" UCL Discovery 10200818",
        "Sun Read Chen Dai Marco Shearing 2025 Journal of Energy Chemistry 109 576 thermal runaway propagation cylindrical cluster doi 10.1016/j.jechem.2025.05.037",
        "Read Mathew Charmer Dowson Marco 2024 Journal of Energy Storage 95 112491 barrier materials thermal runaway propagation module doi 10.1016/j.est.2024.112491",
    ]),
    ("a", "A heat flux, a deposited mass or energy, or a temperature history measured at a neighbour's place beside a venting or rupturing cylindrical cell", [
        "heat flux gauge adjacent cylindrical cell sidewall rupture thermal runaway measured kW/m2",
        "dummy cell calorimeter neighbour position 21700 thermal runaway energy received adjacent cell",
        "energy transferred to adjacent cells thermal runaway 18650 21700 module instrumented slug calorimeter",
        "impinging jet fire sidewall rupture lithium-ion cell target plate heat flux measurement",
        "sidewall breach torch adjacent cell temperature history 21700 module propagation test",
        "ejecta mass deposited on neighbouring cells thermal runaway cylindrical module measured",
        "two-cell thermal runaway propagation 21700 thermocouple adjacent cell temperature history gap spacing",
        "thermal runaway vent gas jet convective heat transfer coefficient adjacent cylindrical cells experiment",
        "seven cell cluster 21700 thermal runaway propagation neighbour temperature 3 mm spacing nail sidewall rupture",
        "inverse heat conduction heat flux neighbouring cell thermal runaway propagation cylindrical",
    ]),
    ("b", "For a sidewall rupture: when after the trigger it opens, its size and place, how long its jet lasts, what share of the ejected mass it carries", [
        "sidewall rupture time after nail penetration high-speed X-ray radiography cylindrical cell milliseconds",
        "sidewall rupture opening area size location 21700 can thickness computed tomography",
        "side wall breach duration jet high-speed video lithium-ion cell seconds",
        "fraction of ejected mass through sidewall breach fractional thermal runaway calorimetry 18650 21700",
        "sidewall breach energy fraction calorimeter side rupture ejected heat positive negative end",
        "bottom vent versus sidewall rupture 21700 mass ejection rate thermal runaway",
        "side wall rupture characterization NASA Darcy 21700 can wall thickness slides",
        "can wall temperature pressure at rupture 21700 steel casing hoop stress thermal runaway",
        "duration of ejection thermal runaway 21700 radiography mass loss rate load cell",
    ]),
    ("c", "How long a ruptured cell burns inside a module", [
        "module 21700 thermal runaway flame duration per cell video combustion time",
        "burning duration cylindrical cell sidewall rupture jet fire seconds",
        "heat release rate 21700 NMC811 cell cone calorimeter peak duration single cell",
        "oxygen availability combustion of vent gas inside battery module enclosed gaps between cells",
        "high-speed video thermal runaway nail penetration 21700 flame duration sparks jet stages",
    ]),
    ("d", "What an exposed thermocouple tip taped to a can reads in a flame", [
        "exposed junction thermocouple Kapton tape cell surface thermal runaway measurement error flame",
        "thermocouple reads flame gas temperature not cell surface thermal runaway propagation test",
        "surface temperature measurement error thermocouple attached battery fire jet radiation correction",
        "Kapton tape thermocouple detachment high temperature thermal runaway cylindrical cell",
        "type K exposed tip thermocouple response time 0.2 mm bead flame",
        "infrared thermography versus thermocouple cell surface temperature thermal runaway comparison",
    ]),
    ("gas", "The gas between the cells, for the balance of Part C: its temperature, properties, and the flow through a cell array", [
        "thermal runaway vent gas flow between cells module CFD velocity temperature gaps 21700",
        "gas temperature measured inside battery module during thermal runaway thermocouple between cells",
        "ejected particles temperature lithium-ion thermal runaway pyrometry measured",
        "specific heat of lithium-ion vent gas mixture and ejected particles thermal runaway",
        "NMC811 21700 vent gas amount mol per Ah composition nail penetration full charge",
    ]),
]

d = {
    "stage": 20,
    "file": "Part A0 item 2: the second survey",
    "written": "2026-12-29, before any search below was run",
    "rule": "Each entry is a query for the web search tool. The list is committed and pushed before any is run. A search "
            "added afterwards is recorded in searches_added with its reason. A value measured on another cell widens a "
            "range and sets none for this cell. Every value is read again at its source by a separate agent.",
    "two_kinds_of_source": {
        "outcome": "A source that prints a measurement this stage could predict (a temperature history, a heat flux, a "
                   "deposited mass or energy, or a time of failure at a neighbour's place beside a venting or rupturing "
                   "cylindrical cell) is read for its set-up only: which cell, how arranged, how triggered, where the "
                   "sensor sat, which figure or table prints what. The reader reports no outcome. If a snippet or an "
                   "abstract shows one, the reader says that it does and where, without its value. The outcome is read "
                   "only after a prediction for it has been registered and pushed (A0 item 3).",
        "input": "A source that prints an input (when a rupture opens, its size and place, how long a jet or a fire "
                 "lasts, the share of the ejected mass, how a thermocouple reads in a flame, the gas's temperature and "
                 "properties) is read for its values, each with its page, conditions and cell.",
        "both": "A source that prints both is read for its inputs, and its outcomes are withheld as above. The papers "
                "of the 16 November survey and of Stage 19 whose outcomes this study has already read are not blind "
                "and are read in full."},
    "searches_planned": [], "searches_added": [], "searches_run": [], "sources": [], "not_found": []}
n = 0
for key, what, qs in GROUPS:
    for q in qs:
        n += 1
        d["searches_planned"].append({"n": n, "for": key, "what": what, "query": q})
if os.path.exists(P):
    raise SystemExit("survey.json exists; the planned list is not rewritten")
with open(P, "w") as fh:
    json.dump(d, fh, indent=1, ensure_ascii=False)
    fh.write("\n")
print(n, "searches")
