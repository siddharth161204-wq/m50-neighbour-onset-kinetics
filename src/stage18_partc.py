"""Stage 18, Part C (Brief 37): whose uncertainty the probability of propagation is, for a pair of cells like one of
Stage 17's two tests. No run is made: the thresholds EX are Stage 17's records at its five samples (A, B, and A with
the kinetics K, the roll R and the contact C in turn taken from B), and the delivered heat D is log-normal with the
median exp(mu) and the spread sigma that Part B gives, drawn apart from the model's inputs.

D is integrated out by its formula and not sampled, so that the only sampling error is the 250 rows of Stage 17's
design:

  item 1  P = P(D >= EX), the mean over the pool of A and B of g = P(D >= EX at a draw of the model's inputs).
  item 2  the margin ln D - ln EX has the variance sigma^2 + V, V the variance of ln EX over the pool. D owns
          sigma^2 of it, first-order and total alike, because the margin is a sum and D is drawn apart; a group of the
          model's inputs owns Stage 17's estimate of its share of ln EX (`stage17_shares`, unchanged), taken over the
          margin's variance in place of V.
  item 3  the outcome is 1 where D >= EX; its variance is P (1 - P).
            a group's first-order share: Stage 17's estimator (Saltelli et al. 2010, centred) on g, over P (1 - P),
              since the mean of the outcome given the group is the mean of g given the group;
            a group's total share: half the mean over the rows of |g(A) - g(A with the group from B)|, over
              P (1 - P): with D held, the outcome changes when the group alone is drawn again exactly where D lies
              between the two thresholds (Jansen 1999 on the outcome, D integrated out);
            D's first-order share: the variance over D of the pool's distribution function of EX at D, which is the
              mean over all pairs of pool draws of min(g_i, g_j), less P^2, over P (1 - P);
            D's total share: the mean of g (1 - g) over the pool, over P (1 - P).
  item 4  D known to within h: a reading m with D uniform about it (|D - m| <= h in joules, or |ln D - ln m| <= ln f
          for a factor f); what D could have been is its distribution cut to that reach; q(m) is the chance of
          propagation given the reading, and the share left is the mean over the readings of q (1 - q), over
          P (1 - P). With h at nothing it is 1 less D's first-order share, and with h without limit it is 1.

A threshold of 0 J (the cross-section runs away with no delivery) has g = 1 and one above every energy g = 0, and
both enter items 1, 3 and 4; neither has a logarithm, so the row is left out of item 2, in all five samples, and
counted. A failed search is left out everywhere, in all five samples, and counted. No draw is dropped silently.
"""
import os
import sys

import numpy as np
from scipy.special import ndtr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_shares as SH                # noqa: E402

GROUPS = ("K", "R", "C")
REACHES = (("within_1_kJ", 1000.0, False), ("within_2_kJ", 2000.0, False), ("within_a_factor_of_1.5", 1.5, True))
N_GRID = 20001                             # item 4: the readings laid evenly from the least threshold to the most
N_T = 2001                                 # item 4: the readings laid along D's distribution, three times over
SPAN = 8.0                                 # item 4: D's distribution is followed this many spreads either side


def exceed(e, mu, sigma):
    """g = P(D >= e) for each threshold e (J): 1 at 0 J, 0 above every energy, not a number where the search failed;
    with no spread D is its median."""
    e = np.asarray(e, dtype=float)
    g = np.full(e.shape, np.nan)
    ok = ~np.isnan(e)
    zero, top = ok & (e <= 0.0), ok & np.isinf(e)
    g[zero], g[top] = 1.0, 0.0
    mid = ok & ~zero & ~top
    if sigma > 0:
        g[mid] = ndtr((mu - np.log(e[mid])) / sigma)
    else:
        g[mid] = (np.exp(mu) >= e[mid]).astype(float)
    return g


def margin_shares(eA, eB, eAB, sigma):
    """Item 2 for the thresholds (J) of A, B and the group samples: the margin's variance, D's share and each
    group's first-order and total shares."""
    with np.errstate(divide="ignore", invalid="ignore"):
        y = [np.log(np.asarray(e, dtype=float)) for e in [eA, eB] + list(eAB)]
    s = SH.shares_from_outputs(y[0], y[1], y[2:])
    V = s["variance"]
    VM = float(sigma) ** 2 + V
    return {"variance_of_ln_EX": V, "variance_of_the_margin": VM, "D": float(sigma) ** 2 / VM,
            "first_order": [f * V / VM for f in s["first_order"]], "total": [t * V / VM for t in s["total"]],
            "draws_used": s["draws_used"], "draws_left_out": s["draws_left_out"]}


def _mean_min(g):
    """The mean of min(g_i, g_j) over all pairs i, j of the values g, a value with itself included."""
    g = np.sort(np.asarray(g, dtype=float))
    m = g.size
    return float((2.0 * np.sum(g * (m - 1 - np.arange(m))) + np.sum(g)) / m ** 2)


