"""Stage 18, check V4's tests: a stand-in tree for the end-to-end trial of the independent read
(src/stage18_recheck.py). Test infrastructure only: it imports the stage's code, and is no part of the separate code,
which imports the standard library alone.

Made-up laptop records of Parts A and D in the real format, each search made by the stage's own search rule on a
made-up neighbour, so that every record holds its runs and can be replayed; a made-up table of ignition temperatures;
made-up repetitions of the plans with a cheap model beside the repository's 600 of brute force. Then the analysis's
files, by its functions with the stand-in's own directory (never by its commands, which write into the repository's
results). Nothing here is an outcome of Stage 18: no model is run, and the repository's results are checked to be as
they were.

The tests take the tree from `cached()`: built once under the system's temporary directory, in a folder named by a
hash of the code it runs and of the repository's results it reads, and used again while neither changes.

    python3 src/stage18_standin.py DIR      (builds the tree in DIR, which must not be in the repository)
"""
import hashlib
import calendar
import json
import math
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RESULTS = os.path.join(REPO, "results")
sys.path.insert(0, HERE)
import stage15_inputs as IN15              # noqa: E402
import stage17_models as MD                # noqa: E402
import stage17_run as RUN17                # noqa: E402
import stage18_analysis as AN              # noqa: E402
import stage18_partd as PD                 # noqa: E402
import stage18_run as RUN                  # noqa: E402
import stage18_search as SR                # noqa: E402

HOST = "LAPTOP-L491N5O5"
T0 = calendar.timegm((2026, 12, 13, 0, 0, 0))
WHOLE, MORE, KEPT = 24, 7, 22              # whole joint draws recorded, searches of the next, draws within the limit
PT, ST = MD.TESTS

# made-up endings of Part A, each on a test Stage 17 did not record: (joint draw, test) -> the neighbour's settings
EDGES_A = {(3, "M50_PT_Exp2"): {"T": 2.0e6},                                  # no runaway up to the ceiling
           (5, "M50_ST_Exp1"): {"T": -1.0},                                   # runs away with nothing delivered
           (7, "M50_PP_Exp3"): {"fail_after": 3},                             # a run breaks in the threshold's part
           (9, "M50_PP_Exp2"): {"N": 5.0e6},                                  # never by the measured time
           (11, "M50_SP_Exp1"): {"T": 6000.0, "N": 6000.0, "window": True},   # a late run above an early one
           (13, "M50_SP_Exp3"): {"T": 5000.0, "N": 15000.0, "fail_in": (8000.0, 14985.0)},   # the need's part breaks
           (15, "M50_SP_Exp2"): {"T": -1.0, "N": -1.0}}                       # by the time with nothing delivered
# made-up endings of Part D: (model, test, sample, row) -> the cheap model's settings
EDGES_D = {("E1", PT, "A", 17): {"c": -1.0}, ("E1c", ST, "B", 40): {"c": 2.0e6},
           ("E1", ST, "AK", 3): {"fail_after": 2}, ("E1c", PT, "A", 100): {"fail_after": 2}}


def stamp(k):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(T0 + k))


class Clock:
    k = 0


def neighbour(T, N, t_m, window=False, fail_after=None, fail_in=None):
    """A made-up neighbour: it runs away at E >= T; where the test propagated its C8 comes 5 s before the measured
    time at E >= N (in a window, only up to 1.15 N) and 70 s after it otherwise."""
    calls = [0]

    def run_at(E):
        e = round(float(E), 6)
        if fail_after is not None and calls[0] >= fail_after:
            raise RuntimeError("a made-up run that breaks, at %.6f J" % e)
        if fail_in is not None and fail_in[0] < e < fail_in[1]:
            raise RuntimeError("a made-up run that breaks, at %.6f J" % e)
        calls[0] += 1
        ev = e >= T
        t = None
        if ev:
            early = t_m is not None and (N <= e < 1.15 * N if window else e >= N)
            t = 300.0 if t_m is None else (t_m - 5.0 if early else t_m + 70.0)
        return {"event": ev, "t_s": t, "peak_C": 600.0 if ev else 140.0, "wall_s": None}
    return run_at


