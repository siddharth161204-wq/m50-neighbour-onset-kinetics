# Stage 21: the ledger (Brief 49, Part A)

Written by `make_ledger.py`; the rule is D264, the verdicts are D269 to D271 (`results/stage21_gate.json`), what each NCA model lacks is in `nca_models.csv`. Kinds: a, the cell's own or the set-up; b, the chemistry; c, bracketed. "Readings" counts the separate readers.

## Lishen LR2170SF (Lao et al. 2020)

| No. | Input | Kind | State | Value | Source and place | Readings | Note |
|---|---|---|---|---|---|---|---|
| 1 | make and type | a | in print | Lishen LR2170SF; NCA; graphite with SiO | J. Electrochem. Soc. 167 (2020) 090519, Table I | 2 |  |
| 2 | diameter and length | a | in print | 21 by 70; specification 21.7 +- 0.2 by 70.9 +- 0.2 mm | J. Electrochem. Soc. 167 (2020) 090519; maker's specification LR2170SF, 16 May 2018, Table I; section 4 | 2 | the two differ by 0.7 and 0.9 mm; neither says whether a sleeve is counted |
| 3 | mass | a | in print | 70; specification 72 +- 4 g | J. Electrochem. Soc. 167 (2020) 090519; maker's specification LR2170SF, 16 May 2018, Table I; section 3.9 | 2 |  |
| 4 | capacity and the state of charge of the test | a | in print | 4.50 +- 0.06 Ah; 100 % charged; average working voltage 3.60 V, so 16.2 Wh or 58,320 J | J. Electrochem. Soc. 167 (2020) 090519; maker's specification LR2170SF, 16 May 2018, Table I and Experimental; sections 3.1 and 3.3 | 2 | the energy is the product: no source that the maker wrote prints it |
| 5 | can wall | a | in print | 0.22 mm or 0.30 mm, by module; low-carbon steel | J. Electrochem. Soc. 167 (2020) 090519, Table I | 2 |  |
| 6 | arrangement and gap | a | in print | 27 in parallel and six in series; staggered rows; the trigger inside the module with six neighbours, none touching; shortest distance 2.5 mm | J. Electrochem. Soc. 167 (2020) 090519, Experimental; Fig. 1 (c) and its inset, read as a picture | text 2, picture 1 | on the drawing the six stand at 0, 60, 121, 180, 241 and 299 degrees and at 1.00, 0.98, 0.98, 1.00, 1.04 and 1.04 of the pitch in a row (+- 0.01) |
| 7 | what triggers the first cell | a | in print | a Cr20Ni80 wire of 100 W round the middle third of the trigger, insulating tape under and over it, about nine turns | J. Electrochem. Soc. 167 (2020) 090519, Experimental; Fig. 1 (a) | text 2, picture 1 | the turns are counted on the drawing |
| 8 | what holds and what cools the cells | a | open part | ABS plates at both ends and one side; an aluminium water pipe, 0.5 L/min, inlet 25 C, run only after the trigger's runaway; aluminium sheets on the ends | J. Electrochem. Soc. 167 (2020) 090519, Experimental; Fig. 1 (d) | text 2, picture 1 | which of the seven cells the pipe passes, and whether it touches them, stands neither in the text nor in the picture: from no pipe at them to contact with the trigger and two neighbours |
| 9 | where each thermocouple sat | a | open part | one on each of cells 1 to 7; on the trigger 2 mm below the wire | J. Electrochem. Soc. 167 (2020) 090519, Experimental; Fig. 1 (a) and caption | text 2, picture 1 | the angle and height on cells 2 to 7 are not drawn: the same location by the text, any angle |
| 10 | ambient | a | open part | not given; the cooling water enters at 25 C | J. Electrochem. Soc. 167 (2020) 090519, Experimental | 2 | bracket from the water's 25 C and the figure's first readings |
| 11 | sampling | a | open part | not given | J. Electrochem. Soc. 167 (2020) 090519, Experimental | 2 | the figure's own resolution is the limit |
| 12 | decomposition model of the positive | b | printed elsewhere, not read | eleven functions of the lithium removal; only the five numbers of the third step are in hand | Koenig and Deng, J. Energy Storage 158 (2026) 121853, supplement, its Sec. III.2 and Appendix D say so | 1 | the journal's page asks for payment; its NCA is LiNi0.90Co0.05Al0.05O2, this cell's is not given; no other NCA model passes (D270, D271) |
| 13 | runaway level | b | not in print | follows from input 12 by D264 (4) |  | 0 | its source emulates no adiabatic test; the study's own emulation is the way, once the numbers are in hand |
| 14 | decomposition of the negative with its electrolyte; initial SEI | carried over | carried over | the present kinetics, unchanged | Chem. Eng. J. 507 (2025) 160402, inputs/kinetics/ | 2 | a limit: these negatives hold silicon |
| 15 | separator's melting and its level | carried over | carried over | 138.5 C | the same, the separator's calorimetric peak | 2 | a limit |
| 16 | reactant masses per cell mass, negative, electrolyte, separator | carried over | carried over | the 720 g reference cell's | the same, its Table 1, p. 7 | 2 | a limit |
| 17 | mass of the positive's active material per cell mass | c | bracket | 0.249 to 0.376 kg/kg | the reference cell; Batteries 5 (2019) 23 (an NCA cell of 4.8 Ah), p. 7; its Table 1 | 2 | the upper end is the positive's whole coating, binder and carbon included; 0.36 and 0.37 stand for two other NCA cells |
| 18 | roll's conductivity across and along the layers | c | bracket | across 0.62 to 1.16; along 12.6 to 25.8 W/(m K) | Batteries 12 (2026) 500; J. Power Sources 522 (2022) 230829; Appl. Therm. Eng. (2023) 120959; J. Electrochem. Soc. (2021) abd64c, Table 12; Table 9 No. 25; abstract; Table I | 1 | measured values; 0.3 and 30 are cited ones and do not widen it |
| 19 | heat capacity | c | bracket | 868 to 1,013 J/(kg K), so 60.8 to 70.9 J/K | Batteries 12 (2026) 500; J. Power Sources 522 (2022) 230829, Table 12; Table 6 No. 10 | 1 | measured values, times the cell's own mass; about 70 J/K is printed for an unnamed 21700 cell |
| 20 | can's conductivity, density and specific heat | c | bracket | 14 to 59 W/(m K); 460 to 480 J/(kg K); 7,850 to 7,917 kg/m3 | J. Electrochem. Soc. (2021) abd64c; a handbook table; Batteries 12 (2026) 500; a steel maker's table, Table I; the tables | 1 |  |
| 21 | emissivity | c | bracket | 0.1 to 0.8 | Batteries 11 (2025) 246; J. Electrochem. Soc. (2021) abd64c, sec. 2.2; text | 1 | bare cans by the picture; cited values, none measured |
| 22 | room convection | c | bracket | 4.80 to 10 W/(m2 K) | D235 (2), textbook relations at 70 mm | 2 |  |
| 23 | contact between cans, or can and holder | c | bracket | 200 to 3,700 W/(m2 K) | textbook, steel on steel, D235 | 2 | only where cells touch |
| 24 | trigger's energy through its body | c | bracket | 14.5 to 28.9 kJ | Walker et al., J. Power Sources (2022), open manuscript, secs. 4.1 and 4.2, pp. 8 to 10 | 2 | totals times shares, inferred: NCA 21700-K500 27.2 to 28.9, M50 14.5 to 23.6 |
| 25 | trigger's ejected energy | c | bracket | 55.3 to 74.7 kJ | the same, the same | 2 | NCA 21700-K500 55.3 to 67.5, M50 70.7 to 74.7 |
| 26 | time over which the trigger releases its heat | c | bracket | about 2 to about 110 s | J. Electrochem. Soc. (2022) ac4fef; Appl. Energy (2023), an NCA cell of 4.8 Ah alone, 'around 2 s'; sec. 3.6 | 1 | between them: 7.7 to 7.8 s (K500, energy over mean heat rate), 11 to 18 s (flames of NMC cells) |
| 27 | time over which the neighbour's stored energy is released | c | bracket | the same s | the same, the same | 1 |  |
| 28 | air's properties, Stefan-Boltzmann, gas constant, textbook relations | no cell's: textbook or definition | textbook | as coded |  | 2 |  |

