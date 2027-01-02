# Stage 21, the state for the main chat

Branch `stage21` from `stage20` (386b26e7), pushed, not merged, tagged or released. Searches 4514d102 (05:35 UTC, 2 January 2027, before any was run), the kinetics rule 69371654 (11:34), the ledger 0fc866aa (12:05), then this. Records: `inputs/stage21/`, `results/stage21_*`, decisions D262 to D274. A second program agrees on all 165 items it compares, after one correction to a list.

## The result in three sentences
1. **The gate.** No model of an NCA positive has every parameter in print and in hand, so by the brief's rule the stage ends with Part A: no model was run, no prediction registered, no outcome asked for.
2. **The cells.** The Lishen cell of Lao et al. and the 4.8 Ah cell of Chen et al. have everything of their own in print, the bracketed parts aside; the P42A pairs fall, for want of the can's wall and the tests' state of charge.
3. **What is left standing.** Stage 20's reading has been neither supported nor weakened by another cell, and the first two sets stay usable for blind predictions once an NCA model is complete.

## The ledger (whole: `inputs/stage21/ledger.md`)
| Input | Lishen LR2170SF, Lao et al. 2020 | 4.8 Ah cell, unnamed, Chen et al. 2026 | Molicel P42A, Fransson et al. 2024 |
|---|---|---|---|
| Size; mass | 21 by 70 mm; 70 g | 21.15 by 70 mm; 67.5 g | at most 21.7 by 70.2 mm; 65.9 g |
| Capacity; charge; energy | 4.5 Ah; 100 %; 16.2 Wh | 4.8 Ah; 100 %; 17.4 Wh | 4.2 Ah; **charge not in print** |
| Can wall | 0.22 or 0.30 mm | 0.23 mm | **not in print** |
| Arrangement; gap | 27 in parallel, six in series, staggered; six neighbours; 2.5 mm | one in a ring of six, one outside; 0, 0.5, 1.5 mm; 17 tests | pairs; touching |
| Trigger | 100 W wire | nail along the axis, 15 to 35 mm | nail at the middle, 1 to 3 mm |
| Held and cooled by | ABS plates; water pipe, its contact open | epoxy plates; not cooled | stacking holder |
| Thermocouples; sampling | one on each of seven, angle open; not given | one, and two on each of seven, height open; 0.1 s | at mid-surface, number and angle open; 1 kHz |
| Ambient | not given; water 25 C | 19 to 27 C, from the figure | not given |
| NCA kinetics; runaway level | not in hand; not determinable | the same | the same |
| Rule (a); goes on | passes; no | passes (author's word on the name); no | falls; no |

Bracketed for all: the positive 0.249 to 0.376 of the mass; 0.62 to 1.16 W/(m K) across and 12.6 to 25.8 along; 868 to 1,013 J/(kg K); can 14 to 59 W/(m K); emissivity 0.1 to 0.8 (0.95 painted); convection 4.8 to 10 and contact 200 to 3,700 W/(m2 K); trigger 14.5 to 28.9 kJ through the body and 55.3 to 74.7 kJ ejected; release about 2 to 110 s.

## What each NCA model lacks
- **Koenig and Deng 2026:** the eleven functions of its first two steps (121 weights, in a supplement behind payment, not read); how the state of charge enters them; the starting amounts; the gram of the heats. The two files you sent settle its NCA, LiNi0.90Co0.05Al0.05O2, and its samples, not these.
- **Kong et al. 2021:** headings that fit its numbers, and a number to check it by. **Dissertation of 2025:** a rate law and every rate parameter, as far as it opened. **Shurtz 2020:** every rate parameter.

## Predictions and verdicts
None, blind or otherwise. Registry, counted again from the files: 189, of which 117 held and 72 failed, as before.

| Brief's prediction | Fell because of |
|---|---|
| 1, maxima without propagation | the rule alone; it asks no number of the positive below its reactions |
| 2, clocks | the separator's: the rule alone; the skin's and the whole cell's: the kinetics, and the level that follows from them |
| 3, synthesis | the same as the last |
| 4, several gaps | kinetics and level |
| 5, P42A pairs | can wall, charge, kinetics, level; outcomes known before |

## The synthesis beside the M50's
| How they failed | M50 (Stage 20) | NCA cells |
|---|---|---|
| As whole cells heated from outside | refuted by the peaks (0 of 14) | not determinable |
| At the skin, the stored energy doing the rest | consistent on every line, which is no proof | not determinable |
| Later than the readings peak | refuted (12 of 14 show one event) | not determinable |

## What the sets record of Stage 20's eight things
| | 1 tips | 2 10 Hz | 3 flux | 4 voltage | 5 opening | 6 mass | 7 energy, ambient | 8 numbers |
|---|---|---|---|---|---|---|---|---|
| Lao | part | not given | no | not given | no | not given | no | figure |
| Chen | part | yes | no | no | films | weighed whole | no | figure; on request |
| P42A | part | yes | no | not printed | X-ray | no | no | part, in tables |

## What would reopen it, and what to keep closed
- **Needed:** for one NCA model, every rate parameter, the starting amounts (or their inference, borne out by the check), how the charge enters, and the gram of the heats (`nca_models.csv`). Then the check of D267 (3): nine peaks, 3 K and 5 %, seven to pass.
- **Also worth having, per cell:** Lishen, the pipe's course and contact, the thermocouples' angle; 4.8 Ah cell, its maker and steel, the thermocouples' height; P42A, can wall, charge, ambient; for all, calorimetry, specific heat and conductivities of the cell itself.
- **Keep from whoever predicts (D273):** the second article's title, abstract and results, the sealed copy and its file name, and this branch at 0fc866aa, which quoted words that point at the article's question (cut since); the first set's Table II and results.
- **Could not write those predictions:** readers S, M and N; the session that passes your files on; for the first set reader C and the reader of Stage 20 who met its count; for the second set the writer of this record, who met no outcome but met those words.

## Corrections to the brief (D262)
- All sixteen P42A outcomes and the nine times were already in the record: nothing there is blind.
- Chen et al. stand in one sentence of D252 (5) and nowhere else; the count of Lao et al.'s modules that the brief calls seen is not in the record.
- Stage 20's two searches were stopped by hand after at most 2 h 44 min; five hours or more is an estimate.
- The model takes more than the brief lists: mass, the can's properties, emissivity, convection, the release times, and for this NCA model the lithium removed at full charge.
- 255.68 C rests on a band that its source draws and does not print; 138.5 C is this study's computed peak.

## What remains for the author
- Whether `stage21`, with `stage20` and `stage19` under it, is merged and released, and whether the words in 0fc866aa's history may stay.
- The supplement of Koenig and Deng, if a library or its authors can give it.
- To keep the second article's title and file out of any chat that would write its predictions.
