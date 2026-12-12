"""Stage 18, the estimator of the delivered heat's distribution over tests (Brief 37, Part A0 item 2; DECISIONS.md
D212; note/stage18_method.md).

At one joint draw of the model's inputs every test says one thing of the heat D that reached its neighbour
(`observation`): a test that propagated, that D lies in its need's bracket; a test that did not, that D lies below its
threshold. D differs from test to test and is taken as log-normal over tests, ln D normal with mean mu and standard
deviation sigma, so that the likelihood of the sixteen results at that draw is the product over the tests of the
probability the log-normal gives to what each says (`loglik`).

Two estimates, neither with a prior:
  the log-normal's    the maximum of that likelihood over mu and sigma (`mle`), with intervals from its profile
                      (`interval_mu`, `interval_sigma`): the values at which the likelihood maximised over the other
                      parameter lies within half the 95 % point of chi-square with one degree of freedom of the
                      maximum. Where the profile does not fall that far before an end of the range on one side, the
                      interval is one-sided, with its other end at the one-sided 95 % level, and says so.
  the nonparametric   the maximum of the likelihood over every distribution of D, for interval-censored data
                      (`npmle`; Turnbull 1976): mass on the innermost cells the brackets and bounds leave, found by
                      the self-consistency iteration. Its median is the cell in which the mass passes one half
                      (`np_quantile`), and the median's interval is the likelihood ratio's (`np_median_interval`): the
                      energies m at which the largest likelihood among distributions with half their mass at or below
                      m lies within the same level of the maximum.

The ranges are the search's, not priors: the median between 1 J and 1e6 J (A2's range of energies), sigma up to 5.
Where one energy fits every test the likelihood reaches its supremum with no spread, and the fit is sigma = 0.
"""
import math

import numpy as np
from scipy.optimize import brentq, minimize_scalar
from scipy.special import log_ndtr, ndtr

CHI2_95 = 3.841458820694124        # the 95 % point of chi-square with one degree of freedom (two-sided interval)
CHI2_90 = 2.705543454095404        # its 90 % point (the one-sided 95 % limit)
MU_LO, MU_HI = math.log(1.0), math.log(1.0e6)      # the median's range: A2's range of energies, 1 J to 1e6 J
SIGMA_MAX = 5.0                    # the spread's upper end of range
SIGMA_MIN = 1.0e-5                 # the lowest spread the profile is evaluated at; a maximum there is sigma = 0
N_GRID = 61                        # points of the grid of ln sigma on which a maximum over sigma is first sought
INF = math.inf


# ------------------------------------------------------------------------------------------------ the likelihood
def _logs(lo, hi):
    lo = np.asarray(lo, float)
    hi = np.asarray(hi, float)
    if lo.shape != hi.shape or np.any(~(lo < hi)) or np.any(lo < 0):
        raise ValueError("every observation needs 0 <= lo < hi")
    with np.errstate(divide="ignore"):
        return np.log(lo), np.log(hi)                 # ln 0 = -inf, ln inf = inf


def _lp(za, zb):
    """ln(Phi(zb) - Phi(za)) for za < zb, either of which may be infinite, with its digits kept in both tails: an
    interval above the mean is mirrored below it, where log_ndtr is exact, and the difference is taken as
    ln Phi(b) + ln(1 - exp(ln Phi(a) - ln Phi(b)))."""
    za, zb = np.broadcast_arrays(np.asarray(za, float), np.asarray(zb, float))
    flip = za > 0
    a = np.where(flip, -zb, za)
    b = np.where(flip, -za, zb)
    lb = log_ndtr(b)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        la = log_ndtr(a)
        d = np.where(np.isneginf(a), -INF, la - lb)
        return lb + np.log(-np.expm1(d))


def log_prob(mu, sigma, lo, hi):
    """The logarithm of the probability that D, log-normal with median exp(mu) and spread sigma, lies in (lo, hi],
    for each observation; lo = 0 is an upper bound alone and hi = inf a lower bound alone."""
    llo, lhi = _logs(lo, hi)
    return _lp((llo - mu) / sigma, (lhi - mu) / sigma)


def loglik(mu, sigma, lo, hi):
    return float(np.sum(log_prob(mu, sigma, lo, hi)))


