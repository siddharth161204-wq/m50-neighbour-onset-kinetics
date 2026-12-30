"""Stage 20 (Brief 46), Part B from the run records (DECISIONS D253, D255, D256 (1)). No run is made here but with
"check", which makes the nine direct runs of D253 (5) (c).

Clocks under the flux from the time; the needs at the peak, read from the ladder; the followed readings; the ring's
energy and power. Writes results/stage20_partB.json.
Usage: python3 src/stage20_partB.py [check]
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_run as RUN                  # noqa: E402  (first: it sets the thread counts)
from scipy.interpolate import PchipInterpolator      # noqa: E402

RES = os.path.join(HERE, "..", "results")
A = RUN.A_HALF
EJECTED = {"least": 64159.77, "median": 76741.25, "largest": 89337.78}      # the ten nail tests, J (D251 (2) (g))
E_AVAIL = 225837.78                                                         # Stage 14, J
DURATIONS = {"1.131": 1.131, "4": 4.0, "21.39": 21.3865, "110": 110.0}      # D256 (1), s
CLOCKS = ("C4", "C4r", "C1", "C1r", "C8")


def load(name):
    return json.load(open(os.path.join(RES, name)))


def stats(x):
    """Median and range over the values that are there, and how many are not."""
    y = [v for v in x if v is not None and v != -math.inf]
    return {"n": len(x), "none": len(x) - len(y), "median": float(np.median(y)) if y else None,
            "min": float(min(y)) if y else None, "max": float(max(y)) if y else None,
            "median_none_last": _med_last(x)}


def _med_last(x):
    """The median with "not within the run" placed last; None where the median itself is not reached."""
    y = sorted(math.inf if v is None else v for v in x)
    m = 0.5 * (y[(len(y) - 1) // 2] + y[len(y) // 2]) if y else math.inf
    return None if not math.isfinite(m) else float(m)


def neighbours():
    return [(t, c, n["time_s"]) for t in (4, 5, 6) for c, n in sorted(RUN.IN.tests()[t]["neighbours"].items())]


def need(rows, clock, t):
    """The least constant flux (W/m2) with which the clock comes by t s, from a ladder's rows [q, clocks..., peak]:
    ln q as a monotone cubic in ln t. None where t lies before the ladder's fastest crossing."""
    j = 1 + CLOCKS.index(clock)
    pts = {}
    for r in rows:
        if r[j] is not None and r[j] > 0:
            pts.setdefault(r[j], r[0])     # rows rise in flux, so the least flux is kept at one time
    ts = np.array(sorted(pts))
    qs = np.array([pts[x] for x in ts])
    if len(ts) < 3 or t < ts[0]:
        return None
    if t > ts[-1]:
        return -math.inf                   # below the ladder: a smaller flux than its slowest crossing's is enough
    return float(np.exp(PchipInterpolator(np.log(ts), np.log(qs))(math.log(t))))


def clocks(ba, H):
    """For every neighbour, node and draw the clocks at q(t_m) and q(t_m - 1), without and with the event."""
    draws = sorted({r["draw"]["i"] for r in ba.values() if r["draw"]["i"] != "nominal"})
    by = {(r["test"], str(r["draw"]["i"]), r["node"], r["sec"], r["event"]): r["out"] for r in ba.values()
          if r["status"] == "ok"}
    out = {}
    for test, cell, tm in neighbours():
        pk = H["%d-%d" % (test, cell)]["peak"]
        row = {"test": test, "cell": cell, "t_132_s": tm, "t_peak_s": pk["t_s"], "peak_confirmed": pk["confirmed"], "node": {}}
        for node in ("facing", "right", "away"):
            row["node"][node] = {}
            for end, s in (("late", tm), ("early", tm - 1)):       # q(t_m), the lower flux; q(t_m - 1), the higher
                for ev in ((False, True) if node != "away" else (False,)):
                    g = lambda d: by.get((test, str(d), node, s, ev))
                    e = {}
                    for d_set, ds in (("nominal", ["nominal"]), ("draws", draws)):
                        got = [g(d) for d in ds]
                        got = [x for x in got if x is not None]
                        q = [x.get("q_W_m2") for x in got]
                        rec = {"runs": len(got), "above_ceiling": sum("status_flux" in x for x in got),
                               "q_kW_m2": stats([None if v is None else v / 1e3 for v in q])}
                        for ck in CLOCKS:
                            v = [x["clock_s"][ck] for x in got if "clock_s" in x]
                            rec[ck] = stats(v) if v else None
                            if v:
                                rec[ck]["by_peak"] = sum(t is not None and t <= pk["t_s"] for t in v)
                                rec[ck]["by_132"] = sum(t is not None and t <= tm for t in v)
                        rec["J_at_peak"] = stats([None if v is None else v * A * pk["t_s"] for v in q])
                        e[d_set] = rec
                    row["node"][node]["%s%s" % (end, "_event" if ev else "")] = e
        out["%d-%d" % (test, cell)] = row
    return out, len(draws)


