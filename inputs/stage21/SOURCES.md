# Stage 21: what the model needs of an NCA cell, the brief's statements at the records, and the searches

This file is written in steps. Everything down to the line "Written after the searches" was pushed before any search was run. The decisions are D262 to D265.

## The readers' rule (A0 item 5), Stage 20's, unchanged

Two kinds of source. A source that prints a measurement this stage could predict (a temperature history, a heat flux, a deposited mass or energy, or a time of failure at a neighbour's place beside a venting or rupturing cylindrical cell) is read for its set-up only: which cell, how arranged, how triggered, where the sensor sat, which figure or table prints what. The reader reports no outcome. If a snippet or an abstract shows one, the reader says that it does and where, without its value. The outcome is read only after a prediction for it has been registered and pushed (A0 item 3). A source that prints an input (when a rupture opens, its size and place, how long a jet or a fire lasts, the share of the ejected mass, how a thermocouple reads in a flame, the gas's temperature and properties) is read for its values, each with its page, conditions and cell. A source that prints both is read for its inputs, and its outcomes are withheld as above.

For this stage the inputs are those of `inputs_needed.csv`, and "could predict" covers every neighbour's temperature, time or outcome in any published test of cylindrical cells beside a failing cell, whether or not propagation occurred, and how many tests propagated. A figure of a set-up may be read as a page image by a reader told the same. No file is downloaded before the author's word.

## The inputs and their kinds (A0 item 3)

`inputs_needed.csv` lists the 28 inputs, what the model does with each, the M50's value, its kind and how the rule is read for it. In short: eleven are the cell's own or the set-up's, two the chemistry's, three are carried over as a stated limit, eleven may be bracketed, and one line holds what belongs to no cell.

## The searches (A0 item 4), written before any was run

The machine-readable list is `survey.json`.

(named) The documents the brief names, each at its own record

1. Koenig Deng arXiv 2512.15628 state of charge dependent decomposition kinetics NCA NM NMA cathode differential scanning calorimetry
2. Lao Su Wu Zhang "Thermal runaway induced casing rupture" cylindrical lithium ion battery module experimental set-up thermocouple location 10.1149/1945-7111/ab8807
3. Chen Applied Energy 420 (2026) 128144 cylindrical lithium-ion cells thermal runaway propagation spacing experimental set-up
4. Fransson 2024 Journal of Power Sources 617 234916 supplementary material Molicel P42A state of charge ambient holder
5. Fransson thesis "Insights into Lithium-ion Battery Failure Using High-Speed X-ray Imaging" Molicel P42A cells state of charge experimental set-up

(b) Decomposition kinetics of an NCA positive with printed parameters

6. chemical reaction neural network NCA cathode thermal decomposition kinetic parameters supplementary material
7. state of charge dependent cathode decomposition kinetics NCA NMA nickel-rich DSC heat release activation energy table
8. LiNi0.8Co0.15Al0.05O2 delithiated thermal decomposition kinetics activation energy pre-exponential factor reaction enthalpy DSC
9. NCA cathode electrolyte reaction kinetics Kissinger Ozawa differential scanning calorimetry lithium-ion thermal runaway parameters
10. thermal safety of lithium-ion batteries with various cathode materials numerical study NCA kinetic parameters table
11. numerical investigation thermal runaway lithium-ion batteries different battery materials heating conditions NCA Arrhenius parameters
12. 18650 NCA cell thermal runaway model Arrhenius parameters positive electrode reaction frequency factor heat release per gram
13. 21700 NCA cell thermal runaway model kinetic parameters accelerating rate calorimetry fitted cathode reaction
14. NCA silicon graphite cell thermal runaway reaction kinetics DSC component parameters identification model
15. Bayesian inference posterior uncertainty NCA cathode decomposition kinetics thermal runaway
16. layered nickel-rich oxide cathode NCA decomposition rate model thermal runaway thermodynamics heat of oxygen release Shurtz Hewson
17. delithiated NCA oxygen release kinetics layered spinel rock salt phase transition thermogravimetry activation energy multi-step
18. multi-step reaction model NCA cathode DSC reaction order autocatalytic conversion parameters table lithium-ion battery
19. NCA 正极 热分解 动力学 参数 DSC 活化能 指前因子 热失控 模型
20. GitHub data repository NCA cathode decomposition kinetic parameters thermal runaway neural network model weights

(a) The three cells: data sheets, teardowns, can walls, calorimetry and thermal properties

21. Lishen LR2170SF 21700 4.5Ah cell specification dimensions weight nominal voltage
22. 力神 LR2170SF 21700 4500mAh 规格书 尺寸 重量 标称电压
23. Lishen 21700 NCA graphite SiO cell teardown electrode mass thickness active material
24. 21700 4.8 Ah NCA silicon graphite cell 257 Wh/kg data sheet mass dimensions nominal voltage
25. Molicel INR21700-P42A product data sheet dimensions weight capacity nominal voltage
26. Molicel INR21700-P42A teardown cathode composition electrode loading can thickness
27. Battery Failure Databank 21700 cell types list NCA fractional thermal runaway calorimetry cell body ejecta energy
28. fractional thermal runaway calorimetry 21700 NCA cell heat through casing ejecta kJ Molicel OR Samsung OR Panasonic
29. total heat release 21700 NCA cell thermal runaway accelerating rate calorimetry kJ full charge