def _informative(lo, hi):
    lo = np.asarray(lo, float)
    hi = np.asarray(hi, float)
    if lo.shape != hi.shape or np.any(~(lo < hi)) or np.any(lo < 0):
        raise ValueError("every observation needs 0 <= lo < hi")
    keep = (lo > 0) | np.isfinite(hi)                 # an observation (0, inf) says nothing and changes no fit
    return lo[keep], hi[keep]


def _ll_fun(lo, hi):
    """(mu, sigma) -> the log-likelihood, with the logarithms of the ends taken once; mu and sigma broadcast."""
    llo, lhi = _logs(lo, hi)

    def f(mu, sigma):
        mu = np.asarray(mu, float)[..., None]
        sigma = np.asarray(sigma, float)[..., None]
        return np.sum(_lp((llo - mu) / sigma, (lhi - mu) / sigma), axis=-1)
    return f


def _max_over_mu(f, sigma):
    """The largest log-likelihood over mu at one sigma, and where: the log-likelihood of censored normal data is
    concave in the mean, so a bounded search finds it."""
    r = minimize_scalar(lambda m: -float(f(m, sigma)), bounds=(MU_LO, MU_HI), method="bounded",
                        options={"xatol": 1e-11, "maxiter": 500})
    return -r.fun, float(r.x)


def _max_over_sigma(f, mu):
    """The largest log-likelihood over sigma in its range at one mu, and where: a grid of ln sigma, then a bounded
    search between the neighbours of the grid's best point."""
    s = np.linspace(math.log(SIGMA_MIN), math.log(SIGMA_MAX), 2 * N_GRID - 1)
    v = f(mu, np.exp(s))
    k = int(np.argmax(v))
    a, b = s[max(k - 1, 0)], s[min(k + 1, len(s) - 1)]
    r = minimize_scalar(lambda x: -float(f(mu, math.exp(x))), bounds=(a, b), method="bounded",
                        options={"xatol": 1e-10, "maxiter": 500})
    if -r.fun >= v[k]:
        return -r.fun, math.exp(float(r.x))
    return float(v[k]), math.exp(float(s[k]))


def profile_sigma(lo, hi, sigma):
    """The log-likelihood maximised over mu at one sigma."""
    return _max_over_mu(_ll_fun(*_informative(lo, hi)), sigma)[0]


def profile_mu(lo, hi, mu):
    """The log-likelihood maximised over sigma at one mu."""
    return _max_over_sigma(_ll_fun(*_informative(lo, hi)), mu)[0]


def mle(lo, hi):
    """The maximum of the likelihood over mu and sigma. status: 'fit'; 'zero_sigma' where the supremum is at no
    spread (one energy fits every test, or the brackets meet at one energy); 'one_sided_data' where the tests bound
    D on one side only, so that no median is fixed; 'no_information' with no test that says anything."""
    lo, hi = _informative(lo, hi)
    n = int(len(lo))
    out = {"status": None, "mu": None, "sigma": None, "median_J": None, "loglik": None, "n": n, "common_J": None}
    if n == 0:
        out["status"] = "no_information"
        return out
    L, H = float(np.max(lo)), float(np.min(hi))
    if L < H:                                           # one energy lies in every bracket and below every bound
        out["common_J"] = [L, H]
        if L > 0 and math.isfinite(H):
            mu = 0.5 * (math.log(L) + math.log(H))
            out.update(status="zero_sigma", mu=mu, sigma=0.0, median_J=math.exp(mu), loglik=0.0)
        else:
            out["status"] = "one_sided_data"
        return out
    f = _ll_fun(lo, hi)
    s = np.linspace(math.log(SIGMA_MIN), math.log(SIGMA_MAX), N_GRID)
    prof = [_max_over_mu(f, math.exp(x)) for x in s]
    v = np.array([p[0] for p in prof])
    k = int(np.argmax(v))
    if v[0] >= v[k] - 1e-9:                             # nothing is gained by any spread: the supremum is at sigma = 0
        k = 0
    if k == 0:
        mu = prof[0][1]
        out.update(status="zero_sigma", mu=mu, sigma=0.0, median_J=math.exp(mu), loglik=float(v[0]))
        return out
    a, b = s[k - 1], s[min(k + 1, len(s) - 1)]
    r = minimize_scalar(lambda x: -_max_over_mu(f, math.exp(x))[0], bounds=(a, b), method="bounded",
                        options={"xatol": 1e-9, "maxiter": 500})
    if -r.fun >= v[k]:
        sigma = math.exp(float(r.x))
        ll, mu = _max_over_mu(f, sigma)
    else:
        sigma, (ll, mu) = math.exp(float(s[k])), prof[k]
    out.update(status="fit", mu=mu, sigma=sigma, median_J=math.exp(mu), loglik=float(ll),
               sigma_at_upper_end=bool(k == len(s) - 1))
    return out


