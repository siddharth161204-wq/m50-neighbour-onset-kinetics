#!/usr/bin/env python3
"""Stage 20 on the author's laptop (Brief 46; DECISIONS.md D259), started by run_stage20_windows.cmd.

Every run of Stage 20 at a joint draw is made here, because a draw's kinetics are read from the publisher's files, which
this computer holds and the cloud machine does not. The author said on 29 December 2026 to run them here with 20
workers. Before any run, a check, made once (results/stage20_laptop_check.json), in two parts, both of which must pass:
  1. the nominal draw's archived pulse of 8,000 J over 5 s in test 4 (Stage 19) is repeated, C8 within 0.01 s;
  2. Stage 19's own record at the first joint draw, whose kinetics are read from the publisher's files: the same
     energy, C8 within 0.01 s of what this computer gave then.
Then the workers, each through the jobs ten draws at a time (stage20_run.py chain), writing
results/stage20_runs/<part>/wL<k>.jsonl. Jobs and single runs already recorded are not made again.
Pausing loses nothing: pause_stage20_windows.cmd makes the file results\\stage20_STOP; each worker, twice a second, looks for it
inside its run, writes the run's whole state to disk and ends. run_stage20_windows.cmd takes the file away and goes on from
there. A worker that is killed, by a power cut say, goes back two minutes at most.
The workers are STAGE20_WORKERS (20 in the .cmd, never more), fewer if the memory free as they start is short: 0.4 GB a
worker, 2 GB left free; below-normal priority, detached, out of efficiency mode, as for Stages 9 to 19. While this window
is open it keeps the computer awake and shows the progress; every ten minutes, and when it stops, it zips this
computer's records into ..\\results_stage20_laptop.zip.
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
import stage19_inputs as IN                # noqa: E402
import stage20_run as RUN                  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, ".."))
RES = os.path.join(REPO, "results")
LOGS = os.path.join(RES, "stage20_logs")
LOCK = os.path.join(RES, "stage20_laptop_workers.json")
CHECK = os.path.join(RES, "stage20_laptop_check.json")
ZIP = os.path.normpath(os.path.join(REPO, "..", "results_stage20_laptop.zip"))
TOL_S = 0.01                               # D45 (1)
MAX_WORKERS = 20
GB_PER_WORKER, GB_FREE = 0.4, 2.0
PREFIX = "wL"
NEEDS = [os.path.join(REPO, "inputs", "kinetics", "supplementary", f) for f in ("An_Ele.csv", "NCM811.csv",
                                                                                 "Separator.csv")]
NEEDS += [os.path.join(REPO, "external", "m50-two-cell-pilot", "src", "lumped_two_cell.py"),
          os.path.join(RES, "stage18_design.json"), os.path.join(RES, "stage19_triggers.json"),
          os.path.join(RES, "stage19_runs", "F"), os.path.join(RES, "stage19_runs", "Tfit"),
          os.path.join(REPO, "inputs", "read2024", "fig4_digest.json"),
          os.path.join(REPO, "inputs", "read2024", "fig4_histories.csv")]


def _reference(draw_i):
    """Stage 19's committed run of 8,000 J over 5 s in test 4, fitted trigger, at a draw: its C8."""
    for p in glob.glob(os.path.join(RUN.R19.RUNS, "Tfit", "w*.jsonl")):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                if r["test"] == 4 and r["pulse"] == "tri5" and r["draw"]["i"] == draw_i:
                    return r["draw"], [x for x in r["out"]["runs"] if x[0] == 8000.0][0][2]
    return None, None


def check():
    """The two parts of the module docstring; the result is written once and read again on a later start."""
    if os.path.exists(CHECK):
        c = json.load(open(CHECK))
        if c.get("passed"):
            print(L5.utc(), "the laptop check passed earlier (%s)." % c.get("finished_utc"), flush=True)
            return True
    out = {"started_utc": L5.utc(), "tolerance_s": TOL_S}
    ok = True
    for name, i in (("nominal", "nominal"), ("draw0", 0)):
        print(L5.utc(), "check: the archived run at %s (about one minute)" % name, flush=True)
        draw, ref = _reference(i)
        try:
            sec = RUN.section(draw, "half")
            r = sec.run_clock(RUN.R19.history(4, IN.CENTRAL, "fit")[0], [RUN.M15.Triangular(8000.0, 5.0, 0.0)], IN.T_END,
                              kin=RUN.MD.kinetics(draw["kin"]), Ta=RUN.R19.t_amb(4, IN.CENTRAL))
            d = abs(r["clock_s"]["C8"] - ref)
            out[name] = {"C8_archive_s": ref, "difference_s": d, "passed": d <= TOL_S}
        except Exception as e:                       # noqa: BLE001
            out[name] = {"passed": False, "error": repr(e)}
        ok = ok and out[name]["passed"]
    out["passed"] = bool(ok)
    out["finished_utc"] = L5.utc()
    json.dump(out, open(CHECK, "w"), indent=1, default=float)
    return out["passed"]


def workers(want):
    _tot, avail = L5.mem_gb()
    return max(1, min(want, MAX_WORKERS, int((avail - GB_FREE) / GB_PER_WORKER)))


