"""Stage 17, Part A's statistics (Brief 35; `predictions_stage17.md`, "How each statistic is computed"): the
probability of runaway against delivered heat with its bounds and band, Spearman's rank correlation and the fraction
of draws with EX above E2, and the weighted quantile of the contact's registered sensitivity. A threshold enters as
its search ended: a bracket at its midpoint, a zero at 0 J, an above as a draw that never runs away, and a failed
search left out and counted.
"""
import numpy as np
from scipy import stats

ENTER = ("bracket", "zero", "above")


def _clean(v, st):
    """Values as they enter: zero 0 J, above +inf, failed NaN (left out)."""
    v = np.asarray(v, dtype=float).copy()
    st = np.asarray(st)
    v[st == "zero"] = 0.0
    v[st == "above"] = np.inf
    v[st == "failed"] = np.nan
    return v, st


def distribution(v, st, E):
    """The fraction of the draws that enter whose threshold is at most E, and the two bounds over every draw with each
    failed search counted as never running away (lower) and as running away at 0 J (upper)."""
    v, st = _clean(v, st)
    E = np.asarray(E, dtype=float)
    enter = np.isin(st, ENTER)
    n_all, n_in, n_fail = st.size, int(enter.sum()), int((st == "failed").sum())
    below = (v[enter][None, :] <= E[:, None]).sum(axis=1)
    F = below / n_in if n_in else np.full(E.size, np.nan)
    return F, below / n_all, (below + n_fail) / n_all


def band(v, st, E, n_boot=2000, seed=None):
    """The 2.5 and 97.5 percentiles of the distribution function over n_boot resamples of the draws with
    replacement."""
    v = np.asarray(v, dtype=float)
    st = np.asarray(st)
    rng = np.random.default_rng(seed)
    Fs = np.empty((n_boot, np.asarray(E).size))
    for b in range(n_boot):
        i = rng.integers(0, v.size, v.size)
        Fs[b] = distribution(v[i], st[i], E)[0]
    return np.nanpercentile(Fs, 2.5, axis=0), np.nanpercentile(Fs, 97.5, axis=0)


def _pair(a, sa, b, sb):
    a, sa = _clean(a, sa)
    b, sb = _clean(b, sb)
    keep = ~np.isnan(a) & ~np.isnan(b)
    return a[keep], b[keep]


def spearman(a, sa, b, sb):
    """Spearman's rank correlation of two thresholds over the draws, an above ranked above every finite value (aboves
    tied), a draw with either search failed left out. Returns (rho, the number of draws used)."""
    x, y = _pair(a, sa, b, sb)
    return float(stats.spearmanr(x, y)[0]), int(x.size)


def fraction_above(a, sa, b, sb):
    """The fraction of the draws in which threshold a is strictly above threshold b, an above larger than any finite
    value (two aboves equal), a draw with either search failed left out. Returns (fraction, draws used)."""
    x, y = _pair(a, sa, b, sb)
    return float(np.mean(x > y)), int(x.size)


def weighted_quantile(v, w, p):
    """The smallest value whose weighted share of the draws reaches p: with equal weights the k-th smallest of M,
    k = ceil(p M)."""
    v = np.asarray(v, dtype=float)
    w = np.asarray(w, dtype=float)
    o = np.argsort(v, kind="mergesort")
    S = np.cumsum(w[o]) / w.sum()
    return float(v[o][int(np.searchsorted(S, p - 1e-12, side="left"))])
