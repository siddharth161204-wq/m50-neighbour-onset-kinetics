"""Stage 18, Part A0 items 1, 3, 4 and 5 (Brief 37; DECISIONS.md D211): what the records hold, the one search at
the nominal draw beside the archive, its costs, and the number of joint draws by the brief's rule.

  records   A0.1. For each of the sixteen tests, from the archive's own files and with no run: the cross-section's
            threshold (Stage 15 A2) and need (Stage 15 A2 at the measured times, by Stage 9's rule for f_t read on
            C8, D174 (5)) under the 21.39 s pulse and under constant power over 240 s, the three-dimensional
            thresholds (Stage 15 B1, step 16 T, Stage 17 A0) and needs (step 16); and Stage 17's thresholds at its
            draws in M50_PT_Exp4 and M50_ST_Exp3, with which of them Stage 18 takes without a run.
            results/stage18_records.json and results/stage18_records.csv
  nominal   A0.3 to A0.5. The sixteen searches at the nominal draw (results/stage18_runs/a0/, made by
            `stage18_run.py nominal`) beside the archive: the threshold's bracket and its runs one by one; the need
            by step 16's rule against every run of the archive's search, which went by another rule; each search's
            cost from the run log; and n by the rule. results/stage18_a0_nominal.json, results/stage18_a0_costs.json

The need's two rules report different things. The archive's (D174 (5)) reports an energy whose C8 falls within 10 s
of the measured time on either side, or, where its width ended the search first, the upper end of its last bracket.
Step 16's (D190 (1)) reports the bracket of the lowest energy whose C8 comes no later than the measured time plus
10 s. The two agree when the runs of both searches, put together, fall in order and no run of the archive
contradicts the bracket (`compare_need`); the archive's reported energy may then lie above the bracket's upper end by
as much as the band of energies whose C8 falls within 10 s of the measured time is wide.

Usage:
  python3 src/stage18_a0.py records
  python3 src/stage18_a0.py nominal
"""
import argparse
import csv
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage15_inputs as IN15              # noqa: E402
import stage17_models as MD                # noqa: E402
import stage17_run as RUN17                # noqa: E402
import stage18_run as RUN                  # noqa: E402
import stage18_search as SR                # noqa: E402

RES = os.path.join(os.path.dirname(HERE), "results")
OUT_RECORDS = os.path.join(RES, "stage18_records.json")
OUT_RECORDS_CSV = os.path.join(RES, "stage18_records.csv")
OUT_NOMINAL = os.path.join(RES, "stage18_a0_nominal.json")
OUT_COSTS = os.path.join(RES, "stage18_a0_costs.json")
PULSE, CON240 = "21.39 s pulse", "240 s constant power"
SIZES = (200, 100, 50)                     # the brief's sizes
LIMIT_H = RUN.LIMIT_H


# ------------------------------------------------------------------------------------------------ comparisons
def in_order(runs, tol_s=1e-3):
    """True where runs (E, event, t) fall in order: with rising energy a run with the event never lies below one
    without, and the event never comes later; a repeated energy gives the same result to within tol_s."""
    rs = sorted(runs, key=lambda r: (r[0], bool(r[1])))
    for a, b in zip(rs[:-1], rs[1:]):
        same = abs(a[0] - b[0]) <= 1e-6
        if a[1] and not b[1]:
            return False
        if same and bool(a[1]) != bool(b[1]):
            return False
        if a[1] and b[1]:
            if same and abs(a[2] - b[2]) > tol_s:
                return False
            if not same and b[2] > a[2] + tol_s:
                return False
    return True


