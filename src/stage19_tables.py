#!/usr/bin/env python3
"""Stage 19's two tables, written from the results files alone into results/stage19_tables.md (Brief 40):
  Part A item 1: for each of tests 1 to 3 and each angle, the passive maximum at the nominal draw and the central
  configuration, its least and largest over the joint draws (central configuration), the least and largest move of
  the 24 corners at the nominal draw, the band of P1 and the band with FR4 "none", beside the test's six measured
  maxima;
  Part C item 2: the heat delivered to one neighbour by case, in joules and as a share of the median ejected energy
  of Stage 8's calorimetry: the two-cell tests as Stage 18 read them, the upper bound on an unruptured neighbour, the
  threshold at the gap as the lower bound on a ruptured trigger's neighbour, and the flux from the time.
Run: python3 src/stage19_tables.py
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage19_inputs as IN                # noqa: E402

RES = os.path.join(os.path.dirname(HERE), "results")
ANGLE = {"facing": "facing", "right": "90 degrees", "away": "away"}


def _f(x, nd=1):
    if x is None:
        return "none"
    if isinstance(x, float) and math.isinf(x):
        return "above the search"
    return "{:,.{}f}".format(x, nd)


def table_a(A):
    meas = IN.tests()
    out = ["| Test | Angle | Nominal, central (C) | Joint draws, least to largest (C) | Corners' moves (K) | Band (C) | "
           "Band, FR4 none (C) | Measured (C) |", "|---|---|---|---|---|---|---|---|"]
    for t in ("1", "2", "3"):
        ang = A["tests"][t].get("angles", {})
        m = ", ".join(_f(v["max_C"]) for v in sorted(meas[int(t)]["neighbours"].values(), key=lambda v: v["max_C"]))
        for a, lab in ANGLE.items():
            v = ang.get(a)
            if v is None:
                continue
            out.append("| %s | %s | %s | %s to %s | %s to %s | %s to %s | %s to %s | %s |" % (
                t, lab, _f(v["nominal_central_C"]), _f(v["draws_min_C"]), _f(v["draws_max_C"]), _f(v["shift_min_K"]),
                _f(v["shift_max_K"]), _f(v["band_C"][0]), _f(v["band_C"][1]), _f(v["band_none_C"][0]),
                _f(v["band_none_C"][1]), m if a == "facing" else ""))
    return "\n".join(out)


VALUES = {}


def table_c(C):
    e = IN.E_EJECTED_MEDIAN_J
    case = C.get("by_case", {})
    out = ["| Case | Heat delivered to one neighbour (J) | Share of the median ejected energy | Reads as |",
           "|---|---|---|---|"]
    s = C.get("stage18_central")
    if s:
        lo, hi = s["median_J"] * math.exp(-1.96 * s["sigma"]), s["median_J"] * math.exp(1.96 * s["sigma"])
        VALUES["stage18"] = {"median_J": s["median_J"], "range_95_J": [lo, hi],
                             "shares": [s["median_J"] / e, lo / e, hi / e]}
        out.append("| Two touching cells, Stage 18 (median; 95 %% of its log-normal) | %s (%s to %s) | %s (%s to %s) "
                   "| a distribution |" % (_f(s["median_J"]), _f(lo), _f(hi), _f(s["median_J"] / e, 4), _f(lo / e, 4),
                                           _f(hi / e, 4)))
    u = case.get("unruptured_upper_bound")
    if u:
        VALUES["unruptured_shares"] = [u["largest_J"] / e, u["median_J"] / e]
        out.append("| Unruptured trigger, 3 mm gap, tests 1 to 3: largest; median | %s; %s | %s; %s | upper bounds |"
                   % (_f(u["largest_J"]), _f(u["median_J"]), _f(u["largest_J"] / e, 4), _f(u["median_J"] / e, 4)))
    for trig, lab in (("fit", "fitted"), ("cap", "capped")):
        r = case.get("ruptured_lower_bound_" + trig)
        if r:
            VALUES["ruptured_" + trig] = {"by_test_J": r["by_test_J"], "shares": r["shares"]}
            out.append("| Ruptured trigger (%s), 3 mm gap, tests 4, 5, 6: threshold, 21.39 s pulse | %s | %s | "
                       "lower bounds |" % (lab, "; ".join(_f(x) for x in r["by_test_J"]),
                                           "; ".join(_f(x, 4) for x in r["shares"])))
    fl = case.get("ruptured_flux_from_time")
    if fl:
        VALUES["flux_shares"] = {k: [fl[k][0] / e, fl[k][1] / e] for k in ("E_by_tm_J", "E_tri5_J", "E_tri21_J")}
        for k, lab in (("E_by_tm_J", "by the measured time"), ("E_tri5_J", "by the end of a 5 s pulse"),
                       ("E_tri21_J", "by the end of a 21.39 s pulse")):
            out.append("| Ruptured trigger, flux from the time at the facing node, %s | %s to %s | %s to %s | the can "
                       "read, or an upper bound if the tip read the gas |" % (lab, _f(fl[k][0]), _f(fl[k][1]),
                                                                              _f(fl[k][0] / e, 4), _f(fl[k][1] / e, 4)))
    return "\n".join(out)


def text_values(A, B):
    """Values the README and the note print in other units or as counts, each computed here from Parts A and B
    (D250): the medians over the draws of the flux from the time in kW/m2 at the facing node, its ratio at 90 degrees,
    the away node's in MW/m2 where every draw brings it, the neighbours by the away node's state, and the cases of
    Part A item 3 per test."""
    out = {"flux_facing_kW_m2": [], "ratio_right_over_facing": [], "flux_away_MW_m2_where_every_draw": [],
           "away_neighbours": {"no_draw_reaches": 0, "some_draws_reach": 0, "every_draw_reaches": 0}}
    for t in ("4", "5", "6"):
        for c, s in B["tests"][t]["flux"].items():
            out["flux_facing_kW_m2"].append(s["facing"]["q_W_m2"] / 1e3)
            out["ratio_right_over_facing"].append(s["right"]["q_W_m2"] / s["facing"]["q_W_m2"])
            a = s["away"]
            if a.get("n", 0) == 0:
                out["away_neighbours"]["no_draw_reaches"] += 1
            elif a["n_above"] > 0:
                out["away_neighbours"]["some_draws_reach"] += 1
            else:
                out["away_neighbours"]["every_draw_reaches"] += 1
                out["flux_away_MW_m2_where_every_draw"].append(a["q_W_m2"] / 1e6)
    for k in ("flux_facing_kW_m2", "ratio_right_over_facing", "flux_away_MW_m2_where_every_draw"):
        v = out[k]
        out[k] = [min(v), max(v)] if v else None
    out["U_cases_per_test"] = {t: sum(A["tests"][t]["U_counts"].values()) for t in ("1", "2", "3")}
    return out


def main():
    A = json.load(open(os.path.join(RES, "stage19_partA.json")))
    C = json.load(open(os.path.join(RES, "stage19_partC.json")))
    VALUES["text"] = text_values(A, json.load(open(os.path.join(RES, "stage19_partB.json"))))
    text = ("# Stage 19's tables (src/stage19_tables.py, from the results files)\n\n## Part A item 1: the passive "
            "maximum, tests 1 to 3\n\n" + table_a(A) + "\n\n## Part C item 2: the delivered heat by case\n\n"
            + table_c(C) + "\n")
    with open(os.path.join(RES, "stage19_tables.md"), "w") as fh:
        fh.write(text)
    with open(os.path.join(RES, "stage19_tables.json"), "w") as fh:
        json.dump({"what": "the values of Part C item 2's table that the results files do not hold as written, "
                           "and under text the values the texts print in other units or as counts (D250), "
                           "computed by src/stage19_tables.py", "values": VALUES}, fh, indent=1)
        fh.write("\n")
    print(text)


if __name__ == "__main__":
    main()