# ------------------------------------------------------------------------------------------------ the profile's ends
def _end(g, x0, step, bound, cut):
    """From x0, where g(x0) > -cut, away in steps that double, to the first point at which g has fallen below -cut,
    and then the crossing between that point and the one before it; (None, True) where g has not fallen that far at
    the bound. g(x) is the profile's log-likelihood less its maximum, so the end found is that of the connected part
    of the interval that holds the estimate."""
    a = x0
    d = step
    while True:
        b = a + d
        last = (b - bound) * (1 if step > 0 else -1) >= 0
        if last:
            b = bound
        if g(b) < -cut:
            return brentq(lambda x: g(x) + cut, a, b, xtol=1e-10), False
        if last:
            return None, True
        a = b
        d *= 2.0


def _interval(g, x0, lo_bound, hi_bound, step):
    """The 95 % interval of one parameter from g, its profile less the maximum: two-sided at half CHI2_95; where one
    side stays within that of the maximum up to its bound, one-sided, the other end at half CHI2_90."""
    lo, lo_open = _end(g, x0, -step, lo_bound, 0.5 * CHI2_95)
    hi, hi_open = _end(g, x0, step, hi_bound, 0.5 * CHI2_95)
    side = None
    if lo_open and not hi_open:
        hi, _ = _end(g, x0, step, hi_bound, 0.5 * CHI2_90)
        lo, side = lo_bound, "from_lower_end"
    elif hi_open and not lo_open:
        lo, _ = _end(g, x0, -step, lo_bound, 0.5 * CHI2_90)
        hi, side = hi_bound, "to_upper_end"
    elif lo_open and hi_open:
        lo, hi, side = lo_bound, hi_bound, "both_ends_open"
    return lo, hi, side


def interval_mu(lo, hi, fit=None):
    """The 95 % profile interval of mu, as {"lo", "hi", "one_sided"}; exp of its ends is the median's interval."""
    fit = fit or mle(lo, hi)
    if fit["status"] not in ("fit", "zero_sigma"):
        return {"lo": None, "hi": None, "one_sided": None}
    f = _ll_fun(*_informative(lo, hi))
    top = fit["loglik"]
    g = lambda m: _max_over_sigma(f, m)[0] - top
    step = max(0.05 * fit["sigma"], 1e-4)
    a, b, side = _interval(g, fit["mu"], MU_LO, MU_HI, step)
    return {"lo": a, "hi": b, "one_sided": side}


def interval_sigma(lo, hi, fit=None):
    """The 95 % profile interval of sigma, as {"lo", "hi", "one_sided"}. With the fit at no spread the interval is
    one-sided from zero, its upper end at the one-sided level; with the profile still within the level at the upper
    end of the range, one-sided to that end."""
    fit = fit or mle(lo, hi)
    if fit["status"] not in ("fit", "zero_sigma"):
        return {"lo": None, "hi": None, "one_sided": None}
    f = _ll_fun(*_informative(lo, hi))
    top = fit["loglik"]
    g = lambda x: _max_over_mu(f, math.exp(x))[0] - top
    if fit["status"] == "zero_sigma":
        x, is_open = _end(g, math.log(SIGMA_MIN), 0.05, math.log(SIGMA_MAX), 0.5 * CHI2_90)
        return {"lo": 0.0, "hi": SIGMA_MAX if is_open else math.exp(x), "one_sided": "from_zero"}
    a, b, side = _interval(g, math.log(fit["sigma"]), math.log(SIGMA_MIN), math.log(SIGMA_MAX), 0.02)
    if side == "from_lower_end":
        return {"lo": 0.0, "hi": math.exp(b), "one_sided": "from_zero"}
    return {"lo": math.exp(a), "hi": math.exp(b), "one_sided": side}


