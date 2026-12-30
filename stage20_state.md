# Stage 20, the state for the main chat

Branch `stage20` from `stage19` (db12958), pushed, not merged, tagged or released. A0 7f907a9d (06:25:22 UTC, 29 December 2026), predictions 2cf4c564 (06:37:07 UTC, before any run), results f4436d78. Records: `results/stage20_*`, decisions D251 to D261.

## The result in three sentences

1. **When.** Read as the can, the flux that each measured time implies brings the separator's level (C4) at 2.2 to 5.5 s, before all fourteen confirmed peaks (4 to 10 s), and the skin's (C1) at 6.6 to 14.6 s, but the model's whole cell (C8) only at 25 to 46 s, median 32.2 s, so by none of the peaks; the same in all 100 joint draws at the facing node (soonest 11.1 s), and if the tips sat at 90 degrees in all but 10 of 1,400 cases (post hoc, by the synthesis' rule with its second of grace: none in time in 78 draws, one to four of fourteen in 22); only if the neighbour's own 65.5 kJ are released from C4 on, a modelling choice, does the whole cell follow at 6.5 to 10.6 s, and read as the flame the tips say nothing of the can, but twelve of the fourteen show no second event.
2. **What it asks.** Failing by the measured peak asks 1.25 kJ of heat for the separator's melting (C4), 2.45 kJ for the skin (C1) and 11.75 kJ for the whole cell (C8) per neighbour, so 7.5, 14.7 and 70.5 kJ for six (0.10, 0.19 and 0.92 of the median ejected 76.7 kJ), at 1.25, 2.45 and 11.75 kW, where calorimetry's ejected energy is 19.2 kW over 4 s, 3.6 kW over 21.39 s and 0.7 kW over 110 s.
3. **What a rupture carries.** With half the ejected mass through the breach and central inputs the six facing halves capture 0.13, 0.25, 0.46 and 0.55 of its heat in 1.131, 4, 21.39 and 110 s, 6.5 kJ in 6 s where six whole cells ask 70.5 kJ and six skins 14.7 kJ; the release's duration owns 0.47 of the share's variance, then the solids' temperature, 0.22, and the share of the mass that leaves through the breach, 0.13, for which no source has a number.

## Results
| Quantity (nominal draw unless said) | C4, separator | C1, skin | C8, whole cell |
|---|---|---|---|
| Time under the flux from the time, facing node, over 18 neighbours (s) | 2.2 to 5.5 | 6.6 to 14.6 | 25.3 to 45.6 |
| The same with the stored energy released from C4 (s) | | 5.2 to 9.8 | 8.1 to 11.7 |
| Need by the peak, one neighbour (kJ; MW/m2) | 1.25; 0.09 | 2.45; 0.18 | 11.75; 0.84 |
| Six, over the median ejected energy | 0.10 | 0.19 | 0.92 |
| Threshold, test 4, 1.131 / 5 / 21.39 s, facing half (kJ) | 0.65 / 1.10 / 1.96 | 1.27 / 2.14 / 1.73 | 5.35 / 5.35 / 5.81 |
| The same, a sixth of the circumference (kJ) | 0.22 / 0.44 / 1.04 | 0.43 / 0.86 / 1.21 | 7.10 / 5.81 / 5.73 |
| Lower half of the height over the whole (three-dimensional) | 0.50 / 0.50 / 0.50 | 0.50 / 0.50 / 0.55 | 1.21 / 1.00 / 0.87 |
| Over the joint draws | need 1.19 kJ | need 2.32 kJ; sixth over half 0.34 / 0.40 / 0.72 | need 11.30 kJ; sixth over half 1.31 / 1.07 / 0.99; soonest time 11.1 s |

## Predictions
20 of 29 held, 9 failed. Blind: 16 held, 4 failed; not blind: 2 held; computable from committed files: 2 held, 5 failed.

