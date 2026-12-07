"""Stage 17's check V3 (predictions_stage17.md, Checks): every registered number and verdict recomputed from the run
records by code separate from the code that made them, and set against the analysis's results and its scorecard,
before the note's lines are written (the brief; DECISIONS.md D204).

Separate code: this file imports the standard library and numpy only. No module of this stage (stage17_*) and none
of the archive's, and not scipy, whose special functions and optimiser the analysis uses: the normal distribution
function here is math.erfc's, and the generalized Pareto fit is a profile likelihood solved by bisection. Every rule
is restated below from predictions_stage17.md and DECISIONS.md D198 to D202, and written afresh.

It reads files only:
  the run records: results/stage17_runs/parta/thr_w*.jsonl (Part A), partc/thr_w*.jsonl (Part C) and
    partb/alg2_thr.jsonl (Part B item 2's EX); every threshold is first derived again from its search's recorded runs
    by replaying A2's rule;
  results/stage17_partb_alg2.json: which draws Algorithm 2 chose and their weights, which only the algorithm gives
    (each chosen EX is checked against its record); the estimate and its score are recomputed here;
  results/stage17_partB1.json: the optimal proposal's 500 estimates at N = 150, which rest on the paper's piecewise
    linear regression; the random way's 500 estimates, the pool's quantiles and the gain are recomputed here;
  results/stage17_partC.json: the two piecewise linear fits' breakpoints and values (the regression's choice of
    breakpoints); the fits' values are checked as least squares at those breakpoints and the residual spreads, d and
    every Part C statistic are recomputed here;
  the analysis's results (stage17_partA.json, stage17_partB1.json, stage17_partB2.json, stage17_partC.json) and
    stage17_scorecard.json, against which every recomputed number and verdict is set.
Writes results/stage17_recheck.json. Run: python3 src/stage17_recheck.py [--res DIR]
"""
import argparse
import glob
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RES = os.path.join(ROOT, "results")

# ------------------------------------------------------------------------------------------------ the registered rules
SEED = 20261207
PT, ST = "M50_PT_Exp4", "M50_ST_Exp3"
TESTS = (PT, ST)
SHORT = {PT: "PT", ST: "ST"}
N = 250                                    # draws per sample in each test (A0.6, D199 (5))
SAMPLES = ("A", "B", "AK", "AR", "AC")     # AK, AR, AC: A with K, then R, then C taken from B
GROUPS = ("K", "R", "C")
GROUP_KEYS = {"K": ("kin",), "R": ("k_r", "k_z", "c_roll"), "C": ("h_c",)}
EX_NOMINAL = {PT: 7062.5, ST: 10281.25}    # Part A0 (predictions, P5)
VALUE = ("bracket", "zero")
P_LEVELS = (0.01, 0.05, 0.5)
B1_N, B1_REPS, B1_WAY_RANDOM = 150, 500, 0  # P6: N = 150; 500 repetitions; the random way's stream [SEED, 5, N, k, 0]
B2_R = 25                                  # Part B item 2's r
N_C_RANDOM, N_C_LOWEST = 150, 50           # Part C's sets; the random one by the stream [SEED, 3]
E0, FACTOR, WIDTH, E_MIN, E_MAX, MAX_RUNS = 8000.0, 1.5, 0.01, 1.0, 1.0e6, 40     # A2's rule (D174 (3), D199 (2))
REL_TOL = 1e-9                             # agreement of a number recomputed by the same arithmetic
EST_TOL = 1e-5                             # agreement of an estimate found by a different numerical route


def read_jsonl(pattern):
    out = []
    for f in sorted(glob.glob(pattern)):
        with open(f) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
    return out


# ------------------------------------------------------------------------------------------------ a search, replayed
def value(status, E_J):
    """A search as it enters (predictions): a bracket its midpoint, a zero 0 J, an above infinite, a failed one None."""
    if status == "bracket":
        return float(E_J)
    if status == "zero":
        return 0.0
    if status == "above":
        return math.inf
    return None


