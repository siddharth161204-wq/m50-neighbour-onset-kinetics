"""Stage 19's independent read (DECISIONS D240): the registered numbers made again from the run records by code that
shares nothing with the analysis but the records it reads and the paper's tables.

Separate code: this file imports numpy, scipy and the standard library only, and no module of this repository. It
reads the run records (results/stage19_runs/<part>/w*.jsonl, parts A, B1, F, Tfit, Tcap), the paper's tables
(inputs/read2024/read2024_tests.csv) and Stage 18's delivered heat and thresholds (results/stage18_partB.json,
results/stage18_partA.json). Every rule is restated below from D237 and written afresh:

  1. Part A, P1 (D237 (1), (7)): for tests 1 to 3 at each angle, the passive maximum at the nominal draw and the
     central configuration; the least and largest passive maxima over the joint draws recorded at the central
     configuration (the nominal value where none is); each corner's move from the central configuration at the
     nominal draw; the band [least over the draws + least move, largest + largest move], and the same with the
     corners restricted to FR4 "none"; how many of the eighteen measured maxima lie inside the band at some angle,
     over the tests and in test 1 alone.
  2. P2: the median over the eighteen neighbours of the nominal central passive maximum of its test at the angle less
     its measured maximum.
  3. P3: one at a time from the central configuration at the nominal draw, the largest absolute move over the three
     angles of the ambient (levels 0 and 2), the convection (4.803), the emissivity (0.95) and FR4 ("ends"); and the
     spread over the angles at the central configuration.
  4. D237 (6): the upper bound U of every pair of a passive and a 1,000 J run at the same test, draw, configuration and
     trigger, for each neighbour (its measured maximum) and angle: the largest E with
     max_k [p_k + E (r_k - p_k) / 1,000 J] <= the measured maximum, over the histories' samples (bisection on E,
     checked against the closed form); zero where max p already exceeds it.
  5. Part B (D237 (3)): each threshold (zero -> 0, above -> infinite, bracket -> E_J), its bracket replayed from its
     runs, the median over the joint draws recorded per test, trigger and pulse, the nominal draw's value, and P8's
     share, six times the 21.39 s pulse's median (the nominal where no joint draw is recorded) over 76,741.25 J.
  6. D237 (5): each test 4 to 6 neighbour's flux interval (q(t_m), q(t_m - 1)], its geometric midpoint and the heats
     it delivers by t_m, by 5 s and by 21.3865 s on A_half = pi R L; medians over the joint draws and the nominal.
  7. Part C (D237 (9)): P9's probabilities over the joint draws with thresholds in all three of tests 4 to 6 (21.39 s
     pulse), with the 2.5 and 97.5 percentiles over Stage 18's replicates whose draw has them; the nominal draw with
     Stage 18's central mu and sigma where no joint draw is recorded; and P10's probability that the delivered heat
     lies at or below U at 60.9 C.

Then the verdicts of P1, P2, P3, P6, P7, P8, P9 and P10 by the pass rules of predictions_stage19.md, from these numbers
alone, and the comparison with the analysis's files where they exist (results/stage19_partA.json, stage19_partB.json,
stage19_partC.json, stage19_scorecard.json). Two numbers agree when they differ by at most 1e-9 of the larger, or 1e-6
for U and what is derived from it (D240).

How a number is found in the analysis's files. The files' layout is not fixed in advance, so each number of this read
is looked up by its identifiers (test, cell, angle, trigger, pulse) and its words in the paths of the files' leaves;
a number is compared only where such a leaf is found. Where the first set of leaves that match holds one leaf, a
difference is a disagreement; where it holds several, a match with any is an agreement and none is reported as
"ambiguous", never as a disagreement. An explicit path (PATHS below, or --paths FILE, a JSON object of name to
"file:key/key/...") overrides the search for that name. Every comparison names the path it read.

Usage: python3 src/stage19_recheck.py [--res DIR] [--paths FILE] [--out FILE]
"""
import argparse
import csv
import glob
import json
import math
import os
import re

import numpy as np
from scipy.special import ndtr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
TABLES = os.path.join(ROOT, "inputs", "read2024", "read2024_tests.csv")

# ------------------------------------------------------------------------------------------------ restated constants
PARTS = ("A", "B1", "F", "Tfit", "Tcap")
ANGLES = ("facing", "right", "away")
AMBS = (0, 1, 2)
HS = (4.803, 10.0)                                   # D235 (2)
EPSS = (0.8, 0.95)                                   # D235 (3)
FR4S = ("none", "ends")                              # D235 (4)
CORNERS = tuple((a, h, e, f) for a in AMBS for h in HS for e in EPSS for f in FR4S)
CENTRAL = (1, 10.0, 0.8, "none")                     # D235 (7)
ONE_AT_A_TIME = (("ambient", ((0, 10.0, 0.8, "none"), (2, 10.0, 0.8, "none"))),
                 ("convection", ((1, 4.803, 0.8, "none"),)),
                 ("emissivity", ((1, 10.0, 0.95, "none"),)),
                 ("fr4", ((1, 10.0, 0.8, "ends"),)))
E_REF_J = 1000.0                                     # D237 (6)
TAU21_S = 21.38651984299561                          # D237 (2) prints 21.3865 s; the runs use the archive's value (D249)
TAU5_S = 5.0
R_M = 0.01055                                        # D235 (0)
L_M = 0.0701
A_HALF_M2 = math.pi * R_M * L_M                      # D237 (5)
EJECTED_J = 76741.25                                 # the calorimetry's median ejected energy (D122 (2))
COMPARATOR_STATED_J = 6229.166666666666              # as stated in the brief; recomputed below
SEARCH_WIDTH = 0.01                                  # A2: halved to 1 % of its midpoint
REL_TOL = 1e-9                                       # D240
BIS_TOL = 1e-6                                       # D240, a quantity found by bisection
INF = float("inf")
NAN = float("nan")

# An explicit path in the analysis's files for a name of this read, "file:key/key/..." (file one of partA, partB,
# partC, scorecard; a list index written as #i). Empty: every number is found by the search described above.
PATHS = {}

CHOICES = [
    "Records: a line that does not parse (one still being written) is skipped and counted; where an id is recorded "
    "more than once the first record with status ok is kept and the repeats counted; a record with status failed, or "
    "a threshold search whose own status is failed, is left out of every number and counted.",
    "P1: the band uses the fitted trigger's runs only (the capped trigger's passive runs are reported beside it in "
    "D237 (7), not in the band); the least and largest over the draws are over the joint draws recorded at the "
    "central configuration, the nominal draw not among them, and the nominal value alone where no joint draw is "
    "recorded; the corners' moves are over the corners recorded at the nominal draw, the central one (move 0) among "
    "them; a measured maximum is inside when lo <= M <= hi at at least one angle (the union of D237 (7)).",
    "P1 (b) 'between 8 and 12' and every 'lies in' or 'between' are read inclusive; 'below' is strict; 'at most' and "
    "'at least' inclusive.",
    "P3: 'the next' is the largest of the other brackets' moves including the angle's spread (D239 lists the angle "
    "among the one-at-a-time moves); the verdict without the angle is reported beside it. The ambient's move is the "
    "largest absolute move over both levels and the three angles.",
    "U: computed on the 0.5 s histories of out['history'] (rounded to 1e-4 K by the run code), not on the full "
    "surface history, and 'already above' is max of the passive history > M; where the two histories differ in "
    "length the bound is taken over their common samples. Bisection on E from [0, 1,000 J], the upper end doubled "
    "until the bound is exceeded, to a relative width of 1e-14; the reported U is the bracket's lower end (a value "
    "that keeps the node at or below M). A bound that no energy exceeds is infinite.",
    "U for P10: the measured maximum 60.9 C is applied to the runs of each of tests 1 to 3 at the central "
    "configuration, and U at 60.9 C at a draw is the largest over the three tests and the three angles; a draw "
    "enters only with all three tests recorded. The bound for test 3's own 60.9 C neighbour alone is reported beside it.",
    "U_max of P10: the largest U over every pair recorded (fitted trigger), every neighbour of its test, every angle, "
    "configuration and draw.",
    "Thresholds: 'zero' -> 0 J, 'above' -> infinity, 'bracket' -> E_J; medians over the joint draws (the nominal draw "
    "excluded) by numpy's median (the mean of the two middle values for an even count; an infinite middle value gives "
    "an infinite median). Where a test has no joint draw recorded the nominal value stands in for the median in P6 "
    "and P8, and the basis is stated.",
    "P6 third part: |median(5 s) - median(21.39 s)| <= 0.15 median(21.39 s), applied for each trigger that has "
    "records; two equal medians (both zero) hold, an infinite one fails.",
    "Flux: a target's q is the record's q_W_m2 ('bracket': the geometric midpoint of its bisection's bracket; "
    "'below': the floor, 1 kW/m2); 'above' is infinite. The interval is (q(t_m), q(t_m - 1)], its midpoint "
    "sqrt(q(t_m) q(t_m - 1)) (infinite if either end is), and the delivered heats are the midpoint times A_half "
    "times t_m, 5 s and 21.3865 s; the heats' ranges of P7 are read on the facing node.",
    "P7: the right-angle node's ratio is the ratio of the medians over the draws of the two nodes' midpoints (the "
    "median of the per-draw ratios is reported beside it); the away node has 'no flux' when the median over the draws "
    "of q(t_m) is infinite (every draw 'above' when there is one draw); the heats' part counts a neighbour when all "
    "three of its heats lie in their ranges (each heat's own count is reported beside it).",
    "P9 and P10: D log-normal with ln D ~ N(mu, sigma); p = P(D >= threshold) = 1 - Phi((ln E - mu)/sigma), 1 at a "
    "zero threshold and 0 at an infinite one; at joint draw i Stage 18's draws[i].fit mu and sigma; the central "
    "value is the mean over the draws; a replicate takes its own mu and sigma with the thresholds of its draw index, "
    "and the interval is numpy's percentile (linear) at 2.5 and 97.5 over the replicates whose draw has the values. "
    "Six neighbours with the same delivery run away with probability p_t (the mean over the tests is reported); "
    "eighteen with the same delivery with min_t p_t. P9's pass rule is read on the central values; P10's on the "
    "central probability and on U_max.",
]


