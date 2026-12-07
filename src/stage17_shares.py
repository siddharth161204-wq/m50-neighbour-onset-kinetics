"""Stage 17, Part A0.3: the shares of the variance that each group of uncertain inputs owns, with intervals, and the
check of the estimator on functions whose shares are known (src/test_stage17.py).

The design is Brief 35's, which is the standard one for these two estimators: two independent samples of n draws, A
and B, and one further sample for each group of inputs, A with that group's columns taken from B. For a group i, with
f the output,

  first-order share   S_i  = mean over the draws of (f(B) - f0) (f(A_B^(i)) - f(A)) / V   (Saltelli et al. 2010)
  total share         S_Ti = mean over the draws of (f(A) - f(A_B^(i)))^2 / (2 V)         (Jansen 1999)

where V is the variance of the output over the 2n draws of A and B together (divisor 2n - 1) and f0 is the mean of
every output the estimate uses, the five samples together. Saltelli et al.'s estimator is applied to the outputs less
that mean (D199 (1)). Its expectation does not change when a constant is added to the output, since the mean of
f(A_B^(i)) - f(A) is zero, but its variance grows with the square of the output's mean: a constant c adds
c (f(A_B^(i)) - f(A)) to every term. A threshold's mean lies about seven of its standard deviations from zero, so
without the centring the estimate would carry tens of times the variance it need. The total share's estimator
differences the output and needs no centring. The first-order share is
the part of the variance that the group explains on its own, and the total share adds every interaction it takes part
in, so the total is at least the first-order share, their sum over the groups is at most 1 for the first-order shares
and at least 1 for the total ones, and a group with a first-order share of 0 and a total share above 0 acts only
through its interactions. Neither estimator is bounded to [0, 1] in a finite sample, and an estimate outside it is
reported as it comes out rather than clipped.

The intervals come from resampling the draws: a bootstrap resample takes the same row indices from all five samples,
so that the pairing the estimators rest on is kept, and the interval is the 2.5 and 97.5 percentiles of the resampled
estimates. Draws are never dropped silently: a row that has a non-finite input or output in any of the five samples is
left out of all five, and the number used and the number left out are part of the record (Brief 35's rule on draws
that do not bracket, with D24 as the precedent).
"""
import numpy as np

PERCENTILES = (2.5, 97.5)


def replace_group(A, B, cols):
    """A with the columns of one group taken from B (the sample the two estimators need for that group)."""
    M = np.array(A, dtype=float, copy=True)
    M[:, list(cols)] = np.asarray(B, dtype=float)[:, list(cols)]
    return M


def _finite_rows(arrays):
    keep = np.ones(arrays[0].shape[0], dtype=bool)
    for a in arrays:
        a = np.asarray(a, dtype=float)
        keep &= np.isfinite(a).all(axis=1) if a.ndim > 1 else np.isfinite(a)
    return keep


def _estimates(yA, yB, yAB):
    V = float(np.var(np.concatenate([yA, yB]), ddof=1))
    c = float(np.mean(np.concatenate([yA, yB] + list(yAB))))
    first = [float(np.mean((yB - c) * (y - yA)) / V) for y in yAB]
    total = [float(np.mean((yA - y) ** 2) / (2.0 * V)) for y in yAB]
    return first, total, V


def shares_from_outputs(yA, yB, yAB, n_boot=0, seed=None):
    """The shares from outputs already computed: yA and yB the outputs of the two samples, yAB the output of the sample
    for each group, in the groups' order. Returns the estimates, their intervals where n_boot > 0, the variance and
    the record of the draws used."""
    yA = np.asarray(yA, dtype=float); yB = np.asarray(yB, dtype=float)
    yAB = [np.asarray(y, dtype=float) for y in yAB]
    n0 = yA.size
    keep = _finite_rows([yA, yB] + yAB)
    a, b = yA[keep], yB[keep]
    ab = [y[keep] for y in yAB]
    first, total, V = _estimates(a, b, ab)
    out = {"first_order": first, "total": total, "variance": V, "draws_used": int(keep.sum()),
           "draws_left_out": int(n0 - keep.sum()), "n_boot": int(n_boot),
           "estimators": {"first_order": "Saltelli et al. (2010) on the centred outputs, mean (f(B) - f0) (f(A_B) - f(A)) "
                                         "/ V, f0 the mean of every output used",
                          "total": "Jansen (1999), mean (f(A) - f(A_B))^2 / (2 V)",
                          "variance": "over the 2n outputs of A and B, divisor 2n - 1"},
           "percentiles": list(PERCENTILES)}
    if n_boot:
        rng = np.random.default_rng(seed)
        m = a.size
        fb, tb = [], []
        for _ in range(int(n_boot)):
            idx = rng.integers(0, m, m)
            f1, t1, _ = _estimates(a[idx], b[idx], [y[idx] for y in ab])
            fb.append(f1); tb.append(t1)
        fb, tb = np.array(fb), np.array(tb)
        out["first_order_interval"] = [[float(x) for x in np.percentile(fb[:, i], PERCENTILES)]
                                       for i in range(len(ab))]
        out["total_interval"] = [[float(x) for x in np.percentile(tb[:, i], PERCENTILES)] for i in range(len(ab))]
    return out


def shares(f, A, B, groups, n_boot=0, seed=None):
    """The shares of each group for a function f of the rows of A and B: it builds the group samples itself. Used by
    the checks on functions whose shares are known; Stage 17's own outputs come from runs, through
    shares_from_outputs."""
    A = np.asarray(A, dtype=float); B = np.asarray(B, dtype=float)
    yA, yB = np.asarray(f(A), dtype=float), np.asarray(f(B), dtype=float)
    yAB = [np.asarray(f(replace_group(A, B, g)), dtype=float) for g in groups]
    keep = _finite_rows([A, B, yA, yB] + yAB)
    out = shares_from_outputs(yA[keep], yB[keep], [y[keep] for y in yAB], n_boot=n_boot, seed=seed)
    out["draws_left_out"] += int(A.shape[0] - keep.sum())
    out["groups"] = [list(map(int, g)) for g in groups]
    return out