def compare_need(need, runs, archive_runs, reported_J, t_m):
    """Stage 18's need at the nominal draw, a bracket by step 16's rule over `runs`, beside the archive's search:
    `archive_runs` are its runs (E, event, t) and `reported_J` the energy it reports. agrees: the runs of both fall
    in order, no run of the archive that is late by step 16's rule lies at or above the bracket's upper end, and
    none that is early lies at or below its lower end."""
    k = lambda r: SR.klass({"event": r[1], "t_s": r[2]}, t_m)
    early = [r[0] for r in archive_runs if k(r) == "early"]
    late = [r[0] for r in archive_runs if k(r) == "late"]
    out = {"in_order": in_order(list(runs) + list(archive_runs)),
           "archive_lowest_early_J": min(early) if early else None,
           "archive_highest_late_J": max(late) if late else None,
           "archive_reported_J": reported_J,
           "reported_minus_hi_J": None, "reported_minus_lo_J": None}
    if need["status"] != "bracket":
        out["agrees"] = False
        return out
    out["reported_minus_hi_J"] = reported_J - need["hi_J"]
    out["reported_minus_lo_J"] = reported_J - need["lo_J"]
    out["agrees"] = bool(out["in_order"] and (not early or min(early) > need["lo_J"])
                         and (not late or max(late) < need["hi_J"]))
    return out


def size_n(joint_draw_h, limit_h=LIMIT_H, sizes=SIZES):
    """The largest of the sizes whose cost, at joint_draw_h core-hours a joint draw, lies within the limit; None
    where none does."""
    fits = [n for n in sizes if n * joint_draw_h <= limit_h]
    return max(fits) if fits else None


# ------------------------------------------------------------------------------------------------ the archive
def _by_step16(runs, t_m, E_e):
    """The bracket step 16's rule reads from runs already made, none added: (the highest late run below every early
    one, the lowest early run]."""
    rs = [{"E_J": r[0], "event": bool(r[1]), "t_s": r[2]} for r in runs]
    lo, hi, monotone = SR._ends(rs, t_m)
    return {"lo_J": lo["E_J"] if lo else None, "hi_J": hi["E_J"] if hi else None,
            "t_lo_s": lo["t_s"] if lo else None, "t_hi_s": hi["t_s"] if hi else None, "monotone": bool(monotone),
            "width_J": (hi["E_J"] - lo["E_J"]) if lo and hi else None,
            "closed_to_step16s_width": bool(lo and hi and hi["E_J"] - lo["E_J"] <= SR.WIDTH_NEED * E_e)}


def _xs(xs, test, shape, tau, t_m, E_e):
    """The archived cross-section threshold and need of one test under one delivery (None where there is none)."""
    same = lambda r: r["test"] == test and r["shape"] == shape and abs(r["tau_s"] - tau) < 1e-6
    a2 = [r for r in xs["A2"] if same(r)]
    if not a2:
        return None, None
    a2 = a2[0]
    runs = [[r[0], bool(r[1]), r[2]] for r in a2["runs"]]
    t_hi = [r[2] for r in runs if abs(r[0] - a2["hi_J"]) < 1e-9][0]
    thr = {"lo_J": a2["lo_J"], "hi_J": a2["hi_J"], "E_J": a2["E_star_J"], "t_hi_s": t_hi, "n_runs": len(runs),
           "runs": runs, "rule": "A2's (D174 (3)): by factors of 1.5, then halving to 1 % of the midpoint",
           "source": "results/stage15_cross_section.json, A2"}
    am = [r for r in xs["A2_at_measured"] if same(r)]
    if not am:
        return thr, None
    am = am[0]
    pts = [[f * E_e, t is not None, t] for f, t in am["points"]]
    if am["status"] == "matched":
        rep, t_rep = am["E_J"], am["t_C8_s"]
    else:
        rep, t_rep = am["hi_f"] * E_e, am["t_hi_s"]
    need = {"status": am["status"], "reported_J": rep, "t_reported_s": t_rep, "points": pts,
            "rule": "Stage 9's rule for f_t read on C8 (D174 (5)): a grid above the threshold, then bisection until "
                    "a run's C8 lies within 10 s of the measured time or the bracket is 0.005 E_e wide",
            "source": "results/stage15_cross_section.json, A2_at_measured",
            "by_step16s_rule_from_the_archives_runs": _by_step16(runs + pts, t_m, E_e)}
    return thr, need


