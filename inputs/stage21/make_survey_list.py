#!/usr/bin/env python3
"""Stage 21 (Brief 49), Part A0 items 3 and 4: the list of inputs with their kinds, and the searches, written and pushed
before any search is run. Writes inputs/stage21/survey.json and inputs/stage21/inputs_needed.csv. What each search
returns is added to survey.json afterwards, under `searches_run`, and never changes `searches_planned`.
Usage: python3 -I inputs/stage21/make_survey_list.py"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

GROUPS = [
    ("named", "set-up or parameters", "The documents the brief names, each at its own record", [
        "Koenig Deng arXiv 2512.15628 state of charge dependent decomposition kinetics NCA NM NMA cathode differential scanning calorimetry",
        "Lao Su Wu Zhang \"Thermal runaway induced casing rupture\" cylindrical lithium ion battery module experimental set-up thermocouple location 10.1149/1945-7111/ab8807",
        "Chen Applied Energy 420 (2026) 128144 cylindrical lithium-ion cells thermal runaway propagation spacing experimental set-up",
        "Fransson 2024 Journal of Power Sources 617 234916 supplementary material Molicel P42A state of charge ambient holder",
        "Fransson thesis \"Insights into Lithium-ion Battery Failure Using High-Speed X-ray Imaging\" Molicel P42A cells state of charge experimental set-up",
    ]),
    ("b", "parameters", "Decomposition kinetics of an NCA positive with printed parameters", [
        "chemical reaction neural network NCA cathode thermal decomposition kinetic parameters supplementary material",
        "state of charge dependent cathode decomposition kinetics NCA NMA nickel-rich DSC heat release activation energy table",
        "LiNi0.8Co0.15Al0.05O2 delithiated thermal decomposition kinetics activation energy pre-exponential factor reaction enthalpy DSC",
        "NCA cathode electrolyte reaction kinetics Kissinger Ozawa differential scanning calorimetry lithium-ion thermal runaway parameters",
        "thermal safety of lithium-ion batteries with various cathode materials numerical study NCA kinetic parameters table",
        "numerical investigation thermal runaway lithium-ion batteries different battery materials heating conditions NCA Arrhenius parameters",
        "18650 NCA cell thermal runaway model Arrhenius parameters positive electrode reaction frequency factor heat release per gram",
        "21700 NCA cell thermal runaway model kinetic parameters accelerating rate calorimetry fitted cathode reaction",
        "NCA silicon graphite cell thermal runaway reaction kinetics DSC component parameters identification model",
        "Bayesian inference posterior uncertainty NCA cathode decomposition kinetics thermal runaway",
        "layered nickel-rich oxide cathode NCA decomposition rate model thermal runaway thermodynamics heat of oxygen release Shurtz Hewson",
        "delithiated NCA oxygen release kinetics layered spinel rock salt phase transition thermogravimetry activation energy multi-step",
        "multi-step reaction model NCA cathode DSC reaction order autocatalytic conversion parameters table lithium-ion battery",
        "NCA 正极 热分解 动力学 参数 DSC 活化能 指前因子 热失控 模型",
        "GitHub data repository NCA cathode decomposition kinetic parameters thermal runaway neural network model weights",
    ]),
    ("a", "inputs", "The three cells: data sheets, teardowns, can walls, calorimetry and thermal properties", [
        "Lishen LR2170SF 21700 4.5Ah cell specification dimensions weight nominal voltage",
        "力神 LR2170SF 21700 4500mAh 规格书 尺寸 重量 标称电压",
        "Lishen 21700 NCA graphite SiO cell teardown electrode mass thickness active material",
        "21700 4.8 Ah NCA silicon graphite cell 257 Wh/kg data sheet mass dimensions nominal voltage",
        "Molicel INR21700-P42A product data sheet dimensions weight capacity nominal voltage",
        "Molicel INR21700-P42A teardown cathode composition electrode loading can thickness",
        "Battery Failure Databank 21700 cell types list NCA fractional thermal runaway calorimetry cell body ejecta energy",
        "fractional thermal runaway calorimetry 21700 NCA cell heat through casing ejecta kJ Molicel OR Samsung OR Panasonic",
        "total heat release 21700 NCA cell thermal runaway accelerating rate calorimetry kJ full charge",
    ]),
    ("c", "inputs", "What may be bracketed: published values for 21700 cells", [
        "21700 cylindrical cell specific heat capacity measured J/(kg K) calorimetry comparison of cells",
        "21700 cylindrical cell radial and axial thermal conductivity measured jelly roll W/(m K)",
        "21700 cell teardown comparison can wall thickness jelly roll electrode composition several manufacturers",
        "21700 NCA cell cathode active material mass electrolyte mass anode mass share of cell weight teardown",
        "emissivity of cylindrical lithium-ion cell surface shrink sleeve steel can measured infrared",
        "duration of thermal runaway ejection 21700 NCA cell seconds high-speed imaging OR mass loss rate",
        "low carbon nickel plated steel battery can thermal conductivity specific heat 21700 casing",
    ]),
    ("set-up", "set-up", "Other published tests of cylindrical cells of another type beside a failing cell", [
        "21700 NCA module thermal runaway propagation experiment cell spacing thermocouples on adjacent cells",
        "18650 NCA cells thermal runaway propagation experiment spacing thermocouple adjacent cell surface temperature",
        "Samsung INR21700-50E OR INR21700-48G thermal runaway propagation module experiment adjacent cell temperature",
        "Panasonic NCR18650B OR NCR18650GA thermal runaway propagation array experiment gap between cells",
        "sidewall rupture 21700 OR 18650 module propagation test adjacent cell temperatures internal short circuit device",
        "open dataset thermal runaway propagation cylindrical cells temperature time series Zenodo OR Mendeley Data OR Dryad",
        "NASA 18650 OR 21700 battery thermal runaway propagation test adjacent cell temperatures report spacing",
        "18650 NMC811 cells thermal runaway propagation experiment LG MJ1 OR HG2 adjacent cell temperature gap",
        "two-cell OR three-cell OR seven-cell cylindrical thermal runaway propagation experiment air gap neighbour temperature history NCA",
    ]),
]

CELL, SETUP, CHEM, BR, CARRY, TEXT = ("a, the cell's own", "a, the set-up", "b, the chemistry", "c, bracketed", "carried over, a limit",
                                      "no cell's: textbook or definition")
NEEDED = [
    # input, what the model does with it, the M50's value, kind, how the rule is read for it
    ("make and type", "names the cell, so that a data sheet is its own", "LG INR21700 M50", CELL, "must be in print"),
    ("diameter and length", "the section, the facing area, the gap's view factors", "21.1 and 70.1 mm", CELL, "must be in print"),
    ("mass", "the reactants' inventory; with the specific heat, the heat capacity", "65 g in the model; 68.05 to 68.52 g weighed", CELL, "must be in print"),
    ("capacity and the state of charge of the test", "the stored electrical energy of the event", "18.2 Wh, 65,520 J at 100 %", CELL, "both must be in print; the energy is capacity times the data sheet's nominal voltage, or its energy where printed"),
    ("can wall", "the can's shell: conduction round the cell, heat capacity", "0.25 mm", CELL, "must be in print"),
    ("arrangement and gap", "view factors, air path, number of neighbours", "two cells touching; seven cells at 3 mm", SETUP, "must be in print"),
    ("what triggers the first cell", "the release's start and place", "a nail", SETUP, "must be in print"),
    ("what holds and what cools the cells", "the solid paths between the cells and to a sink", "FR4 sheets, in contact or not", SETUP, "what it is must be in print; how well it touches may be bracketed, as the FR4 sheets were (D235 (4))"),
    ("where each thermocouple sat", "the node compared", "mid-length; angle not given, three angles run", SETUP, "which cell each sat on must be in print; an angle or height not given is bracketed over the cell, as in D235 (5)"),
    ("ambient", "start and room temperature", "25 C; from the figure's first readings", SETUP, "in print, or read from a figure of the set-up; otherwise a bracket from what the paper says of the room or of the coolant, and no prediction that it swallows"),
    ("sampling", "how finely a time can be read", "1 Hz", SETUP, "in print, or the figure's own resolution, which is then the limit"),
    ("decomposition model of the positive", "the heat of the positive's reactions", "B-CRNN, NCM811, three steps", CHEM, "an NCA positive's, every parameter in print, a number of its source reproduced"),
    ("runaway level", "C1 and C8", "255.68 C", CHEM, "by the rule of D264 (4), or not determinable"),
    ("decomposition of the negative with its electrolyte; initial SEI", "the heat of their reactions", "B-CRNN, graphite, 0.15", CARRY, "unchanged; these cells' negatives hold silicon, as the M50's does"),
    ("separator's melting and its level", "C4", "138.5 C", CARRY, "unchanged; these cells' separators are not known"),
    ("reactant masses per cell mass, negative, electrolyte, separator", "the inventory", "the source's 720 g reference cell", CARRY, "unchanged, with the submodels they belong to"),
    ("mass of the positive's active material per cell mass", "the heat of the NCA model in this cell", "0.249, the reference cell's", BR, "from the reference cell's share to the published shares of NCA cells of this format"),
    ("roll's conductivity across and along the layers", "the time heat takes to cross the cell", "1.3 and 25 W/(m K)", BR, "range of published values for 21700 cells"),
    ("heat capacity", "what a whole cell asks", "61.75 J/K; 950 J/(kg K)", BR, "range of published specific heats for 21700 cells, times the cell's own mass"),
    ("can's conductivity, density and specific heat", "the shell", "15 W/(m K); 9 g at 500 J/(kg K), assumed", BR, "not in the brief's list; range for the steels that 21700 cans are said to be made of"),
    ("emissivity", "radiation", "0.80 (0.80 to 0.95)", BR, "published values for cell surfaces; the range of D235 (3) is a textbook's and not the M50's"),
    ("room convection", "losses", "10 (4.80 to 10) W/(m2 K)", BR, "D235 (2) at this cell's height"),
    ("contact between cans, or can and holder", "the path of touching cells", "200 to 3,700 W/(m2 K)", BR, "a textbook's range for steel on steel, and not the M50's"),
    ("trigger's energy through its body", "what conduction and radiation carry", "18.7 to 33.2 kJ measured; fitted per test", BR, "the cell's own calorimetry; otherwise the range over 21700 cells that one source holds; never fitted to the trigger's reading in an outcome figure"),
    ("trigger's ejected energy", "what a rupture can deliver", "64.2 to 89.3 kJ, median 76.7", BR, "the same"),
    ("time over which the trigger releases its heat", "the trigger's history", "21.39 s, from two M50 tests", BR, "not in the brief's list; the M50's value does not stand in; range of published durations for 21700 cells"),
    ("time over which the neighbour's stored energy is released", "C8 with the event", "21.39 s triangle, a modelling choice", BR, "the same range"),
    ("air's properties, Stefan-Boltzmann, gas constant, textbook relations", "the paths", "as coded", TEXT, "unchanged"),
]


def main():
    planned, n = [], 0
    for key, wanted, what, qs in GROUPS:
        for q in qs:
            n += 1
            planned.append({"n": n, "for": key, "wanted": wanted, "what": what, "query": q})
    S = {"stage": 21, "file": "Part A0 item 4: the searches", "written": "2027-01-02, before any search below was run",
         "rule": "Each entry is a query for the web search tool. The list is committed and pushed before any is run. A search "
                 "added afterwards is recorded in searches_added with its reason. Every value used is read again at its source "
                 "by a separate agent. No file is downloaded before the author's word.",
         "searches_planned": planned, "searches_added": []}
    with open(os.path.join(HERE, "survey.json"), "w", encoding="utf-8") as fh:
        json.dump(S, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    with open(os.path.join(HERE, "inputs_needed.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["n", "input", "what the model does with it", "the M50's value", "kind", "how the rule is read for it"])
        for i, r in enumerate(NEEDED, 1):
            w.writerow([i, *r])
    print(n, "searches;", len(NEEDED), "inputs")
    for key, _, what, qs in GROUPS:
        print("\n(%s) %s\n" % (key, what))


if __name__ == "__main__":
    main()
