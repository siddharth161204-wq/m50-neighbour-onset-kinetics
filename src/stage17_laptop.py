#!/usr/bin/env python3
"""Stage 17 on the author's laptop (DECISIONS.md D201, D203), started by run_stage17_windows.cmd.

The laptop's Python and packages are those of Stages 5 to 11 (D45). Before any run there, a check: the lumped and the
cross-section thresholds of PT-Exp4 at the nominal draw must repeat Part A0's records (results/stage17_a0/): the same
energies, outcomes and bracket, each crossing time within 0.01 s and each peak within 0.01 K, the precision of D45 (1);
otherwise no run is started (results/stage17_laptop_check.json). Then four phases, each started when the one before
has ended (D203 (3)):
  B2L   Part B item 2's population, N workers (stage17_run.py work --part B2L --worker K --of N);
  A     Part A, N - 1 workers;
  C     Part C, N - 1 workers (--part C: the random 150 and the lowest 50 as one list);
  D     Part C item 3, N - 1 workers (stage17_partc_costs.py work), once its relations are written from the records;
and beside them, from the end of B2L until it ends, Algorithm 2 in one process (stage17_run.py alg2), which needs the
population and nothing else and makes its 165 searches one after another. While it runs a phase has N - 1 workers,
otherwise N. A phase, or Algorithm 2, still not complete after two starts is not started a third time: the window says
so and stops.
N is STAGE17_WORKERS (24 in the .cmd, the author's instruction of 7 December 2026, D203 (2)). A phase starts fewer
if the memory free as it starts is short (D203 (8)): 0.3 GB a worker for Part B's population and Part C item 3, 0.4 GB
for Part A, STAGE17_GB_PER_WORKER (0.8 in the .cmd) for Part C's three-dimensional runs, with 2 GB left free. Workers
run at below-normal priority, detached and out of efficiency mode, as for Stages 9 to 11. Searches already recorded are skipped, so running the .cmd again goes on where the runs stopped; records copied
here from another machine are read the same way. While this window is open it keeps the computer awake, shows the
progress and starts each phase in turn; at the end, and whenever it stops, it zips this computer's records into
..\\results_stage17_laptop.zip.
To stop: create the file results\\stage17_STOP. Each worker stops before its next search (a three-dimensional search can
take an hour to end). To go on later: delete the file and run the .cmd again.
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
import stage17_run as RUN                  # noqa: E402
import stage17_models as MD                # noqa: E402
import stage17_partb as PB                 # noqa: E402
import stage17_partc_costs as PC           # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, ".."))
RES = os.path.join(REPO, "results")
LOGS = os.path.join(RES, "stage17_logs")
LOCK = os.path.join(RES, "stage17_laptop_workers.json")
CHECK = os.path.join(RES, "stage17_laptop_check.json")
ALG2_OUT = os.path.join(RES, "stage17_partb_alg2.json")
ZIP = os.path.normpath(os.path.join(REPO, "..", "results_stage17_laptop.zip"))
TOL_S, TOL_K = 0.01, 0.01                  # D45 (1)
NEEDS = [os.path.join(REPO, "inputs", "kinetics", "supplementary", f) for f in ("An_Ele.csv", "NCM811.csv",
                                                                                 "Separator.csv")]
NEEDS += [os.path.join(REPO, "external", "m50-two-cell-pilot", "src", "lumped_two_cell.py")]
NEEDS += [os.path.join(RES, "stage17_a0", "%s_%s.json" % (m, RUN.PT)) for m in ("E2", "EX")]


# ------------------------------------------------------------------------------------------------ the check
def compare(res, ref):
    """A search against Part A0's record of it: the same status, bracket, energies and outcomes, and the largest
    differences of the crossing times and peaks."""
    a, b = res["runs"], ref["runs"]
    same = (res["status"] == ref["status"] and res["lo_J"] == ref["lo_J"] and res["hi_J"] == ref["hi_J"]
            and len(a) == len(b) and all(x["E_J"] == y["E_J"] and x["event"] == y["event"] for x, y in zip(a, b)))
    dt = max([abs(x["t_s"] - y["t_s"]) for x, y in zip(a, b) if x["t_s"] is not None and y["t_s"] is not None]
             or [0.0])
    dk = max([abs(x["peak_C"] - y["peak_C"]) for x, y in zip(a, b)] or [0.0])
    return {"same_status_bracket_energies_outcomes": bool(same), "t_C8_largest_difference_s": float(dt),
            "peak_largest_difference_K": float(dk), "passed": bool(same and dt <= TOL_S and dk <= TOL_K)}


def check():
    """The laptop check of D201, made once; True when it has passed."""
    if os.path.exists(CHECK) and json.load(open(CHECK)).get("passed"):
        return True
    out = {"what": "Stage 17's laptop check (D201): PT-Exp4's lumped and cross-section thresholds at the nominal draw "
                   "against Part A0's records", "machine": MD.machine(), "started_utc": L5.utc(),
           "tolerances": {"t_C8_s": TOL_S, "peak_K": TOL_K}, "cases": {}}
    for model, name in (("lumped", "E2"), ("section", "EX")):
        print(L5.utc(), "check:", name, "at the nominal draw of", RUN.PT, flush=True)
        ref = json.load(open(os.path.join(RES, "stage17_a0", "%s_%s.json" % (name, RUN.PT))))
        res = MD.threshold(model, RUN.PT, dict(MD.NOMINAL), log=None, label="laptop_check_%s" % name)
        out["cases"][name] = dict(compare(res, ref), E_J=res["E_J"], n_runs=res["n_runs"],
                                  wall_s=res["wall_s_this_call"])
    out["passed"] = all(c["passed"] for c in out["cases"].values())
    out["finished_utc"] = L5.utc()
    json.dump(out, open(CHECK, "w"), indent=1)
    return out["passed"]


# ------------------------------------------------------------------------------------------------ the phases
def a_complete():
    return len(RUN.thresholds("a")) >= 2 * len(RUN.units("A"))


def b2l_complete():
    return len({r["j"] for r in RUN.read_lines(os.path.join(RUN.RUNS, "partb", "lumped_w*.jsonl"))}) >= RUN.N0


def c_complete():
    done = RUN.thresholds("c")
    return all(("resolved", RUN.PT, j) in done for j in RUN.units("C"))


def d_complete():
    """Part C item 3: every repetition of each plan computable at its budget recorded (stage17_partc_costs.work)."""
    if not os.path.exists(PC.REL):
        return False
    costs = json.load(open(PC.REL))["costs_s"]
    X, _J, _counts = PB.alg2_population()
    done = PC._recorded()
    return all(u in done for u in PC._units() if PC.counts(u[0], costs, X.size, n_e2=RUN.N0)[u[1]]["computable"])


def alg2_ended():
    """Algorithm 2 completed, or stopped at a chosen draw whose EX did not bracket (paused is not an end)."""
    return os.path.exists(ALG2_OUT) and json.load(open(ALG2_OUT)).get("status") in ("completed", "stopped")


def alg2_due():
    """Algorithm 2 needs the population of B2L and nothing else, and is due until it has ended (D203 (3))."""
    return b2l_complete() and not alg2_ended()


GB_PER_WORKER = {"B2L": 0.3, "A": 0.4, "D": 0.3}     # lumped, cross-section and sampling workers; C: the .cmd's


def workers_for(phase, want, alg2_running):
    """A phase's workers (D203 (8)): want, one fewer while Algorithm 2 runs, and no more than the memory free now allows
    at the phase's own allowance, 2 GB left free; at least one."""
    per = GB_PER_WORKER.get(phase, float(os.environ.get("STAGE17_GB_PER_WORKER", 1.0)))
    _tot, avail = L5.mem_gb()
    return max(1, min(want - (1 if alg2_running else 0), int((avail - 2.0) / per)))