(c) What may be bracketed: published values for 21700 cells

30. 21700 cylindrical cell specific heat capacity measured J/(kg K) calorimetry comparison of cells
31. 21700 cylindrical cell radial and axial thermal conductivity measured jelly roll W/(m K)
32. 21700 cell teardown comparison can wall thickness jelly roll electrode composition several manufacturers
33. 21700 NCA cell cathode active material mass electrolyte mass anode mass share of cell weight teardown
34. emissivity of cylindrical lithium-ion cell surface shrink sleeve steel can measured infrared
35. duration of thermal runaway ejection 21700 NCA cell seconds high-speed imaging OR mass loss rate
36. low carbon nickel plated steel battery can thermal conductivity specific heat 21700 casing

(set-up) Other published tests of cylindrical cells of another type beside a failing cell

37. 21700 NCA module thermal runaway propagation experiment cell spacing thermocouples on adjacent cells
38. 18650 NCA cells thermal runaway propagation experiment spacing thermocouple adjacent cell surface temperature
39. Samsung INR21700-50E OR INR21700-48G thermal runaway propagation module experiment adjacent cell temperature
40. Panasonic NCR18650B OR NCR18650GA thermal runaway propagation array experiment gap between cells
41. sidewall rupture 21700 OR 18650 module propagation test adjacent cell temperatures internal short circuit device
42. open dataset thermal runaway propagation cylindrical cells temperature time series Zenodo OR Mendeley Data OR Dryad
43. NASA 18650 OR 21700 battery thermal runaway propagation test adjacent cell temperatures report spacing
44. 18650 NMC811 cells thermal runaway propagation experiment LG MJ1 OR HG2 adjacent cell temperature gap
45. two-cell OR three-cell OR seven-cell cylindrical thermal runaway propagation experiment air gap neighbour temperature history NCA

## The brief's statements at the records (A0 item 1)

Each number read again by `src/stage21_claims.py` from the committed records (`results/stage21_brief_claims.json`).

| Statement of Brief 49 | Where it stands | Verdict |
|---|---|---|
| `stage20` at 386b26e with `stage19` under it, neither merged; `main` at 62ba226, version 1.15.0; decisions from D262 | the remote, 2 January 2027, 05:28 UTC; `DECISIONS.md` ended at D261 | Confirmed |
| The peaks' times refute two readings (0 of 14; 12 of 14 show one event) and leave one standing on every line | `results/stage20_synthesis.json` | Confirmed |
| Stage 19's predictions were none of them blind to the paper's tables; Stage 20's blind ones were blind to the runs, not to the histories | README, Stage 19; `predictions_stage20.md`, its head | Confirmed |
| Lao et al.: cell, can, state of charge, wire, 27 in parallel and six in series, 2.5 mm, ABS and water pipe, seven thermocouples, Fig. 4 (b), (d), (f); the plots and Fig. 1 not seen; a count printed to the first reader | `inputs/stage20/survey.json`, key `Lao2020` | Confirmed; the count's value is not in the record, the single cells' ruptures are (D262 (2) (f)) |
| Chen et al.: eight 4.8 Ah NCA cells at 0 to 1.5 mm, nothing else recorded | D252 (5) | Confirmed; it has no entry in Stage 20's survey (D262 (2) (d)) |
| The P42A pairs: outcomes and times test by test, a cell this study's parameters do not cover | `results/stage10_survey.md` | Confirmed; and the record already holds all sixteen outcomes and the nine times (D262 (2) (a)) |
| "a prediction would need invented values" | D252 (5) | Confirmed |
| 21.1 by 70.1 mm; 0.25 mm; 1.3 and 25 W/(m K); 61.75 J/K; the 720 g reference cell; 138.5 C; 65,520 J; 33.2 kJ and 76.7 kJ | `manuscript/data/parameters.csv`; `results/stage14_inputs.csv` | Confirmed; the model takes more than this (D262 (2) (c)) |
| 255.68 C, the lower end of the source's band for its internal-short event | the same; `inputs/kinetics/SOURCE.md` | Confirmed; the source prints the mean and draws the band (D262 (2) (e)) |
| `v0_dsc_check.json` and `v1_arc_check.json` reproduce numbers of the kinetics' source | the files; README, Verification | Confirmed for the rate constants, the separator's peak and T_in; V1's T_on at the source's stated trigger misses its band by 56 K (D21), which D264 (4) takes into account |
| Stage 19's band held 12 of the eighteen maxima | README, Stage 19 | Confirmed |
| D253 to D255, D254 and D259 (1) hold the rules named | `DECISIONS.md` | Confirmed |
| Stage 18's delivered heat as a share of the ejected energy | 5,911.4 J of 76,741.25 J, 0.077 | Confirmed |
| Two three-dimensional searches stopped unfinished after five hours or more | D261 (2) | Corrected: stopped by hand, the longest run after 2 h 44 min; five hours or more is the estimate for one run |
| Stage 20's list has eight things | `stage20_state.md` | Confirmed |
| 189 predictions, 117 held, 72 failed | `results/stage20_registry_totals.json` | Confirmed |
| Koenig and Deng, arXiv:2512.15628 | not in the record | A lead, as the brief says; search 1 |

