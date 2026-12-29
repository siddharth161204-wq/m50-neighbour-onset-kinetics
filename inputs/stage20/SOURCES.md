# Stage 20: the brief's statements at the records, and the second survey

This file is written in steps. The search list below was written and pushed before any search was run. The brief's statements at the records and the survey's record follow it.

## The second survey: what is looked for, and the searches, written before any was run

What the survey of 16 November (`results/stage14_survey.md`) did not find. The machine-readable list is `survey.json`; a search added later is recorded there with its reason.

Two kinds of source. A source that prints a measurement this stage could predict (a temperature history, a heat flux, a deposited mass or energy, or a time of failure at a neighbour's place beside a venting or rupturing cylindrical cell) is read for its set-up only: which cell, how arranged, how triggered, where the sensor sat, which figure or table prints what. The reader reports no outcome. If a snippet or an abstract shows one, the reader says that it does and where, without its value. The outcome is read only after a prediction for it has been registered and pushed (A0 item 3). A source that prints an input (when a rupture opens, its size and place, how long a jet or a fire lasts, the share of the ejected mass, how a thermocouple reads in a flame, the gas's temperature and properties) is read for its values, each with its page, conditions and cell. A source that prints both is read for its inputs, and its outcomes are withheld as above. The papers of the 16 November survey and of Stage 19 whose outcomes this study has already read are not blind and are read in full.


The documents the brief names, each at its own record

1. Fransson "4D insights into lithium-ion battery sidewall rupture during thermal runaway" Cell Reports Physical Science 2026 103095
2. "Sidewall Rupture Characterization: Thicker Can" NASA technical reports server 20250008706
3. Fransson thesis "Insights into Lithium-ion Battery Failure Using High-Speed X-ray Imaging" UCL Discovery 10200818
4. Sun Read Chen Dai Marco Shearing 2025 Journal of Energy Chemistry 109 576 thermal runaway propagation cylindrical cluster doi 10.1016/j.jechem.2025.05.037
5. Read Mathew Charmer Dowson Marco 2024 Journal of Energy Storage 95 112491 barrier materials thermal runaway propagation module doi 10.1016/j.est.2024.112491

(a) A heat flux, a deposited mass or energy, or a temperature history measured at a neighbour's place beside a venting or rupturing cylindrical cell

6. heat flux gauge adjacent cylindrical cell sidewall rupture thermal runaway measured kW/m2
7. dummy cell calorimeter neighbour position 21700 thermal runaway energy received adjacent cell
8. energy transferred to adjacent cells thermal runaway 18650 21700 module instrumented slug calorimeter
9. impinging jet fire sidewall rupture lithium-ion cell target plate heat flux measurement
10. sidewall breach torch adjacent cell temperature history 21700 module propagation test
11. ejecta mass deposited on neighbouring cells thermal runaway cylindrical module measured
12. two-cell thermal runaway propagation 21700 thermocouple adjacent cell temperature history gap spacing
13. thermal runaway vent gas jet convective heat transfer coefficient adjacent cylindrical cells experiment
14. seven cell cluster 21700 thermal runaway propagation neighbour temperature 3 mm spacing nail sidewall rupture
15. inverse heat conduction heat flux neighbouring cell thermal runaway propagation cylindrical

(b) For a sidewall rupture: when after the trigger it opens, its size and place, how long its jet lasts, what share of the ejected mass it carries

16. sidewall rupture time after nail penetration high-speed X-ray radiography cylindrical cell milliseconds
17. sidewall rupture opening area size location 21700 can thickness computed tomography
18. side wall breach duration jet high-speed video lithium-ion cell seconds
19. fraction of ejected mass through sidewall breach fractional thermal runaway calorimetry 18650 21700
20. sidewall breach energy fraction calorimeter side rupture ejected heat positive negative end
21. bottom vent versus sidewall rupture 21700 mass ejection rate thermal runaway
22. side wall rupture characterization NASA Darcy 21700 can wall thickness slides
23. can wall temperature pressure at rupture 21700 steel casing hoop stress thermal runaway
24. duration of ejection thermal runaway 21700 radiography mass loss rate load cell

(c) How long a ruptured cell burns inside a module

25. module 21700 thermal runaway flame duration per cell video combustion time
26. burning duration cylindrical cell sidewall rupture jet fire seconds
27. heat release rate 21700 NMC811 cell cone calorimeter peak duration single cell
28. oxygen availability combustion of vent gas inside battery module enclosed gaps between cells
29. high-speed video thermal runaway nail penetration 21700 flame duration sparks jet stages

(d) What an exposed thermocouple tip taped to a can reads in a flame

30. exposed junction thermocouple Kapton tape cell surface thermal runaway measurement error flame
31. thermocouple reads flame gas temperature not cell surface thermal runaway propagation test
32. surface temperature measurement error thermocouple attached battery fire jet radiation correction
33. Kapton tape thermocouple detachment high temperature thermal runaway cylindrical cell
34. type K exposed tip thermocouple response time 0.2 mm bead flame
35. infrared thermography versus thermocouple cell surface temperature thermal runaway comparison

