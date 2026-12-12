"""Stage 18, the joint draws and the runs of Parts A0 and A (Brief 37; DECISIONS.md D211), by resumable workers.

Every search is `stage18_search.search` on the archive's reactive cross-section (`stage17_models.run_section`,
unchanged): the threshold by A2's rule and, where the test propagated, the need by step 16's rule, on the same runs,
each run recorded as it ends, so that a worker stopped part way through a search resumes from its last recorded run.

The joint draws (the brief: one K and one R for all sixteen tests, one C for each test, drawn independently). Joint
draw i takes K and R from row i of Stage 17's sample A, read from Stage 17's records and not generated again (the
laptop's exp() differs from this machine's in the last bit for some contacts, D207 (2)). M50_PT_Exp4 takes that row's
own contact and M50_ST_Exp3 the contact of row i of sample AC, which is sample B's, drawn independently of A's: both
thresholds, with every run and its time of C8, are in Stage 17's records, and their runs are read, not made. The
other fourteen tests take contacts from a new stream, numpy.random.default_rng([20261212, 1]).random((250, 14)),
column j for the j-th of those tests in the table's order, uniform in the logarithm over D36's range. The design is
written to results/stage18_design.json, and every machine takes its draws from that file as written.

The parts:
  nominal   Part A0 items 3 and 4: the sixteen tests at the nominal draw (`stage17_models.NOMINAL`), timed.
  A         Part A: the sixteen tests at each of n joint draws, in the order of the joint draws, all sixteen tests of
            joint draw 0, then of 1, and so on, so that a stop leaves completed joint draws first. A worker starts
            no search once the counted core-hours of Part A's recorded runs have passed the limit (`run_costs`,
            the laptop's hours divided by 1.40, D203 (5)); which joint draws are then kept is read from the records
            by `count`.

A worker K of W takes the units of its part at positions K - 1 modulo W. Logs print a unit's statuses and number of
runs, never its energies. A worker stops before its next search once the file results/stage18_STOP exists, and goes
on from there when started again.

Usage:
  python3 src/stage18_run.py design                                  # results/stage18_design.json
  python3 src/stage18_run.py nominal --worker K --of W
  python3 src/stage18_run.py work --worker K --of W [--n N]          # Part A
  python3 src/stage18_run.py status
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import argparse
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_models as MD                # noqa: E402
import stage17_run as RUN17                # noqa: E402
import stage15_inputs as IN15              # noqa: E402
import stage18_search as SR                # noqa: E402

RES = os.path.join(os.path.dirname(HERE), "results")
RUNS = os.path.join(RES, "stage18_runs")
DESIGN = os.path.join(RES, "stage18_design.json")
STOP = os.path.join(RES, "stage18_STOP")      # its existence stops every worker before its next search
SEED = 20261212                            # the new contacts' stream is numpy.random.default_rng([SEED, 1])
N_MAX = 250                                # the rows of Stage 17's sample A
PT, ST = MD.TESTS
RECORDED = {PT: "A", ST: "AC"}             # the Stage 17 sample whose records hold each of these tests' thresholds
TABLE = IN15.tests()
N_PART_A = None                            # A0 item 5 sets it by the brief's rule (results/stage18_a0_costs.json)
LIMIT_H = 200.0                            # Part A's limit, in core-hours counted as D203 (5) counts them
HOSTS = {"vm": 1.0, "LAPTOP-L491N5O5": 1.40}      # each machine's hours per hour of this machine (D203 (4), (5))


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ------------------------------------------------------------------------------------------------ the joint draws
def design(n, seed=SEED, n_max=N_MAX):
    """The first n joint draws: K and R of Stage 17's sample A as recorded, the two recorded tests' contacts, and the
    fourteen new contacts (module docstring). Generated for n_max so that a smaller n is a prefix."""
    if n > n_max:
        raise ValueError("n > n_max")
    thr = RUN17.thresholds("a")
    others = [t for t in IN15.TEST_ORDER if t not in RECORDED]
    U = np.random.default_rng([seed, 1]).random((n_max, len(others)))
    l0, l1 = math.log(MD.H_C_RANGE[0]), math.log(MD.H_C_RANGE[1])
    draws = []
    for i in range(n):
        a = thr[(SR.MODEL, PT, RECORDED[PT], i)]["draw"]
        ac = thr[(SR.MODEL, ST, RECORDED[ST], i)]["draw"]
        if list(a["kin"]) != list(ac["kin"]) or any(a[k] != ac[k] for k in ("k_r", "k_z", "c_roll")):
            raise RuntimeError("row %d of samples A and AC do not share K and R in Stage 17's records" % i)
        h = {PT: a["h_c"], ST: ac["h_c"]}
        for j, t in enumerate(others):
            h[t] = float(math.exp(l0 + (l1 - l0) * U[i, j]))
        draws.append({"i": i, "kin": [int(k) for k in a["kin"]], "k_r": a["k_r"], "k_z": a["k_z"],
                      "c_roll": a["c_roll"], "h_c": {t: h[t] for t in IN15.TEST_ORDER}})
    return {"seed": seed, "n": n, "n_max": n_max, "recorded": dict(RECORDED), "new_contact_tests": others,
            "draws": draws}


def draw_of(D, i, test):
    """The draw of one test in joint draw i, as the models take it: K, R and that test's contact."""
    d = D["draws"][i]
    return {"kin": list(d["kin"]), "k_r": d["k_r"], "k_z": d["k_z"], "c_roll": d["c_roll"], "h_c": d["h_c"][test]}


