#!/usr/bin/env python3
"""Stage 18 on the author's laptop (Brief 37; DECISIONS.md D218), started by run_stage18_windows.cmd.

Every search of Stage 18 at a draw other than the nominal is made here, because a draw's kinetics are read from the
publisher's files, which this computer holds and the cloud machine does not (D211). The laptop's Python and packages
are those of Stages 5 to 17 (D45, D203). Before any run, a check, made once (results/stage18_laptop_check.json), in
three parts, all of which must pass:
  1. the one search of PT-Exp4 at the nominal draw (its threshold and its need) repeats Part A0's record: the same
     status, bracket, energies and outcomes, the same need, each time of C8 within 0.01 s and each peak within 0.01 K,
     the precision of D45 (1);
  2. each cheap model's threshold at the nominal draw, in both of Stage 17's tests, repeats the ladder's record by the
     same rule (results/stage18_cheap_ladder.json);
  3. at the first joint draw of the design, whose kinetics are read by their index from the publisher's files, the
     coarse cross-section's run at refinement 1 and factor 1 equals the cross-section's own run to the last digit
     (D216 (5)): 8,000 J over 5 s of the model's time, a run of the full cross-section and no threshold of anything.
Then, once, each joint draw's ignition temperature (stage18_tign.py: Part B item 4's summary of K, which needs the
publisher's files and runs no model). Then two parts, side by side, because Part D shares nothing with Part A and
neither waits for the other:
  A   Part A, the sixteen tests at each joint draw (stage18_run.py work --worker K --of W --n N);
  D   Part D, the two cheap models at Stage 17's draws (stage18_partd.py work --worker K --of W).
While both are due Part D has two of the workers and Part A the rest; a part that is alone has them all. Part A has
ended when every search is recorded or when its runs have passed the 200 core-hours of the brief's rule, counted as
D203 (5) counts them, after which its workers start no search. A part not ended after two starts is not started a
third time: the window says so, and the other part goes on.
The workers are STAGE18_WORKERS (20 in the .cmd, and never more than 20: another study runs on this computer, and the
brief allows at most 20), fewer if the memory free as they start is short: 0.4 GB a worker, 2 GB left free. They run at
below-normal priority, detached and out of efficiency mode, as for Stages 9 to 17. Searches already recorded are
skipped, so running the .cmd again goes on where the runs stopped. While this window is open it keeps the computer
awake, shows the progress and starts the parts; after every round, and whenever it stops, it zips this computer's
records into ..\\results_stage18_laptop.zip.
To stop: create the file results\\stage18_STOP. Each worker stops before its next search (a search of Part A takes
about six minutes). To go on later: delete the file and run the .cmd again.
"""
import calendar
import glob
import json
import os
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_laptop as L5                    # noqa: E402  memory, keep-awake and process helpers of Stage 5 (unchanged)
import stage15_inputs as IN15              # noqa: E402
import stage17_models as MD                # noqa: E402
import stage18_cheap as CH                 # noqa: E402
import stage18_partd as PD                 # noqa: E402
import stage18_run as RUN                  # noqa: E402
import stage18_tign as TG                  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, ".."))
RES = os.path.join(REPO, "results")
LOGS = os.path.join(RES, "stage18_logs")
LOCK = os.path.join(RES, "stage18_laptop_workers.json")
CHECK = os.path.join(RES, "stage18_laptop_check.json")
LADDER = os.path.join(RES, "stage18_cheap_ladder.json")
COSTS = os.path.join(RES, "stage18_a0_costs.json")
ZIP = os.path.normpath(os.path.join(REPO, "..", "results_stage18_laptop.zip"))
TOL_S, TOL_K = 0.01, 0.01                  # D45 (1)
MAX_WORKERS = 20                           # the brief: at most 20 worker processes on the laptop
GB_PER_WORKER, GB_FREE = 0.4, 2.0          # a cross-section worker's allowance (D203 (8)) and what is left free
D_BESIDE = 2                               # Part D's workers while Part A runs beside it
SAME_E_J, SAME_T_S = 8000.0, 5.0           # the run of the check's third part
PT = MD.TESTS[0]
NEEDS = [os.path.join(REPO, "inputs", "kinetics", "supplementary", f) for f in ("An_Ele.csv", "NCM811.csv",
                                                                                 "Separator.csv")]