- **Held:** P1a (soonest C8 11.1 s), P1b (6.4 s at 90 degrees), P1c (median 32.2 s), P1d (none by the peak), P2a, P2c (8.1 s with the event), P4a (5.2 kJ), P4b, P5a (1.25 kJ), P5b (2.45 kJ), P5c (11.75 kJ), P6, P9a, P9b, P10d, P11a, P11b, P11c, P12a (two unfinished, the rule's limit), P12b.
- **Failed:** P2b (later than the peak in 5 under q(t_m - 1), at most 3 allowed), P3 (2 second events, 7 expected), P7a (0.46 at 21.39 s, 0.20 to 0.42), P7b (29.6 kJ, 17 to 27), P7c (the 95 % point passes six C1 needs), P8 (98.4 kW/m2 at 4 s, below 95.6), P10a (1.31 at 1.131 s, 0.90 to 1.10), P10b (1.21 at 1.131 s, 0.87 to 1.07), P10c (0.72 at 21.39 s, 0.53 within 0.07).

## Two things to know about the checks
- The independent read disagreed twice, on 12 numbers and, with the joint draws in, on 13 of 49,464: its second strike. The work stopped and was taken up on the author's word. Both programs had ranked needs too small for the runs to read as the largest; ten medians of neighbour 4-2 and three range ends move, no verdict and no number of this page. The last pass disagrees on none (D261 (4)).
- P12a stands at its limit: two of the 36 three-dimensional searches (C8, a sixth of the circumference in 1.131 s, whole height and lower half; five hours or more a run) were stopped by hand, unfinished, and it was known then that two is the most it allows.

## The synthesis (rule in D259 (1); "consistent" is not proof)
| How they failed | Times to 132 C | Peaks and what follows | Ring's energy | Power | Balance | Footprint |
|---|---|---|---|---|---|---|
| As whole cells heated from outside, the can read | consistent | inconsistent (0 of 14 by a second after the peak) | silent (70.5 kJ) | silent (11.75 kW) | silent | consistent |
| At the skin, their own stored energy doing the rest, the can read | consistent | consistent (11 of 14, the facing node or 90 degrees) | consistent (7.5 kJ) | consistent (1.25 kW) | consistent | consistent |
| Later than the readings peak, the flame read | silent | inconsistent (12 one event, 2 two) | consistent (35.1 kJ) | consistent (0.32 kW) | silent | consistent |

"Consistent" throughout is no proof: the event's energy and its 21.39 s release are Stage 7's modelling choice, and a flame that hides a later failure would show one event too.

## Corrections to the brief's statements (D251)
- 181.9 and 61.5 s belong to brackets 10 % wide, not to the thresholds: at the upper end of Stage 19's 1 % brackets C8 comes at a median of 453.6 s (21.39 s pulse, fitted trigger).
- "No flux brings the away node to 132 C by the measured time for seven neighbours" holds in 94 of the 100 draws.
- Four of the eighteen peaks as digitised are not the paper's own maxima (4-3, 5-2, 5-4, 6-4), so only fourteen are used where the peak matters; the latest peak is 9 or 10 s by the two readings.
- Fluxes held beyond 5 s (Stages 9 to 16, below about 20 kW/m2) and smaller areas for C1 (Stages 8 and 13) had been asked, for touching cells.
- C1 and C8 share one level, 255.68 C (255.7 is its rounding); "the ten nail tests" are the Databank's ten rows, 64.2, 76.7 and 89.3 kJ (least, median, largest).

## What a test would have to record
1. Each neighbour's can temperature, tip bonded to the can on the side that faces the trigger, its angle recorded, and a second bare tip beside it in the gas.
2. Sampling at 10 Hz or faster: at 1 Hz the flux that a time implies is uncertain by a factor of up to 2.
3. A heat flux gauge on the facing side of each neighbour, at two heights.
4. Each neighbour's voltage at the same rate: it dates its failure, which no temperature here does.
5. Where the can opened, its size and which neighbours it faces, by film or by X-ray, and from when to when it jets.
6. The mass that leaves through the breach and through the vent, caught apart, with its share of solids (no source gives it for any cell); the gas's composition; the solids' temperature by a thermal camera.
7. The trigger's released energy in the same module, the ambient at each test, and where the sheets touch the cells.
8. The record as numbers, not as a figure, until every cell is back below 100 C.

## What remains for the author
- Whether and when `stage20` (with `stage19` under it) is merged and released: nothing was merged, tagged or archived.
- The two published modules with thermocouples beside ruptured cells of another type (named in D252 (5)) stay unread, as possible blind tests once their cells' kinetics are in the study.