def write_design(D, path=None):
    path = path or DESIGN
    with open(path, "w") as fh:
        json.dump(D, fh, indent=0)
        fh.write("\n")


def read_design(path=None):
    return json.load(open(path or DESIGN))


# ------------------------------------------------------------------------------------------------ records
def known_runs(rec):
    """The runs of a Stage 17 search record, [energy, event, time of C8, peak, wall, read], as known runs: the
    energy rounded to the microjoule, as the runs are made, -> the outcome."""
    return {round(float(x[0]), 6): {"event": bool(x[1]), "t_s": x[2], "peak_C": x[3], "wall_s": x[4]}
            for x in rec["runs"]}


def searches(part):
    """The recorded searches of a part, keyed by (joint draw, test); the nominal draw's are keyed ("nominal", test)."""
    recs = RUN17.read_lines(os.path.join(RUNS, part, "srch_w*.jsonl"))
    return {(r["i"], r["test"]): r for r in recs}


def _compact(res):
    """A search's record with its runs as [energy, event, time of C8, peak, wall, read from a record]."""
    keep = {k: res[k] for k in res if k != "runs"}
    keep["runs"] = [[r["E_J"], r["event"], r["t_s"], r["peak_C"], r["wall_s"], r["from_record"]] for r in res["runs"]]
    return keep


# ------------------------------------------------------------------------------------------------ one search
def one(test, draw, log=None, label=None, known=None):
    """The one search for one test at one draw on the archive's cross-section: the test's measured time and fitted
    ejected energy from the tests' table, each run read from the log or from `known` where it was made before, and
    recorded in the log as it ends otherwise."""
    row = TABLE[test]
    t_m = row["time_s"] if row["propagated"] else None
    E_e = IN15.e_e(test)
    dk = MD.draw_key(draw)
    sec = [None]
    host = MD.machine()

    def run_at(E):
        e = round(float(E), 6)
        if log is not None:
            rec = log.get(SR.MODEL, test, dk, e)
            if rec is not None:
                return dict(rec["out"], from_record=True)
        if known is not None and e in known:
            return dict(known[e], from_record=True)
        if sec[0] is None:
            sec[0] = MD.section(draw)
        out = MD.run_section(test, draw, e, sec[0])
        if log is not None:
            log.add({"model": SR.MODEL, "test": test, "draw_key": dk, "draw": draw, "label": label, "E_search_J": E,
                     "E_run_J": e, "out": out, "worker": log.worker, "machine": host, "finished_utc": _now()})
        return out

    t0 = time.time()
    res = SR.search(run_at, t_m=t_m, E_e=E_e)
    res.update({"model": SR.MODEL, "test": test, "propagated": bool(row["propagated"]), "t_m_s": t_m, "E_e_J": E_e,
                "draw_key": dk, "draw": draw, "label": label, "wall_s_this_call": time.time() - t0,
                "wall_s_of_runs_made": float(sum(r["wall_s"] or 0.0 for r in res["runs"] if not r["from_record"]))})
    return res