def archive():
    """What the archive holds for each of the sixteen tests at the nominal draw, read from its files."""
    xs = json.load(open(os.path.join(RES, "stage15_cross_section.json")))
    table = {(r["test"], r["delivery"]): r for r in csv.DictReader(open(os.path.join(RES, "stage15_table.csv")))}
    s16 = {(r["test"], r["delivery"]): r for r in csv.DictReader(open(os.path.join(RES, "stage16_needs.csv")))}
    s16T = json.load(open(os.path.join(RES, "stage16_scorecard.json")))["T"]
    s17 = json.load(open(os.path.join(RES, "stage17_a0_costs.json")))["costs"]
    T = IN15.tests()
    out = {}
    for test in IN15.TEST_ORDER:
        row = T[test]
        E_e, t_m = IN15.e_e(test), row["time_s"]
        rec = {"test": test, "connection": row["connection"], "propagated": bool(row["propagated"]), "t_m_s": t_m,
               "E_e_J": E_e, "trigger_max_C": row["trigger_max_C"], "neighbour_max_C": row["neighbour_max_C"]}
        rec["xs_threshold"], rec["xs_need"] = _xs(xs, test, "tri", IN15.TAU_TRIGGER, t_m, E_e)
        thr240, need240 = _xs(xs, test, "con", 240.0, t_m, E_e)
        rec["xs_240"] = None if thr240 is None else {"threshold": thr240, "need": need240}
        d3 = []
        tr = table.get((test, PULSE))
        if tr and tr["C8_3d_E_star_J"]:
            lo, hi = [float(x) for x in tr["C8_3d_bracket_J"].strip("(]").split(",")]
            d3.append({"lo_J": lo, "hi_J": hi, "E_J": float(tr["C8_3d_E_star_J"]),
                       "source": "Stage 15 B1 (results/stage15_table.csv; the bracket as the table prints it, "
                                 "10 % of the cross-section's value wide)"})
        if s16T.get("test") == test and s16T.get("status") == "done":
            d3.append({"lo_J": s16T["lo_J"], "hi_J": s16T["hi_J"], "E_J": s16T["mid_J"],
                       "source": "step 16 T (results/stage16_scorecard.json)"})
        if "E3_" + test in s17:
            c = s17["E3_" + test]
            d3.append({"lo_J": c["bracket_J"][0], "hi_J": c["bracket_J"][1], "E_J": c["threshold_J"],
                       "source": "Stage 17 A0, by A2's rule to 1 % (results/stage17_a0_costs.json)"})
        rec["d3_thresholds"] = d3
        rec["d3_threshold"] = min(d3, key=lambda x: x["hi_J"] - x["lo_J"]) if d3 else None    # the narrowest
        n = s16.get((test, PULSE))
        rec["d3_need"] = None
        if n and n["status"] == "done":
            rec["d3_need"] = {"lo_J": float(n["lo_J"]), "hi_J": float(n["hi_J"]), "E_J": float(n["mid_J"]),
                              "at_threshold": n["at_threshold"] == "True", "lo_runs_away": n["lo_runs_away"] == "True",
                              "t_hi_s": float(n["hi_t_C8_s"]) if n["hi_t_C8_s"] else None,
                              "source": "step 16 N (results/stage16_needs.csv), by step 16's rule (D190 (1))"}
        n = s16.get((test, CON240))
        rec["d3_need_240"] = None
        if n and n["status"] == "done":
            rec["d3_need_240"] = {"lo_J": float(n["lo_J"]), "hi_J": float(n["hi_J"]), "E_J": float(n["mid_J"]),
                                  "at_threshold": n["at_threshold"] == "True",
                                  "source": "step 16 X (results/stage16_needs.csv)"}
        out[test] = rec
    return out