# ------------------------------------------------------------------------------------------------ small helpers
def cfg_key(c):
    return (int(c["amb"]), round(float(c["h"]), 6), round(float(c["eps"]), 6), str(c["fr4"]))


def cfg_name(c):
    return "amb%d|h%g|eps%g|%s" % c


def draw_key(d):
    i = d.get("i") if isinstance(d, dict) else d
    return "nominal" if i == "nominal" else int(i)


def median(xs):
    """numpy's median over the values that are numbers (an infinite middle value gives an infinite median)."""
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not xs:
        return None
    return float(np.median(np.asarray(xs, float)))


def agree(a, b, tol):
    """D240: two numbers agree when they differ by at most tol of the larger."""
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    a, b = float(a), float(b)
    if math.isnan(a) or math.isnan(b):
        return False
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= tol * max(abs(a), abs(b))


def clean(x):
    """For strict JSON: infinity as the string "inf", NaN as null, numpy scalars as Python numbers."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.floating,)):
        x = float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, float):
        if math.isnan(x):
            return None
        if math.isinf(x):
            return "inf" if x > 0 else "-inf"
    return x


# ------------------------------------------------------------------------------------------------ the inputs
def read_records(runs_dir):
    """Every record of the five parts, keyed (part, kind, test, draw, cfg, trigger, pulse); the counts per part."""
    ok, failed, counts = {}, {}, {}
    for part in PARTS:
        c = {"files": 0, "lines": 0, "unreadable_lines": 0, "repeated_ids": 0, "records": 0, "ok": 0, "failed": 0,
             "by_kind": {}, "joint_draws_ok": 0, "nominal_ok": 0}
        best = {}
        for path in sorted(glob.glob(os.path.join(runs_dir, part, "w*.jsonl"))):
            c["files"] += 1
            with open(path) as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    c["lines"] += 1
                    try:
                        r = json.loads(line)
                    except ValueError:
                        c["unreadable_lines"] += 1
                        continue
                    rid = r.get("id")
                    if rid in best:
                        c["repeated_ids"] += 1
                        if best[rid].get("status") == "ok":
                            continue
                    best[rid] = r
        draws = set()
        for r in best.values():
            c["records"] += 1
            good = r.get("status") == "ok"
            c["ok" if good else "failed"] += 1
            kk = c["by_kind"].setdefault(str(r.get("kind")), {"ok": 0, "failed": 0})
            kk["ok" if good else "failed"] += 1
            key = (part, r["kind"], int(r["test"]), draw_key(r["draw"]), cfg_key(r["cfg"]), r.get("trigger"),
                   r.get("pulse"))
            if good:
                ok[key] = r["out"]
                draws.add(key[3])
            else:
                failed[key] = r
        c["nominal_ok"] = int("nominal" in draws)
        c["joint_draws_ok"] = len([d for d in draws if d != "nominal"])
        counts[part] = c
    other = {}
    for path in sorted(glob.glob(os.path.join(runs_dir, "*"))):
        name = os.path.basename(path)
        if os.path.isdir(path) and name not in PARTS:
            other[name] = sum(1 for f in glob.glob(os.path.join(path, "*.jsonl")) for line in open(f) if line.strip())
    counts["not_read_other_directories_lines"] = other
    return ok, failed, counts


def read_measured(path=TABLES):
    m = {t: [] for t in range(1, 7)}
    with open(path) as fh:
        for row in csv.DictReader(fh):
            if row["role"] != "neighbour":
                continue
            m[int(row["test"])].append({"cell": int(row["cell"]), "max_C": float(row["max_C"]),
                                        "time_s": int(float(row["time_s"])) if row["time_s"] else None})
    return m


def read_stage18(res):
    b = json.load(open(os.path.join(res, "stage18_partB.json")))
    draws = {}
    for d in b["draws"]:
        f = d.get("fit") or {}
        if f.get("mu") is not None and f.get("sigma") is not None:
            draws[int(d["i"])] = (float(f["mu"]), float(f["sigma"]))
    rep = b["replicates"]
    reps = (np.asarray(rep["draw"], int), np.asarray(rep["mu"], float), np.asarray(rep["sigma"], float))
    central = (float(b["item1"]["mu_star"]), float(b["item1"]["sigma_star"]))
    a = json.load(open(os.path.join(res, "stage18_partA.json")))
    meds = [float(v["threshold"]["median_J"]) for v in a["item1"]["tests"].values()]
    return {"draws": draws, "replicates": reps, "central": central, "test_medians_J": meds}


def by_runs(index, part, kind, trigger):
    out = {}
    for (p, k, t, d, c, tr, pu), o in index.items():
        if p == part and k == kind and tr == trigger:
            out.setdefault(t, {}).setdefault(d, {})[c] = o
    return out


def node_max(o, a):
    return float(o["nodes"][a]["max_C"])


# ------------------------------------------------------------------------------------------------ 1 to 3: Part A
def part_a(index, meas):
    P = by_runs(index, "A", "passive", "fit")
    PC = by_runs(index, "A", "passive", "cap")
    res = {"tests": {}}
    tot = {"all": 0, "fr4_none": 0}
    tests_with_band = []
    for t in (1, 2, 3):
        Pt = P.get(t, {})
        nom = Pt.get("nominal", {})
        cen = nom.get(CENTRAL)
        joint = sorted(d for d in Pt if d != "nominal" and CENTRAL in Pt[d])
        corners = [c for c in CORNERS if c in nom]
        rising = sum(1 for d in Pt.values() for o in d.values() for a in ANGLES if o["nodes"][a].get("still_rising"))
        T = {"joint_draws_at_central": len(joint), "corners_at_nominal": len(corners),
             "corners_missing": [cfg_name(c) for c in CORNERS if c not in nom],
             "still_rising_flags": rising, "angles": {}, "measured_C": [x["max_C"] for x in meas[t]],
             "capped_passive_at_nominal": {cfg_name(c): {a: node_max(o, a) for a in ANGLES}
                                           for c, o in sorted(PC.get(t, {}).get("nominal", {}).items())}}
        if cen is None:
            T["note"] = "no passive run at the nominal draw and the central configuration"
            res["tests"][str(t)] = T
            continue
        for a in ANGLES:
            c0 = node_max(cen, a)
            if joint:
                vals, basis = [node_max(Pt[d][CENTRAL], a) for d in joint], "joint draws"
            else:
                vals, basis = [c0], "nominal (no joint draw recorded)"
            moves = {c: node_max(nom[c], a) - c0 for c in corners}
            mv_all = list(moves.values())
            mv_none = [v for c, v in moves.items() if c[3] == "none"]
            band = [min(vals) + min(mv_all), max(vals) + max(mv_all)]
            band_none = [min(vals) + min(mv_none), max(vals) + max(mv_none)]
            T["angles"][a] = {"passive_max_nominal_central_C": c0, "draws_basis": basis, "draws_min_C": min(vals),
                              "draws_max_C": max(vals), "move_min_K": min(mv_all), "move_max_K": max(mv_all),
                              "move_min_fr4_none_K": min(mv_none), "move_max_fr4_none_K": max(mv_none),
                              "band_C": band, "band_fr4_none_C": band_none,
                              "moves_K": {cfg_name(c): v for c, v in moves.items()}}
        inside, inside_none = [], []
        for x in meas[t]:
            M = x["max_C"]
            if any(T["angles"][a]["band_C"][0] <= M <= T["angles"][a]["band_C"][1] for a in ANGLES):
                inside.append(x["cell"])
            if any(T["angles"][a]["band_fr4_none_C"][0] <= M <= T["angles"][a]["band_fr4_none_C"][1] for a in ANGLES):
                inside_none.append(x["cell"])
        T["inside_cells"], T["inside_cells_fr4_none"] = inside, inside_none
        T["count_inside"], T["count_inside_fr4_none"] = len(inside), len(inside_none)
        tot["all"] += len(inside)
        tot["fr4_none"] += len(inside_none)
        tests_with_band.append(t)
        res["tests"][str(t)] = T
    res["tests_with_band"] = tests_with_band
    res["count_inside"] = tot["all"] if tests_with_band else None
    res["count_inside_fr4_none"] = tot["fr4_none"] if tests_with_band else None
    t1 = res["tests"].get("1", {})
    res["count_inside_test1"] = t1.get("count_inside")
    res["count_inside_fr4_none_test1"] = t1.get("count_inside_fr4_none")
    res["complete"] = all(res["tests"].get(str(t), {}).get("joint_draws_at_central", 0) == 100
                          and res["tests"].get(str(t), {}).get("corners_at_nominal", 0) == 24 for t in (1, 2, 3))

    # P2: the median miss, model less measurement, over the eighteen neighbours
    p2 = {"angles": {}, "tests_used": [t for t in (1, 2, 3) if "nominal" in P.get(t, {})
                                       and CENTRAL in P[t]["nominal"]]}
    for a in ANGLES:
        miss, per = [], {}
        for t in p2["tests_used"]:
            c0 = node_max(P[t]["nominal"][CENTRAL], a)
            mt = [c0 - x["max_C"] for x in meas[t]]
            per[str(t)] = median(mt)
            miss += mt
        p2["angles"][a] = {"median_miss_K": median(miss), "n": len(miss), "per_test_median_K": per}

    # P3: one at a time from the central configuration at the nominal draw
    p3 = {"tests": {}}
    for t in (1, 2, 3):
        nom = P.get(t, {}).get("nominal", {})
        if CENTRAL not in nom:
            continue
        c0 = {a: node_max(nom[CENTRAL], a) for a in ANGLES}
        row = {}
        for name, cfgs in ONE_AT_A_TIME:
            have = [c for c in cfgs if c in nom]
            row[name + "_K"] = (max(abs(node_max(nom[c], a) - c0[a]) for c in have for a in ANGLES)
                                if len(have) == len(cfgs) else None)
        row["angle_spread_K"] = max(c0.values()) - min(c0.values())
        p3["tests"][str(t)] = row
    return res, p2, p3


# ------------------------------------------------------------------------------------------------ 4: the upper bound
def upper_bounds(p, r, Ms):
    """D237 (6) for each M in Ms: the largest E >= 0 with max_k p_k + E (r_k - p_k) / E_REF_J <= M, by bisection on E.
    Zero where max p > M, infinite where no E exceeds M. Returns (U, closed-form U, above flags)."""
    p = np.asarray(p, float)
    r = np.asarray(r, float)
    n = min(len(p), len(r))
    pmax = float(p.max())
    p, d = p[:n], (r[:n] - p[:n]) / E_REF_J
    M = np.asarray(Ms, float)
    above = M < pmax
    U = np.zeros(len(M))
    live = np.nonzero(~above)[0]
    if len(live):
        Ml = M[live]

        def g(E):
            return np.max(p[None, :] + E[:, None] * d[None, :], axis=1)

        lo = np.zeros(len(live))
        hi = np.full(len(live), E_REF_J)
        for _ in range(80):                                  # the upper end doubled until it exceeds M
            grow = g(hi) <= Ml
            if not grow.any():
                break
            hi = np.where(grow, 2.0 * hi, hi)
        unbounded = g(hi) <= Ml
        for _ in range(400):
            mid = 0.5 * (lo + hi)
            okm = g(mid) <= Ml
            lo = np.where(okm, mid, lo)
            hi = np.where(okm, hi, mid)
            if np.all(hi - lo <= 1e-14 * hi):
                break
        U[live] = np.where(unbounded, INF, lo)
    # the closed form, as a check on the bisection: E* = E_REF min over d_k > 0 of (M - p_k) / d_k
    pos = d > 0
    Uc = np.zeros(len(M))
    for j in live:
        Uc[j] = float(np.min((M[j] - p[pos]) / d[pos])) if pos.any() else INF
    return U, Uc, above


def part_u(index, meas, M_star):
    PA = by_runs(index, "A", "passive", "fit")
    RA = by_runs(index, "A", "ref", "fit")
    pairs = []
    max_dev = 0.0
    for t in (1, 2, 3):
        cells = [x["cell"] for x in meas[t]]
        Ms = [x["max_C"] for x in meas[t]] + [M_star]
        for d, cfgs in PA.get(t, {}).items():
            for c, po in cfgs.items():
                ro = RA.get(t, {}).get(d, {}).get(c)
                if ro is None:
                    continue
                for a in ANGLES:
                    U, Uc, above = upper_bounds(po["history"][a], ro["history"][a], Ms)
                    for j in range(len(Ms)):
                        if not above[j] and math.isfinite(U[j]) and math.isfinite(Uc[j]) and max(U[j], Uc[j]) > 0:
                            max_dev = max(max_dev, abs(U[j] - Uc[j]) / max(U[j], Uc[j]))
                    pairs.append({"test": t, "draw": d, "cfg": c, "angle": a,
                                  "U_J": {str(cells[j]): float(U[j]) for j in range(6)},
                                  "above": [cells[j] for j in range(6) if above[j]],
                                  "U_at_M_star_J": float(U[6])})
    out = {"pairs_runs": len({(q["test"], q["draw"], q["cfg"]) for q in pairs}),
           "pair_angles": len(pairs), "closed_form_max_rel_diff": max_dev}
    # nominal central, per test, cell and angle
    nc = {}
    for q in pairs:
        if q["draw"] == "nominal" and q["cfg"] == CENTRAL:
            nc.setdefault(str(q["test"]), {})[q["angle"]] = {"U_J": q["U_J"], "above": q["above"],
                                                            "U_at_60.9_J": q["U_at_M_star_J"]}
    out["nominal_central"] = nc
    allU = [u for q in pairs for u in q["U_J"].values()]
    out["U_max_J"] = max(allU) if allU else None
    if allU:
        q = max(pairs, key=lambda q: max(q["U_J"].values()))
        cell = max(q["U_J"], key=lambda k: q["U_J"][k])
        out["U_max_at"] = {"test": q["test"], "draw": q["draw"], "cfg": cfg_name(q["cfg"]), "angle": q["angle"],
                           "cell": int(cell)}
    out["above_count"] = sum(len(q["above"]) for q in pairs)
    out["neighbour_angles"] = 6 * len(pairs)
    # U at 60.9 C per draw at the central configuration: the largest over the three tests and the angles
    per = {}
    for q in pairs:
        if q["cfg"] == CENTRAL:
            per.setdefault(q["draw"], {}).setdefault(q["test"], []).append(q["U_at_M_star_J"])
    u609 = {d: max(max(v) for v in tv.values()) for d, tv in per.items() if len(tv) == 3}
    out["U_at_60.9_by_draw_J"] = {str(k): v for k, v in sorted(u609.items(), key=lambda kv: str(kv[0]))}
    t3own = {}
    for q in pairs:
        if q["cfg"] == CENTRAL and q["test"] == 3:
            cell = [x["cell"] for x in meas[3] if x["max_C"] == M_star]
            if cell:
                t3own.setdefault(q["draw"], []).append(q["U_J"][str(cell[0])])
    out["U_test3_own_60.9_by_draw_J"] = {str(k): max(v) for k, v in t3own.items() if len(v) == 3}
    out["pairs"] = [{"test": q["test"], "draw": q["draw"], "cfg": cfg_name(q["cfg"]), "angle": q["angle"],
                     "U_J": q["U_J"], "U_at_60.9_J": q["U_at_M_star_J"]} for q in pairs]
    return out, u609


# ------------------------------------------------------------------------------------------------ 5: thresholds
def threshold_value(o):
    st = o.get("status")
    if st == "zero":
        return 0.0
    if st == "above":
        return INF
    if st == "bracket" and o.get("E_J") is not None:
        return float(o["E_J"])
    return NAN


def replay(o):
    """The bracket from the search's own runs: lo the largest energy without C8, hi the least with it."""
    if o.get("status") == "zero" and o.get("passive_runs_away"):
        return "zero", 0.0, 0.0, 0.0
    runs = o.get("runs") or []
    lo = max((float(x[0]) for x in runs if not x[1]), default=None)
    hi = min((float(x[0]) for x in runs if x[1]), default=None)
    if hi is None:
        return "above", lo, None, None
    if hi == 0.0 and (lo is None or lo == 0.0):
        return "zero", 0.0, 0.0, 0.0
    if lo is None:
        return "open", None, hi, None
    return "bracket", lo, hi, 0.5 * (lo + hi)


