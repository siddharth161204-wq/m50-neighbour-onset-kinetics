"""Stage 19 (Brief 40): Parts A, B and C and the score, from the run records alone (DECISIONS D237, D244).

Reads `results/stage19_runs/<part>/w*.jsonl`, `results/stage19_triggers.json`, `results/stage19_check3d.json`,
Stage 18's fitted distribution (`results/stage18_partB.json`) and the paper's tables, and makes no run. Every
statistic is taken over the joint draws recorded; the number of draws behind each is written beside it, and a
prediction whose inputs are missing is "not scored". Writes results/stage19_partA.json, stage19_partB.json,
stage19_partC.json and stage19_scorecard.json.

Usage: python3 src/stage19_analysis.py
"""
import glob
import json
import math
import os
import sys

import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage19_geometry as G               # noqa: E402
import stage19_inputs as IN                # noqa: E402
import stage19_triggers as TR              # noqa: E402

RES = IN.RES
RUNS = os.path.join(RES, "stage19_runs")
ANGLES = IN.TC_ANGLES
A_HALF = math.pi * G.R * G.LZ
E_REF = 1000.0
EX18_MEDIAN_OF_MEDIANS = 6229.166666666666          # results/stage18_partA.json, the sixteen per-test medians
E_EJ = IN.E_EJECTED_MEDIAN_J


# ------------------------------------------------------------------------------------------------ records
def records(part):
    out = {}
    for p in sorted(glob.glob(os.path.join(RUNS, part, "w*.jsonl"))):
        for line in open(p):
            line = line.strip()
            if line:
                r = json.loads(line)
                out[r["id"]] = r
    return out


def ck(cfg):
    return (cfg["amb"], float(cfg["h"]), float(cfg["eps"]), cfg["fr4"])


CENTRAL = ck(IN.CENTRAL)


def index(recs):
    """{(kind, test, draw i, cfg key, trigger, pulse): record} over the ok records; failed ones listed apart."""
    ok, failed = {}, []
    for r in recs.values():
        key = (r["kind"], r["test"], r["draw"]["i"], ck(r["cfg"]), r["trigger"], r.get("pulse", ""))
        (ok.__setitem__(key, r) if r["status"] == "ok" else failed.append(r["id"]))
    return ok, failed


def measured():
    t = IN.tests()
    return {k: {c: v for c, v in t[k]["neighbours"].items()} for k in t}


# ------------------------------------------------------------------------------------------------ Part A
def upper_bound(hp, hr, T_meas, e_ref=E_REF, tol=1e-12):
    """D237 (6): the largest E with max_t [T_p + E (T_ref - T_p)/e_ref] <= T_meas; 0 (and "above") where the passive
    maximum already exceeds it; None where no energy up to 1e9 J reaches it."""
    p = np.asarray(hp, float)
    r = np.asarray(hr, float)
    n = min(len(p), len(r))
    p, r = p[:n], r[:n]
    u = (r - p) / e_ref
    if p.max() > T_meas:
        return 0.0, "above"
    f = lambda E: float(np.max(p + E * u))
    lo, hi = 0.0, e_ref
    while f(hi) <= T_meas:
        lo, hi = hi, hi * 2.0
        if hi > 1e9:
            return None, "never"
    while hi - lo > tol * hi:
        mid = 0.5 * (lo + hi)
        if f(mid) <= T_meas:
            lo = mid
        else:
            hi = mid
    return lo, "bound"


