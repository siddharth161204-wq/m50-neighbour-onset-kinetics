"""Stage 20 (Brief 46), Part F: the synthesis' table filled by the rule of DECISIONS D259 (1), fixed before the
predictions, and the delivered heat by case as Stage 19's Part C item 2 had it with this stage's lines. No run is made.
Writes results/stage20_synthesis.json.
Usage: python3 src/stage20_synthesis.py
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
LEAST, MEDIAN, E_AVAIL = 64159.77, 76741.25, 225837.78
P_SLOW, P_FAST = MEDIAN / 21.3865, MEDIAN / 1.131
SAY = ("consistent", "inconsistent", "silent")


def load(n):
    return json.load(open(os.path.join(RES, n)))


def rule(yes, no):
    return "inconsistent" if no else "consistent" if yes else "silent"


def table():
    B, C, D, H = (load("stage20_%s.json" % n) for n in ("partB", "partC", "partD", "histories"))
    ok = [k for k, v in B["needs"].items() if v["confirmed"]]
    need = {ck: float(np.median([v for v in (B["needs"][k]["clock"][ck]["nominal_at_peak"]["J"]["median"] for k in ok)
                                 if v is not None])) for ck in ("C8", "C4")}
    T = C["by_time"]["median_confirmed_peak_s"]
    thr = float(np.median(list(D["stage19_median_J"].values())))      # the three tests' medians over the draws
    cell = {}

    def put(row, col, verdict, **why):
        cell["%s|%s" % (row, col)] = dict(verdict=verdict, **why)
    # L1: Stage 19's fluxes from the time, the least over the facing half's two nodes, at the nominal draw
    n = sum(1 for v in B["clocks"].values() if min([x for x in (v["node"][a]["late"]["nominal"]["q_kW_m2"]["median"]
                                                    for a in ("facing", "right")) if x is not None] or [1e9]) <= 1000.0)
    for r in ("R1", "R2"):
        put(r, "L1", rule(n >= 14, n < 9), neighbours=n)
    put("R3", "L1", "silent")
    # L2
    for r, end in (("R1", "early"), ("R2", "early_event")):
        t = {k: min([x for x in ((B["clocks"][k]["node"][a][end]["nominal"].get("C8") or {}).get("median") for a in
                                 ("facing", "right")) if x is not None] or [float("inf")]) for k in ok}
        hit = sum(t[k] <= B["clocks"][k]["t_peak_s"] + 1 for k in ok)
        put(r, "L2", rule(2 * hit >= len(ok), hit == 0), by_the_peak=hit, of=len(ok),
            soonest_s=min(t.values()) if min(t.values()) < 1e9 else None)
    v = [h["verdict"] if h["peak"]["confirmed"] else "not determinable" for h in H.values() if h["cell"] != 1]   # D254
    two, one = v.count("two events"), v.count("one event")
    put("R3", "L2", "silent" if two + one < 6 else rule(2 * two >= two + one, 2 * one >= two + one and 2 * two < two + one),
        two_events=two, one_event=one, not_determinable=v.count("not determinable"))
    # L3 and L4
    for r, E, t in (("R1", need["C8"], T), ("R2", need["C4"], T), ("R3", thr, 110.0)):
        put(r, "L3", rule(6 * E <= LEAST, 6 * E > E_AVAIL), one_J=E, six_J=6 * E)
        put(r, "L4", rule(6 * E / t <= P_SLOW, 6 * E / t > P_FAST), power_W=6 * E / t, over_s=t)
        b = C["by_time"]["%g" % t]
        put(r, "L5", rule(E <= b["one_neighbour_J"]["95"], E > b["ring_on_one_all_solids_and_burning_J"]["100"]), need_J=E,
            balance_95_J=b["one_neighbour_J"]["95"], bound_J=b["ring_on_one_all_solids_and_burning_J"]["100"])
    # L6, test 4 at the nominal draw, where the three-dimensional cell is
    for r, ck in (("R1", "C8"), ("R2", "C4"), ("R3", "C8")):
        half, sixth = (D["nominal"]["4|%s|%s|p5|%s" % ("cap" if ck == "C4" else "fit", f, ck)]["E_J"] for f in ("half", "sixth"))
        t3 = D["three_d"]["p5|%s" % ck]["over_half"]
        if ck == "C8" and D["against_3d"]["sixth|p5|C8"]["section_used"] is False:
            sixth = half * t3["sixth"]
        E = {"half": half, "sixth": sixth, "half_low": half * t3["half_low"] if t3["half_low"] else None,
             "sixth_low": half * t3["sixth_low"] if t3["sixth_low"] else None}
        e = min(x for x in E.values() if x is not None)
        put(r, "L6", rule(6 * e <= LEAST, 6 * e > E_AVAIL), thresholds_J=E, six_least_J=6 * e)
    return cell, need, thr


def main():
    cell, need, thr = table()
    refuted = {r: [k.split("|")[1] for k, v in cell.items() if k.startswith(r) and v["verdict"] == "inconsistent"] for r in
               ("R1", "R2", "R3")}
    out = {"table": cell, "refuted_by": refuted, "median_need_J": need, "threshold_900_s_J": thr}
    with open(os.path.join(RES, "stage20_synthesis.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for r in ("R1", "R2", "R3"):
        print(r, [cell["%s|L%d" % (r, i)]["verdict"] for i in range(1, 7)])


if __name__ == "__main__":
    main()
