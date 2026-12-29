"""Stage 20 (Brief 46), Part A0 item 14: the checks made before the predictions, each with its tolerance fixed here
before it was run. Nothing here is a run in a new configuration: X1 to X3 repeat archived runs.

  X1  the nominal draw's constant-flux runs of Stage 19 (every flux its searches of tests 4 to 6 used, to 5 s): each
      node's first crossing of 132 C repeated run for run. Tolerance 1e-9 s, and "never" where the archive has never.
  X2  eight of Stage 19's nominal threshold runs: C8 and C1 repeated. Tolerance 1e-9 s.
  X3  the footprint code with the whole facing half is the archive: (a) the cross-section's clipped shares against its
      own array, 1e-14 relative; (b) the three-dimensional shares' areas within 0.1 % of the exact ones; (c) the
      three-dimensional runner with this stage's share repeats step 16's archived run of M50_SP_Exp3 at 4,056.9 J,
      C8 within 1e-6 s.
  X4  the flux that follows a reading, on made-up histories (stage20_inverse.selftest).
  X5  the balance (stage20_balance.selftest).
  X6  (a) a run cut into pieces and (b) a search stopped, killed and resumed give the unbroken outcome, identically.
Usage: python3 src/stage20_checks.py x1 K OF | x2 | x3 | x4 K | x5 | x6a | x6b | collect
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")
import glob
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage15_model as M15                # noqa: E402
import stage17_models as MD                # noqa: E402
import stage19_inputs as IN                # noqa: E402
import stage19_run as RUN                  # noqa: E402
import stage20_section as S20              # noqa: E402

OUT = os.path.join(IN.RES, "stage20_checks")
A_HALF = S20.footprint_area(math.pi / 2)


def save(name, d):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".json"), "w") as fh:
        json.dump(d, fh, indent=1, default=float)
        fh.write("\n")
    print(name, "pass" if d["pass"] else "FAIL")


def nominal_section(footprint="half", cfg=None):
    cfg = IN.CENTRAL if cfg is None else cfg
    return S20.section_at(IN.NOMINAL, footprint, h_conv=cfg["h"], eps=cfg["eps"], g_fr4=IN.FR4_CASES[cfg["fr4"]],
                          ring=True, ring_kernel=RUN.ring_W())


def archived(part, **want):
    out = []
    for p in glob.glob(os.path.join(RUN.RUNS, part, "w*.jsonl")):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                if all((r["draw"]["i"] if k == "draw" else r.get(k)) == v for k, v in want.items()):
                    out.append(r)
    return out


def crossing(t, x, level):
    above = np.nonzero(x >= level)[0]
    if not len(above):
        return None
    i = int(above[0])
    return float(t[i]) if i == 0 else float(t[i - 1] + (t[i] - t[i - 1]) * (level - x[i - 1]) / (x[i] - x[i - 1]))


def x1(k, of):
    """Part k of `of`: every of-th of the 307 runs, the three tests' one after another, all on one section."""
    todo = [(test, q, old) for test in (4, 5, 6) for q, old in
            sorted(archived("F", draw="nominal", test=test)[0]["out"]["cache"].items(), key=lambda kv: float(kv[0]))][k::of]
    sec, kin = nominal_section(), MD.kinetics("mean")
    worst, bad, t0 = 0.0, [], time.time()
    for test, q, old in todo:
        r = sec.run_clock(RUN.history(test, IN.CENTRAL, "fit")[0], [M15.Constant(float(q) * A_HALF * 5.0, 5.0, 0.0)], 5.0,
                          kin=kin, Ta=RUN.t_amb(test, IN.CENTRAL), stop=())
        for node, j in sec.tc_nodes.items():
            new, o = crossing(r["t"], r["surface"][:, j], IN.CRITERION_C), old[node]
            if (new is None) != (o is None):
                bad.append([test, q, node, o, new])
            elif new is not None:
                worst = max(worst, abs(new - o))
                if abs(new - o) > 1e-9:
                    bad.append([test, q, node, o, new])
    save("x1_part%d" % k, {"pass": not bad, "runs": len(todo), "of": of, "largest_difference_s": worst, "bad": bad,
                           "wall_s": time.time() - t0})