# ------------------------------------------------------------------------------------------------ the cost
def run_costs(part, hosts=None):
    """The cost of a part's recorded runs, from the run logs: each search's wall time (the sum over its recorded
    runs, whichever call made them: a search stopped and started again reads its earlier runs, so the call that ends
    it has made only the last ones), the hours measured on each machine, and the hours counted as D203 (5) counts
    them, the laptop's divided by 1.40 and this machine's as they are. A run on a machine with no ratio is refused."""
    hosts = HOSTS if hosts is None else hosts
    by, measured, counted, n = {}, {}, 0.0, 0
    for r in RUN17.read_lines(os.path.join(RUNS, part, "runs_*.jsonl")):
        host = r["machine"]["host"]
        if host not in hosts:
            raise ValueError("a run on a machine with no ratio: %r" % host)
        w = float(r["out"]["wall_s"])
        s = by.setdefault((r["label"], r["test"]), {"wall_s": 0.0, "counted_s": 0.0, "n_runs": 0})
        s["wall_s"] += w
        s["counted_s"] += w / hosts[host]
        s["n_runs"] += 1
        measured[host] = measured.get(host, 0.0) + w / 3600.0
        counted += w / hosts[host] / 3600.0
        n += 1
    return {"by_search": by, "measured_h": measured, "counted_h": counted, "n_runs": n, "ratios": dict(hosts)}


def count(runs, srch, n, tests=None, limit_h=None, hosts=None):
    """The limit applied to Part A's records, as Stage 17's count was (D203 (5)). runs: the run records; srch: the
    search records keyed (joint draw, test); n: the joint draws asked for. The runs are taken in the order they
    ended, each at its counted hours; passed_at is the end of the run that took the count past the limit (None if
    none did). A joint draw is complete when all its tests' searches are recorded, and complete in time when none of
    them ended after passed_at. kept_n is the number of joint draws from the first of the design onward that are
    complete in time: the brief's stop at a completed joint draw, all sixteen tests of it."""
    tests = list(IN15.TEST_ORDER) if tests is None else list(tests)
    limit_h = LIMIT_H if limit_h is None else limit_h
    hosts = HOSTS if hosts is None else hosts
    rows, measured = [], {}
    for r in runs:
        host = r["machine"]["host"]
        if host not in hosts:
            raise ValueError("a run on a machine with no ratio: %r" % host)
        h = float(r["out"]["wall_s"]) / 3600.0
        measured[host] = measured.get(host, 0.0) + h
        rows.append((r["finished_utc"], h / hosts[host]))
    rows.sort(key=lambda x: x[0])
    total, passed_at = 0.0, None
    for t, h in rows:
        total += h
        if passed_at is None and total > limit_h:
            passed_at = t
    ends = {i: max(srch[(i, t)]["finished_utc"] for t in tests)
            for i in range(n) if all((i, t) in srch for t in tests)}
    kept = 0
    while kept in ends and (passed_at is None or ends[kept] <= passed_at):
        kept += 1
    return {"limit_h": limit_h, "ratios": dict(hosts), "runs": len(rows), "measured_h": measured,
            "counted_h": total, "passed_at": passed_at, "complete": sorted(ends), "kept_n": kept, "asked_n": n}


# ------------------------------------------------------------------------------------------------ the parts
def units(n):
    """Part A's units in the order they are to be completed: every test of joint draw 0, then of 1, and so on."""
    return [(i, t) for i in range(n) for t in IN15.TEST_ORDER]


mine = RUN17.mine


def stopped():
    return os.path.exists(STOP)