def replay(rec):
    """A2's rule replayed on a search's recorded runs, each [energy, event, ...] in the order made: every energy must
    be the one the rule asks for next, and the search's status, bracket and threshold must be the rule's. Returns a
    list of the differences found (empty when the record is the rule's)."""
    runs = rec.get("runs") or []
    k = [0]

    class Short(Exception):
        pass

    def take(e):
        if k[0] >= len(runs):
            raise Short(e)
        r = runs[k[0]]
        k[0] += 1
        if float(r[0]) != e:
            raise ValueError("run %d at %r J where the rule asks %r J" % (k[0], r[0], e))
        return bool(r[1])

    E, lo, hi = E0, None, None
    try:
        for _ in range(MAX_RUNS):
            if take(E):
                hi = E if hi is None else min(hi, E)
            else:
                lo = E if lo is None else max(lo, E)
            if lo is not None and hi is not None:
                if hi - lo <= WIDTH * 0.5 * (lo + hi):
                    break
                E = 0.5 * (lo + hi)
            elif hi is None:
                E = E * FACTOR
                if E > E_MAX:
                    break
            else:
                E = E / FACTOR
                if E < E_MIN:
                    lo = 0.0
                    if take(0.0):
                        hi, lo = 0.0, 0.0
                    break
    except Short as s:
        if rec.get("status") == "failed":
            fa = rec.get("failed_at_J")
            return [] if fa is None or float(fa) == float(s.args[0]) else ["failed at %r J, the rule's next %r J" % (fa, s.args[0])]
        return ["the record ends before the rule does"]
    except ValueError as e:
        return [str(e)]
    if rec.get("status") == "failed":
        return ["a failed search whose runs complete the rule"]
    if k[0] != len(runs):
        return ["%d runs after the rule's end" % (len(runs) - k[0])]
    status = "above" if hi is None else ("zero" if hi == 0.0 and lo == 0.0 else "bracket")
    E_J = None if (lo is None or hi is None) else 0.5 * (lo + hi)
    out = []
    if status != rec.get("status"):
        out.append("status %s, the rule's %s" % (rec.get("status"), status))
    if E_J != rec.get("E_J") or lo != rec.get("lo_J") or hi != rec.get("hi_J"):
        out.append("bracket (%r, %r] and %r J, the rule's (%r, %r] and %r J"
                   % (rec.get("lo_J"), rec.get("hi_J"), rec.get("E_J"), lo, hi, E_J))
    return out