NEEDS += [os.path.join(REPO, "external", "m50-two-cell-pilot", "src", "lumped_two_cell.py")]
NEEDS += [RUN.DESIGN, CH.FROZEN, LADDER, COSTS, os.path.join(RES, "stage17_runs", "parta", "thr_w1.jsonl"),
          os.path.join(RUN.RUNS, "a0", "srch_w1.jsonl")]


# ------------------------------------------------------------------------------------------------ the check
def _runs(runs):
    """A search's runs as (energy, outcome, time of C8, peak), from the code's dictionaries or a record's lists."""
    return [(r["E_J"], r["event"], r["t_s"], r["peak_C"]) if isinstance(r, dict) else tuple(r[:4]) for r in runs]


def compare(res, ref):
    """A threshold's search against its record: the same status, bracket, energies and outcomes, and the largest
    differences of the times of C8 and of the peaks."""
    a, b = _runs(res["runs"]), _runs(ref["runs"])
    same = (res["status"] == ref["status"] and res["lo_J"] == ref["lo_J"] and res["hi_J"] == ref["hi_J"]
            and len(a) == len(b) and all(x[0] == y[0] and x[1] == y[1] for x, y in zip(a, b)))
    dt = max([abs(x[2] - y[2]) for x, y in zip(a, b) if x[2] is not None and y[2] is not None] or [0.0])
    dk = max([abs(x[3] - y[3]) for x, y in zip(a, b)] or [0.0])
    return {"same_status_bracket_energies_outcomes": bool(same), "t_C8_largest_difference_s": float(dt),
            "peak_largest_difference_K": float(dk), "passed": bool(same and dt <= TOL_S and dk <= TOL_K)}


def _same_need(a, b):
    if a is None or b is None:
        return a is None and b is None
    return all(a[k] == b[k] for k in ("status", "lo_J", "hi_J", "at_threshold"))


def compare_search(res, ref):
    """The one search (threshold and need, sharing their runs) against its record: `compare` on the threshold and
    all the runs, and the same need: its status, its ends and whether it is the threshold's."""
    out = compare(dict(res["threshold"], runs=res["runs"]), dict(ref["threshold"], runs=ref["runs"]))
    out["same_need"] = bool(_same_need(res["need"], ref["need"]))
    out["passed"] = bool(out["passed"] and out["same_need"])
    return out


def same_run(a, b):
    """Two runs that must be one: the same outcome, time of C8, peak and end, to the last digit."""
    return all(a[k] == b[k] for k in ("event", "t_s", "peak_C", "t_end_s"))