# ------------------------------------------------------------------------------------------------ across draws
def confidence_mu(lo, hi, x, fit=None):
    """The confidence curve of mu at one draw, read at x: Phi of the signed root of twice the fall of the profile
    from its maximum. It reads one half at the estimate and 0.025 and 0.975 at the ends of the 95 % interval."""
    fit = fit or mle(lo, hi)
    f = _ll_fun(*_informative(lo, hi))
    r = math.sqrt(2.0 * max(fit["loglik"] - _max_over_sigma(f, x)[0], 0.0))
    return float(ndtr(r if x >= fit["mu"] else -r))


def confidence_sigma(lo, hi, x, fit=None):
    """The confidence curve of sigma at one draw, read at x. Where the fit has no spread the estimate lies at the
    end of the range and the curve holds one half at zero, so that it reads 0.95 at the one-sided limit."""
    fit = fit or mle(lo, hi)
    if x <= 0:
        return 0.5 if fit["status"] == "zero_sigma" else 0.0
    f = _ll_fun(*_informative(lo, hi))
    r = math.sqrt(2.0 * max(fit["loglik"] - _max_over_mu(f, max(x, SIGMA_MIN))[0], 0.0))
    return float(ndtr(r if x >= fit["sigma"] else -r))


def mixture_quantile(curves, q, lo, hi, tol=1e-9):
    """The q quantile of the equal-weight mixture of the draws' confidence curves, between lo and hi: the lowest x at
    which the mean of the curves reaches q. This is the rule that combines the sixteen tests' uncertainty, which
    each curve holds, with the inputs', which the draws hold."""
    mean = lambda x: sum(c(x) for c in curves) / len(curves)
    if mean(lo) >= q:
        return lo
    if mean(hi) < q:
        return hi
    a, b = lo, hi
    while b - a > tol * max(1.0, abs(a), abs(b)):
        m = 0.5 * (a + b)
        a, b = (a, m) if mean(m) >= q else (m, b)
    return 0.5 * (a + b)


# ------------------------------------------------------------------------------------------------ leave-one-out
def p_exceed(mu, sigma, E):
    """P(D >= E) for D log-normal with median exp(mu) and spread sigma; with no spread D is its median."""
    if E <= 0:
        return 1.0
    if not math.isfinite(E):
        return 0.0
    if sigma <= 0:
        return 1.0 if math.exp(mu) >= E else 0.0
    return float(ndtr((mu - math.log(E)) / sigma))


def loo_probability(lo, hi, i, EX_i, impossible=None):
    """Leave-one-out for test i at one draw: the fit on the other tests' observations (lo, hi in the tests' order),
    and the probability that the left-out test propagates, P(D >= EX_i) with EX_i its threshold. Where the draw
    contradicts one of the other tests there is no fit and no probability; the left-out test's own observation,
    contradicted or not, plays no part."""
    keep = [k for k in range(len(lo)) if k != i]
    if impossible is not None and any(impossible[k] for k in keep):
        return {"status": "impossible", "p": None, "mu": None, "sigma": None}
    fit = mle([lo[k] for k in keep], [hi[k] for k in keep])
    if fit["status"] not in ("fit", "zero_sigma"):
        return {"status": fit["status"], "p": None, "mu": None, "sigma": None}
    return {"status": fit["status"], "p": p_exceed(fit["mu"], fit["sigma"], EX_i), "mu": fit["mu"],
            "sigma": fit["sigma"]}


def comparator(outcomes):
    """One probability for the test left out, from the other tests alone: (k + 0.5) / (n + 1) with k of the n others
    propagated (Stage 10's comparator)."""
    y = [bool(v) for v in outcomes]
    return [(sum(y) - v + 0.5) / len(y) for v in y]


def scores(p, outcomes):
    """The mean log score and the Brier score of probabilities of propagation against the outcomes. A probability of
    exactly 0 or 1 that is wrong scores minus infinity, and is not clipped."""
    logs, sq = [], []
    for q, v in zip(p, outcomes):
        w = q if v else 1.0 - q
        logs.append(math.log(w) if w > 0 else -math.inf)
        sq.append((q - (1.0 if v else 0.0)) ** 2)
    return {"log": sum(logs) / len(logs), "brier": sum(sq) / len(sq), "n": len(logs)}