def x2():
    rows, ok = [], True
    kin, sec = MD.kinetics("mean"), nominal_section()
    want = [("Tfit", 4, "tri21"), ("Tfit", 5, "tri5"), ("Tfit", 6, "tri21"), ("Tfit", 6, "tri5"),
            ("Tcap", 4, "tri5"), ("Tcap", 5, "tri21")]
    for part, test, pulse in want:
        o = archived(part, draw="nominal", test=test, pulse=pulse)[0]["out"]
        c1 = {round(float(e), 6): t for e, t in o["t_c1_of_runs"]}
        ups = [x for x in o["runs"] if x[1]]
        for x in (ups[:1] if part == "Tfit" else ups[:1] + ups[-1:]):
            E = round(float(x[0]), 6)
            f1 = RUN.history(test, IN.CENTRAL, "fit" if part == "Tfit" else "cap")[0]
            r = sec.run_clock(f1, [M15.Triangular(E, IN.PULSES[pulse], 0.0)], IN.T_END, kin=kin,
                              Ta=RUN.t_amb(test, IN.CENTRAL))
            d8, d1 = abs(r["clock_s"]["C8"] - x[2]), abs(r["clock_s"]["C1"] - c1[E])
            ok &= d8 <= 1e-9 and d1 <= 1e-9
            rows.append({"part": part, "test": test, "pulse": pulse, "E_J": E, "C8_archive_s": x[2], "dC8_s": d8,
                         "dC1_s": d1})
    save("x2", {"pass": bool(ok), "rows": rows})


def x3():
    import stage9_model as M9
    import stage15_run as R15
    import stage20_resolved as R
    import v12_model as V
    sec = nominal_section()
    th = sec.th
    over = np.clip(np.minimum(th[1:], math.pi / 2) - th[:-1], 0.0, None) * S20.R / A_HALF
    a = float(np.abs(over - sec.q_share).max() / sec.q_share.max())
    tot = {n: float(nominal_section(n).q_share.sum() * S20.LENGTH_FACTOR) for n in ("half", "sixth", "whole")}
    rec = json.load(open(os.path.join(IN.RES, "stage15_runs", "s15_B1_SP_Exp3_s+3.json")))
    ctx = R15.Context()
    model = ctx.model(rec["h"], rec["refine"])
    w = R.weights_check(model)
    d = rec["deliveries"][0]
    q = M15.run_resolved15(model, ctx.history(rec)[0], rec["g_pos_W_K"], rec["g_neg_W_K"], kin=ctx.kinetics("mean")[0],
                           t_amb=rec["T_amb_K"], t_end=900.0, stop_level=None, probes=None, keep_series=False,
                           max_facts=6, sources=[M15.Source("delivery", R15._pulse(d), R.share(model, "half"))],
                           max_sub=4096, sei0=None, stop_mean=S20.T_LEVEL, shift_K=0.0, accounts_dt=None)
    dt = abs(q["stop_mean"]["t_s"] - rec["resolved"]["t_C8_s"])
    ok = a <= 1e-14 and all(abs(x - 1) < 1e-12 for x in tot.values()) and all(abs(r["rel"]) < 1e-3 for r in w.values())
    save("x3", {"pass": bool(ok and dt <= 1e-6), "section_share_largest_relative_difference": a, "section_share_sums": tot,
                "resolved_areas": w, "archived_run": rec["id"], "C8_archive_s": rec["resolved"]["t_C8_s"], "dC8_s": dt})