def check():
    """The laptop's check, made once; True when it has passed."""
    if os.path.exists(CHECK) and json.load(open(CHECK)).get("passed"):
        return True
    out = {"what": "Stage 18's laptop check (D216 (5), D218): PT-Exp4's one search at the nominal draw against Part "
                   "A0's record; each cheap model's threshold at the nominal draw in both tests against the ladder's "
                   "record; and the coarse cross-section's run at refinement 1 and factor 1 against the "
                   "cross-section's own run at the first joint draw of the design",
           "machine": MD.machine(), "started_utc": L5.utc(), "tolerances": {"t_C8_s": TOL_S, "peak_K": TOL_K},
           "cases": {}}
    print(L5.utc(), "check: the search of", PT, "at the nominal draw (about six minutes)", flush=True)
    res = RUN.one(PT, dict(MD.NOMINAL), log=None, label="laptop_check_EX", known=None)
    out["cases"]["EX_%s" % PT] = dict(compare_search(res, RUN.searches("a0")[("nominal", PT)]),
                                      E_J=res["threshold"]["E_J"], n_runs=res["n_runs"],
                                      wall_s=res["wall_s_this_call"])
    lad = json.load(open(LADDER))
    refs = {"E1": lad["E1_nominal"], "E1c": {t: lad["leg2"]["rungs"][lad["leg2"]["chosen"]]["searches"][t]
                                             for t in MD.TESTS}}
    for model in PD.MODELS:
        for test in MD.TESTS:
            print(L5.utc(), "check:", model, "at the nominal draw of", test, flush=True)
            res = PD.one(model, test, dict(MD.NOMINAL), log=None, label="laptop_check_%s" % model)
            out["cases"]["%s_%s" % (model, test)] = dict(compare(res, refs[model][test]), E_J=res["E_J"],
                                                         n_runs=res["n_runs"], wall_s=res["wall_s_this_call"])
    draw = RUN.draw_of(RUN.read_design(), 0, PT)
    print(L5.utc(), "check: the coarse cross-section's run against the cross-section's own at a draw", flush=True)
    full = MD.run_section(PT, draw, SAME_E_J, MD.section(draw), t_end=SAME_T_S)
    coarse = CH.run_coarse(PT, draw, SAME_E_J, CH.coarse_section(draw, 1.0), 1, t_end=SAME_T_S)
    out["cases"]["coarse_run_is_the_sections_run"] = {
        "draw": draw, "E_J": SAME_E_J, "t_end_s": SAME_T_S, "section": {k: full[k] for k in sorted(full)},
        "coarse_at_refinement_1_factor_1": {k: coarse[k] for k in sorted(coarse)}, "passed": bool(same_run(full, coarse))}
    out["passed"] = all(c["passed"] for c in out["cases"].values())
    out["finished_utc"] = L5.utc()
    json.dump(out, open(CHECK, "w"), indent=1)
    return out["passed"]


# ------------------------------------------------------------------------------------------------ the kinetics' summary
def kinetics_summary(n):
    """Stage 13's ignition temperature of each of the n joint draws' kinetics (Part B item 4's summary of K,
    stage18_tign.py), written once before the parts start because it needs the publisher's files. It runs no model.
    A failure is shown and recorded beside the file's place, and does not stop the runs. True when the file is there."""
    if os.path.exists(TG.OUT):
        return True
    try:
        TG.write(RUN.read_design(), n)
        print(L5.utc(), "the joint draws' ignition temperatures are written (%s)." % os.path.basename(TG.OUT),
              flush=True)
        return True
    except Exception as e:                 # the runs do not wait for a summary
        with open(TG.OUT + ".failed.txt", "w") as fh:
            fh.write("%s %s: %s\n" % (L5.utc(), type(e).__name__, e))
        print(L5.utc(), "the joint draws' ignition temperatures could not be written (%s: %s); the runs go on. "
              "Tell Claude." % (type(e).__name__, e), flush=True)
        return False


# ------------------------------------------------------------------------------------------------ the parts
def n_joint_draws():
    """The joint draws of Part A, by the brief's rule (Part A0 item 5; results/stage18_a0_costs.json)."""
    return int(json.load(open(COSTS))["n"])


def a_ended(n):
    """Part A has ended: all sixteen tests of each of the n joint draws are recorded, or its runs have passed the
    limit, after which no worker starts a search (stage18_run._work)."""
    done = RUN.searches("parta")
    if all((i, t) in done for i in range(n) for t in IN15.TEST_ORDER):
        return True
    return RUN.run_costs("parta")["counted_h"] > RUN.LIMIT_H


def d_complete():
    """Part D: both cheap models recorded at every unit (a search that failed is recorded, and is not made again)."""
    done = PD.searches()
    return all((m, t, s, i) in done for m in PD.MODELS for t, s, i in PD.units())


def due(n):
    """The parts not yet ended, Part A first."""
    return [p for p, ended in (("A", a_ended(n)), ("D", d_complete())) if not ended]


def split(parts, n):
    """n workers over the parts to start: all to a part that is alone; with both, D_BESIDE to Part D (one fewer when
    there are only two workers) and the rest to Part A; with one worker, Part A alone."""
    parts = list(parts)
    if not parts:
        return {}
    if len(parts) == 1:
        return {parts[0]: n}
    d = min(D_BESIDE, n - 1)
    return {"A": n - d, "D": d} if d > 0 else {"A": n}


