"""Stage 19 (Brief 40): the runs of Parts A and B in the seven-cell module (DECISIONS D237, D242).

Every run is the reactive cross-section at the gap (`stage19_section.GapSection`, D237) driven by a trigger fitted by
D236 (3) (`results/stage19_triggers.json`), with the ring's kernel computed once. The jobs, in the order D237 (10)
fixes:

  A    tests 1 to 3: the passive run and the run with 1,000 J as the 21.39 s pulse, to 1,200 s: the 100 joint draws
       at the central configuration and the nominal draw at the 24 corners (fitted trigger); the passive run of the
       first joint draw at the 24 corners; the capped trigger's passive run at the nominal draw at the 24 corners,
       for each test whose fit exceeds the cap (D237 (7)).
  B1   tests 4 to 6: the passive run to 1,200 s, or to C8: the 100 joint draws at the central configuration and the
       nominal draw at the 24 corners (fitted trigger), and the capped trigger at the nominal draw at the 24 corners.
  F    tests 4 to 6: the flux from the time at each joint draw (D237 (5)).
  T    tests 4 to 6: the threshold at the gap at each joint draw, both pulses, the fitted trigger, then the capped one
       (D237 (3)); a search whose passive run runs away is zero without A2's descending runs.

A worker takes every job whose position in the list is congruent to its number modulo the number of workers, skips
jobs already recorded, and appends each record to `results/stage19_runs/<part>/w<k>.jsonl` as it ends. A file
`results/stage19_STOP` stops every worker before its next job.

Usage: python3 src/stage19_run.py work PART WORKER OF [nominal|draws]     (PART: A, B1, F, Tfit, Tcap)
       python3 src/stage19_run.py chain WORKER OF [nominal|draws] [PREFIX]  (the five parts in order)
       python3 src/stage19_run.py status
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import glob
import json
import math
import os
import socket
import sys
import time
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)
import stage13_section as S13              # noqa: E402  (unchanged)
import stage15_model as M15                # noqa: E402  (unchanged)
import stage17_models as MD                # noqa: E402  (unchanged)
import stage19_geometry as G               # noqa: E402
import stage19_inputs as IN                # noqa: E402
import stage19_section as S19              # noqa: E402
import stage19_triggers as TR              # noqa: E402

LP = V.LP
K0 = 273.15
RUNS = os.path.join(IN.RES, "stage19_runs")
STOP = os.path.join(IN.RES, "stage19_STOP")
DT_EARLY, DT_LATE, T_SWITCH = 0.01, 0.1, 30.0          # the archive's (stage15_reduced), D237
E_REF_J = 1000.0                                      # D237 (6)
REC_DT = 0.5                                          # the nodes' histories are kept every 0.5 s
Q_LO, Q_HI, Q_RATIO = 1.0e3, 1.0e8, 1.005             # D237 (5), W/m2
T_TARGETS = (1, 2, 3, 4, 5)


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ------------------------------------------------------------------------------------------------ the jobs
def _job(part, kind, test, draw, cfg, trigger, **kw):
    d = {"part": part, "kind": kind, "test": test, "draw": draw, "cfg": cfg, "trigger": trigger}
    d.update(kw)
    d["id"] = "%s|%s|%d|%s|%s|%s|%s" % (part, kind, test, draw["i"], TR.cfg_key(test, cfg), trigger,
                                         kw.get("pulse", ""))
    return d


def jobs(part):
    fits = TR.load()
    D = IN.draws(100)
    nom = IN.NOMINAL
    out = []
    if part == "A":
        for test in (1, 2, 3):
            for d in D:
                for kind in ("passive", "ref"):
                    out.append(_job("A", kind, test, d, IN.CENTRAL, "fit"))
            for c in IN.configs():
                for kind in ("passive", "ref"):
                    out.append(_job("A", kind, test, nom, c, "fit"))
            for c in IN.configs():
                out.append(_job("A", "passive", test, D[0], c, "fit"))
            for c in IN.configs():
                if fits[TR.cfg_key(test, c)]["above_cap"]:
                    out.append(_job("A", "passive", test, nom, c, "cap"))
    elif part == "B1":
        for test in (4, 5, 6):
            for d in D:
                out.append(_job("B1", "passive", test, d, IN.CENTRAL, "fit"))
            for c in IN.configs():
                out.append(_job("B1", "passive", test, nom, c, "fit"))
            for c in IN.configs():
                if fits[TR.cfg_key(test, c)]["above_cap"]:
                    out.append(_job("B1", "passive", test, nom, c, "cap"))
    elif part == "F":
        for d in [nom] + D:
            for test in (4, 5, 6):
                out.append(_job("F", "flux", test, d, IN.CENTRAL, "fit"))
    elif part in ("Tfit", "Tcap"):
        trig = "fit" if part == "Tfit" else "cap"
        for d in [nom] + D:
            for test in (4, 5, 6):
                if trig == "cap" and not fits[TR.cfg_key(test, IN.CENTRAL)]["above_cap"]:
                    continue
                for pulse in ("tri21", "tri5"):
                    out.append(_job(part, "threshold", test, d, IN.CENTRAL, trig, pulse=pulse))
    else:
        raise ValueError(part)
    return out


# ------------------------------------------------------------------------------------------------ the models
_W = {}
_HIST = {}
_SEC = {}


def ring_W():
    if "W" not in _W:
        _, th = S13.grid()
        _W["W"] = G.ring_kernel(th)
    return _W["W"]


def history(test, cfg, trigger):
    """The trigger's history f(t) in K at a test, configuration and trigger ("fit" or "cap")."""
    key = (TR.cfg_key(test, cfg), trigger)
    if key not in _HIST:
        if len(_HIST) > 32:
            _HIST.clear()
        fit = TR.load()[TR.cfg_key(test, cfg)]
        E = fit["E_b_J"] if trigger == "fit" else min(fit["E_b_J"], IN.E_CAP_J)
        kw = TR.trigger_kw(test, cfg)
        f, data, Tmax, tmax = S19.trigger_history(E, kw.pop("tau"), kw.pop("t_amb"), **kw)
        _HIST[key] = (f, E, Tmax, tmax)
    return _HIST[key]