def part_a():
    ok, failed = index(records("A"))
    meas = measured()
    draws = [d["i"] for d in IN.draws(100)]
    out = {"failed": failed, "tests": {}}
    for test in (1, 2, 3):
        P = lambda i, c, trig="fit", kind="passive": ok.get((kind, test, i, c, trig, ""))
        nom_c = {ck(c): P("nominal", ck(c)) for c in IN.configs()}
        have_nom = all(v is not None for v in nom_c.values())
        dr = [i for i in draws if P(i, CENTRAL) is not None]
        res = {"n_draws": len(dr), "nominal_corners_complete": have_nom, "angles": {}}
        if not have_nom:
            out["tests"][test] = res
            continue
        for a in ANGLES:
            base = nom_c[CENTRAL]["out"]["nodes"][a]["max_C"]
            shifts = {k: v["out"]["nodes"][a]["max_C"] - base for k, v in nom_c.items()}
            shifts_none = {k: s for k, s in shifts.items() if k[3] == "none"}
            vals = [P(i, CENTRAL)["out"]["nodes"][a]["max_C"] for i in dr] or [base]
            lo, hi = min(vals) + min(shifts.values()), max(vals) + max(shifts.values())
            lo_n, hi_n = min(vals) + min(shifts_none.values()), max(vals) + max(shifts_none.values())
            res["angles"][a] = {"nominal_central_C": base, "draws_min_C": min(vals), "draws_max_C": max(vals),
                                "draws_median_C": float(np.median(vals)), "shift_min_K": min(shifts.values()),
                                "shift_max_K": max(shifts.values()), "band_C": [lo, hi], "band_none_C": [lo_n, hi_n],
                                "shift_none_min_K": min(shifts_none.values()),
                                "shift_none_max_K": max(shifts_none.values()),
                                "t_max_nominal_s": nom_c[CENTRAL]["out"]["nodes"][a]["t_max_s"],
                                "still_rising_any": any(v["out"]["nodes"][a]["still_rising"] for v in nom_c.values())}
        # one at a time from the central configuration, the largest move over the angles
        def move(keys):
            return max(abs(nom_c[k]["out"]["nodes"][a]["max_C"] - nom_c[CENTRAL]["out"]["nodes"][a]["max_C"])
                       for k in keys for a in ANGLES)
        c0 = CENTRAL
        res["one_at_a_time_K"] = {
            "ambient": move([(0,) + c0[1:], (2,) + c0[1:]]),
            "convection": move([(c0[0], IN.H_CONV_BRACKET[0], c0[2], c0[3])]),
            "emissivity": move([(c0[0], c0[1], IN.EPS_BRACKET[1], c0[3])]),
            "fr4": move([(c0[0], c0[1], c0[2], "ends")]),
            "angle": max(nom_c[c0]["out"]["nodes"][a]["max_C"] for a in ANGLES)
            - min(nom_c[c0]["out"]["nodes"][a]["max_C"] for a in ANGLES)}
        # additivity: the first joint draw's corners against the nominal draw's moves
        d0 = 0
        if P(d0, CENTRAL) is not None and all(P(d0, ck(c)) for c in IN.configs()):
            err = []
            for c in IN.configs():
                for a in ANGLES:
                    m0 = P(d0, ck(c))["out"]["nodes"][a]["max_C"] - P(d0, CENTRAL)["out"]["nodes"][a]["max_C"]
                    mn = nom_c[ck(c)]["out"]["nodes"][a]["max_C"] - nom_c[CENTRAL]["out"]["nodes"][a]["max_C"]
                    err.append(abs(m0 - mn))
            res["additivity_max_K"] = max(err)
        # the capped trigger beside
        cap = {ck(c): P("nominal", ck(c), "cap") for c in IN.configs()}
        if all(v is not None for v in cap.values()):
            res["capped_central"] = {a: cap[CENTRAL]["out"]["nodes"][a]["max_C"] for a in ANGLES}
            res["capped_range_C"] = [min(v["out"]["nodes"][a]["max_C"] for v in cap.values() for a in ANGLES),
                                     max(v["out"]["nodes"][a]["max_C"] for v in cap.values() for a in ANGLES)]
        # the upper bounds U: every pair (passive, 1,000 J) recorded, each neighbour and angle
        U = []
        pairs = [("nominal", ck(c)) for c in IN.configs()] + [(i, CENTRAL) for i in dr]
        for i, c in pairs:
            p, r = P(i, c), P(i, c, kind="ref")
            if p is None or r is None:
                continue
            for cell, mv in meas[test].items():
                for a in ANGLES:
                    E, st = upper_bound(p["out"]["history"][a], r["out"]["history"][a], mv["max_C"])
                    U.append({"draw": i, "cfg": list(c), "cell": cell, "angle": a, "T_meas_C": mv["max_C"],
                              "U_J": E, "status": st})
            for a in ANGLES:                                    # the bound at 60.9 C, the largest of tests 1 to 3
                E, st = upper_bound(p["out"]["history"][a], r["out"]["history"][a], 60.9)
                U.append({"draw": i, "cfg": list(c), "cell": "60.9", "angle": a, "T_meas_C": 60.9, "U_J": E,
                          "status": st})
        res["U"] = U
        res["U_counts"] = {s: sum(1 for u in U if u["status"] == s and u["cell"] != "60.9")
                           for s in ("bound", "above", "never")}
        out["tests"][test] = res
    return out