def workers(want):
    """The workers to start now: those asked for, never more than MAX_WORKERS, and no more than the memory free now
    allows at GB_PER_WORKER each with GB_FREE left free; at least one."""
    _tot, avail = L5.mem_gb()
    return max(1, min(want, MAX_WORKERS, int((avail - GB_FREE) / GB_PER_WORKER)))


def commands(part, n, n_draws):
    """The n worker processes of a part: (name, arguments) for each."""
    if part == "D":
        return [("D_w%02d" % k, ["stage18_partd.py", "work", "--worker", str(k), "--of", str(n)])
                for k in range(1, n + 1)]
    return [("A_w%02d" % k, ["stage18_run.py", "work", "--worker", str(k), "--of", str(n), "--n", str(n_draws)])
            for k in range(1, n + 1)]


def _epoch(stamp):
    return calendar.timegm(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ"))


def _no_ecoqos(pids):
    if not L5.WIN or not pids:
        return 0
    time.sleep(2)
    import v12_laptop_more
    return sum(v12_laptop_more.no_ecoqos(p) for p in pids)


LAUNCHER = {}                              # this window's process, named in every lock it writes


def _write_lock(lock):
    if LAUNCHER:
        lock["launcher"] = dict(LAUNCHER)
    json.dump(lock, open(LOCK, "w"), indent=1)


def other_window():
    """The process of another window of this launcher that still runs, named in the lock file; None if there is
    none. Two windows would each start the workers, and every search would be made twice."""
    if not os.path.exists(LOCK):
        return None
    w = json.load(open(LOCK)).get("launcher")
    if not w or w.get("pid") == os.getpid():
        return None
    return w if L5.alive(w["pid"], _epoch(w["started_utc"]) + 600) else None


def launch(counts, n_draws):
    """Starts the workers of each part in counts ({part: workers}) and returns their process ids."""
    os.makedirs(LOGS, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    pids = []
    for part in sorted(counts):
        for name, args in commands(part, counts[part], n_draws):
            p = L5.py(args, os.path.join(LOGS, "laptop_%s_%s.log" % (stamp, name)), L5.BELOW | L5.DETACHED)
            pids.append(p.pid)
    off = _no_ecoqos(pids)
    _write_lock({"phases": dict(counts), "started_utc": L5.utc(), "workers": len(pids), "pids": pids,
                 "ecoqos_off": off})
    print("%s started: %s (below-normal priority, efficiency mode off for %d)."
          % (L5.utc(), ", ".join("Part %s on %d workers" % (p, counts[p]) for p in sorted(counts)), off), flush=True)
    return pids


def progress():
    n = n_joint_draws() if os.path.exists(COSTS) else 0
    a = RUN.searches("parta")
    full = sum(all((i, t) in a for t in IN15.TEST_ORDER) for i in range(n))
    hours = RUN.run_costs("parta")["counted_h"]
    d = len(PD.searches())
    return ("Part A %d of %d searches, %d of %d joint draws whole, %.1f of %.0f core-hours counted; Part D %d of %d "
            "searches" % (len(a), n * len(IN15.TEST_ORDER), full, n, hours, RUN.LIMIT_H, d,
                          len(PD.MODELS) * len(PD.units())))


def monitor(pids, limits=None):
    """Shows the progress each minute until the given processes have ended."""
    limits = limits or {}
    while True:
        L5.keep_awake()
        live = sum(L5.alive(p, limits.get(p)) for p in pids)
        print("\r%s  %s; %d processes running.   " % (time.strftime("%H:%M"), progress(), live), end="", flush=True)
        if live == 0:
            print()
            return
        time.sleep(60)


def make_zip():
    """This computer's records of Stage 18: Part A's and Part D's searches and runs, Part D's warm-ups, the logs, the
    lock, the check and the joint draws' ignition temperatures. Part A0's records were made on the cloud machine and
    are in the repository."""
    files = glob.glob(os.path.join(RUN.RUNS, "parta", "*.jsonl"))
    files += glob.glob(os.path.join(PD.RUNS, "*.jsonl")) + glob.glob(os.path.join(PD.RUNS, "warm_up_w*.json"))
    files += glob.glob(os.path.join(LOGS, "laptop_*.log"))
    files += [f for f in (LOCK, CHECK, TG.OUT, TG.OUT + ".failed.txt") if os.path.exists(f)]
    tmp = ZIP + ".tmp%d" % os.getpid()
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files):
            z.write(f, os.path.relpath(f, REPO))
    for _ in range(120):
        try:
            os.replace(tmp, ZIP)
            break
        except PermissionError:
            time.sleep(1)
    print("%s %d files zipped into %s" % (L5.utc(), len(files), ZIP), flush=True)


def run_phases(want, n_draws):
    """Rounds of the parts still due, side by side, until none is due or none may be started: a part is started at
    most twice, and one that has not ended after two starts does not hold the other up. Returns whether both parts
    have ended, each part's starts and the reasons the loop stopped."""
    starts, notes, given_up = {}, [], []
    while not os.path.exists(RUN.STOP):
        todo = [p for p in due(n_draws) if p not in given_up]
        if os.path.exists(RUN.STOP):
            break
        for p in list(todo):
            if starts.get(p, 0) >= 2:
                note = "Part %s has not ended after two starts; it is not started again. Tell Claude." % p
                notes.append(note)
                print(L5.utc(), note, flush=True)
                given_up.append(p)
                todo.remove(p)
        if not todo:
            break
        counts = split(todo, workers(want))
        for p in counts:
            starts[p] = starts.get(p, 0) + 1
        monitor(launch(counts, n_draws))
        make_zip()
    if os.path.exists(RUN.STOP):
        notes.append("stopped by results/stage18_STOP")
        print(L5.utc(), "stopped by results/stage18_STOP.", flush=True)
    return {"complete": due(n_draws) == [], "phase_starts": starts, "notes": notes}


def main():
    w = other_window()
    if w is not None:
        print("Another window has been running Stage 18 since %s (process %d); this one starts nothing. Its progress:"
              % (w["started_utc"], w["pid"]))
        print(progress())
        return 0
    LAUNCHER.clear()
    LAUNCHER.update(pid=os.getpid(), started_utc=L5.utc())
    lock = json.load(open(LOCK)) if os.path.exists(LOCK) else {"phases": {}, "started_utc": LAUNCHER["started_utc"],
                                                               "workers": 0, "pids": []}
    _write_lock(lock)
    tot, avail = L5.mem_gb()
    print("Stage 18 on this computer: %d logical processors, %.1f GB memory (%.1f GB free)."
          % (os.cpu_count() or 0, tot, avail), flush=True)
    missing = [f for f in NEEDS if not os.path.exists(f)]
    if missing:
        for f in missing:
            print("missing:", os.path.relpath(f, REPO))
        print("No run is started. Tell Claude.")
        return 1
    lim = L5.worker_start_limits(lock)
    if any(L5.alive(p, lim.get(p)) for p in lock["pids"]):
        print("Workers from an earlier start are still running; showing their progress.", flush=True)
        monitor(lock["pids"], lim)
    if os.path.exists(RUN.STOP):
        print("results/stage18_STOP exists: no run is started. Delete it and run this again to go on.")
        make_zip()
        return 0
    if not check():
        print("The laptop check did not pass (results/stage18_laptop_check.json); no run is started. Tell Claude.")
        return 1
    want = int(os.environ.get("STAGE18_WORKERS", MAX_WORKERS))
    n_draws = n_joint_draws()
    print("%d workers asked for, at most %d; as many are started as the memory free allows (%.1f GB each, %.0f GB "
          "left free). Part A: %d joint draws of sixteen tests." % (want, MAX_WORKERS, GB_PER_WORKER, GB_FREE, n_draws),
          flush=True)
    kinetics_summary(n_draws)
    out = run_phases(want, n_draws)
    make_zip()
    if out["complete"]:
        print("%s both parts have ended: %s." % (L5.utc(), progress()))
    print("Tell Claude the runs have stopped or finished.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
