# Stage 19's tables (src/stage19_tables.py, from the results files)

## Part A item 1: the passive maximum, tests 1 to 3

| Test | Angle | Nominal, central (C) | Joint draws, least to largest (C) | Corners' moves (K) | Band (C) | Band, FR4 none (C) | Measured (C) |
|---|---|---|---|---|---|---|---|
| 1 | facing | 34.8 | 33.8 to 37.8 | -2.4 to 19.8 | 31.3 to 57.5 | 31.3 to 44.6 | 49.7, 49.8, 51.6, 53.1, 53.3, 53.4 |
| 1 | 90 degrees | 33.6 | 32.6 to 36.4 | -2.4 to 20.3 | 30.2 to 56.7 | 30.2 to 43.3 |  |
| 1 | away | 33.1 | 32.1 to 35.7 | -2.5 to 20.4 | 29.7 to 56.1 | 29.7 to 42.7 |  |
| 2 | facing | 60.7 | 58.6 to 66.4 | -2.4 to 32.7 | 56.2 to 99.2 | 56.2 to 77.6 | 50.4, 50.8, 55.5, 58.1, 58.3, 58.8 |
| 2 | 90 degrees | 58.3 | 56.3 to 63.6 | -2.4 to 33.7 | 53.8 to 97.3 | 53.8 to 74.9 |  |
| 2 | away | 57.2 | 55.2 to 62.3 | -2.4 to 33.8 | 52.8 to 96.0 | 52.8 to 73.7 |  |
| 3 | facing | 66.9 | 64.8 to 72.8 | -2.4 to 32.9 | 62.3 to 105.7 | 62.3 to 84.1 | 53.8, 55.4, 56.1, 58.7, 60.3, 60.9 |
| 3 | 90 degrees | 64.4 | 62.3 to 69.9 | -2.4 to 33.9 | 59.8 to 103.8 | 59.8 to 81.3 |  |
| 3 | away | 63.3 | 61.2 to 68.5 | -2.4 to 33.9 | 58.7 to 102.4 | 58.7 to 80.0 |  |

## Part C item 2: the delivered heat by case

| Case | Heat delivered to one neighbour (J) | Share of the median ejected energy | Reads as |
|---|---|---|---|
| Two touching cells, Stage 18 (median; 95 % of its log-normal) | 5,911.4 (3,702.3 to 9,438.8) | 0.0770 (0.0482 to 0.1230) | a distribution |
| Unruptured trigger, 3 mm gap, tests 1 to 3: largest; median | 2,228.7; 0.0 | 0.0290; 0.0000 | upper bounds |
| Ruptured trigger (fitted), 3 mm gap, tests 4, 5, 6: threshold, 21.39 s pulse | 5,375.0; 6,645.8; 6,291.7 | 0.0700; 0.0866; 0.0820 | lower bounds |
| Ruptured trigger (capped), 3 mm gap, tests 4, 5, 6: threshold, 21.39 s pulse | 8,531.2; 8,593.8; 8,593.8 | 0.1112; 0.1120; 0.1120 | lower bounds |
| Ruptured trigger, flux from the time at the facing node, by the measured time | 920.2 to 1,110.1 | 0.0120 to 0.0145 | the can read, or an upper bound if the tip read the gas |
| Ruptured trigger, flux from the time at the facing node, by the end of a 5 s pulse | 1,110.1 to 2,331.5 | 0.0145 to 0.0304 | the can read, or an upper bound if the tip read the gas |
| Ruptured trigger, flux from the time at the facing node, by the end of a 21.39 s pulse | 4,748.4 to 9,972.7 | 0.0619 to 0.1300 | the can read, or an upper bound if the tip read the gas |
