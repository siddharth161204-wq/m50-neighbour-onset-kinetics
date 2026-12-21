#!/usr/bin/env python3
"""Stage 19 on the author's laptop (Brief 40; DECISIONS.md D243), started by run_stage19_windows.cmd.

Every run of Stage 19 at a joint draw is made here, because a draw's kinetics are read from the publisher's files,
which this computer holds and the cloud machine does not; the nominal draw's runs are made on the cloud machine and
come in the bundle, so that they are skipped here. The author said on 21 December 2026 that this computer is free, so
up to 20 workers run. Before any run, a check, made once (results/stage19_laptop_check.json), in two parts, both of
which must pass:
  1. the nominal draw's passive run of test 1 at the central configuration (Part A) repeats the cloud machine's
     record: each node's maximum within 0.01 K and its time within 0.01 s, the precision of D45 (1);
  2. at the first joint draw, whose kinetics are read by their index from the publisher's files, the passive run of
     test 4 at the central configuration runs to its end without an error (a run of Part B item 1, recorded as one).
Then the workers, each through the five parts in D237 (10)'s order (A, B1, the fluxes, the thresholds with the fitted
trigger, then with the capped one), each part's jobs shared among them, writing results/stage19_runs/<part>/wL<k>.jsonl.
Jobs already recorded are skipped, so running the .cmd again goes on where the runs stopped.
The workers are STAGE19_WORKERS (20 in the .cmd, never more than 20), fewer if the memory free as they start is short:
0.4 GB a worker, 2 GB left free. They run at below-normal priority, detached and out of efficiency mode, as for
Stages 9 to 18. While this window is open it keeps the computer awake and shows the progress; every ten minutes, and
when it stops, it zips this computer's records into ..\\results_stage19_laptop.zip.
To stop: create the file results\\stage19_STOP. Each worker stops before its next job (a threshold's search takes
about five minutes). To go on later: delete the file and run the .cmd again.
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
import stage19_run as RUN                  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, ".."))
RES = os.path.join(REPO, "results")
LOGS = os.path.join(RES, "stage19_logs")
LOCK = os.path.join(RES, "stage19_laptop_workers.json")
CHECK = os.path.join(RES, "stage19_laptop_check.json")
ZIP = os.path.normpath(os.path.join(REPO, "..", "results_stage19_laptop.zip"))
TOL_S, TOL_K = 0.01, 0.01                  # D45 (1)
MAX_WORKERS = 20
GB_PER_WORKER, GB_FREE = 0.4, 2.0
PREFIX = "wL"
NEEDS = [os.path.join(REPO, "inputs", "kinetics", "supplementary", f) for f in ("An_Ele.csv", "NCM811.csv",
                                                                                 "Separator.csv")]
NEEDS += [os.path.join(REPO, "external", "m50-two-cell-pilot", "src", "lumped_two_cell.py"),
          os.path.join(RES, "stage18_design.json"), os.path.join(RES, "stage19_triggers.json"),
          os.path.join(REPO, "inputs", "read2024", "fig4_digest.json")]


def _ref_record():
    ok = {}
    for p in glob.glob(os.path.join(RUN.RUNS, "A", "w[0-9]*.jsonl")):
        for line in open(p):
            r = json.loads(line)
            ok[r["id"]] = r
    job = [j for j in RUN.jobs("A") if j["kind"] == "passive" and j["test"] == 1 and j["draw"]["i"] == "nominal"
           and j["cfg"] == IN.CENTRAL and j["trigger"] == "fit"][0]
    return job, ok.get(job["id"])


def check():
    """The two parts of the module docstring; the result is written once and read again on a later start."""
    if os.path.exists(CHECK):
        c = json.load(open(CHECK))
        if c.get("passed"):
            print(L5.utc(), "the laptop check passed earlier (%s)." % c.get("finished_utc"), flush=True)
            return True
    out = {"started_utc": L5.utc(), "tolerances": {"t_s": TOL_S, "K": TOL_K}}
    job, ref = _ref_record()
    if ref is None:
        out.update(passed=False, note="the cloud machine's record of the reference run is not in the bundle")
    else:
        print(L5.utc(), "check 1: the nominal passive run of test 1 (about one minute)", flush=True)
        new = RUN.do_passive_or_ref(job)
        d = {a: {"dK": abs(new["nodes"][a]["max_C"] - ref["out"]["nodes"][a]["max_C"]),
                 "ds": abs(new["nodes"][a]["t_max_s"] - ref["out"]["nodes"][a]["t_max_s"])} for a in IN.TC_ANGLES}
        p1 = all(v["dK"] <= TOL_K and v["ds"] <= TOL_S for v in d.values())
        out["part1"] = {"differences": d, "passed": p1}
        p2 = False
        if p1:
            print(L5.utc(), "check 2: the first joint draw's passive run of test 4 (about one minute)", flush=True)
            job2 = [j for j in RUN.jobs("B1") if j["test"] == 4 and j["draw"]["i"] == 0][0]
            try:
                t0 = time.time()
                rec = RUN.do_passive_or_ref(job2)
                p2 = True
                out["part2"] = {"passed": True, "t_c8_s": rec["t_c8_s"], "wall_s": time.time() - t0}
                path = os.path.join(RUN.RUNS, "B1", "%s99.jsonl" % PREFIX)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "a") as fh:
                    fh.write(json.dumps(dict(job2, status="ok", out=rec, wall_s=time.time() - t0, worker=99, of=1,
                                             host="laptop-check", finished_utc=L5.utc()), default=float) + "\n")
            except Exception as e:                       # noqa: BLE001
                out["part2"] = {"passed": False, "error": repr(e)}
        out["passed"] = bool(p1 and p2)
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
        args = ["stage19_run.py", "chain", str(k), str(n), "draws", PREFIX]
        p = L5.py(args, os.path.join(LOGS, "laptop_%s_w%02d.log" % (stamp, k)), L5.BELOW | L5.DETACHED)
        pids.append(p.pid)
    off = _no_ecoqos(pids)
    _write_lock({"started_utc": L5.utc(), "workers": len(pids), "pids": pids, "ecoqos_off": off})
    print("%s started %d workers (below-normal priority, efficiency mode off for %d)." % (L5.utc(), len(pids), off),
          flush=True)
    return pids


def progress():
    parts = []
    for part in RUN.PARTS:
        js = [j for j in RUN.jobs(part) if j["draw"]["i"] != "nominal"]
        rec = RUN.recorded(part)
        done = sum(1 for j in js if j["id"] in rec)
        parts.append("%s %d/%d" % (part, done, len(js)))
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
        time.sleep(60)


def main():
    w = other_window()
    if w is not None:
        print("Another window has been running Stage 19 since %s (process %d); this one starts nothing. Its progress:"
              % (w["started_utc"], w["pid"]))
        print(progress())
        return 0
    LAUNCHER.clear()
    LAUNCHER.update(pid=os.getpid(), started_utc=L5.utc())
    lock = json.load(open(LOCK)) if os.path.exists(LOCK) else {"started_utc": LAUNCHER["started_utc"], "workers": 0,
                                                               "pids": []}
    _write_lock(lock)
    tot, avail = L5.mem_gb()
    print("Stage 19 on this computer: %d logical processors, %.1f GB memory (%.1f GB free)."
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
        print("results/stage19_STOP exists: no run is started. Delete it and run this again to go on.")
        make_zip()
        return 0
    if not check():
        print("The laptop check did not pass (results/stage19_laptop_check.json); no run is started. Tell Claude.")
        make_zip()
        return 1
    want = int(os.environ.get("STAGE19_WORKERS", MAX_WORKERS))
    n = workers(want)
    print("%d workers asked for, at most %d; %d started as the memory free allows (%.1f GB each, %.0f GB left free)."
          % (want, MAX_WORKERS, n, GB_PER_WORKER, GB_FREE), flush=True)
    monitor(launch(n))
    make_zip()
    print("%s the workers have ended: %s." % (L5.utc(), progress()))
    print("Tell Claude the runs have stopped or finished, and send results_stage19_laptop.zip.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
