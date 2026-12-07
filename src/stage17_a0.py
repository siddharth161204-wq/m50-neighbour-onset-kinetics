"""Stage 17, Parts A0.4 and A0.5: the cost of one threshold of each model at the nominal draw of each test, measured on
this machine, and the check that the nominal draw reproduces the archive.

Tasks, each at the nominal draw (`stage17_models.NOMINAL`, the archive's central configuration):
  E2_<test>     the lumped twin's threshold by A2's rule;
  EX_<test>     the cross-section's, by the same rule; the archive's own A2 search made the same energies in the same
                order, so each run is compared with the archive's record of it (C8's time and the mean's peak);
  E3_<test>     the resolved neighbour's, by the same rule;
  B1_<test>     one resolved run at the energy of Stage 15's B1 run above the threshold (s+1), its C8 time compared
                with the archived record's, the check that the resolved wrapper calls the model as the archive did.
A worker first makes two short runs (the lumped twin and the cross-section, 2 s each, no delivery) so that the compiled
kernels are built before any timed run; they are recorded as warm-up and enter no cost. Each run is recorded as it ends
(results/stage17_runs/a0/), so a stopped worker resumes from its last run.

The tasks' searches find the trigger's history at the nominal contact already computed, because the warm-up made it.
A threshold at a new draw computes it first, at that draw's contact, so `overheads` measures it on its own: the
history at four contacts in each test, from an empty cache after a warm-up, with the construction of a kinetic draw,
of the cross-section and of the resolved model beside. `report` adds the history to each search, so that the cost of
one threshold is the cost of everything it needs at a draw (D199 (4)).

Usage:
  python3 src/stage17_a0.py work --worker K        # K = 1 to 4, the tasks of WORKERS[K]
  python3 src/stage17_a0.py overheads              # results/stage17_a0/overheads.json
  python3 src/stage17_a0.py e2archive              # results/stage17_a0/E2_archive_check.json (A0.5 for E2)
  python3 src/stage17_a0.py report                 # results/stage17_a0_costs.json from the records
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import argparse
import glob
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_models as MD                # noqa: E402

RES = os.path.join(os.path.dirname(HERE), "results")
RUNS = os.path.join(RES, "stage17_runs", "a0")
TASKS_DIR = os.path.join(RES, "stage17_a0")
OUT = os.path.join(RES, "stage17_a0_costs.json")
PT, ST = MD.TESTS
WORKERS = {1: ["E3_" + PT], 2: ["E3_" + ST], 3: ["B1_" + PT, "B1_" + ST],
           4: ["E2_" + PT, "E2_" + ST, "EX_" + PT, "EX_" + ST]}
ARCHIVED_BRACKETS = {"E2": {PT: (4656.9, 4851.0), ST: (11950.0, 12111.5)},        # results/stage14_needs.csv, need_21s
                     "E3": {PT: (6709.374975, 7415.624946), ST: (9767.187498, 10795.312487)}}   # D178, the B1 records


# the archived runs at the two ends of each archived lumped bracket (results/stage14_needs.csv, need_21s, taken there
# from results/stage12_fixed_ejecta.csv (B2), from Stage 9's search: f = 0.0375 and 0.0390625 of PT-Exp4's ejected
# energy, 0.23125 and 0.234375 of ST-Exp3's)
E2_ARCHIVED_RUNS = {PT: ("stage9_runs/s9_tri21_fresh_both_M50_PT_Exp4_f0.037500000.json",
                         "stage12_runs/s12_B2_mean_central_hcentral_lum_M50_PT_Exp4_f0.039062500.json"),
                    ST: ("stage9_runs/s9_tri21_fresh_lum_M50_ST_Exp3_f0.231250000.json",
                         "stage9_runs/s9_tri21_fresh_lum_M50_ST_Exp3_f0.234375000.json")}


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def archived_a2(test):
    d = json.load(open(os.path.join(RES, "stage15_cross_section.json")))
    return next(r for r in d["A2"] if r["test"] == test and r["shape"] == "tri")


def archived_b1(test):
    return json.load(open(os.path.join(RES, "stage15_runs", "s15_B1_%s_s+1.json" % test[4:])))


def warm_up(worker):
    out = {}
    for name, fn in (("lumped", MD.run_lumped), ("section", MD.run_section)):
        t0 = time.time()
        fn(PT, MD.NOMINAL, 0.0, t_end=2.0)
        out[name] = time.time() - t0
    json.dump({"worker": worker, "warm_up_s": out, "finished_utc": _now(), "machine": MD.machine()},
              open(os.path.join(TASKS_DIR, "warm_up_w%d.json" % worker), "w"), indent=1)


def do_task(name, log):
    kind, test = name.split("_", 1)
    path = os.path.join(TASKS_DIR, name + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    t0 = time.time()
    if kind == "B1":
        rec = archived_b1(test)
        E = rec["deliveries"][0]["E_J"]
        out = MD.run_resolved(test, MD.NOMINAL, E)
        res = {"task": name, "test": test, "E_J": E, "archived_id": rec["id"], "out": out,
               "archived_t_C8_s": rec["resolved"]["t_C8_s"], "archived_wall_s": rec["wall_s"],
               "same_t_C8": out["t_s"] == rec["resolved"]["t_C8_s"],
               "t_C8_difference_s": (None if out["t_s"] is None else out["t_s"] - rec["resolved"]["t_C8_s"])}
    else:
        model = {"E2": "lumped", "EX": "section", "E3": "resolved"}[kind]
        res = MD.threshold(model, test, MD.NOMINAL, log=log, label="a0_nominal")
        res["task"] = name
        if kind == "EX":
            arc = archived_a2(test)
            res["archived"] = {"lo_J": arc["lo_J"], "hi_J": arc["hi_J"], "E_star_J": arc["E_star_J"], "runs": arc["runs"]}
            res["same_energies"] = [round(r["E_J"], 6) for r in res["runs"]] == [round(x[0], 6) for x in arc["runs"]]
            res["same_outcomes"] = [r["event"] for r in res["runs"]] == [bool(x[1]) for x in arc["runs"]]
            res["t_C8_differences_s"] = [None if (r["t_s"] is None or x[2] is None) else r["t_s"] - x[2]
                                         for r, x in zip(res["runs"], arc["runs"])]
            res["peak_differences_K"] = [r["peak_C"] - x[3] for r, x in zip(res["runs"], arc["runs"])]
            res["same_threshold"] = res["E_J"] == arc["E_star_J"]
        else:
            lo, hi = ARCHIVED_BRACKETS[kind][test]
            res["archived_bracket_J"] = [lo, hi]
            res["inside_archived_bracket"] = res["E_J"] is not None and lo < res["E_J"] <= hi
    res["task_wall_s"] = time.time() - t0
    res["finished_utc"] = _now()
    res["machine"] = MD.machine()
    tmp = path + ".tmp%d" % os.getpid()
    json.dump(res, open(tmp, "w"), indent=1, default=float)
    os.replace(tmp, path)
    return res


def e2_archive():
    """A0.5 for E2 (D199 (3)). The archived lumped thresholds are Stage 14's brackets, found by Stage 9's search in
    fractions of each test's ejected energy, which starts from Stage 8's brackets and matches the measured time, and so
    cannot be run at a draw; this stage finds E2 by A2's rule, as EX. What can be checked is that the lumped twin at the
    nominal draw is the archive's: run at the energies of the archived runs at each bracket's two ends, it must repeat
    each run's outcome, crossing time and peak exactly. Written to results/stage17_a0/E2_archive_check.json."""
    out = {"what": "The lumped twin at the nominal draw at the energies of the archived runs at the two ends of each "
                   "archived lumped bracket, against those runs", "tests": {}}
    for test, files in E2_ARCHIVED_RUNS.items():
        rows = []
        for f in files:
            r = json.load(open(os.path.join(RES, f)))
            E = r["lumped"]["energy_J"]["in_delivery"]
            o = MD.run_lumped(test, MD.NOMINAL, E)
            rows.append({"record": f, "f": r["f"], "E_J": E, "archived_t_s": r["lumped"]["t_prop_s"],
                         "archived_peak_C": r["lumped"]["peak_C"], "t_s": o["t_s"], "peak_C": o["peak_C"],
                         "event": o["event"], "same": (o["t_s"] == r["lumped"]["t_prop_s"]
                                                       and o["peak_C"] == r["lumped"]["peak_C"])})
        lo, hi = rows[0]["E_J"], rows[1]["E_J"]
        out["tests"][test] = {"archived_bracket_J": [lo, hi], "archived_midpoint_J": 0.5 * (lo + hi),
                              "archived_bracket_as_tabled_J": list(ARCHIVED_BRACKETS["E2"][test]), "runs": rows,
                              "ends_as_archived": (not rows[0]["event"]) and rows[1]["event"],
                              "all_same": all(x["same"] for x in rows)}
    out["finished_utc"] = _now()
    out["machine"] = MD.machine()
    json.dump(out, open(os.path.join(TASKS_DIR, "E2_archive_check.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


def work(worker):
    os.makedirs(TASKS_DIR, exist_ok=True)
    log = MD.RunLog(RUNS, worker)
    if not os.path.exists(os.path.join(TASKS_DIR, "warm_up_w%d.json" % worker)):
        warm_up(worker)
    for name in WORKERS[worker]:
        print(_now(), "worker", worker, "starts", name, flush=True)
        r = do_task(name, log)
        print(_now(), "worker", worker, "ends", name, {k: r.get(k) for k in ("status", "E_J", "n_runs", "task_wall_s",
                                                                          "same_t_C8", "inside_archived_bracket",
                                                                          "same_threshold")}, flush=True)


def size_rule(per_unit_s, options, limit_core_hours):
    """A0.6: the largest of the offered sizes whose cost, the size times the cost of one unit in seconds of one
    process, is within limit_core_hours; None if none is."""
    ch = [o * float(per_unit_s) / 3600.0 for o in options]
    fit = [o for o, c in zip(options, ch) if c <= limit_core_hours]
    return {"options": list(options), "per_unit_s": float(per_unit_s), "core_hours": ch,
            "limit_core_hours": float(limit_core_hours), "chosen": max(fit) if fit else None}


def report():
    tasks = {os.path.basename(p)[:-5]: json.load(open(p)) for p in glob.glob(os.path.join(TASKS_DIR, "*.json"))
             if not os.path.basename(p).startswith("warm_up")}
    warm = {os.path.basename(p)[:-5]: json.load(open(p)) for p in glob.glob(os.path.join(TASKS_DIR, "warm_up_w*.json"))}
    out = {"what": "The cost of one threshold of each model at the nominal draw of each test on this machine, with the "
                   "number of runs each search took, and the checks of A0.5 against the archive.",
           "rule": "A2's (D174 (3)): from 8,000 J, factors of 1.5, then halving to 1 % of the midpoint",
           "workers_at_once": len(WORKERS), "warm_up": warm, "costs": {}, "checks": {}}
    for test in MD.TESTS:
        for kind in ("E2", "EX", "E3"):
            r = tasks.get("%s_%s" % (kind, test))
            if r is None:
                continue
            walls = [x["wall_s"] for x in r["runs"]]
            out["costs"]["%s_%s" % (kind, test)] = {
                "status": r["status"], "threshold_J": r["E_J"], "bracket_J": [r["lo_J"], r["hi_J"]],
                "n_runs": r["n_runs"], "run_wall_s": walls, "search_wall_s": sum(walls),
                "search_core_hours": sum(walls) / 3600.0, "runs_with_the_event": sum(x["event"] for x in r["runs"])}
            chk = {k: r[k] for k in ("same_energies", "same_outcomes", "same_threshold", "t_C8_differences_s",
                                     "peak_differences_K", "archived_bracket_J", "inside_archived_bracket") if k in r}
            if kind == "EX":
                chk["archived_E_star_J"] = r["archived"]["E_star_J"]
            out["checks"]["%s_%s" % (kind, test)] = chk
        b = tasks.get("B1_" + test)
        if b is not None:
            out["checks"]["B1_" + test] = {k: b[k] for k in ("E_J", "archived_id", "archived_t_C8_s", "same_t_C8",
                                                            "t_C8_difference_s", "archived_wall_s")}
            out["checks"]["B1_" + test]["t_C8_s"] = b["out"]["t_s"]
            out["costs"]["one_resolved_run_" + test] = {"wall_s": b["out"]["wall_s"],
                                                        "includes_the_model_build": True}
    ov_path = os.path.join(TASKS_DIR, "overheads.json")
    if os.path.exists(ov_path):
        ov = json.load(open(ov_path))
        out["overheads"] = ov
        for test in MD.TESTS:
            h_nom = ov["history_s"][test][repr(MD.NOMINAL["h_c"])]
            for kind in ("E2", "EX", "E3"):
                c = out["costs"].get("%s_%s" % (kind, test))
                if c is None:
                    continue
                add = {"history_at_the_nominal_contact_s": h_nom, "one_kinetic_draw_s": ov["one_kinetic_draw_s"]}
                if kind == "EX":
                    add["section_build_s"] = ov["section_build_s"]
                c["added_at_a_draw_s"] = add
                c["threshold_s_at_a_draw"] = c["search_wall_s"] + sum(add.values())
        out["added_note"] = ("A threshold at a new draw computes the trigger's history at its contact and its kinetic "
                             "draw before its first run, and the cross-section is built once per draw; these are added "
                             "to the runs' walls (D199 (4)). The resolved model's build is inside its first run's wall; "
                             "where a resolved search's first run also computed the history, it is counted twice, by "
                             "at most %.2f s." % max(max(v.values()) for v in ov["history_s"].values()))
        c2, cx = out["costs"].get("E2_" + PT), out["costs"].get("EX_" + PT)
        if c2 is not None and cx is not None:
            per_draw = c2["threshold_s_at_a_draw"] + cx["threshold_s_at_a_draw"]
            out["rules"] = {
                "n": dict(size_rule(5 * per_draw, (1000, 500, 250), 200.0),
                          what="Part A in the primary test: E2 and EX at every draw of five samples of n, within 200 "
                               "core-hours by the nominal draw's costs; the secondary test takes 250 by the brief"),
                "N0": dict(size_rule(c2["threshold_s_at_a_draw"], (50000, 20000, 5000), 20.0),
                           what="Part B item 2: the lumped threshold at N0 new draws in the primary test, within 20 "
                                "core-hours by the nominal draw's cost")}
    e2a = tasks.pop("E2_archive_check", None)
    if e2a is not None:
        for test, v in e2a["tests"].items():
            c = out["costs"].get("E2_" + test)
            out["checks"]["E2_archive_" + test] = dict(
                v, threshold_J=None if c is None else c["threshold_J"],
                threshold_inside_archived_bracket=None if c is None else
                v["archived_bracket_J"][0] < c["threshold_J"] <= v["archived_bracket_J"][1],
                threshold_over_archived_midpoint=None if c is None else c["threshold_J"] / v["archived_midpoint_J"])
    machines = {json.dumps(t["machine"], sort_keys=True) for t in tasks.values() if "machine" in t}
    out["machine"] = [json.loads(m) for m in sorted(machines)]
    json.dump(out, open(OUT, "w"), indent=1, default=float)
    print(json.dumps({k: (v["threshold_J"], v["n_runs"], round(v["search_wall_s"], 1)) for k, v in out["costs"].items()
                      if "n_runs" in v}, indent=1))
    print(json.dumps(out["checks"], indent=1, default=float)[:3000])
    print(json.dumps(out.get("rules"), indent=1))


OVERHEAD_CONTACTS = (MD.H_C_RANGE[0], math.exp(0.5 * (math.log(MD.H_C_RANGE[0]) + math.log(MD.H_C_RANGE[1]))),
                     MD.NOMINAL["h_c"], MD.H_C_RANGE[1])     # the two ends, the log-uniform median, the central


def overheads():
    """The cost of what a threshold at a new draw computes before its first run, each timed from an empty cache in a
    process whose compiled kernels were built first: the trigger's history (v12_model.stage5_t1) at four contacts in
    each test; one kinetic draw (stage3_draws.draw_kinetics, the particle files loaded first and timed apart); the
    cross-section and the resolved model at the nominal draw."""
    os.makedirs(TASKS_DIR, exist_ok=True)
    path = os.path.join(TASKS_DIR, "overheads.json")
    if os.path.exists(path):
        sys.exit("%s exists" % path)
    MD.run_lumped(PT, MD.NOMINAL, 0.0, t_end=2.0)          # builds the compiled kernels
    MD.run_section(PT, MD.NOMINAL, 0.0, t_end=2.0)
    out = {"history_s": {}, "contacts": list(OVERHEAD_CONTACTS)}
    for test in MD.TESTS:
        out["history_s"][test] = {}
        for h in OVERHEAD_CONTACTS:
            MD._HIST.clear()
            t0 = time.time()
            MD.history(test, h)
            out["history_s"][test][repr(h)] = time.time() - t0
    t0 = time.time()
    MD._P = MD.S3.load_particles()
    out["load_particles_s"] = time.time() - t0
    d = MD.design(1)
    MD._KIN.clear()
    t0 = time.time()
    MD.kinetics(d["A"][0]["kin"])
    out["one_kinetic_draw_s"] = time.time() - t0
    out["kinetic_draw"] = list(d["A"][0]["kin"])
    t0 = time.time()
    MD.section(MD.NOMINAL)
    out["section_build_s"] = time.time() - t0
    MD._MODELS.clear()
    t0 = time.time()
    MD.resolved_model(MD.NOMINAL)
    out["resolved_build_s"] = time.time() - t0
    out["finished_utc"] = _now()
    out["machine"] = MD.machine()
    json.dump(out, open(path, "w"), indent=1)
    print(json.dumps(out, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("work", "overheads", "e2archive", "report"))
    ap.add_argument("--worker", type=int)
    a = ap.parse_args()
    if a.cmd == "work":
        work(a.worker)
    elif a.cmd == "overheads":
        overheads()
    elif a.cmd == "e2archive":
        e2_archive()
    else:
        report()


if __name__ == "__main__":
    main()
