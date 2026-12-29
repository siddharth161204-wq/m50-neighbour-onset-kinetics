"""Stage 20 (Brief 46): the cross-section's runs of Parts B and D (DECISIONS D253, D255, D259). Written before the
predictions; run only after their push.

  Ba    the flux from the time held on the facing half to C8 or 900 s: every (test, draw, node, target second) that a
        neighbour's interval needs, without and with the stored-energy event (the event at the facing and the 90
        degree node).
  Bc    the constant-flux ladder, 30 kW/m2 x 1.25^k, each run to C8 or 12 s, until C8 comes by 3 s or the ceiling.
  Bb    the flux that follows each neighbour's reading, least and largest energy, and the run after its peak. It
        opens the histories, so nothing of it runs before the predictions' push.
  D     the thresholds of C8, C1 and C4 by footprint and pulse.
A record holds its job, its outcome, its wall time and the end's UTC, one line a job, in results/stage20_runs/<part>/;
a job already recorded is skipped. A pause loses nothing: every finished model run inside a job is written at once to
results/stage20_runs/kept/ and replayed when the job is taken up again, and results/stage20_STOP, looked for twice a
second inside a run, saves the run's whole state and ends the worker; the state is also saved every two minutes, so a
worker that is killed goes back two minutes at most. The kept files are working files and enter no result.
Usage: python3 src/stage20_run.py work PART WORKER OF nominal|draws [PREFIX] [MAXDRAW] | chain WORKER OF draws ... |
       status
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")
import glob
import hashlib
import json
import math
import os
import pickle
import sys
import time
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage15_model as M15                # noqa: E402
import stage17_models as MD                # noqa: E402
import stage19_inputs as IN                # noqa: E402
import stage19_run as R19                  # noqa: E402
import stage20_inverse as I                # noqa: E402
import stage20_section as S20              # noqa: E402

RUNS = os.environ.get("STAGE20_RUNS", os.path.join(IN.RES, "stage20_runs"))      # the environment only for the tests
STOP = os.environ.get("STAGE20_STOP", os.path.join(IN.RES, "stage20_STOP"))
ONLY = os.environ.get("STAGE20_ONLY")
A_HALF = S20.footprint_area(math.pi / 2)
EVENT = (65520.0, IN.TAU_TRIGGER)                      # D57 (2), D68
PULSES = {"p1": 1.131, "p5": 5.0, "p21": IN.TAU_TRIGGER}
Q0, QF, Q_CEIL, T_LADDER, T_FAST = 3.0e4, 1.25, 1.0e8, 12.0, 3.0
T_HOT = 60.0
CLOCKS = ("C4", "C4r", "C1", "C1r", "C8")
TRIG = {"C8": "fit", "C1": "fit", "C4": "cap"}         # D260: the fitted trigger alone brings test 4's neighbour to C4
_SEC = {}


def section(draw, footprint, ring=True):
    key = (json.dumps(draw, sort_keys=True), ring)
    if key not in _SEC:
        _SEC.clear()
        c = IN.CENTRAL
        _SEC[key] = S20.section_at(draw, "half", h_conv=c["h"], eps=c["eps"], g_fr4=0.0, ring=ring,
                                   ring_kernel=R19.ring_W() if ring else None)
        _SEC[key].q_half = _SEC[key].q_share.copy()
    s = _SEC[key]
    s.set_footprint(footprint)
    if footprint == "half":
        s.q_share = s.q_half.copy()
    return s


class Paused(BaseException):
    """The stop file was there: the run's state is kept and the worker ends. Not an Exception, so that a search, which
    records a run that breaks, lets it through."""


def _patiently(do, *a):
    """A move or a removal tried for up to a minute: on Windows another program (a virus scan) may hold the file."""
    for i in range(240):
        try:
            return do(*a)
        except PermissionError:
            time.sleep(0.25)
    return do(*a)


class Keeper:
    """A run's state on disk: saved when the stop file is there and every SAVE_S seconds, read back once."""
    LOOK_S, SAVE_S = 0.5, 120.0

    def __init__(self, name):
        self.path = os.path.join(KEPT, name + ".pkl")
        self.last_look = self.last_save = time.time()

    def load(self):
        try:
            with open(self.path, "rb") as fh:
                return pickle.load(fh)
        except (FileNotFoundError, EOFError, pickle.UnpicklingError):
            return None

    def due(self):
        now = time.time()
        if now - self.last_look < self.LOOK_S:
            return False
        self.last_look = now
        self.stop = os.path.exists(STOP)
        return self.stop or now - self.last_save > self.SAVE_S

    def save(self, state):
        os.makedirs(KEPT, exist_ok=True)
        with open(self.path + ".tmp", "wb") as fh:
            pickle.dump(state, fh, protocol=4)
            fh.flush()
            os.fsync(fh.fileno())
        _patiently(os.replace, self.path + ".tmp", self.path)
        self.last_save = time.time()
        if self.stop:
            raise Paused(self.path)

    def drop(self):
        if os.path.exists(self.path):
            _patiently(os.remove, self.path)