def section(draw, cfg):
    key = (json.dumps(draw, sort_keys=True), cfg["h"], cfg["eps"], cfg["fr4"])
    if key not in _SEC:
        if len(_SEC) > 4:
            _SEC.clear()
        _SEC[key] = S19.section_at(draw, h_conv=cfg["h"], eps=cfg["eps"], g_fr4=IN.FR4_CASES[cfg["fr4"]],
                                   ring=True, ring_kernel=ring_W())
    return _SEC[key]


def kinetics(draw):
    return MD.kinetics(draw["kin"])


def t_amb(test, cfg):
    return IN.ambient(test)["levels_C"][cfg["amb"]] + K0


def node_histories(sec, r, dt=REC_DT):
    """The three thermocouple nodes' histories every dt from the run's surface history (C)."""
    t = r["t_surface"]
    S = r["surface_history"]
    grid = np.arange(0.0, t[-1] + 1e-9, dt)
    out = {}
    for name, j in sec.tc_nodes.items():
        out[name] = np.round(np.interp(grid, t, S[:, j]) - K0, 4).tolist()
    return grid.tolist(), out


def node_summary(sec, r):
    """Each node's maximum and its time, and its first crossing of 132 C (interpolated), from the surface history."""
    t = r["t_surface"]
    S = r["surface_history"] - K0
    out = {}
    for name, j in sec.tc_nodes.items():
        x = S[:, j]
        k = int(np.argmax(x))
        cross = None
        above = np.nonzero(x >= IN.CRITERION_C)[0]
        if len(above):
            i = int(above[0])
            cross = float(t[i]) if i == 0 else float(t[i - 1] + (t[i] - t[i - 1]) * (IN.CRITERION_C - x[i - 1])
                                                       / (x[i] - x[i - 1]))
        out[name] = {"max_C": float(x[k]), "t_max_s": float(t[k]), "t_132_s": cross,
                     "still_rising": bool(t[k] > t[-1] - 60.0 and r["t_c8_s"] is None)}
    return out