def score_a(A):
    meas = measured()
    sc = {}
    tests = A["tests"]
    if not all(tests.get(t, {}).get("angles") for t in (1, 2, 3)):
        return {"P1": "not scored", "P2": "not scored", "P3": "not scored"}
    n_in = n_in_none = n_in_none_t1 = 0
    by_test = {}
    for t in (1, 2, 3):
        by_test[t] = {"in_band": 0, "in_band_fr4_none": 0}
        for cell, mv in meas[t].items():
            x = mv["max_C"]
            if any(tests[t]["angles"][a]["band_C"][0] <= x <= tests[t]["angles"][a]["band_C"][1] for a in ANGLES):
                n_in += 1
                by_test[t]["in_band"] += 1
            if any(tests[t]["angles"][a]["band_none_C"][0] <= x <= tests[t]["angles"][a]["band_none_C"][1]
                   for a in ANGLES):
                n_in_none += 1
                n_in_none_t1 += (t == 1)
                by_test[t]["in_band_fr4_none"] += 1
    sc["P1"] = {"in_band": n_in, "in_band_fr4_none": n_in_none, "test1_in_band_fr4_none": n_in_none_t1,
                "by_test": by_test,
                "a": n_in >= 15, "b": (8 <= n_in_none <= 12) and n_in_none_t1 == 0}
    sc["P1"]["held"] = bool(sc["P1"]["a"] and sc["P1"]["b"])
    med = {}
    for a in ANGLES:
        miss = [tests[t]["angles"][a]["nominal_central_C"] - mv["max_C"] for t in (1, 2, 3)
                for mv in meas[t].values()]
        med[a] = float(np.median(miss))
    sc["P2"] = {"median_miss_K": med, "held": all(-30.0 <= v <= -3.0 for v in med.values())}
    p3 = {}
    ok3 = True
    for t in (1, 2, 3):
        m = tests[t]["one_at_a_time_K"]
        others = sorted([v for k, v in m.items() if k != "fr4"], reverse=True)
        p3[t] = {"moves_K": m, "fr4_over_next": m["fr4"] / others[0] if others[0] > 0 else float("inf")}
        ok3 &= m["fr4"] >= 3.0 * others[0]
    sc["P3"] = {"tests": p3, "held": bool(ok3)}
    return sc