# ------------------------------------------------------------------------------------------------ order statistics
def avg_ranks(v):
    """Ranks 1..n with ties averaged; infinite values are larger than every finite one and tied with each other."""
    v = np.asarray(v, dtype=float)
    o = np.argsort(v, kind="mergesort")
    s = v[o]
    r = np.empty(v.size)
    i = 0
    while i < v.size:
        j = i
        while j + 1 < v.size and s[j + 1] == s[i]:
            j += 1
        r[o[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    return r


def spearman(x, y):
    """Spearman's coefficient over the draws where neither value is None: the correlation of the averaged ranks."""
    pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    rx = avg_ranks([a for a, _ in pairs])
    ry = avg_ranks([b for _, b in pairs])
    dx, dy = rx - rx.mean(), ry - ry.mean()
    return float(np.sum(dx * dy) / math.sqrt(float(np.sum(dx * dx)) * float(np.sum(dy * dy)))), len(pairs)


def kth_smallest(v, p):
    """The k-th smallest of the values that enter (None left out), k = ceil(p M)."""
    s = sorted(float(a) for a in v if a is not None)
    k = int(math.ceil(p * len(s) - 1e-9))
    return s[max(k, 1) - 1]


def wquantile_step(v, w, p):
    """The smallest value whose cumulative share of the weight reaches p."""
    pairs = sorted((float(a), float(b)) for a, b in zip(v, w) if a is not None)
    W = sum(b for _, b in pairs)
    c = 0.0
    for a, b in pairs:
        c += b / W
        if c >= p - 1e-12:
            return a
    return pairs[-1][0]


def binom_cdf(j, M, p):
    """P(K <= j), K binomial with M and p, summed in logarithms."""
    if j < 0:
        return 0.0
    if j >= M:
        return 1.0
    lp, lq = math.log(p), math.log1p(-p)
    terms = [math.lgamma(M + 1) - math.lgamma(i + 1) - math.lgamma(M - i + 1) + i * lp + (M - i) * lq
             for i in range(0, j + 1)]
    m = max(terms)
    return min(1.0, math.exp(m) * sum(math.exp(t - m) for t in terms))


def binom_interval(M, p, level=0.95):
    """The 95 % interval of a p-quantile of M values (predictions, P7): the l-th and u-th smallest, l the largest with
    P(K <= l - 1) <= (1 - level)/2 and u the smallest with P(K <= u - 1) >= 1 - (1 - level)/2."""
    a = 0.5 * (1.0 - level)
    cdf = [binom_cdf(j, M, p) for j in range(M + 1)]
    l = max(j + 1 for j in range(M) if cdf[j] <= a)
    u = min(j + 1 for j in range(M) if cdf[j] >= 1.0 - a)
    return l, u


# ------------------------------------------------------------------------------------------------ the shares
def shares(out):
    """First-order (Saltelli et al., centred on f0, the mean of every output of the five samples) and total (Jansen)
    shares of K, R and C (D198 (1), D199 (1)): mean((f(B) - f0)(f(A_B) - f(A))) / V and mean((f(A) - f(A_B))^2) / (2 V),
    V the variance of the outputs of A and B with divisor 2n - 1; a row not finite in any of the five samples is left
    out of all five (D198 (3)). out: sample -> outputs by row, None where not finite."""
    rows = len(out["A"])
    keep = [i for i in range(rows)
            if all(out[s][i] is not None and math.isfinite(out[s][i]) for s in SAMPLES)]
    y = {s: np.array([float(out[s][i]) for i in keep]) for s in SAMPLES}
    f0 = float(np.mean(np.concatenate([y[s] for s in SAMPLES])))
    ab = np.concatenate([y["A"], y["B"]])
    V = float(np.sum((ab - ab.mean()) ** 2) / (ab.size - 1))
    first, total = [], []
    for s in ("AK", "AR", "AC"):
        first.append(float(np.mean((y["B"] - f0) * (y[s] - y["A"]))) / V)
        total.append(float(np.mean((y["A"] - y[s]) ** 2)) / (2.0 * V))
    return {"first_order": first, "total": total, "rows_used": len(keep), "rows_left_out": rows - len(keep)}


# ------------------------------------------------------------------------------------------------ a distribution's estimates
def wquantile_linear(v, w, p):
    """The weighted quantile of D200 (2)'s bandwidth: the sorted values interpolated linearly at the positions
    (S_i - w_i)/(1 - w_i), S_i the cumulative normalised weight."""
    v = np.asarray(v, dtype=float)
    w = np.asarray(w, dtype=float)
    o = np.argsort(v, kind="mergesort")
    vs, ws = v[o], w[o] / np.sum(w)
    pos = (np.cumsum(ws) - ws) / (1.0 - ws)
    return float(np.interp(p, pos, vs))


def bandwidth(v, w=None):
    """Silverman's bandwidth from weighted values (predictions): 0.9 min(s, IQR/1.34) n^(-1/5), s the weighted standard
    deviation with the reliability correction, the quartiles by `wquantile_linear`, n Kish's effective size; s where
    the interquartile range is zero."""
    v = np.asarray(v, dtype=float)
    w = np.ones(v.size) if w is None else np.asarray(w, dtype=float)
    wn = w / np.sum(w)
    m = float(np.sum(wn * v))
    s = math.sqrt(float(np.sum(wn * (v - m) ** 2)) / (1.0 - float(np.sum(wn * wn))))
    iqr = wquantile_linear(v, w, 0.75) - wquantile_linear(v, w, 0.25)
    a = min(s, iqr / 1.34)
    if not a:
        a = s or abs(float(v[0])) or 1.0
    n_eff = float(np.sum(w)) ** 2 / float(np.sum(w * w))
    return 0.9 * a * n_eff ** -0.2


_ERFC = np.frompyfunc(math.erfc, 1, 1)


def norm_cdf(x):
    return 0.5 * _ERFC(-np.asarray(x, dtype=float) / math.sqrt(2.0)).astype(float)


def kde_cdf(y, Y, w, h):
    """The Gaussian kernel estimate's distribution function at y: sum of w Phi((y - Y)/h) over sum of w."""
    y = np.atleast_1d(np.asarray(y, dtype=float))
    Y = np.asarray(Y, dtype=float)
    w = np.asarray(w, dtype=float) / np.sum(w)
    return np.array([float(np.sum(w * norm_cdf((a - Y) / h))) for a in y])


def bisect(f, p, lo, hi, tol=1e-9):
    """The x with f(x) = p for an increasing f, the bracket widened until it holds p."""
    span = max(hi - lo, 1.0)
    while f(lo) > p:
        lo -= span
        span *= 2.0
    span = max(hi - lo, 1.0)
    while f(hi) < p:
        hi += span
        span *= 2.0
    while hi - lo > tol * max(1.0, abs(lo)):
        c = 0.5 * (lo + hi)
        if f(c) < p:
            lo = c
        else:
            hi = c
    return 0.5 * (lo + hi)


def kde_quantile(Y, w, h, p):
    Y = np.asarray(Y, dtype=float)
    return bisect(lambda a: float(kde_cdf(a, Y, w, h)[0]), p, float(Y.min()), float(Y.max()))


def gpd_loglik(z, w, sigma, xi):
    if sigma <= 0.0 or xi <= -1.0:
        return -math.inf
    if abs(xi) < 1e-9:
        return -float(np.sum(w * (math.log(sigma) + z / sigma)))
    t = 1.0 + xi * z / sigma
    if np.any(t <= 0.0):
        return -math.inf
    return -float(np.sum(w * (math.log(sigma) + (1.0 + 1.0 / xi) * np.log(t))))


def gpd_sigma(z, w, xi):
    """The scale that maximises the weighted likelihood at a fixed shape: the root in sigma of
    sum w (1 + xi) z / (sigma + xi z) = sum w, which decreases in sigma from above to below it."""
    W = float(np.sum(w))
    zmax = float(np.max(z))
    lo = max(0.0, -xi * zmax) * (1.0 + 1e-12) + 1e-300
    hi = max(zmax, 1.0)
    g = lambda s: float(np.sum(w * (1.0 + xi) * z / (s + xi * z))) - W
    while g(hi) > 0.0:
        hi *= 2.0
    for _ in range(200):
        c = 0.5 * (lo + hi)
        if g(c) > 0.0:
            lo = c
        else:
            hi = c
        if hi - lo <= 1e-13 * hi:
            break
    return 0.5 * (lo + hi)


def gpd_fit(z, w):
    """The weighted maximum likelihood fit of the generalized Pareto distribution to exceedances z > 0 with weights w,
    over xi > -1 (D197): the profile likelihood in xi, the scale solved at each xi, maximised over a grid and then by
    golden sections around the grid's best point. Returns (xi, sigma)."""
    z = np.asarray(z, dtype=float)
    w = np.asarray(w, dtype=float)
    prof = lambda xi: gpd_loglik(z, w, gpd_sigma(z, w, xi), xi)
    grid = np.concatenate([np.linspace(-0.9999, -0.5, 60), np.linspace(-0.5, 2.0, 400), np.linspace(2.0, 10.0, 80)])
    vals = [prof(x) for x in grid]
    j = int(np.argmax(vals))
    a, b = grid[max(j - 1, 0)], grid[min(j + 1, grid.size - 1)]
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    c, d = b - gr * (b - a), a + gr * (b - a)
    fc, fd = prof(c), prof(d)
    for _ in range(200):
        if fc > fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = prof(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = prof(d)
        if b - a < 1e-12:
            break
    xi = 0.5 * (a + b)
    return xi, gpd_sigma(z, w, xi)


def gpd_sf(t, xi, sigma):
    t = max(float(t), 0.0)
    if abs(xi) < 1e-12:
        return math.exp(-t / sigma)
    base = 1.0 + xi * t / sigma
    return base ** (-1.0 / xi) if base > 0.0 else 0.0


class LowerTail:
    """Eq. (4.1) with the lower tail alone (D200 (2), the authors' rule): y_L the r-th smallest value; the generalized
    Pareto tail fitted to the values strictly below it, weighted; its share c_L the weighted fraction strictly below;
    the kernel estimate above y_L; the whole divided by c_L plus the kernel's mass above y_L."""

    def __init__(self, y, w, r):
        self.y = np.asarray(y, dtype=float)
        self.w = np.asarray(w, dtype=float)
        self.yL = float(np.sort(self.y)[r - 1])
        below = self.y < self.yL
        self.cL = float(np.sum(self.w[below]) / np.sum(self.w))
        self.xi, self.sigma = gpd_fit(self.yL - self.y[below], self.w[below])
        self.h = bandwidth(self.y, self.w)
        self.kL = float(kde_cdf(self.yL, self.y, self.w, self.h)[0])
        self.total = self.cL + (1.0 - self.kL)

    def cdf(self, a):
        if a <= self.yL:
            return self.cL * gpd_sf(self.yL - a, self.xi, self.sigma) / self.total
        return (self.cL + float(kde_cdf(a, self.y, self.w, self.h)[0]) - self.kL) / self.total

    def quantile(self, p):
        return bisect(self.cdf, p, float(self.y.min()), float(self.y.max()))


# ------------------------------------------------------------------------------------------------ Part C's d
def d_value(s3, e3, sx, ex):
    """d = E3/EX - 1 (predictions; D202 (4)): an above E3 infinite; a failed E3, or an EX not ended in a value, left
    out (None); a zero EX infinite where E3 is positive and 0 where E3 is zero too."""
    if s3 == "failed" or sx not in VALUE:
        return None
    if s3 == "above":
        return math.inf
    a = 0.0 if s3 == "zero" else float(e3)
    b = 0.0 if sx == "zero" else float(ex)
    if b == 0.0:
        return math.inf if a > 0.0 else 0.0
    return a / b - 1.0


# ------------------------------------------------------------------------------------------------ the verdicts
def _strictly_largest(v, g):
    i = GROUPS.index(g)
    return all(v[i] > v[j] for j in range(3) if j != i)


def verdicts(S):
    """Each prediction's verdict by its registered rule, restated; "not scored" where a statistic is missing."""
    out = {}

    def rule(pid, needed, test):
        if any(x is None for x in needed):
            out[pid] = "not scored"
        else:
            out[pid] = "holds" if test() else "fails"

    sh = S.get("shares") or {}
    g = lambda t, key, kind: (((sh.get(t) or {}).get(key) or {}).get(kind))
    rule("P1", [g(t, k, "first_order") for t in ("PT", "ST") for k in ("E2", "EX")],
         lambda: all(g(t, k, "first_order")[0] < 0.15 for t in ("PT", "ST") for k in ("E2", "EX")))
    rule("P2", [g(t, k, kind) for t in ("PT", "ST") for k in ("E2", "EX") for kind in ("first_order", "total")],
         lambda: all(_strictly_largest(g(t, k, kind), "C" if t == "PT" else "R")
                     for t in ("PT", "ST") for k in ("E2", "EX") for kind in ("first_order", "total")))
    sp = S.get("spearman") or {}
    rule("P3", [sp.get("PT"), sp.get("ST")], lambda: sp["PT"] >= 0.70 and 0.40 <= sp["ST"] <= 0.90)
    fr = S.get("fraction_EX_above_E2") or {}
    rule("P4", [fr.get("PT"), fr.get("ST")], lambda: fr["PT"] >= 0.80 and fr["ST"] <= 0.05)
    q = S.get("q05_below_nominal_EX") or {}
    rule("P5", [q.get("PT"), q.get("ST")], lambda: all(0.05 <= q[t] <= 0.30 for t in ("PT", "ST")))
    gn = S.get("gain_optimal_150_q05") or {}
    rule("P6", [gn.get("PT"), gn.get("ST")], lambda: all(0.8 <= gn[t] <= 2.0 for t in ("PT", "ST")))
    ins = S.get("B2_inside")
    rule("P7", [ins], lambda: all(ins))
    rule("P8", [S.get("C_random_median_abs_d"), S.get("C_random_fraction_abs_d_le_0.10"), S.get("C_lowest_median_abs_d")],
         lambda: (S["C_random_median_abs_d"] <= 0.05 and S["C_random_fraction_abs_d_le_0.10"] >= 0.90
                  and S["C_lowest_median_abs_d"] <= 0.10))
    nb = S.get("not_bracketing") or {}
    vals = [(nb.get(t) or {}).get(k) for t in ("PT", "ST") for k in ("E2", "EX")]
    rule("P9", vals, lambda: all(x <= 0.02 for x in vals))
    rule("P10", [g("PT", "ratio", "first_order"), g("ST", "ratio", "first_order")],
         lambda: (_strictly_largest(g("PT", "ratio", "first_order"), "C")
                  and _strictly_largest(g("ST", "ratio", "first_order"), "R")))
    md = S.get("median_weighted_vs_unweighted_EX") or {}
    rule("P11", [md.get("PT"), md.get("ST")], lambda: md["PT"] <= -0.05 and abs(md["ST"]) <= 0.02)
    rule("P12", [S.get("sd_ratio_EX_over_E2")], lambda: S["sd_ratio_EX_over_E2"] < 0.5)
    return out


# ------------------------------------------------------------------------------------------------ from the records
def _same(a, b, tol):
    if a is None or b is None:
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    a, b = float(a), float(b)
    if math.isinf(a) or math.isinf(b) or math.isnan(a) or math.isnan(b):
        return a == b or (math.isnan(a) and math.isnan(b))
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def load_part_a(runs):
    """Part A's records by (model, test, sample, i), every search replayed; conflicts between two records of one
    search and every difference from the rule listed."""
    by, conflicts, problems = {}, [], []
    for r in read_jsonl(os.path.join(runs, "parta", "thr_w*.jsonl")):
        key = (r["model"], r["test"], r["sample"], int(r["i"]))
        p = replay(r)
        if p:
            problems.append({"search": list(key), "differences": p})
        if key in by:
            if (by[key]["status"], by[key].get("E_J")) != (r["status"], r.get("E_J")):
                conflicts.append(list(key))
            continue
        by[key] = r
    return by, conflicts, problems


def design_problems(by):
    """The draws of the records against the design: one draw per (test, sample, row) for both models, the same draw
    in both tests, and AK, AR and AC equal to A but in K, R or C, which are B's."""
    D, out = {}, []
    for (m, t, s, i), r in by.items():
        k = (t, s, i)
        if k in D and D[k] != r["draw"]:
            out.append("the two models' draws differ at %s %s %d" % k)
        D.setdefault(k, r["draw"])
    for (t, s, i), d in D.items():
        o = D.get((PT if t == ST else ST, s, i))
        if o is not None and o != d:
            out.append("the two tests' draws differ at %s %d" % (s, i))
        if s in ("AK", "AR", "AC"):
            a, b = D.get((t, "A", i)), D.get((t, "B", i))
            if a is None or b is None:
                continue
            for grp, keys in GROUP_KEYS.items():
                src = b if grp == s[1] else a
                for key in keys:
                    if d[key] != src[key]:
                        out.append("%s %s %d: %s is not %s's" % (t, s, i, key, "B" if src is b else "A"))
    return out


def test_arrays(by, test):
    A = {s: {"E2": [None] * N, "E2_status": [None] * N, "EX": [None] * N, "EX_status": [None] * N,
             "h_c": [None] * N} for s in SAMPLES}
    for (m, t, s, i), r in by.items():
        if t != test or i >= N:
            continue
        k = "E2" if m == "lumped" else "EX"
        A[s][k + "_status"][i] = r["status"]
        A[s][k][i] = value(r["status"], r.get("E_J"))
        A[s]["h_c"][i] = float(r["draw"]["h_c"])
    return A


def recheck(res=RES):
    runs = os.path.join(res, "stage17_runs")
    load = lambda f: json.load(open(os.path.join(res, f))) if os.path.exists(os.path.join(res, f)) else None
    an = {"A": load("stage17_partA.json"), "B1": load("stage17_partB1.json"), "B2": load("stage17_partB2.json"),
          "C": load("stage17_partC.json"), "alg2": load("stage17_partb_alg2.json"), "score": load("stage17_scorecard.json")}
    out = {"what": "V3: every registered number and verdict recomputed from the run records by separate code",
           "rows": []}
    rows = out["rows"]

    def compare(name, mine, theirs, tol=REL_TOL):
        rows.append({"number": name, "recheck": mine, "analysis": theirs, "agree": _same(mine, theirs, tol)})

    by, conflicts, problems = load_part_a(runs)
    out["part_a_searches"] = len(by)
    out["part_a_conflicts"] = conflicts
    out["part_a_replay_differences"] = problems
    out["design_differences"] = design_problems(by)
    S = {"shares": {}, "spearman": {}, "fraction_EX_above_E2": {}, "q05_below_nominal_EX": {}, "not_bracketing": {},
         "median_weighted_vs_unweighted_EX": {}, "gain_optimal_150_q05": {}}
    pools = {}
    for test in TESTS:
        t = SHORT[test]
        A = test_arrays(by, test)
        a_an = (an["A"] or {}).get(test) or {}
        nb = {}
        for key, model in (("E2", "lumped"), ("EX", "section")):
            st = [x for s in SAMPLES for x in A[s][key + "_status"] if x is not None]
            nb[key] = (sum(1 for x in st if x != "bracket") / len(st)) if st else None
            compare("P9 %s %s fraction" % (t, key), nb[key], ((a_an.get("not_bracketing") or {}).get(model) or {}).get("fraction"))
        S["not_bracketing"][t] = nb
        complete = all(x is not None for s in SAMPLES for k in ("E2_status", "EX_status") for x in A[s][k])
        if complete:
            sh = {}
            for key in ("E2", "EX", "ratio"):
                o = {}
                for s in SAMPLES:
                    if key == "ratio":
                        o[s] = [None if (a is None or b is None or math.isinf(a) or math.isinf(b) or a == 0.0) else b / a
                                for a, b in zip(A[s]["E2"], A[s]["EX"])]
                    else:
                        o[s] = A[s][key]
                sh[key] = shares(o)
                for kind in ("first_order", "total"):
                    theirs = ((a_an.get("shares") or {}).get(key) or {}).get(kind) or [None] * 3
                    for gi, grp in enumerate(GROUPS):
                        compare("%s %s share of %s, %s" % (t, kind, key, grp), sh[key][kind][gi], theirs[gi])
            S["shares"][t] = sh
        AB = {k: A["A"][k] + A["B"][k] for k in ("E2", "E2_status", "EX", "EX_status", "h_c")}
        pools[test] = AB
        pool_an = a_an.get("pool") or {}
        if all(x is not None for x in AB["E2_status"] + AB["EX_status"]):
            rho, n = spearman(AB["E2"], AB["EX"])
            S["spearman"][t] = rho
            compare("P3 %s rho" % t, rho, (pool_an.get("spearman") or {}).get("rho"))
            pairs = [(a, b) for a, b in zip(AB["E2"], AB["EX"]) if a is not None and b is not None]
            S["fraction_EX_above_E2"][t] = sum(1 for a, b in pairs if b > a) / len(pairs)
            compare("P4 %s fraction" % t, S["fraction_EX_above_E2"][t], (pool_an.get("fraction_EX_above_E2") or {}).get("fraction"))
            S["q05_below_nominal_EX"][t] = 1.0 - kth_smallest(AB["EX"], 0.05) / EX_NOMINAL[test]
            compare("P5 %s 1 - q05/nominal" % t, S["q05_below_nominal_EX"][t], pool_an.get("q05_below_nominal_EX"))
            ex = [(v, h) for v, h in zip(AB["EX"], AB["h_c"]) if v is not None]
            u = kth_smallest([v for v, _ in ex], 0.5)
            wq = wquantile_step([v for v, _ in ex], [h for _, h in ex], 0.5)
            S["median_weighted_vs_unweighted_EX"][t] = (wq - u) / u
            compare("P11 %s weighted vs unweighted median" % t, S["median_weighted_vs_unweighted_EX"][t],
                    pool_an.get("median_weighted_vs_unweighted_EX"))
        # Part B item 1 (P6): the population, the pool's 5 % quantile, the random way afresh, the optimal way read
        b1 = (an["B1"] or {}).get(test)
        if b1 and all(x is not None for x in AB["E2_status"] + AB["EX_status"]):
            pos = [j for j in range(2 * N) if AB["E2_status"][j] in VALUE and AB["EX_status"][j] in VALUE]
            compare("P6 %s population positions" % t, pos == b1.get("positions"), True)
            Y = np.array([AB["EX"][j] for j in pos])
            M = Y.size
            q05 = kth_smallest(list(Y), 0.05)
            compare("P6 %s pool 5 %% quantile" % t, q05, (b1.get("pool_q_J") or [None, None])[1])
            reps = (b1.get("reps") or {})
            mine = []
            for k in range(B1_REPS):
                rng = np.random.default_rng([SEED, 5, B1_N, k, B1_WAY_RANDOM])
                idx = rng.choice(M, B1_N, replace=False)
                Ys = Y[idx]
                mine.append(kde_quantile(Ys, np.ones(B1_N), bandwidth(Ys), 0.05))
            rec_r = [r["q"][1] for r in reps.get("random|%d" % B1_N, [])]
            rec_o = [r["q"][1] for r in reps.get("optimal|%d" % B1_N, [])]
            diffs = [abs(a - b) / abs(b) for a, b in zip(mine, rec_r)]
            compare("P6 %s random way's 500 estimates, largest relative difference" % t,
                    max(diffs) if len(diffs) == B1_REPS else None, 0.0, tol=EST_TOL)
            if len(rec_o) == B1_REPS:
                rm = lambda v: math.sqrt(sum((x - q05) ** 2 for x in v) / len(v))
                S["gain_optimal_150_q05"][t] = rm(mine) / rm(rec_o)
                compare("P6 %s gain" % t, S["gain_optimal_150_q05"][t], b1.get("gain_q_optimal_150_0.05"), tol=EST_TOL)
    # Part B item 2 (P7)
    alg, b2 = an["alg2"], an["B2"]
    S["B2_inside"] = None
    if alg and alg.get("status") == "completed" and all(x is not None for x in pools[PT]["EX_status"]):
        thr = {int(r["j"]): r for r in read_jsonl(os.path.join(runs, "partb", "alg2_thr.jsonl"))}
        bad = [j for j, yv in zip(alg["sample_j"], alg["y"]) if j not in thr or value(thr[j]["status"], thr[j].get("E_J")) != yv]
        compare("P7 chosen EX equal to their records", not bad, True)
        out["alg2_replay_differences"] = [{"j": j, "differences": replay(r)} for j, r in thr.items() if replay(r)]
        tail = LowerTail(alg["y"], alg["w"], B2_R)
        ps = sorted(v for v in pools[PT]["EX"] if v is not None)
        inside = []
        for jp, p in enumerate(P_LEVELS):
            q = tail.quantile(p)
            l, u = binom_interval(len(ps), p)
            inside.append(ps[l - 1] <= q <= ps[u - 1])
            sc = ((b2 or {}).get("scored") or [{}] * 3)[jp]
            compare("P7 %s quantile" % p, q, sc.get("estimate_J"), tol=EST_TOL)
            compare("P7 %s interval" % p, [ps[l - 1], ps[u - 1]] == sc.get("interval_J"), True)
            compare("P7 %s inside" % p, inside[-1], sc.get("inside"))
        S["B2_inside"] = inside
    # Part C (P8, P12)
    c_an = an["C"] or {}
    crec = {}
    for r in read_jsonl(os.path.join(runs, "partc", "thr_w*.jsonl")):
        p = replay(r)
        if p:
            out.setdefault("part_c_replay_differences", []).append({"pool": r["pool"], "differences": p})
        crec.setdefault(int(r["pool"]), r)
    random = [int(x) for x in np.random.default_rng([SEED, 3]).choice(2 * N, N_C_RANDOM, replace=False)]
    AB = pools[PT]
    S.update({"C_random_median_abs_d": None, "C_random_fraction_abs_d_le_0.10": None, "C_lowest_median_abs_d": None,
              "sd_ratio_EX_over_E2": None})
    keyof = lambda j: ("A", j) if j < N else ("B", j - N)
    wrong = [j for j, r in crec.items() if r["draw_key"] != by.get(("section", PT) + keyof(j), {}).get("draw_key")]
    out["part_c_draws_not_the_pool's"] = wrong
    if crec and all(j in crec for j in random):
        d = [d_value(crec[j]["status"], crec[j].get("E_J"), AB["EX_status"][j], AB["EX"][j]) for j in random]
        a = [abs(x) for x in d if x is not None]
        S["C_random_median_abs_d"] = float(np.median(a))
        S["C_random_fraction_abs_d_le_0.10"] = sum(1 for x in a if x <= 0.10) / len(a)
        compare("P8 random median |d|", S["C_random_median_abs_d"], (c_an.get("random") or {}).get("median_abs_d"))
        compare("P8 random fraction |d| <= 0.10", S["C_random_fraction_abs_d_le_0.10"],
                (c_an.get("random") or {}).get("fraction_abs_d_le_0.10"))
        fit = [j for j in random if crec[j]["status"] in VALUE and AB["EX_status"][j] in VALUE and AB["E2_status"][j] in VALUE]
        y = np.array([value(crec[j]["status"], crec[j].get("E_J")) for j in fit])
        sds = {}
        for key in ("EX", "E2"):
            x = np.array([AB[key][j] for j in fit])
            f = (c_an.get("random") or {}).get("fit_on_" + key) or {}
            if not f:
                continue
            kn, vals = np.array(f["knots"], dtype=float), np.array(f["values"], dtype=float)
            psi = np.array(f.get("psi") or [], dtype=float)
            basis = np.column_stack([np.ones(x.size), x - x.min()] + [np.maximum(x - p, 0.0) for p in psi])
            coef = np.linalg.lstsq(basis, y, rcond=None)[0]
            kb = np.column_stack([np.ones(kn.size), kn - x.min()] + [np.maximum(kn - p, 0.0) for p in psi])
            out.setdefault("part_c_fits", {})[key] = {
                "largest difference of the recorded values from least squares at their breakpoints, J":
                    float(np.max(np.abs(kb @ coef - vals)))}
            sds[key] = float(np.std(y - np.interp(x, kn, vals), ddof=1))
            compare("P12 residual sd on %s" % key, sds[key], (c_an.get("random") or {}).get("residual_sd_on_" + key))
        if len(sds) == 2:
            S["sd_ratio_EX_over_E2"] = sds["EX"] / sds["E2"]
            compare("P12 ratio", S["sd_ratio_EX_over_E2"], (c_an.get("random") or {}).get("sd_ratio_EX_over_E2"))
    eligible = sorted((AB["EX"][j], j) for j in range(2 * N) if AB["EX_status"][j] in VALUE)
    lowest = [j for _, j in eligible[:N_C_LOWEST]]
    if all(x is not None for x in AB["EX_status"]) and lowest and all(j in crec for j in lowest):
        d = [d_value(crec[j]["status"], crec[j].get("E_J"), AB["EX_status"][j], AB["EX"][j]) for j in lowest]
        a = [abs(x) for x in d if x is not None]
        S["C_lowest_median_abs_d"] = float(np.median(a))
        compare("P8 lowest median |d|", S["C_lowest_median_abs_d"], (c_an.get("lowest") or {}).get("median_abs_d"))
        compare("P8 lowest set", sorted(lowest) == sorted(((c_an.get("sets") or {}).get("lowest") or [])), True)
    if crec:
        compare("P8 random set", sorted(random) == sorted(((c_an.get("sets") or {}).get("random") or [])), True)
        labels = [j for j, r in crec.items() if r.get("chosen_by") == "C150" and j not in random]
        out["part_c_labelled_random_but_not"] = labels
    v = verdicts(S)
    out["statistics"] = S
    out["verdicts"] = v
    sc = {r["id"]: r["verdict"] for r in ((an["score"] or {}).get("verdicts") or [])}
    for pid in sorted(v, key=lambda k: int(k[1:])):
        rows.append({"number": "%s verdict" % pid, "recheck": v[pid], "analysis": sc.get(pid),
                     "agree": v[pid] == sc.get(pid)})
    out["all_agree"] = (all(r["agree"] for r in rows) and not conflicts and not problems and not out["design_differences"]
                        and not out.get("part_c_replay_differences") and not out.get("alg2_replay_differences")
                        and not wrong and not out.get("part_c_labelled_random_but_not"))
    out["disagreements"] = [r for r in rows if not r["agree"]]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", default=RES)
    a = ap.parse_args()
    out = recheck(a.res)
    json.dump(out, open(os.path.join(a.res, "stage17_recheck.json"), "w"), indent=1, default=float)
    print("%d numbers and verdicts set against the analysis's; %d disagree; all agree: %s"
          % (len(out["rows"]), len(out["disagreements"]), out["all_agree"]))
    for r in out["disagreements"]:
        print("  ", r["number"], r["recheck"], r["analysis"])
    sys.exit(0 if out["all_agree"] else 1)


if __name__ == "__main__":
    main()