The gas between the cells, for the balance of Part C: its temperature, properties, and the flow through a cell array

36. thermal runaway vent gas flow between cells module CFD velocity temperature gaps 21700
37. gas temperature measured inside battery module during thermal runaway thermocouple between cells
38. ejected particles temperature lithium-ion thermal runaway pyrometry measured
39. specific heat of lithium-ion vent gas mixture and ejected particles thermal runaway
40. NMC811 21700 vent gas amount mol per Ah composition nail penetration full charge

## The brief's statements at the records (A0 item 1)

Each number read again by `src/stage20_claims.py` from the committed records (`results/stage20_brief_claims.json`), and each statement about the paper at `inputs/read2024/SOURCES.md`, which quotes it.

| Statement of Brief 46 | Where it stands | Verdict |
|---|---|---|
| `stage19` at db12958, not merged; `main` at 62ba226, version 1.15.0 | the remote, 29 December 2026, 04:42 UTC | Confirmed |
| The passive paths bring a facing node to 132 C no sooner than 14.3 s; 2 to 5 s measured | Part B item 1, 14.29 s; Table 4 | Confirmed |
| Medians of 5,375.0 to 6,645.8 J (fitted) and 8,531.25 to 8,593.75 J (capped); six of them 0.42 to 0.67 of the median ejected energy | the 21.39 s pulse's searches over 100 draws | Confirmed, for that pulse; the 5 s pulse's are 4,986.1 to 6,187.5 J and 8,343.75 to 8,437.5 J |
| 95.6 to 200.7 kW/m2 at the facing node, 920.2 to 1,110.1 J by the measured time | the flux searches | Confirmed |
| Stage 18's delivered heat fits neither case | README, Stage 19, Part C item 1 | Confirmed |
| The eighteen readings peak at 4 to 9 s (median 6 s), the triggers' at 7, 9 and 3 s | `fig4_digest.json` | Confirmed as the digest holds them; four of the eighteen peaks are not the paper's own maxima (D251 (2) (c)) |
| Onset could not be told apart between the cells in the videos | Section 3.2, quoted | Confirmed |
| Upper ends of the thresholds' brackets ran away at 181.9 s (M50_PT_Exp4) and 61.5 s (M50_ST_Exp3) | Stage 15, B1 | The numbers are right; they belong to a bracket 10 % wide (D251 (2) (a)) |
| Every threshold of the whole cell so far is for heat spread evenly over the facing half | Stages 15 to 19 | Confirmed for C8; C1 has other regions (D251 (2) (e)) |
| Published inputs bound the delivered heat in the two-cell rig by nothing but the ejected energy | README, Stage 14 | Confirmed; the radiation and gas paths have rate bounds below it in short windows |
| Neighbours that reached 132 C first sit side by side | Table 4 and Fig. 2(A) | Confirmed: cells 5, 6, 7; 2, 3, 4, 5; 3, 4, 5, 6 |
| No stage has asked for the time of any criterion under a flux held beyond 5 s | Stages 9 to 16 | Corrected (D251 (2) (d)) |
| No flux on the facing half brings the away node to 132 C in time for seven of the eighteen | the flux searches | Made precise: in 94 of 100 draws (D251 (2) (b)) |
| C4 at 138.5 C, C1 at 255.7 C, C8 at 255.68 C; the stored energy released from the melting | D67 (2), D68, D171, D237 | Confirmed; C1 and C8 share one level, 255.68 C |
| The shortest published runaway is 1.131 s, on another cell | `results/stage14_inputs.csv`, t_vent_min | Confirmed |
| Fig. 2(B) draws the leads on the cells' outer sides | the paper's drawing | Confirmed, as a drawing |

## The survey's record

All forty planned searches were run on 29 December 2026 after the list was pushed (e0f1409, 04:45:32 UTC), and fifteen were added; `survey.json` holds each with what it returned, the 67 sources read, what each gives, which outcomes were withheld and where a reader saw one by accident, and what no source gives. `inputs.csv` holds the 29 values the stage uses or cites, each with its first reading, its second reading by a separate agent, the place and the source's words. The ranges that enter the balance are in `src/stage20_balance.py` (`RANGES`), each with its source. D252 says what was found.

The documents the brief names. Fransson and co-authors, Cell Reports Physical Science 7 (2026) 103095 (CC BY; read as page images at OSTI). The slides, NTRS 20250008706 (public use permitted). The thesis, UCL Discovery 10200818 (its own content CC BY-NC 4.0; its lists of figures and tables, and the pages on the set-up; its result tables 9.1 to 9.4 and figures 9.6 and 9.7 were not opened). Sun and co-authors (accepted manuscript, CC BY-NC-ND 4.0) and Read, Mathew and co-authors (CC BY 4.0), read again.

Credit. Every source is cited by its authors in `survey.json` under the licence recorded there; no file of a source is in this repository. The textbook relations are Lienhard and Lienhard, A Heat Transfer Textbook, 6th edition (2024): eqns (7.41), (7.42), (7.63), (7.65), (7.72) and (7.73).