def needs(bc, H):
    draws = sorted({r["draw"]["i"] for r in bc.values() if r["draw"]["i"] != "nominal"})
    rows = {(r["test"], str(r["draw"]["i"])): r["out"]["rows"] for r in bc.values() if r["status"] == "ok"}
    out = {}
    for test, cell, _tm in neighbours():
        pk = H["%d-%d" % (test, cell)]["peak"]
        o = {"t_peak_s": pk["t_s"], "confirmed": pk["confirmed"], "clock": {}}
        for ck in CLOCKS:
            e = {}
            for name, ds in (("nominal", ["nominal"]), ("draws", draws)):
                for lab, dt in (("at_peak", 0), ("second_earlier", -1), ("second_later", 1)):
                    t = pk["t_s"] + dt
                    q = [need(rows[(test, str(d))], ck, t) for d in ds if (test, str(d)) in rows]
                    e["%s_%s" % (name, lab)] = {"q_kW_m2": stats([None if v is None else v / 1e3 for v in q]),
                                                "J": stats([None if v is None else v * A * t for v in q])}
            o["clock"][ck] = e
        out["%d-%d" % (test, cell)] = o
    return out


def followed(bb):
    out = {}
    for r in bb.values():
        o = r["out"]
        k = "%d-%d|%s|%s|%s" % (r["test"], r["cell"], r["node"], r["footprint"], r["draw"]["i"])
        out[k] = {"test": r["test"], "cell": r["cell"], "node": r["node"], "footprint": r["footprint"],
                  "draw": r["draw"]["i"], "job": r["status"], "status": o.get("status"),
                  "E_least_J": o.get("E_least_J"), "E_most_J": o.get("E_most_J"),
                  "determinable": o.get("determinable"), "t_peak_s": o.get("t_peak_s"), "after": o.get("after"),
                  "slack_K": (o.get("least") or {}).get("slack_K")}
    return out


def ring(E, t):
    """Six times an energy, against the ejected energies and E_avail, and the power over t s against the ejected
    median over the durations."""
    if E is None:
        return None
    six = 6.0 * E
    return {"six_J": six, "over_ejected": {k: six / v for k, v in EJECTED.items()}, "over_E_avail": six / E_AVAIL,
            "t_s": t, "power_W": six / t, "ejected_median_power_W": {k: EJECTED["median"] / v for k, v in DURATIONS.items()}}


def main():
    H = load("stage20_histories.json")
    rec = {p: RUN.recorded(p) for p in ("Ba", "Bc", "Bb")}
    C, n = clocks(rec["Ba"], H)
    N, F = needs(rec["Bc"], H), followed(rec["Bb"])
    ok = [k for k, v in N.items() if v["confirmed"]]
    rings = {}
    for ck in CLOCKS:                      # the median need over the confirmed neighbours, each at its own peak
        for s in ("nominal", "draws"):
            js = [N[k]["clock"][ck][s + "_at_peak"]["J"]["median_none_last"] for k in ok]
            ps = [6 * j / N[k]["t_peak_s"] for k, j in zip(ok, js) if j is not None]
            js = [j for j in js if j is not None]
            if js:
                rings["%s_%s" % (ck, s)] = dict(ring(float(np.median(js)), float(np.median([N[k]["t_peak_s"] for k in ok]))),
                                                neighbours=len(js), power_median_W=float(np.median(ps)),
                                                power_range_W=[float(min(ps)), float(max(ps))])
    least = [F["%s|facing|half|nominal" % k] for k in C if "%s|facing|half|nominal" % k in F]
    v = [x["E_least_J"] for x in least if x["E_least_J"] is not None]
    if v:
        rings["followed_least_nominal"] = dict(ring(float(np.median(v)), 6.0), neighbours=len(v), range_J=[min(v), max(v)])
    trig = {}
    for t in (4, 5, 6):                    # how long the trigger's own reading stays above two levels (D256 (1))
        h = H["%d-1" % t]
        trig[str(t)] = {k: h[k] for k in h if k.startswith("above_")}
    out = {"draws": n, "clocks": C, "needs": N, "followed": F, "ring": rings, "trigger_hot": trig,
           "counts": {p: {"recorded": len(r), "failed": sum(x["status"] != "ok" for x in r.values())} for p, r in rec.items()}}
    with open(os.path.join(RES, "stage20_partB.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")


def check():
    """D253 (5) (c): one need per clock and test made as a direct run, its clock within 1 % of the time asked."""
    bc, out = RUN.recorded("Bc"), {}
    for test in (4, 5, 6):
        rows = bc["Bc|%d|nominal" % test]["out"]["rows"]
        for ck in ("C4", "C1", "C8"):
            q = need(rows, ck, 6.0)
            job = {"draw": RUN.IN.NOMINAL, "test": test}
            r = RUN.go(job, [RUN.M15.Constant(q * A * 12.0, 12.0, 0.0)], 12.0)
            d = r["clock_s"][ck] / 6.0 - 1.0
            out["%d-%s" % (test, ck)] = {"q_kW_m2": q / 1e3, "asked_s": 6.0, "came_s": r["clock_s"][ck], "rel": d,
                                         "pass": abs(d) <= 0.01}
    out["pass"] = all(v["pass"] for v in out.values())
    with open(os.path.join(RES, "stage20_need_check.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(out["pass"], {k: round(v["rel"], 5) for k, v in out.items() if k != "pass"})


if __name__ == "__main__":
    check() if sys.argv[1:] == ["check"] else main()
