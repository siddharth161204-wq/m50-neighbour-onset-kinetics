"""Stage 17, Part B: the paper's sampling scored against brute force (Brief 35; DECISIONS.md D200 (2) and (3);
`predictions_stage17.md`, "How each statistic is computed").

Item 1, inside the pool: the 2n draws of A and B as the population, E2 the low-fidelity output and EX the high-fidelity
one; the distribution of EX estimated from N of its values chosen in four ways (at random; the paper's Algorithm 1 with
a uniform proposal; with the optimal proposal; the optimal way's sample with the lower tail fitted), each repeated, and
scored against the pool's own quantiles.
Item 2, as the method is meant to be used: the paper's Algorithm 2 on the lumped thresholds of N0 new draws in
PT-Exp4, EX searched for the draws it chooses, scored against the pool's intervals.

This module holds the pieces both items share: the bandwidth, the weighted quantile, the pool's quantiles and their
distribution-free intervals, and the number of values taken whole at each end.
"""
import math
import os
import sys

import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

P_LEVELS = (0.01, 0.05, 0.5)              # the quantiles scored (the brief)
SIZES = (50, 100, 150, 200)               # N (the brief)
WAYS = ("random", "uniform", "optimal", "tail")
N_REPS = 500                              # repetitions of each way at each N (the brief)


def wquantile(v, w, p):
    """The p-quantile of values v with weights w: the sorted values interpolated linearly at positions
    (S_i - w_i) / (1 - w_i), S_i the cumulative normalised weight, which with equal weights are (i - 1)/(n - 1),
    numpy's linear rule (R's default)."""
    v = np.asarray(v, dtype=float)
    w = np.asarray(w, dtype=float)
    o = np.argsort(v, kind="mergesort")
    vs, ws = v[o], w[o] / w.sum()
    pos = (np.cumsum(ws) - ws) / (1.0 - ws)
    return float(np.interp(p, pos, vs))


def bandwidth(v, w=None):
    """Silverman's rule as R's bw.nrd0, 0.9 min(s, IQR/1.34) n^(-1/5), s falling back to the standard deviation where
    the interquartile range is 0. With weights: s the weighted standard deviation with the reliability correction,
    the quartiles by `wquantile`, n Kish's effective size (sum w)^2 / sum w^2. Equal weights give bw.nrd0."""
    v = np.asarray(v, dtype=float)
    w = np.ones(v.size) if w is None else np.asarray(w, dtype=float)
    wn = w / w.sum()
    m = float(np.sum(wn * v))
    s = math.sqrt(float(np.sum(wn * (v - m) ** 2)) / (1.0 - float(np.sum(wn ** 2))))
    iqr = wquantile(v, w, 0.75) - wquantile(v, w, 0.25)
    lo = min(s, iqr / 1.34)
    if not lo:
        lo = s or abs(float(v[0])) or 1.0
    n_eff = float(w.sum()) ** 2 / float(np.sum(w ** 2))
    return 0.9 * lo * n_eff ** -0.2


def pool_quantile(v, p):
    """The pool's own p-quantile: its k-th smallest value, k = ceil(p M)."""
    v = np.sort(np.asarray(v, dtype=float))
    k = int(math.ceil(p * v.size - 1e-9))
    return float(v[max(k, 1) - 1])


def pool_interval(M, p, level=0.95):
    """The distribution-free interval for the p-quantile of M values, as order statistics (l, u), 1-based: l the
    largest with P(K <= l - 1) <= (1 - level)/2 and u the smallest with P(K <= u - 1) >= 1 - (1 - level)/2, K binomial
    with M and p."""
    a = 0.5 * (1.0 - level)
    cdf = stats.binom.cdf(np.arange(M + 1), M, p)          # cdf[j] = P(K <= j)
    l = max(j + 1 for j in range(M) if cdf[j] <= a)
    u = min(j + 1 for j in range(M) if cdf[j] >= 1.0 - a)
    return l, u


def r_of(N):
    """The number of values taken whole at each end at size N: round(N/6), the paper's 25 of 150."""
    return int(round(N / 6.0))


# ------------------------------------------------------------------------------------------------ item 1, in the pool
import stage17_mf as MF                   # noqa: E402