## the unnamed 4.8 Ah cell (Chen et al. 2026)

| No. | Input | Kind | State | Value | Source and place | Readings | Note |
|---|---|---|---|---|---|---|---|
| 1 | make and type | a | open part | maker and type not named; NCA; silicon and graphite | Appl. Energy 420 (2026) 128144, sec. 2.3, p. 3 | 2 | goes on by the author's word (D266 (2)) |
| 2 | diameter and length | a | in print | 21.15 +- 0.20 by 70 mm | Appl. Energy 420 (2026) 128144, sec. 3.6, pp. 12 and 13 | 2 | the length is the authors' figure for the format |
| 3 | mass | a | in print | 67.5 +- 1.5 g | Appl. Energy 420 (2026) 128144, sec. 2.3, p. 3 | 2 |  |
| 4 | capacity and the state of charge of the test | a | in print | 4.8 Ah; 100 % charged; 3.62 V, so 17.38 Wh or 62,554 J; 257 Wh/kg gives 17.35 Wh | Appl. Energy 420 (2026) 128144, sec. 2.3, p. 3 | 2 |  |
| 5 | can wall | a | in print | 0.23 (0.21 to 0.26) mm | Appl. Energy 420 (2026) 128144, sec. 2.3, p. 4; sec. 3.6, pp. 12 and 13 | 2 | measured on fresh cells in the authors' earlier paper; the can's steel is not named |
| 6 | arrangement and gap | a | in print | eight cells: the trigger in the middle of a ring of six, the eighth outside at the square root of three pitches; gaps 0, 0.5 and 1.5 mm; 17 tests (6, 4, 7) | Appl. Energy 420 (2026) 128144, sec. 2.3, p. 3; Fig. 1; Table 1, its test columns | 2 |  |
| 7 | what triggers the first cell | a | in print | a steel nail of 8 mm along the trigger's axis, 6 mm/s (100 in one test), 15, 25 or 35 mm deep; the trigger's can scored in three tests at 1.5 mm | Appl. Energy 420 (2026) 128144, sec. 2.3, pp. 3 and 4 | 2 |  |
| 8 | what holds and what cools the cells | a | open part | two plates of flame-retardant epoxy, 130 by 100 by 15 mm, one at each end; no electrical connection; no cooling described; open air by the photograph | Appl. Energy 420 (2026) 128144, sec. 2.1, p. 2; Fig. 1 | 2 | the resin's conductivity and the fit at the cells' ends are not given |
| 9 | where each thermocouple sat | a | open part | type K; one on the trigger, two on each other cell, on the side that faces the trigger and on the opposite side | Appl. Energy 420 (2026) 128144, sec. 2.1, p. 3; Fig. 1 (c) | 2 | the height is not given; the drawing puts the inner tips 27 to 33 degrees beside the line of centres (two readings, +- 3) |
| 10 | ambient | a | open part | not in words; before time zero the curves of six tests stand at 27, 21, 24, 20, 19 and 19 C | Appl. Energy 420 (2026) 128144, Fig. 3, left of time zero | 2 | two readings agree within 1 C; 19 to 27 C for the other eleven tests |
| 11 | sampling | a | in print | 0.1 s | Appl. Energy 420 (2026) 128144, sec. 2.1, p. 3 | 2 | the logger's own renewal per channel is to be checked in its data sheet |
| 12 | decomposition model of the positive | b | printed elsewhere, not read | eleven functions of the lithium removal; only the five numbers of the third step are in hand | Koenig and Deng, J. Energy Storage 158 (2026) 121853, supplement, its Sec. III.2 and Appendix D say so | 1 | the journal's page asks for payment; its NCA is LiNi0.90Co0.05Al0.05O2, this cell's is not given; no other NCA model passes (D270, D271) |
| 13 | runaway level | b | not in print | follows from input 12 by D264 (4) |  | 0 | its source emulates no adiabatic test; the study's own emulation is the way, once the numbers are in hand |
| 14 | decomposition of the negative with its electrolyte; initial SEI | carried over | carried over | the present kinetics, unchanged | Chem. Eng. J. 507 (2025) 160402, inputs/kinetics/ | 2 | a limit: these negatives hold silicon |
| 15 | separator's melting and its level | carried over | carried over | 138.5 C | the same, the separator's calorimetric peak | 2 | a limit |
| 16 | reactant masses per cell mass, negative, electrolyte, separator | carried over | carried over | the 720 g reference cell's | the same, its Table 1, p. 7 | 2 | a limit |
| 17 | mass of the positive's active material per cell mass | c | bracket | 0.249 to 0.376 kg/kg | the reference cell; Batteries 5 (2019) 23 (an NCA cell of 4.8 Ah), p. 7; its Table 1 | 2 | the upper end is the positive's whole coating, binder and carbon included; 0.36 and 0.37 stand for two other NCA cells |
| 18 | roll's conductivity across and along the layers | c | bracket | across 0.62 to 1.16; along 12.6 to 25.8 W/(m K) | Batteries 12 (2026) 500; J. Power Sources 522 (2022) 230829; Appl. Therm. Eng. (2023) 120959; J. Electrochem. Soc. (2021) abd64c, Table 12; Table 9 No. 25; abstract; Table I | 1 | measured values; 0.3 and 30 are cited ones and do not widen it |
| 19 | heat capacity | c | bracket | 868 to 1,013 J/(kg K), so 58.6 to 68.4 J/K | Batteries 12 (2026) 500; J. Power Sources 522 (2022) 230829, Table 12; Table 6 No. 10 | 1 | measured values, times the cell's own mass; about 70 J/K is printed for an unnamed 21700 cell |
| 20 | can's conductivity, density and specific heat | c | bracket | 14 to 59 W/(m K); 460 to 480 J/(kg K); 7,850 to 7,917 kg/m3 | J. Electrochem. Soc. (2021) abd64c; a handbook table; Batteries 12 (2026) 500; a steel maker's table, Table I; the tables | 1 |  |
| 21 | emissivity | c | bracket | 0.1 to 0.8 | Batteries 11 (2025) 246; J. Electrochem. Soc. (2021) abd64c, sec. 2.2; text | 1 | bare cans by the photograph; cited values, none measured |
| 22 | room convection | c | bracket | 4.80 to 10 W/(m2 K) | D235 (2), textbook relations at 70 mm | 2 |  |
| 23 | contact between cans, or can and holder | c | bracket | 200 to 3,700 W/(m2 K) | textbook, steel on steel, D235 | 2 | only where cells touch |
| 24 | trigger's energy through its body | c | bracket | 14.5 to 28.9 kJ | Walker et al., J. Power Sources (2022), open manuscript, secs. 4.1 and 4.2, pp. 8 to 10 | 2 | totals times shares, inferred: NCA 21700-K500 27.2 to 28.9, M50 14.5 to 23.6 |
| 25 | trigger's ejected energy | c | bracket | 55.3 to 74.7 kJ | the same, the same | 2 | NCA 21700-K500 55.3 to 67.5, M50 70.7 to 74.7 |
| 26 | time over which the trigger releases its heat | c | bracket | about 2 to about 110 s | J. Electrochem. Soc. (2022) ac4fef; Appl. Energy (2023), an NCA cell of 4.8 Ah alone, 'around 2 s'; sec. 3.6 | 1 | between them: 7.7 to 7.8 s (K500, energy over mean heat rate), 11 to 18 s (flames of NMC cells) |
| 27 | time over which the neighbour's stored energy is released | c | bracket | the same s | the same, the same | 1 |  |
| 28 | air's properties, Stefan-Boltzmann, gas constant, textbook relations | no cell's: textbook or definition | textbook | as coded |  | 2 |  |