def logged(run_at, model, test, draw, dk, label, log, wall):
    """run_at with each run it makes given a wall time and written to the run log as the stage's workers write it."""
    def f(E):
        out = run_at(E)
        Clock.k += 1
        out["wall_s"] = wall * (1.0 + 0.1 * math.sin(Clock.k))
        log.append({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label, "E_search_J": E,
                    "E_run_J": round(float(E), 6), "out": dict(out), "worker": 1, "machine": {"host": HOST},
                    "finished_utc": stamp(Clock.k)})
        return out
    return f


def need_of_a_recorded(rec17, t_m, rng):
    """A made-up need for a test whose threshold's runs are Stage 17's: between the highest late and the lowest early
    recorded run, or at twice the highest recorded energy where none is early."""
    runs = [(float(x[0]), bool(x[1]), x[2]) for x in rec17["runs"]]
    early = [E for E, ev, t in runs if ev and t is not None and t <= t_m + SR.LATE_S]
    if not early:
        return 2.0 * max(E for E, _, _ in runs)
    hi = min(early)
    below = [E for E, ev, t in runs if E < hi]
    lo = max(below) if below else 0.0
    return lo + rng.uniform(0.15, 0.85) * (hi - lo)


def part_a(F, wall):
    """The search lines and the run lines of WHOLE joint draws and MORE searches of the next."""
    rng = random.Random(1812)
    Clock.k = 0
    thr17 = RUN17.thresholds("a")
    lines, log, runs_at_the_end_of = [], [], {}
    for u in range(16 * WHOLE + MORE):
        i, k = divmod(u, 16)
        if k == 0:
            g = rng.gauss(0.0, 1.0)
        test = AN.ORDER[k]
        draw = RUN.draw_of(F["design"], i, test)
        dk = MD.draw_key(draw)
        row = RUN.TABLE[test]
        t_m = row["time_s"] if row["propagated"] else None
        E_e = IN15.e_e(test)
        h, at_thr, more = rng.gauss(0.0, 1.0), rng.random() < 0.4, abs(rng.gauss(0.0, 0.25)) + 0.02
        label = "partA_%d" % i
        if test in RUN.RECORDED:
            rec17 = thr17[(SR.MODEL, test, RUN.RECORDED[test], i)]
            if rec17["draw_key"] != dk:
                raise RuntimeError("Stage 17's record of %s at row %d is not at the design's draw" % (test, i))
            made = neighbour(-math.inf, need_of_a_recorded(rec17, t_m, rng), t_m)
            run = SR.with_known(logged(made, SR.MODEL, test, draw, dk, label, log, wall), RUN.known_runs(rec17))
        else:
            T = F["nominal"][test]["threshold"]["E_J"] * math.exp(0.10 * g + 0.05 * h)
            s = {"T": T, "N": T if at_thr else T * (1.0 + more)}
            s.update(EDGES_A.get((i, test), {}))
            if "N" not in EDGES_A.get((i, test), {}) and "T" in EDGES_A.get((i, test), {}):
                s["N"] = s["T"]
            made = neighbour(s["T"], s["N"], t_m, s.get("window", False), s.get("fail_after"), s.get("fail_in"))
            run = logged(made, SR.MODEL, test, draw, dk, label, log, wall)
        res = SR.search(run, t_m=t_m, E_e=E_e)
        res.update({"model": SR.MODEL, "test": test, "propagated": bool(row["propagated"]), "t_m_s": t_m,
                    "E_e_J": E_e, "draw_key": dk, "draw": draw, "label": label, "wall_s_this_call": 0.5,
                    "wall_s_of_runs_made": float(sum(r["wall_s"] or 0.0 for r in res["runs"]
                                                     if not r["from_record"]))})
        lines.append(dict(RUN._compact(res), i=i, worker=1, machine={"host": HOST}, finished_utc=stamp(Clock.k)))
        if k == 15:
            runs_at_the_end_of[i] = len(log)
    return lines, log, runs_at_the_end_of


def value17(rec):
    return {"bracket": rec["E_J"], "zero": 0.0}.get(rec["status"])