KEPT = os.path.join(RUNS, "kept")
_DONE = {}
_ME = {"file": "runs_0.jsonl"}


def _kept_runs():
    """Every finished model run on disk, by its key; a last line cut off by a kill is left out."""
    for p in glob.glob(os.path.join(KEPT, "runs_*.jsonl")):
        for line in open(p):
            try:
                r = json.loads(line)
                _DONE[r["key"]] = r["out"]
            except ValueError:
                pass


def _keep_run(key, out):
    os.makedirs(KEPT, exist_ok=True)
    with open(os.path.join(KEPT, _ME["file"]), "a") as fh:
        fh.write("\n" + json.dumps({"key": key, "out": out}, default=float) + "\n")   # a cut line before it stays alone
        fh.flush()
        os.fsync(fh.fileno())
    _DONE[key] = out


def go(job, sources, t_end, footprint="half", obs=None, **kw):
    """One model run, or its kept outcome: the summary `brief` gives and, with obs = (node, seconds), the can node's
    reading at those seconds. The key is everything that sets the run."""
    what = [job["draw"], job["test"], job.get("trigger", "fit"), job.get("ring", True), footprint, t_end, sorted(kw.items()), obs,
            [[type(s).__name__, sorted((k, np.asarray(v).tolist()) for k, v in vars(s).items())] for s in sources]]
    key = hashlib.sha256(json.dumps(what, sort_keys=True, default=str).encode()).hexdigest()[:32]
    if key in _DONE:
        return _DONE[key]
    if os.path.exists(STOP):
        raise Paused("before a run")
    f1 = R19.history(job["test"], IN.CENTRAL, job.get("trigger", "fit"))[0]
    sec = section(job["draw"], footprint, job.get("ring", True))
    keeper = Keeper(key)
    t0 = time.time()
    full = sec.run_clock(f1, sources, t_end, kin=MD.kinetics(job["draw"]["kin"]),
                         Ta=R19.t_amb(job["test"], IN.CENTRAL), keeper=keeper, **kw)
    r = brief(full)
    if obs is not None:
        r["obs_C"] = np.interp(obs[1], full["t"], full["surface"][:, obs[0]]).tolist()
    r = json.loads(json.dumps(r, default=float))                 # a fresh outcome and a kept one are one thing
    _keep_run(key, dict(r, wall_s=time.time() - t0))
    keeper.drop()
    return _DONE[key]


def brief(r):
    return {k: r[k] for k in ("clock_s", "where", "t_end_s", "peak_mean_C", "t_peak_mean_s", "peak_max_C",
                              "t_peak_max_s", "delivered_J", "event_J", "rxn_J", "steps", "max_implicit_nodes")}


# ---------------------------------------------------------------------------------------------------- the jobs
def targets(test):
    """The seconds a flux is needed at: t_m and t_m - 1 of the test's neighbours."""
    ts = {n["time_s"] for n in IN.tests()[test]["neighbours"].values()}
    return sorted(ts | {t - 1 for t in ts})


_F = {}


def flux(test, draw_i, node, sec_):
    if not _F:
        for p in glob.glob(os.path.join(R19.RUNS, "F", "w*.jsonl")):
            for line in open(p):
                if line.strip():
                    r = json.loads(line)
                    _F[(r["test"], str(r["draw"]["i"]))] = r["out"]["flux"]
    return _F[(test, str(draw_i))][node][str(sec_)]["q_W_m2"]