SEED = 20261207                           # this stage's seed (stage17_models.SEED); item 1's stream is [SEED, 5, ...]


def setup(X, Y):
    """What every repetition in one pool shares: the density of X, a Gaussian kernel estimate of the whole pool's X
    with `bandwidth`; the paper's piecewise linear regression of Y on X over the whole pool (the known mean function
    Algorithm 1 assumes); the pool's own quantiles of Y; and a cache of the optimal proposal by (x_L, x_R), which
    depend only on N."""
    X = np.asarray(X, dtype=float)
    Y = np.asarray(Y, dtype=float)
    hX = bandwidth(X)
    ones = np.ones(X.size)
    return {"X": X, "Y": Y, "M": X.size, "hX": hX, "f_X": lambda x: MF.kde_pdf(x, X, ones, hX),
            "fit": MF.fit_plr(X, Y), "q": [pool_quantile(Y, p) for p in P_LEVELS], "proposals": {}}


def _optimal_of(S):
    def proposal_of(xL, xR):
        key = (xL, xR)
        if key not in S["proposals"]:
            S["proposals"][key] = MF.plr_proposal(S["fit"], S["f_X"], xL, xR)
        return S["proposals"][key]
    return proposal_of


def one(way, S, N, k):
    """The k-th repetition of a way at size N: its sample (indices into the pool and weights), its estimate of the
    distribution of Y (`cdf`), the estimate's quantiles at P_LEVELS and its value at the pool's own quantiles. The
    stream is [SEED, 5, N, k, w], w the way's place in WAYS; the tail way is made on the optimal way's sample of the
    same repetition, so it uses the optimal way's stream."""
    w_i = WAYS.index("optimal" if way == "tail" else way)
    rng = np.random.default_rng([SEED, 5, N, k, w_i])
    r = r_of(N)
    if way == "random":
        idx = rng.choice(S["M"], N, replace=False)
        w = np.ones(N)
    else:
        prop = (lambda xL, xR: MF.Uniform(xL, xR)) if way == "uniform" else _optimal_of(S)
        idx, _lab, _x, w, _p, _xL, _xR = MF.algorithm1(S["X"], N, r, r, prop, rng, S["f_X"])
    Ys = S["Y"][idx]
    h = bandwidth(Ys, w)
    if way == "tail":
        est = MF.Modified(Ys, w, h, r, None)
        cdf = est.cdf
    else:
        def cdf(y, Ys=Ys, w=w, h=h):
            return MF.kde_cdf(y, Ys, w, h)
    q = [float(MF.quantile_of(cdf, p, float(Ys.min()), float(Ys.max()))) for p in P_LEVELS]
    return {"idx": np.asarray(idx), "w": np.asarray(w, dtype=float), "h": h, "cdf": cdf, "q": q,
            "F": [float(v) for v in cdf(np.array(S["q"]))]}


def item1(X, Y, n_reps=N_REPS, sizes=SIZES):
    """Part B item 1 in one pool: each way at each N, n_reps repetitions; per (way, N, p) the root mean square error
    of the estimate's p-quantile against the pool's and of its distribution function there against p, their mean
    errors and spreads, and the gain over random choice (the random way's error over the way's)."""
    S = setup(X, Y)
    rows, reps = {}, {}
    for N in sizes:
        for way in WAYS:
            R = [one(way, S, N, k) for k in range(n_reps)]
            reps[(way, N)] = [(r["q"], r["F"]) for r in R]
            for j, p in enumerate(P_LEVELS):
                dq = np.array([r["q"][j] for r in R]) - S["q"][j]
                dF = np.array([r["F"][j] for r in R]) - p
                rows[(way, N, p)] = {"rmse_q": float(np.sqrt(np.mean(dq ** 2))), "bias_q": float(np.mean(dq)),
                                     "sd_q": float(np.std(dq, ddof=1)) if n_reps > 1 else 0.0,
                                     "rmse_F": float(np.sqrt(np.mean(dF ** 2))), "bias_F": float(np.mean(dF)),
                                     "sd_F": float(np.std(dF, ddof=1)) if n_reps > 1 else 0.0}
        for way in WAYS[1:]:
            for p in P_LEVELS:
                ref = rows[("random", N, p)]
                row = rows[(way, N, p)]
                row["gain_q"] = ref["rmse_q"] / row["rmse_q"]
                row["gain_F"] = ref["rmse_F"] / row["rmse_F"]
    return {"rows": rows, "reps": reps, "pool_q": S["q"], "M": S["M"], "hX": S["hX"], "fit_k": S["fit"]["k"],
            "fit_monotone": S["fit"]["monotone"], "n_reps": n_reps, "sizes": list(sizes)}