def part_d():
    """The 5,000 search lines of the two cheap models and their run lines: each made-up threshold a share of
    Stage 17's EX at the unit with a little scatter, E1's looser than E1c's."""
    rng = random.Random(1813)
    thr17 = RUN17.thresholds("a")
    lines, log = [], []
    for test, s, i in PD.units():
        draw = PD.draw_for(thr17, test, s, i)
        dk = MD.draw_key(draw)
        ex = value17(thr17[(PD.EX, test, s, i)])
        base = ex if ex else 5000.0
        for model in PD.MODELS:
            share, scatter, wall = (0.82, 0.12, 0.80) if model == "E1" else (0.97, 0.04, 0.64)
            e = dict({"c": share * base * math.exp(scatter * rng.gauss(0.0, 1.0))}, **EDGES_D.get((model, test, s, i), {}))
            label = "partD_%s_%d" % (s, i)
            made = neighbour(e["c"], e["c"], None, fail_after=e.get("fail_after"))
            res = MD.search(logged(made, model, test, draw, dk, label, log, wall))
            res.update({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label,
                        "wall_s_this_call": 0.1,
                        "wall_s_of_runs_made": float(sum(r["wall_s"] or 0.0 for r in res["runs"]
                                                         if not r["from_record"]))})
            lines.append(dict(RUN._compact(res), sample=s, i=i, worker=1, machine={"host": HOST},
                              finished_utc=stamp(Clock.k)))
    return lines, log


def write_lines(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        for r in lines:
            fh.write(json.dumps(r, default=float) + "\n")


def tign(F):
    """A made-up ignition temperature for each kinetic draw of the hundred joint draws asked for, the same for the
    same kinetics, and none for the kinetics of joint draw 4."""
    none = tuple(F["design"]["draws"][4]["kin"])
    rows = []
    for i, d in enumerate(F["design"]["draws"][:100]):
        kin = tuple(d["kin"])
        rows.append({"i": i, "kin": list(kin),
                     "T_ign_C": None if kin == none else 172.0 + 0.25 * ((7 * kin[0] + 3 * kin[1] + kin[2]) % 41)})
    return {"n": 100, "rows": rows}


def records(res):
    F = AN.fixed()
    _, _, ends = part_a(F, 1.0)
    wall = 200.0 * 3600.0 * 1.40 / (0.5 * (ends[KEPT - 1] + ends[KEPT]))
    lines, log, ends = part_a(F, wall)
    c = RUN.count(log, {(r["i"], r["test"]): r for r in lines}, F["n"])
    assert c["kept_n"] == KEPT, c
    d = os.path.join(res, "stage18_runs", "parta")
    write_lines(os.path.join(d, "srch_w1.jsonl"), lines)
    write_lines(os.path.join(d, "runs_w1.jsonl"), log)
    with open(os.path.join(res, "stage18_tign.json"), "w") as fh:
        json.dump(tign(F), fh, indent=1)
    dl, dlog = part_d()
    d = os.path.join(res, "stage18_runs", "partd")
    write_lines(os.path.join(d, "srch_w1.jsonl"), dl)
    write_lines(os.path.join(d, "runs_w1.jsonl"), dlog)
    st = {}
    for r in lines:
        k = (r["threshold"]["status"], r["need"]["status"] if r["need"] else "-")
        st[k] = st.get(k, 0) + 1
    print("part A: %d searches, %d made-up runs, %.1f s a run, kept %d, counted %.1f h; endings %s"
          % (len(lines), len(log), wall, c["kept_n"], c["counted_h"], st))
    sd = {}
    for r in dl:
        sd[r["status"]] = sd.get(r["status"], 0) + 1
    print("part D: %d searches, %d made-up runs; endings %s" % (len(dl), len(dlog), sd))


def plans(res):
    """The repository's 600 repetitions of brute force, and made-up repetitions of each plan with a cheap model
    that can be computed: errors with a spread that is a set share of brute force's at the budget, one estimate
    that is not a number."""
    D = json.load(open(os.path.join(res, "stage18_partD.json")))
    d = os.path.join(res, "stage18_runs", "partd_plans")
    os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(RESULTS, "stage18_runs", "partd_plans", "w1.jsonl"), os.path.join(d, "w1.jsonl"))
    brute = RUN17.read_lines(os.path.join(d, "w1.jsonl"))
    rng = random.Random(1814)
    share = {"E1|all": 1.25, "E1|half": 1.12, "E1c|all": 0.93, "E1c|half": 1.04}
    out = []
    for b in AN.BUDGETS_H:
        mine = [r for r in brute if r["budget_h"] == b and r["plan"] == "brute"]
        rmse = math.sqrt(sum((r["estimate_J"] - r["target_J"]) ** 2 for r in mine) / len(mine))
        for plan in AN.PLANS_D[1:]:
            if not D["item4"]["counts"][str(b)][plan]["computable"]:
                continue
            for k in range(AN.N_REPS_D):
                target = 5300.0 + 15.0 * rng.gauss(0.0, 1.0)
                est = target + share[plan] * rmse * rng.gauss(0.0, 1.0)
                if (b, plan, k) == (200, "E1|half", 77):
                    est = math.nan
                out.append({"estimate_J": est, "target_J": target, "converged": k % 50 != 7, "budget_h": b,
                            "plan": plan, "k": k, "wall_s": 1.0, "worker": 2, "finished_utc": stamp(900000 + len(out))})
    write_lines(os.path.join(d, "w2.jsonl"), out)
    print("plans: %d made-up repetitions of plans with a cheap model" % len(out))