## Molicel INR-21700-P42A (Fransson et al. 2024, the pairs)

| No. | Input | Kind | State | Value | Source and place | Readings | Note |
|---|---|---|---|---|---|---|---|
| 1 | make and type | a | in print | Molicel INR-21700-P42A; NCA; graphite with silicon | J. Power Sources 617 (2024) 234916, sec. 2, p. 3 | 2 |  |
| 2 | diameter and length | a | in print | 21.7 by 70.2, the largest mm | maker's data sheet of the P42A, version 1, the page | 2 |  |
| 3 | mass | a | in print | 65.94, mean of ten (65.75 to 66.11) g | UN 38.3 report of the P42A, 2019, test T1, p. 4 | 2 |  |
| 4 | capacity and the state of charge of the test | a | not in print | 4.2 Ah, 3.6 V, 15.1 to 15.5 Wh; the tests' state of charge is not given | maker's data sheet of the P42A, version 1; UN 38.3 report of the P42A, 2019; J. Power Sources 617 (2024) 234916, the page; p. 1; sec. 2 | 2 | 100 % is printed for another series in the same chamber; the thesis behind the pairs could not be opened |
| 5 | can wall | a | not in print | steel, wall not given | maker's data sheet of the P42A, version 1; J. Power Sources 617 (2024) 234916, every source of this cell that was read | 2 | walls of other 21700 cells run from 0.20 to 0.30 mm, the same maker's P45B at 0.20 to 0.23 |
| 6 | arrangement and gap | a | in print | two cells in direct contact | J. Power Sources 617 (2024) 234916, sec. 2, p. 3 | 2 |  |
| 7 | what triggers the first cell | a | in print | a nail near the middle of the trigger, 6 mm/s, about 1 to 3 mm deep | J. Power Sources 617 (2024) 234916, sec. 2, p. 3 | 2 |  |
| 8 | what holds and what cools the cells | a | open part | cells lying one above the other in a stacking holder, welded tabs; aluminium frame with printed inserts | J. Power Sources 617 (2024) 234916; J. Synchrotron Rad. 30 (2023), sec. 2, p. 3; p. 194 | 2 |  |
| 9 | where each thermocouple sat | a | open part | middle of the cell's surface, tape and conductive glue | J. Power Sources 617 (2024) 234916, sec. 2, p. 3 | 2 | angle not given |
| 10 | ambient | a | open part | not given | J. Power Sources 617 (2024) 234916, sec. 2 | 2 |  |
| 11 | sampling | a | in print | 1,000 Hz | J. Synchrotron Rad. 30 (2023), the chamber's paper | 2 |  |
| 12 | decomposition model of the positive | b | printed elsewhere, not read | eleven functions of the lithium removal; only the five numbers of the third step are in hand | Koenig and Deng, J. Energy Storage 158 (2026) 121853, supplement, its Sec. III.2 and Appendix D say so | 1 | the journal's page asks for payment; its NCA is LiNi0.90Co0.05Al0.05O2, this cell's is not given; no other NCA model passes (D270, D271) |
| 13 | runaway level | b | not in print | follows from input 12 by D264 (4) |  | 0 | its source emulates no adiabatic test; the study's own emulation is the way, once the numbers are in hand |
| 14 | decomposition of the negative with its electrolyte; initial SEI | carried over | carried over | the present kinetics, unchanged | Chem. Eng. J. 507 (2025) 160402, inputs/kinetics/ | 2 | a limit: these negatives hold silicon |
| 15 | separator's melting and its level | carried over | carried over | 138.5 C | the same, the separator's calorimetric peak | 2 | a limit |
| 16 | reactant masses per cell mass, negative, electrolyte, separator | carried over | carried over | the 720 g reference cell's | the same, its Table 1, p. 7 | 2 | a limit |
| 17 | mass of the positive's active material per cell mass | c | bracket | 0.249 to 0.376 kg/kg | the reference cell; Batteries 5 (2019) 23 (an NCA cell of 4.8 Ah), p. 7; its Table 1 | 2 | the upper end is the positive's whole coating, binder and carbon included; 0.36 and 0.37 stand for two other NCA cells |
| 18 | roll's conductivity across and along the layers | c | bracket | across 0.62 to 1.16; along 12.6 to 25.8 W/(m K) | Batteries 12 (2026) 500; J. Power Sources 522 (2022) 230829; Appl. Therm. Eng. (2023) 120959; J. Electrochem. Soc. (2021) abd64c, Table 12; Table 9 No. 25; abstract; Table I | 1 | measured values; 0.3 and 30 are cited ones and do not widen it |
| 19 | heat capacity | c | bracket | 868 to 1,013 J/(kg K), so 57.2 to 66.8 J/K | Batteries 12 (2026) 500; J. Power Sources 522 (2022) 230829, Table 12; Table 6 No. 10 | 1 | measured values, times the cell's own mass; about 70 J/K is printed for an unnamed 21700 cell |
| 20 | can's conductivity, density and specific heat | c | bracket | 14 to 59 W/(m K); 460 to 480 J/(kg K); 7,850 to 7,917 kg/m3 | J. Electrochem. Soc. (2021) abd64c; a handbook table; Batteries 12 (2026) 500; a steel maker's table, Table I; the tables | 1 |  |
| 21 | emissivity | c | bracket | 0.1 to 0.95 | Batteries 11 (2025) 246; J. Electrochem. Soc. (2021) abd64c, sec. 2.2; text | 1 | painted black, sec. 2, p. 3; cited values |
| 22 | room convection | c | bracket | 4.80 to 10 W/(m2 K) | D235 (2), textbook relations at 70 mm | 2 |  |
| 23 | contact between cans, or can and holder | c | bracket | 200 to 3,700 W/(m2 K) | textbook, steel on steel, D235 | 2 | only where cells touch |
| 24 | trigger's energy through its body | c | bracket | 14.5 to 28.9 kJ | Walker et al., J. Power Sources (2022), open manuscript, secs. 4.1 and 4.2, pp. 8 to 10 | 2 | totals times shares, inferred: NCA 21700-K500 27.2 to 28.9, M50 14.5 to 23.6 |
| 25 | trigger's ejected energy | c | bracket | 55.3 to 74.7 kJ | the same, the same | 2 | NCA 21700-K500 55.3 to 67.5, M50 70.7 to 74.7 |
| 26 | time over which the trigger releases its heat | c | bracket | about 2 to about 110 s | J. Electrochem. Soc. (2022) ac4fef; Appl. Energy (2023), an NCA cell of 4.8 Ah alone, 'around 2 s'; sec. 3.6 | 1 | between them: 7.7 to 7.8 s (K500, energy over mean heat rate), 11 to 18 s (flames of NMC cells) |
| 27 | time over which the neighbour's stored energy is released | c | bracket | the same s | the same, the same | 1 |  |
| 28 | air's properties, Stefan-Boltzmann, gas constant, textbook relations | no cell's: textbook or definition | textbook | as coded |  | 2 |  |