# ------------------------------------------------------------------------------------------------ Part B
def part_b():
    okB, failB = index(records("B1"))
    okF, failF = index(records("F"))
    okT, failT = {}, []
    for part in ("Tfit", "Tcap"):
        o, f = index(records(part))
        okT.update(o)
        failT += f
    meas = measured()
    draws = ["nominal"] + [d["i"] for d in IN.draws(100)]
    out = {"failed": {"B1": failB, "F": failF, "T": failT}, "tests": {},
           "stage18_median_of_medians_J": EX18_MEDIAN_OF_MEDIANS}
    for test in (4, 5, 6):
        res = {}
        # item 1: the passive runs
        runs = [r for k, r in okB.items() if k[1] == test]
        res["passive"] = {
            "n_runs": len(runs),
            "any_node_132_within_5s": any((r["out"]["nodes"][a]["t_132_s"] is not None and
                                          r["out"]["nodes"][a]["t_132_s"] <= 5.0) for r in runs for a in ANGLES),
            "earliest_132_s": min([r["out"]["nodes"][a]["t_132_s"] for r in runs for a in ANGLES
                                   if r["out"]["nodes"][a]["t_132_s"] is not None] or [None]) if runs else None}
        for trig in ("fit", "cap"):
            r = okB.get(("passive", test, "nominal", CENTRAL, trig, ""))
            if r:
                res["passive"]["nominal_central_" + trig] = {
                    "t_132_s": {a: r["out"]["nodes"][a]["t_132_s"] for a in ANGLES},
                    "max_C": {a: r["out"]["nodes"][a]["max_C"] for a in ANGLES}, "t_c8_s": r["out"]["t_c8_s"],
                    "event": r["out"]["event"], "T1max_C": r["out"]["trigger_info"]["T1max_C"]}
        dr = [r for k, r in okB.items() if k[1] == test and k[2] != "nominal" and k[3] == CENTRAL and k[4] == "fit"]
        if dr:
            res["passive"]["draws_fit_central"] = {"n": len(dr), "runaway": sum(r["out"]["event"] for r in dr)}
        cor = [r for k, r in okB.items() if k[1] == test and k[2] == "nominal"]
        res["passive"]["nominal_corners_runaway"] = {
            trig: sum(r["out"]["event"] for r in cor if r["trigger"] == trig) for trig in ("fit", "cap")}
        res["passive"]["nominal_corners_n"] = {trig: sum(1 for r in cor if r["trigger"] == trig)
                                               for trig in ("fit", "cap")}
        # item 3: the flux from the time
        flux = {}
        for i in draws:
            r = okF.get(("flux", test, i, CENTRAL, "fit", ""))
            if r is None:
                continue
            fl = r["out"]["flux"]
            per = {}
            for cell, mv in meas[test].items():
                tm = mv["time_s"]
                row = {}
                for a in ANGLES:
                    hi_t, lo_t = fl[a][str(tm - 1)], fl[a][str(tm)]   # q at t_m - 1 is the larger
                    # D250: each end keeps its own "above" (D237 (5): recorded as above the ceiling, so
                    # infinite in a median, as the thresholds' medians take it); the interval is "above"
                    # when either end is
                    q_lo = math.inf if lo_t["status"] == "above" else lo_t["q_W_m2"]
                    q_hi = math.inf if hi_t["status"] == "above" else hi_t["q_W_m2"]
                    above = math.isinf(q_lo) or math.isinf(q_hi)
                    q = math.inf if above else math.sqrt(q_lo * q_hi)
                    row[a] = {"status": "above" if above else "bracket", "q_lo_W_m2": q_lo, "q_hi_W_m2": q_hi,
                              "q_W_m2": q, "E_by_tm_J": q * A_HALF * tm, "E_tri5_J": q * A_HALF * IN.TAU_SHORT,
                              "E_tri21_J": q * A_HALF * IN.TAU_TRIGGER}
                per[cell] = row
            flux[i] = per
        joint = [i for i in flux if i != "nominal"]           # the median is over the joint draws (D237 (4), P7)
        res["flux_n_draws"] = len(joint)
        res["flux_nominal"] = "nominal" in flux
        summ = {}
        for cell, mv in meas[test].items():
            summ[cell] = {"t_m_s": mv["time_s"]}
            for a in ANGLES:
                # D250: the median is over every joint draw, a draw above the ceiling counted as infinite
                # (the median is then infinite where half or more of the draws are above); "n" counts the
                # draws whose interval is bracketed at both ends
                xs = [flux[i][cell][a] for i in joint]
                n_above = sum(1 for x in xs if x["status"] == "above")
                if xs:
                    summ[cell][a] = {k: float(np.median([x[k] for x in xs])) for k in
                                     ("q_W_m2", "q_lo_W_m2", "q_hi_W_m2", "E_by_tm_J", "E_tri5_J", "E_tri21_J")}
                    summ[cell][a]["n"] = len(xs) - n_above
                if "nominal" in flux:
                    nom = flux["nominal"][cell][a]
                    summ[cell].setdefault(a, {})["nominal_q_W_m2"] = nom["q_W_m2"]
                    summ[cell][a]["nominal_q_lo_W_m2"] = nom["q_lo_W_m2"]
                    summ[cell][a]["nominal_q_hi_W_m2"] = nom["q_hi_W_m2"]
                summ[cell].setdefault(a, {})["n_above"] = n_above
        res["flux"] = summ
        # item 2: the thresholds
        thr = {}
        for trig in ("fit", "cap"):
            for pulse in ("tri21", "tri5"):
                vals, st = {}, {}
                for i in draws:
                    r = okT.get(("threshold", test, i, CENTRAL, trig, pulse))
                    if r is None:
                        continue
                    o = r["out"]
                    st[i] = o["status"]
                    vals[i] = (0.0 if o["status"] == "zero" else
                               (float("inf") if o["status"] == "above" else
                                (o["E_J"] if o["status"] == "bracket" else None)))
                dr_v = [v for i, v in vals.items() if i != "nominal" and v is not None]
                thr[trig + "_" + pulse] = {
                    "nominal_J": vals.get("nominal"), "n_draws": len(dr_v),
                    "median_J": float(np.median(dr_v)) if dr_v else None,
                    "p2_5_J": float(np.percentile(dr_v, 2.5)) if dr_v else None,
                    "p97_5_J": float(np.percentile(dr_v, 97.5)) if dr_v else None,
                    "counts": {s: sum(1 for x in st.values() if x == s) for s in ("bracket", "zero", "above",
                                                                                 "failed")},
                    "by_draw": {str(i): v for i, v in vals.items()}}
        res["thresholds"] = thr
        # item 4: the sum over the ring of six neighbours against the ejected energy and its range (Stage 8)
        ring = {}
        for k, v in thr.items():
            x = _median_or_nominal(v)
            if x is None:
                continue
            s6 = 6.0 * x
            ring[k] = {"sum_six_J": s6, "share_of_median": s6 / E_EJ,
                       "share_of_range": [s6 / IN.E_EJECTED_RANGE_J[1], s6 / IN.E_EJECTED_RANGE_J[0]],
                       "exceeds_median": s6 > E_EJ, "exceeds_least": s6 > IN.E_EJECTED_RANGE_J[0]}
        res["ring_sum"] = ring
        out["tests"][test] = res
    return out