def files(res):
    t0 = time.time()
    AN.file_a(res)
    print("file_a %.0f s" % (time.time() - t0), flush=True)
    AN.file_b(res, workers=3, n_replicates=40)
    print("file_b %.0f s" % (time.time() - t0), flush=True)
    AN.file_c(res)
    print("file_c %.0f s" % (time.time() - t0), flush=True)
    AN.file_d(res, n_reps=4, sizes=(150,), n_boot=20)
    print("file_d %.0f s" % (time.time() - t0), flush=True)
    plans(res)
    AN.file_plans(res)
    print("file_plans %.0f s" % (time.time() - t0), flush=True)
    card = AN.file_scorecard(res)
    print("file_scorecard %.0f s" % (time.time() - t0), card["counts"], flush=True)


def listing(d):
    out = {}
    for root, _, names in os.walk(d):
        for n in names:
            p = os.path.join(root, n)
            st = os.stat(p)
            out[os.path.relpath(p, d)] = (st.st_size, st.st_mtime_ns)
    return out


OWN = ("stage18_recheck", "stage18_mutations", "test_stage18")       # the separate code, its tests, their record


def key():
    """A hash of the code the tree is built by (every module of src/ but the separate code, its tests and the planted
    defects' harness) and of the repository's results it may read (their names, sizes and times; the files the
    separate code and the planted defects' harness write left out)."""
    h = hashlib.sha256()
    for f in sorted(os.listdir(HERE)):
        if f.endswith(".py") and not f.startswith(OWN):
            h.update(f.encode() + b"\0" + open(os.path.join(HERE, f), "rb").read() + b"\0")
    for rel, (size, mtime) in sorted(listing(RESULTS).items()):
        if not os.path.basename(rel).startswith(OWN):
            h.update(("%s %d %d\n" % (rel, size, mtime)).encode())
    return h.hexdigest()[:16]


def build(res):
    """The stand-in's records and the analysis's files from them, in res; the repository's results unchanged."""
    real = os.path.realpath(res)
    if real == os.path.realpath(REPO) or real.startswith(os.path.realpath(REPO) + os.sep):
        raise SystemExit("the stand-in is built outside the repository, not in %s" % res)
    before = listing(RESULTS)
    os.makedirs(res, exist_ok=True)
    records(res)
    files(res)
    if listing(RESULTS) != before:
        raise RuntimeError("the repository's results changed while the stand-in was built")
    return res


def cached():
    """The stand-in's tree for this code and these results, built once under the temporary directory."""
    final = os.path.join(tempfile.gettempdir(), "stage18_standin_" + key())
    if os.path.isfile(os.path.join(final, "stage18_scorecard.json")):
        return final
    work = tempfile.mkdtemp(prefix="stage18_standin_building_")
    build(work)
    try:
        os.rename(work, final)
    except OSError:                             # built meanwhile by another process: that one is kept
        shutil.rmtree(work, ignore_errors=True)
    return final


if __name__ == "__main__":
    build(sys.argv[1])
    print("the repository's results are as they were")