def run_one(test, draw, cfg, trigger, sources, t_end, stop_mean=True):
    sec = section(draw, cfg)
    f1, E_b, T1max, t1max = history(test, cfg, trigger)
    t0 = time.time()
    r = sec.run(f1, sources, t_end, dt_early=DT_EARLY, dt_late=DT_LATE, t_switch=T_SWITCH, kin=kinetics(draw),
                stop_mean=(IN.T_LEVEL if stop_mean else None), shift_K=0.0, sei0=None, Ta=t_amb(test, cfg))
    return sec, r, {"E_b_J": E_b, "T1max_C": T1max, "t_T1max_s": t1max, "wall_s": time.time() - t0}


def do_passive_or_ref(job):
    test, draw, cfg, trig = job["test"], job["draw"], job["cfg"], job["trigger"]
    src = [] if job["kind"] == "passive" else [M15.Triangular(E_REF_J, IN.TAU_TRIGGER, 0.0)]
    sec, r, info = run_one(test, draw, cfg, trig, src, IN.T_END_PASSIVE)
    grid, nodes = node_histories(sec, r)
    return {"nodes": node_summary(sec, r), "t_c8_s": r["t_c8_s"], "t_c1_s": r["t_c1_s"],
            "event": r["t_c8_s"] is not None, "peak_mean_C": r["peak_mean_C"], "peak_max_C": r["peak_max_C"],
            "t_end_s": r["t_end_s"], "delivered_J": r["delivered_J"], "rxn_J": r["rxn_J"], "steps": r["steps"],
            "history_dt_s": REC_DT, "history": nodes, "trigger_info": info, "tc_deg": sec.tc_deg,
            "boundary": sec.boundary_record()}


def do_flux(job):
    """D237 (5): for each node and each target time, the flux at which the node first reaches 132 C at that time, by
    bisection on ln q, every run's crossing times shared between the bisections."""
    test, draw, cfg = job["test"], job["draw"], job["cfg"]
    a_half = math.pi * G.R * G.LZ
    tmax = float(max(T_TARGETS))
    cache = {}
    walls = []

    def cross(q):
        key = float("%.9g" % q)
        if key not in cache:
            src = [M15.Constant(key * a_half * tmax, tmax, 0.0)]
            sec, r, info = run_one(test, draw, cfg, "fit", src, tmax, stop_mean=False)
            ns = node_summary(sec, r)
            cache[key] = {n: ns[n]["t_132_s"] for n in ns}
            walls.append(info["wall_s"])
        return cache[key]

    res = {}
    for node in ("facing", "right", "away"):
        res[node] = {}
        top = cross(Q_HI)[node]
        for tt in T_TARGETS:
            if top is None or top > tt:
                res[node][str(tt)] = {"status": "above", "q_W_m2": None}
                continue
            lo, hi = Q_LO, Q_HI                       # crossing after tt at lo (or never), at or before tt at hi
            c = cross(lo)[node]
            if c is not None and c <= tt:
                res[node][str(tt)] = {"status": "below", "q_W_m2": lo}
                continue
            n = 0
            while hi / lo > Q_RATIO and n < 80:
                mid = math.sqrt(lo * hi)
                c = cross(mid)[node]
                if c is not None and c <= tt:
                    hi = mid
                else:
                    lo = mid
                n += 1
            res[node][str(tt)] = {"status": "bracket", "q_lo_W_m2": lo, "q_hi_W_m2": hi,
                                  "q_W_m2": math.sqrt(lo * hi), "n": n}
    return {"flux": res, "runs": len(cache), "runs_wall_s": float(sum(walls)),
            "cache": {str(k): v for k, v in sorted(cache.items())}}