def part_b(index, failed):
    res = {"tests": {}}
    mismatches = []
    for part, trig in (("Tfit", "fit"), ("Tcap", "cap")):
        for t in (4, 5, 6):
            for pulse in ("tri21", "tri5"):
                recs = {d: o for (p, k, tt, d, c, tr, pu), o in index.items()
                        if p == part and k == "threshold" and tt == t and pu == pulse and c == CENTRAL}
                nfail = sum(1 for (p, k, tt, d, c, tr, pu) in failed
                            if p == part and k == "threshold" and tt == t and pu == pulse)
                if not recs and not nfail:
                    continue
                vals = {}
                brackets = {}
                for d, o in recs.items():
                    v = threshold_value(o)
                    vals[d] = v
                    brackets[str(d)] = [o.get("status"), o.get("lo_J"), o.get("hi_J"), o.get("E_J")]
                    if o.get("status") in ("zero", "above", "bracket"):
                        st, lo, hi, E = replay(o)
                        good = (st == o["status"] and agree(lo, o.get("lo_J"), 1e-12)
                                and agree(hi, o.get("hi_J"), 1e-12) and agree(E, o.get("E_J"), 1e-12))
                        if st == "bracket" and good:
                            # A2 stops at 1 % of the midpoint, after the run at zero when it descends there, or
                            # when its 40 runs are spent
                            good = (hi - lo <= SEARCH_WIDTH * 0.5 * (lo + hi) or lo == 0.0
                                    or len(o.get("runs") or []) >= 40)
                        if not good:
                            mismatches.append({"test": t, "trigger": trig, "pulse": pulse, "draw": d,
                                               "record": [o.get("status"), o.get("lo_J"), o.get("hi_J"), o.get("E_J")],
                                               "replayed": [st, lo, hi, E]})
                joint = {d: v for d, v in vals.items() if d != "nominal" and not math.isnan(v)}
                nom = vals.get("nominal")
                med = median(list(joint.values()))
                row = {"n_joint": len(joint), "n_failed_searches": sum(1 for v in vals.values() if math.isnan(v)),
                       "n_failed_records": nfail, "median_J": med,
                       "nominal_J": None if nom is None or math.isnan(nom) else nom,
                       "zero_count": sum(1 for v in joint.values() if v == 0.0),
                       "above_count": sum(1 for v in joint.values() if math.isinf(v)),
                       "brackets": brackets}
                row["used_J"] = med if med is not None else row["nominal_J"]
                row["used_basis"] = "median over joint draws" if med is not None else (
                    "nominal draw" if row["nominal_J"] is not None else None)
                res["tests"].setdefault(str(t), {}).setdefault(trig, {})[pulse] = row
    # P8's shares
    for t, T in res["tests"].items():
        for trig, Tr in T.items():
            u = Tr.get("tri21", {}).get("used_J")
            Tr["share_six_over_ejected"] = None if u is None else 6.0 * u / EJECTED_J
    return res, mismatches


