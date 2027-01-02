#!/usr/bin/env python3
"""Stage 21 (Brief 49), Part A: the ledger. One table for each of the three cells, each with the 28 inputs of
inputs_needed.csv: what is in print, where, and how many readers read it. Writes ledger.csv and ledger.md.
State: "in print"; "not in print"; "printed elsewhere, not read" (its source says where the number stands and this study
has not read it); "open part" (in print, with a part that is bracketed); "bracket"; "carried over"; "textbook".
Usage: python3 inputs/stage21/make_ledger.py"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NEED = {int(r["n"]): r for r in csv.DictReader(open(os.path.join(HERE, "inputs_needed.csv"), encoding="utf-8"))}
A, B, C = "Lishen LR2170SF (Lao et al. 2020)", "the unnamed 4.8 Ah cell (Chen et al. 2026)", "Molicel INR-21700-P42A (Fransson et al. 2024, the pairs)"
LA, SP = "J. Electrochem. Soc. 167 (2020) 090519", "maker's specification LR2170SF, 16 May 2018"
CH = "Appl. Energy 420 (2026) 128144"
FR, UN, DS = "J. Power Sources 617 (2024) 234916", "UN 38.3 report of the P42A, 2019", "maker's data sheet of the P42A, version 1"
ROWS = []


def row(cell, n, state, value, unit, source, place, readings, note=""):
    ROWS.append({"cell": cell, "n": n, "input": NEED[n]["input"], "kind": NEED[n]["kind"], "state": state, "value": value,
                 "unit": unit, "source": source, "place": place, "readings": readings, "note": note})


# the first set
row(A, 1, "in print", "Lishen LR2170SF; NCA; graphite with SiO", "", LA, "Table I", 2)
row(A, 2, "in print", "21 by 70; specification 21.7 +- 0.2 by 70.9 +- 0.2", "mm", LA + "; " + SP, "Table I; section 4", 2, "the two differ by 0.7 and 0.9 mm; neither says whether a sleeve is counted")
row(A, 3, "in print", "70; specification 72 +- 4", "g", LA + "; " + SP, "Table I; section 3.9", 2)
row(A, 4, "in print", "4.50 +- 0.06 Ah; 100 % charged; average working voltage 3.60 V, so 16.2 Wh or 58,320 J", "", LA + "; " + SP, "Table I and Experimental; sections 3.1 and 3.3", 2, "the energy is the product: no source that the maker wrote prints it")
row(A, 5, "in print", "0.22 mm or 0.30 mm, by module; low-carbon steel", "", LA, "Table I", 2)
row(A, 6, "in print", "27 in parallel and six in series; staggered rows; the trigger inside the module with six neighbours, none touching; shortest distance 2.5 mm", "", LA, "Experimental; Fig. 1 (c) and its inset, read as a picture", "text 2, picture 1", "on the drawing the six stand at 0, 60, 121, 180, 241 and 299 degrees and at 1.00, 0.98, 0.98, 1.00, 1.04 and 1.04 of the pitch in a row (+- 0.01)")
row(A, 7, "in print", "a Cr20Ni80 wire of 100 W round the middle third of the trigger, insulating tape under and over it, about nine turns", "", LA, "Experimental; Fig. 1 (a)", "text 2, picture 1", "the turns are counted on the drawing")
row(A, 8, "open part", "ABS plates at both ends and one side; an aluminium water pipe, 0.5 L/min, inlet 25 C, run only after the trigger's runaway; aluminium sheets on the ends", "", LA, "Experimental; Fig. 1 (d)", "text 2, picture 1", "which of the seven cells the pipe passes, and whether it touches them, stands neither in the text nor in the picture: from no pipe at them to contact with the trigger and two neighbours")
row(A, 9, "open part", "one on each of cells 1 to 7; on the trigger 2 mm below the wire", "", LA, "Experimental; Fig. 1 (a) and caption", "text 2, picture 1", "the angle and height on cells 2 to 7 are not drawn: the same location by the text, any angle")
row(A, 10, "open part", "not given; the cooling water enters at 25 C", "", LA, "Experimental", 2, "bracket from the water's 25 C and the figure's first readings")
row(A, 11, "open part", "not given", "", LA, "Experimental", 2, "the figure's own resolution is the limit")
# the second set
row(B, 1, "open part", "maker and type not named; NCA; silicon and graphite", "", CH, "sec. 2.3, p. 3", 2, "goes on by the author's word (D266 (2))")
row(B, 2, "in print", "21.15 +- 0.20 by 70", "mm", CH, "sec. 3.6, pp. 12 and 13", 2, "the length is the authors' figure for the format")
row(B, 3, "in print", "67.5 +- 1.5", "g", CH, "sec. 2.3, p. 3", 2)
row(B, 4, "in print", "4.8 Ah; 100 % charged; 3.62 V, so 17.38 Wh or 62,554 J; 257 Wh/kg gives 17.35 Wh", "", CH, "sec. 2.3, p. 3", 2)
row(B, 5, "in print", "0.23 (0.21 to 0.26)", "mm", CH, "sec. 2.3, p. 4; sec. 3.6, pp. 12 and 13", 2, "measured on fresh cells in the authors' earlier paper; the can's steel is not named")
row(B, 6, "in print", "eight cells: the trigger in the middle of a ring of six, the eighth outside at the square root of three pitches; gaps 0, 0.5 and 1.5 mm; 17 tests (6, 4, 7)", "", CH, "sec. 2.3, p. 3; Fig. 1; Table 1, its test columns", 2)
row(B, 7, "in print", "a steel nail of 8 mm along the trigger's axis, 6 mm/s (100 in one test), 15, 25 or 35 mm deep; the trigger's can scored in three tests at 1.5 mm", "", CH, "sec. 2.3, pp. 3 and 4", 2)
row(B, 8, "open part", "two plates of flame-retardant epoxy, 130 by 100 by 15 mm, one at each end; no electrical connection; no cooling described; open air by the photograph", "", CH, "sec. 2.1, p. 2; Fig. 1", 2, "the resin's conductivity and the fit at the cells' ends are not given")
row(B, 9, "open part", "type K; one on the trigger, two on each other cell, on the side that faces the trigger and on the opposite side", "", CH, "sec. 2.1, p. 3; Fig. 1 (c)", 2, "the height is not given; the drawing puts the inner tips 27 to 33 degrees beside the line of centres (two readings, +- 3)")
row(B, 10, "open part", "not in words; before time zero the curves of six tests stand at 27, 21, 24, 20, 19 and 19", "C", CH, "Fig. 3, left of time zero", 2, "two readings agree within 1 C; 19 to 27 C for the other eleven tests")
row(B, 11, "in print", "0.1", "s", CH, "sec. 2.1, p. 3", 2, "the logger's own renewal per channel is to be checked in its data sheet")
# the third set
row(C, 1, "in print", "Molicel INR-21700-P42A; NCA; graphite with silicon", "", FR, "sec. 2, p. 3", 2)
row(C, 2, "in print", "21.7 by 70.2, the largest", "mm", DS, "the page", 2)
row(C, 3, "in print", "65.94, mean of ten (65.75 to 66.11)", "g", UN, "test T1, p. 4", 2)
row(C, 4, "not in print", "4.2 Ah, 3.6 V, 15.1 to 15.5 Wh; the tests' state of charge is not given", "", DS + "; " + UN + "; " + FR, "the page; p. 1; sec. 2", 2, "100 % is printed for another series in the same chamber; the thesis behind the pairs could not be opened")
row(C, 5, "not in print", "steel, wall not given", "", DS + "; " + FR, "every source of this cell that was read", 2, "walls of other 21700 cells run from 0.20 to 0.30 mm, the same maker's P45B at 0.20 to 0.23")
row(C, 6, "in print", "two cells in direct contact", "", FR, "sec. 2, p. 3", 2)
row(C, 7, "in print", "a nail near the middle of the trigger, 6 mm/s, about 1 to 3 mm deep", "", FR, "sec. 2, p. 3", 2)
row(C, 8, "open part", "cells lying one above the other in a stacking holder, welded tabs; aluminium frame with printed inserts", "", FR + "; J. Synchrotron Rad. 30 (2023)", "sec. 2, p. 3; p. 194", 2)
row(C, 9, "open part", "middle of the cell's surface, tape and conductive glue", "", FR, "sec. 2, p. 3", 2, "angle not given")
row(C, 10, "open part", "not given", "", FR, "sec. 2", 2)
row(C, 11, "in print", "1,000", "Hz", "J. Synchrotron Rad. 30 (2023)", "the chamber's paper", 2)
# the chemistry and what is common
for c in (A, B, C):
    row(c, 12, "printed elsewhere, not read", "eleven functions of the lithium removal; only the five numbers of the third step are in hand", "", "Koenig and Deng, J. Energy Storage 158 (2026) 121853, supplement", "its Sec. III.2 and Appendix D say so", 1, "the journal's page asks for payment; its NCA is LiNi0.90Co0.05Al0.05O2, this cell's is not given; no other NCA model passes (D270, D271)")
    row(c, 13, "not in print", "follows from input 12 by D264 (4)", "", "", "", 0, "its source emulates no adiabatic test; the study's own emulation is the way, once the numbers are in hand")
    row(c, 14, "carried over", "the present kinetics, unchanged", "", "Chem. Eng. J. 507 (2025) 160402", "inputs/kinetics/", 2, "a limit: these negatives hold silicon")
    row(c, 15, "carried over", "138.5", "C", "the same", "the separator's calorimetric peak", 2, "a limit")
    row(c, 16, "carried over", "the 720 g reference cell's", "", "the same, its Table 1", "p. 7", 2, "a limit")
    row(c, 17, "bracket", "0.249 to 0.376", "kg/kg", "the reference cell; Batteries 5 (2019) 23 (an NCA cell of 4.8 Ah)", "p. 7; its Table 1", 2, "the upper end is the positive's whole coating, binder and carbon included; 0.36 and 0.37 stand for two other NCA cells")
    row(c, 18, "bracket", "across 0.62 to 1.16; along 12.6 to 25.8", "W/(m K)", "Batteries 12 (2026) 500; J. Power Sources 522 (2022) 230829; Appl. Therm. Eng. (2023) 120959; J. Electrochem. Soc. (2021) abd64c", "Table 12; Table 9 No. 25; abstract; Table I", 1, "measured values; 0.3 and 30 are cited ones and do not widen it")
    row(c, 19, "bracket", "868 to 1,013 J/(kg K), so " + {A: "60.8 to 70.9", B: "58.6 to 68.4", C: "57.2 to 66.8"}[c], "J/K", "Batteries 12 (2026) 500; J. Power Sources 522 (2022) 230829", "Table 12; Table 6 No. 10", 1, "measured values, times the cell's own mass; about 70 J/K is printed for an unnamed 21700 cell")
    row(c, 20, "bracket", "14 to 59 W/(m K); 460 to 480 J/(kg K); 7,850 to 7,917 kg/m3", "", "J. Electrochem. Soc. (2021) abd64c; a handbook table; Batteries 12 (2026) 500; a steel maker's table", "Table I; the tables", 1)
    row(c, 21, "bracket", "0.1 to 0.8" if c != C else "0.1 to 0.95", "", "Batteries 11 (2025) 246; J. Electrochem. Soc. (2021) abd64c", "sec. 2.2; text", 1, {A: "bare cans by the picture; cited values, none measured", B: "bare cans by the photograph; cited values, none measured", C: "painted black, sec. 2, p. 3; cited values"}[c])
    row(c, 22, "bracket", "4.80 to 10", "W/(m2 K)", "D235 (2)", "textbook relations at 70 mm", 2)
    row(c, 23, "bracket", "200 to 3,700", "W/(m2 K)", "textbook, steel on steel", "D235", 2, "only where cells touch")
    row(c, 24, "bracket", "14.5 to 28.9", "kJ", "Walker et al., J. Power Sources (2022), open manuscript", "secs. 4.1 and 4.2, pp. 8 to 10", 2, "totals times shares, inferred: NCA 21700-K500 27.2 to 28.9, M50 14.5 to 23.6")
    row(c, 25, "bracket", "55.3 to 74.7", "kJ", "the same", "the same", 2, "NCA 21700-K500 55.3 to 67.5, M50 70.7 to 74.7")
    row(c, 26, "bracket", "about 2 to about 110", "s", "J. Electrochem. Soc. (2022) ac4fef; Appl. Energy (2023), an NCA cell of 4.8 Ah alone", "'around 2 s'; sec. 3.6", 1, "between them: 7.7 to 7.8 s (K500, energy over mean heat rate), 11 to 18 s (flames of NMC cells)")
    row(c, 27, "bracket", "the same", "s", "the same", "the same", 1)
    row(c, 28, "textbook", "as coded", "", "", "", 2)
ROWS.sort(key=lambda r: ((A, B, C).index(r["cell"]), r["n"]))
assert all([r["n"] for r in ROWS if r["cell"] == c] == list(range(1, 29)) for c in (A, B, C))

with open(os.path.join(HERE, "ledger.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, list(ROWS[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(ROWS)
with open(os.path.join(HERE, "ledger.md"), "w", encoding="utf-8") as fh:
    fh.write("# Stage 21: the ledger (Brief 49, Part A)\n\nWritten by `make_ledger.py`; the rule is D264, the verdicts are D269 to "
             "D271 (`results/stage21_gate.json`), what each NCA model lacks is in `nca_models.csv`. Kinds: a, the cell's own or the set-up; b, the chemistry; c, bracketed. \"Readings\" counts the separate readers.\n")
    for c in (A, B, C):
        fh.write("\n## %s\n\n| No. | Input | Kind | State | Value | Source and place | Readings | Note |\n|---|---|---|---|---|---|---|---|\n" % c)
        for r in ROWS:
            if r["cell"] == c:
                val = (r["value"] + " " + r["unit"]).strip()
                fh.write("| %d | %s | %s | %s | %s | %s | %s | %s |\n" % (r["n"], r["input"], r["kind"].split(",")[0], r["state"], val,
                         (r["source"] + (", " + r["place"] if r["place"] else "")).strip(), r["readings"], r["note"]))
RECORDS = [  # Stage 20's list (stage20_state.md), by the set-ups alone
    ("each neighbour's can temperature, tip on the side that faces the trigger, angle recorded; a second bare tip in the gas", "one tip on each of six neighbours, angle not given; none in the gas", "two tips on each of seven, angle only in the drawing; one tip in the flame, 8 cm above", "at mid-surface, number and angle not given; none in the gas"),
    ("sampling at 10 Hz or faster", "not given", "0.1 s, yes", "1,000 Hz, yes"),
    ("a heat flux gauge on the facing side", "none", "none", "none"),
    ("each neighbour's voltage at the same rate", "not given", "no", "wires welded on, no history printed"),
    ("where and when the can opened", "no camera in the set-up", "films from the front and the side, infrared from behind", "X-ray film"),
    ("the mass that leaves through the breach and the vent, apart", "not given", "the cells weighed, not apart", "no"),
    ("the trigger's released energy in the same module, the ambient, where the holder touches", "the water's inlet temperature alone", "none of the three in words", "none of the three"),
    ("the record as numbers until every cell is below 100 C", "a figure", "a figure, drawn as lines; data on request", "maxima and times in tables, two other tests in a figure"),
]
with open(os.path.join(HERE, "ledger.md"), "a", encoding="utf-8") as fh:
    fh.write("\n## What each set records, against Stage 20's list of what a test would have to record\n\n"
             "Read from the set-ups alone.\n\n| No. | What | Lao et al. 2020 | Chen et al. 2026 | P42A pairs |\n|---|---|---|---|---|\n")
    for i, r in enumerate(RECORDS, 1):
        fh.write("| %d | %s |\n" % (i, " | ".join(r)))
for c in (A, B, C):
    print(c, [(r["n"], r["state"]) for r in ROWS if r["cell"] == c and r["state"] in ("not in print", "printed elsewhere, not read")])