# ------------------------------------------------------------------------------------------------ what a search says
def observation(rec):
    """What one test's search at a draw says of D, as {"kind", "lo", "hi"}: D in (lo, hi].
      upper       the test did not propagate: D below its threshold, the bracket's midpoint
      interval    it propagated: D in its need's bracket
      lower       it propagated and no bracket of the need was found: D above the last late run (need above the
                  ceiling), or at or above the threshold (need not monotone or not finished)
      none        it says nothing: a test that did not propagate whose threshold is above the ceiling, or one that
                  propagated and runs away by its measured time with no delivery at all
      impossible  the test did not propagate and the neighbour runs away with no delivery: the likelihood is zero
      left_out    a run of its search failed
    """
    thr, need = rec["threshold"], rec.get("need")
    none = {"kind": "none", "lo": 0.0, "hi": INF}
    out = {"kind": "left_out", "lo": None, "hi": None}
    if thr["status"] == "failed":
        return out
    if not rec["propagated"]:
        if thr["status"] == "bracket":
            return {"kind": "upper", "lo": 0.0, "hi": float(thr["E_J"])}
        if thr["status"] == "zero":
            return {"kind": "impossible", "lo": None, "hi": None}
        if thr["status"] == "above":
            return none
        raise ValueError("unknown end of a threshold's search: %r" % thr["status"])
    st = need["status"]
    if st == "bracket":
        return {"kind": "interval", "lo": float(need["lo_J"]), "hi": float(need["hi_J"])}
    if st == "zero":
        return none
    if st == "above":
        return {"kind": "lower", "lo": float(need["lo_J"]), "hi": INF}
    if st in ("not_monotone", "unfinished"):
        if thr["status"] == "bracket":
            return {"kind": "lower", "lo": float(thr["E_J"]), "hi": INF}
        return none if thr["status"] == "zero" else out
    if st == "failed":
        return out
    raise ValueError("unknown end of a need's search: %r" % st)


def observations(recs, order):
    """The tests' observations at one draw, in the given order: {"tests", "lo", "hi", "kind"} for the tests that
    enter (a test that says nothing enters as (0, inf)), and the lists "says_nothing", "left_out" and "impossible".
    A draw with a test in "impossible" has likelihood zero for every mu and sigma."""
    out = {"tests": [], "lo": [], "hi": [], "kind": [], "says_nothing": [], "left_out": [], "impossible": []}
    for t in order:
        o = observation(recs[t])
        if o["kind"] in ("left_out", "impossible"):
            out[o["kind"]].append(t)
            continue
        if o["kind"] == "none":
            out["says_nothing"].append(t)
        out["tests"].append(t)
        out["lo"].append(o["lo"])
        out["hi"].append(o["hi"])
        out["kind"].append(o["kind"])
    return out


# ------------------------------------------------------------------------------------------------ no family assumed
def _cells(lo, hi, m=None):
    """The cells on which the mass can lie: between consecutive ends of the observations (and m, where the mass at
    or below m is fixed), those cells that lie in at least one observation and whose set of observations is not
    contained in another cell's on the same side of m. Returns the cells [left, right], the matrix of which
    observation holds which cell, and each cell's side (0 at or below m, 1 above)."""
    n = len(lo)
    pts = sorted(set([0.0, INF] + [float(x) for x in lo] + [float(x) for x in hi] + ([float(m)] if m is not None else [])))
    cand = []
    for a, b in zip(pts[:-1], pts[1:]):
        cover = frozenset(i for i in range(n) if lo[i] <= a and b <= hi[i])
        if cover:
            cand.append((a, b, cover, 0 if (m is None or b <= m) else 1))
    keep = []
    for j, (a, b, cover, side) in enumerate(cand):
        inner = True
        for k, (_, _, other, side2) in enumerate(cand):
            if k != j and side2 == side and (cover < other or (cover == other and k < j)):
                inner = False
                break
        if inner:
            keep.append((a, b, cover, side))
    A = np.array([[1.0 if i in c[2] else 0.0 for c in keep] for i in range(n)])
    return [[c[0], c[1]] for c in keep], A, np.array([c[3] for c in keep], int)


