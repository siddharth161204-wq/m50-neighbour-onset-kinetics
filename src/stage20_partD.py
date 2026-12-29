"""Stage 20 (Brief 46), Part D from the run records (DECISIONS D259 (2), (3)): the thresholds by footprint, pulse and
clock, and their ratios. Stage 19's own searches give C8 on the facing half at 5 and 21.39 s over the draws. No run is
made here. Writes results/stage20_partD.json.
Usage: python3 src/stage20_partD.py
"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_run as RUN                  # noqa: E402
import stage20_run3d as R3                 # noqa: E402

RES = os.path.join(HERE, "..", "results")
TOL_3D = 0.15


def stage19():
    out = {}
    for p in glob.glob(os.path.join(RUN.R19.RUNS, "Tfit", "w*.jsonl")):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                if r["test"] == 4:
                    out[(str(r["draw"]["i"]), {"tri5": "p5", "tri21": "p21"}[r["pulse"]])] = r["out"]
    return out


def stage19_medians():
    """Stage 19's thresholds within 900 s, fitted trigger, 5 s pulse: each test's median over the joint draws."""
    E = {4: [], 5: [], 6: []}
    for p in glob.glob(os.path.join(RUN.R19.RUNS, "Tfit", "w*.jsonl")):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                if r["pulse"] == "tri5" and r["draw"]["i"] != "nominal":
                    E[r["test"]].append(mid(r["out"]))
    return {str(t): float(np.median(v)) for t, v in E.items()}


def mid(o):
    """A threshold's value: the bracket's middle; 0 where the model runs away with no delivery; None otherwise."""
    if o is None:
        return None
    if o["status"] == "zero":
        return 0.0
    return 0.5 * (o["lo_J"] + o["hi_J"]) if o["status"] == "bracket" else None


def med(x):
    y = [v for v in x if v is not None]
    return {"n": len(x), "without_result": len(x) - len(y), "median": float(np.median(y)) if y else None,
            "min": float(min(y)) if y else None, "max": float(max(y)) if y else None}


def ratio(a, b):
    return None if a is None or b is None or b == 0 else a / b


def main():
    D, S = RUN.recorded("D"), stage19()
    out = {"nominal": {}, "draws": {}, "ratios": {}, "against_3d": {}, "three_d": {}, "searches": {},
           "stage19_median_J": stage19_medians()}
    get = lambda test, d, fp, p, ck, trig="fit", ring=True: (D.get("D|%d|%s|%s|%s|%s|%s|%s" % (
        test, d, fp, p, ck, trig, ring)) or {}).get("out")
    T = lambda d, fp, p, ck: mid(get(4, d, fp, p, ck, RUN.TRIG[ck])) if not (ck == "C8" and fp == "half" and p != "p1" and d != "nominal") \
        else mid(S.get((str(d), p)))
    for test in (4, 5, 6):
        for trig in ("fit", "cap"):
            for fp in ("half", "sixth"):
                for p in RUN.PULSES:
                    for ck in ("C8", "C1", "C4"):
                        o = get(test, "nominal", fp, p, ck, trig)
                        out["nominal"]["%d|%s|%s|%s|%s" % (test, trig, fp, p, ck)] = {"E_J": mid(o), "status": (o or {}).get("status")}
    draws = sorted({r["draw"]["i"] for r in D.values() if r["draw"]["i"] != "nominal"})
    for fp in ("half", "sixth"):
        for p in RUN.PULSES:
            for ck in ("C8", "C1", "C4"):
                out["draws"]["%s|%s|%s" % (fp, p, ck)] = med([T(d, fp, p, ck) for d in draws])
    for ck in ("C8", "C1", "C4"):
        for p in RUN.PULSES:
            x = [ratio(T(d, "sixth", p, ck), T(d, "half", p, ck)) for d in draws]
            out["ratios"]["sixth_over_half|%s|%s" % (p, ck)] = dict(med(x), nominal=ratio(T("nominal", "sixth", p, ck),
                                                                                          T("nominal", "half", p, ck)))
        for a, b in (("p1", "p5"), ("p1", "p21"), ("p5", "p21")):
            for fp in ("half", "sixth"):
                x = [ratio(T(d, fp, a, ck), T(d, fp, b, ck)) for d in draws]
                out["ratios"]["%s_over_%s|%s|%s" % (a, b, fp, ck)] = dict(med(x), nominal=ratio(T("nominal", fp, a, ck),
                                                                                              T("nominal", fp, b, ck)))
    three = {r["id"]: r["out"] for r in R3.lines("w*.jsonl")}
    for ck in ("C8", "C1", "C4"):
        for p in RUN.PULSES:
            E = {fp: (three.get("%s|%s|%s" % (fp, p, ck)) or {}).get("E_J") for fp in ("half", "sixth", "half_low", "sixth_low")}
            out["three_d"]["%s|%s" % (p, ck)] = {"E_J": E, "over_half": {fp: ratio(v, E["half"]) for fp, v in E.items()}}
            for fp in ("half", "sixth"):
                s = mid(get(4, "nominal", fp, p, ck, RUN.TRIG[ck], False))
                r = ratio(s, E[fp])
                out["against_3d"]["%s|%s|%s" % (fp, p, ck)] = {
                    "section_J": s, "three_d_J": E[fp], "section_over_three_d": r,
                    "section_used": None if r is None or ck != "C8" else abs(r - 1.0) <= TOL_3D}
    bad = [r["id"] for r in D.values() if r["status"] != "ok" or r["out"].get("status") not in ("bracket", "zero")]
    bad3 = [k for k, o in three.items() if o.get("status") != "bracket"]
    out["searches"] = {"section": len(D), "section_without_result": bad, "three_d": len(three), "three_d_without_result": bad3,
                       "draws": len(draws)}
    with open(os.path.join(RES, "stage20_partD.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")


if __name__ == "__main__":
    main()