def thresholds_by_draw(index, trig, pulse="tri21"):
    part = "Tfit" if trig == "fit" else "Tcap"
    out = {}
    for (p, k, t, d, c, tr, pu), o in index.items():
        if p == part and k == "threshold" and pu == pulse and c == CENTRAL:
            v = threshold_value(o)
            if not math.isnan(v):
                out.setdefault(d, {})[t] = v
    return {d: v for d, v in out.items() if all(t in v for t in (4, 5, 6))}


# ------------------------------------------------------------------------------------------------ 6: the fluxes
def flux_q(e):
    if e is None:
        return None
    st = e.get("status")
    if st == "above":
        return INF
    if st in ("below", "bracket") and e.get("q_W_m2") is not None:
        return float(e["q_W_m2"])
    return None


def part_f(index, meas):
    res = {"tests": {}}
    for t in (4, 5, 6):
        recs = {d: o for (p, k, tt, d, c, tr, pu), o in index.items()
                if p == "F" and k == "flux" and tt == t and c == CENTRAL}
        if not recs:
            continue
        T = {"n_joint": len([d for d in recs if d != "nominal"]), "nominal": "nominal" in recs, "cells": {}}
        for x in meas[t]:
            tm = x["time_s"]
            C = {}
            for a in ANGLES:
                per = {}
                for d, o in recs.items():
                    q_tm = flux_q(o["flux"][a].get(str(tm)))
                    q_pr = flux_q(o["flux"][a].get(str(tm - 1)))
                    if q_tm is None or q_pr is None:
                        continue
                    mid = math.sqrt(q_tm * q_pr) if math.isfinite(q_tm) and math.isfinite(q_pr) else INF
                    per[d] = {"q_tm": q_tm, "q_prev": q_pr, "mid": mid, "heat_tm_J": mid * A_HALF_M2 * tm,
                              "heat_5s_J": mid * A_HALF_M2 * TAU5_S, "heat_21s_J": mid * A_HALF_M2 * TAU21_S}
                joint = [v for d, v in per.items() if d != "nominal"]
                row = {"nominal": per.get("nominal"), "n_joint": len(joint)}
                for f in ("q_tm", "q_prev", "mid", "heat_tm_J", "heat_5s_J", "heat_21s_J"):
                    row["median_" + f] = median([v[f] for v in joint])
                row["per_draw_mid"] = {str(d): v["mid"] for d, v in per.items()}
                C[a] = row
            # the right-angle node against the facing node
            for basis in ("median", "nominal"):
                if basis == "median":
                    f_, r_ = C["facing"]["median_mid"], C["right"]["median_mid"]
                else:
                    f_ = (C["facing"]["nominal"] or {}).get("mid")
                    r_ = (C["right"]["nominal"] or {}).get("mid")
                C["ratio_right_facing_" + basis] = (r_ / f_ if f_ is not None and r_ is not None
                                                    and math.isfinite(f_) and f_ > 0 else
                                                    (INF if f_ is not None and r_ is not None and math.isinf(r_)
                                                     and math.isfinite(f_) else None))
            pr = [C["right"]["per_draw_mid"][d] / C["facing"]["per_draw_mid"][d]
                  for d in C["facing"]["per_draw_mid"] if d != "nominal" and d in C["right"]["per_draw_mid"]
                  and math.isfinite(C["facing"]["per_draw_mid"][d]) and C["facing"]["per_draw_mid"][d] > 0]
            C["median_of_ratios_right_facing"] = median(pr)
            C["time_s"] = tm
            T["cells"][str(x["cell"])] = C
        res["tests"][str(t)] = T
    return res