def _self_consistent(A, side, share, tol=1e-11, max_iter=200000):
    """The masses that maximise sum_i ln(sum_k A[i, k] p[k]) with the masses of each side summing to its share
    (share = [1.0] with one side), by the self-consistency iteration: each mass times the mean over the observations
    of its part in each, renormalised within its side. It ends when no cell's gradient exceeds its side's multiplier
    by more than tol, which bounds what is left to gain; a mass that has fallen below 1e-9 where its gradient lies
    below the multiplier is set to zero."""
    n, K = A.shape
    p = np.zeros(K)
    for g, c in enumerate(share):
        idx = np.where(side == g)[0]
        if len(idx):
            p[idx] = c / len(idx)
    for it in range(max_iter):
        P = A @ p
        d = A.T @ (1.0 / P)
        done = True
        new = p.copy()
        for g, c in enumerate(share):
            idx = np.where(side == g)[0]
            if not len(idx):
                continue
            w = p[idx] * d[idx]
            lam = w.sum() / c
            if np.max(d[idx]) > lam * (1.0 + tol):
                done = False
            q = c * w / w.sum()
            drop = (q < 1e-9) & (d[idx] < lam * (1.0 - 1e-6))
            if np.any(drop) and not np.all(drop):
                q[drop] = 0.0
                q *= c / q.sum()
            new[idx] = q
        p = new
        if done:
            break
    return p, float(np.sum(np.log(A @ p))), it + 1


def npmle(lo, hi):
    """The nonparametric maximum of the likelihood: {"cells", "mass", "loglik", "n", "n_iter"}, the cells in rising
    order with the cells of no mass left out."""
    lo, hi = _informative(lo, hi)
    cells, A, side = _cells(lo, hi)
    p, ll, it = _self_consistent(A, side, [1.0])
    keep = p > 0
    return {"cells": [c for c, k in zip(cells, keep) if k], "mass": [float(x) for x in p[keep]], "loglik": ll,
            "n": int(len(lo)), "n_iter": it}


def np_quantile(est, q):
    """The cell in which the estimate's mass passes q, as {"lo", "hi", "value", "bound"}: the value is the cell's
    middle in the logarithm; where the cell starts at zero it is the cell's upper end and bound is 'upper' (the
    tests fix the quantile from above only), and where it has no upper end, its lower end and 'lower'."""
    cum = 0.0
    for (a, b), m in zip(est["cells"], est["mass"]):
        cum += m
        if cum >= q - 1e-9:
            if a <= 0:
                return {"lo": a, "hi": b, "value": b, "bound": "upper"}
            if not math.isfinite(b):
                return {"lo": a, "hi": b, "value": a, "bound": "lower"}
            return {"lo": a, "hi": b, "value": math.sqrt(a * b), "bound": None}
    raise ValueError("the masses do not reach %r" % q)


def np_loglik_at(lo, hi, m, share=0.5):
    """The largest log-likelihood among distributions with the given share of their mass at or below m. Where no
    test's cell lies on one side of m, that side's share lies where no test is, and the cells of the other side hold
    the rest."""
    lo, hi = _informative(lo, hi)
    cells, A, side = _cells(lo, hi, m)
    p, ll, _ = _self_consistent(A, side, [share, 1.0 - share])
    return ll


def np_median_interval(lo, hi, est=None):
    """The 95 % interval of the nonparametric median, by the likelihood ratio: over the ends of the observations as
    candidates m, the set at which twice the fall of the log-likelihood under 'half the mass at or below m' is at
    most CHI2_95. Its lower end is the lowest candidate in the set and its upper end the next candidate above the
    highest one in the set, because a median anywhere up to that end is the same statement of the data."""
    lo, hi = _informative(lo, hi)
    est = est or npmle(lo, hi)
    cand = sorted(set(float(x) for x in list(lo) + list(hi) if 0 < x < INF))
    fall = [2.0 * (est["loglik"] - np_loglik_at(lo, hi, m)) for m in cand]
    inside = [k for k, f in enumerate(fall) if f <= CHI2_95 + 1e-8]
    if not inside:
        q = np_quantile(est, 0.5)
        return {"lo": q["lo"], "hi": q["hi"], "n_candidates": len(cand), "connected": True, "empty": True}
    a, b = inside[0], inside[-1]
    return {"lo": cand[a], "hi": cand[min(b + 1, len(cand) - 1)], "n_candidates": len(cand),
            "connected": bool(len(inside) == b - a + 1), "empty": False}