def _median_or_nominal(t):
    """A threshold summary's median over the draws, or the nominal draw's where no draw is recorded."""
    return t["median_J"] if t["median_J"] is not None else t["nominal_J"]


def score_b(B, fits):
    sc = {}
    tests = B["tests"]
    # P0
    p0 = {t: fits[TR.cfg_key(t, IN.CENTRAL)] for t in range(1, 7)}
    sc["P0"] = {"E_b_J": {t: v["E_b_J"] for t, v in p0.items()}, "above_cap": {t: v["above_cap"] for t, v in p0.items()},
                "held": all(p0[t]["above_cap"] == (t >= 2) for t in p0) and all(v["status"] == "fitted"
                                                                               for v in fits.values())}
    # P4
    try:
        a = not any(tests[t]["passive"]["any_node_132_within_5s"] for t in (4, 5, 6))
        f = {t: tests[t]["passive"]["nominal_central_fit"]["t_132_s"]["facing"] for t in (4, 5, 6)}
        b = all(v is not None and 8.0 <= v <= 40.0 for v in f.values())
        sc["P4"] = {"a": a, "b": b, "facing_t132_s": f, "held": bool(a and b)}
    except KeyError:
        sc["P4"] = "not scored"
    # P5
    try:
        ev_fit = {t: tests[t]["passive"]["nominal_central_fit"]["event"] for t in (4, 5, 6)}
        ev_cap = {t: tests[t]["passive"]["nominal_central_cap"]["event"] for t in (4, 5, 6)}
        sc["P5"] = {"fit": ev_fit, "cap": ev_cap, "a": sum(ev_fit.values()) >= 2, "b": not any(ev_cap.values())}
        sc["P5"]["held"] = bool(sc["P5"]["a"] and sc["P5"]["b"])
    except KeyError:
        sc["P5"] = "not scored"
    # P6 and P8
    try:
        p6, p8 = {}, {}
        ok6 = ok8 = True
        for t in (4, 5, 6):
            th = tests[t]["thresholds"]
            f21, c21 = _median_or_nominal(th["fit_tri21"]), _median_or_nominal(th["cap_tri21"])
            f5, c5 = _median_or_nominal(th["fit_tri5"]), _median_or_nominal(th["cap_tri5"])
            zero_more_than_half = th["fit_tri21"]["counts"]["zero"] > 0.5 * max(1, sum(th["fit_tri21"]["counts"].values()))
            first = zero_more_than_half or (f21 is not None and f21 < 0.8 * EX18_MEDIAN_OF_MEDIANS)
            second = c21 is not None and 1.0 * EX18_MEDIAN_OF_MEDIANS <= c21 <= 2.4 * EX18_MEDIAN_OF_MEDIANS

            def close(x5, x21):
                if x5 is None or x21 is None:
                    return False
                if x21 == 0.0:
                    return x5 == 0.0
                return abs(x5 / x21 - 1.0) <= 0.15
            third = close(f5, f21) and close(c5, c21)
            p6[t] = {"fit_tri21_J": f21, "cap_tri21_J": c21, "fit_tri5_J": f5, "cap_tri5_J": c5,
                     "ratio_fit": (f21 / EX18_MEDIAN_OF_MEDIANS) if f21 is not None else None,
                     "ratio_cap": (c21 / EX18_MEDIAN_OF_MEDIANS) if c21 is not None else None,
                     "first": bool(first), "second": bool(second), "third": bool(third)}
            ok6 &= first and second and third
            sf, scp = 6 * f21 / E_EJ, 6 * c21 / E_EJ
            p8[t] = {"share_fit": sf, "share_cap": scp, "below_one": sf < 1 and scp < 1}
            ok8 &= sf < 1 and scp < 1 and sf <= 0.4 and 0.5 <= scp <= 1.2
        sc["P6"] = {"tests": p6, "held": bool(ok6)}
        sc["P8"] = {"tests": p8, "held": bool(ok8)}
    except (KeyError, TypeError):
        sc["P6"] = sc["P8"] = "not scored"
    # P7
    try:
        n_face = n_ratio = n_away = n_heat = 0
        tot = 0
        for t in (4, 5, 6):
            for cell, s in tests[t]["flux"].items():
                tot += 1
                f, rt = s.get("facing", {}), s.get("right", {})
                if "q_W_m2" in f and 60e3 <= f["q_W_m2"] <= 200e3:
                    n_face += 1
                if "q_W_m2" in f and "q_W_m2" in rt and 1.0 <= rt["q_W_m2"] / f["q_W_m2"] <= 2.5:
                    n_ratio += 1
                # no joint draw brackets the away node (D250: the same rule, now read from the count, since
                # the median is written for every neighbour)
                if s.get("away", {}).get("n_above", 0) > 0 and s.get("away", {}).get("n", 0) == 0:
                    n_away += 1
                if ("q_W_m2" in f and 300 <= f["E_by_tm_J"] <= 1500 and 600 <= f["E_tri5_J"] <= 3000
                        and 2500 <= f["E_tri21_J"] <= 12000):
                    n_heat += 1
        sc["P7"] = {"facing_in_range": n_face, "ratio_in_range": n_ratio, "away_none": n_away,
                    "heat_in_range": n_heat, "of": tot,
                    "held": bool(tot == 18 and n_face >= 15 and n_ratio >= 15 and n_away == 18 and n_heat >= 15)}
    except KeyError:
        sc["P7"] = "not scored"
    return sc