def outcome_shares(eA, eB, eAB, mu, sigma):
    """Items 1 and 3: P, the outcome's variance, D's first-order and total shares and each group's."""
    g = [exceed(e, mu, sigma) for e in [eA, eB] + list(eAB)]
    keep = SH._finite_rows(g)
    gA, gB = g[0][keep], g[1][keep]
    gAB = [x[keep] for x in g[2:]]
    pool = np.concatenate([gA, gB])
    P = float(np.mean(pool))
    VY = P * (1.0 - P)
    c = float(np.mean(np.concatenate([gA, gB] + gAB)))
    out = {"P": P, "variance_of_the_outcome": VY, "draws_used": int(keep.sum()),
           "draws_left_out": int(keep.size - keep.sum())}
    if VY <= 0.0:
        out.update(first_order=[float("nan")] * len(gAB), total=[float("nan")] * len(gAB),
                   D_first_order=float("nan"), D_total=float("nan"))
        return out
    out["first_order"] = [float(np.mean((gB - c) * (x - gA)) / VY) for x in gAB]
    out["total"] = [float(np.mean(np.abs(gA - x)) / (2.0 * VY)) for x in gAB]
    out["D_first_order"] = (_mean_min(pool) - P * P) / VY
    out["D_total"] = float(np.mean(pool * (1.0 - pool)) / VY)
    return out


def left_when_known(e, mu, sigma, half, factor=False, n=N_GRID):
    """Item 4: the share of the outcome's variance left when D is known to within `half` joules, or within the
    factor `half` where factor is true, for the pool's thresholds e (J; a failed search is not among them).

    The reading m lies in joules, or in ln D for a factor, and the reach r is `half` or its logarithm. A reading
    sees the D within its reach: a(m) is the chance of such a D and b(m) the chance of such a D at or above a
    threshold, summed over the pool by the delivered heat's distribution function at each threshold, so that both
    are formulas and only the readings are summed, by the trapezoid rule over a grid that follows the thresholds
    and D's distribution, each with the reach either side."""
    e = np.asarray(e, dtype=float)
    e = e[~np.isnan(e)]
    g = exceed(e, mu, sigma)
    P = float(np.mean(g))
    VY = P * (1.0 - P)
    if VY <= 0.0:
        return float("nan")
    if sigma <= 0:
        return 1.0 - (_mean_min(g) - P * P) / VY
    c = np.sort(1.0 - g)                              # D's distribution function at each threshold
    C = np.concatenate([[0.0], np.cumsum(c)])
    reach = float(np.log(half)) if factor else float(half)
    t = np.linspace(-SPAN, SPAN, N_T)
    x_d = mu + sigma * t if factor else np.exp(mu + sigma * t)
    parts = [x_d - reach, x_d, x_d + reach]
    pos = e[(e > 0.0) & np.isfinite(e)]
    if pos.size:
        x_e = np.log(pos) if factor else pos
        parts.append(np.linspace(x_e.min() - reach, x_e.max() + reach, n))
    m = np.unique(np.concatenate(parts))              # the readings

    def cdf(x):
        if factor:
            return ndtr((x - mu) / sigma)
        out = np.zeros(x.shape)
        up = x > 0.0
        out[up] = ndtr((np.log(x[up]) - mu) / sigma)
        return out

    A_lo, A_hi = cdf(m - reach), cdf(m + reach)
    a = A_hi - A_lo
    k_lo = np.searchsorted(c, A_lo, side="right")     # the thresholds below the reading's reach
    k_hi = np.searchsorted(c, A_hi, side="right")     # those below its upper end
    b = (k_lo * a + (k_hi - k_lo) * A_hi - (C[k_hi] - C[k_lo])) / c.size
    q = np.zeros(m.shape)
    seen = a > 0.0
    q[seen] = b[seen] / a[seen]
    f = a * q * (1.0 - q)
    dm = np.diff(m)
    num = float(np.sum(0.5 * (f[1:] + f[:-1]) * dm))
    den = float(np.sum(0.5 * (a[1:] + a[:-1]) * dm))
    return num / den / VY


def pair(S, mu, sigma, reaches=REACHES):
    """Items 1 to 4 for one test at one (mu, sigma): S maps each of Stage 17's samples (A, B, AK, AR, AC) to its
    thresholds in joules, in the design's order, 0 for a search that ended at zero, inf for one that ended above
    every energy and not a number for one that failed."""
    eA, eB = np.asarray(S["A"], dtype=float), np.asarray(S["B"], dtype=float)
    eAB = [np.asarray(S["A" + k], dtype=float) for k in GROUPS]
    o = outcome_shares(eA, eB, eAB, mu, sigma)
    keep = ~np.isnan(np.column_stack([eA, eB] + eAB)).any(axis=1)
    pool = np.concatenate([eA[keep], eB[keep]])
    return {"mu": float(mu), "sigma": float(sigma), "P": o["P"], "outcome": o,
            "margin": margin_shares(eA, eB, eAB, sigma),
            "left": {name: left_when_known(pool, mu, sigma, half, factor) for name, half, factor in reaches}}
