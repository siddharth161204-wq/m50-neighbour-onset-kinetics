"""Stage 18, Part D (Brief 37; DECISIONS.md D213 to D215): the two cheap models' thresholds at the draws of Stage 17's
five samples, by resumable workers.

Every threshold is A2's rule (`stage17_models.search`) over the run of a frozen cheap model (`stage18_cheap.runner`: E1,
the slab, and E1c, the cross-section on the frozen rung of its ladder), each run made at the energy rounded to the
microjoule and recorded as it ends under the model's own name, so that a search stopped part way resumes from its last
recorded run and no run of one model answers for another's. The units are Stage 17's Part A units, (test, sample, row)
in its own order of completion: in each test the samples A and B draw by draw, which are the pool, then AK, then AR,
then AC. A unit's draw is the draw of Stage 17's record of EX at that unit, read from the record and not generated
anew, so that each cheap threshold stands beside an EX at the very same draw. Both models are searched at each unit.

A worker K of W takes the units at positions K - 1 modulo W. Its first act is one short run of each model at the
nominal draw, so that the compiled kernels are built before any recorded run; it is recorded as warm-up and enters no
record of a search. A worker stops before its next search once the file results/stage18_STOP exists, and goes on from
there when started again. A search that fails is recorded as failed, with the energy and the error, and is not made
again (the brief: a repair is registered before the draw is run again). Logs print a search's status and number of
runs, never its threshold.

Usage:
  python3 src/stage18_partd.py work --worker K --of W
  python3 src/stage18_partd.py status
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_models as MD                # noqa: E402
import stage17_run as RUN17                # noqa: E402
import stage18_cheap as CH                 # noqa: E402
import stage18_run as RUN                  # noqa: E402

MODELS = CH.MODELS                         # ("E1", "E1c")
RUNS = os.path.join(RUN.RUNS, "partd")
STOP = RUN.STOP                            # the stage's one stop file, shared with Part A's workers
N = 250                                    # the draws of each of Stage 17's five samples in each test
EX = "section"                             # the model whose records give each unit its draw


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def units(n=N):
    """The units (test, sample, row) in the order they are to be completed: Stage 17's Part A's own order."""
    out = []
    for test in MD.TESTS:
        out += [(test, s, i) for i in range(n) for s in ("A", "B")]
        out += [(test, s, i) for s in ("AK", "AR", "AC") for i in range(n)]
    return out


def draw_for(thr, test, sample, i):
    """The draw of a unit: that of Stage 17's record of EX there (thr: `stage17_run.thresholds("a")`)."""
    rec = thr.get((EX, test, sample, i))
    if rec is None:
        raise RuntimeError("no record of EX in %s, sample %s, row %d" % (test, sample, i))
    if MD.draw_key(rec["draw"]) != rec["draw_key"]:
        raise RuntimeError("Stage 17's record of EX in %s, sample %s, row %d does not give its own draw's key"
                           % (test, sample, i))
    return rec["draw"]


def one(model, test, draw, log=None, label=None):
    """One threshold of one cheap model in one test at one draw by A2's rule, each run read from the log where it was
    made before and recorded in the log as it ends otherwise."""
    run = CH.runner(model, test, draw)                # refuses a model that is not one of the two, and an unfrozen one
    dk = MD.draw_key(draw)
    host = MD.machine()

    def run_at(E):
        e = round(float(E), 6)
        if log is not None:
            rec = log.get(model, test, dk, e)
            if rec is not None:
                return dict(rec["out"], from_record=True)
        out = run(e)
        if log is not None:
            log.add({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label, "E_search_J": E,
                     "E_run_J": e, "out": out, "worker": log.worker, "machine": host, "finished_utc": _now()})
        return out

    t0 = time.time()
    res = MD.search(run_at)
    res.update({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label,
                "wall_s_this_call": time.time() - t0,
                "wall_s_of_runs_made": float(sum(r["wall_s"] or 0.0 for r in res["runs"] if not r["from_record"]))})
    return res


def searches():
    """The recorded searches, keyed by (model, test, sample, row)."""
    recs = RUN17.read_lines(os.path.join(RUNS, "srch_w*.jsonl"))
    return {(r["model"], r["test"], r["sample"], r["i"]): r for r in recs}


def stopped():
    return os.path.exists(STOP)


def warm_up(worker):
    """One short run of each model at the nominal draw: the compiled kernels, before any recorded run."""
    t0 = time.time()
    nominal = dict(MD.NOMINAL)
    rung = CH.frozen()["E1c"]
    MD.run_section(MD.TESTS[0], nominal, 0.0, CH.slab(nominal), t_end=2.0)
    CH.run_coarse(MD.TESTS[0], nominal, 0.0, CH.coarse_section(nominal, rung["refine"]), rung["mult"], t_end=2.0)
    with open(os.path.join(RUNS, "warm_up_w%d.json" % worker), "w") as fh:
        json.dump({"worker": worker, "warm_up_s": time.time() - t0, "finished_utc": _now(),
                   "machine": MD.machine()}, fh, indent=1)


def work(worker, of, n=N):
    """Part D's searches for one worker: both cheap models at its share of the units."""
    os.makedirs(RUNS, exist_ok=True)
    warm_up(worker)
    log = MD.RunLog(RUNS, worker)
    done = searches()
    thr = RUN17.thresholds("a")
    path = os.path.join(RUNS, "srch_w%d.jsonl" % worker)
    for test, s, i in RUN17.mine(units(n), worker, of):
        draw = draw_for(thr, test, s, i)
        for model in MODELS:
            if (model, test, s, i) in done:
                continue
            if stopped():
                print(_now(), "w%d" % worker, "stops: the stop file exists", flush=True)
                return
            res = one(model, test, draw, log=log, label="partD_%s_%d" % (s, i))
            rec = dict(RUN._compact(res), sample=s, i=i, worker=worker, machine=MD.machine(), finished_utc=_now())
            RUN17._append(path, rec)
            done[(model, test, s, i)] = rec
            print(_now(), "w%d" % worker, test, s, i, model, rec["status"], rec["n_runs"], "runs",
                  "%.1f s" % rec["wall_s_this_call"], flush=True)


def status():
    got = searches()
    st = {}
    for (model, test, _, _), r in got.items():
        k = (model, test, r["status"])
        st[k] = st.get(k, 0) + 1
    print("partd", len(got), "of", len(units()) * len(MODELS), "searches")
    for k in sorted(st):
        print("  %-4s %-12s %-8s %d" % (k + (st[k],)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("work", "status"))
    ap.add_argument("--worker", type=int, default=1)
    ap.add_argument("--of", type=int, default=1)
    a = ap.parse_args()
    if a.cmd == "status":
        status()
    else:
        print(_now(), "worker", a.worker, "of", a.of, "starts Part D", flush=True)
        work(a.worker, a.of)
        print(_now(), "worker", a.worker, "of", a.of, "ends Part D", flush=True)


if __name__ == "__main__":
    main()
