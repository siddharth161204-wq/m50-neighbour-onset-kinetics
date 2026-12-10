"""Stage 17, the runs of Parts A, B and C (Brief 35; DECISIONS.md D199 and D200), by resumable workers.

Every threshold is `stage17_models.threshold`: A2's rule on the archive's own model at one draw, each run recorded as it
ends, so that a worker stopped part way through a search resumes from its last recorded run. The parts:

  A     Part A: E2 (the lumped twin) and then EX (the cross-section) for every draw of the five samples (A, B, and A
        with K, then R, then C taken from B) in both tests, n draws each (A0.6: 250 in PT-Exp4 by the rule, 250 in
        ST-Exp3 by the brief). The order is the brief's order of completion: A and B together, draw by draw, then AK,
        then AR, then AC, so that a stop at a completed sample leaves the samples the brief names first.
  B2L   Part B item 2's population: E2 in PT-Exp4 for N0 new draws (A0.6: 50,000 by the rule), each search kept as
        one line (its runs are not logged one by one: a lumped search takes about a second).
  ALG2  Part B item 2's sample: the paper's Algorithm 2 on that population, one EX at a time, each chosen from the
        proposal the earlier ones give (D200); run by one process, after B2L is complete. It is resumed by replaying
        the algorithm from its seed with the recorded thresholds until it reaches one that is not recorded.
  C150  Part C: E3 (the resolved neighbour) in PT-Exp4 for the 150 draws taken at random from A and B.
  C50   Part C: E3 in PT-Exp4 for the 50 draws of A and B with the smallest EX, once Part A's A and B are complete
        in PT-Exp4; draws already among the 150 are not run again.
  C     C150 and C50 as one list (D201): the random 150, then the lowest 50 not among them, so that workers sharing
        it never search one draw twice; each record names the set that brought its draw.

In Parts A and B a worker K of W takes the units of its part whose position in the part's order is K - 1 modulo W; in
Part C, whose searches take hours, each draw goes in the part's order to whichever worker is free, by a claim file
(D205). Logs print a unit's status and number of runs, never its threshold. A worker stops before its next search
once the file results/stage17_STOP exists (D201), and goes on from there when started again.

Usage:
  python3 src/stage17_run.py list                                   # each part's units, counted
  python3 src/stage17_run.py work --part A --worker K --of W        # also B2L, C150, C50, C
  python3 src/stage17_run.py alg2 [--ahead 3]
  python3 src/stage17_run.py status                                 # progress and statuses, no threshold values
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import argparse
import glob
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_models as MD                # noqa: E402

RES = os.path.join(os.path.dirname(HERE), "results")
RUNS = os.path.join(RES, "stage17_runs")
PT, ST = MD.TESTS
N_PART_A = {PT: 250, ST: 250}             # A0.6 (D199 (5)): PT-Exp4 by the brief's rule, ST-Exp3 by the brief
N0 = 50000                                 # A0.6 (D199 (5)): Part B item 2's population, by the brief's rule
N_C50 = 50                                 # Part C's draws of A and B with the smallest EX in PT-Exp4 (the brief)
SAMPLES = ("A", "B", "AK", "AR", "AC")
PARTS = ("A", "B2L", "C150", "C50", "C")
STOP = os.path.join(RES, "stage17_STOP")      # its existence stops every worker before its next search (D201)
RUN_LIMIT_S = 24 * 3600.0                  # D206: a three-dimensional run of Part C past this much wall time raises,
                                           # so that its search ends as failed, recorded and counted (Stage 9's
                                           # 1,440 min on the base mesh, D96 (1))


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ------------------------------------------------------------------------------------------------ the units, in order
def units(part):
    """The units of a part in the order they are to be completed."""
    if part == "A":
        out = []
        for test in (PT, ST):
            n = N_PART_A[test]
            out += [(test, s, i) for i in range(n) for s in ("A", "B")]
            out += [(test, s, i) for s in ("AK", "AR", "AC") for i in range(n)]
        return out
    if part == "B2L":
        return list(range(N0))
    if part == "C150":
        return MD.part_c_random(N_PART_A[PT])
    if part == "C50":
        return lowest_ex(N_C50)
    if part == "C":
        first = units("C150")
        seen = set(first)
        return first + [j for j in units("C50") if j not in seen]
    raise ValueError(part)


def stopped():
    """Whether the stop file exists; read before every search."""
    return os.path.exists(STOP)


def mine(seq, worker, of):
    """The units of worker `worker` (1 to `of`): those at positions worker - 1 modulo `of`."""
    if not 1 <= worker <= of:
        raise ValueError("worker %r of %r" % (worker, of))
    return [u for k, u in enumerate(seq) if k % of == worker - 1]


# ------------------------------------------------------------------------------------------------ records
def _append(path, rec):
    with open(path, "a") as fh:
        fh.write(json.dumps(rec, default=float) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def read_lines(pattern):
    out = []
    for p in sorted(glob.glob(pattern)):
        for line in open(p):
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass                                  # a line cut short by a stopped worker
    return out


def thresholds(part):
    """The recorded thresholds of a part, keyed by (model, test, sample, i) for A, by pool position for C."""
    d = os.path.join(RUNS, "part" + part.lower())
    recs = read_lines(os.path.join(d, "thr_w*.jsonl"))
    if part == "a":
        return {(r["model"], r["test"], r["sample"], r["i"]): r for r in recs}
    return {(r["model"], r["test"], r["pool"]): r for r in recs}


def _compact(res):
    """A search's record without its per-run walls kept twice: the runs as (energy, event, time, peak, wall)."""
    keep = {k: res[k] for k in ("status", "lo_J", "hi_J", "E_J", "n_runs", "model", "test", "draw_key", "draw",
                                "wall_s_this_call", "wall_s_of_runs") if k in res}
    keep["runs"] = [[r["E_J"], r["event"], r["t_s"], r["peak_C"], r["wall_s"], r["from_record"]] for r in res["runs"]]
    for k in ("failed_at_J", "error"):
        if k in res:
            keep[k] = res[k]
    return keep