# ------------------------------------------------------------------------------------------------ Part C
def stage18():
    d = json.load(open(os.path.join(RES, "stage18_partB.json")))
    fits = {}
    for x in d["draws"]:
        f = x["fit"]
        if f.get("mu") is not None and f.get("sigma") is not None:
            fits[x["i"]] = (f["mu"], f["sigma"])
    central = (d["item1"]["mu_star"], d["item1"]["sigma_star"])
    rep = d["replicates"]
    return fits, central, list(zip(rep["draw"], rep["mu"], rep["sigma"]))


def p_exceed(E, mu, sigma):
    """P(D >= E) for D log-normal (mu, sigma); 1 at E = 0, 0 at E infinite."""
    if E is None:
        return None
    if E <= 0.0:
        return 1.0
    if math.isinf(E):
        return 0.0
    if sigma <= 0.0:
        return 1.0 if math.exp(mu) >= E else 0.0
    return float(norm.sf((math.log(E) - mu) / sigma))


def p_at_most(E, mu, sigma):
    """P(D <= E) for D log-normal (mu, sigma), computed directly (1 - P(D >= E) loses every digit below 1e-16)."""
    if E is None:
        return None
    if E <= 0.0:
        return 0.0
    if math.isinf(E):
        return 1.0
    if sigma <= 0.0:
        return 1.0 if math.exp(mu) <= E else 0.0
    return float(norm.cdf((math.log(E) - mu) / sigma))