def x6a():
    """A run in pieces is the run: test 4's archived pulse of 8,000 J over 5 s, its state written to disk and read
    back at six chosen sub-steps, against the unbroken run. Every number of the outcome and the can's whole history."""
    import pickle
    sec, kin = nominal_section(), MD.kinetics("mean")
    f1, Ta = RUN.history(4, IN.CENTRAL, "fit")[0], RUN.t_amb(4, IN.CENTRAL)

    class Cut(BaseException):
        pass

    class K:
        def __init__(self):
            self.n, self.kept, self.at = 0, None, [1, 137, 900, 2222, 2223, 3100]

        def load(self):
            return None if self.kept is None else pickle.loads(self.kept)

        def due(self):
            self.n += 1
            return self.n in self.at

        def save(self, state):
            self.kept = pickle.dumps(state, protocol=4)
            raise Cut()
    go = lambda k: sec.run_clock(f1, [M15.Triangular(8000.0, 5.0, 0.0)], IN.T_END, kin=kin, Ta=Ta, keeper=k)
    whole, k, cuts = go(None), K(), 0
    while True:
        try:
            r = go(k)
            break
        except Cut:
            cuts += 1
    same = all(np.array_equal(whole[n], r[n]) if isinstance(whole[n], np.ndarray) else whole[n] == r[n] for n in whole)
    save("x6a", {"pass": bool(same and cuts == 6), "cuts": cuts, "identical": bool(same), "C8_s": r["clock_s"]["C8"]})


def x6b():
    """A search paused, killed and resumed gives the archive's: the worker itself, on Stage 19's nominal search of test
    4 (fitted trigger, 5 s pulse), stopped by the stop file, started again, killed outright, started again, and once
    more stopped; its bracket and every run's outcome against Stage 19's record, and how long each stop took."""
    import shutil
    import subprocess
    import tempfile
    d = tempfile.mkdtemp()
    stop = os.path.join(d, "STOP")
    env = dict(os.environ, STAGE20_RUNS=d, STAGE20_STOP=stop, STAGE20_ONLY="D|4|nominal|half|p5|C8|fit|True")
    start = lambda: subprocess.Popen([sys.executable, os.path.join(HERE, "stage20_run.py"), "work", "D", "0", "1", "nominal",
                                      "t"], env=env)
    waits, pieces = [], 0
    for how, after in (("stop", 25), ("kill", 40), ("stop", 31), ("kill", 17), (None, None)):
        p = start()
        pieces += 1
        if how is None:
            p.wait()
            break
        try:
            p.wait(timeout=after)
            break
        except subprocess.TimeoutExpired:
            pass
        t0 = time.time()
        if how == "stop":
            open(stop, "w").close()
            p.wait()
            waits.append(time.time() - t0)
            os.remove(stop)
        else:
            p.kill()
            p.wait()
    rec = [json.loads(x) for x in open(os.path.join(d, "D", "t0.jsonl")) if x.strip()]
    o = archived("Tfit", draw="nominal", test=4, pulse="tri5")[0]["out"]
    new = rec[0]["out"]
    # a run's energy is written here as it is made, to the microjoule, and in Stage 19's record as the search had it:
    # the first pass compared the two as they stand and failed on that alone (failed_x6b.json; D257)
    a = [[round(x[0], 6), x[1], x[2], x[3]] for x in o["runs"] if x[0] > 0]
    same = new["lo_J"] == o["lo_J"] and new["hi_J"] == o["hi_J"] and new["runs"] == a
    shutil.rmtree(d)
    save("x6b", {"pass": bool(same and len(rec) == 1 and pieces == 5), "pieces": pieces, "stop_to_end_s": waits,
                 "bracket_J": [new["lo_J"], new["hi_J"]], "identical_to_stage19": bool(same), "runs": new["runs"], "stage19_runs": a})


def x5():
    import stage20_balance as B
    save("x5", B.selftest())


def collect():
    out = {}
    for p in sorted(glob.glob(os.path.join(OUT, "*.json"))):
        if os.path.basename(p).startswith(("failed_", "first_")):  # kept as they came, before a correction (D257)
            continue
        out[os.path.basename(p)[:-5]] = json.load(open(p))
    out["pass"] = all(v["pass"] for v in out.values())
    with open(os.path.join(IN.RES, "stage20_a0_checks.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
        fh.write("\n")
    print({k: (v["pass"] if isinstance(v, dict) else v) for k, v in out.items()})


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "x1":
        x1(int(sys.argv[2]), int(sys.argv[3]))
    elif a == "x4":
        import stage20_inverse as I
        k = int(sys.argv[2])
        r = I.selftest(k)
        save("x4_%d" % k, r)
    else:
        {"x2": x2, "x3": x3, "x5": x5, "x6a": x6a, "x6b": x6b, "collect": collect}[a]()