# ------------------------------------------------------------------------------------------------ the parts
def work_a(worker, of):
    d = os.path.join(RUNS, "parta")
    os.makedirs(d, exist_ok=True)
    log = MD.RunLog(d, worker)
    done = thresholds("a")
    designs = {test: MD.design(N_PART_A[test]) for test in (PT, ST)}
    path = os.path.join(d, "thr_w%d.jsonl" % worker)
    for test, s, i in mine(units("A"), worker, of):
        draw = designs[test][s][i]
        for model in ("lumped", "section"):
            if (model, test, s, i) in done:
                continue
            if stopped():
                print(_now(), "w%d" % worker, "stops: the stop file exists", flush=True)
                return
            res = MD.threshold(model, test, draw, log=log, label="partA_%s_%d" % (s, i))
            rec = dict(_compact(res), sample=s, i=i, worker=worker, finished_utc=_now())
            _append(path, rec)
            done[(model, test, s, i)] = rec
            print(_now(), "w%d" % worker, test, s, i, model, rec["status"], rec["n_runs"], "runs",
                  "%.0f s" % rec["wall_s_this_call"], flush=True)


def work_b2l(worker, of):
    d = os.path.join(RUNS, "partb")
    os.makedirs(d, exist_ok=True)
    done = {r["j"] for r in read_lines(os.path.join(d, "lumped_w*.jsonl"))}
    draws = MD.new_draws(N0)
    path = os.path.join(d, "lumped_w%d.jsonl" % worker)
    k = 0
    for j in mine(units("B2L"), worker, of):
        if j in done:
            continue
        if stopped():
            print(_now(), "w%d" % worker, "stops: the stop file exists", flush=True)
            break
        res = MD.threshold("lumped", PT, draws[j], log=None, label="partB2_%d" % j)
        rec = {"j": j, "status": res["status"], "lo_J": res["lo_J"], "hi_J": res["hi_J"], "E_J": res["E_J"],
               "n_runs": res["n_runs"], "wall_s": res["wall_s_this_call"], "draw_key": res["draw_key"],
               "runs": [[r["E_J"], r["event"]] for r in res["runs"]], "worker": worker}
        for key in ("failed_at_J", "error"):
            if key in res:
                rec[key] = res[key]
        _append(path, rec)
        k += 1
        if k % 500 == 0:
            print(_now(), "w%d" % worker, "B2L", k, "done this start", flush=True)
    print(_now(), "w%d" % worker, "B2L ends", k, "done this start", flush=True)