# ------------------------------------------------------------------------------------------------ 7: Part C
def p_ge(thr, mu, sigma):
    """P(D >= thr), ln D ~ N(mu, sigma), elementwise; 1 at 0, 0 at infinity."""
    thr = np.asarray(thr, float)
    mu = np.asarray(mu, float)
    sigma = np.asarray(sigma, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (np.log(np.where(thr > 0, thr, 1.0)) - mu) / sigma
        p = ndtr(-z)
    p = np.where(thr == 0.0, 1.0, p)
    p = np.where(np.isinf(thr), 0.0, p)
    return p


def p_le(U, mu, sigma):
    """P(D <= U), ln D ~ N(mu, sigma); 0 at U = 0, 1 at infinity."""
    U = np.asarray(U, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (np.log(np.where(U > 0, U, 1.0)) - mu) / sigma
        p = ndtr(z)
    p = np.where(U <= 0.0, 0.0, p)
    p = np.where(np.isinf(U), 1.0, p)
    return p


def p9_quantities(P):
    """P: (n, 3) probabilities of one neighbour, tests 4 to 6."""
    return {"one": P.mean(axis=1), "six_independent": (P ** 6).mean(axis=1),
            "eighteen_independent": np.prod(P ** 6, axis=1), "six_same": P.mean(axis=1),
            "eighteen_same": P.min(axis=1)}


def part_c(index, s18, u609):
    res = {}
    rd, rmu, rsg = s18["replicates"]
    for trig in ("fit", "cap"):
        th = thresholds_by_draw(index, trig)
        joint = sorted(d for d in th if d != "nominal" and d in s18["draws"])
        if joint:
            T = np.array([[th[d][t] for t in (4, 5, 6)] for d in joint])
            mu = np.array([s18["draws"][d][0] for d in joint])[:, None]
            sg = np.array([s18["draws"][d][1] for d in joint])[:, None]
            Q = p9_quantities(p_ge(T, mu, sg))
            row = {"basis": "joint draws", "n_draws": len(joint), "draws": joint,
                   "central": {k: float(v.mean()) for k, v in Q.items()}}
            mask = np.isin(rd, joint)
            if mask.any():
                pos = {d: j for j, d in enumerate(joint)}
                Tr = T[[pos[int(d)] for d in rd[mask]]]
                Qr = p9_quantities(p_ge(Tr, rmu[mask][:, None], rsg[mask][:, None]))
                row["n_replicates"] = int(mask.sum())
                row["interval_2.5_97.5"] = {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
                                            for k, v in Qr.items()}
            row["per_test_mean_p"] = {str(t): float(p_ge(T[:, j], mu[:, 0], sg[:, 0]).mean())
                                      for j, t in enumerate((4, 5, 6))}
            res[trig] = row
        elif "nominal" in th:
            T = np.array([[th["nominal"][t] for t in (4, 5, 6)]])
            mu, sg = s18["central"]
            P = p_ge(T, mu, sg)
            Q = p9_quantities(P)
            res[trig] = {"basis": "nominal draw with Stage 18's central mu and sigma", "n_draws": 0,
                         "central": {k: float(v[0]) for k, v in Q.items()},
                         "per_test_mean_p": {str(t): float(P[0, j]) for j, t in enumerate((4, 5, 6))}}
    # P10
    joint = sorted(d for d in u609 if d != "nominal" and d in s18["draws"])
    p10 = {}
    if joint:
        U = np.array([u609[d] for d in joint])
        mu = np.array([s18["draws"][d][0] for d in joint])
        sg = np.array([s18["draws"][d][1] for d in joint])
        p10 = {"basis": "joint draws", "n_draws": len(joint), "prob_D_le_U": float(p_le(U, mu, sg).mean())}
        mask = np.isin(rd, joint)
        if mask.any():
            pos = {d: j for j, d in enumerate(joint)}
            Ur = U[[pos[int(d)] for d in rd[mask]]]
            pr = p_le(Ur, rmu[mask], rsg[mask])
            p10["n_replicates"] = int(mask.sum())
            p10["interval_2.5_97.5"] = [float(np.percentile(pr, 2.5)), float(np.percentile(pr, 97.5))]
    elif "nominal" in u609:
        mu, sg = s18["central"]
        p10 = {"basis": "nominal draw with Stage 18's central mu and sigma", "n_draws": 0,
               "U_at_60.9_J": u609["nominal"], "prob_D_le_U": float(p_le(u609["nominal"], mu, sg))}
    res["P10"] = p10
    return res


# ------------------------------------------------------------------------------------------------ the verdicts
def verdicts(A, P2, P3, B, F, C, U, meas, comparator):
    v = {}

    def nscored(why):
        return {"verdict": "not scored", "why": why}

    # P1
    if A["count_inside"] is None or len(A["tests_with_band"]) < 3:
        v["P1"] = nscored("a test without the nominal central passive run")
    else:
        a = A["count_inside"] >= 15
        b = 8 <= A["count_inside_fr4_none"] <= 12 and A["count_inside_fr4_none_test1"] == 0
        v["P1"] = {"verdict": "held" if a and b else "failed", "parts": {"a": a, "b": b},
                   "complete": A["complete"]}
    # P2
    if len(P2["tests_used"]) < 3:
        v["P2"] = nscored("a test without the nominal central passive run")
    else:
        parts = {a: (P2["angles"][a]["median_miss_K"] < 0 and -30.0 <= P2["angles"][a]["median_miss_K"] <= -3.0)
                 for a in ANGLES}
        v["P2"] = {"verdict": "held" if all(parts.values()) else "failed", "parts": parts}
    # P3
    if len(P3["tests"]) < 3 or any(x is None for T in P3["tests"].values() for x in T.values()):
        v["P3"] = nscored("a one-at-a-time run missing")
    else:
        parts, parts_no_angle = {}, {}
        for t, T in P3["tests"].items():
            others = [T["ambient_K"], T["convection_K"], T["emissivity_K"], T["angle_spread_K"]]
            parts[t] = T["fr4_K"] > max(others) and T["fr4_K"] >= 3.0 * max(others)
            o2 = others[:3]
            parts_no_angle[t] = T["fr4_K"] > max(o2) and T["fr4_K"] >= 3.0 * max(o2)
        v["P3"] = {"verdict": "held" if all(parts.values()) else "failed", "parts": parts,
                   "without_the_angle": "held" if all(parts_no_angle.values()) else "failed"}
    # P6
    ex = comparator
    tests = B["tests"]
    if not all(str(t) in tests and "fit" in tests[str(t)] and "cap" in tests[str(t)]
               and all(tests[str(t)][tr].get(pu, {}).get("used_J") is not None for tr in ("fit", "cap")
                       for pu in ("tri21", "tri5")) for t in (4, 5, 6)):
        v["P6"] = nscored("thresholds missing for a test, trigger or pulse")
    else:
        parts = {}
        for t in (4, 5, 6):
            T = tests[str(t)]
            f21, c21 = T["fit"]["tri21"]["used_J"], T["cap"]["tri21"]["used_J"]
            first = f21 < 0.8 * ex
            second = 1.0 * ex <= c21 <= 2.4 * ex
            third = True
            for tr in ("fit", "cap"):
                m21, m5 = T[tr]["tri21"]["used_J"], T[tr]["tri5"]["used_J"]
                if m21 == m5:
                    continue
                if math.isinf(m21) or math.isinf(m5) or abs(m5 - m21) > 0.15 * m21:
                    third = False
            parts[str(t)] = {"fit_below_0.8": first, "cap_1.0_to_2.4": second, "pulses_within_15pc": third}
        ok = all(all(p.values()) for p in parts.values())
        v["P6"] = {"verdict": "held" if ok else "failed", "parts": parts,
                   "basis": {str(t): {tr: tests[str(t)][tr]["tri21"]["used_basis"] for tr in ("fit", "cap")}
                             for t in (4, 5, 6)}}
    # P7
    if not all(str(t) in F["tests"] for t in (4, 5, 6)):
        v["P7"] = nscored("flux records missing for a test")
    else:
        use_med = all(F["tests"][str(t)]["n_joint"] > 0 for t in (4, 5, 6))
        a_n = b_n = c_n = d_n = 0
        each = {"heat_tm_J": 0, "heat_5s_J": 0, "heat_21s_J": 0}
        ranges = {"heat_tm_J": (300.0, 1500.0), "heat_5s_J": (600.0, 3000.0), "heat_21s_J": (2500.0, 12000.0)}
        for t in (4, 5, 6):
            for cell, Cc in F["tests"][str(t)]["cells"].items():
                if use_med:
                    fmid, ratio, away_tm = (Cc["facing"]["median_mid"], Cc["ratio_right_facing_median"],
                                            Cc["away"]["median_q_tm"])
                    heats = {k: Cc["facing"]["median_" + k] for k in ranges}
                else:
                    nf = Cc["facing"]["nominal"] or {}
                    fmid, ratio = nf.get("mid"), Cc["ratio_right_facing_nominal"]
                    away_tm = (Cc["away"]["nominal"] or {}).get("q_tm")
                    heats = {k: nf.get(k) for k in ranges}
                if fmid is not None and 6.0e4 <= fmid <= 2.0e5:
                    a_n += 1
                if ratio is not None and 1.0 <= ratio <= 2.5:
                    b_n += 1
                if away_tm is not None and math.isinf(away_tm):
                    c_n += 1
                inr = {k: heats[k] is not None and ranges[k][0] <= heats[k] <= ranges[k][1] for k in ranges}
                for k in ranges:
                    each[k] += int(inr[k])
                d_n += int(all(inr.values()))
        parts = {"facing_60_to_200_kW": a_n >= 15, "ratio_1_to_2.5": b_n >= 15, "away_no_flux": c_n == 18,
                 "heats_in_ranges": d_n >= 15}
        v["P7"] = {"verdict": "held" if all(parts.values()) else "failed", "parts": parts,
                   "counts": {"facing_60_to_200_kW": a_n, "ratio_1_to_2.5": b_n, "away_no_flux": c_n,
                              "heats_all_three": d_n, "heats_each": each},
                   "basis": "median over joint draws" if use_med else "nominal draw"}
    # P8
    shares = {(t, tr): tests.get(str(t), {}).get(tr, {}).get("share_six_over_ejected") for t in (4, 5, 6)
              for tr in ("fit", "cap")}
    if any(s is None for s in shares.values()):
        v["P8"] = nscored("a test or trigger without its 21.39 s threshold")
    else:
        parts = {}
        for (t, tr), s in shares.items():
            rng = s <= 0.4 if tr == "fit" else 0.5 <= s <= 1.2
            parts["%d_%s" % (t, tr)] = s < 1.0 and rng
        v["P8"] = {"verdict": "held" if all(parts.values()) else "failed", "parts": parts,
                   "shares": {"%d_%s" % k: s for k, s in shares.items()}}
    # P9
    if "fit" not in C or "cap" not in C:
        v["P9"] = nscored("thresholds in all three of tests 4 to 6 missing for a trigger")
    else:
        cf, cc = C["fit"]["central"], C["cap"]["central"]
        parts = {"fit_one_ge_0.5": cf["one"] >= 0.5, "cap_one_le_0.2": cc["one"] <= 0.2,
                 "cap_six_same_le_0.2": cc["six_same"] <= 0.2, "cap_six_indep_lt_1e-4": cc["six_independent"] < 1e-4,
                 "cap_eighteen_indep_lt_1e-12": cc["eighteen_independent"] < 1e-12}
        v["P9"] = {"verdict": "held" if all(parts.values()) else "failed", "parts": parts,
                   "basis": {"fit": C["fit"]["basis"], "cap": C["cap"]["basis"]}}
    # P10
    p10 = C.get("P10", {})
    if not p10 or U.get("U_max_J") is None:
        v["P10"] = nscored("no pair of runs at the central configuration in all three of tests 1 to 3")
    else:
        parts = {"prob_le_0.05": p10["prob_D_le_U"] <= 0.05, "U_max_0.5_to_5_kJ": 500.0 <= U["U_max_J"] <= 5000.0}
        v["P10"] = {"verdict": "held" if all(parts.values()) else "failed", "parts": parts, "basis": p10["basis"]}
    return v


# ------------------------------------------------------------------------------------------------ the comparison
def _words(text):
    return {w for w in re.split(r"[^a-z0-9.]+", text) if w} | {text}


def flatten(obj):
    """Every leaf as (path, value, words, texts, indices): words and whole texts of its keys and of the identifying
    fields of the dicts in lists above it; indices of the lists above it."""
    out = []
    idf = ("test", "angle", "node", "cell", "trigger", "pulse", "draw", "i", "name", "key", "kind")

    def walk(o, path, words, texts, idx):
        if isinstance(o, dict):
            for k, v in o.items():
                t = str(k).lower()
                walk(v, path + (str(k),), words | _words(t), texts | {t}, idx)
        elif isinstance(o, list):
            six = len(o) == 6 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in o)
            for i, x in enumerate(o):
                w, tx = words, texts
                if isinstance(x, dict):
                    tags = ["%s=%s" % (f, str(x[f]).lower()) for f in idf
                            if f in x and not isinstance(x[f], (dict, list))]
                    for tg in tags:
                        w = w | _words(tg)
                        tx = tx | {tg}
                if six:
                    tg = "cell=%d" % (i + 2)
                    w, tx = w | _words(tg), tx | {tg}
                walk(x, path + ("#%d" % i,), w, tx, idx + (i,))
        else:
            out.append(("/".join(path), o, words, texts, idx))

    walk(obj, (), frozenset(), frozenset(), ())
    return out


def _leaf_num(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str) and v.strip().lower() in ("inf", "+inf", "infinity", "+infinity"):
        return INF
    if v is None:
        return None
    return "nonnumeric"


def _id_ok(leaf, field, val):
    _, _, words, texts, _ = leaf
    if field == "test":
        forms = {"%d" % val, "t%d" % val, "test%d" % val, "test_%d" % val, "test %d" % val, "test=%d" % val,
                 "test-%d" % val}
        return bool(texts & forms) or ("test%d" % val) in words
    if field == "cell":
        forms = {"cell%d" % val, "cell_%d" % val, "cell %d" % val, "cell=%d" % val, "cell-%d" % val,
                 "neighbour%d" % val, "neighbour_%d" % val, "neighbor%d" % val, "neighbor_%d" % val}
        return bool(texts & forms) or ("cell%d" % val) in words
    if field == "angle":
        return val in words
    if field == "trigger":
        alts = {"fit": {"fit", "fitted"}, "cap": {"cap", "capped"}}[val]
        return bool(words & alts)
    if field == "pulse":
        alts = {"tri21": {"tri21", "21", "21.39", "21.3865", "tau21", "pulse21", "21s", "tri_21"},
                "tri5": {"tri5", "5s", "5.0", "tau5", "pulse5", "tri_5"}}[val]
        return bool(words & alts)
    raise ValueError(field)


def _groups_ok(leaf, groups):
    _, _, words, texts, idx = leaf
    for g in groups:
        hit = False
        for alt in g:
            if alt.startswith("#"):
                hit = bool(idx) and idx[-1] == int(alt[1:])
            else:
                hit = alt in words or (len(alt) >= 5 and any(alt in t for t in texts))
            if hit:
                break
        if not hit:
            return False
    return True


class Registry:
    def __init__(self):
        self.items = []

    def add(self, name, value, file, ids=None, need=(), prefer=(), avoid=(), tol=REL_TOL):
        self.items.append({"name": name, "value": value, "file": file, "ids": ids or {}, "need": list(need),
                           "prefer": list(prefer), "avoid": set(avoid), "tol": tol})


def register(reg, A, P2, P3, U, B, F, C, comparator):
    oth = {a: set(ANGLES) - {a} for a in ANGLES}
    NONE = ("none", "fr4none", "fr4_none", "nofr4")
    for t in (1, 2, 3):
        T = A["tests"].get(str(t), {})
        for a, X in T.get("angles", {}).items():
            ids = {"test": t, "angle": a}
            av = oth[a]
            reg.add("P1.t%d.%s.passive_max_nominal_central_C" % (t, a), X["passive_max_nominal_central_C"], "partA",
                    ids, [("max", "maximum", "passive")], [("central",), ("nominal",)], av)
            reg.add("P1.t%d.%s.draws_min_C" % (t, a), X["draws_min_C"], "partA", ids,
                    [("draw", "draws", "joint"), ("min", "least", "lowest")], (), av)
            reg.add("P1.t%d.%s.draws_max_C" % (t, a), X["draws_max_C"], "partA", ids,
                    [("draw", "draws", "joint"), ("max", "largest", "highest")], (), av)
            for k, words in (("move_min_K", ("min", "least", "lowest")), ("move_max_K", ("max", "largest", "highest"))):
                reg.add("P1.t%d.%s.%s" % (t, a, k), X[k], "partA", ids, [("move", "moves", "shift"), words], (),
                        av | set(NONE))
                k2 = k.replace("_K", "_fr4_none_K")
                reg.add("P1.t%d.%s.%s" % (t, a, k2), X[k2], "partA", ids,
                        [("move", "moves", "shift"), words, NONE], (), av)
            for j, words in ((0, ("lo", "low", "lower", "min", "from", "#0")), (1, ("hi", "high", "upper", "max", "to", "#1"))):
                reg.add("P1.t%d.%s.band_%s_C" % (t, a, "lo" if j == 0 else "hi"), X["band_C"][j], "partA", ids,
                        [("band",), words], (), av | set(NONE))
                reg.add("P1.t%d.%s.band_fr4_none_%s_C" % (t, a, "lo" if j == 0 else "hi"), X["band_fr4_none_C"][j],
                        "partA", ids, [("band",), words, NONE], (), av)
        if "count_inside" in T:
            reg.add("P1.t%d.count_inside" % t, T["count_inside"], "partA", {"test": t},
                    [("inside", "held", "holds", "in_band", "count", "within")], (), set(NONE))
            reg.add("P1.t%d.count_inside_fr4_none" % t, T["count_inside_fr4_none"], "partA", {"test": t},
                    [("inside", "held", "holds", "in_band", "count", "within"), NONE], ())
    if A["count_inside"] is not None:
        reg.add("P1.count_inside", A["count_inside"], "partA", {},
                [("inside", "held", "holds", "in_band", "count", "within")], [("total", "all", "eighteen", "18")],
                set(NONE) | {"test1", "1", "2", "3"})
        reg.add("P1.count_inside_fr4_none", A["count_inside_fr4_none"], "partA", {},
                [("inside", "held", "holds", "in_band", "count", "within"), NONE],
                [("total", "all", "eighteen", "18")], {"test1", "1", "2", "3"})
    for a, X in P2["angles"].items():
        if X["median_miss_K"] is not None:
            reg.add("P2.%s.median_miss_K" % a, X["median_miss_K"], "partA", {"angle": a},
                    [("median",), ("miss", "diff", "difference", "error", "residual", "less")], (), oth[a])
    for t, T in P3["tests"].items():
        for k, words in (("ambient_K", ("ambient", "amb")), ("convection_K", ("convection", "conv", "h")),
                         ("emissivity_K", ("emissivity", "eps")), ("fr4_K", ("fr4",)),
                         ("angle_spread_K", ("angle", "angles", "spread"))):
            if T[k] is not None:
                reg.add("P3.t%s.%s" % (t, k), T[k], "partA", {"test": int(t)}, [words],
                        [("move", "moves", "one_at_a_time", "oat", "spread")])
    # U
    for t, Tt in U.get("nominal_central", {}).items():
        for a, X in Tt.items():
            for cell, u in X["U_J"].items():
                reg.add("U.t%s.cell%s.%s.nominal_central_J" % (t, cell, a), u, "partA",
                        {"test": int(t), "cell": int(cell), "angle": a},
                        [("u", "u_j", "upper", "bound", "upper_bound")], [("nominal",), ("central",)], oth[a],
                        BIS_TOL)
    if U.get("U_max_J") is not None:
        reg.add("U.max_J", U["U_max_J"], "partA", {}, [("u", "u_j", "upper", "bound", "u_max", "umax"),
                                                     ("max", "largest", "u_max", "umax")], (), (), BIS_TOL)
    if "nominal" in U.get("U_at_60.9_by_draw_J", {}):
        reg.add("U.at_60.9_nominal_J", U["U_at_60.9_by_draw_J"]["nominal"], "partA", {},
                [("60.9", "609", "m_star", "largest_measured")], [("nominal",)], (), BIS_TOL)
    # thresholds
    for t, T in B["tests"].items():
        for trig, Tr in T.items():
            for pulse in ("tri21", "tri5"):
                X = Tr.get(pulse)
                if not X:
                    continue
                ids = {"test": int(t), "trigger": trig, "pulse": pulse}
                if X["median_J"] is not None:
                    reg.add("B.t%s.%s.%s.median_J" % (t, trig, pulse), X["median_J"], "partB", ids,
                            [("median",)], (), {"nominal"})
                if X["nominal_J"] is not None:
                    reg.add("B.t%s.%s.%s.nominal_J" % (t, trig, pulse), X["nominal_J"], "partB", ids,
                            [("nominal",)], [("e_j", "threshold", "exg", "e")], ())
            if Tr.get("share_six_over_ejected") is not None:
                reg.add("P8.t%s.%s.share" % (t, trig), Tr["share_six_over_ejected"], "partB",
                        {"test": int(t), "trigger": trig},
                        [("share", "ratio", "fraction", "over_ejected", "of_ejected", "sum")], (), ())
    reg.add("B.comparator_J", comparator, "partB", {}, [("comparator", "stage18", "ex", "touching", "6229")], (), ())
    # fluxes
    for t, T in F["tests"].items():
        for cell, Cc in T["cells"].items():
            for a in ANGLES:
                X = Cc[a]
                ids = {"test": int(t), "cell": int(cell), "angle": a}
                if X["nominal"] is not None:
                    for k, words in (("q_tm", ("lo", "low", "lower", "q_lo", "q_tm", "#0")),
                                     ("q_prev", ("hi", "high", "upper", "q_hi", "q_prev", "#1")),
                                     ("mid", ("mid", "midpoint", "geometric", "q_mid"))):
                        reg.add("F.t%s.cell%s.%s.nominal_%s" % (t, cell, a, k), X["nominal"][k], "partB", ids,
                                [words], [("nominal",)], oth[a] | {"median"})
                for k, words in (("mid", ("mid", "midpoint", "geometric", "q_mid")),
                                 ("heat_tm_J", ("t_m", "tm", "by_tm", "measured", "heat_tm")),
                                 ("heat_5s_J", ("5s", "tri5", "5", "heat_5")),
                                 ("heat_21s_J", ("21s", "tri21", "21.39", "21.3865", "heat_21"))):
                    if X["median_" + k] is not None:
                        need = [words] if k == "mid" else [("heat", "delivered", "energy", "q_j", "e_j"), words]
                        reg.add("F.t%s.cell%s.%s.median_%s" % (t, cell, a, k), X["median_" + k], "partB", ids,
                                need + [("median",)], (), oth[a] | {"nominal"})
    # Part C
    for trig in ("fit", "cap"):
        X = C.get(trig)
        if not X:
            continue
        for k, words in (("one", ("one", "single", "neighbour", "p1", "p_one")),
                         ("six_independent", ("six", "6")), ("eighteen_independent", ("eighteen", "18"))):
            extra = [("indep", "independent", "product")] if k != "one" else []
            reg.add("P9.%s.%s" % (trig, k), X["central"][k], "partC", {"trigger": trig}, [words] + extra,
                    [("central", "mean")], {"same", "least", "min", "2.5", "97.5", "lo", "hi"})
            iv = X.get("interval_2.5_97.5", {}).get(k)
            if iv:
                for j, w in ((0, ("2.5", "lo", "low", "lower", "#0")), (1, ("97.5", "hi", "high", "upper", "#1"))):
                    reg.add("P9.%s.%s.%s" % (trig, k, "p2.5" if j == 0 else "p97.5"), iv[j], "partC",
                            {"trigger": trig}, [words, w] + extra, [("interval", "ci", "replicates")],
                            {"same", "least", "min"})
    p10 = C.get("P10", {})
    if p10:
        reg.add("P10.prob_D_le_U", p10["prob_D_le_U"], "partC", {},
                [("p10", "60.9", "unruptured", "stays", "le", "below")], [("prob", "probability", "p", "central")],
                {"2.5", "97.5", "lo", "hi"}, BIS_TOL)
        if p10.get("interval_2.5_97.5"):
            for j, w in ((0, ("2.5", "lo", "low", "lower", "#0")), (1, ("97.5", "hi", "high", "upper", "#1"))):
                reg.add("P10.prob_D_le_U.%s" % ("p2.5" if j == 0 else "p97.5"), p10["interval_2.5_97.5"][j],
                        "partC", {}, [("p10", "60.9", "unruptured", "stays", "le", "below"), w], (), (), BIS_TOL)


def lookup_explicit(files, spec):
    fname, _, path = spec.partition(":")
    o = files.get(fname)
    if o is None:
        return False, None
    for k in [x for x in path.split("/") if x]:
        if k.startswith("#") and isinstance(o, list):
            i = int(k[1:])
            if i >= len(o):
                return False, None
            o = o[i]
        elif isinstance(o, dict) and k in o:
            o = o[k]
        else:
            return False, None
    return True, o


class Flat:
    """A file's numeric leaves, grouped by the word sets they share, with an inverted index of words and texts so
    that a search narrows the groups by set operations before the exact test of each leaf."""

    def __init__(self, obj):
        groups = {}
        for lf in flatten(obj):
            if _leaf_num(lf[1]) == "nonnumeric":
                continue
            k = (id(lf[2]), id(lf[3]))
            if k not in groups:
                groups[k] = (lf[2], lf[3], [])
            groups[k][2].append(lf)
        self.groups = list(groups.values())
        self.wi, self.ti = {}, {}
        for gi, (w, t, _) in enumerate(self.groups):
            for x in w:
                self.wi.setdefault(x, set()).add(gi)
            for x in t:
                self.ti.setdefault(x, set()).add(gi)
        self.all = set(range(len(self.groups)))

    def _alt(self, alt):
        if alt.startswith("#"):
            return self.all
        s = set(self.wi.get(alt, ()))
        if len(alt) >= 5:
            for t, gs in self.ti.items():
                if alt in t:
                    s |= gs
        return s

    def _id(self, field, val):
        if field == "test":
            forms = ["%d" % val, "t%d" % val, "test%d" % val, "test_%d" % val, "test %d" % val, "test=%d" % val,
                     "test-%d" % val]
            s = set(self.wi.get("test%d" % val, ()))
            for f in forms:
                s |= self.ti.get(f, set())
            return s
        if field == "cell":
            s = set(self.wi.get("cell%d" % val, ()))
            for f in ("cell%d", "cell_%d", "cell %d", "cell=%d", "cell-%d", "neighbour%d", "neighbour_%d",
                      "neighbor%d", "neighbor_%d"):
                s |= self.ti.get(f % val, set())
            return s
        if field == "angle":
            return set(self.wi.get(val, ()))
        alts = {("trigger", "fit"): ("fit", "fitted"), ("trigger", "cap"): ("cap", "capped"),
                ("pulse", "tri21"): ("tri21", "21", "21.39", "21.3865", "tau21", "pulse21", "21s", "tri_21"),
                ("pulse", "tri5"): ("tri5", "5s", "5.0", "tau5", "pulse5", "tri_5")}[(field, val)]
        s = set()
        for a in alts:
            s |= self.wi.get(a, set())
        return s

    def candidates(self, it):
        S = set(self.all)
        for k, v in it["ids"].items():
            S &= self._id(k, v)
        for g in it["need"]:
            gs = set()
            for alt in g:
                gs |= self._alt(alt)
            S &= gs
        for a in it["avoid"]:
            S -= self.wi.get(a, set())
        out = []
        for gi in S:
            for lf in self.groups[gi][2]:
                if all(_id_ok(lf, k, v) for k, v in it["ids"].items()) and _groups_ok(lf, it["need"]):
                    out.append(lf)
        if it["prefer"]:
            pref = [lf for lf in out if _groups_ok(lf, it["prefer"])]
            out = pref or out
        return sorted(out, key=lambda lf: lf[0])


def compare(reg, files, paths):
    flat = {k: Flat(v) for k, v in files.items() if v is not None}
    agreements, disagreements, ambiguous, not_found = [], [], [], []
    for it in reg.items:
        mine = it["value"]
        if it["name"] in paths:
            found, theirs = lookup_explicit(files, paths[it["name"]])
            if not found:
                not_found.append(it["name"])
                continue
            tv = _leaf_num(theirs)
            if agree(mine, tv, it["tol"]):
                agreements.append({"name": it["name"], "path": paths[it["name"]]})
            else:
                disagreements.append({"name": it["name"], "recheck": mine, "analysis": theirs,
                                      "path": paths[it["name"]], "tolerance": it["tol"]})
            continue
        order = [it["file"]] + [f for f in ("scorecard",) if f != it["file"]]
        cands = []
        for f in order:
            if f not in flat:
                continue
            base = flat[f].candidates(it)
            if base:
                cands = [(f, lf) for lf in base]
                break
        if not cands:
            not_found.append(it["name"])
            continue
        hit = next(((f, lf) for f, lf in cands if agree(mine, _leaf_num(lf[1]), it["tol"])), None)
        if hit:
            agreements.append({"name": it["name"], "path": "%s:%s" % (hit[0], hit[1][0]), "candidates": len(cands)})
        elif len(cands) == 1:
            f, lf = cands[0]
            disagreements.append({"name": it["name"], "recheck": mine, "analysis": lf[1], "path": "%s:%s" % (f, lf[0]),
                                  "tolerance": it["tol"]})
        else:
            ambiguous.append({"name": it["name"], "recheck": mine,
                              "candidates": [["%s:%s" % (f, lf[0]), lf[1]] for f, lf in cands[:6]],
                              "n_candidates": len(cands)})
    return agreements, disagreements, ambiguous, not_found


def norm_verdict(v):
    if v is True:
        return "held"
    if v is False:
        return "failed"
    if v is None:
        return "not scored"
    s = str(v).strip().lower()
    if "not" in s and "scor" in s:
        return "not scored"
    if s in ("held", "holds", "pass", "passed", "true", "yes"):
        return "held"
    if s in ("failed", "fail", "fails", "false", "no"):
        return "failed"
    return s


def analysis_verdict(sc, key):
    if not isinstance(sc, dict):
        return None
    node = None
    for holder in (sc, sc.get("predictions"), sc.get("verdicts"), sc.get("scores"), sc.get("scorecard")):
        if isinstance(holder, dict):
            for k, v in holder.items():
                if str(k).strip().upper() == key:
                    node = v
                    break
        if node is not None:
            break
    if node is None:
        return None
    if isinstance(node, dict):
        if node.get("scored") is False:
            return "not scored"
        for f in ("verdict", "holds", "held", "result", "status", "outcome"):
            if f in node:
                return norm_verdict(node[f])
        return "unreadable"
    return norm_verdict(node)


# ------------------------------------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", default=RES)
    ap.add_argument("--runs", default=None)
    ap.add_argument("--tables", default=TABLES)
    ap.add_argument("--paths", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    res = args.res
    runs = args.runs or os.path.join(res, "stage19_runs")
    out_path = args.out or os.path.join(res, "stage19_recheck.json")

    index, failed, counts = read_records(runs)
    meas = read_measured(args.tables)
    s18 = read_stage18(res)
    comparator = median(s18["test_medians_J"])
    M_star = max(x["max_C"] for t in (1, 2, 3) for x in meas[t])

    A, P2, P3 = part_a(index, meas)
    U, u609 = part_u(index, meas, M_star)
    B, replay_mismatches = part_b(index, failed)
    F = part_f(index, meas)
    C = part_c(index, s18, u609)
    V = verdicts(A, P2, P3, B, F, C, U, meas, comparator)

    reg = Registry()
    register(reg, A, P2, P3, U, B, F, C, comparator)
    files = {}
    for k in ("partA", "partB", "partC", "scorecard"):
        p = os.path.join(res, "stage19_%s.json" % k)
        files[k] = json.load(open(p)) if os.path.exists(p) else None
    paths = dict(PATHS)
    if args.paths:
        paths.update(json.load(open(args.paths)))
    have_any = any(v is not None for k, v in files.items() if k != "scorecard")
    if have_any:
        agreements, disagreements, ambiguous, not_found = compare(reg, files, paths)
    else:
        agreements, disagreements, ambiguous, not_found = [], [], [], [it["name"] for it in reg.items]
    side = {}
    for key in ("P1", "P2", "P3", "P6", "P7", "P8", "P9", "P10"):
        mine = V[key]["verdict"]
        theirs = analysis_verdict(files["scorecard"], key) if files["scorecard"] is not None else None
        side[key] = {"recheck": mine, "analysis": theirs, "agree": None if theirs is None else (mine == theirs)}
    verdict_disagreements = [k for k, v in side.items() if v["agree"] is False]

    out = {
        "what": "Stage 19's independent read (DECISIONS D240), src/stage19_recheck.py: the registered numbers made "
                "again from the run records and the paper's tables, and set against the analysis's files where they "
                "exist. Agreement: within 1e-9 of the larger, 1e-6 for U and what is derived from it.",
        "records_per_part": counts,
        "analysis_files_present": {k: v is not None for k, v in files.items()},
        "compared": len(agreements) + len(disagreements),
        "agreements": len(agreements),
        "disagreements": disagreements,
        "verdict_disagreements": verdict_disagreements,
        "ambiguous_not_counted": ambiguous,
        "not_found_in_analysis": not_found if have_any else "the analysis's files do not exist yet",
        "values_registered": len(reg.items),
        "verdicts": side,
        "verdicts_recheck_detail": V,
        "comparator_J": {"recomputed": comparator, "stated": COMPARATOR_STATED_J,
                         "agree": agree(comparator, COMPARATOR_STATED_J, REL_TOL)},
        "largest_measured_max_tests_1_to_3_C": M_star,
        "self_checks": {"U_bisection_vs_closed_form_max_rel_diff": U["closed_form_max_rel_diff"],
                        "threshold_replay_mismatches": replay_mismatches},
        "choices": CHOICES,
        "partA": A, "P2": P2, "P3": P3,
        "U": {k: v for k, v in U.items()},
        "partB_thresholds": B, "partB_flux": F, "partC": C,
        "agreement_paths": agreements,
    }
    with open(out_path, "w") as fh:
        json.dump(clean(out), fh, indent=1, allow_nan=False)
        fh.write("\n")
    print("records:", {p: "%d ok, %d failed" % (c["ok"], c["failed"]) for p, c in counts.items() if p in PARTS})
    if have_any:
        print("compared %d, agreements %d, disagreements %d, ambiguous %d, not found %d"
              % (out["compared"], len(agreements), len(disagreements), len(ambiguous), len(not_found)))
    else:
        print("the analysis's files do not exist yet: compared 0 (%d values of this read registered)" % len(reg.items))
    for d in disagreements:
        print("DISAGREE", d["name"], "recheck", d["recheck"], "analysis", d["analysis"], d["path"])
    print("verdicts:", {k: (v["recheck"], v["analysis"]) for k, v in side.items()})
    print("wrote", out_path)
    return out


if __name__ == "__main__":
    main()