# ------------------------------------------------------------------------------------------------ item 2, as meant to be used
import json                               # noqa: E402
import time                               # noqa: E402
import stage17_models as MD               # noqa: E402
import stage17_run as RUN                 # noqa: E402

RES = os.path.join(os.path.dirname(HERE), "results")
ALG2 = {"N": 150, "r": 25, "n0": 15}      # the paper's case and the authors' plrSampler (D200 (3))


class _Stop(Exception):
    def __init__(self, j, rec):
        super().__init__("EX of new draw %d ended %s" % (j, rec["status"]))
        self.j, self.rec = j, rec


class _Paused(Exception):
    """The stop file exists (`stage17_run.STOP`, D201): no further search is started; started again, the algorithm
    replays from its records."""


def _pool(n):
    """The pool of n processes in which Part B item 2's runs are made ahead (D210): started afresh, each with the
    thread counts of one (`stage17_models`), and importing the code as the driver does."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    return ProcessPoolExecutor(max_workers=n, mp_context=multiprocessing.get_context("spawn"))


def alg2_population():
    """The population of item 2: the recorded E2 of the N0 new draws in PT-Exp4 (`stage17_run` B2L), a zero as 0 J,
    an above or failed search left out and counted. Returns (X, J, counts), J[i] the new draw of X[i]. Refuses while
    any new draw's E2 is missing."""
    recs = {}
    for r in RUN.read_lines(os.path.join(RUN.RUNS, "partb", "lumped_w*.jsonl")):
        recs.setdefault(r["j"], r)
    missing = [j for j in range(RUN.N0) if j not in recs]
    if missing:
        raise RuntimeError("%d of %d new draws' E2 are not recorded yet" % (len(missing), RUN.N0))
    X, J, counts = [], [], {}
    for j in range(RUN.N0):
        r = recs[j]
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        if r["status"] in ("bracket", "zero"):
            X.append(0.0 if r["status"] == "zero" else float(r["E_J"]))
            J.append(j)
    return np.array(X), np.array(J, dtype=int), counts