def _claimant_alive(pid, t):
    """Whether the process that made a claim at time t still runs; a process that took its pid later is not it."""
    import v12_laptop                          # the laptop launcher's own process check (Stage 5, unchanged)
    return v12_laptop.alive(pid, t + 1.0)


def _generations(cd, name):
    """The claim files of a unit by generation, {generation: path}: `name`.0.json, then one more for each takeover."""
    out = {}
    for p in glob.glob(os.path.join(glob.escape(cd), glob.escape(name) + ".*.json")):
        g = os.path.basename(p)[len(name) + 1:-len(".json")]
        if g.isdigit():
            out[int(g)] = p
    return out


def claim(d, name):
    """Claims the unit `name` of the part kept in folder d for this process (D205): True if it is now this process's,
    False if another process holds it or it is left alone. A claim is a file in d/claims, `name`.G.json, that only one
    process can make; the unit belongs to the process named in its latest generation G. A claim whose process has
    ended (a worker stopped, or one that failed part way) is taken over by making generation G + 1, so that of two
    workers taking over at once only one wins, and the next worker free takes the unit up, resuming from its recorded
    runs; a claim still being written (empty, and made under two minutes ago) is left to the worker making it. A unit
    taken over twice is left alone: a unit on which workers fail would otherwise stop them one after another, and the
    phase, incomplete after its two starts, stops and says so (D201). A claim file that cannot be made for a moment
    (held by another program) is tried again, up to three times in all, and then left for a later pass."""
    cd = os.path.join(d, "claims")
    os.makedirs(cd, exist_ok=True)
    for _ in range(3):
        gens = _generations(cd, name)
        g = max(gens) + 1 if gens else 0
        if gens:
            top = gens[max(gens)]
            try:
                with open(top) as fh:
                    info = json.load(fh)
            except (OSError, ValueError):
                info = None
            if not (isinstance(info, dict) and "pid" in info and "t" in info):
                info = None
            if info is None:
                try:
                    if time.time() - os.path.getmtime(top) < 120.0:
                        return False                   # being written by the worker that made it
                except OSError:
                    return False
            elif info["pid"] == os.getpid():
                return True
            elif _claimant_alive(info["pid"], info["t"]):
                return False
            if g > 2:
                return False                           # taken over twice already: left for the stop to report
        try:
            fd = os.open(os.path.join(cd, "%s.%d.json" % (name, g)), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            continue                                   # another worker made this generation first: look again
        except OSError:
            time.sleep(1.0)                            # held for a moment by another program (a scanner): again
            continue
        with os.fdopen(fd, "w") as fh:
            json.dump({"pid": os.getpid(), "t": time.time(), "utc": _now()}, fh)
            fh.flush()
            os.fsync(fh.fileno())
        return True
    return False


class RunLimit(RuntimeError):
    """A three-dimensional run of Part C past RUN_LIMIT_S of wall time (D206)."""


def limit_runs(limit_s, clock=time.time):
    """Makes every three-dimensional run of this process raise RunLimit at its first step after limit_s of wall time
    since its own first step (model time 0), so that its search ends as failed and is recorded as such (D206). The
    model's step-level rule is wrapped and what it returns is unchanged; installed again, the limit wraps the model's
    own rule, not itself. Returns the model's rule."""
    RX = MD.M15.RX
    orig = getattr(RX.choose_level, "orig", RX.choose_level)
    start = [None]

    def choose_level(t, H_max, k_prev):
        now = clock()
        if t == 0.0 or start[0] is None:
            start[0] = now
        elif now - start[0] > limit_s:
            raise RunLimit("the three-dimensional run passed its limit of %.0f s of wall time at model time %s s "
                           "(D206)" % (limit_s, t))
        return orig(t, H_max, k_prev)
    choose_level.orig = orig
    RX.choose_level = choose_level
    return orig


def work_c(part, worker, of):
    """Part C's E3 searches. Each draw is taken, in the part's order, by whichever worker is free (D205): a worker
    claims the first draw neither recorded nor claimed by a running worker, reads the records again, searches the draw
    unless it has been recorded meanwhile, and goes on until no draw is left to it; `of` names only the number of
    workers started."""
    limit_runs(RUN_LIMIT_S)
    d = os.path.join(RUNS, "partc")
    os.makedirs(d, exist_ok=True)
    log = MD.RunLog(d, worker)
    D = MD.design(N_PART_A[PT])
    path = os.path.join(d, "thr_w%d.jsonl" % worker)
    random150 = set(units("C150")) if part == "C" else None
    todo = units(part)
    while True:
        done = thresholds("c")
        left = [j for j in todo if ("resolved", PT, j) not in done]
        if not left:
            return
        if stopped():
            print(_now(), "w%d" % worker, "stops: the stop file exists", flush=True)
            return
        j = next((j for j in left if claim(d, "C%d" % j)), None)
        if j is None:
            print(_now(), "w%d" % worker, "ends: no draw left that it may take (each is held by a running worker or "
                  "was taken over twice)", flush=True)
            return
        done = thresholds("c")
        if ("resolved", PT, j) in done:
            continue
        res = MD.threshold("resolved", PT, MD.pool_draw(D, j), log=log, label="partC_%d" % j)
        by = part if part != "C" else ("C150" if j in random150 else "C50")
        rec = dict(_compact(res), pool=j, chosen_by=by, worker=worker, finished_utc=_now())
        _append(path, rec)
        done[("resolved", PT, j)] = rec
        print(_now(), "w%d" % worker, by, j, rec["status"], rec["n_runs"], "runs", "%.0f s" % rec["wall_s_this_call"],
              flush=True)


def lowest_ex(k):
    """The k pool positions of PT-Exp4's A and B with the smallest EX, ties by position; every draw of A and B must
    have its EX recorded, and a draw whose search did not end in a bracket or a zero is not eligible (D200)."""
    n = N_PART_A[PT]
    thr = thresholds("a")
    vals = []
    for j in range(2 * n):
        s, i = ("A", j) if j < n else ("B", j - n)
        r = thr.get(("section", PT, s, i))
        if r is None:
            raise RuntimeError("EX of %s %d in %s is not recorded yet" % (s, i, PT))
        if r["status"] in ("bracket", "zero"):
            vals.append((r["E_J"], j))
    return [j for _, j in sorted(vals)[:k]]


def status():
    out = {}
    a = thresholds("a")
    for test in (PT, ST):
        for model in ("lumped", "section"):
            for s in SAMPLES:
                recs = [r for (m, t, ss, _), r in a.items() if m == model and t == test and ss == s]
                st = {}
                for r in recs:
                    st[r["status"]] = st.get(r["status"], 0) + 1
                out["A %s %s %s" % (test, model, s)] = "%d of %d %s" % (len(recs), N_PART_A[test], st)
    pt = [r for (m, t, _s, _i), r in a.items() if t == PT]
    out["A PT-Exp4 core-hours of runs (the brief's limit is 200)"] = "%.1f over %d searches" % (
        sum(r.get("wall_s_of_runs") or 0.0 for r in pt) / 3600.0, len(pt))
    b = read_lines(os.path.join(RUNS, "partb", "lumped_w*.jsonl"))
    st = {}
    for r in b:
        st[r["status"]] = st.get(r["status"], 0) + 1
    out["B2L"] = "%d of %d %s" % (len({r["j"] for r in b}), N0, st)
    c = thresholds("c")
    out["C"] = "%d %s" % (len(c), sorted({r["chosen_by"] for r in c.values()}))
    for k, v in out.items():
        print(k, v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("list", "work", "alg2", "status"))
    ap.add_argument("--part", choices=PARTS)
    ap.add_argument("--worker", type=int, default=1)
    ap.add_argument("--of", type=int, default=1)
    ap.add_argument("--ahead", type=int, default=0, help="alg2: processes making runs ahead of their turn (D210)")
    a = ap.parse_args()
    if a.cmd == "list":
        for p in ("A", "B2L", "C150"):
            print(p, len(units(p)))
    elif a.cmd == "status":
        status()
    elif a.cmd == "alg2":
        import stage17_partb as PB
        PB.run_alg2(ahead=a.ahead)
    else:
        print(_now(), "worker", a.worker, "of", a.of, "starts part", a.part, flush=True)
        if a.part == "A":
            work_a(a.worker, a.of)
        elif a.part == "B2L":
            work_b2l(a.worker, a.of)
        else:
            work_c(a.part, a.worker, a.of)
        print(_now(), "worker", a.worker, "of", a.of, "ends part", a.part, flush=True)


if __name__ == "__main__":
    main()