## What each set records, against Stage 20's list of what a test would have to record

Read from the set-ups alone.

| No. | What | Lao et al. 2020 | Chen et al. 2026 | P42A pairs |
|---|---|---|---|---|
| 1 | each neighbour's can temperature, tip on the side that faces the trigger, angle recorded; a second bare tip in the gas | one tip on each of six neighbours, angle not given; none in the gas | two tips on each of seven, angle only in the drawing; one tip in the flame, 8 cm above | at mid-surface, number and angle not given; none in the gas |
| 2 | sampling at 10 Hz or faster | not given | 0.1 s, yes | 1,000 Hz, yes |
| 3 | a heat flux gauge on the facing side | none | none | none |
| 4 | each neighbour's voltage at the same rate | not given | no | wires welded on, no history printed |
| 5 | where and when the can opened | no camera in the set-up | films from the front and the side, infrared from behind | X-ray film |
| 6 | the mass that leaves through the breach and the vent, apart | not given | the cells weighed, not apart | no |
| 7 | the trigger's released energy in the same module, the ambient, where the holder touches | the water's inlet temperature alone | none of the three in words | none of the three |
| 8 | the record as numbers until every cell is below 100 C | a figure | a figure, drawn as lines; data on request | maxima and times in tables, two other tests in a figure |
