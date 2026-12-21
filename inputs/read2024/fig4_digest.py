#!/usr/bin/env python3
"""Stage 19, Part A0 items 3 and 5 (DECISIONS.md D234 (3), D235 (1)): what the digitised Fig. 4 of Read, Jones and
Marco (2024) gives, set beside the paper's Tables 2 to 4 (`read2024_tests.csv`), by fixed rules.

  - The ambient of each test: the median of every reading (A and B, every cell) before the penetration (t <= -1 s),
    with the uncertainty the larger of half their range and the figure's resolution (one pixel, about 2.66 K).
  - The trigger's maximum in each reading against Table 2.
  - Tests 1 to 3: each neighbour's largest reading inside the plotted window (to 176 s) against Table 3; a maximum
    of Table 3 above every reading inside the window lies after it.
  - Tests 4 to 6: each neighbour's first reading at or above 132 C and its largest reading in the first 30 s, with
    their times, against Table 4's time and Table 3's maximum.
The digitisation's uncertainty is Stage 10's rule (D102 (2)): the larger of the two readings' difference and the
figure's resolution. Writes inputs/read2024/fig4_digest.json. Usage: python3 -I inputs/read2024/fig4_digest.py"""
import csv
import json
import os
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load():
    R = defaultdict(dict)
    for r in csv.DictReader(open(os.path.join(HERE, "fig4_histories.csv"))):
        a, b = r["reading_A_C"], r["reading_B_C"]
        R[(int(r["test"]), int(r["cell"]))][int(r["t_s"])] = (float(a) if a else None, float(b) if b else None)
    return R


def tables():
    T2, T3, T4 = {}, defaultdict(dict), defaultdict(dict)
    for r in csv.DictReader(open(os.path.join(HERE, "read2024_tests.csv"))):
        test, cell = int(r["test"]), int(r["cell"])
        if cell == 1:
            T2[test] = float(r["max_C"])
        else:
            T3[test][cell] = float(r["max_C"])
            if r["time_s"]:
                T4[test][cell] = int(r["time_s"])
    return T2, T3, T4


def main():
    R = load()
    ext = json.load(open(os.path.join(HERE, "fig4_extraction.json")))
    res_K = max(ext["resolution_K"].values())
    res_s = max(ext["resolution_s"].values())
    T2, T3, T4 = tables()
    out = {"resolution_K": res_K, "resolution_s": res_s, "ambient": {}, "trigger": {}, "neighbours_1_3": {},
           "neighbours_4_6": {}}
    for test in range(1, 7):
        vals, cells = [], []
        for cell in range(1, 8):
            for t, (a, b) in R[(test, cell)].items():
                if t <= -1:
                    for v in (a, b):
                        if v is not None:
                            vals.append(v)
                            cells.append(cell)
        vals = np.array(vals)
        med = float(np.median(vals))
        u = max(0.5 * float(vals.max() - vals.min()), res_K)
        out["ambient"][test] = {"median_C": med, "min_C": float(vals.min()), "max_C": float(vals.max()),
                                "n": int(len(vals)), "cells": sorted(set(cells)), "u_K": u,
                                "bracket_C": [med - u, med + u]}
        tr = {}
        for k, name in ((0, "A"), (1, "B")):
            v = [(x[k], t) for t, x in R[(test, 1)].items() if x[k] is not None]
            m = max(v)
            tr[name] = {"max_C": m[0], "t_s": m[1]}
        tr["table2_C"] = T2[test]
        out["trigger"][test] = tr
    for test in (1, 2, 3):
        d = {}
        for cell in range(2, 8):
            row = {"table3_C": T3[test][cell]}
            for k, name in ((0, "A"), (1, "B")):
                v = [(x[k], t) for t, x in R[(test, cell)].items() if x[k] is not None and t >= 0]
                if v:
                    m = max(v)
                    row[name] = {"max_in_window_C": m[0], "t_s": m[1], "n": len(v)}
            vmax = [row[n]["max_in_window_C"] for n in ("A", "B") if n in row]
            row["table_max_after_window"] = bool(vmax and T3[test][cell] > max(vmax) + res_K)
            d[cell] = row
        out["neighbours_1_3"][test] = d
    peaks = []
    for test in (4, 5, 6):
        d = {}
        for cell in range(2, 8):
            row = {"table3_C": T3[test][cell], "table4_s": T4[test][cell]}
            for k, name in ((0, "A"), (1, "B")):
                hist = sorted((t, x[k]) for t, x in R[(test, cell)].items() if x[k] is not None and 0 <= t <= 30)
                if not hist:
                    continue
                first = next((t for t, v in hist if v >= 132.0), None)
                m = max(hist, key=lambda p: p[1])
                row[name] = {"first_at_or_above_132_s": first, "peak_C": m[1], "peak_t_s": m[0], "n": len(hist)}
                if name == "A":
                    peaks.append(m[0])
            d[cell] = row
        out["neighbours_4_6"][test] = d
    out["neighbours_4_6_peak_time_s"] = {"median": float(np.median(peaks)), "min": int(min(peaks)),
                                         "max": int(max(peaks)), "n": len(peaks)}
    with open(os.path.join(HERE, "fig4_digest.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(json.dumps({"ambient": out["ambient"], "peak_time": out["neighbours_4_6_peak_time_s"]}, indent=1))


if __name__ == "__main__":
    main()