def jobs(part, which, maxdraw=100):
    D = [IN.NOMINAL] if which == "nominal" else IN.draws(100)[:maxdraw]
    out = []
    for d in D:
        nom = d["i"] == "nominal"
        for test in (4, 5, 6):
            if part == "Ba":
                for node in ("facing", "right", "away"):
                    for s in targets(test):
                        for ev in ((False, True) if node != "away" else (False,)):
                            out.append({"part": part, "test": test, "draw": d, "node": node, "sec": s, "event": ev})
            elif part == "Bb" and (nom or d["i"] < 10):            # D255
                for node, fp in ((("facing", "half"), ("right", "half"), ("facing", "whole"), ("away", "whole")) if nom
                                 else (("facing", "half"),)):
                    for cell in range(2, 8):
                        out.append({"part": part, "test": test, "draw": d, "node": node, "footprint": fp, "cell": cell})
            elif part == "Bc":
                out.append({"part": part, "test": test, "draw": d})
            elif part == "D" and (nom or test == 4):
                for trig in ("fit", "cap"):
                    for fp in ("half", "sixth"):
                        for p in PULSES:
                            for ck in ("C8", "C1", "C4"):
                                if not nom and trig != TRIG[ck]:
                                    continue
                                if ck == "C8" and fp == "half" and p != "p1" and not nom:
                                    continue                          # Stage 19's own searches (D259 (3))
                                out.append({"part": part, "test": test, "draw": d, "footprint": fp, "pulse": p,
                                            "clock": ck, "trigger": trig, "ring": True})
                if nom and test == 4:                                 # D259 (2): beside the three-dimensional cell
                    for fp in ("half", "sixth"):
                        for p in PULSES:
                            for ck in ("C8", "C1", "C4"):
                                out.append({"part": part, "test": test, "draw": d, "footprint": fp, "pulse": p,
                                            "clock": ck, "trigger": TRIG[ck], "ring": False})
    for j in out:
        j["id"] = "|".join(str(j["draw"]["i"]) if k == "draw" else str(j[k]) for k in j)
    return out


def do_Ba(job):
    q = flux(job["test"], job["draw"]["i"], job["node"], job["sec"])
    if q is None:
        return {"status_flux": "above the ceiling"}
    T = IN.T_END
    r = go(job, [M15.Constant(q * A_HALF * T, T, 0.0)], T, event=EVENT if job["event"] else None)
    return dict(r, q_W_m2=q)


def do_Bc(job):
    rows, k = [], 0
    while True:
        q = Q0 * QF ** k
        if q > Q_CEIL:
            break
        r = go(job, [M15.Constant(q * A_HALF * T_LADDER, T_LADDER, 0.0)], T_LADDER)
        c = r["clock_s"]
        rows.append([q] + [c[n] for n in CLOCKS] + [r["peak_max_C"]])
        if c["C8"] is not None and c["C8"] <= T_FAST:
            break
        k += 1
    return {"clocks": list(CLOCKS), "rows": rows}


def do_D(job):
    tau, ck = PULSES[job["pulse"]], job["clock"]
    t_end = IN.T_END if ck == "C8" else T_HOT
    log = []

    def run_at(E):
        e = round(float(E), 6)
        src = [M15.Triangular(e, tau, 0.0)] if e > 0 else []
        r = go(job, src, t_end, job["footprint"], stop=(ck,))
        out = {"event": r["clock_s"][ck] is not None, "t_s": r["clock_s"][ck],
               "peak_C": r["peak_mean_C"] if ck == "C8" else r["peak_max_C"], "wall_s": r["wall_s"]}
        log.append([e, out["event"], out["t_s"], out["peak_C"]])
        return out
    s = MD.search(run_at) if ck == "C8" else MD.search(run_at, E0=1000.0)
    return {k: s.get(k) for k in ("status", "lo_J", "hi_J", "E_J", "n_runs", "error")} | {"runs": log}