def next_phase():
    """The first phase not complete, in the order B2L, A, C, D (D203 (3)); Algorithm 2 runs beside them."""
    if not b2l_complete():
        return "B2L"
    if not a_complete():
        return "A"
    if not c_complete():
        return "C"
    if not d_complete():
        return "D"
    return None


def commands(phase, n):
    """The n worker processes of a phase: (name, arguments) for each."""
    if phase == "D":
        return [("w%02d" % k, ["stage17_partc_costs.py", "work", "--worker", str(k), "--of", str(n)])
                for k in range(1, n + 1)]
    return [("w%02d" % k, ["stage17_run.py", "work", "--part", phase, "--worker", str(k), "--of", str(n)])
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
    none. Two windows would each start the next phase and Algorithm 2, and every search would be made twice."""
    if not os.path.exists(LOCK):
        return None
    w = json.load(open(LOCK)).get("launcher")
    if not w or w.get("pid") == os.getpid():
        return None
    return w if L5.alive(w["pid"], _epoch(w["started_utc"]) + 600) else None


def alg2_alive(alg2):
    """Whether the Algorithm 2 process started at alg2["started_utc"] still runs (a reused pid is not taken for it)."""
    return L5.alive(alg2["pid"], _epoch(alg2["started_utc"]) + 600)


def start_alg2():
    """Starts Algorithm 2 in one process and names it in the lock file, so that a later start of the window finds it
    running and does not start a second one."""
    os.makedirs(LOGS, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    p = L5.py(["stage17_run.py", "alg2"], os.path.join(LOGS, "laptop_%s_alg2.log" % stamp), L5.BELOW | L5.DETACHED)
    alg2 = {"pid": p.pid, "started_utc": L5.utc(), "ecoqos_off": _no_ecoqos([p.pid])}
    lock = json.load(open(LOCK)) if os.path.exists(LOCK) else {"phase": None, "started_utc": alg2["started_utc"],
                                                               "workers": 0, "pids": []}
    lock["alg2"] = alg2
    _write_lock(lock)
    print("%s Algorithm 2 started in one process (efficiency mode off for %d)." % (L5.utc(), alg2["ecoqos_off"]),
          flush=True)
    return alg2


def launch(phase, n, alg2=None):
    """Starts a phase's n workers (phase D first writes Part C item 3's relations from the records) and returns their
    process ids; an empty list when the relations could not be written."""
    os.makedirs(LOGS, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    if phase == "D" and not os.path.exists(PC.REL):
        log = os.path.join(LOGS, "laptop_%s_D_relations.log" % stamp)
        L5.py(["stage17_partc_costs.py", "relations"], log, L5.BELOW).wait()
        if not os.path.exists(PC.REL):
            print("%s Part C item 3's relations could not be written (%s)." % (L5.utc(), os.path.relpath(log, REPO)),
                  flush=True)
            return []
    pids = []
    for name, args in commands(phase, n):
        p = L5.py(args, os.path.join(LOGS, "laptop_%s_%s_%s.log" % (stamp, phase, name)), L5.BELOW | L5.DETACHED)
        pids.append(p.pid)
    off = _no_ecoqos(pids)
    _write_lock({"phase": phase, "started_utc": L5.utc(), "workers": len(pids), "pids": pids, "ecoqos_off": off,
                 "alg2": alg2})
    print("%s phase %s: %d workers started (below-normal priority, efficiency mode off for %d)%s."
          % (L5.utc(), phase, len(pids), off, ", Algorithm 2 beside them" if alg2 else ""), flush=True)
    return pids


def progress():
    a = len(RUN.thresholds("a"))
    b = len({r["j"] for r in RUN.read_lines(os.path.join(RUN.RUNS, "partb", "lumped_w*.jsonl"))})
    g = len(RUN.read_lines(os.path.join(RUN.RUNS, "partb", "alg2_thr.jsonl")))
    c = len(RUN.thresholds("c"))
    d = len(PC._recorded()) if os.path.isdir(PC.RUNS) else 0
    return "Part B lumped %d of %d, Part A %d of %d searches, Algorithm 2 %d EX, Part C %d E3, Part C item 3 %d" % (
        b, RUN.N0, a, 2 * len(RUN.units("A")), g, c, d)


def monitor(pids, limits=None, alg2=None):
    """Shows the progress each minute until the given processes have ended; Algorithm 2 runs on beside a phase."""
    limits = limits or {}
    while True:
        L5.keep_awake()
        live = sum(L5.alive(p, limits.get(p)) for p in pids)
        g = ", Algorithm 2 running" if alg2 is not None and alg2_alive(alg2) else ""
        print("\r%s  %s; %d processes running%s.   " % (time.strftime("%H:%M"), progress(), live, g), end="",
              flush=True)
        if live == 0:
            print()
            return
        time.sleep(60)


def make_zip():
    files = []
    for sub in ("parta", "partb", "partb_alg2", "partc", "partc_costs"):
        files += [f for f in glob.glob(os.path.join(RUN.RUNS, sub, "*.jsonl")) if "wcloud" not in os.path.basename(f)]
    files += glob.glob(os.path.join(LOGS, "laptop_*.log"))
    files += [f for f in (LOCK, CHECK, ALG2_OUT, PC.REL) if os.path.exists(f)]
    tmp = ZIP + ".tmp%d" % os.getpid()
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, os.path.relpath(f, REPO))
    for _ in range(120):
        try:
            os.replace(tmp, ZIP)
            break
        except PermissionError:
            time.sleep(1)
    print("%s %d files zipped into %s" % (L5.utc(), len(files), ZIP), flush=True)


def run_phases(n, alg2=None):
    """The phases in order, each with n workers or n - 1 while Algorithm 2 runs beside them, and Algorithm 2 from
    the end of B2L to its own end (D203 (3)); alg2 is an Algorithm 2 still running from an earlier start. Returns
    whether everything is complete, the starts of each phase and of Algorithm 2, and the reasons it stopped."""
    starts, notes = {}, []
    alg2_starts = 0

    def alg2_turn(alg2, alg2_starts):
        if alg2 is not None and alg2_alive(alg2):
            return alg2, alg2_starts
        if not alg2_due():
            return None, alg2_starts
        if alg2_starts >= 2:
            note = "Algorithm 2 has not ended after two starts; it is not started again. Tell Claude."
            if note not in notes:
                notes.append(note)
                print(L5.utc(), note, flush=True)
            return None, alg2_starts
        return start_alg2(), alg2_starts + 1

    while not os.path.exists(RUN.STOP):
        alg2, alg2_starts = alg2_turn(alg2, alg2_starts)
        phase = next_phase()
        if phase is None:
            break
        if os.path.exists(RUN.STOP):
            break
        starts[phase] = starts.get(phase, 0) + 1
        if starts[phase] > 2:
            note = "phase %s is not complete after two starts; it is not started again. Tell Claude." % phase
            notes.append(note)
            print(L5.utc(), note, flush=True)
            break
        monitor(launch(phase, workers_for(phase, n, alg2 is not None), alg2), alg2=alg2)
        make_zip()
    while not os.path.exists(RUN.STOP):                  # after the last phase, Algorithm 2 to its end
        alg2, alg2_starts = alg2_turn(alg2, alg2_starts)
        if alg2 is None:
            break
        monitor([alg2["pid"]], {alg2["pid"]: _epoch(alg2["started_utc"]) + 600}, alg2=alg2)
    if os.path.exists(RUN.STOP):
        notes.append("stopped by results/stage17_STOP")
        print(L5.utc(), "stopped by results/stage17_STOP.", flush=True)
    return {"complete": next_phase() is None and not alg2_due(), "phase_starts": starts, "alg2_starts": alg2_starts,
            "notes": notes}


def main():
    w = other_window()
    if w is not None:
        print("Another window has been running Stage 17 since %s (process %d); this one starts nothing. Its progress:"
              % (w["started_utc"], w["pid"]))
        print(progress())
        return 0
    LAUNCHER.clear()
    LAUNCHER.update(pid=os.getpid(), started_utc=L5.utc())
    lock = json.load(open(LOCK)) if os.path.exists(LOCK) else {"phase": None, "started_utc": LAUNCHER["started_utc"],
                                                               "workers": 0, "pids": []}
    _write_lock(lock)
    tot, avail = L5.mem_gb()
    print("Stage 17 on this computer: %d logical processors, %.1f GB memory (%.1f GB free)."
          % (os.cpu_count() or 0, tot, avail), flush=True)
    missing = [f for f in NEEDS if not os.path.exists(f)]
    if missing:
        for f in missing:
            print("missing:", os.path.relpath(f, REPO))
        print("No run is started.")
        return 1
    alg2 = None
    if os.path.exists(LOCK):
        old = json.load(open(LOCK))
        lim = L5.worker_start_limits(old)
        if old.get("alg2") and alg2_alive(old["alg2"]):
            alg2 = old["alg2"]
        if any(L5.alive(p, lim.get(p)) for p in old["pids"]):
            print("Processes of phase %s from an earlier start are still running; showing their progress."
                  % old.get("phase"), flush=True)
            monitor(old["pids"], lim, alg2)
    if os.path.exists(RUN.STOP):
        print("results/stage17_STOP exists: no run is started. Delete it and run this again to go on.")
        make_zip()
        return 0
    if not check():
        print("The laptop check did not pass (results/stage17_laptop_check.json); no run is started. Tell Claude.")
        return 1
    n = int(os.environ.get("STAGE17_WORKERS", 12))
    per = float(os.environ.get("STAGE17_GB_PER_WORKER", 1.0))
    print("%d workers asked for; each phase starts as many as the memory free as it starts allows (%.2f GB each for "
          "the three-dimensional runs, 0.3 to 0.4 GB for the others, 2 GB left free)." % (n, per), flush=True)
    out = run_phases(n, alg2)
    make_zip()
    if out["complete"]:
        print("%s every phase is complete: %s." % (L5.utc(), progress()))
    print("Tell Claude the runs have stopped or finished.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