def _epoch(stamp):
    return calendar.timegm(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ"))


def _no_ecoqos(pids):
    if not L5.WIN or not pids:
        return 0
    time.sleep(2)
    import v12_laptop_more
    return sum(v12_laptop_more.no_ecoqos(p) for p in pids)


LAUNCHER = {}


def _write_lock(lock):
    if LAUNCHER:
        lock["launcher"] = dict(LAUNCHER)
    json.dump(lock, open(LOCK, "w"), indent=1)


def other_window():
    if not os.path.exists(LOCK):
        return None
    w = json.load(open(LOCK)).get("launcher")
    if not w or w.get("pid") == os.getpid():
        return None
    return w if L5.alive(w["pid"], _epoch(w["started_utc"]) + 600) else None


def launch(n):
    os.makedirs(LOGS, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    pids = []
    for k in range(n):
        args = ["stage20_run.py", "chain", str(k), str(n), "draws", PREFIX]
        p = L5.py(args, os.path.join(LOGS, "laptop_%s_w%02d.log" % (stamp, k)), L5.BELOW | L5.DETACHED)
        pids.append(p.pid)
    off = _no_ecoqos(pids)
    _write_lock({"started_utc": L5.utc(), "workers": len(pids), "pids": pids, "ecoqos_off": off})
    print("%s started %d workers (below-normal priority, efficiency mode off for %d)." % (L5.utc(), len(pids), off),
          flush=True)
    return pids


def progress():
    parts = []
    for part in RUN.DO:
        js = RUN.jobs(part, "draws")
        rec = RUN.recorded(part)
        parts.append("%s %d/%d" % (part, sum(1 for j in js if j["id"] in rec), len(js)))
    return ", ".join(parts)


def make_zip():
    files = glob.glob(os.path.join(RUN.RUNS, "*", "%s*.jsonl" % PREFIX))
    files += glob.glob(os.path.join(LOGS, "laptop_*.log"))
    files += [f for f in (LOCK, CHECK) if os.path.exists(f)]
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
    print("\n%s %d files zipped into %s" % (L5.utc(), len(files), ZIP), flush=True)


def monitor(pids, limits=None):
    limits = limits or {}
    last_zip = time.time()
    while True:
        L5.keep_awake()
        live = sum(L5.alive(p, limits.get(p)) for p in pids)
        print("\r%s  %s; %d workers running.   " % (time.strftime("%H:%M"), progress(), live), end="", flush=True)
        if live == 0:
            print()
            return
        if time.time() - last_zip > 600:
            make_zip()
            last_zip = time.time()
        for _ in range(30):                                 # a pause shows within seconds
            time.sleep(2)
            if os.path.exists(RUN.STOP):
                break


def pause():
    """Makes the stop file and says when every worker has ended."""
    open(RUN.STOP, "w").close()
    lock = json.load(open(LOCK)) if os.path.exists(LOCK) else {"pids": []}
    lim, t0 = L5.worker_start_limits(lock), time.time()
    print("%s the stop file is made. Each worker writes where it stands and ends." % L5.utc(), flush=True)
    while True:
        live = sum(L5.alive(p, lim.get(p)) for p in lock["pids"])
        print("\r%4.0f s: %d workers still running.   " % (time.time() - t0, live), end="", flush=True)
        if not live:
            break
        time.sleep(1)
    print("\nEvery worker has ended after %.0f s. The computer is free; nothing was lost." % (time.time() - t0))
    print("To go on later, open the start file again.")
    return 0


def main():
    if sys.argv[1:] == ["pause"]:
        return pause()
    w = other_window()
    if w is not None:
        print("Another window has been running Stage 20 since %s (process %d); this one starts nothing. Its progress:"
              % (w["started_utc"], w["pid"]))
        print(progress())
        return 0
    LAUNCHER.clear()
    LAUNCHER.update(pid=os.getpid(), started_utc=L5.utc())
    lock = json.load(open(LOCK)) if os.path.exists(LOCK) else {"started_utc": LAUNCHER["started_utc"], "workers": 0,
                                                               "pids": []}
    _write_lock(lock)
    tot, avail = L5.mem_gb()
    print("Stage 20 on this computer: %d logical processors, %.1f GB memory (%.1f GB free)."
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
        print("results/stage20_STOP exists: no run is started. Delete it and run this again to go on.")
        make_zip()
        return 0
    if not check():
        print("The laptop check did not pass (results/stage20_laptop_check.json); no run is started. Tell Claude.")
        make_zip()
        return 1
    want = int(os.environ.get("STAGE20_WORKERS", MAX_WORKERS))
    n = workers(want)
    print("%d workers asked for, at most %d; %d started as the memory free allows (%.1f GB each, %.0f GB left free)."
          % (want, MAX_WORKERS, n, GB_PER_WORKER, GB_FREE), flush=True)
    monitor(launch(n))
    make_zip()
    print("%s the workers have ended: %s." % (L5.utc(), progress()))
    print("Tell Claude the runs have stopped or finished, and send results_stage20_laptop.zip.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