def reading(test, cell):
    """The neighbour's visible seconds from 1 s to its peak and their boxes (D254, D255), from the histories."""
    import stage20_histories as H
    A, B = H.load()[(test, cell)]
    t, v, _ = H.classify(A, B)
    w = np.isfinite(v) & (t >= 0) & (t <= H.WINDOW_S)
    tp = int(t[w][np.argmax(v[w])])
    use = np.isfinite(v) & (t >= -3) & (t <= tp + 1)
    a = np.array([A[int(k)] if A.get(int(k)) is not None else np.nan for k in t[use]])
    b = np.array([B[int(k)] if B.get(int(k)) is not None else np.nan for k in t[use]])
    a = np.where(np.isfinite(a), a, v[use])                         # boxes() widens by the readings' difference
    lo, hi = I.boxes(t[use], v[use], np.where(np.isfinite(b), v[use] + np.abs(a - b), np.nan))
    keep = (t[use] >= 1) & (t[use] <= tp)
    return t[use][keep].astype(float), lo[keep], hi[keep], tp


def do_Bb(job):
    t, lo, hi, tp = reading(job["test"], job["cell"])
    sec = section(job["draw"], job["footprint"])
    node, nt = sec.tc_nodes[job["node"]], len(sec.tc)

    def run(steps):
        r = go(job, [steps], float(tp), job["footprint"], obs=[node, t.tolist()], stop=())
        S = np.zeros((len(t), nt))
        S[:, node] = r["obs_C"]
        return {"t": t, "surface": S}
    o = I.energy_range(sec, node, t, lo, hi, run)
    o.update(t_peak_s=tp, seconds=t.tolist(), box_lo_C=lo.tolist(), box_hi_C=hi.tolist(), after={})
    for end in ("least", "most"):
        if o[end]:
            o[end].pop("run", None)
            if o[end]["status"] == "follows" and job["node"] == "facing" and job["footprint"] == "half":
                for ev in (False, True):                             # then nothing, to C8 or 900 s
                    r = go(job, [I.Steps(o[end]["q_W_m2"], I.DT_Q, sec.area)], IN.T_END, event=EVENT if ev else None)
                    o["after"]["%s%s" % (end, "_event" if ev else "")] = r["clock_s"]
    return o


DO = {"Ba": do_Ba, "Bc": do_Bc, "Bb": do_Bb, "D": do_D}


def recorded(part):
    out = {}
    for p in glob.glob(os.path.join(RUNS, part, "*.jsonl")):
        for line in open(p):
            try:
                r = json.loads(line)
                out[r["id"]] = r
            except ValueError:                             # empty, or cut off by a kill: that job is taken up again
                pass
    return out


def work(part, k, of, which, prefix="c", maxdraw=100):
    os.makedirs(os.path.join(RUNS, part), exist_ok=True)
    done, path = recorded(part), os.path.join(RUNS, part, "%s%d.jsonl" % (prefix, k))
    _ME["file"] = "runs_%s%d.jsonl" % (prefix, k)
    _kept_runs()
    for i, job in enumerate(jobs(part, which, maxdraw)):
        if i % of != k or job["id"] in done or (ONLY and job["id"] != ONLY):
            continue
        if os.path.exists(STOP):
            return
        t0 = time.time()
        try:
            out, status = DO[part](job), "ok"
        except Paused as e:
            print("paused", job["id"], e, flush=True)
            return
        except Exception as e:
            out, status = {"error": "%r\n%s" % (e, traceback.format_exc())}, "failed"
        rec = dict(job, status=status, out=out, wall_s=time.time() - t0,
                   finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        with open(path, "a") as fh:
            fh.write("\n" + json.dumps(rec, default=float) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        print(rec["finished_utc"], job["id"], status, round(rec["wall_s"], 1), flush=True)


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "work":
        work(a[2], int(a[3]), int(a[4]), a[5], a[6] if len(a) > 6 else "c", int(a[7]) if len(a) > 7 else 100)
    elif a[1] == "chain":
        top = int(a[6]) if len(a) > 6 else 100               # ten draws at a time, so that a stop leaves a whole prefix
        for m in (range(10, top + 1, 10) if a[4] == "draws" else (1,)):
            for part in ("Ba", "Bc", "Bb", "D"):
                work(part, int(a[2]), int(a[3]), a[4], a[5] if len(a) > 5 else "c", m)
    elif a[1] == "status":
        for part in DO:
            r = recorded(part)
            print(part, "nominal", len(jobs(part, "nominal")), "draws", len(jobs(part, "draws")), "recorded", len(r),
                  "failed", sum(x["status"] != "ok" for x in r.values()))