def part_c(A, B):
    fits18, central, reps = stage18()
    out = {"stage18_central": {"median_J": math.exp(central[0]), "sigma": central[1]}}
    for trig in ("fit", "cap"):
        rows = []
        by_test = {t: B["tests"][t]["thresholds"][trig + "_tri21"]["by_draw"] for t in (4, 5, 6)}
        draws = [i for i in fits18 if all(str(i) in by_test[t] and by_test[t][str(i)] is not None
                                          for t in (4, 5, 6))]
        for i in draws:
            mu, s = fits18[i]
            p = {t: p_exceed(by_test[t][str(i)], mu, s) for t in (4, 5, 6)}
            rows.append({"draw": i, "p": p, "one": float(np.mean(list(p.values()))),
                         "six_same": float(np.mean(list(p.values()))),
                         "six_indep": float(np.mean([v ** 6 for v in p.values()])),
                         "eighteen_indep": float(np.prod([v ** 6 for v in p.values()])),
                         "eighteen_same": float(min(p.values()))})
        res = {"n_draws": len(rows)}
        if rows:
            for k in ("one", "six_same", "six_indep", "eighteen_indep", "eighteen_same"):
                res[k] = float(np.mean([r[k] for r in rows]))
            vals = {k: [] for k in ("one", "six_same", "six_indep", "eighteen_indep", "eighteen_same")}
            for j, mu, s in reps:                               # each replicate: a joint draw with its mu and sigma
                if j in draws:
                    p = [p_exceed(by_test[t][str(j)], mu, s) for t in (4, 5, 6)]
                    vals["one"].append(float(np.mean(p)))
                    vals["six_same"].append(float(np.mean(p)))
                    vals["six_indep"].append(float(np.mean([v ** 6 for v in p])))
                    vals["eighteen_indep"].append(float(np.prod([v ** 6 for v in p])))
                    vals["eighteen_same"].append(float(min(p)))
            for k, v in vals.items():
                res[k + "_interval"] = ([float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
                                        if v else None)
            res["n_replicates_used"] = len(vals["one"])
        else:                                                   # the nominal draw at Stage 18's central values
            p = {t: p_exceed(B["tests"][t]["thresholds"][trig + "_tri21"]["nominal_J"], *central) for t in (4, 5, 6)}
            if all(v is not None for v in p.values()):
                res.update({"nominal_only": True, "p": p, "one": float(np.mean(list(p.values()))),
                            "six_same": float(np.mean(list(p.values()))),
                            "six_indep": float(np.mean([v ** 6 for v in p.values()])),
                            "eighteen_indep": float(np.prod([v ** 6 for v in p.values()])),
                            "eighteen_same": float(min(p.values()))})
        out["ruptured_" + trig] = res
    # P10: unruptured, the bound at 60.9 C
    U = [u for t in (1, 2, 3) for u in A["tests"][t].get("U", [])]
    u609 = {}
    for u in U:
        if u["cell"] == "60.9" and tuple(u["cfg"]) == CENTRAL:
            u609[u["draw"]] = max(u609.get(u["draw"], 0.0), u["U_J"] or 0.0)
    rows = []
    for i, Ub in u609.items():
        if i == "nominal":
            continue
        if i in fits18:
            rows.append(p_at_most(Ub, *fits18[i]))
    nominal = p_at_most(u609["nominal"], *central) if "nominal" in u609 else None
    allU = [u["U_J"] for u in U if u["cell"] != "60.9" and u["U_J"] is not None]
    rv = [p_at_most(u609[j], mu, s) for j, mu, s in reps if j in u609]
    out["unruptured"] = {"p_stays_below_60_9": float(np.mean(rows)) if rows else nominal, "n_draws": len(rows),
                         "p_stays_below_60_9_interval": ([float(np.percentile(rv, 2.5)), float(np.percentile(rv, 97.5))]
                                                         if rv else None), "n_replicates_used": len(rv),
                         "nominal": nominal, "U_60_9_nominal_J": u609.get("nominal"),
                         "U_largest_J": max(allU) if allU else None,
                         "U_median_J": float(np.median(allU)) if allU else None}
    # item 2: the delivered heat by case
    case = {"two_cell_stage18": {"median_J": math.exp(central[0]), "share": math.exp(central[0]) / E_EJ}}
    if allU:
        case["unruptured_upper_bound"] = {"largest_J": max(allU), "median_J": float(np.median(allU)),
                                          "largest_share": max(allU) / E_EJ}
    for trig in ("fit", "cap"):
        v = [_median_or_nominal(B["tests"][t]["thresholds"][trig + "_tri21"]) for t in (4, 5, 6)]
        if all(x is not None for x in v):
            case["ruptured_lower_bound_" + trig] = {"by_test_J": v, "shares": [x / E_EJ for x in v]}
    fl = [B["tests"][t]["flux"][c]["facing"] for t in (4, 5, 6) for c in B["tests"][t]["flux"]
          if "q_W_m2" in B["tests"][t]["flux"][c].get("facing", {})]
    if fl:
        case["ruptured_flux_from_time"] = {k: [float(min(x[k] for x in fl)), float(max(x[k] for x in fl))]
                                           for k in ("q_W_m2", "E_by_tm_J", "E_tri5_J", "E_tri21_J")}
    out["by_case"] = case
    return out


def score_c(C, A):
    sc = {}
    try:
        f, c = C["ruptured_fit"], C["ruptured_cap"]
        sc["P9"] = {"fit_one": f["one"], "cap_one": c["one"], "cap_six_same": c["six_same"],
                    "cap_six_indep": c["six_indep"], "cap_eighteen_indep": c["eighteen_indep"],
                    "held": bool(f["one"] >= 0.5 and c["one"] <= 0.2 and c["six_same"] <= 0.2
                                 and c["six_indep"] < 1e-4 and c["eighteen_indep"] < 1e-12)}
    except KeyError:
        sc["P9"] = "not scored"
    u = C["unruptured"]
    if u["p_stays_below_60_9"] is not None and u["U_largest_J"] is not None:
        sc["P10"] = {"p": u["p_stays_below_60_9"], "U_largest_J": u["U_largest_J"],
                     "held": bool(u["p_stays_below_60_9"] <= 0.05 and 500.0 <= u["U_largest_J"] <= 5000.0)}
    else:
        sc["P10"] = "not scored"
    return sc


def score_11_12(A, B):
    sc = {}
    ft = B["failed"]
    thr_bad = sum(B["tests"][t]["thresholds"][k]["counts"]["above"] + B["tests"][t]["thresholds"][k]["counts"]["failed"]
                  for t in (4, 5, 6) for k in B["tests"][t]["thresholds"])
    flux_face_right_ok = all("q_W_m2" in B["tests"][t]["flux"][c].get(a, {}) and
                             B["tests"][t]["flux"][c][a].get("n_above", 0) == 0
                             for t in (4, 5, 6) for c in B["tests"][t]["flux"] for a in ("facing", "right"))
    away_all_above = all(B["tests"][t]["flux"][c].get("away", {}).get("n", 0) == 0        # D250: as before
                         for t in (4, 5, 6) for c in B["tests"][t]["flux"])
    uchk = os.path.join(RES, "stage19_ucheck.json")
    ucheck = json.load(open(uchk)) if os.path.exists(uchk) else None
    u_ok = ucheck is not None and all(abs(x["max_C"] - x["T_meas_C"]) <= 1.0 for x in ucheck["checks"])
    sc["P11"] = {"threshold_above_or_failed": thr_bad, "failed_records": {k: len(v) for k, v in ft.items()},
                 "flux_facing_right_all_bracket": flux_face_right_ok, "flux_away_all_above": away_all_above,
                 "ucheck_within_1K": u_ok if ucheck else None,
                 "held": bool(thr_bad == 0 and flux_face_right_ok and away_all_above and u_ok
                              and not any(ft.values()))}
    p = os.path.join(RES, "stage19_check3d.json")
    if os.path.exists(p):
        d = json.load(open(p))
        if all(k in d for k in ("3D1", "3D2", "3D3")):
            d1 = d["3D1"]["difference_section_less_resolved_K"]
            d2 = d["3D2"]["difference_section_less_resolved_K"]
            same = (d["3D3"]["section"]["t_c8_s"] is None) == (d["3D3"]["resolved"]["t_c8_s"] is None)
            a = all(abs(v) <= 5.0 for v in d1.values())
            b = 0.0 <= d2["facing"] <= 10.0
            sc["P12"] = {"3D1_K": d1, "3D2_K": d2, "3D3_same_C8": same, "a": a, "b": b,
                         "held": bool(a and b and same)}
        else:
            sc["P12"] = "not scored"
    else:
        sc["P12"] = "not scored"
    return sc


def main():
    fits = TR.load()
    A = part_a()
    B = part_b()
    C = part_c(A, B)
    sc = {}
    sc.update(score_b(B, fits))
    sc.update(score_a(A))
    sc.update(score_c(C, A))
    sc.update(score_11_12(A, B))
    order = ["P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10", "P11", "P12"]
    card = {k: sc.get(k, "not scored") for k in order}
    held = [k for k in order if isinstance(card[k], dict) and card[k]["held"]]
    failed = [k for k in order if isinstance(card[k], dict) and not card[k]["held"]]
    nots = [k for k in order if not isinstance(card[k], dict)]
    summary = {"held": held, "failed": failed, "not_scored": nots}
    for name, obj in (("stage19_partA.json", A), ("stage19_partB.json", B), ("stage19_partC.json", C),
                      ("stage19_scorecard.json", {"predictions": card, "summary": summary})):
        with open(os.path.join(RES, name), "w") as fh:
            json.dump(obj, fh, indent=1, default=float)
            fh.write("\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