def run_alg2(N=ALG2["N"], r=ALG2["r"], n0=ALG2["n0"], ahead=0):
    """Item 2: the paper's Algorithm 2 (`stage17_mf.algorithm2_pool`) on the population, from the stream
    [SEED, 4], f_X the kernel estimate of the population's E2 with `bandwidth`; each EX it asks for is read from the
    records (results/stage17_runs/partb/alg2_thr.jsonl) or searched and recorded. Started again it replays the
    algorithm from the records. A chosen draw whose EX search ends above or failed stops the item, recorded as not
    completed (D200 (3); predictions); the stop file pauses it before its next search, recorded as paused (D201).
    With ahead > 0 each search is made by `stage17_models.threshold_ahead` in one pool of that many processes, the runs
    it may ask for next made ahead of their turn and those never asked for recorded in
    results/stage17_runs/partb_alg2/ahead_unused.jsonl (D210); the searches are the same. Writes
    results/stage17_partb_alg2.json."""
    X, J, counts = alg2_population()
    draws = MD.new_draws(RUN.N0)
    path = os.path.join(RUN.RUNS, "partb", "alg2_thr.jsonl")
    done = {rec["j"]: rec for rec in RUN.read_lines(path)}
    log = MD.RunLog(os.path.join(RUN.RUNS, "partb_alg2"), "alg2")
    unused = os.path.join(RUN.RUNS, "partb_alg2", "ahead_unused.jsonl")
    pool = _pool(ahead) if ahead else None
    searched = []

    def y_of(i):
        j = int(J[i])
        if j not in done:
            if RUN.stopped():
                raise _Paused()
            if pool is None:
                res = MD.threshold("section", RUN.PT, draws[j], log=log, label="partB2_alg2_%d" % j)
            else:
                res = MD.threshold_ahead("section", RUN.PT, draws[j], log, "partB2_alg2_%d" % j, pool, unused)
            rec = dict(RUN._compact(res), j=j, finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            RUN._append(path, rec)
            done[j] = rec
            searched.append(j)
            print(rec["finished_utc"], "alg2", len(done), "EX searched", rec["status"], rec["n_runs"], "runs",
                  flush=True)
        rec = done[j]
        if rec["status"] not in ("bracket", "zero"):
            raise _Stop(j, rec)
        return 0.0 if rec["status"] == "zero" else float(rec["E_J"])

    hX = bandwidth(X)
    ones = np.ones(X.size)
    out = {"what": "Part B item 2: the paper's Algorithm 2 on the new draws' lumped thresholds in PT-Exp4",
           "N": N, "r": r, "n0": n0, "seed": [SEED, 4], "population": int(X.size), "population_counts": counts,
           "bandwidth_X_J": hX}
    try:
        idx, lab, x, y, w, init, fit, xL, xR = MF.algorithm2_pool(
            X, N, r, r, n0, lambda v: MF.kde_pdf(v, X, ones, hX, chunk=64), y_of, np.random.default_rng([SEED, 4]))
    except _Stop as e:
        out.update(status="stopped", stopped_at={"j": e.j, "status": e.rec["status"]}, ex_searched=len(done))
    except _Paused:
        out.update(status="paused", ex_searched=len(done))
    else:
        out.update(status="completed", sample_j=[int(J[i]) for i in idx], labels=[str(v) for v in lab],
                   x=[float(v) for v in x], y=[float(v) for v in y], w=[float(v) for v in w],
                   init_j=[int(J[i]) for i in init], x_L=xL, x_R=xR, ex_searched=len(done),
                   fit={"k": fit["k"], "psi": fit["psi"], "monotone": fit["monotone"]})
    finally:
        if pool is not None:
            pool.shutdown(wait=True)                         # the runs made ahead end, and the unused are recorded
    out["searched_this_start"] = len(searched)
    out["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    json.dump(out, open(os.path.join(RES, "stage17_partb_alg2.json"), "w"), indent=1)
    return out


def score_alg2(y, w, pool, r=ALG2["r"], _override_q=None):
    """P7's score: the estimate (eq. 4.1 with the lower tail alone, r values, on the algorithm's weighted values) at
    the 1 %, 5 % and 50 % levels, each inside when it lies between the pool's l-th and u-th smallest EX, ends included,
    (l, u) by `pool_interval` for the pool's size; the kernel estimate's quantiles beside it; the 0.1 % quantile
    reported. _override_q replaces estimates (for the test of an end equal to the estimate only)."""
    y = np.asarray(y, dtype=float)
    w = np.asarray(w, dtype=float)
    ps = np.sort(np.asarray(pool, dtype=float))
    h = bandwidth(y, w)
    est = MF.Modified(y, w, h, r, None)
    lo, hi = float(y.min()), float(y.max())
    out = {"bandwidth_J": h, "M": int(ps.size), "scored": [], "kernel_only": [],
           "q001_J": float(MF.quantile_of(est.cdf, 0.001, lo, hi)),
           "tail": {"y_L": est.yL, "xi": est.xiL, "sigma": est.sL, "c_L": est.cL, "converged": est.okL}}
    for j, p in enumerate(P_LEVELS):
        q = float(MF.quantile_of(est.cdf, p, lo, hi))
        if _override_q is not None and _override_q[j] is not None:
            q = float(_override_q[j])
        l, u = pool_interval(ps.size, p)
        out["scored"].append({"p": p, "estimate_J": q, "order_statistics": [l, u],
                              "interval_J": [float(ps[l - 1]), float(ps[u - 1])],
                              "inside": bool(ps[l - 1] <= q <= ps[u - 1])})
        out["kernel_only"].append(float(MF.quantile_of(lambda v: MF.kde_cdf(v, y, w, h), p, lo, hi)))
    return out
