"""Stage 20's independent read (DECISIONS D259 (4)): the stage's results made again from its run records by code that
shares nothing with the analysis but the records, and set beside it.

Separate code: this file imports numpy, scipy and the standard library only, and no module of this repository; its
writer had not opened the analysis' scripts, but had seen the whole of stage20_balance.py and stage20_histories.py and
not their heads alone, so for those two the code is separate and the reading of the rule is not blind.
It reads the run records (results/stage20_runs/Ba, Bb, Bc, D, D3 and Stage 19's F and Tfit), the paper's tables, the
digitised histories and the digest (inputs/read2024); Stage 14's energies are written in it.
What is written afresh here, from D253 to D260, predictions_stage20.md and the heads of the two registered scripts:

  1. The histories (D254): the classes, the crossings, the peaks and their confirmation, the last second that can be
     followed, the second events, the verdicts, the times above a level. A trigger's half rise is taken from the
     module's ambient in the digest, since no trigger has a reading before the penetration.
  2. The clocks (D253 (5) (a)): for each neighbour, node, end of the interval and event, each clock over the draws and
     at the nominal draw: median over the runs that reached it, least, largest, and the median with the others last.
  3. The needs (D253 (5) (c)): the monotone cubic of ln q in ln t through the ladder, at the peak and a second either
     side; the energy is q A_half t. A time later than the ladder's slowest crossing has no need read and is counted
     as below the ladder (first in order), not as not reached (last).
  4. The followed readings (D255), the ring's account (D256 (1)), the thresholds and their ratios (D259 (2), (3)),
     every bracket replayed from its own runs.
  5. The balance (D256 (2)) from its equations: Newton's method in place of a bisection, the draws of a scrambled Sobol
     sequence, the shares of variance by Saltelli et al. (2010) on centred outputs and Jansen (1999).
  6. The synthesis' cells (D259 (1)) and the verdicts of the 29 predictions by their pass rules.

Comparison. Tolerance 1e-9 relative, 1e-6 where a bisection or an interpolation stands between. Records may still be
growing: a number that only one side has, or that rests on more records here than there, is counted as missing on that
side and is no disagreement, unless both sides say they rest on the same records. The draws are read as the whole prefix
of tens that is recorded, or the analysis' prefix where that is shorter.
Usage: python3 src/stage20_recheck.py [--no-write] [--ref DIR]      (DIR: where the analysis' files are; results/)
"""
import os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
import csv                                 # noqa: E402
import glob                                # noqa: E402
import json                                # noqa: E402
import math                                # noqa: E402
import re                                  # noqa: E402
import sys                                 # noqa: E402

import numpy as np                         # noqa: E402
from scipy.interpolate import PchipInterpolator      # noqa: E402
from scipy.stats import qmc                # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
RUNS = os.path.join(RES, "stage20_runs")
INP = os.path.join(ROOT, "inputs", "read2024")

RADIUS, HEIGHT = 0.01055, 0.0701
FACING_HALF = math.pi * RADIUS * HEIGHT                       # half of 2 pi R L
TAU21 = 21.3865
EJECTED = {"least": 64159.77, "median": 76741.25, "largest": 89337.78}       # the ten nail tests, D251 (2) (g)
E_AVAIL = 225837.78                                           # Stage 14
CLK = ("C4", "C4r", "C1", "C1r", "C8")
PULSE = ("p1", "p5", "p21")
SEARCH_TRIGGER = {"C8": "fit", "C1": "fit", "C4": "cap"}      # D260
CELLS = [(t, c) for t in (4, 5, 6) for c in range(2, 8)]
ENDS = {"late": 0, "early": 1}                                # q(t_m), q(t_m - 1)
SECTION_JOBS, D3_JOBS = 1726, 36
TIGHT, LOOSE = 1e-9, 1e-6
INF = float("inf")


# ------------------------------------------------------------------------------------------------- reading
def lines(pattern):
    out = []
    for p in sorted(glob.glob(pattern)):
        with open(p) as fh:
            for x in fh:
                try:
                    out.append(json.loads(x))
                except ValueError:
                    continue
    return [r for r in out if isinstance(r, dict)]


def records(part, runs=RUNS):
    """The part's records by id; the later of two lines of one job."""
    pat = "w*.jsonl" if part == "D3" else "*.jsonl"
    return {r["id"]: r for r in lines(os.path.join(runs, part, pat)) if "id" in r}


def load(path):
    try:
        with open(path) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def paper():
    peak, first = {}, {}
    with open(os.path.join(INP, "read2024_tests.csv")) as fh:
        for r in csv.DictReader(fh):
            k = (int(r["test"]), int(r["cell"]))
            peak[k] = float(r["max_C"])
            if r["time_s"]:
                first[k] = int(r["time_s"])
    return peak, first


# ------------------------------------------------------------------------------------------------- the histories
PIX_T, PIX = 0.315, 2.66


def trace(A, B, secs):
    """The value at each second (nan: hidden) and its class, from the two digitisations {second: value}."""
    v, kind = np.full(len(secs), np.nan), []
    for n, s in enumerate(secs):
        have = [D[s] for D in (A, B) if D.get(s) is not None]
        if len(have) == 2:
            moves = [abs(D[u] - D[s]) for D in (A, B) for u in (s - 1, s + 1) if D.get(u) is not None]
            allow = max(2 * PIX, 2 * PIX_T * max(moves, default=0.0))
            ok = abs(have[0] - have[1]) <= allow
            kind.append("agreed" if ok else "hidden")
            if ok:
                v[n] = sum(have) / 2
        elif have:
            kind.append("single")
            v[n] = have[0]
        else:
            kind.append("hidden")
    return v, kind


def above(secs, v, level, last):
    """First crossing up to last crossing down of a level, from 0 s to the last second that can be followed."""
    pts = [(s, x) for s, x in zip(secs, v) if 0 <= s <= last and np.isfinite(x)]
    hot = [n for n, (_, x) in enumerate(pts) if x >= level]
    if not hot:
        return None, None, 0.0
    def cut(p, q):
        return p[0] + (q[0] - p[0]) * (level - p[1]) / (q[1] - p[1])
    a, b = hot[0], hot[-1]
    up = float(pts[0][0]) if a == 0 else cut(pts[a - 1], pts[a])
    if b == len(pts) - 1:
        return up, None, pts[b][0] - up
    down = cut(pts[b], pts[b + 1])
    return up, down, down - up


def history(secs, v, others, table, own, ambient=None):
    """One cell by D254. others: the panel's other cells' values at the same seconds."""
    secs = list(secs)
    seen = np.isfinite(v)
    near = np.zeros(len(v), bool)
    for o in others:
        with np.errstate(invalid="ignore"):
            near |= np.abs(o - v) <= 2 * PIX
    win = [n for n, s in enumerate(secs) if 0 <= s <= 30 and seen[n]]
    if not win:
        return {"verdict": "not determinable", "confirmed": False, "t_peak": None}
    ip = max(win, key=lambda n: (v[n], -n))
    out = {"t_peak": secs[ip], "T_peak": float(v[ip]), "confirmed": all(abs(x - table) <= 0.05 * table for x in own)}
    last, hidden = None, 0                                   # the first stretch of more than 10 s hidden throughout
    for n in range(ip + 1, len(secs)):
        hidden = 0 if seen[n] else hidden + 1
        if hidden > 10:
            last = secs[n] - hidden
            break
    if last is None:                                         # none: the last second that shows anything
        last = max(s for s, k in zip(secs, seen) if k)
    out["t_f"] = last
    use = [n for n in range(ip, len(secs)) if seen[n] and secs[n] <= last]
    best = None
    for m in range(1, len(use)):
        head = use[:m + 1]
        low = min(head, key=lambda n: (v[n], n))
        fall, rise = v[ip] - v[low], v[use[m]] - v[low]
        part = [n for n in head if n > low]
        if min(fall, rise) >= 10 * PIX and len(part) >= 3 and not all(near[n] for n in part):
            if best is None or v[use[m]] > best[1]:
                best = (secs[use[m]], float(v[use[m]]), float(fall), float(rise), secs[low])
    out["second"] = best
    out["verdict"] = "two events" if best else "one event" if last >= 67 else "not determinable"
    pre = [n for n in range(ip + 1) if seen[n] and secs[n] >= 0]
    early = [(float(v[a]), -secs[a]) for x, a in enumerate(pre) if pre[x + 1:]
             and min(v[a], v[ip]) - min(v[b] for b in pre[x + 1:]) >= 10 * PIX]
    out["earlier"] = (-max(early)[1], max(early)[0]) if early else None
    out["above_132"] = above(secs, v, 132.0, last)
    out["above_255.7"] = above(secs, v, 255.7, last)
    if ambient is not None:
        out["above_half_rise"] = above(secs, v, 0.5 * (ambient + v[ip]), last)
    for h in (10, 30):
        n = ip + h
        ok = n < len(secs) and seen[n] and secs[n] <= last
        out["cooling_%d" % h] = float((v[ip] - v[n]) / h) if ok else None
    after = [n for n, s in enumerate(secs) if 0 <= s <= 176]
    out["visible"], out["crossed"] = int(sum(seen[n] for n in after)), int(sum(near[n] & seen[n] for n in after))
    return out