def stage17():
    """Stage 17's thresholds at its draws, summarised, and which of them Stage 18 takes without a run."""
    a = RUN17.thresholds("a")
    c = RUN17.thresholds("c")
    out = {"part_A": {}, "part_C_resolved": {}, "taken_without_a_run": {}}
    groups = {}
    for (model, test, sample, i), rec in a.items():
        groups.setdefault((model, test, sample), []).append(rec)
    for (model, test, sample), recs in sorted(groups.items()):
        st = {}
        for r in recs:
            st[r["status"]] = st.get(r["status"], 0) + 1
        e = sorted(r["E_J"] for r in recs if r["status"] == "bracket")
        out["part_A"]["%s|%s|%s" % (model, test, sample)] = {
            "n": len(recs), "statuses": st, "min_J": e[0], "median_J": statistics.median(e), "max_J": e[-1]}
    groups = {}
    for key, rec in c.items():
        groups.setdefault((key[0], key[1]), []).append(rec)
    for (model, test), recs in sorted(groups.items()):
        st = {}
        for r in recs:
            st[r["status"]] = st.get(r["status"], 0) + 1
        e = sorted(r["E_J"] for r in recs if r["status"] == "bracket")
        out["part_C_resolved"]["%s|%s" % (model, test)] = {
            "n": len(recs), "statuses": st, "min_J": e[0], "median_J": statistics.median(e), "max_J": e[-1]}
    for test, sample in RUN.RECORDED.items():
        recs = [a[(SR.MODEL, test, sample, i)] for i in range(RUN.N_MAX)]
        out["taken_without_a_run"][test] = {
            "sample": sample, "rows": len(recs),
            "with_a_bracket": sum(r["status"] == "bracket" for r in recs),
            "with_every_run_recorded": sum(len(r["runs"]) == r["n_runs"] for r in recs),
            "what": "the cross-section's threshold bracket with every run and its time of C8, at the K and R of "
                    "sample A's row and the contact of sample %s's row" % sample}
    return out