## What was already seen of the three sets (A0 item 2)

| Set | Seen | Not seen | So |
|---|---|---|---|
| Lao et al. 2020 | the set-up; which of the three drawn modules did not propagate, melted a hole, tore; the single cells' ruptures; by one reader the count of modules that propagated (value not kept) | any neighbour's temperature or time | counts and the first module's outcome not blind; neighbours' temperatures and times blind |
| Chen et al. 2026 | the cell's capacity and chemistry, the number of cells, the range of gaps | everything else | blind |
| Fransson et al. 2024, P42A | every outcome and time, two mean heating rates, the 150 C sentence | the maxima are not in the record, though the tables that print them were read | not blind |

---

Written after the searches, 2 January 2027.

## The survey as it was run

All 45 planned searches were run by three separate readers (K: the NCA kinetics; C: the three cells; S: the sets and their possible replacements), and the readers added 110 of their own, each with its reason; after the author's answer reader F added 19 and the writer, on kinetics and brackets alone, 14. `survey.json` holds the planned list unchanged, every search run with its candidates, every source read with its access and licence, and what was not found; `make_record.py` joins it from the readers' records. `second_reading.csv` is a second reader's reading of the values that describe the cells, made without the first reader's numbers. Left out on purpose: the title of Chen et al. 2026, which names a mechanism and is withheld until the predictions are pushed, and the names and addresses of institutes, which are replaced by a note (a few queries carry that note where the reader had written a name). `accidents.md` lists every outcome that showed itself, by place and kind.

Departures from the readers' rule, kept here so that nobody has to look for them: reader K opened one thesis's address by mistake and closed it, asked once more for a page whose server had limited it, and used authors' surnames in some added searches.

## After the author's answer

| Item | How it was had | State |
|---|---|---|
| An_Ele.csv, NCM811.csv, Separator.csv (the particles of the present kinetics) | attached by the author | in place, hashes as in `inputs/kinetics/SOURCE.md` |
| Koenig and Deng, arXiv 2512.15628 v2 | attached by the author | read whole |
| Its supplement, where the eleven functions' numbers stand by the article's word | the journal's page asks for payment | not read; not the same as "not in print" |
| Its source package at arXiv, v2 (SHA-256 9a090ce18bcc3018f4e19d4ff57979b5120a6640719f9e8429adf5ae46eb4b00) | attached by the author in the afternoon | read whole; none of the missing numbers is in it (D271 (2)) |
| Cui et al., Nature Energy 10 (2025) 490, the authors' manuscript, public repository record 2998692 (SHA-256 9ce6435e65e35d9afe4c9f308caabcdf1964b709cb7f8bf9880abba5d812251e) | attached by the author in the afternoon | read whole; the NCA's composition and the samples, not the gram |
| Chen et al. 2026 (CC BY) | attached by the author, 18 printed pages without a text layer | held for a separate reader, set-up and methods only |
| The other free files | this machine's network does not reach their hosts | read through the page reader, not kept |
| The seven packages; the two-cell study at v1.0.0 | installed and cloned on the cloud machine | in place |

## The ledger and its readers

`ledger.md` (and `ledger.csv`), written by `make_ledger.py`, holds one table for each cell and, at its end, what each set records against Stage 20's list. Readers F, L, M and N read after the author's answer; their set-ups are under `setups_read` in `survey.json`, and reader N's second reading stands at the end of `second_reading.csv`. Reader W, whose sources are the kinetics and the brackets alone, wrote this record, would have written the predictions, and has opened nothing of the three sets.

A further departure: reader F opened about twenty free files beyond the list (sellers' copies of the P42A's data sheet, NASA slides, papers on single cells), in the page reader, and kept none.

## For a later stage that would predict the first and the second set

`nca_models.csv` holds what each model of an NCA positive has in print and what it lacks; the gate reopens when every line of one model reads "in print", the starting amounts by inference if the check bears it out (D271 (6)). Until predictions for them are pushed, these stay out of the sight of whoever writes them (D273):

- the second set's article beyond its volume and number: its title, highlights, abstract, keywords and results, and any page or index that prints the title. The author's copy is kept sealed outside this repository (SHA-256 of the PDF abfcd5677a42ba20810469500e6b27dea2b9b1ca4b76d94d76bdd655eb72e4c2); its set-up is in `survey.json` under `setups_read`, so nobody has to open it for that;
- the first set's Table II, its results section and its Fig. 4;
- the raw records of readers S, M and N, which are not in this repository;
- this repository at 0fc866aa, whose `survey.json` and `second_reading.csv` quoted words of the second article that point at its question (D273 (1)).

Readers S, M and N, reader C for the first set, the reader of Stage 20 who met the first set's count, and the session that passes the author's files on could not write those predictions. The writer of this record met no outcome but did meet the words just named, so the second set's predictions should be written by another session (D273 (3)).
