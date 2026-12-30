# Onset kinetics on a resolved neighbour cell: where a whole-cell threshold and a local one disagree

::: byline
Siddharth Satte, Independent researcher, Pune, India, 19 December 2026. A pre-registered study: predictions commits b09ef1d (Stages 1, 2) and 2657aee (Stage 3), each public before its kinetics ran on an archived history. [doi.org/10.5281/zenodo.23279455](https://doi.org/10.5281/zenodo.23279455){.nobr}; [github.com/siddharth161204-wq/m50-neighbour-onset-kinetics](https://github.com/siddharth161204-wq/m50-neighbour-onset-kinetics){.nobr}.
:::

<div class="headline">

1. With copper busbars (500 mW/K in all) and the largest Databank energy (33.2 kJ), the resolved neighbour's hottest node starts to self-heat at 0.15 K/min 23.4 and 26.4 s before the lumped node (10 and 30 s releases); under the posterior-mean B-CRNN kinetics of Koenig, Zhao and Deng each start is a fresh SEI decomposing at 108.4 C.
2. The smallest busbar conductance at which only the local chemistry starts is 100 mW/K under those kinetics (21.5 kJ).
3. Over 200 draws of their kinetic posterior the lumped node never starts first in any of the 42 cases; at 33.2 kJ, 30 s and 500 mW/K the lead runs from 15.4 to 58.9 s (2.5 to 97.5 %, median 26.3 s).
4. There, over the published spread of the roll's conductivity and heat capacity the hottest node's onset varies 0.027 times as much as over the kinetic posterior (standard deviations; the lumped node's 0.11 times): the kinetics set both.

</div>

![](../results/neighbour_onset_figure.png)

Figure 1. (a) First time each history self-heats at 0.15 K/min, 30 s release, 33.2 kJ (filled) and 21.5 kJ (hollow); ringed where only the hottest node starts. (b) Kinetic self-heating rate along the three histories, 33.2 kJ, 30 s, 500 mW/K; gaps: net endothermic (separator melting). (c) With the reaction heat (solid) and without (dashed): the hottest node enters the internal-short band at 19.2 s either way; the lumped node peaks at 226 C.

## Method

1. Kinetics: the B-CRNN of Koenig, Zhao and Deng (Chem. Eng. J. 507 (2025) 160402), averaged over its trained particles: three NCM811 cathode, seven anode-electrolyte-SEI-binder and one separator reaction, at their cell's reactant mass fractions.
2. Checks against the source: their DSC curves at 5 C/min are reproduced; our emulation of their ARC test gives T~in~ = 179.3 C, inside their main-cluster band of 169.0 to 198.0 C, but T~on~ = 199.8 C at their stated 1 C/min trigger, below their band of 255.7 to 302.1 C.
3. Stage 1, passive: BDF along three archived 0.5 s histories (hottest node, resolved mean, lumped node) of the 49 cases of the two-cell study (doi:10.5281/zenodo.23253738). Stage 2, reactive, one-way, five cases: the reaction heat fed into its solver.
4. Stage 3: 200 joint draws of the posterior's particles on nine cases (42 for P3); 30 Latin hypercube draws of the roll's conductivities and specific heat (O'Regan et al. 2022; Chen et al. 2021) in the published solver; 210 pairs (Figure 2, README).
5. Checks: halving tolerances, steps and grids moves the onsets by at most 7 × 10^−5^ of themselves; energy accounts close to 10^−11^ at the published conductivities; with a 10^4^ W/mK roll resolved and lumped agree within 0.8 K.

## Limits

1. The kinetics come from other cells (NCM811 and graphite DSC data, not the M50's silicon-graphite negative). The SEI is fresh; the mean model decomposes it even at 25 C, and with it gone the lead grows to 60 s (exploratory).
2. Stage 1 ignores the reaction heat; Stage 2 is one-way; conduction and radiation only, so ejecta, flame and venting are excluded and none of this is propagation. The internal short is the source's T~on~ band as a temperature, not a model; at its own 1 K/min trigger the lumped node would short too.
3. One geometry without the cap and tabs, constant properties, and a hottest node that is the envelope of local histories.
4. Stage 3 treats the three submodels' particles as independent; its thermal ranges are literature spreads, not measured uncertainties of this cell (contact, busbar, emissivity fixed); its ARC check failed the brief's acceptance, passing only as amended.

## Prediction scorecard

| | Prediction | Result | Measured |
|---|----------------------------------------------------|---------|------------------------------------|
| P1 | Hottest node over half the lumped time earlier | Held | 85 and 70 % earlier (central 86, 71 %) |
| P2 | The resolved mean starts in exactly 10 named cases | Held | The same 10 |
| P3 | Smallest only-local conductance 100 mW/K | Held | 100 mW/K; also 8.75 kJ at 500, as named |
| P4 | Hottest node at 10 K/min, lumped under 1 K/min | Held | In the 4 named cases |
| P5 | Stage 2: (a) only the hot spot shorts; (b) at 200 mW/K too; (c) neither at 21.5 kJ | (b) failed | (a), (c) held; (b) +0.6, +0.7 K (central 5 to 10 K) |
| | **Stage 3** (33.2 kJ, 30 s, 500 mW/K; P3 over the 42 cases) | | |
| P1 | Hottest node first in over 95 % of draws | Held | 100 % (central 99 %) |
| P2 | 95 % onset interval: hottest under 20 s, lumped over 20 s | Held | 9.3 and 52.9 s (central 8 and 40 s) |
| P3 | Only-local conductance 100 mW/K in over half, never above 200 | Failed | 21 %; 500 mW/K in 10.5 % |
| P4 | Hottest onset: thermal SD over 1.5 times kinetic | Failed | 0.027 (central 3) |
| P5 | Lumped onset: kinetic SD over 1.5 times thermal | Held | 9.5 (central 2) |
| P6 | Under 10 % start below 100 C (early SEI) | Failed | 36.5 %, in all nine cases |

## Stage 4 (v1.1)

1. Each of the posterior's three submodels varied alone over the same 200 draws, the other two at their posterior mean (a choice; the joint draws stay the headline); 33.2 kJ, 30 s, 500 and 100 mW/K; predictions commit a975f20.
2. The anode-electrolyte submodel, holding the SEI, carries essentially all of the variance: 0.997 of the lead's at 500 mW/K (0.89 to 1.09 for every output at both); NCM811 cathode 0.000, separator at most 0.002.
3. With it at its mean no draw starts below 100 C; varied, 37.5 % do.
4. Its central half (a parameter-space proxy for a tighter posterior, on all 57 varying parameters) narrows the lead's 95 % width only from 43.5 to 37.1 s (14.6 %); on the SEI's own parameters, 18.1 %.
5. Exploratory: the lead has two modes (starts by 122.4 C, or at 184.9 C and above) and a tighter posterior keeps both; in marginal draws the SEI's heat net of the separator's melting sets the mode.
6. Scorecard: P1 (SEI submodel over half the lead's variance) held, 0.997 (central 65 %); P2 (shares sum to 0.8 to 1.1) held, 0.998; P3 (under 5 % below 100 C) held, 0 %; P4 (over 40 % narrower) failed, 14.6 %; P5 (same ranking at 100 mW/K) held.

## Stage 5 (v1.2)

1. Against two-cell LG M50 tests of Fransson et al. (J. Power Sources 617 (2024) 234916; 9 of 16 propagated in 147 to 342 s): steel-on-steel contact 200 to 3,700 W/(m^2^ K), nickel-strip tabs, 33.2 kJ; conduction and radiation only (no venting, ejecta or flame); predictions b4883ba.
2. In none of 5,248 runs, the brief's 4,800-run factorial among them, does either neighbour reach 255.7 C within 900 s.
3. In the central case the resolved hot spot, on the line of contact, peaks at 192 C by 41 s; the lumped neighbour at 159 to 162 C at 255 to 270 s.
4. In any run at most 226.7 C (resolved) and 180.6 C (lumped); 13 of 16 trigger cells peaked above the central case's cell 1 (548 C).
5. Exploratory: over the paper's Section 2, in the central case, the face away and the lumped neighbour heat at 0.35 to 0.52 C/s (the line of contact faster), 3.5 to 5.2 times the tests without propagation (0.1 C/s) and near those with it (0.4), but not as hot.
6. Scorecard: P1 (in 147 to 342 s) failed; P6 (30 to 90 %) failed at 0 %; P2 (lumped later or never) held; P3 to P5 and P7 not met, so failed.
7. Lacking the tests' venting, ejecta and flame, the model was expected to propagate later than they did, if at all; it never does. Conduction and radiation alone do not suffice here, and P2 holds only because nothing propagates: whether a lumped cell can be trusted in a pack stays open.

## Stage 6 (v1.2)

1. The paper's 150 C criterion on the 36 Stage 5 grid runs (predictions c9586a8): only the lumped neighbour at the central contact crosses inside the measured 147 to 342 s, in 11 of 12 runs; the hot spot crosses at 7 to 22 s; the face away and the resolved mean never reach 150 C.
2. Trigger matched to the tests (releases of 17.5 to 25.2 s from the paper's supplementary Figure 10, conditional): at 33.2 kJ cell 1 peaks at 526 to 537 C in the central case, inside the measured 164 to 832 C; at the Databank's total with ejecta, 107 kJ, at 1,424 to 1,494 C (P4 failed).
3. Matched case, 442 runs with the 200 draws: neither neighbour reaches 255.7 C (hot spot at most 227 C, lumped 179 C), as in Stage 5.
4. At 107 kJ the hot spot reaches 255.7 C in every run at 8 to 17 s, the lumped neighbour 32 to 168 s later (P7 held); exploratory, at the tests' median trigger peak (704.5 C, 45.2 kJ) only the high contact ignites (hot spot 17 s, lumped 198 to 236 s).
5. Scorecard: P1 to P6 failed, five of them foreseeable from Stage 5's records, as the predictions state; P7 held.
6. The matched trigger does not ignite the neighbour by conduction and radiation; where the hot spot ignites it does so before any test propagated, the lumped neighbour inside their window in 13 of 50 runs. Next: the ignition condition (aged SEI, internal short as an event), set up, not run.

## Stage 7 (v1.3)

1. One trigger per test (predictions 714b1fd): the energy that puts cell 1 at each test's measured maximum (9.0 to 54.3 kJ for 164 to 832 C, central case, 21.39 s release); seven ignition conditions read from 96 runs (the sixteen tests at three contacts, fresh and aged SEI) and scored against the sixteen outcomes, the central contact registered.
2. At the central contact the hot spot at 255.7 C (C1) predicts 8 tests: 6 hits and 2 false alarms, 11 of 16 right, but every hit 130 to 323 s before the measured time; the lumped neighbour at 255.7 C (C2) predicts 2, both hits.
3. There the lumped neighbour at the paper's 150 C (C3) and the separator's melting, 138.5 C, at the hot spot (C4) or in the lumped neighbour (C5) each predict the same 14 tests: 8 hits and 6 false alarms, 9 of 16 right; C3's hits come 43 to 260 s early.
4. An aged SEI (none left) changes no hot-spot verdict at the central contact and raises the first self-heating from 108.4 C to 181.5 to 202.1 C (a cathode reaction); the other two releases and the separator's spread change no verdict.
5. At the central contact the internal short as an event (the cell's stored 65.52 kJ released over 21.39 s from the melt, a modelling choice) takes the hot spot to 1,504 to 1,584 C, about twice the hottest propagating neighbour (763 C): none of 28 runs lies in the measured 381 to 763 C, nor any at 63.36 kJ. Nothing in it is a source to a further cell; the geometry ends at the neighbour.
6. Scorecard: P1 (C1 in fewer than 9), P4 (C4 in more than 9) and P6 (no inversion) held; P2 (9 of 16, one short), P3 (1 of 8 within 60 s), P5 (raised, not lowered), P7 (C1 6 to 2) and P8 (0 of 28) failed, each as its predictions expected.
7. No criterion reproduces the tests: the whole cell's clocks predict too many (C3, C5) or too few (C2), the hot spot's come minutes early, and the event overshoots without venting or ejecta (in the Databank's nail tests the cell body kept 19 to 31 % of the energy). Exploratory: the hot spot's 255.7 C is a passing peak (262 to 307 C, then cooling), and no threshold on the trigger's peak gets more than 12 of 16 right.

## Stage 8 (v1.4)

1. The inverse question (predictions b8dafb4): what fraction f of each trigger's ejected energy (its body energy times the median ejected-to-body ratio of the Databank's ten M50 nail tests, 3.11: 27.9 to 168.6 kJ), delivered over 21.39 s as a flux through the half of the neighbour's can facing the trigger, would the model need to reproduce each test's outcome? A search finds f\*, the smallest fraction at which the neighbour meets a criterion; it is a model quantity, not a measurement of what reached the neighbour.
2. For the hot spot at 255.7 C (C1) f\* is 0 in eight tests (Stage 7's runs) and at most 0.1625 in every test; for the lumped neighbour (C2) at most 0.05 in thirteen and at most 0.4625 in all, both highest in M50_PT_Exp1, the smallest trigger.
3. The two groups overlap: the nine propagated tests need f\*(C1) of 0 to 0.0875, while the seven that did not propagate reach it at 0 to 0.1625 (C2: 0 to 0.2375 against 0 to 0.4625), so no single fraction reproduces the sixteen outcomes. If a delivered fraction set them, it would have had to vary from test to test, a quantity the tests did not control, and propagation at a given trigger would be a probability.
4. At f = 0.1, 0.2 and 0.3 for every test, C1, C2 and the lumped neighbour at 150 C (C3) each predict 14 to 16 tests and get 9 or 10 of 16 right; every clock crosses by 88.3 s after the release, and every hit comes 126 to 339 s early.
5. Not registered: a 10 or 60 s delivery puts M50_PT_Exp1's f\*(C1) at 0.1 to 0.1125 or 0.275 to 0.2875, the quarter of the facing half nearest the cap at 0.0375 to 0.05, and the ratio's bracket scales every f\* by 0.75 to 1.40. In the parallel tests, 20 % of the stored 65.52 kJ as Joule heat in the neighbour takes every hot spot to 255.7 C with no delivery.
6. Part D: Hoelle, Zimmermann and Hinrichsen's gas layer (J. Electrochem. Soc. 170 (2023) 060516; Eq. 28 and 29, Tables V and VI) between the roll and the can, at f = 0.2 in the three tests nearest the median trigger: the hot spot peaks at 192.4 to 196.5 C and does not reach 255.7 C within 900 s, where without the layer it does at 3.5 to 3.7 s, while the can reaches 1,886 to 1,924 C (with no melting or venting in the model). So with the layer f\*(C1) lies above 0.2 there, against 0 to 0.0125 without it; the lumped neighbour, one node, is unchanged by construction.
7. Scorecard: P1 (Stage 7's hits at 0, its misses below 0.3), P2 (the overlap), P5 (none above 12 of 16), P6 (no inversion, two tests at 0 read as equal) and P8 (the cap end lowers f\*(C1)) held; P3 (3 of 16 between 0.05 and 0.5), P4 (none within 60 s) and P7 (M50_PT_Exp1 lowered by 0.15 to 0.1625) failed, each as its predictions expected.
8. Exploratory: a fraction drawn for each test from one log-normal (median 0.027, against f\*(C2)) fits the outcomes not significantly better than one probability for every test (likelihood ratio 3.16, p = 0.075), nor does a logistic in the trigger energy (p = 0.32): sixteen tests do not resolve how the probability depends on the trigger.

## Stage 9 (v1.5)

1. Each test's own measurement read as a delivered fraction (predictions f4b25e6): f_t, at which a criterion is met at the measured time, for the nine tests that propagated; f_max, at which the thermocouple's node (the face away from the trigger, at mid-length) peaks at the measured maximum, for the seven that did not; each by bisection to a bracket of 0.005, or to a run within 10 s or 5 K. The propagated tests are read by their times only and the non-propagated by their peaks only: after ignition the model's temperatures are not comparable with the measured maxima (Stage 7's event overshot them about twofold).
2. With Stage 8's 21.39 s delivery the hot spot (C1) reproduces no measured time: wherever it crosses 255.7 C, it does so by 21.1 s. The lumped neighbour (C2) reproduces six of the nine within 10 s, at f_t = 0.0016 to 0.047 of the ejected energy (0.27 to 5.96 kJ), at most 0.019 above Stage 8's f\*(C2). In M50_PT_Exp4, ST_Exp3 and ST_Exp4 it goes, within 0.003125 of f, from not crossing to crossing 56.4 to 81.9 s before the measured time.
3. With no delivery the thermocouple's node already peaks 13.8 to 56.3 K above four of the five low maxima of the tests that did not propagate (f_max = 0); M50_PT_Exp1, the smallest trigger, needs 0.075 (2.09 kJ) for its 71 C. So the fractions do not separate the two groups either: that 0.075 lies above the smallest f_t(C2), M50_SP_Exp3's 0.0016, while the four zeros lie below every f_t. Exploratory: 0.27 and 0.56 for the maxima of 626 and 808 C.
4. Delivered instead as a constant power over 120, 240 or 360 s (conditional), 1.1 to 70.0 W reproduces seven or eight of the nine times through C2, and over 240 or 360 s one or two through C1 as well, with up to 25.2 kJ. A long delivery can often place a crossing inside its own duration by its power, though not always, so what it yields is the energy and power needed, against 0.27 to 5.96 kJ in 21.39 s under the near-threshold reading.
5. Not registered: in the runs at f_t(C2) the thermocouple's node reads 171.6 to 204.6 C at the measured time, within the onset temperatures of the paper's Fig. 3(a), about 168 to 205 C. What would tell the two readings apart is the neighbour's surface history before propagation, which the paper publishes for one test, M50_PT_Exp4.
6. Scorecard: P1 (no C1 time within 30 s), P2 (six of nine), P3 (every f_t(C2) at most 0.019 above f\*_hi), P7 (factors 0.75 and 1.40, P5 unchanged) and P8 (the aged SEI moves f_t(C2) by at most 0.003125) held; P4 (M50_ST_Exp1 and ST_Exp2 are met by C1 at f = 0), P5 and P6 (under 240 s only M50_ST_Exp3's hot spot reproduces its time, at 0.325; M50_PT_Exp4's 272 s lies after the delivery, and M50_PP_Exp2's crossing jumps past its 147 s) failed, each as its predictions expected.
7. Near its threshold the whole cell's clock has an induction of the measured order and the hot spot's has none; a few kJ in 21.39 s and 1 to 70 W for minutes each reproduce most measured times, and neither reading separates the tests that propagated from those that did not. f_t and f_max are fractions a conduction-and-delivery model needs, not measurements of what reached the neighbour.

## Stage 10 (v1.6)

1. M50_PT_Exp4's published history (predictions a3a49ca), read from the supplement's vector Figure 10 to 2.47 K and 0.45 s: the neighbour's thermocouple reaches 141.0 C by 45 s and rises steadily to 197.3 C at the onset, 271.5 s (22.8 K over the last 60 s), then jumps.
2. At the Stage 9 node the short delivery at its C2 bracket (f = 0.0375 and 0.040625 over 21.39 s) lies 16.3 and 16.8 K from it (root mean square to the onset), the long deliveries at their f_t 36.7 to 37.2 K, no delivery 47.4 K. Exploratory: the difference is the record's rise to 141 C by 45 s, which of the readings only the short delivery follows; after 100 s the short and the long C2 readings lie 8.8 to 12.0 K from the record, and none has its last rise. One test's history decides between the readings for that test only.
3. With no delivery the far face lies 41.7 K above the record of M50_PP_Exp3, which did not propagate, on average over 500 s (peaks 161.3 against 102.0 C).
4. The thermocouple's angle: the four low maxima need no delivery at the far face, at 88.3 degrees or facing the trigger (overshoot 13.8 to 159.9 K), and M50_PT_Exp1 needs 0.075, 0.0375 and 0 there; only facing the trigger, all five at 0, do the fractions separate the groups.
5. Held out, eight tests a side, no predictor (Stage 8's f\*, Stage 9's fraction) beats one probability for every test by P6's margin of 0.1 in the mean log score (the largest gain 0.062; permutation p 0.23 to 0.75, for the Brier score 0.20 to 0.75), and no model quantity ranks with the outcomes or the times (p at least 0.13): the sixteen tests cannot adjudicate between these models. Under the lumped neighbour's criterion the fraction a conduction model needs varies 42- to 208-fold from test to test.
6. Survey (26 web searches): one other dataset has the LG M50 with per-test outcomes and times, Read, Jones and Marco 2024 (seven cells 3 mm apart); its three propagated tests followed the trigger's sidewall rupture, the neighbours at 132 C 2 to 5 s after the penetration, which this model does not represent. The survey marks it as the dataset that qualifies and stops; whether a further stage runs it is decided separately.
7. Scorecard: P1, P4, P6 and P7 held; P2, P3, P5 and P8 failed, P3 as the predictions foresaw and P5 on a condition they named, which held.

## Stage 11 (v1.7)

1. Bands for the numbers a manuscript states (predictions 0e7bd0e): four of Stage 3's kinetic draws, chosen by rank of the hottest node's onset (5, 50, 151 and 196 of 200), and the four of its thermal draws at the ends of the roll's radial conductivity and heat capacity, for the thresholds of four tests (the smallest and the largest trigger and the two nearest the median), the far face of the five low-maximum tests and the times of the nine propagated; 216 runs. They are bands over four draws a side, not posterior intervals.
2. f\*(C1) does not move under any kinetic draw. f\*(C2) moves by at most one step of the search (0.0125) under the kinetics; across the thermal draws its band is up to 0.1 wide (M50_PT_Exp1, 0.39 to 0.49 at the smallest and the largest heat capacity). Within a test the non-zero f\*(C2) span at most a factor of 5.0, against 42 to 208 between tests; under every draw the four tests' E\*(C2) differ by 11.0 to 13.1 kJ, against at most 3.4 kJ within one test.
3. With no delivery the far face peaks above the four low maxima under every thermal draw (by 9.5 to 66.7 K) and at the high contact (19.9 to 64.9 K); at the low contact only M50_PP_Exp3's does (16.6 K), M50_ST_Exp1's coming within 1.0 K of its 128 C. The overshoot rests on the contact as much as on the roll, and under no draw or contact do the fractions separate the two groups.
4. At the posterior mean's f_t(C2) the kinetic draws move five of the six times the clock reproduced within 10 s by 1.5 to 56.3 s, and the two that start latest leave M50_PP_Exp4 and the three tests at their threshold uncrossed; within 10 s two to four of the nine are reproduced, against six. A time reproduced near a threshold belongs to the fraction and the kinetics together.
5. Scorecard: P2 (f\*(C1) unchanged) and P3 held; P1 (M50_ST_Exp2's f\*(C2) a third of its value under the two earliest draws), P4 (the low contact, foreseen from Stage 7's runs), P5 (the thermal bands the wider in all four tests) and P6 (only M50_PP_Exp4 loses its crossing; the other five move by less than 60 s) failed.

## Stage 12 (v1.8)

1. The trigger held to the calorimetry (predictions 981c1e6; ten runs): with its body energy capped at the Databank's largest for this cell, 33.2 kJ, the eight tests the fitted triggers ignite with no delivery ignite nothing; the hot spot peaks at 191.9 to 192.2 C at the central contact and 226.4 to 226.7 C at the high one, 63.5 to 63.8 and 29.0 to 29.3 K short of 255.7 C.
2. With one ejected energy for every test, the Databank's median (76.74 kJ), a test's fraction is its delivered energy over that energy. The searches match seven of the nine times (M50_ST_Exp4's newly, 337.6 against 342 s); the fractions read from the tests vary 22.6-fold (263.5 to 5,962.4 J; 47.6-fold as shares of 3.105 E_b) and the thresholds f\*(C2) 14.0-fold (73.0-fold), and the groups still overlap (M50_PT_Exp1's f_max 0.0272 against M50_SP_Exp3's f_t 0.0034).
3. So the conduction result does not rest on the fitted triggers, and the spread and the overlap of the delivered fraction survive a measured ejected energy; part of the larger spreads was the ejected energy's scaling with the fitted trigger.
4. Scorecard: P1 to P4 held, P1, P3 and P4 fixed by Stages 6 and 9's records before the runs, as the predictions recorded. Through Stage 12: 74 predictions, 36 failed.

## Stage 13 (v1.9)

1. Reduced models of the two thresholds, built from the model's own inputs and rate law and registered before any run (predictions fe10115): a closed form for a skin under the can (A1), a cross-section conduction model (A2), the ignition temperature (B1) and a two-body model with the cathode reaction's heat budget (B2).
2. The local threshold is conduction into a skin: from 5 to 120 s (Fourier number 0.025 to 0.60) every new resolved threshold lies within 3 % of A2, and with the reaction off the hot spot still reaches 255.7 C or falls short by at most 1.1 K; at 360 s the crossing is the reaction's runaway, on the cell's axis, 10.5 % below A2.
3. The whole-cell threshold is an energy balance to an ignition temperature, 218.5 C with the trigger at the neighbour's temperature (215.3 to 221.4 C over 95 % of the 200 draws); B2 lies within the larger of 10 % and 300 J of all 32 new lumped searches at the low and the high contact, though outside their narrower brackets.
4. The ratio of the two thresholds falls with the Fourier number, 2.90 at 0.11, 1.16 at 0.60 and 0.94 at 1.80, and the reduced models trace the same curve, 1.2 to 7.0 % below the runs.
5. The whole-cell threshold is a difference near its zero: the needed delivery falls by 393 to 456 J per kJ of the trigger's body energy, one archived bracket spans 3.3 to 4.8 kJ of it, and the 73-fold spread of f\*(C2) measures how near zero the smallest threshold falls.
6. Scorecard: P1, P2, P4, P6, P7, P8 and P9 held; P3 (at 120 s the resolved threshold lies 1.5 % below the conduction model's, not 5 %), P5 (the whole surface needs 1.68 times the facing half's energy, as A2 stated) and P10 (the slopes above 300 J per kJ, as B2 stated) failed. Through Stage 13: 84 predictions, 39 failed.

## Stage 14 (v1.10)

1. Path by path, from published inputs alone (predictions 4dcc174; bounds as corrected after the independent read, D162), the energy each path can deliver to the neighbour's facing half within 21.39 s is at most 27.9 kJ by radiation from the vent's flame, 195.5 kJ by gas beside the neighbour, 225.8 kJ (all the ejecta can release in an open rig) by a breach's jet facing it or by solids and melt, and 65.5 kJ by the neighbour's own discharge in parallel; the holder's conduction is not determinable, and every lower bound is 0.
2. Every need the tests read lies inside more than one path's bound. Radiation is bounded by geometry only once the flame is placed (held on the vent's axis, at most about 0.85 kJ), and no source places it.
3. So the delivered fraction is bounded only by the ejected energy itself; what would bound it is a measurement (the flame's position, the gas beside the line of contact, where breaches face), not a further source.
4. Scorecard: P3 to P6 held and P1 and P2 failed, all six as the design fixed them before the bounds; P5 rests on the wording of the rule for what is determinable.

## Stage 15 (v1.11)

1. The resolved neighbour's own runaway, C8: its heat-capacity-weighted mean temperature reaching 255.7 C within 900 s (predictions 3f5e3b6; 27 three-dimensional runs, after a reactive cross-section that reproduced the outcome of all 151 central archived continued runs).
2. With the 21.39 s pulse the resolved cell needs about 7.1 kJ in M50_PT_Exp4 and 6.9 kJ in M50_PP_Exp2 to run away (the midpoints of brackets 10 % wide), 1.49 and 1.72 times the lumped cell's threshold, and about 3.9 kJ in M50_SP_Exp3, whose lumped cell runs away with no delivery; only M50_ST_Exp3's weak trigger reverses this (10.3 against 12.0 kJ).
3. In M50_PT_Exp4's crossing run (7.42 kJ) the mean crosses at 181.9 s and the far face's jump begins at 234.1 C, 36.8 K above the 197.3 C from which the measured neighbour jumped; after a 5.0 kJ pulse, a hold of 10 or 12.5 W brings the runaway to 369.3 or 255.9 s, either side of the measured 271.5 s.
4. At 5.0 kJ none of four kinetic draws chosen by rank and no aged SEI makes the resolved cell run away, and the rate laws need a shift of more than 17.5 K (20 K suffices); the 240 s run at 6.2 kJ peaks at 241.4 C and falls, while the lumped cell runs away at 177.4 s.
5. So the whole-cell clock's agreement with the measured times belongs to the lumped cell, and the reactive cross-section, not the lumped cell, stands for the resolved cell's own runaway: three of the four new thresholds within 5 % of its value, the fourth 5 to 15 % above it.
6. Scorecard: P1 to P7 held; P8 (the 240 s run at 6.2 kJ runs away) failed, as the cross-section had stated. Through Stage 15: 98 predictions, 42 failed.

## Stage 17 (v1.14)

1. The heat the neighbour needs as a distribution over its uncertain inputs, not at one draw (predictions fa15be1; DECISIONS.md D196 to D210): over the kinetics (K), the roll's conductivities and specific heat (R) and the contact between the cans (C), the least energy delivered to the facing half in 21.39 s at which, within 900 s, the lumped twin reaches 255.7 C (E2), the reactive cross-section runs away (EX) and the three-dimensional cell runs away (E3), each by A2's search; M50_PT_Exp4 is the primary test and M50_ST_Exp3 the second.
2. Over the pool of 500 draws the 5 % quantile of E2 is 1,648.1 J in PT-Exp4 and 10,218.75 J in ST-Exp3, and of EX 5,291.7 and 7,312.5 J, 25.1 and 28.9 % below the nominal EX; 5 of PT-Exp4's 1,250 lumped searches end at zero.
3. Different inputs decide the two cheaper thresholds: after the strong trigger the contact owns E2 (first-order share 0.730) and the roll EX (0.683); after the weak one the roll owns E2 (0.982) and the kinetics and the roll share EX (0.454 and 0.535). E2 and EX rank the draws alike only in part (Spearman 0.706 and 0.627).
4. The cross-section carries the three-dimensional threshold: at 150 draws of the pool taken at random the median of |E3/EX - 1| is 0.0055, every one within 0.10, and 0.0065 at the 50 with the smallest EX (rank correlation 0.999); E3 lies 52.0 J about a straight line in EX against 671.2 J about its fit on E2 (rank correlation 0.737). Of 183 three-dimensional searches 5 failed at the 24 h run limit, counted and left out (D206).
5. The sampling of Kim, O'Connor, Pipiras and Sapsis (2025), with E2 choosing which draws get EX, saves no runs inside the pool: at N = 150 its optimal proposal estimates the 5 % quantile of EX with a root mean square error of 113.4 J against random choice's 99.2 J in PT-Exp4 and 241.3 against 191.4 J in ST-Exp3 (gains 0.875 and 0.793). Used as it is meant to be, Algorithm 2 choosing 150 of 50,000 new draws by E2, it puts the 1 %, 5 % and 50 % quantiles of EX at 4,991, 5,509 and 6,821 J against the pool's 95 % intervals of 4,764 to 5,097, 5,236 to 5,438 and 6,854 to 7,188 J: the first inside, the second above and the median below (P7 failed).
6. Computed from fitted relations, not measured, and by this study's construction, not the paper's: for the 5 % quantile of E3 at a fixed budget, three-dimensional runs at random draws have the least root mean square error at 50 and 100 core-hours (299.4 and 225.0 J), and three-dimensional runs at the draws the paper's method chooses among cross-section thresholds the least at 200 (140.3 against 155.1 J); with the lumped twin as the cheap source, alone or in a chain, the error is larger at 100 and 200 core-hours. In the first computation, before D209's repair, E3 at random draws had the least error at every budget.
7. While these lines were written, the port of R's `segmented` that fits the paper's mean function was found to score and draw its fits with the step terms that `segmented` sets to zero; it was repaired and the repair registered before Part B, Part C's fits and item 3 were computed again (D209), the first computation kept beside the second. It changed Part C's fit of E3 on EX from 4 breakpoints to a straight line (spread 178.4 to 52.0 J; P12's ratio 0.234 to 0.077, held either way), Part B item 1's gains from 0.865 and 0.617 to 0.875 and 0.793 (P6 failed either way), item 3 as above, and Part B item 2's median from 7,267 J, above the pool's interval, to 6,821 J, below it, its 1 % and 5 % quantiles from 5,031 and 5,504 J to 4,991 and 5,509 J (P7 failed either way).
8. Scorecard: P3, P5, P8, P9, P11 and P12 held; P1, P2, P4, P6, P7 and P10 failed, each as in the first computation. Through Stage 17, with step 16's eleven: 121 predictions, 50 failed.

## Stage 18 (v1.15)

1. The heat that reached the neighbour's facing half, D, read from the sixteen tests of Fransson et al. as a log-normal over tests at each of 100 joint draws of the model's inputs (predictions 1d20958; DECISIONS.md D211 to D233): a test that propagated puts D in the bracket of energy at which the reactive cross-section runs away at its measured time, and a test that did not puts D below its threshold. All 1,600 searches ended and none contradicts a test.
2. The median of D is 5,911.4 J, 7.70 % of the calorimetry's median ejected energy, and its spread over tests sigma = 0.239. The sixteen tests alone put the median between 4,886.9 and 6,785.3 J and the inputs alone between 3,995.3 and 7,704.4 J; combined, 3,592.0 to 7,893.4 J, and sigma 0.122 to 0.599. The gate on synthetic sets shows why the spread is loose: sixteen tests tell sigma only to a factor of about 1.6 either way.
3. Whose uncertainty propagation is: with D from that distribution and Stage 17's thresholds, the probability of propagation is 0.280 for a pair like M50_PT_Exp4 and 0.051 for one like M50_ST_Exp3, and D owns 0.707 and 0.740 of the variance of the margin ln D - ln EX; the roll owns the most of the rest after the strong trigger (0.203) and shares it with the kinetics after the weak one (0.139 and 0.118). Knowing D to within 1 kJ still leaves 0.606 and 0.673 of the outcome's variance.
4. The tests tell the model little that predicts: leave-one-out scores -0.874 in the mean log score against -0.750 for one probability for every test, as Stage 10 found; in sample, and said to be, the fit expects 6.29 propagations against the nine observed. But they weigh the joint draws unevenly: the effective number is 0.063 of the draws, and the weighted ignition temperature moves by 1.06 of its standard deviation (P4 failed).
5. The registered sensitivities on the data and the contact move the median by -3.3 to +6.6 %, and the three-dimensional ratio by +0.08 %; the heat delivered over 240 s instead of the pulse raises it by 12.0 % at the nominal draw. As a share of each test's ejected energy the spread is 2.32 times sigma, so D is nearer a constant in joules.
6. Two cheap sources that see the roll, a slab (E1) and the cross-section on its coarsest mesh (E1c), cost 0.018 to 0.023 of one threshold of EX and rank with it at 0.941 to 0.985, yet as the cheap output of Kim, O'Connor, Pipiras and Sapsis's sampling their gain at N = 150 for the 5 % quantile of EX is 0.312 to 0.835, below one in every case, E1c's the least.
7. In the costs, which are computed from fitted relations, not measured, and are this study's construction, not the paper's, no plan with a cheap model beats three-dimensional runs at random draws: at 100 core-hours their errors are 1.64 to 1.87 times, and at 200 core-hours 1.63 to 2.14 times, the 155.64 J of the runs at random draws, each estimating the 5 % quantile low, with a mean error of -119.8 to -169.6 J. Read post hoc: a cheap value knows E3 here only through EX, and each cheap threshold's relation on EX leaves 205.4 to 384.5 J unexplained.
8. Of the 26 predictions, counting the parts of P5 and P8 apart, 22 held and 4 failed: P1b (for sigma the inputs' interval is the wider, not the tests'), P4 (the tests weigh the joint draws unevenly), P8 (c) (the kinetics, not the roll, own the most of E1's variance after the weak trigger) and P9 (E1c's better plan has more error than predicted). An independent read by separate code compared 25,002 values with no disagreement.

## Stage 19 (branch stage19)

1. The model on tests it was not built on: Read, Jones and Marco's seven LG M50 cells at a 3 mm gap (CC BY), three tests without a sidewall rupture and three with one (predictions 77228b5, pushed before any run in the geometry; DECISIONS.md D234 to D250). Nothing on the neighbours' side is fitted; the trigger's body energy is fitted to its measured maximum, above calorimetry's 33,222.9 J in five of six tests, and the trigger held to that energy is run beside it.
2. Without a rupture the model's radiation and air conduction across 3 mm give the facing node 34.8, 60.7 and 66.9 C at the nominal draw against 49.7 to 60.9 C measured, a median miss of +3.9 K; where the FR4 sheets touch the cells is the largest unknown, 16.0 to 27.2 K. The band over the 100 joint draws and the brackets holds 12 of the eighteen measured maxima, 6 with the sheets kept off the cells: the model is too cold for test 1 unless the sheets conduct, and too warm for tests 2 and 3 at the central brackets.
3. With a rupture the passive paths reach 132 C no sooner than 14.3 s, against 2 to 5 s measured, and run no neighbour away: the rupture delivered at least the threshold at the gap, a median over the draws of 5,375.0 to 6,645.8 J with the fitted trigger and 8,531.25 to 8,593.75 J with the capped one, and the measured times imply 95.6 to 200.7 kW/m2 at the facing node, 920.2 to 1,110.1 J by the measured time, an upper bound if a thermocouple read the gas. The six thresholds of a test sum to 0.42 to 0.67 of the median ejected energy, below it with either trigger.
4. Stage 18's two-cell delivered heat fits neither case as it stands: a neighbour of an unruptured trigger stays at or below 60.9 C with probability 0.012, where all eighteen did, and a neighbour of a ruptured trigger runs away with probability 0.462 with the fitted trigger and 0.065 with the capped one, where all eighteen did.
5. Of the 13 predictions, 4 held and 9 failed. An independent read by separate code first disagreed with the analysis on 32 medians of the away node, which the analysis had taken over the draws that reached the node alone; corrected (D250), with no verdict changed, it compared 611 values with no disagreement.

## Stage 20 (branch stage20)

1. When and by what the neighbours of a ruptured cell failed: the study's three criteria set against the times of the seven-cell tests with a sidewall rupture (Read, Jones and Marco, CC BY; eighteen neighbours, whose readings peak 4 to 10 s after the nail). The 29 predictions were pushed before any run and before any history was read again (2cf4c564; DECISIONS.md D251 to D261). A thermocouple is read in two ways throughout, as the can or as the flame beside it.
2. Read as the can, the flux that the measured times imply brings the separator's melting level (C4) and, some seconds later, the skin's level (C1), but the whole cell (C8) at the facing node at a median of 32.2 s at the nominal draw, against peaks at 4 to 10 s. Over the 100 joint draws the soonest is 11.1 s. Released from C4 on, the neighbour's own stored electrical energy, a modelling choice, brings the whole cell there at a median of 8.1 s.
3. Failing as a whole cell by the measured peak asks 11.75 kJ of heat per neighbour, 70.5 kJ for six, 0.92 of the median ejected energy; the skin's level asks 14.7 kJ for six and the separator's 7.5 kJ. 
4. A balance of mass and energy in the ring, every input a published range, gives the six facing halves 0.25 of the breach's heat for a release of 4 s and 0.46 for one of 21.39 s, 6.5 kJ in 6 s: short of six whole cells by a factor of ten. The release's duration decides most of it; the share of the ejected mass that leaves through the breach is in no source.
5. Heating less area makes the skin's failure cheaper and the whole cell's no cheaper: a sixth of the circumference asks 0.34 to 0.72 of the facing half's heat for C1 and 0.99 to 1.31 of it for C8, at pulses of 21.39 to 1.131 s, medians over the draws.
6. By a rule fixed before the predictions, the peaks' times refute two of three readings of how the neighbours failed, as whole cells heated from outside and later than the readings peak, and leave the third, at the skin with the cell's own stored energy doing the rest, which this does not prove. Of the 29 predictions 20 held and 9 failed (P2b, P3, P7a, P7b, P7c, P8, P10a, P10b and P10c).

## What it means for the thesis

Under DSC-trained kinetics a neighbour heated through copper busbars at 33.2 kJ starts to react where the busbar enters, before a lumped model in all 200 draws of the kinetic posterior (by 15 to 59 s in 95 % of them at the 30 s release); the uncertain kinetics, not the roll's published properties, set when. Next: an aged SEI in a resolved, two-way coupled cell with the cap and tabs.

<p class="credit">Credit: The Battery Failure Databank is provided by the U.S. Department of Energy's National Renewable Energy Laboratory, operated by Alliance for Sustainable Energy, LLC (DOE/NREL/ALLIANCE); its notice accompanies the rows used, in inputs/databank/.</p>