def do_threshold(job):
    test, draw, cfg, trig, pulse = job["test"], job["draw"], job["cfg"], job["trigger"], job["pulse"]
    tau = IN.PULSES[pulse]
    runs = []
    walls = []

    def run_at(E):
        e = round(float(E), 6)
        src = [M15.Triangular(e, tau, 0.0)] if e > 0 else []
        sec, r, info = run_one(test, draw, cfg, trig, src, IN.T_END)
        walls.append(info["wall_s"])
        out = {"event": r["t_c8_s"] is not None, "t_s": r["t_c8_s"], "peak_C": float(r["peak_mean_C"]),
               "t_c1_s": r["t_c1_s"], "wall_s": info["wall_s"]}
        runs.append(dict(out, E_J=e))
        return out

    r0 = run_at(0.0)
    if r0["event"]:
        res = {"status": "zero", "lo_J": 0.0, "hi_J": 0.0, "E_J": 0.0, "n_runs": 1, "passive_runs_away": True,
               "runs": [[0.0, True, r0["t_s"], r0["peak_C"], r0["wall_s"], r0["t_c1_s"]]]}
        return res
    known = {0.0: r0}

    def run_known(E):
        e = round(float(E), 6)
        if e in known:
            return dict(known[e], from_record=True)
        return run_at(E)

    s = MD.search(run_known)
    s["passive_runs_away"] = False
    s["passive_run"] = [0.0, False, None, r0["peak_C"], r0["wall_s"], r0["t_c1_s"]]
    s["runs"] = [[x["E_J"], x["event"], x["t_s"], x["peak_C"], x["wall_s"], x["from_record"]] for x in s["runs"]]
    s["t_c1_of_runs"] = [[x["E_J"], x["t_c1_s"]] for x in runs]
    return s


KINDS = {"passive": do_passive_or_ref, "ref": do_passive_or_ref, "flux": do_flux, "threshold": do_threshold}


# ------------------------------------------------------------------------------------------------ the workers
def recorded(part):
    out = {}
    for p in glob.glob(os.path.join(RUNS, part, "w*.jsonl")):
        for line in open(p):
            line = line.strip()
            if line:
                r = json.loads(line)
                out[r["id"]] = r
    return out


PARTS = ("A", "B1", "F", "Tfit", "Tcap")


def work(part, k, of, only=None, prefix="w"):
    """only="nominal" takes the nominal draw's jobs alone, only="draws" the joint draws' alone: the joint draws'
    kinetics need the publisher's files (inputs/kinetics/SOURCE.md), which the cloud machine does not hold, so the
    nominal draw runs there and the joint draws on the laptop (D243). A worker writes <prefix><k>.jsonl."""
    os.makedirs(os.path.join(RUNS, part), exist_ok=True)
    path = os.path.join(RUNS, part, "%s%d.jsonl" % (prefix, k))
    done = recorded(part)
    js = jobs(part)
    if only == "nominal":
        js = [j for j in js if j["draw"]["i"] == "nominal"]
    elif only == "draws":
        js = [j for j in js if j["draw"]["i"] != "nominal"]
    host = socket.gethostname()
    for i, job in enumerate(js):
        if i % of != k or job["id"] in done:
            continue
        if os.path.exists(STOP):
            print("stop file found", flush=True)
            return
        t0 = time.time()
        try:
            out = KINDS[job["kind"]](job)
            status = "ok"
        except Exception as e:                      # recorded, never dropped
            out = {"error": "%r\n%s" % (e, traceback.format_exc())}
            status = "failed"
        rec = dict(job, status=status, out=out, wall_s=time.time() - t0, worker=k, of=of, host=host,
                   finished_utc=_now())
        with open(path, "a") as fh:
            fh.write(json.dumps(rec, default=float) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        print(_now(), job["id"], status, round(time.time() - t0, 1), flush=True)


def chain(k, of, only=None, prefix="w"):
    """One worker through the parts in D237 (10)'s order."""
    for part in PARTS:
        if os.path.exists(STOP):
            return
        work(part, k, of, only, prefix)


def status():
    for part in ("A", "B1", "F", "Tfit", "Tcap"):
        try:
            n = len(jobs(part))
        except Exception as e:
            n = "?"
        rec = recorded(part)
        failed = sum(1 for r in rec.values() if r["status"] != "ok")
        wall = sum(r["wall_s"] for r in rec.values()) / 3600.0
        print(part, "jobs", n, "recorded", len(rec), "failed", failed, "core-hours %.2f" % wall)


if __name__ == "__main__":
    if sys.argv[1] == "work":
        work(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5] if len(sys.argv) > 5 else None)
    elif sys.argv[1] == "chain":
        chain(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else None,
              sys.argv[5] if len(sys.argv) > 5 else "w")
    elif sys.argv[1] == "status":
        status()