def records():
    arch = archive()
    out = {"what": "Part A0 item 1: what the archive's records hold for the sixteen tests at the nominal draw, and "
                   "Stage 17's thresholds at its draws. Read from the files named; no run is made.",
           "tests": arch, "stage17": stage17(),
           "not_in_the_archive": {
               "three_dimensional_thresholds": [t for t in IN15.TEST_ORDER if arch[t]["d3_threshold"] is None],
               "three_dimensional_needs_of_propagated_tests": [t for t in IN15.TEST_ORDER
                                                               if arch[t]["propagated"] and arch[t]["d3_need"] is None],
               "thresholds_under_240_s": [t for t in IN15.TEST_ORDER if arch[t]["xs_240"] is None]}}
    json.dump(out, open(OUT_RECORDS, "w"), indent=1, sort_keys=True, default=float)
    cols = ["test", "connection", "propagated", "t_m_s", "E_e_J", "xs_thr_lo_J", "xs_thr_hi_J", "xs_thr_t_hi_s",
            "xs_need_status", "xs_need_reported_J", "xs_need_t_s", "xs_need_step16_lo_J", "xs_need_step16_hi_J",
            "d3_thr_lo_J", "d3_thr_hi_J", "d3_thr_source", "d3_need_lo_J", "d3_need_hi_J", "d3_need_at_threshold",
            "xs240_thr_lo_J", "xs240_thr_hi_J", "xs240_need_status", "xs240_need_reported_J",
            "xs240_need_step16_lo_J", "xs240_need_step16_hi_J"]
    with open(OUT_RECORDS_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for t in IN15.TEST_ORDER:
            r = arch[t]
            n, d3, dn, x = r["xs_need"], r["d3_threshold"], r["d3_need"], r["xs_240"]
            b = n["by_step16s_rule_from_the_archives_runs"] if n else None
            xn = x["need"] if x else None
            xb = xn["by_step16s_rule_from_the_archives_runs"] if xn else None
            w.writerow([t, r["connection"], r["propagated"], r["t_m_s"], r["E_e_J"],
                        r["xs_threshold"]["lo_J"], r["xs_threshold"]["hi_J"], r["xs_threshold"]["t_hi_s"],
                        n and n["status"], n and n["reported_J"], n and n["t_reported_s"], b and b["lo_J"],
                        b and b["hi_J"], d3 and d3["lo_J"], d3 and d3["hi_J"], d3 and d3["source"],
                        dn and dn["lo_J"], dn and dn["hi_J"], dn and dn["at_threshold"],
                        x and x["threshold"]["lo_J"], x and x["threshold"]["hi_J"], xn and xn["status"],
                        xn and xn["reported_J"], xb and xb["lo_J"], xb and xb["hi_J"]])
    print("wrote", OUT_RECORDS, "and", OUT_RECORDS_CSV)
    return out


# ------------------------------------------------------------------------------------------------ the nominal draw
def nominal():
    arch = archive()
    mine = RUN.searches("a0")
    costs = RUN.run_costs("a0")
    rows, all_agree = {}, True
    for test in IN15.TEST_ORDER:
        m, a = mine[("nominal", test)], arch[test]
        thr, at = m["threshold"], a["xs_threshold"]
        my_runs = [(r[0], bool(r[1]), r[2]) for r in m["runs"]]
        n_thr = thr["n_runs"]
        same_runs = (n_thr == at["n_runs"]
                     and all(abs(x[0] - y[0]) < 1e-9 and x[1] == y[1] for x, y in zip(my_runs[:n_thr], at["runs"])))
        dt = [abs(x[2] - y[2]) for x, y in zip(my_runs[:n_thr], at["runs"]) if x[1] and y[1]] if same_runs else []
        row = {"propagated": a["propagated"],
               "threshold": {"stage18_J": [thr["lo_J"], thr["hi_J"]], "archive_J": [at["lo_J"], at["hi_J"]],
                             "status": thr["status"],
                             "same_bracket": bool(thr["status"] == "bracket" and abs(thr["lo_J"] - at["lo_J"]) < 1e-9
                                                  and abs(thr["hi_J"] - at["hi_J"]) < 1e-9),
                             "same_runs_in_the_same_order": bool(same_runs),
                             "largest_difference_of_a_C8_time_s": max(dt) if dt else None,
                             "archives_rule": "A2's, the same rule"},
               "need": None}
        ok = row["threshold"]["same_bracket"]
        if a["propagated"]:
            need, an = m["need"], a["xs_need"]
            cmp_ = compare_need(need, my_runs, [tuple(r) for r in at["runs"] + an["points"]], an["reported_J"],
                                a["t_m_s"])
            row["need"] = {"stage18": {k: need[k] for k in ("status", "lo_J", "hi_J", "t_lo_s", "t_hi_s",
                                                            "at_threshold", "lo_runs_away", "n_added",
                                                            "width_limit_J")},
                           "archive": {"status": an["status"], "reported_J": an["reported_J"],
                                       "t_reported_s": an["t_reported_s"],
                                       "its_runs_read_by_step16s_rule": an["by_step16s_rule_from_the_archives_runs"]},
                           "archives_rule": "another rule: " + an["rule"], "comparison": cmp_}
            w = 0.005 * a["E_e_J"]                       # the width at which the archive's bisection stopped
            cmp_["archives_width_limit_J"] = w
            cmp_["reported_above_hi_as_share_of_archives_width"] = max(cmp_["reported_minus_hi_J"], 0.0) / w
            cmp_["reported_inside_the_bracket"] = bool(need["lo_J"] < an["reported_J"] <= need["hi_J"] + 1e-9)
            ok = ok and cmp_["agrees"]
        row["agrees"] = bool(ok)
        all_agree = all_agree and ok
        c = costs["by_search"][("a0_nominal", test)]
        row["cost"] = {"n_runs": c["n_runs"], "wall_s": c["wall_s"], "core_hours": c["wall_s"] / 3600.0,
                       "n_runs_of_the_search": m["n_runs"]}
        rows[test] = row
    needs = [rows[t]["need"]["comparison"] for t in IN15.TEST_ORDER if rows[t]["need"]]
    out = {"what": "Part A0 item 3: the one search at the nominal draw beside the archived cross-section thresholds "
                   "and needs of the sixteen tests.",
           "all_sixteen_agree": bool(all_agree),
           "thresholds_with_the_archives_bracket": sum(rows[t]["threshold"]["same_bracket"] for t in rows),
           "thresholds_with_the_archives_runs": sum(rows[t]["threshold"]["same_runs_in_the_same_order"] for t in rows),
           "largest_difference_of_a_C8_time_s": max(rows[t]["threshold"]["largest_difference_of_a_C8_time_s"]
                                                    for t in rows),
           "needs": len(needs), "needs_that_agree": sum(c["agrees"] for c in needs),
           "needs_with_the_archives_energy_inside": sum(c["reported_inside_the_bracket"] for c in needs),
           "largest_archive_energy_above_the_bracket_J": max(c["reported_minus_hi_J"] for c in needs),
           "largest_archive_energy_above_the_bracket_as_share_of_archives_width":
               max(c["reported_above_hi_as_share_of_archives_width"] for c in needs),
           "tests": rows}
    json.dump(out, open(OUT_NOMINAL, "w"), indent=1, sort_keys=True, default=float)

    per = {t: rows[t]["cost"] for t in IN15.TEST_ORDER}
    joint = sum(per[t]["wall_s"] for t in IN15.TEST_ORDER) / 3600.0
    added = {t: sum((r[4] or 0.0) for r in mine[("nominal", t)]["runs"][mine[("nominal", t)]["threshold"]["n_runs"]:])
             for t in RUN.RECORDED}
    joint_rec = (sum(per[t]["wall_s"] for t in IN15.TEST_ORDER if t not in RUN.RECORDED)
                 + sum(added.values())) / 3600.0
    warm = [json.load(open(os.path.join(RUN.RUNS, "a0", f))) for f in sorted(os.listdir(os.path.join(RUN.RUNS, "a0")))
            if f.startswith("warm_up_w")]
    cost = {"what": "Part A0 items 4 and 5: the time of one search in each test at the nominal draw on this machine, "
                    "summed from the run log (each run's wall time, whichever start made it), and the number of "
                    "joint draws by the brief's rule.",
            "workers_at_once": 4, "machine": warm[0]["machine"] if warm else None,
            "warm_up": warm,
            "restart": "the four workers, first started at 07:56 UTC on 12 December 2026, stopped at about 08:04 "
                       "when the machine restarted, and were started again at 08:11 UTC; each resumed from the run "
                       "log, the run in progress at the stop was made again, and every run is in the log once "
                       "(the first start's logs are kept in results/stage18_runs/a0/first_start/)",
            "tests": per, "n_runs": costs["n_runs"], "core_hours_counted": costs["counted_h"],
            "measured_h": costs["measured_h"],
            "one_joint_draw_core_hours": joint,
            "one_joint_draw_core_hours_with_the_two_recorded_thresholds_read": joint_rec,
            "runs_the_need_added_in_the_two_recorded_tests_s": added,
            "limit_core_hours": LIMIT_H, "sizes": list(SIZES),
            "part_A_core_hours_at": {str(n): n * joint for n in SIZES},
            "part_A_core_hours_at_with_the_two_recorded_thresholds_read": {str(n): n * joint_rec for n in SIZES},
            "n": size_n(joint), "n_with_the_two_recorded_thresholds_read": size_n(joint_rec),
            "rule": "the largest of 200, 100 and 50 joint draws for which the nominal draw's cost of the sixteen "
                    "searches puts Part A within 200 core-hours, counted as D203 (5) counts them"}
    json.dump(cost, open(OUT_COSTS, "w"), indent=1, sort_keys=True, default=float)
    print("wrote", OUT_NOMINAL, "and", OUT_COSTS)
    return out, cost


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("records", "nominal"))
    a = ap.parse_args()
    records() if a.cmd == "records" else nominal()


if __name__ == "__main__":
    main()