def _work(part, todo, draw_for, known_for, worker, label, limited=False):
    d = os.path.join(RUNS, part)
    os.makedirs(d, exist_ok=True)
    log = MD.RunLog(d, worker)
    done = searches(part)
    path = os.path.join(d, "srch_w%d.jsonl" % worker)
    for i, test in todo:
        if (i, test) in done:
            continue
        if stopped():
            print(_now(), "w%d" % worker, "stops: the stop file exists", flush=True)
            return
        if limited:
            h = run_costs(part)["counted_h"]
            if h > LIMIT_H:
                print(_now(), "w%d" % worker, "stops: %.1f counted core-hours of runs, past the limit of %.0f"
                      % (h, LIMIT_H), flush=True)
                return
        res = one(test, draw_for(i, test), log=log, label=label(i), known=known_for(i, test))
        rec = dict(_compact(res), i=i, worker=worker, machine=MD.machine(), finished_utc=_now())
        RUN17._append(path, rec)
        done[(i, test)] = rec
        print(_now(), "w%d" % worker, i, test, "threshold", rec["threshold"]["status"],
              "need", rec["need"]["status"] if rec["need"] else "-", rec["n_runs"], "runs",
              "%.0f s" % rec["wall_s_this_call"], flush=True)


def work_a(worker, of, n=None):
    """Part A for one worker: its share of the sixteen tests at each of the first n joint draws of the design file."""
    n = N_PART_A if n is None else n
    if n is None:
        raise RuntimeError("the number of joint draws is not set: give --n")
    D = read_design()
    if len(D["draws"]) < n:
        raise RuntimeError("the design file holds %d joint draws, fewer than %d" % (len(D["draws"]), n))
    thr = RUN17.thresholds("a")

    def known_for(i, test):
        if test not in RECORDED:
            return None
        rec = thr[(SR.MODEL, test, RECORDED[test], i)]
        if rec["draw_key"] != MD.draw_key(draw_of(D, i, test)):
            raise RuntimeError("Stage 17's record of %s at row %d is not at the design's draw" % (test, i))
        return known_runs(rec)

    _work("parta", mine(units(n), worker, of), lambda i, t: draw_of(D, i, t), known_for, worker,
          lambda i: "partA_%d" % i, limited=True)


def work_nominal(worker, of):
    """Part A0 items 3 and 4: the sixteen tests at the nominal draw. A worker first makes one short run so that the
    compiled kernels are built before any timed run (recorded as warm-up; it enters no cost), as Stage 17's A0 did."""
    d = os.path.join(RUNS, "a0")
    os.makedirs(d, exist_ok=True)
    t0 = time.time()
    MD.run_section(PT, MD.NOMINAL, 0.0, t_end=2.0)
    json.dump({"worker": worker, "warm_up_s": time.time() - t0, "finished_utc": _now(), "machine": MD.machine()},
              open(os.path.join(d, "warm_up_w%d.json" % worker), "w"), indent=1)
    todo = mine([("nominal", t) for t in IN15.TEST_ORDER], worker, of)
    _work("a0", todo, lambda i, t: dict(MD.NOMINAL), lambda i, t: None, worker, lambda i: "a0_nominal")


def status():
    for part in ("a0", "parta"):
        got = searches(part)
        st = {}
        for r in got.values():
            k = (r["threshold"]["status"], r["need"]["status"] if r["need"] else "-")
            st[k] = st.get(k, 0) + 1
        c = run_costs(part)
        print(part, len(got), "searches", st, "%d runs, %.2f core-hours counted (measured: %s)"
              % (c["n_runs"], c["counted_h"], {k: round(v, 2) for k, v in c["measured_h"].items()}))
    a = searches("parta")
    full = sorted(i for i in {i for i, _ in a} if all((i, t) in a for t in IN15.TEST_ORDER))
    print("parta: joint draws complete:", len(full))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("design", "nominal", "work", "status"))
    ap.add_argument("--worker", type=int, default=1)
    ap.add_argument("--of", type=int, default=1)
    ap.add_argument("--n", type=int, default=None)
    a = ap.parse_args()
    if a.cmd == "design":
        D = design(N_MAX)
        write_design(D)
        print("wrote", DESIGN, len(D["draws"]), "joint draws", "sha256", IN15.sha256_file(DESIGN))
    elif a.cmd == "status":
        status()
    else:
        print(_now(), "worker", a.worker, "of", a.of, "starts", a.cmd, flush=True)
        if a.cmd == "nominal":
            work_nominal(a.worker, a.of)
        else:
            work_a(a.worker, a.of, a.n)
        print(_now(), "worker", a.worker, "of", a.of, "ends", a.cmd, flush=True)


if __name__ == "__main__":
    main()
