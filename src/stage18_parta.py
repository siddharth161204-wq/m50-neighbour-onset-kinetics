"""Stage 18, Part A: what the searches over the joint draws give before any fit.

Definitions: predictions_stage18.md, "How each statistic is computed", Part A; DECISIONS.md D221 (1), D223.
This module makes no run of a model. It reads the searches' records (stage18_run.searches) and the archive's
table of the sixteen tests (results/stage18_records.json).

Item 1. For each test, over the joint draws: the median and the 2.5 and 97.5 percentiles of the thresholds'
midpoints, a threshold of zero entering as 0 J and one above the ceiling as infinite, a failed search left out and
counted. For a test that propagated, the same of its need over the draws at which the search ended with a need's
bracket, its own or the threshold's, how often that bracket is the threshold's, and the count of every other ending.

Item 2. The archive's three-dimensional value over the cross-section's at the nominal draw: for the need where the
test propagated and the archive holds a three-dimensional need, for the threshold where it holds only a
three-dimensional threshold, and none where it holds neither.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

INF = math.inf
LEVELS = (2.5, 97.5)
OTHER_ENDINGS = ("zero", "above", "failed", "not_monotone", "unfinished")


def percentile(values, q):
    """The q-th percentile of the values by the linear rule: the value at position (n - 1) q / 100 of the sorted
    values, the two neighbours joined by a line. Where the upper neighbour is infinite and the position lies above
    the lower one, the percentile is infinite. None of no values."""
    v = sorted(float(x) for x in values)
    if not v:
        return None
    h = (len(v) - 1) * q / 100.0
    k = int(math.floor(h))
    f = h - k
    if f == 0.0:
        return v[k]
    if v[k + 1] == INF:
        return INF
    return v[k] + f * (v[k + 1] - v[k])


def draws(S, order, n):
    """The searches of the first n joint draws, [{test: record}], from the records keyed (joint draw, test). A
    joint draw one of whose searches is not recorded is an error (KeyError), never passed over."""
    return [{t: S[(i, t)] for t in order} for i in range(n)]


def _summary(values):
    if not values:
        return {"median_J": None, "lo_J": None, "hi_J": None}
    return {"median_J": percentile(values, 50.0), "lo_J": percentile(values, LEVELS[0]),
            "hi_J": percentile(values, LEVELS[1])}


def item1(D, order):
    """Part A item 1 over the joint draws D (as `draws` gives them): {"draws", "tests": {test: {"propagated",
    "threshold": {"n", "failed", "zero", "above", "median_J", "lo_J", "hi_J"}, "need": None or {"n", "median_J",
    "lo_J", "hi_J", "at_threshold", "fraction", "other": {ending: count}}}}}."""
    out = {"draws": len(D), "tests": {}}
    for t in order:
        recs = [d[t] for d in D]
        thr, count = [], {"failed": 0, "zero": 0, "above": 0}
        for r in recs:
            st = r["threshold"]["status"]
            if st == "bracket":
                thr.append(float(r["threshold"]["E_J"]))
            elif st == "zero":
                thr.append(0.0)
                count["zero"] += 1
            elif st == "above":
                thr.append(INF)
                count["above"] += 1
            elif st == "failed":
                count["failed"] += 1
            else:
                raise ValueError("unknown end of a threshold's search: %r" % st)
        propagated = bool(recs[0]["propagated"]) if recs else None
        if any(bool(r["propagated"]) != propagated for r in recs):
            raise ValueError("%s is recorded as propagated at one draw and not at another" % t)
        need = None
        if propagated:
            vals, at, other = [], 0, {k: 0 for k in OTHER_ENDINGS}
            for r in recs:
                st = r["need"]["status"]
                if st == "bracket":
                    vals.append(float(r["need"]["E_J"]))
                    at += bool(r["need"]["at_threshold"])
                elif st in other:
                    other[st] += 1
                else:
                    raise ValueError("unknown end of a need's search: %r" % st)
            need = dict(_summary(vals), n=len(vals), at_threshold=at,
                        fraction=(at / len(vals)) if vals else None, other=other)
        out["tests"][t] = {"propagated": propagated, "threshold": dict(_summary(thr), n=len(thr), **count),
                           "need": need}
    return out


def item2(archive, nominal, order):
    """Part A item 2: {"tests": {test: {"of", "ratio", "d3_J", "xs_J"}}, "with_a_ratio", "without"}. archive: the
    tests of results/stage18_records.json; nominal: each test's search at the nominal draw."""
    out = {"tests": {}, "with_a_ratio": [], "without": []}
    for t in order:
        a, rec = archive[t], nominal[t]
        r = {"of": None, "ratio": None, "d3_J": None, "xs_J": None}
        if a["propagated"] and a["d3_need"] is not None:
            r = {"of": "need", "d3_J": float(a["d3_need"]["E_J"]), "xs_J": float(rec["need"]["E_J"])}
        elif a["d3_threshold"] is not None:
            r = {"of": "threshold", "d3_J": float(a["d3_threshold"]["E_J"]), "xs_J": float(rec["threshold"]["E_J"])}
        if r["of"] is not None:
            r["ratio"] = r["d3_J"] / r["xs_J"]
        out["tests"][t] = r
        out["with_a_ratio" if r["ratio"] is not None else "without"].append(t)
    return out


def read_archive(path=None):
    """The archive's table of the sixteen tests."""
    path = path or os.path.join(os.path.dirname(HERE), "results", "stage18_records.json")
    return json.load(open(path))["tests"]