def histories():
    table, _ = paper()
    D = {}
    with open(os.path.join(INP, "fig4_histories.csv")) as fh:
        for r in csv.DictReader(fh):
            A, B = D.setdefault((int(r["test"]), int(r["cell"])), ({}, {}))
            for X, name in ((A, "reading_A_C"), (B, "reading_B_C")):
                X[int(r["t_s"])] = float(r[name]) if r[name] else None
    amb = load(os.path.join(INP, "fig4_digest.json"))["ambient"]
    out = {}
    for test in (4, 5, 6):
        secs = sorted({s for c in range(1, 8) for s in D[(test, c)][0]})
        tr = {c: trace(D[(test, c)][0], D[(test, c)][1], secs) for c in range(1, 8)}
        for c in range(1, 8):
            own = [max([x for s, x in X.items() if x is not None and 0 <= s <= 30], default=-INF) for X in D[(test, c)]]
            h = history(secs, tr[c][0], [tr[o][0] for o in tr if o != c], table[(test, c)], own,
                        amb[str(test)]["median_C"] if c == 1 else None)
            h["classes"] = {k: tr[c][1].count(k) for k in ("agreed", "single", "hidden")}
            out[(test, c)] = h
    return out


# ------------------------------------------------------------------------------------------------- statistics
def stat(x, below=0):
    """n, how many are None, median and range of the others, and the median with every None last. `below` of the Nones
    lie below the ladder and are put first."""
    have = sorted(v for v in x if v is not None)
    o = {"n": len(x), "none": len(x) - len(have), "median": float(np.median(have)) if have else None,
         "min": have[0] if have else None, "max": have[-1] if have else None, "median_none_last": None}
    if x:
        full = [-INF] * below + have + [INF] * (len(x) - len(have) - below)
        k = len(full)
        m = full[k // 2] if k % 2 else (full[k // 2 - 1] + full[k // 2]) / 2
        o["median_none_last"] = m if math.isfinite(m) else None
    return o


def med_last(x):
    """The median with None last: a number or infinity."""
    y = sorted(INF if v is None else v for v in x)
    k = len(y)
    return y[k // 2] if k % 2 else (y[k // 2 - 1] + y[k // 2]) / 2


# ------------------------------------------------------------------------------------------------- the ladder
def need(rows, j, t):
    """The flux (W/m2) at which clock column j comes at time t; ("below"|"above", None) outside the ladder."""
    pts = sorted((r[j], r[0]) for r in rows if r[j] is not None)
    if len(pts) < 2:
        return "above", None
    if t > pts[-1][0]:
        return "below", None
    if t < pts[0][0]:
        return "above", None
    T, q = np.log([p[0] for p in pts]), np.log([p[1] for p in pts])
    return "ok", float(np.exp(PchipInterpolator(T, q)(math.log(t))))


# ------------------------------------------------------------------------------------------------- the balance
SB, ZERO_C = 5.670374419e-8, 273.15
PITCH = 2 * RADIUS + 0.003
VOID = 1.5 * math.sqrt(3) * PITCH * PITCH - 3 * math.pi * RADIUS * RADIUS
WET_VOID, WET_GAPS = 4 * FACING_HALF, 2 * FACING_HALF         # six facing halves, two thirds and one third of each
OPEN_GAPS, OPEN_ENDS = 6 * 0.003 * HEIGHT, 2 * VOID
D_VOID = 4 * VOID / (2 * math.pi * RADIUS + 4 * math.pi * RADIUS)
C_SOLID = (61.75 - 4.5) / (0.065 - 0.009)
AMBIENT = 15.0
GASCON = 8.314462618
BURN = {"none": 0.0, "low": 96200.0, "high": 136500.0}
INPUTS = ("beta", "tau_s", "T_in_C", "m_gas_g", "m_out_g", "cp_gas", "T_sol_C", "relation", "fluid", "eps_gas", "T_s_C",
          "ends")
LOW = (0.05, 1.131, 1000., 12.13, 33.51, 1100., 200., 0., 0., 0., 15., 0.)
MID = (0.5, TAU21, 1250., 17.47, 41.18, 1300., 650., 0.5, 0., 0.5, 135., 1.)
HIGH = (1., 110., 1500., 22.81, 48.85, 1500., 1100., 1., 1., 1., 255.68, 1.)
OUTPUTS = ("share_six", "flux_mean_W_m2", "E_one_J", "E_six_J")


def film(flow, area, dh, fluid, w):
    """The film coefficient between the duct's relation (w = 0) and the bundle's (w = 1), in the logarithm."""
    dens = 101325.0 / (GASCON * 1000.0)
    k = 0.0677 + fluid * (0.460 - 0.0677)
    mu = dens * (1.227e-4 * 0.028965 + fluid * (8.438e-4 * 0.002016 - 1.227e-4 * 0.028965))
    pr = 0.730 + fluid * (0.675 - 0.730)
    re = flow * dh / (area * mu)
    r = np.where(re < 2300.0, 2300.0, re)
    fr = (1.82 * np.log10(r) - 1.64) ** -2 / 8.0
    gn = fr * (r - 1000.0) * pr / (1.0 + 12.7 * np.sqrt(fr) * (np.cbrt(pr) ** 2 - 1.0))
    duct = np.where(re >= 2300.0, np.maximum(gn, 7.541), 7.541)
    d = 2 * RADIUS
    re = flow * d / (area * mu)
    alone = 0.3 + 0.62 * np.sqrt(re) * np.cbrt(pr) / (1 + (0.4 / pr) ** (2 / 3)) ** 0.25 \
        * (1 + (re / 282000.0) ** 0.625) ** 0.8
    rows = np.where(re < 1000.0, 0.71 * np.sqrt(re), 0.35 * (2 / math.sqrt(3)) ** 0.2 * re ** 0.6) * pr ** 0.36
    cyl = np.where(re >= 100.0, np.maximum(alone, rows), alone)
    a = duct * k / dh
    b = np.maximum(cyl * k / d, a)
    return a ** (1 - w) * b ** w


def cool(Tup, C, A, h, e, Tw, q=0.0):
    """The mixed cell's temperature: C (Tup - T) + q = A [h (T - Tw) + e SB (T^4 - Tw^4)], by Newton from above, where
    the function is convex in T, so the steps go down to the root without passing it."""
    src = C * Tup + q + A * (h * Tw + e * SB * Tw ** 4)
    lin, rad = C + A * h, A * e * SB
    T = np.maximum(Tup + q / C, Tw)
    for _ in range(60):
        t3 = T * T * T
        step = (lin * T + rad * t3 * T - src) / (lin + 4 * rad * t3)
        T = T - step
        if np.max(np.abs(step)) < 1e-10:
            break
    return T


def ring_gas(X, burn="none"):
    """The gas side for rows X (n, 12): heat that the six facing halves take over the release, J, and the breach's."""
    beta, tau, Tin, mg, mo, cp, Tsol, w, fl, e, Tw, ends = (X[:, j] for j in range(12))
    Tin, Tw, T0 = Tin + ZERO_C, Tw + ZERO_C, AMBIENT + ZERO_C
    flow = beta * mg / 1000.0 / tau
    q = BURN[burn] * beta / tau
    C = flow * cp
    T = cool(Tin, C, WET_VOID, film(flow, OPEN_ENDS, D_VOID, fl, w), e, Tw, q)
    got = C * (Tin - T) + q
    left = np.where(ends >= 0.5, OPEN_GAPS / (OPEN_GAPS + OPEN_ENDS), 1.0)
    h, C2 = film(flow * left, OPEN_GAPS, 0.006, fl, w), C * left
    Tg = T
    for _ in range(60):
        Tg = cool(Tg, C2, WET_GAPS / 60, h, e, Tw)
    got = got + C2 * (T - Tg)
    ms = beta * np.maximum(mo - mg, 0.0) / 1000.0
    Ts = np.minimum(Tsol + ZERO_C, Tin)
    return {"gas_J": got * tau, "solids_J": ms * C_SOLID * np.maximum(Ts - Tw, 0.0), "T_void_C": T - ZERO_C,
            "breach_J": (C * (Tin - T0) + q) * tau + ms * C_SOLID * (Ts - T0)}


def outputs(X, solids="none", burn="none", gas=None):
    g = gas or ring_gas(X, burn)
    six = g["gas_J"] + (g["solids_J"] if solids == "all" else 0.0)
    return {"share_six": six / g["breach_J"], "flux_mean_W_m2": six / (6 * FACING_HALF * X[:, 1]), "E_one_J": six / 6,
            "E_six_J": six, "H_breach_J": g["breach_J"], "T_void_C": g["T_void_C"]}


def middle(**kw):
    x = dict(zip(INPUTS, MID))
    x.update(kw)
    return np.array([[x[n] for n in INPUTS]])


def cube(U):
    X = np.empty_like(U)
    for j, n in enumerate(INPUTS):
        if n == "tau_s":
            X[:, j] = LOW[j] * (HIGH[j] / LOW[j]) ** U[:, j]
        elif n == "ends":
            X[:, j] = U[:, j] >= 0.5
        else:
            X[:, j] = LOW[j] + (HIGH[j] - LOW[j]) * U[:, j]
    return X


def held(X, **kw):
    X = X.copy()
    for k, v in kw.items():
        X[:, INPUTS.index(k)] = v
    return X


def variance_shares(XA, XB, free, f):
    """First-order (Saltelli et al. 2010, centred) and total (Jansen 1999) shares of f's variance for the free inputs."""
    a, b = f(XA), f(XB)
    ab = []
    for j in free:
        X = XA.copy()
        X[:, j] = XB[:, j]
        ab.append(f(X))
    V = np.var(np.concatenate([a, b]), ddof=1)
    f0 = np.mean(np.concatenate([a, b]))
    return ([float(np.mean((b - f0) * (y - a)) / V) for y in ab], [float(np.mean((a - y) ** 2) / (2 * V)) for y in ab],
            float(V))


# ------------------------------------------------------------------------------------------------- the comparison
class Book:
    def __init__(self):
        self.compared, self.bad, self.only_here, self.only_there = 0, [], {}, {}

    @staticmethod
    def group(what):
        return " ".join(what.split("|")[0].split()[:2])

    def lack(self, what, side):
        d = self.only_here if side == "analysis" else self.only_there
        d[self.group(what)] = d.get(self.group(what), 0) + 1

    def see(self, what, analysis, mine, tol=TIGHT, same=True, floor=0.0):
        """same: both sides rest on the same records, so that a None against a number is a disagreement."""
        if analysis is None and mine is None:
            self.compared += 1 if same else 0
            return True
        if analysis is None or mine is None:
            if same:
                self.compared += 1
                self.bad.append({"what": what, "analysis": analysis, "recheck": mine})
                return False
            self.lack(what, "analysis" if analysis is None else "recheck")
            return True
        self.compared += 1
        if isinstance(mine, (str, bool)) or isinstance(analysis, (str, bool)):
            ok = analysis == mine
        else:
            ok = abs(analysis - mine) <= max(tol * max(abs(analysis), abs(mine)), floor)
        if not ok:
            self.bad.append({"what": what, "analysis": analysis, "recheck": mine})
        return ok

    def stats(self, what, analysis, mine, tol=TIGHT, scale=1.0):
        """Two summaries; unequal where one rests on fewer records."""
        if analysis is None and mine["n"] == 0:
            return
        if analysis is None or analysis.get("n") != mine["n"]:
            few = analysis is None or (analysis.get("n") or 0) < mine["n"]
            self.lack(what, "analysis" if few else "recheck")
            return
        for k in ("none", "median", "min", "max", "median_none_last"):
            if k in analysis:
                m = mine[k]
                self.see(what + "|" + k, analysis[k], m * scale if m is not None and k != "none" else m, tol)


def leaves(o, path=()):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaves(v, path + (str(k),))
    else:
        yield path, o


# ------------------------------------------------------------------------------------------------- the parts
def compare_histories(bk, H, ref):
    if ref is None:
        return bk.lack("histories", "analysis")
    for (t, c), h in H.items():
        a, w = ref.get("%d-%d" % (t, c)), "histories %d-%d|" % (t, c)
        if a is None:
            bk.lack(w, "analysis")
            continue
        pk = a["peak"] or {}
        for k, m in (("t_s", h["t_peak"]), ("T_C", h.get("T_peak")), ("confirmed", h["confirmed"])):
            bk.see(w + "peak " + k, pk.get(k), m)
        bk.see(w + "verdict", a["verdict"], h["verdict"])
        if h["t_peak"] is None:
            continue
        bk.see(w + "t_f_s", a["t_f_s"], h["t_f"])
        s = a.get("second") or {}
        for n, k in enumerate(("t_s", "T_C", "fall_K", "rise_K", "low_at_s")):
            bk.see(w + "second " + k, s.get(k), h["second"][n] if h["second"] else None)
        e = a.get("earlier_event") or {}
        for n, k in enumerate(("t_s", "T_C")):
            bk.see(w + "earlier " + k, e.get(k), h["earlier"][n] if h["earlier"] else None)
        for L in ("above_132", "above_255.7") + (("above_half_rise",) if c == 1 else ()):
            for n, k in enumerate(("up_s", "down_s", "s")):
                bk.see(w + L + " " + k, a[L].get(k), h[L][n])
        for n in (10, 30):
            bk.see(w + "cooling %d" % n, a["cooling_%ds_K_per_s" % n], h["cooling_%d" % n])
        bk.see(w + "visible", a["visible_seconds"], h["visible"])
        bk.see(w + "crossed", a["crossed_seconds"], h["crossed"])
        for k in h["classes"]:
            bk.see(w + "class " + k, a["classes"][k], h["classes"][k])


def prefix(recs, want, top=100):
    """The largest m in tens for which every one of the `want` ids of the draws below m is recorded."""
    m = 0
    while m < top and all(i in recs for d in range(m, m + 10) for i in want(d)):
        m += 10
    return m


def targets(first):
    out = {}
    for (t, _), s in first.items():
        out.setdefault(t, set()).update((s, s - 1))
    return out


def ba_id(t, d, node, s, ev):
    return "Ba|%d|%s|%s|%d|%s" % (t, d, node, s, ev)


def ba_ids(first, d):
    return [ba_id(t, d, n, s, ev) for t, ss in targets(first).items() for s in ss for n in ("facing", "right", "away")
            for ev in ((False, True) if n != "away" else (False,))]


def d_ids(d):
    return ["D|4|%s|%s|%s|%s|%s|True" % (d, fp, p, ck, SEARCH_TRIGGER[ck]) for fp in ("half", "sixth") for p in PULSE
            for ck in ("C8", "C1", "C4") if not (ck == "C8" and fp == "half" and p != "p1")]


def ok(rec):
    return rec is not None and rec.get("status") == "ok"


def clocks(bk, Ba, H, first, draws, ref):
    """Every neighbour's clocks; the analysis' summary compared; {(cell, node, end, event, draw): out} returned."""
    got = {}
    for key in CELLS:
        t, c = key
        a = ((ref or {}).get("clocks") or {}).get("%d-%d" % key, {})
        if a:
            bk.see("clocks %d-%d|t_132" % key, a.get("t_132_s"), first[key])
            bk.see("clocks %d-%d|t_peak" % key, a.get("t_peak_s"), H[key]["t_peak"])
            bk.see("clocks %d-%d|confirmed" % key, a.get("peak_confirmed"), H[key]["confirmed"])
        for node in ("facing", "right", "away"):
            for end, back in ENDS.items():
                for ev in (False, True) if node != "away" else (False,):
                    for who, ds in (("nominal", ["nominal"]), ("draws", range(draws))):
                        rs = [Ba.get(ba_id(t, d, node, first[key] - back, ev)) for d in ds]
                        outs = [r["out"] for r in rs if ok(r)]
                        for d, r in zip(ds, rs):
                            if ok(r):
                                got[(key, node, end, ev, d)] = r["out"]
                        ran = [o for o in outs if "clock_s" in o]
                        s = a.get("node", {}).get(node, {}).get(end + ("_event" if ev else ""), {}).get(who)
                        w = "clocks %d-%d|%s|%s|%s|%s" % (t, c, node, end, "event" if ev else "no event", who)
                        if s is None:
                            if outs:
                                bk.lack(w, "analysis")
                            continue
                        if s["runs"] not in (len(ran), len(outs)) or s["above_ceiling"] != len(outs) - len(ran):
                            bk.lack(w, "analysis" if s["runs"] + s["above_ceiling"] < len(outs) else "recheck")
                            continue
                        q = [o["q_W_m2"] for o in ran]
                        for ck in CLK:
                            m = stat([o["clock_s"][ck] for o in ran])
                            if s.get(ck) and s[ck].get("n") == len(outs) != len(ran):      # the ceiling's counted too
                                m = stat([o.get("clock_s", {}).get(ck) for o in outs])
                            bk.stats(w + "|" + ck, s.get(ck), m)
                        if s["q_kW_m2"]["n"] == len(ran):
                            bk.stats(w + "|q", s["q_kW_m2"], stat(q), scale=1e-3)
                        J = [x * FACING_HALF * H[key]["t_peak"] for x in q]
                        if s["J_at_peak"]["n"] == len(ran):
                            bk.stats(w + "|J", s["J_at_peak"], stat(J))
    return got


def needs(bk, Bc, H, draws, ref):
    """{(cell, clock, shift, draw): (state, q, J)} and the comparison of the summaries."""
    got = {}
    for key in CELLS:
        a = ((ref or {}).get("needs") or {}).get("%d-%d" % key, {}).get("clock", {})
        for j, ck in enumerate(CLK, 1):
            for name, sh in (("at_peak", 0), ("second_earlier", -1), ("second_later", 1)):
                for who, ds in (("nominal", ["nominal"]), ("draws", range(draws))):
                    v = []
                    for d in ds:
                        r = Bc.get("Bc|%d|%s" % (key[0], d))
                        if ok(r):
                            tt = H[key]["t_peak"] + sh
                            state, q = need(r["out"]["rows"], j, tt)
                            x = (state, q, None if q is None else q * FACING_HALF * tt)
                            got[(key, ck, sh, d)] = x
                            v.append(x)
                    s = a.get(ck, {}).get("%s_%s" % (who, name))
                    w = "needs %d-%d|%s|%s|%s" % (key + (ck, name, who))
                    below = sum(x[0] == "below" for x in v)
                    if s is None:
                        if v:
                            bk.lack(w, "analysis")
                        continue
                    bk.stats(w + "|q", s["q_kW_m2"], stat([x[1] for x in v], below), LOOSE, 1e-3)
                    bk.stats(w + "|J", s["J"], stat([x[2] for x in v], below), LOOSE)
    return got


def ring(bk, N, H, conf, draws, ref):
    """D256 (1): six times the median need over the confirmed neighbours, its shares and its powers."""
    out, ref = {}, (ref or {}).get("ring") or {}
    for who, ds in (("nominal", ["nominal"]), ("draws", list(range(draws)))):
        for ck in CLK:
            one = {}
            for key in conf:
                x = [N[(key, ck, 0, d)] for d in ds if (key, ck, 0, d) in N]
                v = [y[2] for y in x]
                if v:                      # the needs below the ladder first, as `stat` has them
                    one[key] = stat(v, sum(y[0] == "below" for y in x))["median_none_last"]
            if len(one) < len(conf) or not one:
                continue
            tp = float(np.median([H[k]["t_peak"] for k in one]))
            six = 6 * float(np.median(list(one.values())))
            pw = [6 * one[k] / H[k]["t_peak"] for k in one]
            o = {"six_J": six, "t_s": tp, "power_W": six / tp, "power_median_W": float(np.median(pw)),
                 "power_range_W": [min(pw), max(pw)], "over_E_avail": six / E_AVAIL,
                 "over_ejected": {k: six / v for k, v in EJECTED.items()}, "neighbours": len(one),
                 "ejected_median_power_W": {"1.131": EJECTED["median"] / 1.131, "4": EJECTED["median"] / 4,
                                            "21.39": EJECTED["median"] / TAU21, "110": EJECTED["median"] / 110}}
            out[ck + "_" + who] = o
            a = ref.get(ck + "_" + who)
            if a is None:
                bk.lack("ring %s_%s" % (ck, who), "analysis")
                continue
            mine = dict(leaves(o))
            for p, x in leaves(a):
                if p in mine and isinstance(x, list):
                    for n, y in enumerate(x):
                        bk.see("ring %s_%s|%s|%d" % (ck, who, "|".join(p), n), y, mine[p][n], LOOSE)
                elif p in mine:
                    bk.see("ring %s_%s|%s" % (ck, who, "|".join(p)), x, mine[p], LOOSE)
                else:
                    bk.lack("ring %s" % p[0], "recheck")
    return out


def followed(bk, Bb, ref):
    """D255: least and largest energies; and the analysis' entries, found by the case's words in their paths."""
    got = {}
    for r in Bb.values():
        k = (r["test"], r["cell"], r["node"], r["footprint"], r["draw"]["i"])
        o = r["out"] if ok(r) else {}
        lo, hi = o.get("E_least_J"), o.get("E_most_J")
        det = lo is not None and hi is not None and hi <= 2 * lo
        got[k] = {"least": lo, "most": hi, "determinable": det}
        if ok(r) and "determinable" in o and lo is not None:
            bk.see("followed record|%s" % r["id"], bool(o["determinable"]), det)
        for end in ("least", "most"):                         # the energy of the flux itself, steps of 0.5 s
            q = (o.get(end) or {}).get("q_W_m2")
            e = {"least": lo, "most": hi}[end]
            if q and e is not None:
                area = FACING_HALF * (2.0 if r["footprint"] == "whole" else 1.0)
                bk.see("followed flux|%s|%s" % (r["id"], end), e, float(np.sum(q)) * 0.5 * area, 1e-6)
    # the analysis' entries, "test-cell|node|footprint|draw" (this layout was filled in once the file was there; D261)
    by = {(r["test"], r["cell"], r["node"], r["footprint"], str(r["draw"]["i"])): r for r in Bb.values()}
    for name, o in ((ref or {}).get("followed") or {}).items():
        where, node, fp, draw = name.split("|")
        k = tuple(int(x) for x in where.split("-")) + (node, fp, draw)
        if k not in by:
            bk.lack("followed record", "recheck")
            continue
        g = got[k[:4] + (by[k]["draw"]["i"],)]
        for end in ("least", "most"):
            bk.see("followed %s|E_%s_J" % (name, end), o["E_%s_J" % end], g[end])
        bk.see("followed %s|determinable" % name, bool(o["determinable"]), g["determinable"])
        after = (by[k]["out"].get("after") or {}) if ok(by[k]) else {}
        for run, clocks in after.items():
            for ck, t in clocks.items():
                bk.see("followed %s|after|%s|%s" % (name, run, ck), ((o.get("after") or {}).get(run) or {}).get(ck), t)
    return got


def value(rec):
    """A search's threshold, J: the bracket's middle, zero, or None; and its status."""
    if not ok(rec):
        return None, None if rec is None else "failed"
    o = rec["out"]
    s = o.get("status")
    return (0.5 * (o["lo_J"] + o["hi_J"]) if s == "bracket" else 0.0 if s == "zero" else None), s


def replay(bk, recs, width):
    """Every bracket from its own runs: the largest without the event, the smallest with it, and its width."""
    for i, r in recs.items():
        if not ok(r) or r["out"].get("status") != "bracket":
            continue
        o = r["out"]
        lo = max((x[0] for x in o["runs"] if not x[1]), default=None)
        hi = min((x[0] for x in o["runs"] if x[1]), default=None)
        bk.see("brackets lo|" + i, o["lo_J"], lo, TIGHT, floor=1e-6)
        bk.see("brackets hi|" + i, o["hi_J"], hi, TIGHT, floor=1e-6)
        bk.see("brackets width|" + i, True, o["hi_J"] - o["lo_J"] <= width * 0.5 * (o["hi_J"] + o["lo_J"]) * (1 + 1e-9))
        bk.see("brackets middle|" + i, o["E_J"], 0.5 * (o["lo_J"] + o["hi_J"]))


def tfit():
    """Stage 19's thresholds of C8 at the central configuration with the fitted trigger: {(test, draw, pulse): J}."""
    out = {}
    for r in lines(os.path.join(RES, "stage19_runs", "Tfit", "*.jsonl")):
        g = r.get("cfg", {})
        if r.get("kind") == "threshold" and r.get("trigger") == "fit" and (g.get("amb"), g.get("h"), g.get("eps"),
                                                                           g.get("fr4")) == (1, 10.0, 0.8, "none"):
            out[(r["test"], r["draw"]["i"], r["pulse"])] = value(r)[0]
    return out


def over(a, b):
    return None if a is None or b is None or b == 0 else a / b


def thresholds(bk, D, D3, T19, draws, ref):
    ref = ref or {}
    nom, dr = {}, {}
    for t in (4, 5, 6):
        for tr in ("fit", "cap"):
            for fp in ("half", "sixth"):
                for p in PULSE:
                    for ck in ("C8", "C1", "C4"):
                        r = D.get("D|%d|nominal|%s|%s|%s|%s|True" % (t, fp, p, ck, tr))
                        E, s = value(r)
                        nom[(t, tr, fp, p, ck)] = E
                        k = "%d|%s|%s|%s|%s" % (t, tr, fp, p, ck)
                        a = (ref.get("nominal") or {}).get(k)
                        if r is None and a and a.get("status") is None:
                            continue
                        if a is None or a.get("status") is None or r is None:
                            bk.lack("thresholds nominal|" + k, "analysis" if r is not None else "recheck")
                            continue
                        bk.see("thresholds nominal|%s|E" % k, a["E_J"], E)
                        bk.see("thresholds nominal|%s|status" % k, a["status"], s)
    for d in range(draws):
        for fp in ("half", "sixth"):
            for p in PULSE:
                for ck in ("C8", "C1", "C4"):
                    if (fp, ck) == ("half", "C8") and p != "p1":
                        dr[(fp, p, ck, d)] = T19.get((4, d, {"p5": "tri5", "p21": "tri21"}[p]))
                    else:
                        dr[(fp, p, ck, d)] = value(D.get("D|4|%d|%s|%s|%s|%s|True" % (d, fp, p, ck, SEARCH_TRIGGER[ck])))[0]
    def dstat(v):
        s = stat(v)
        s["without_result"] = s["none"]
        return s

    def dsee(w, a, v):
        if a is None:
            return bk.lack(w, "analysis") if v else None
        have = [x for x in v if x is not None]
        if a["n"] not in (len(v), len(have)) or a["without_result"] != len(v) - len(have):
            return bk.lack(w, "analysis" if a["n"] < len(have) else "recheck")
        m = dstat(v)
        for k in ("median", "min", "max"):
            bk.see(w + "|" + k, a[k], m[k])
    out = {"draws": {}, "ratios": {}, "three_d": {}, "nominal": nom}
    for fp in ("half", "sixth"):
        for p in PULSE:
            for ck in ("C8", "C1", "C4"):
                v = [dr[(fp, p, ck, d)] for d in range(draws)]
                out["draws"][(fp, p, ck)] = dstat(v)
                dsee("thresholds draws|%s|%s|%s" % (fp, p, ck), (ref.get("draws") or {}).get("|".join((fp, p, ck))), v)
    pairs = [("sixth_over_half|" + p, ("sixth", p), ("half", p)) for p in PULSE]
    pairs += [("%s_over_%s|%s" % (a, b, fp), (fp, a), (fp, b)) for a, b in (("p1", "p5"), ("p1", "p21"), ("p5", "p21"))
              for fp in ("half", "sixth")]
    for ck in ("C8", "C1", "C4"):
        for name, x, y in pairs:
            v = [over(dr[x + (ck, d)], dr[y + (ck, d)]) for d in range(draws)]
            n = over(nom[(4, SEARCH_TRIGGER[ck]) + x + (ck,)], nom[(4, SEARCH_TRIGGER[ck]) + y + (ck,)])
            k = "%s|%s" % (name, ck)
            out["ratios"][k] = dict(dstat(v), nominal=n)
            a = (ref.get("ratios") or {}).get(k)
            dsee("ratios draws|" + k, a, v)
            if a:
                bk.see("ratios nominal|" + k, a.get("nominal"), n, same=False)
    for p in PULSE:
        for ck in ("C8", "C1", "C4"):
            E = {fp: value(D3.get("|".join((fp, p, ck))))[0] for fp in ("half", "sixth", "half_low", "sixth_low")}
            o = {"E_J": E, "over_half": {fp: over(E[fp], E["half"]) for fp in E}}
            out["three_d"][(p, ck)] = o
            a = (ref.get("three_d") or {}).get(p + "|" + ck) or {}
            for q, x in leaves(o):
                b = a.get(q[0], {}).get(q[1])
                bk.see("three_d %s|%s|%s" % (p, ck, "|".join(q)), b, x, same=False)
            for fp in ("half", "sixth"):
                s = value(D.get("D|4|nominal|%s|%s|%s|%s|False" % (fp, p, ck, SEARCH_TRIGGER[ck])))[0]
                r = over(s, E[fp])
                a3 = (ref.get("against_3d") or {}).get("|".join((fp, p, ck))) or {}
                out["three_d"][(p, ck)]["section_" + fp] = r
                w = "against_3d %s|%s|%s|" % (fp, p, ck)
                bk.see(w + "section", a3.get("section_J"), s, same=False)
                bk.see(w + "3d", a3.get("three_d_J"), E[fp], same=False)
                bk.see(w + "ratio", a3.get("section_over_three_d"), r, same=False)
                if ck == "C8":                               # D259 (2): C8 alone decides
                    bk.see(w + "used", a3.get("section_used"), None if r is None else abs(r - 1) <= 0.15, same=False)
    sr = ref.get("searches") or {}
    bad = {n: [i for i, r in R.items() if value(r)[0] is None] for n, R in (("section", D), ("three_d", D3))}
    out["without"] = {n: len(b) for n, b in bad.items()}
    for n, R in (("section", D), ("three_d", D3)):
        if sr.get(n) == len(R):
            bk.see("searches %s|without" % n, len(sr[n + "_without_result"]), len(bad[n]))
        else:
            bk.lack("searches " + n, "analysis")
    return out


def pct(x, q):
    return float(np.percentile(x, q))


def balance_part(bk, ref, rows_path, n_log2=14, light=False):
    """The balance at the 200 rows, at the centre, over the inputs, its variance shares and the energy by a time."""
    ref, out = ref or {}, {}
    if rows_path and os.path.exists(rows_path):
        with open(rows_path) as fh:
            rows = list(csv.DictReader(fh))
        X = np.array([[float(r[n]) for n in INPUTS] for r in rows])
        y = outputs(X)
        for n, r in enumerate(rows):
            for k in OUTPUTS:
                bk.see("balance rows|%d|%s" % (n, k), float(r[k]), float(y[k][n]))
    else:
        bk.lack("balance rows", "analysis")
    for name, kw in (("central", {}), ("sun_138.5C", {"T_in_C": 138.5}), ("mishra_cp", {"cp_gas": 3386.0})):
        for key, a in (ref.get(name) or {}).items():
            tau, beta = map(float, key.split("|"))
            y = outputs(middle(tau_s=tau, beta=beta, **kw))
            for k in y:
                if k in a:
                    bk.see("balance %s|%s|%s" % (name, key, k), a[k], float(y[k][0]))
    U = qmc.Sobol(24, scramble=True, seed=20).random(2 ** n_log2)
    XA, XB = cube(U[:, :12]), cube(U[:, 12:])
    combos = {"none_none": ("none", "none"), "all_none": ("all", "none"), "none_low": ("none", "low"),
              "none_high": ("none", "high"), "all_high": ("all", "high")}

    def percentiles(w, X, a, which):
        gas = {}
        for c in which:
            s, b = combos[c]
            if b not in gas:
                gas[b] = ring_gas(X, b)
            y = outputs(X, s, b, gas[b])
            for k in OUTPUTS:
                for q, x in (a[c].get(k) or {}).items():
                    bk.see("%s|%s|%s|%s" % (w, c, k, q), x, pct(y[k], float(q)))
    fx = ref.get("fixed") or {}
    percentiles("balance all_inputs", XA, {c: fx.get("all_inputs_" + c, {}) for c in combos}, combos)
    for key, a in fx.items():
        if key.startswith("tau_"):
            percentiles("balance fixed|" + key, held(XA, tau_s=float(key[4:])), {"none_none": a}, ["none_none"])
    if not light:
        for key, a in (ref.get("over") or {}).items():
            tau, beta = map(float, key.split("|"))
            percentiles("balance over|" + key, held(XA, tau_s=tau, beta=beta), a, [c for c in combos if c in a])

    def share(X):
        return outputs(X)["share_six"]
    out["variance"] = {}
    for name, kw in (("all_twelve", {}), ("beta_0.5_tau_4", {"beta": 0.5, "tau_s": 4.0})):
        free = [j for j, n in enumerate(INPUTS) if n not in kw]
        S1, ST, V = variance_shares(held(XA, **kw), held(XB, **kw), free, share)
        out["variance"][name] = {"names": [INPUTS[j] for j in free], "first_order": S1, "total": ST, "variance": V}
        a = (ref.get("variance") or {}).get(name)
        if a is None:
            bk.lack("balance variance", "analysis")
            continue
        bk.see("variance %s|V" % name, a["variance"], V, LOOSE)
        for n, j in enumerate(free):
            m = a["names"].index(INPUTS[j])
            bk.see("variance %s|first|%s" % (name, INPUTS[j]), a["first_order"][m], S1[n], LOOSE, floor=1e-9)
            bk.see("variance %s|total|%s" % (name, INPUTS[j]), a["total"][m], ST[n], LOOSE, floor=1e-9)
    y, z = outputs(XA), outputs(XA, "all", "high")
    out["by_time"] = {}
    for T in (6.0, 110.0):
        f = np.minimum(1.0, T / XA[:, 1])
        out["by_time"][T] = {"one": y["E_one_J"] * f, "ring_on_one": z["E_six_J"] * f}
        a = (ref.get("by_time") or {}).get("%g" % T) or {}
        for name, v in (("one_neighbour_J", "one"), ("ring_on_one_all_solids_and_burning_J", "ring_on_one")):
            for q, x in a.get(name, {}).items():
                bk.see("balance by_time|%g|%s|%s" % (T, name, q), x, pct(out["by_time"][T][v], float(q)))
    c = {tau: {k: float(v[0]) for k, v in outputs(middle(tau_s=tau)).items()} for tau in (1.131, 4.0, 6.0, TAU21, 110.0)}
    out["central"] = c
    out["at"] = {tau: outputs(held(XA, tau_s=tau)) for tau in (6.0, TAU21, 110.0)}
    return out


# ------------------------------------------------------------------------------------------------- the synthesis
def rule(good, bad):
    return "consistent" if good else "inconsistent" if bad else "silent"


def synthesis(H, conf, flux, first, C, N, T, T19, bal, draws):
    """The table of D259 (1). A cell whose records are not all there is None."""
    t = {r: {} for r in ("R1", "R2", "R3")}
    n = 0
    for k in CELLS:
        q = [(flux.get((k[0], "nominal")) or {}).get(node, {}).get(str(first[k]), {}).get("q_W_m2")
             for node in ("facing", "right")]
        n += any(x is not None and x <= 1e6 for x in q)
    t["R1"]["L1"] = t["R2"]["L1"] = rule(n >= 14, n < 9)
    t["R3"]["L1"] = "silent"
    for r, ev in (("R1", False), ("R2", True)):
        hit, whole = 0, True
        for k in conf:
            o = [C.get((k, node, "early", ev, "nominal")) for node in ("facing", "right")]
            whole &= all(o)
            x = [y["clock_s"]["C8"] for y in o if y and y.get("clock_s", {}).get("C8") is not None]
            hit += bool(x) and min(x) <= H[k]["t_peak"] + 1
        t[r]["L2"] = rule(hit >= len(conf) / 2, hit == 0) if whole else None
    v = [H[k]["verdict"] for k in conf]
    det = [x for x in v if x != "not determinable"]
    two = det.count("two events")
    t["R3"]["L2"] = "silent" if len(det) < 6 else rule(two >= len(det) / 2, two <= len(det) / 2)
    med = {}
    for r, ck in (("R1", "C8"), ("R2", "C4")):
        x = [N[(k, ck, 0, "nominal")][2] for k in conf if (k, ck, 0, "nominal") in N]
        med[r] = med_last(x) if len(x) == len(conf) else None
    per = [[T19[(te, d, "tri5")] for d in range(100) if (te, d, "tri5") in T19] for te in (4, 5, 6)]
    med["R3"] = float(np.median([np.median(x) for x in per])) if all(per) else None
    tp = float(np.median([H[k]["t_peak"] for k in conf]))
    when = {"R1": tp, "R2": tp, "R3": 110.0}
    for r in t:
        if med[r] is None:
            t[r]["L3"] = t[r]["L4"] = t[r]["L5"] = None
            continue
        six = 6 * med[r]
        t[r]["L3"] = rule(six <= EJECTED["least"], six > E_AVAIL)
        t[r]["L4"] = rule(six / when[r] <= EJECTED["median"] / TAU21, six / when[r] > EJECTED["median"] / 1.131)
        b = (bal or {}).get("by_time", {}).get(when[r])
        t[r]["L5"] = None if b is None else rule(med[r] <= pct(b["one"], 95), med[r] > np.max(b["ring_on_one"]))
    least = {}
    for r, ck in (("R1", "C8"), ("R2", "C4"), ("R3", "C8")):
        if draws:
            E = {fp: T["draws"][(fp, "p5", ck)]["median"] for fp in ("half", "sixth")}
        else:
            E = {fp: T["nominal"][(4, SEARCH_TRIGGER[ck], fp, "p5", ck)] for fp in ("half", "sixth")}
        d3 = T["three_d"][("p5", ck)]
        for fp in ("half_low", "sixth_low"):
            x = d3["over_half"][fp]
            E[fp] = None if x is None or E["half"] is None else x * E["half"]
        s = d3["section_sixth"]
        if ck == "C8" and s is not None and abs(s - 1) > 0.15 and E["half"] is not None:
            E["sixth"] = d3["over_half"]["sixth"] * E["half"]
        whole = all(x is not None for x in E.values())
        least[r] = min(E.values()) if whole else None
        t[r]["L6"] = rule(6 * least[r] <= EJECTED["least"], 6 * least[r] > E_AVAIL) if whole else None
    return t, {"L1_neighbours": n, "R3_two_of_determinable": [two, len(det)], "median_need_J": med,
               "R3_threshold_by_test_J": [float(np.median(x)) if x else None for x in per], "L6_least_J": least}


def compare_synthesis(bk, mine, ref):
    if ref is None:
        return bk.lack("synthesis", "analysis")
    words = ("consistent", "inconsistent", "silent")
    for r in mine:
        for L, v in mine[r].items():
            hits = {x for p, x in leaves(ref) if isinstance(x, str) and x in words
                    and r in re.split(r"[|_ .]", "|".join(p)) and L in re.split(r"[|_ .]", "|".join(p))}
            if len(hits) != 1:
                bk.lack("synthesis cells", "analysis")
            else:
                bk.see("synthesis %s|%s" % (r, L), hits.pop(), v, same=False)


# ------------------------------------------------------------------------------------------------- the predictions
def verdicts(H, conf, first, C, N, T, F, bal, rg, draws, counts):
    """{prediction: [held | failed | not scored, what was found]} by predictions_stage20.md's pass rules."""
    out = {}

    def say(p, found, test):
        full = all(x is not None for x in (found.values() if isinstance(found, dict) else [found]))
        out[p] = ["not scored" if not full else "held" if test() else "failed", found]

    def c8(k, node, end, ev, d, ck="C8"):
        o = C.get((k, node, end, ev, d))
        return ("no run",) if o is None else o.get("clock_s", {}).get(ck)

    def early(node):
        x = [c8(k, node, e, False, d) for k in CELLS for e in ENDS for d in range(draws)]
        if not x or ("no run",) in x:
            return None
        return min((v for v in x if v is not None), default=INF)

    def nominal(node, end, ev, ck="C8", keys=CELLS):
        x = [c8(k, node, end, ev, "nominal", ck) for k in keys]
        return None if ("no run",) in x else [INF if v is None else v for v in x]
    a = early("facing")
    say("P1a", a, lambda: 9 < a < 14)
    b = early("right")
    say("P1b", b, lambda: 5 <= b <= 9)
    x = nominal("facing", "late", False)
    m = None if x is None else float(np.median(x))
    say("P1c", m, lambda: 22 <= m <= 42)
    x = nominal("right", "early", False, keys=conf)
    n = None if x is None else sum(v <= H[k]["t_peak"] + 1 for k, v in zip(conf, x))
    say("P1d", n, lambda: n == 0)
    x = nominal("facing", "late", False, "C4")
    lag = None if x is None else max(v - first[k] for k, v in zip(CELLS, x))
    by = None if x is None else sum(v <= H[k]["t_peak"] for k, v in zip(CELLS, x) if k in conf)
    say("P2a", {"largest_lag_s": lag, "by_the_peak": by}, lambda: lag <= 0.6 and by == len(conf))
    at = {}
    for s in (2, 3):
        v = {}
        for k in CELLS:
            for e, back in ENDS.items():
                if first[k] - back == s:
                    y = c8(k, "facing", e, False, "nominal", "C1")
                    v[k[0]] = None if y == ("no run",) else INF if y is None else y
        at[s] = float(np.median(list(v.values()))) if len(v) == 3 and None not in v.values() else None
    late = {}
    for e in ENDS:
        x = nominal("facing", e, False, "C1", conf)
        late[e] = None if x is None else sum(v > H[k]["t_peak"] for k, v in zip(conf, x))
    say("P2b", {"C1_at_q2_s": at[2], "C1_at_q3_s": at[3], "later_than_peak_early": late["early"],
                "later_than_peak_late": late["late"]},
        lambda: 5.2 <= at[2] <= 6.6 and 8.2 <= at[3] <= 10.2 and late["early"] <= 3)
    x, y = nominal("facing", "early", True), nominal("facing", "early", True, keys=conf)
    me = None if x is None else float(np.median(x))
    cn = None if y is None else sum(v <= H[k]["t_peak"] + 1 for k, v in zip(conf, y))
    say("P2c", {"median_s": me, "within": cn}, lambda: 7.0 <= me <= 8.6 and 4 <= cn <= 6)
    sec = [H[k]["second"][0] for k in conf if H[k]["verdict"] == "two events"]
    ms = float(np.median(sec)) if sec else INF
    say("P3", {"two_events": len(sec), "median_time_s": ms}, lambda: 4 <= len(sec) <= 10 and ms > 12)
    fl = [F.get(k + ("facing", "half", "nominal")) for k in conf]
    if None in fl:
        out["P4a"] = out["P4b"] = ["not scored", None]
    else:
        e = [f["least"] for f in fl if f["least"] is not None]
        md = float(np.median(e)) if e else INF
        say("P4a", md, lambda: 3000 <= md <= 7000)
        dt = sum(f["determinable"] for f in fl)
        say("P4b", {"followed": len(e), "factor_at_most_2": dt}, lambda: len(e) >= 9 and dt >= 7)
    for p, ck, lo, hi in (("P5a", "C4", 1150, 1320), ("P5b", "C1", 2000, 2600), ("P5c", "C8", 9000, 14000)):
        z = [N.get((k, ck, 0, "nominal")) for k in conf]
        w = None if None in z else med_last([v[2] for v in z])
        say(p, w, lambda: lo <= w <= hi)
    pw = {ck: (rg.get(ck + "_nominal") or {}).get("power_median_W") for ck in ("C8", "C1")}
    say("P6", pw, lambda: 9000 <= pw["C8"] <= 14000 and 1900 <= pw["C1"] <= 2700)
    if bal:
        c, at = bal["central"], bal["at"]
        s = {"central_21": c[TAU21]["share_six"], "central_1": c[1.131]["share_six"],
             "p2.5_21": pct(at[TAU21]["share_six"], 2.5), "p97.5_21": pct(at[TAU21]["share_six"], 97.5)}
        say("P7a", s, lambda: 0.20 <= s["central_21"] <= 0.42 and 0.05 <= s["central_1"] <= 0.18
            and 0.08 <= s["p2.5_21"] <= 0.25 and 0.45 <= s["p97.5_21"] <= 0.75)
        u = pct(at[110.0]["E_six_J"], 97.5)
        say("P7b", u, lambda: 17000 <= u <= 27000)
        g = {"central_J": c[6.0]["E_six_J"], "p95_J": pct(at[6.0]["E_six_J"], 95),
             "six_C4_J": (rg.get("C4_nominal") or {}).get("six_J"), "six_C1_J": (rg.get("C1_nominal") or {}).get("six_J")}
        say("P7c", g, lambda: g["central_J"] < g["six_C4_J"] < g["p95_J"] < g["six_C1_J"])
        f = {"1.131": c[1.131]["flux_mean_W_m2"], "4": c[4.0]["flux_mean_W_m2"]}
        say("P8", f, lambda: 95600 < f["1.131"] < 200700 and f["4"] < 95600)
        for p, name, want in (("P9a", "all_twelve", "tau_s"), ("P9b", "beta_0.5_tau_4", "fluid")):
            v = bal["variance"][name]
            first_ = v["names"][int(np.argmax(v["total"]))]
            say(p, first_, lambda: first_ == want)
    R, D3 = T["ratios"], T["three_d"]

    def band(p, val, lim):
        say(p, val, lambda: all(lim[k][0] <= val[k] <= lim[k][1] for k in val))
    all_draws = {k: r["median"] if r["n"] and not r["none"] else None for k, r in R.items()}
    band("P10a", {p: all_draws["sixth_over_half|%s|C8" % p] for p in PULSE}, dict.fromkeys(PULSE, (0.90, 1.10)))
    band("P10b", {p: D3[(p, "C8")]["over_half"]["half_low"] for p in PULSE}, dict.fromkeys(PULSE, (0.87, 1.07)))
    band("P10c", {p: all_draws["sixth_over_half|%s|C1" % p] for p in PULSE},
         {"p1": (0.29, 0.43), "p5": (0.35, 0.49), "p21": (0.46, 0.60)})
    band("P10d", {p: D3[(p, "C1")]["over_half"]["half_low"] for p in PULSE}, dict.fromkeys(PULSE, (0.45, 0.60)))
    band("P11a", {k: all_draws["p1_over_%s|half|C8" % k] for k in ("p5", "p21")}, {"p5": (0.93, 1.03), "p21": (0.86, 0.98)})
    v = {}
    for p in ("p5", "p21"):
        x = [over(T["nominal"][(t, "cap", "half", "p1", "C1")], T["nominal"][(t, "cap", "half", p, "C1")])
             for t in (4, 5, 6)]
        v[p] = None if None in x else float(np.median(x))
    band("P11b", v, {"p5": (0.577 * 0.85, 0.577 * 1.15), "p21": (0.304 * 0.85, 0.304 * 1.15)})
    z = all_draws["p1_over_p21|half|C1"]
    say("P11c", z, lambda: z > 0.35)
    done = counts["D"] >= SECTION_JOBS - 16 * (100 - draws) and draws > 0 and counts["D3"] == D3_JOBS
    say("P12a", {"section": T["without"]["section"] if done else None, "three_d": T["without"]["three_d"] if done else None},
        lambda: T["without"]["section"] <= 10 and T["without"]["three_d"] <= 2)
    nf = [f for k, f in F.items() if k[4] == "nominal"]
    miss = sum(f["least"] is None for f in nf) if len(nf) == 72 else None
    say("P12b", miss, lambda: miss <= 20)
    return out


# ------------------------------------------------------------------------------------------------- all of it
def main(write=True, refdir=RES, light=False, n_log2=14):
    bk = Book()
    ref = {k: load(os.path.join(refdir, "stage20_%s.json" % k)) for k in ("histories", "partB", "partC", "partD",
                                                                          "synthesis", "scorecard")}
    rec = {p: records(p, RUNS) for p in ("Ba", "Bb", "Bc", "D", "D3")}
    H = histories()
    compare_histories(bk, H, ref["histories"])
    conf = [k for k in CELLS if H[k]["confirmed"]]
    _, first = paper()
    first = {k: v for k, v in first.items() if k in CELLS}
    own = min(prefix(rec["Ba"], lambda d: ba_ids(first, d)), prefix(rec["D"], d_ids),
              prefix(rec["Bc"], lambda d: ["Bc|%d|%d" % (t, d) for t in (4, 5, 6)]))
    said = [r["draws"] for r in (ref["partB"], (ref["partD"] or {}).get("searches"))
            if r and isinstance(r.get("draws"), int)]
    draws = min([own] + said)
    flux = {(r["test"], r["draw"]["i"]): r["out"]["flux"]
            for r in lines(os.path.join(RES, "stage19_runs", "F", "*.jsonl")) if ok(r) and "flux" in r["out"]}
    for r in rec["Ba"].values():                             # the flux each run was given is Stage 19's
        if ok(r):
            q = flux[(r["test"], r["draw"]["i"])][r["node"]][str(r["sec"])]["q_W_m2"]
            bk.see("fluxes record|" + r["id"], r["out"].get("q_W_m2"), q)
    C = clocks(bk, rec["Ba"], H, first, draws, ref["partB"])
    N = needs(bk, rec["Bc"], H, draws, ref["partB"])
    rg = ring(bk, N, H, conf, draws, ref["partB"])
    for t, a in ((ref["partB"] or {}).get("trigger_hot") or {}).items():
        for L in ("above_132", "above_255.7", "above_half_rise"):
            for n, k in ((0, "up_s"), (2, "s")):
                bk.see("trigger_hot %s|%s|%s" % (t, L, k), a[L][k], H[(int(t), 1)][L][n])
    F = followed(bk, rec["Bb"], ref["partB"])
    replay(bk, rec["D"], 0.01)
    replay(bk, rec["D3"], 0.05)
    T19 = tfit()
    T = thresholds(bk, rec["D"], rec["D3"], T19, draws, ref["partD"])
    bal = balance_part(bk, ref["partC"], os.path.join(refdir if os.path.exists(os.path.join(
        refdir, "stage20_partC_rows.csv")) else RES, "stage20_partC_rows.csv"), n_log2, light)
    table, basis = synthesis(H, conf, flux, first, C, N, T, T19, bal, draws)
    compare_synthesis(bk, table, ref["synthesis"])
    V = verdicts(H, conf, first, C, N, T, F, bal, rg, draws, {k: len(v) for k, v in rec.items()})
    card = (ref["scorecard"] or {}).get("predictions") or {}
    for p, (v, _) in V.items():
        if p in card:
            bk.see("verdicts %s" % p, card[p]["verdict"], v)
        else:
            bk.lack("verdicts", "analysis")
    want = {"Ba": len(ba_ids(first, "nominal")), "Bb": 72, "Bc": 3, "D": 126, "D3": D3_JOBS}
    nom = {p: sum(1 for r in rec[p].values() if p == "D3" or r["draw"]["i"] == "nominal") for p in rec}
    below = sorted({"%d-%d %s %+d s" % (k[0] + k[1:3]) for k, x in N.items() if x[0] == "below"})
    out = {"compared": bk.compared, "disagreements": bk.bad,
           "missing": {"numbers_the_analysis_lacks": bk.only_here, "numbers_the_recheck_lacks": bk.only_there,
                       "nominal_records": {p: "%d of %d" % (nom[p], want[p]) for p in want}, "draws_read": draws,
                       "draws_recorded_whole": own, "needs_below_the_ladder": below,
                       "failed_records": {p: sum(not ok(r) for r in rec[p].values()) for p in rec}},
           "verdicts": {p: {"verdict": v, "found": f} for p, (v, f) in V.items()},
           "synthesis": {"cells": table, "basis": basis}, "ring": rg,
           "variance": (bal or {}).get("variance")}
    if write:
        with open(os.path.join(RES, "stage20_recheck.json"), "w") as fh:
            json.dump(clean(out), fh, indent=1)
            fh.write("\n")
    v = [x[0] for x in V.values()]
    n = [v.count(k) for k in ("held", "failed", "not scored")]
    print("stage20 recheck: %d numbers compared, %d disagreements; draws read %d; verdicts: %d held, %d failed, %d not "
          "scored of %d" % (bk.compared, len(bk.bad), draws, *n, len(v)))
    return out


def clean(o):
    """Plain JSON: infinities as words, numpy's numbers as Python's."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.generic):
        o = o.item()
    return "not reached" if isinstance(o, float) and not math.isfinite(o) else o


if __name__ == "__main__":
    arg = sys.argv[1:]
    R_ = main(write="--no-write" not in arg, refdir=arg[arg.index("--ref") + 1] if "--ref" in arg else RES)
    if "--no-write" in arg:
        print(json.dumps(clean({k: R_[k] for k in ("disagreements", "missing", "verdicts", "synthesis")}), indent=1))
