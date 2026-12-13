"""Stage 18's check V4 (predictions_stage18.md, Checks): registered numbers and verdicts read again by code separate
from the code that made them, before the note's lines are written (the brief).

Separate code: this file imports the standard library only. No module of this stage (stage18_*) and none of the
archive's, and neither numpy nor scipy. Every rule is restated below from DECISIONS.md and written afresh.

The gate (`gate`): an attempt's eight lines (seven for attempt 1) recomputed from its table of sets,
results/stage18_gate_sets_attemptN.csv, one row a set with its fit and its intervals as the gate recorded them, and
set against the attempt's record, results/stage18_gate_attemptN.json. What is read again is every summary over the
sets (how often an interval holds the truth, each bias and standard deviation, the share told from zero, the median
width of the median's interval) and every verdict; what is taken from the table is each set's own fit, which only
the estimator gives.

  D212 (8), the rule of attempt 1, at each spread over the 1,000 sets with nine brackets: at least 0.99 of the sets
    give a fit with a spread and two-sided intervals; mu's 95 % interval, and sigma's, each holds the truth in 0.90
    to 0.99 of the sets; the bias of the fitted mu is at most a quarter, and of the fitted sigma at most a half, of
    the estimate's standard deviation over the sets; the nonparametric median's interval holds the truth in at least
    0.85 of the sets; the bias of the logarithm of the nonparametric median is at most its standard deviation.
  D217 (5), the rule of a later attempt: the same, but mu's interval on the sets with nine brackets has no upper
    limit, and on the first 1,000 sets as drawn it holds the truth in 0.90 to 0.99 of the sets.
  D212 (9): the smallest of the scanned spreads at which no one energy fits every test in at least 0.95 of the sets.

Writes results/stage18_recheck_gate_attemptN.json. Run: python3 src/stage18_recheck.py gate --attempt N [--res DIR]

Parts A to D (`parts`): every registered number and verdict made again from the run records, by the rules of
DECISIONS.md restated here (D211 to D227; the scope, what is taken from files and the tolerances are D228), and set
value by value against the files the analysis wrote (stage18_partA.json, stage18_partB.json, stage18_partC.json,
stage18_partD.json, stage18_partD_plans.json, stage18_scorecard.json and stage18_registry_rows.csv).

  Part A: each search replayed from its own runs (the threshold by A2's rule, the need by D190 (1)); a record whose
    ending or bracket is not its runs', a record not at the design's draw, and a test Stage 17 recorded whose runs
    are not Stage 17's record are faults. The joint draws kept within the limit (D223 (2)), items 1 and 2, P10.
  Part B: the statements of each test at each joint draw (the method note's table), the fit of mu and sigma and its profile intervals,
    the estimate that assumes no family, the weights, leave-one-out and the in-sample count; items 1 to 5 over the
    joint draws, with every one of item 2's replicates made again from the picks and uniforms the file records.
  Part C: the two pairs' probabilities, the margin's and the outcome's shares, what knowing D leaves.
  Part D: each cheap search replayed; costs, ranks, shares, quantiles and gains; what a budget buys; the plans'
    errors from their repetitions and the harness's two lines.
  The 26 verdicts by D225 (3), (4) and (13), and the registry's words.

What only the method gives, or what rests on a stream of the stage, is taken from files and named in the output
(TAKEN, NOT_AGAIN). Numbers made by the same arithmetic agree within REL_TOL; by another numerical route within
EST_TOL; quantiles of a confidence curve within CONF_TOL. A value of the analysis's that is not this code's, a
verdict or a word that differs, and a fault of the records each stop the read from agreeing.

Writes DIR/stage18_recheck.json. Run: python3 src/stage18_recheck.py parts [--res DIR] [--fix DIR]
  (--res: the results to read and write, the repository's by default; --fix: where the inputs fixed before the
  predictions are read, --res by default)
"""
import argparse
import csv
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")

RULES = {1: "D212 (8)"}                   # an attempt's rule; any later attempt goes by D217 (5)
LATER = "D217 (5)"


def _num(x):
    return None if x in ("", "None", None) else float(x)


def _holds(lo, hi, truth):
    return lo is not None and hi is not None and lo <= truth <= hi


def _arm(rows):
    """One arm's summaries over its sets. A set with no fit has no interval and holds nothing."""
    n = len(rows)
    mu, sigma = float(rows[0]["mu"]), float(rows[0]["sigma"])
    mu_hat = [_num(r["mu_hat"]) for r in rows if _num(r["mu_hat"]) is not None]
    sigma_hat = [_num(r["sigma_hat"]) for r in rows if _num(r["sigma_hat"]) is not None]
    np_med = [_num(r["np_ln_median"]) for r in rows if _num(r["np_ln_median"]) is not None]
    np_hold = 0
    for r in rows:
        lo, hi = _num(r["np_lo"]), _num(r["np_hi"])
        if lo is not None and hi is not None and lo > 0.0 and math.log(lo) <= mu <= math.log(hi):
            np_hold += 1
    return {"n": n,
            "fitted": sum(1 for r in rows if r["status"] == "fit" and r["two_sided"] == "True") / n,
            "cover_mu": sum(1 for r in rows if _holds(_num(r["mu_lo"]), _num(r["mu_hi"]), mu)) / n,
            "cover_sigma": sum(1 for r in rows if _holds(_num(r["sigma_lo"]), _num(r["sigma_hi"]), sigma)) / n,
            "bias_mu": statistics.fmean(mu_hat) - mu, "sd_mu": statistics.stdev(mu_hat),
            "bias_sigma": statistics.fmean(sigma_hat) - sigma, "sd_sigma": statistics.stdev(sigma_hat),
            "np_cover": np_hold / n,
            "np_bias": statistics.fmean(np_med) - mu, "np_sd": statistics.stdev(np_med)}


def gate_lines(registered, as_drawn, rule):
    """One spread's lines by `rule`, from the rows of the sets with nine brackets and of the sets as drawn."""
    a = _arm(registered)
    out = dict(a)
    lines = {"fitted": a["fitted"] >= 0.99,
             "cover_mu": 0.90 <= a["cover_mu"] <= 0.99 if rule == "D212 (8)" else a["cover_mu"] >= 0.90,
             "cover_sigma": 0.90 <= a["cover_sigma"] <= 0.99,
             "bias_mu": abs(a["bias_mu"]) <= 0.25 * a["sd_mu"],
             "bias_sigma": abs(a["bias_sigma"]) <= 0.5 * a["sd_sigma"],
             "np_cover": a["np_cover"] >= 0.85,
             "np_bias": abs(a["np_bias"]) <= a["np_sd"]}
    out["cover_mu_as_drawn"] = _arm(as_drawn)["cover_mu"]
    if rule != "D212 (8)":
        lines["cover_mu_as_drawn"] = 0.90 <= out["cover_mu_as_drawn"] <= 0.99
    out["lines"] = lines
    out["passes"] = all(lines.values())
    return out


def _median_ratio(rows, key):
    v = [_num(r[key]) for r in rows if _num(r.get(key)) is not None]
    return statistics.median(v) if v else None


def gate(attempt, res=RES):
    """An attempt of the gate read again from its table of sets and set against its record."""
    rule = RULES.get(attempt, LATER)
    rows = list(csv.DictReader(open(os.path.join(res, "stage18_gate_sets_attempt%d.csv" % attempt))))
    rec = json.load(open(os.path.join(res, "stage18_gate_attempt%d.json" % attempt)))
    out = {"what": "Stage 18, V4: gate attempt %d read again from its table of sets" % attempt, "attempt": attempt,
           "rule": rule, "spreads": {}, "scan": {}}
    worst, same = 0.0, True
    for s, g in rec["spreads"].items():
        reg = [r for r in rows if r["part"] == "gate" and r["sigma"] == s and r["arm"] == "registered"]
        unc = [r for r in rows if r["part"] == "gate" and r["sigma"] == s and r["arm"] == "unconditional"]
        if any(r["n_brackets"] != "9" for r in reg):
            raise ValueError("a set of the registered arm at sigma %s has not nine brackets" % s)
        v = gate_lines(reg, unc, rule)
        v["median_ratio_of_the_medians_interval"] = _median_ratio(reg, "ratio_median")
        v["np_median_ratio_of_the_medians_interval"] = _median_ratio(reg, "np_ratio_median")
        v["median_ratio_of_the_medians_interval_as_drawn"] = _median_ratio(unc, "ratio_median")
        v["np_median_ratio_of_the_medians_interval_as_drawn"] = _median_ratio(unc, "np_ratio_median")
        pairs = [(v[k], g["registered"][k]) for k in ("cover_mu", "cover_sigma", "bias_mu", "sd_mu", "bias_sigma",
                                                     "sd_sigma", "np_cover", "np_bias", "np_sd",
                                                     "median_ratio_of_the_medians_interval",
                                                     "np_median_ratio_of_the_medians_interval")]
        pairs += [(v["fitted"], g["registered"]["share_fit_two_sided"]),
                  (v["cover_mu_as_drawn"], g["unconditional"]["cover_mu"]),
                  (v["median_ratio_of_the_medians_interval_as_drawn"],
                   g["unconditional"]["median_ratio_of_the_medians_interval"]),
                  (v["np_median_ratio_of_the_medians_interval_as_drawn"],
                   g["unconditional"]["np_median_ratio_of_the_medians_interval"])]
        worst = max([worst] + [abs(a - b) for a, b in pairs])
        same = same and v["lines"] == g["verdict"]["lines"] and v["passes"] == g["verdict"]["passes"]
        out["spreads"][s] = v
    told = None
    for s in sorted(rec["scan"], key=float):
        sc = [r for r in rows if r["part"] == "scan" and r["sigma"] == s]
        share = sum(1 for r in sc if r["told_from_zero"] == "True") / len(sc)
        out["scan"][s] = {"n": len(sc), "share_told_from_zero": share}
        worst = max(worst, abs(share - rec["scan"][s]["share_told_from_zero"]))
        if told is None and share >= 0.95:
            told = float(s)
    out["smallest_sigma_told_from_zero"] = told
    out["passes"] = all(v["passes"] for v in out["spreads"].values())
    out["largest_difference_from_the_record"] = worst
    out["agrees_with_the_record"] = bool(same and worst < 1e-9 and out["passes"] == rec["passes"]
                                         and told == rec["smallest_sigma_told_from_zero"])
    return out


# =====================================================================================================================
# The rest of the read: Parts A to D. Restated from predictions_stage18.md, note/stage18_method.md (sections 2 to 8),
# D221, D223 and D225, and written afresh; what the registered text leaves open is chosen in D228.
# =====================================================================================================================
INF = math.inf
MU_LO, MU_HI = 0.0, math.log(1.0e6)          # the median is sought between 1 J and 1e6 J (method note, section 4)
SIGMA_MIN, SIGMA_MAX = 1.0e-5, 5.0           # the lowest spread evaluated, and the spread's upper end
CHI2_95 = 3.841458820694124                  # the 95 % point of chi-square with one degree of freedom
CHI2_90 = 2.705543454095404                  # the one-sided 95 % level
RISE = 1.0e-9                                # a likelihood that rises by less than this from the lowest spread
                                             # does not rise (D228)
_LN_SQRT_2PI = 0.5 * math.log(2.0 * math.pi)
_SQRT2 = math.sqrt(2.0)


# ------------------------------------------------------------------------------------- what a search says of D
def statement(propagated, thr, need):
    """What one test's search at a joint draw says of D (method note, section 2), as (kind, lo, hi): D in (lo, hi].
    'upper' (0, EX], EX the threshold's bracket's midpoint; 'interval' the need's bracket; 'lower' above the highest
    late energy, or at or above the threshold's midpoint; 'none'; 'impossible' (the draw contradicts the test);
    'left_out' (a run failed)."""
    ts = thr["status"]
    if ts not in ("bracket", "zero", "above", "failed"):
        raise ValueError("a threshold's search ended in %r" % (ts,))
    if ts == "failed":
        return ("left_out", None, None)
    mid = 0.5 * (float(thr["lo_J"]) + float(thr["hi_J"])) if ts == "bracket" else None
    if not propagated:
        return {"bracket": ("upper", 0.0, mid), "zero": ("impossible", None, None), "above": ("none", None, None)}[ts]
    if need is None:
        raise ValueError("a test that propagated has no search of its need")
    ns = need["status"]
    if ns == "bracket":
        return ("interval", float(need["lo_J"]), float(need["hi_J"]))
    if ns == "zero":
        return ("none", None, None)
    if ns == "above":
        return ("lower", float(need["lo_J"]), INF)
    if ns in ("not_monotone", "unfinished"):
        if ts == "bracket":
            return ("lower", mid, INF)
        return ("none", None, None) if ts == "zero" else ("left_out", None, None)
    if ns == "failed":
        return ("left_out", None, None)
    raise ValueError("a need's search ended in %r" % (ns,))


# ------------------------------------------------------------------------------------------------ the likelihood
def ln_cdf(z):
    """ln Phi(z), with its digits kept far into the lower tail (the asymptotic series from 30 spreads out)."""
    if z == -INF:
        return -INF
    if z > 0.0:
        return math.log1p(-0.5 * math.erfc(z / _SQRT2))
    if z > -30.0:
        return math.log(0.5 * math.erfc(-z / _SQRT2))
    s, term, z2 = 1.0, 1.0, z * z
    for k in range(1, 14):                    # 1 - 1/z^2 + 3/z^4 - 15/z^6 + ...
        term *= -(2 * k - 1) / z2
        s += term
    return -0.5 * z2 - math.log(-z) - _LN_SQRT_2PI + math.log(s)


def _ln_pdf(z):
    return -0.5 * z * z - _LN_SQRT_2PI if math.isfinite(z) else -INF


def _terms(za, zb):
    """For a standard normal z held to (za, zb]: ln P, E[z] and E[z^2] - 1 given that it lies there. The last two are
    sigma times the derivatives of ln P by mu and by sigma, z being (ln D - mu) / sigma."""
    if not za < zb:
        raise ValueError("a statement needs lo < hi")
    if za == -INF and zb == INF:
        return 0.0, 0.0, 0.0
    if za == -INF:
        lp = ln_cdf(zb)
        m1 = -math.exp(_ln_pdf(zb) - lp)
        return lp, m1, zb * m1
    if zb == INF:
        lp = ln_cdf(-za)
        m1 = math.exp(_ln_pdf(za) - lp)
        return lp, m1, za * m1
    w, zm = zb - za, 0.5 * (za + zb)
    if w * max(1.0, abs(zm)) < 1.0e-3:        # a narrow bracket: the density's expansion about its middle
        w2 = w * w
        lp = _ln_pdf(zm) + math.log(w) + math.log1p((zm * zm - 1.0) * w2 / 24.0)
        return lp, zm - zm * w2 / 12.0, zm * zm - 1.0 + (1.0 - 2.0 * zm * zm) * w2 / 12.0
    if za < 0.0 < zb:
        lp = math.log(0.5 * (math.erf(zb / _SQRT2) + math.erf(-za / _SQRT2)))
    else:
        a, b = (-zb, -za) if za >= 0.0 else (za, zb)          # mirrored into the lower tail
        lb = ln_cdf(b)
        lp = lb + math.log(-math.expm1(ln_cdf(a) - lb))
    ea, eb = math.exp(_ln_pdf(za) - lp), math.exp(_ln_pdf(zb) - lp)
    return lp, ea - eb, za * ea - zb * eb


def _z(S, mu, sigma):
    return [((math.log(a) - mu) / sigma if a > 0.0 else -INF, (math.log(b) - mu) / sigma if b < INF else INF)
            for a, b in S]


def ln_prob(lo, hi, mu, sigma):
    """The logarithm of the probability that D, log-normal with median exp(mu) and spread sigma, lies in (lo, hi]."""
    (za, zb), = _z([(lo, hi)], mu, sigma)
    return _terms(za, zb)[0]


def _sums(S, mu, sigma):
    """The log-likelihood of the statements S and sigma times its two derivatives, by mu and by sigma."""
    ll = d_mu = d_sigma = 0.0
    for za, zb in _z(S, mu, sigma):
        lp, m1, m2 = _terms(za, zb)
        ll += lp
        d_mu += m1
        d_sigma += m2
    return ll, d_mu, d_sigma


def loglik(S, mu, sigma):
    return _sums(S, mu, sigma)[0]


def _informative(S):
    S = [(float(a), float(b)) for a, b in S]
    for a, b in S:
        if not 0.0 <= a < b:
            raise ValueError("every statement needs 0 <= lo < hi")
    return [(a, b) for a, b in S if a > 0.0 or b < INF]


def _root(f, a, b, fa, fb, tol=1.0e-13):
    """A root of f between a and b, at which f has opposite signs (Brent's method)."""
    if fa == 0.0:
        return a
    if fb == 0.0:
        return b
    if (fa > 0.0) == (fb > 0.0):
        raise ValueError("no change of sign between %r and %r" % (a, b))
    c, fc = a, fa
    d = e = b - a
    for _ in range(300):
        if (fb > 0.0) == (fc > 0.0):
            c, fc = a, fa
            d = e = b - a
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb
        tol1 = 4.5e-16 * abs(b) + 0.5 * tol
        xm = 0.5 * (c - b)
        if abs(xm) <= tol1 or fb == 0.0:
            return b
        if abs(e) >= tol1 and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p, q = 2.0 * xm * s, 1.0 - s
            else:
                q, r = fa / fc, fb / fc
                p = s * (2.0 * xm * q * (q - r) - (b - a) * (r - 1.0))
                q = (q - 1.0) * (r - 1.0) * (s - 1.0)
            if p > 0.0:
                q = -q
            p = abs(p)
            if 2.0 * p < min(3.0 * xm * q - abs(tol1 * q), abs(e * q)):
                e, d = d, p / q
            else:
                d = e = xm
        else:
            d = e = xm
        a, fa = b, fb
        b += d if abs(d) > tol1 else math.copysign(tol1, xm)
        fb = f(b)
    raise ValueError("the root-finding did not end")


def _profile_sigma(S, sigma):
    """At one sigma: the mu in its range at which the likelihood is largest, the log-likelihood there and sigma times
    its derivative by sigma. The log-likelihood of censored normal data is concave in the mean, so the place is where
    its derivative by mu changes sign, or the end of the range it has not changed sign by."""
    f = lambda m: _sums(S, m, sigma)[1]
    fa, fb = f(MU_LO), f(MU_HI)
    mu = MU_LO if fa <= 0.0 else MU_HI if fb >= 0.0 else _root(f, MU_LO, MU_HI, fa, fb)
    ll, _, ds = _sums(S, mu, sigma)
    return mu, ll, ds


def _profile_mu(S, mu):
    """At one mu: the sigma in its range at which the likelihood is largest and the log-likelihood there. Along a
    line of fixed mu the log-likelihood is concave in 1/sigma, so its derivative by sigma changes sign once."""
    f = lambda x: _sums(S, mu, math.exp(x))[2]
    a, b = math.log(SIGMA_MIN), math.log(SIGMA_MAX)
    fa, fb = f(a), f(b)
    sigma = SIGMA_MIN if fa <= 0.0 else SIGMA_MAX if fb >= 0.0 else math.exp(_root(f, a, b, fa, fb))
    return sigma, _sums(S, mu, sigma)[0]


def profile_at_sigma(S, sigma):
    """(mu, the log-likelihood): the likelihood maximised over mu at one sigma."""
    return _profile_sigma(_informative(S), sigma)[:2]


def profile_at_mu(S, mu):
    """(sigma, the log-likelihood): the likelihood maximised over sigma at one mu."""
    return _profile_mu(_informative(S), mu)


def fit(S):
    """The maximum of the likelihood over mu and sigma (method note, section 4; D223 (4)). status 'fit'; 'zero_sigma'
    where one energy lies in every bracket and under every bound, or where the likelihood maximised over mu does not
    rise from the lowest spread; 'one_sided_data' where the statements bound D on one side only; 'no_information'."""
    S = _informative(S)
    out = {"status": None, "mu": None, "sigma": None, "median_J": None, "loglik": None, "n": len(S),
           "sigma_at_upper_end": False}
    if not S:
        out["status"] = "no_information"
        return out
    L, H = max(a for a, _ in S), min(b for _, b in S)
    if L < H:
        if L > 0.0 and H < INF:
            mu = 0.5 * (math.log(L) + math.log(H))
            out.update(status="zero_sigma", mu=mu, sigma=0.0, median_J=math.exp(mu), loglik=0.0)
        else:
            out["status"] = "one_sided_data"
        return out
    a, b = math.log(SIGMA_MIN), math.log(SIGMA_MAX)
    f = lambda x: _profile_sigma(S, math.exp(x))[2]
    mu0, ll0, d0 = _profile_sigma(S, SIGMA_MIN)
    sigma, at_end = SIGMA_MIN, False
    if d0 > 0.0:
        d1 = f(b)
        at_end = d1 >= 0.0
        sigma = SIGMA_MAX if at_end else math.exp(_root(f, a, b, d0, d1))
    mu, ll, _ = _profile_sigma(S, sigma)
    if ll0 >= ll - RISE:
        out.update(status="zero_sigma", mu=mu0, sigma=0.0, median_J=math.exp(mu0), loglik=ll0)
    else:
        out.update(status="fit", mu=mu, sigma=sigma, median_J=math.exp(mu), loglik=ll, sigma_at_upper_end=at_end)
    return out


# ------------------------------------------------------------------------------------------ the profile's intervals
def _ends(g, x0, lo, hi):
    """The 95 % interval about x0 from g, the profile's log-likelihood less its maximum, between lo and hi (method
    note, section 4): two-sided at half of 3.841; where g has not fallen that far at an end of the range the interval
    runs to that end and its other end is taken at half of 2.706. The set is connected, so each end is the one
    crossing on its side."""
    def cross(bound, cut):
        gb = g(bound) + cut
        if gb >= 0.0:
            return None
        return _root(lambda x: g(x) + cut, x0, bound, cut, gb, tol=1.0e-12)
    a, b = cross(lo, 0.5 * CHI2_95), cross(hi, 0.5 * CHI2_95)
    if a is None and b is None:
        return lo, hi, "both_ends_open"
    if a is None:
        return lo, cross(hi, 0.5 * CHI2_90), "from_lower_end"
    if b is None:
        return cross(lo, 0.5 * CHI2_90), hi, "to_upper_end"
    return a, b, None


def interval_mu(S, F):
    """The 95 % profile interval of mu as {"lo", "hi", "one_sided"}."""
    if F["status"] not in ("fit", "zero_sigma"):
        return {"lo": None, "hi": None, "one_sided": None}
    S = _informative(S)
    a, b, side = _ends(lambda m: _profile_mu(S, m)[1] - F["loglik"], F["mu"], MU_LO, MU_HI)
    return {"lo": a, "hi": b, "one_sided": side}


def interval_sigma(S, F):
    """The 95 % profile interval of sigma as {"lo", "hi", "one_sided"}: one-sided from zero where the estimate is no
    spread or the profile has not fallen far enough at the lowest spread evaluated."""
    if F["status"] not in ("fit", "zero_sigma"):
        return {"lo": None, "hi": None, "one_sided": None}
    S = _informative(S)
    g = lambda x: _profile_sigma(S, math.exp(x))[1] - F["loglik"]
    a, b = math.log(SIGMA_MIN), math.log(SIGMA_MAX)
    if F["status"] == "zero_sigma":
        gb = g(b) + 0.5 * CHI2_90
        hi = SIGMA_MAX if gb >= 0.0 else math.exp(_root(lambda x: g(x) + 0.5 * CHI2_90, a, b, g(a) + 0.5 * CHI2_90,
                                                        gb, tol=1.0e-12))
        return {"lo": 0.0, "hi": hi, "one_sided": "from_zero"}
    lo, hi, side = _ends(g, math.log(F["sigma"]), a, b)
    if side == "from_lower_end":
        return {"lo": 0.0, "hi": math.exp(hi), "one_sided": "from_zero"}
    return {"lo": SIGMA_MIN if side == "both_ends_open" else math.exp(lo),
            "hi": math.exp(hi) if side is None else SIGMA_MAX, "one_sided": side}


# ----------------------------------------------------------------------------- the confidence curves and the mixture
def _phi(x):
    return 0.5 * math.erfc(-x / _SQRT2)


def conf_mu(S, F, x):
    """A draw's confidence curve of mu, read at x (method note, section 6)."""
    r = math.sqrt(2.0 * max(F["loglik"] - _profile_mu(_informative(S), x)[1], 0.0))
    return _phi(r if x >= F["mu"] else -r)


def conf_sigma(S, F, x):
    """A draw's confidence curve of sigma, read at x; with the estimate at no spread it holds one half at zero."""
    if x <= 0.0:
        return 0.5 if F["status"] == "zero_sigma" else 0.0
    r = math.sqrt(2.0 * max(F["loglik"] - _profile_sigma(_informative(S), max(x, SIGMA_MIN))[1], 0.0))
    return _phi(r if x >= F["sigma"] else -r)


def mixture_quantile(curves, level, lo, hi):
    """The lowest x between lo and hi at which the mean of the curves reaches the level; hi where it does not."""
    mean = lambda x: sum(c(x) for c in curves) / len(curves)
    if mean(lo) >= level:
        return lo
    if mean(hi) < level:
        return hi
    a, b = lo, hi
    while b - a > 1.0e-11 * max(1.0, abs(a), abs(b)):
        m = 0.5 * (a + b)
        a, b = (a, m) if mean(m) >= level else (m, b)
    return 0.5 * (a + b)


# -------------------------------------------------------------------------------- the estimate that assumes no family
def npmle(S):
    """The maximum of the likelihood over every distribution of D (method note, section 5): (cells, masses), the
    cells in rising order as (a, b), those of no mass left out. The statements' ends cut the energies into cells; mass
    lies only on cells inside at least one statement whose set of statements is not held within another cell's; the
    masses come from the self-consistency iteration, from equal masses, each multiplied by the mean over the
    statements of its share of each statement's probability, until no cell could gain by more than a relative 1e-11."""
    S = _informative(S)
    pts = sorted(set([0.0, INF] + [a for a, _ in S] + [b for _, b in S]))
    cand = []
    for a, b in zip(pts[:-1], pts[1:]):
        cover = frozenset(i for i, (lo, hi) in enumerate(S) if lo <= a and b <= hi)
        if cover:
            cand.append((a, b, cover))
    cells = [(a, b, c) for j, (a, b, c) in enumerate(cand)
             if not any(c < o or (c == o and k < j) for k, (_, _, o) in enumerate(cand) if k != j)]
    n, K = len(S), len(cells)
    p = [1.0 / K] * K
    for _ in range(200000):
        P = [sum(p[k] for k in range(K) if i in cells[k][2]) for i in range(n)]
        d = [sum(1.0 / P[i] for i in cells[k][2]) for k in range(K)]
        done = max(d[k] for k in range(K) if p[k] > 0.0) <= n * (1.0 + 1.0e-11)
        p = [p[k] * d[k] / n for k in range(K)]
        live = [k for k in range(K) if not (p[k] < 1.0e-9 and d[k] < n * (1.0 - 1.0e-6))]
        if live and len(live) < K:
            tot = sum(p[k] for k in live)
            p = [p[k] / tot if k in live else 0.0 for k in range(K)]
        if done:
            break
    else:
        raise ValueError("the self-consistency iteration did not end")
    return [(cells[k][0], cells[k][1]) for k in range(K) if p[k] > 0.0], [p[k] for k in range(K) if p[k] > 0.0]


def np_median(cells, mass):
    """The cell in which the cumulative mass reaches one half, as (value, bound, cell): the cell's middle in the
    logarithm; its upper end, flagged 'upper', where the cell starts at zero; its lower end, flagged 'lower', where it
    has no upper end (D223 (4)). A cumulative mass within 1e-9 of one half has reached it (D228)."""
    cum = 0.0
    for (a, b), m in zip(cells, mass):
        cum += m
        if cum >= 0.5 - 1.0e-9:
            if a <= 0.0:
                return (b, "upper", (a, b))
            if b == INF:
                return (a, "lower", (a, b))
            return (math.sqrt(a * b), None, (a, b))
    raise ValueError("the masses do not reach one half")


# ---------------------------------------------------------------------------------- a search, from its recorded runs
E0_J, FACTOR, WIDTH, E_MIN_J, E_MAX_J, MAX_RUNS = 8000.0, 1.5, 0.01, 1.0, 1.0e6, 40      # A2's rule (D199 (2))
LATE_S, WIDTH_NEED = 10.0, 0.00125                                                       # the need's (D190 (1))
LIMIT_H = 200.0                                           # Part A's limit, in core-hours counted as D203 (5) counts
RATIO = {"vm": 1.0, "LAPTOP-L491N5O5": 1.40}              # a machine's hours per hour of this machine (D203 (4))


def early(run, t_m):
    """A run [energy, event, time of C8, ...] is early where its event comes at or before t_m + 10 s (D190 (1))."""
    return bool(run[1]) and run[2] is not None and run[2] <= t_m + LATE_S


def need_ends(runs, t_m):
    """(the highest late energy below every early one, the lowest early energy, monotone): an end is None where
    there is no such run, and monotone is False where a late run lies at or above an early one."""
    E_early = [r[0] for r in runs if early(r, t_m)]
    E_late = [r[0] for r in runs if not early(r, t_m)]
    hi = min(E_early) if E_early else None
    below = [e for e in E_late if hi is None or e < hi]
    return (max(below) if below else None), hi, hi is None or all(e < hi for e in E_late)


def replay(runs, t_m, E_e):
    """The threshold's and the need's endings and brackets from a search's recorded runs, [energy, event, time, ...]
    in the order made, by A2's rule (D199 (2)) and by D190 (1)'s on the same runs (D211 (4)): each run must stand at
    the energy the rule asks for next. Runs that stop before the rule ends are a failed search. A run at another
    energy, or runs after the rule's end, are named in "faults". t_m is None for a test that did not propagate."""
    faults, pos = [], [0]

    def take(E):
        k = pos[0]
        if k >= len(runs):
            return None
        if abs(runs[k][0] - E) > 1.0e-9 * max(1.0, abs(E)):
            faults.append("run %d stands at the energy %r J where the rule's next is %r J" % (k + 1, runs[k][0], E))
            return None
        pos[0] = k + 1
        return runs[k]

    E, lo, hi, failed = E0_J, None, None, False
    for _ in range(MAX_RUNS):
        r = take(E)
        if r is None:
            failed = True
            break
        if r[1]:
            hi = E if hi is None else min(hi, E)
        else:
            lo = E if lo is None else max(lo, E)
        if lo is not None and hi is not None:
            if hi - lo <= WIDTH * 0.5 * (lo + hi):
                break
            E = 0.5 * (lo + hi)
        elif hi is None:
            E *= FACTOR
            if E > E_MAX_J:
                break
        else:
            E /= FACTOR
            if E < E_MIN_J:                                # below 1 J: the run with no delivery at all
                r = take(0.0)
                if r is None:
                    failed = True
                    break
                lo = 0.0
                if r[1]:
                    hi = 0.0
                break
    status = "failed" if failed else "above" if hi is None else "zero" if hi == 0.0 and lo == 0.0 else "bracket"
    thr = {"status": status, "lo_J": lo if status in ("bracket", "zero") else None,
           "hi_J": hi if status in ("bracket", "zero") else None, "late_J": lo}      # late_J: the highest energy run
    #                                                                                    that gave no event
    need = None
    if t_m is not None:
        need = {"status": None, "lo_J": None, "hi_J": None, "at_threshold": False}
        n0 = pos[0]
        while need["status"] is None:
            if failed:
                need["status"] = "failed"
                break
            a, b, monotone = need_ends(runs[:pos[0]], t_m)
            if not monotone:
                need["status"] = "not_monotone"
            elif b is not None and a is None:
                need["status"] = "zero"
            elif b is not None and ((status == "bracket" and b == hi) or b - a <= WIDTH_NEED * E_e):
                need.update(status="bracket", lo_J=a, hi_J=b, at_threshold=bool(status == "bracket" and b == hi))
            else:
                E = 0.5 * (a + b) if b is not None else max(r[0] for r in runs[:pos[0]]) * FACTOR
                if b is None and E > E_MAX_J:
                    need.update(status="above", lo_J=a)
                elif pos[0] - n0 >= MAX_RUNS:
                    need["status"] = "unfinished"
                elif take(E) is None:
                    need["status"] = "failed"
    if pos[0] < len(runs) and not faults:
        faults.append("%d run(s) not asked for by the rule follow the search's end" % (len(runs) - pos[0]))
    return {"threshold": thr, "need": need, "faults": faults}


def kept(runs, ends, n, tests, limit_h=LIMIT_H, ratio=None):
    """Part A's limit applied to its records (the predictions' runs; D203 (5); D223 (2)). runs: the run log's lines;
    ends: (joint draw, test) -> the time its search ended; n: the joint draws asked for. The runs are taken in the
    order they ended, each at its counted hours; passed_at is the end of the run that took the count past the limit.
    The joint draws kept are the first ones all of whose searches are recorded and none of whose searches ended after
    passed_at."""
    ratio = RATIO if ratio is None else ratio
    rows = []
    for r in runs:
        host = r["machine"]["host"]
        if host not in ratio:
            raise ValueError("a run on a machine with no ratio: %r" % (host,))
        rows.append((r["finished_utc"], float(r["out"]["wall_s"]) / 3600.0 / ratio[host]))
    rows.sort(key=lambda x: x[0])
    total, passed_at = 0.0, None
    for t, h in rows:
        total += h
        if passed_at is None and total > limit_h:
            passed_at = t
    k = 0
    while k < n and all((k, t) in ends for t in tests) and (
            passed_at is None or max(ends[(k, t)] for t in tests) <= passed_at):
        k += 1
    return {"kept_n": k, "passed_at": passed_at, "counted_h": total, "runs": len(rows)}


# ------------------------------------------------------------------------------ Part A's numbers, from the replays
TESTS16 = ("M50_PT_Exp1", "M50_PT_Exp2", "M50_PT_Exp3", "M50_PT_Exp4", "M50_PP_Exp1", "M50_PP_Exp2", "M50_PP_Exp3",
           "M50_PP_Exp4", "M50_ST_Exp1", "M50_ST_Exp2", "M50_ST_Exp3", "M50_ST_Exp4", "M50_SP_Exp1", "M50_SP_Exp2",
           "M50_SP_Exp3", "M50_SP_Exp4")
HIGH_MAX = ("M50_PT_Exp2", "M50_SP_Exp4")        # the two high-maximum tests (predictions, Part B item 5 (a))
WEAK = ("M50_PT_Exp1", "M50_ST_Exp3")            # the two weak triggers (item 5 (c))
EJECTED_J = 76741.25                             # the calorimetry's median ejected energy (the brief; D122)
H_C = (200.0, 3700.0)                            # the contact conductance's range, W/(m2 K) (predictions, a draw)
CONTACT_SHIFT = ((H_C[1] * math.log(H_C[1]) - H_C[0] * math.log(H_C[0])) / (H_C[1] - H_C[0]) - 1.0
                 - 0.5 * (math.log(H_C[0]) + math.log(H_C[1])))      # mean ln h_c, uniform in h_c less uniform in ln
LEVELS = (2.5, 97.5)
HAS = ("fit", "zero_sigma")
NEED_OTHER = ("zero", "above", "failed", "not_monotone", "unfinished")


def percentile(values, q):
    """D223 (1): the value at position (n - 1) q / 100 of the sorted values, the two neighbours joined by a line;
    between a finite value and an infinite one it is infinite, and on a value it is that value."""
    v = sorted(float(x) for x in values)
    if not v:
        return None
    pos = (len(v) - 1) * q / 100.0
    k = int(math.floor(pos))
    f = pos - k
    if f == 0.0 or k + 1 >= len(v):
        return v[k]
    if math.isinf(v[k + 1]):
        return v[k + 1]
    return v[k] + f * (v[k + 1] - v[k])


def _mid(part):
    return 0.5 * (float(part["lo_J"]) + float(part["hi_J"]))


def value_of(thr):
    """A threshold as an energy: its bracket's midpoint, 0 J at zero, infinite above the ceiling, None where the
    search failed (predictions, Part A item 1)."""
    s = thr["status"]
    if s == "bracket":
        return _mid(thr)
    if s == "zero":
        return 0.0
    if s == "above":
        return INF
    if s == "failed":
        return None
    raise ValueError("unknown end of a threshold's search: %r" % (s,))


def _three(v):
    return {"median_J": percentile(v, 50), "lo_J": percentile(v, LEVELS[0]), "hi_J": percentile(v, LEVELS[1]),
            "n": len(v)}


def item1_a(P, tests, n):
    """Part A item 1 over the first n joint draws. P: (joint draw, test) -> the replayed search with "propagated"."""
    out = {"draws": n, "tests": {}}
    for t in tests:
        rows = [P[(i, t)] for i in range(n)]
        st = [r["threshold"]["status"] for r in rows]
        th = _three([value_of(r["threshold"]) for r in rows if r["threshold"]["status"] != "failed"])
        th.update(failed=st.count("failed"), zero=st.count("zero"), above=st.count("above"))
        need = None
        if rows and rows[0]["propagated"]:
            ok = [r["need"] for r in rows if r["need"]["status"] == "bracket"]
            need = _three([_mid(x) for x in ok])
            at = sum(bool(x["at_threshold"]) for x in ok)
            need.update(at_threshold=at, fraction=at / len(ok) if ok else None,
                        other={k: sum(r["need"]["status"] == k for r in rows) for k in NEED_OTHER})
        out["tests"][t] = {"propagated": bool(rows and rows[0]["propagated"]), "threshold": th, "need": need}
    return out


def counts_a(P, tests, n):
    """P10's counts of Part A over the first n joint draws (D225 (2), (4)): the searches that failed, each once; those
    without a threshold's bracket; the propagated tests' searches without a need's bracket, its own or the
    threshold's; each kind of ending."""
    S = [P[(i, t)] for i in range(n) for t in tests]
    pr = [r for r in S if r["propagated"]]
    ends = {"threshold": {}, "need": {}}
    for r in S:
        ends["threshold"][r["threshold"]["status"]] = ends["threshold"].get(r["threshold"]["status"], 0) + 1
    for r in pr:
        ends["need"][r["need"]["status"]] = ends["need"].get(r["need"]["status"], 0) + 1
    no_t = sum(r["threshold"]["status"] != "bracket" for r in S)
    no_n = sum(r["need"]["status"] != "bracket" for r in pr)
    return {"searches": len(S),
            "failed": sum(r["threshold"]["status"] == "failed"
                          or (r["need"] is not None and r["need"]["status"] == "failed") for r in S),
            "without_a_thresholds_bracket": no_t,
            "fraction_without_a_thresholds_bracket": no_t / len(S) if S else None,
            "searches_of_propagated_tests": len(pr), "without_a_needs_bracket": no_n,
            "fraction_without_a_needs_bracket": no_n / len(pr) if pr else None, "endings": ends}


def item2_a(archive, nominal, tests):
    """Part A item 2 (D223 (3)): the archive's three-dimensional value over the cross-section's at the nominal draw,
    the need's where the test propagated and the archive holds a three-dimensional need, else the threshold's."""
    out = {"tests": {}, "with_a_ratio": [], "without": []}
    for t in tests:
        a, r = archive[t], {"of": None, "ratio": None, "d3_J": None, "xs_J": None}
        if a["propagated"] and a.get("d3_need") is not None:
            r = {"of": "need", "d3_J": float(a["d3_need"]["E_J"]), "xs_J": _mid(nominal[t]["need"])}
        elif a.get("d3_threshold") is not None:
            r = {"of": "threshold", "d3_J": float(a["d3_threshold"]["E_J"]), "xs_J": _mid(nominal[t]["threshold"])}
        if r["of"] is not None:
            r["ratio"] = r["d3_J"] / r["xs_J"]
        out["tests"][t] = r
        out["with_a_ratio" if r["ratio"] is not None else "without"].append(t)
    return out


# ------------------------------------------------------------------------------------------- Part B, one joint draw
def _at_or_above(thr):
    """D at or above the threshold's midpoint (D223 (9), (b) and (d)): nothing at a threshold of zero; above the last
    energy run where the threshold lies above the ceiling; a failed search is left out."""
    s = thr["status"]
    if s == "failed":
        return ("left_out", None, None)
    if s == "bracket":
        return ("lower", _mid(thr), INF)
    if s == "zero":
        return ("none", 0.0, INF)
    if s == "above":
        return ("lower", float(thr["late_J"]), INF)
    raise ValueError("unknown end of a threshold's search: %r" % (s,))


def statements_at(Pi, tests, change=None, scale=None):
    """The tests' statements at one joint draw (method note, section 2) under a registered change of item 5: "a" the
    two high-maximum tests left out, "b" the same two as D at or above the threshold's midpoint, "c" the two weak
    triggers left out, "d" a propagated test whose need is its threshold as D at or above the threshold's midpoint;
    scale: test -> the factor its energies are multiplied by ((e) and (f))."""
    if change not in (None, "a", "b", "c", "d"):
        raise ValueError("not a registered change: %r" % (change,))
    out = {"tests": [], "S": [], "kind": [], "nothing": [], "left_out": [], "impossible": []}
    for t in tests:
        if (change == "a" and t in HIGH_MAX) or (change == "c" and t in WEAK):
            continue
        r = Pi[t]
        kind, lo, hi = statement(r["propagated"], r["threshold"], r["need"])
        if change == "b" and t in HIGH_MAX:
            kind, lo, hi = _at_or_above(r["threshold"])
        elif change == "d" and r["propagated"] and kind == "interval" and r["need"]["at_threshold"]:
            kind, lo, hi = _at_or_above(r["threshold"])
        if kind in ("left_out", "impossible"):
            out[kind].append(t)
            continue
        if kind == "none":
            out["nothing"].append(t)
            lo, hi = 0.0, INF
        k = 1.0 if scale is None else float(scale.get(t, 1.0))
        out["tests"].append(t)
        out["S"].append((lo * k, hi * k))
        out["kind"].append(kind)
    return out


def estimate(st, full=True):
    """The estimate at one joint draw from its statements (D223 (4)): 'contradicted' where a statement is impossible,
    with no likelihood evaluated; else the fit's ending. log_weight: the maximised log-likelihood less the logarithm
    of each bracket's width in the logarithm of the energy (item 4). With full, the profile intervals and the median
    of the estimate that assumes no family."""
    out = {"status": None, "mu": None, "sigma": None, "median_J": None, "loglik": None, "log_weight": None,
           "left_out": list(st["left_out"]), "contradicted_by": list(st["impossible"]), "sigma_at_upper_end": False}
    if st["impossible"]:
        out["status"] = "contradicted"
        return out
    F = fit(st["S"])
    out.update({k: F[k] for k in ("status", "mu", "sigma", "median_J", "loglik", "sigma_at_upper_end")})
    if F["status"] not in HAS:
        return out
    out["log_weight"] = F["loglik"] - sum(math.log(math.log(b) - math.log(a))
                                          for (a, b), k in zip(st["S"], st["kind"]) if k == "interval")
    if full:
        out["interval_mu"] = interval_mu(st["S"], F)
        out["interval_sigma"] = interval_sigma(st["S"], F)
        cells, mass = npmle(st["S"])
        v, bound, _ = np_median(cells, mass)
        out.update(np_median_J=v, np_bound=bound, np=(cells, mass))
    return out


def p_exceed(mu, sigma, E):
    """P(D >= E): 1 at 0 J, 0 at an infinite energy; with no spread D is its median (method note, section 7)."""
    if E <= 0.0:
        return 1.0
    if math.isinf(E):
        return 0.0
    if sigma <= 0.0:
        return 1.0 if math.exp(mu) >= E else 0.0
    return 0.5 * math.erfc((math.log(E) - mu) / (sigma * _SQRT2))


def loo_at(Pi, tests):
    """Leave-one-out at one joint draw (predictions, item 3; D223 (7)): test -> P(D >= its threshold) under the fit
    of the other tests' statements, None where its own search failed, where another test is contradicted, or where
    the others' likelihood has no maximum. A failed search among the others is left out of their fit."""
    st = {t: statement(Pi[t]["propagated"], Pi[t]["threshold"], Pi[t]["need"]) for t in tests}
    out = {}
    for t in tests:
        ex = value_of(Pi[t]["threshold"])
        others = [u for u in tests if u != t]
        if ex is None or any(st[u][0] == "impossible" for u in others):
            out[t] = None
            continue
        F = fit([(st[u][1], st[u][2]) for u in others if st[u][0] in ("upper", "interval", "lower")])
        out[t] = p_exceed(F["mu"], F["sigma"], ex) if F["status"] in HAS else None
    return out


def in_sample_at(Pi, tests, est):
    """The propagations the draw's own fit expects among its tests with a threshold, and their number; None where
    the draw has no estimate."""
    if est["status"] not in HAS:
        return None
    ex = [value_of(Pi[t]["threshold"]) for t in tests]
    ex = [e for e in ex if e is not None]
    return sum(p_exceed(est["mu"], est["sigma"], e) for e in ex), len(ex)


# ------------------------------------------------------------------------------------ Part B over the joint draws
def item1_b(Es):
    """Item 1 from the joint draws' estimates, in the draws' order (predictions; D223 (4), (5))."""
    est = [e for e in Es if e["status"] in HAS]
    out = {"draws": len(Es), "with_an_estimate": len(est),
           "without_spread": sum(e["status"] == "zero_sigma" for e in est),
           "sigma_at_the_upper_end": sum(bool(e.get("sigma_at_upper_end")) for e in est),
           "contradicted": [i for i, e in enumerate(Es) if e["status"] == "contradicted"],
           "without_a_maximum": [i for i, e in enumerate(Es) if e["status"] not in HAS + ("contradicted",)],
           "with_a_test_left_out": [i for i, e in enumerate(Es) if e["left_out"]],
           "median_J": None, "sigma": None}
    if not est:
        return out
    med, sg = [e["median_J"] for e in est], [e["sigma"] for e in est]
    M, S = percentile(med, 50), percentile(sg, 50)
    t_med = [percentile([math.exp(e["interval_mu"][k]) for e in est], 50) for k in ("lo", "hi")]
    t_sg = [percentile([e["interval_sigma"][k] for e in est], 50) for k in ("lo", "hi")]
    n_med, n_sg = [percentile(med, q) for q in LEVELS], [percentile(sg, q) for q in LEVELS]
    npm = percentile([e["np_median_J"] for e in est], 50)
    out.update(median_J=M, median_share=M / EJECTED_J, sigma=S,
               tests_interval={"median_J": t_med, "sigma": t_sg},
               inputs_interval={"median_J": n_med, "sigma": n_sg},
               one_sided={"mu": sum(e["interval_mu"].get("one_sided") is not None for e in est),
                          "sigma": sum(e["interval_sigma"].get("one_sided") is not None for e in est)},
               np_median_J=npm, np_median_over_M=npm / M,
               ratio_of_ends={"tests": t_med[1] / t_med[0], "inputs": n_med[1] / n_med[0]},
               width_of_sigma={"tests": t_sg[1] - t_sg[0], "inputs": n_sg[1] - n_sg[0]})
    return out


def comparator(y):
    """One probability for the test left out, (k + 0.5) / (n + 1) with k of the n others propagated."""
    return [(sum(bool(v) for v in y) - bool(v) + 0.5) / len(y) for v in y]


def scores(p, y):
    """The mean log score and the Brier score; a certain probability that is wrong scores minus infinity."""
    logs, sq = [], []
    for q, v in zip(p, y):
        w = q if v else 1.0 - q
        logs.append(math.log(w) if w > 0.0 else -INF)
        sq.append((q - (1.0 if v else 0.0)) ** 2)
    return {"log": sum(logs) / len(logs), "brier": sum(sq) / len(sq), "n": len(logs)}


def weighted(lw, enter, completed, inputs, lnh):
    """Item 4 (D223 (8); D225 (5)). lw: the logarithm of each entering draw's weight, None for a contradicted draw
    (weight zero); enter: those draws' places among the completed ones; inputs and lnh: name -> its values over the
    completed draws, None where an input has no value. The effective number is over the completed draws; a move is
    the weighted mean less the unweighted, in units of the unweighted standard deviation (divisor n - 1)."""
    top = max([x for x in lw if x is not None], default=0.0)
    w = [0.0 if x is None else math.exp(x - top) for x in lw]
    sw = sum(w)
    ess = sw * sw / sum(x * x for x in w) if sw > 0.0 else 0.0

    def move(x):
        have = [v for v in x if v is not None]
        m = sum(have) / len(have)
        sd = math.sqrt(sum((v - m) ** 2 for v in have) / (len(have) - 1))
        pairs = [(a, x[k]) for a, k in zip(w, enter) if x[k] is not None]
        return (sum(a * v for a, v in pairs) / sum(a for a, _ in pairs) - m) / sd

    moves = {k: move(x) for k, x in inputs.items()} if sw > 0.0 else {}
    contacts = {t: move(x) for t, x in lnh.items()} if sw > 0.0 else {}
    big = max(contacts, key=lambda t: abs(contacts[t])) if contacts else None
    return {"ess": ess, "ess_fraction": ess / completed, "moves": moves, "contact_moves": contacts,
            "largest_contact_move": None if big is None else {"test": big, "move": contacts[big]}}


def _lstsq(X, y):
    """Least squares by Householder reflections: the coefficients of y on the columns of X."""
    A = [[float(v) for v in r] + [float(b)] for r, b in zip(X, y)]
    n, p = len(A), len(A[0]) - 1
    for k in range(p):
        norm = math.sqrt(sum(A[i][k] ** 2 for i in range(k, n)))
        if norm == 0.0:
            raise ValueError("the regressors are not independent")
        alpha = -norm if A[k][k] > 0.0 else norm
        v = [0.0] * n
        v[k] = A[k][k] - alpha
        for i in range(k + 1, n):
            v[i] = A[i][k]
        vv = sum(v[i] ** 2 for i in range(k, n))
        for j in range(k, p + 1):
            s = 2.0 * sum(v[i] * A[i][j] for i in range(k, n)) / vv
            for i in range(k, n):
                A[i][j] -= s * v[i]
    coef = [0.0] * p
    for k in range(p - 1, -1, -1):
        coef[k] = (A[k][p] - sum(A[k][j] * coef[j] for j in range(k + 1, p))) / A[k][k]
    return coef


def sensitivity_h(mu, L):
    """Item 5 (h) (D223 (9)): mu_j regressed by ordinary least squares, with an intercept, on the tests' ln h_c (L:
    one row a draw with an estimate), and the median moved by exp(CONTACT_SHIFT times the sum of the slopes); not
    computed with fewer draws than the coefficients and one. Beside it the exact weighting, the product of the tests'
    h_c: its effective number as a fraction of the draws, and the lowest median at which the cumulated weight
    reaches half."""
    n, p = len(mu), (len(L[0]) if L else 0)
    out = {"draws": n, "slopes": None, "sum_of_slopes": None, "intercept": None, "move": None, "exact": None}
    if n > p + 1:
        c = _lstsq([[1.0] + list(r) for r in L], mu)
        out.update(intercept=c[0], slopes=c[1:], sum_of_slopes=sum(c[1:]),
                   move=math.exp(CONTACT_SHIFT * sum(c[1:])) - 1.0)
    if n:
        s = [sum(r) for r in L]
        w = [math.exp(x - max(s)) for x in s]
        order = sorted(range(n), key=lambda k: (mu[k], k))
        cum, half, at = 0.0, 0.5 * sum(w), None
        for k in order:
            cum += w[k]
            if cum >= half:
                at = k
                break
        med = math.exp(mu[at])
        out["exact"] = {"ess_fraction": sum(w) ** 2 / sum(x * x for x in w) / n, "median_J": med,
                        "move": med / percentile([math.exp(m) for m in mu], 50) - 1.0}
    return out


def _ranks(v):
    order = sorted(range(len(v)), key=lambda k: v[k])
    r, k = [0.0] * len(v), 0
    while k < len(order):
        j = k
        while j + 1 < len(order) and v[order[j + 1]] == v[order[k]]:
            j += 1
        for m in range(k, j + 1):
            r[order[m]] = 0.5 * (k + j) + 1.0
        k = j + 1
    return r


def spearman(x, y):
    """Spearman's rank correlation, ties sharing their mean rank; None for fewer than three pairs or where either
    side is constant."""
    if len(x) < 3 or len(set(x)) < 2 or len(set(y)) < 2:
        return None
    a, b = _ranks(x), _ranks(y)
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    sab = sum((p - ma) * (q - mb) for p, q in zip(a, b))
    return sab / math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))


# --------------------------------------------------------------------- Part B: the sensitivities, the curves, the parts
ENERGIES_J = tuple(1000.0 + 250.0 * k for k in range(77))                     # item 2's energies (D223 (6))
SENS = ("a", "b", "c", "d", "e", "f", "f_connection")
Z975 = 1.959963984540054


def connection_of(test):
    """Parallel for the PT and PP tests, series for the ST and SP tests (predictions, item 5 (g))."""
    kind = test[4:6] if test.startswith("M50_") else ""
    if kind in ("PT", "PP"):
        return "parallel"
    if kind in ("ST", "SP"):
        return "series"
    raise ValueError("not one of the sixteen tests: %r" % (test,))


def scales_of(ejected, ratios, tests):
    """The factors of item 5 (e) and (f) (D223 (9)). e: the median of the tests' fitted ejected energies over the
    test's own. f: the test's ratio of Part A item 2, 1 where it has none. f_connection: the same, a test without a
    ratio taking the geometric mean of the ratios of its connection."""
    med = percentile([ejected[t] for t in tests], 50)
    f = {t: 1.0 if ratios.get(t) is None else float(ratios[t]) for t in tests}
    fc = dict(f)
    for t in tests:
        if ratios.get(t) is None:
            own = [float(ratios[u]) for u in tests
                   if ratios.get(u) is not None and connection_of(u) == connection_of(t)]
            if not own:
                raise ValueError("no test of %s's connection has a ratio" % t)
            fc[t] = math.exp(sum(math.log(x) for x in own) / len(own))
    return {"ejected_median_J": med, "e": {t: med / float(ejected[t]) for t in tests}, "f": f, "f_connection": fc}


def sensitivities_at(Pi, tests, sc):
    """Item 5 (a) to (g) at one joint draw: the fit made again with the statements changed."""
    out = {c: estimate(statements_at(Pi, tests, change=c), full=False) for c in ("a", "b", "c", "d")}
    for k in ("e", "f", "f_connection"):
        out[k] = estimate(statements_at(Pi, tests, scale=sc[k]), full=False)
    for k in ("parallel", "series"):
        out["g_" + k] = estimate(statements_at(Pi, [t for t in tests if connection_of(t) == k]), full=False)
    return out


def item5_b(sens, M, S, ejected_median):
    """Item 5 over the joint draws: each sensitivity's median and spread over the draws at which its own fit has an
    estimate; the move M_s / M - 1; for (c) the fall of the spread, for (e) the median share and the spread over S,
    neither said where S is zero; for (g) the parallel median over the series one."""
    def over(name):
        est = [s[name] for s in sens if s[name]["status"] in HAS]
        return (len(est), percentile([e["median_J"] for e in est], 50), percentile([e["sigma"] for e in est], 50))

    out = {}
    for name in SENS:
        n, m, sg = over(name)
        out[name] = {"draws": n, "median_J": m, "sigma": sg,
                     "move": None if m is None or M is None else m / M - 1.0}
    c, e = out["c"], out["e"]
    c["fall_of_sigma"] = None if c["sigma"] is None or not S else 1.0 - c["sigma"] / S
    e.update(median_share=None if e["median_J"] is None else e["median_J"] / ejected_median,
             sigma_over_S=None if e["sigma"] is None or not S else e["sigma"] / S, ejected_median_J=ejected_median)
    (np_, mp, sp), (ns, ms, ss) = over("g_parallel"), over("g_series")
    out["g"] = {"draws": [np_, ns], "parallel_J": mp, "series_J": ms, "parallel_sigma": sp, "series_sigma": ss,
                "parallel_over_series": None if mp is None or ms is None else mp / ms}
    return out


def sensitivity_i(archive, nominal, tests):
    """Item 5 (i), at the nominal draw only (D223 (9)): the propagated tests with a need over 240 s in the archive
    and a need's bracket in the nominal search; their needs under the pulse fitted alone and, by the archive's
    brackets, their needs under constant power over 240 s fitted alone."""
    use = [t for t in tests
           if archive[t]["propagated"] and ((archive[t].get("xs_240") or {}).get("need")) is not None
           and nominal[t]["need"] is not None and nominal[t]["need"]["status"] == "bracket"]
    pulse = [(float(nominal[t]["need"]["lo_J"]), float(nominal[t]["need"]["hi_J"])) for t in use]
    slow = []
    for t in use:
        b = archive[t]["xs_240"]["need"]["by_step16s_rule_from_the_archives_runs"]
        slow.append((float(b["lo_J"]), float(b["hi_J"])))
    fp, fs = fit(pulse), fit(slow)
    both = fp["status"] in HAS and fs["status"] in HAS
    return {"tests": use, "pulse": fp, "over_240_s": fs,
            "median_higher_by": math.exp(fs["mu"] - fp["mu"]) - 1.0 if both else None,
            "spread_ratio": fs["sigma"] / fp["sigma"] if both and fp["sigma"] > 0.0 else None}


def curve_at(mu, sigma, energies):
    """P(D >= E), energy by energy."""
    return [p_exceed(mu, sigma, E) for E in energies]


def np_curve_at(cells, mass, energies):
    """The curve of the estimate that assumes no family (D223 (6)): at E, the mass of the cells whose value lies at or
    above E; a cell's value is its middle in the logarithm, its upper end where it starts at zero and its lower end
    where it has no upper end (D223 (4))."""
    val = [b if a <= 0.0 else a if b == INF else math.sqrt(a * b) for a, b in cells]
    return [sum(m for v, m in zip(val, mass) if v >= E) for E in energies]


def band_of(curves):
    """The 2.5 and 97.5 percentiles of the curves, energy by energy, as (lower, upper)."""
    cols = list(zip(*curves))
    return [percentile(c, LEVELS[0]) for c in cols], [percentile(c, LEVELS[1]) for c in cols]


def combined_b(Ds):
    """Item 1's one rule: the 2.5 % and 97.5 % points of the equal-weight mixture of the confidence curves of the
    joint draws with an estimate, the lowest x at which their mean reaches each level. Ds: (statements, estimate)."""
    if not Ds:
        return None
    Ds = [(_informative(S), e) for S, e in Ds]
    cm = [(lambda x, S=S, e=e: conf_mu(S, e, x)) for S, e in Ds]
    cs = [(lambda x, S=S, e=e: conf_sigma(S, e, x)) for S, e in Ds]
    mu = [mixture_quantile(cm, q / 100.0, MU_LO, MU_HI) for q in LEVELS]
    sg = [mixture_quantile(cs, q / 100.0, 0.0, SIGMA_MAX) for q in LEVELS]
    return {"mu": mu, "median_J": [math.exp(x) for x in mu], "sigma": sg, "draws": len(Ds)}


def replicate_at(S, est, u, v):
    """One replicate of item 2 (D223 (6)) as (mu_b, sigma_b): sigma_b the lowest spread at which the draw's confidence
    curve of sigma reaches u; mu_b the lowest mu at which its curve of mu at that spread reaches v, the curve being
    Phi of the signed root of twice the fall of the log-likelihood at that spread from its largest value over mu. At
    sigma_b = 0 the curve of mu is read at the lowest spread the profile uses."""
    S = _informative(S)
    sg = mixture_quantile([lambda x: conf_sigma(S, est, x)], u, 0.0, SIGMA_MAX)
    at = max(sg, SIGMA_MIN)
    m0, top, _ = _profile_sigma(S, at)

    def curve(x):
        r = math.sqrt(2.0 * max(top - loglik(S, x, at), 0.0))
        return _phi(r if x >= m0 else -r)
    return mixture_quantile([curve], v, MU_LO, MU_HI), sg


def item2_b(have, M, S, reps=None):
    """Item 2: the curve at the central values mu* = ln M and sigma* = S; the inputs' band, the percentiles of the
    joint draws' own fitted curves; the curve that assumes no family, the median over the joint draws; and, from the
    replicates (mu_b, sigma_b) where they are given, the band."""
    out = {"energies_J": list(ENERGIES_J), "curve": None, "inputs_band": None, "np_curve": None, "band": None,
           "draws": len(have)}
    if not have:
        return out
    out["curve"] = curve_at(math.log(M), S, ENERGIES_J)
    out["inputs_band"] = list(band_of([curve_at(e["mu"], e["sigma"], ENERGIES_J) for e in have]))
    nps = [np_curve_at(e["np"][0], e["np"][1], ENERGIES_J) for e in have]
    out["np_curve"] = [percentile(c, 50) for c in zip(*nps)]
    if reps:
        out["band"] = list(band_of([curve_at(m, s, ENERGIES_J) for m, s in reps]))
        out["replicates"] = len(reps)
    return out


def item3_b(loos, ins, y, tests):
    """Item 3 over the joint draws (D223 (7)): a test's probability is its mean over the draws that give one; the
    sixteen are scored beside the comparator; the in-sample count is averaged over the draws with an estimate at
    which every test has a threshold."""
    p, used = [], []
    for t in tests:
        v = [x[t] for x in loos if x[t] is not None]
        used.append(len(v))
        p.append(sum(v) / len(v) if v else None)
    comp = comparator(y)
    out = {"tests": list(tests), "outcomes": [bool(v) for v in y], "p": p, "draws_used": used, "draws": len(loos),
           "comparator_p": comp, "comparator": scores(comp, y), "observed": sum(bool(v) for v in y),
           "loo": None, "difference_log": None}
    if all(q is not None for q in p):
        out["loo"] = scores(p, y)
        out["difference_log"] = out["loo"]["log"] - out["comparator"]["log"]
    full = [x[0] for x in ins if x is not None and x[1] == len(tests)]
    out.update(in_sample_expected=sum(full) / len(full) if full else None, in_sample_draws=len(full),
               in_sample_left_out=[k for k, x in enumerate(ins) if x is not None and x[1] != len(tests)])
    return out


def item4_b(Es, inputs, lnh):
    """Item 4 over the completed joint draws (D223 (8)): a draw enters where no test of it is left out and it has an
    estimate or is contradicted; the weights as registered, and the raw likelihood's beside them."""
    n = len(Es)
    enter = [k for k, e in enumerate(Es) if not e["left_out"] and e["status"] in HAS + ("contradicted",)]

    def logs(key):
        return [None if Es[k]["status"] == "contradicted" else Es[k][key] for k in enter]
    out = {"completed": n, "entered": len(enter),
           "contradicted": sum(Es[k]["status"] == "contradicted" for k in enter),
           "left_out": [k for k, e in enumerate(Es) if e["left_out"]],
           "without_a_maximum": [k for k, e in enumerate(Es)
                                 if not e["left_out"] and e["status"] not in HAS + ("contradicted",)]}
    out.update(weighted(logs("log_weight"), enter, n, inputs, lnh))
    out["raw"] = weighted(logs("loglik"), enter, n, inputs, lnh)
    return out


def part_b(P, tests, n, ejected, ratios, inputs, lnh, reps=None):
    """Part B over the first n joint draws. P: (joint draw, test) -> the replayed search; ejected: test -> its fitted
    ejected energy; ratios: test -> its ratio of Part A item 2 or None; inputs and lnh: the draws' inputs and the
    logarithm of each test's contact over the n draws; reps: item 2's replicates (mu_b, sigma_b), where given."""
    sc = scales_of(ejected, ratios, tests)
    rows = []
    for i in range(n):
        Pi = {t: P[(i, t)] for t in tests}
        st = statements_at(Pi, tests)
        est = estimate(st)
        rows.append({"i": i, "st": st, "est": est, "loo": loo_at(Pi, tests),
                     "in_sample": in_sample_at(Pi, tests, est), "sens": sensitivities_at(Pi, tests, sc)})
    Es = [r["est"] for r in rows]
    have = [r for r in rows if r["est"]["status"] in HAS]
    i1 = item1_b(Es)
    out = {"n": n, "tests": list(tests), "scales": sc, "draws": rows, "item1": i1,
           "combined": combined_b([(r["st"]["S"], r["est"]) for r in have]),
           "item2": item2_b([r["est"] for r in have], i1["median_J"], i1["sigma"], reps),
           "item3": item3_b([r["loo"] for r in rows], [r["in_sample"] for r in rows],
                            [P[(0, t)]["propagated"] for t in tests] if n else [], tests),
           "item4": item4_b(Es, inputs, lnh),
           "item5": item5_b([r["sens"] for r in rows], i1["median_J"], i1["sigma"], sc["ejected_median_J"])}
    out["item5"]["h"] = sensitivity_h([r["est"]["mu"] for r in have],
                                      [[lnh[t][r["i"]] for t in tests] for r in have])
    return out


# --------------------------------------------------------------------------------------------- reading the records
def read_jsonl(path):
    """The records of a file of one JSON object a line; an empty line is passed over."""
    out = []
    with open(path) as f:
        for line in f:
            if line.strip():
                out.append(json.loads(line))
    return out


def files_of(folder, start):
    """The folder's files whose names begin with `start` and end in .jsonl, in the names' order."""
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, x) for x in sorted(os.listdir(folder)) if x.startswith(start) and x.endswith(".jsonl")]


def _same(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= 1.0e-9 * max(1.0, abs(float(a)), abs(float(b)))


def replayed(rec):
    """A search record read again from its own runs: the replay with "propagated", and in "faults" every place where
    the record's own endings or brackets are not the replay's."""
    r = replay(rec["runs"], rec["t_m_s"], rec["E_e_J"])
    r["propagated"] = bool(rec["propagated"])
    faults, thr = r["faults"], rec["threshold"]
    if thr["status"] != r["threshold"]["status"]:
        faults.append("the record's threshold ended %r, the replay's %r" % (thr["status"], r["threshold"]["status"]))
    elif thr["status"] in ("bracket", "zero") and not (_same(thr["lo_J"], r["threshold"]["lo_J"])
                                                       and _same(thr["hi_J"], r["threshold"]["hi_J"])):
        faults.append("the record's threshold bracket is not the replay's")
    if (rec["need"] is None) != (r["need"] is None) or r["propagated"] != (rec["t_m_s"] is not None):
        faults.append("the record's need does not go with its propagation")
    elif rec["need"] is not None:
        a, b = rec["need"], r["need"]
        if a["status"] != b["status"]:
            faults.append("the record's need ended %r, the replay's %r" % (a["status"], b["status"]))
        elif a["status"] == "bracket" and not (_same(a["lo_J"], b["lo_J"]) and _same(a["hi_J"], b["hi_J"])
                                               and bool(a["at_threshold"]) == b["at_threshold"]):
            faults.append("the record's need bracket is not the replay's")
    return r


def nominal_of(res):
    """Part A0's sixteen searches at the nominal draw, replayed: (test -> search, faults)."""
    out, faults = {}, []
    for path in files_of(os.path.join(res, "stage18_runs", "a0"), "srch_"):
        for rec in read_jsonl(path):
            if rec.get("i") != "nominal":
                continue
            if rec["test"] in out:
                faults.append("%s: recorded twice at the nominal draw" % rec["test"])
                continue
            out[rec["test"]] = replayed(rec)
            faults += ["%s at the nominal draw: %s" % (rec["test"], x) for x in out[rec["test"]]["faults"]]
    return out, faults


def archive_of(res):
    """The table of what the archive holds for the sixteen tests (Part A0; results/stage18_records.json)."""
    with open(os.path.join(res, "stage18_records.json")) as f:
        return json.load(f)["tests"]


# ---------------------------------------------------------------------------------------------------------------
# Part C: whose uncertainty the probability of propagation is (predictions, Part C; D221 (9); D225 (6)). EX is
# Stage 17's recorded threshold in its five samples; D is log-normal at mu* and sigma*, independent of K, R and C.
# ---------------------------------------------------------------------------------------------------------------
PAIR_TESTS = ("M50_PT_Exp4", "M50_ST_Exp3")
SAMPLES_C = ("A", "B", "AK", "AR", "AC")                  # A, B, and A with one group's columns from B
GROUPS_C = ("K", "R", "C")
REACHES_C = (("within_1_kJ", 1000.0, False), ("within_2_kJ", 2000.0, False), ("within_a_factor_of_1.5", 1.5, True))
T_SPAN, T_STEP, GL_N = 10.0, 0.25, 8                      # this code's quadrature of item 4 (D228)


def _is_number(v):
    return v is not None and not math.isnan(v) and not math.isinf(v)


def _mean(v):
    return sum(v) / len(v)


def shares_of(yA, yB, yABs):
    """Stage 17's estimator (D198 (1), D199 (1)). First-order: the mean of (f(B) - f0)(f(A_B) - f(A)) over the
    variance, f0 the mean of every output of the samples. Total: the mean of (f(A) - f(A_B))^2 over twice the
    variance. The variance is over the outputs of A and B together, with the divisor 2n - 1. Nothing is clipped. A
    row without a number in any one sample is left out of them all and counted."""
    every = [yA, yB] + list(yABs)
    rows = [k for k in range(len(yA)) if all(_is_number(s[k]) for s in every)]
    out = {"used": len(rows), "left_out": len(yA) - len(rows), "mean": None, "variance": None,
           "first_order": [None] * len(yABs), "total": [None] * len(yABs)}
    if len(rows) < 1:
        return out
    a, b = [yA[k] for k in rows], [yB[k] for k in rows]
    f0 = _mean([s[k] for s in every for k in rows])
    m = _mean(a + b)
    out["mean"] = f0
    if 2 * len(rows) - 1 < 1:
        return out
    var = sum((v - m) ** 2 for v in a + b) / (2 * len(rows) - 1)
    out["variance"] = var
    if var <= 0.0:
        return out
    for j, s in enumerate(yABs):
        ab = [s[k] for k in rows]
        out["first_order"][j] = _mean([(q - f0) * (w - p) for p, q, w in zip(a, b, ab)]) / var
        out["total"][j] = _mean([(p - w) ** 2 for p, w in zip(a, ab)]) / (2.0 * var)
    return out


def _ln_or_none(e):
    return math.log(e) if (_is_number(e) and e > 0.0) else None


def margin_c(A, B, ABs, sigma):
    """Item 2. The margin ln D - ln EX has the variance sigma^2 + V, V the variance of ln EX over the pool; D's
    share is sigma^2 / (sigma^2 + V), first-order and total alike; a group's are Stage 17's estimator on ln EX
    times V / (sigma^2 + V). A row with a threshold of zero, above or failed in any sample is left out."""
    s = shares_of([_ln_or_none(e) for e in A], [_ln_or_none(e) for e in B],
                  [[_ln_or_none(e) for e in ab] for ab in ABs])
    V = s["variance"]
    out = {"rows_used": s["used"], "rows_left_out": s["left_out"], "variance_of_ln_EX": V,
           "first_order_of_ln_EX": s["first_order"], "total_of_ln_EX": s["total"],
           "share_of_D": None, "first_order": [None] * len(ABs), "total": [None] * len(ABs)}
    if V is None or sigma * sigma + V <= 0.0:
        return out
    rest = V / (sigma * sigma + V)
    out["share_of_D"] = sigma * sigma / (sigma * sigma + V)
    out["first_order"] = [None if v is None else v * rest for v in s["first_order"]]
    out["total"] = [None if v is None else v * rest for v in s["total"]]
    return out


def _not_failed(A, B, ABs):
    every = [A, B] + list(ABs)
    return [k for k in range(len(A)) if all(s[k] is not None and not math.isnan(s[k]) for s in every)]


def outcome_c(A, B, ABs, mu, sigma):
    """Item 3. The outcome is the indicator that D >= EX, with the variance P (1 - P), P the mean over the pool of A
    and B of g = P(D >= EX). A group's first-order share is Stage 17's estimator's numerator on g over that
    variance; its total share half the mean over the rows of |g(A) - g(A_B)|, over the variance. D's first-order
    share is the variance over D of the mean indicator over the pool, which is the mean over the pairs of pool
    draws of the smaller g, less P^2; its total share the mean of g (1 - g). A failed row is left out and counted."""
    rows = _not_failed(A, B, ABs)
    out = {"rows_used": len(rows), "rows_left_out": len(A) - len(rows), "P": None, "D_first_order": None,
           "D_total": None, "first_order": [None] * len(ABs), "total": [None] * len(ABs)}
    if not rows:
        return out
    g = lambda s: [p_exceed(mu, sigma, s[k]) for k in rows]
    ga, gb, gab = g(A), g(B), [g(ab) for ab in ABs]
    pool = ga + gb
    P = _mean(pool)
    out["P"] = P
    var = P * (1.0 - P)
    if var <= 0.0:
        return out
    f0 = _mean(pool + [v for s in gab for v in s])
    for j, s in enumerate(gab):
        out["first_order"][j] = _mean([(q - f0) * (w - p) for p, q, w in zip(ga, gb, s)]) / var
        out["total"][j] = 0.5 * _mean([abs(p - w) for p, w in zip(ga, s)]) / var
    N = len(pool)
    srt = sorted(pool)                                  # the k-th smallest is the smaller of 2 (N - k) + 1 pairs
    pairs = sum(v * (2 * (N - k) - 1) for k, v in enumerate(srt)) / float(N * N)
    out["D_first_order"] = (pairs - P * P) / var
    out["D_total"] = _mean([v * (1.0 - v) for v in pool]) / var
    return out


def _gauss(n):
    """The nodes and weights of Gauss-Legendre quadrature on -1 to 1, by Newton's method on Legendre's polynomial."""
    def poly(x):
        p0, p1 = 1.0, x
        for j in range(2, n + 1):
            p0, p1 = p1, ((2 * j - 1) * x * p1 - (j - 1) * p0) / j
        return p1, n * (x * p1 - p0) / (x * x - 1.0)
    xs, ws = [], []
    for k in range(1, n + 1):
        x = math.cos(math.pi * (k - 0.25) / (n + 0.5))
        for _ in range(100):
            p, dp = poly(x)
            step = p / dp
            x -= step
            if abs(step) < 1.0e-15:
                break
        dp = poly(x)[1]
        xs.append(x)
        ws.append(2.0 / ((1.0 - x * x) * dp * dp))
    return xs, ws


def _count(srt, x, strictly):
    """How many of the sorted numbers lie below x (strictly) or at or below it."""
    lo, hi = 0, len(srt)
    while lo < hi:
        mid = (lo + hi) // 2
        if srt[mid] < x or (not strictly and srt[mid] == x):
            lo = mid + 1
        else:
            hi = mid
    return lo


def left_c(pool, mu, sigma, reach, factor):
    """Item 4: the share of the outcome's variance left when D is known to within a reach, the mean over the
    readings of q (1 - q) over P (1 - P). A reading lies evenly within the reach of D (in joules, or in the
    logarithm for a factor), so readings have the density a / (2 r), a the probability that D lies within the reach
    of the reading; given the reading D has its distribution cut to the reach, and q = b / a, b the mean over the
    pool of the probability that D lies within the reach and at or above the threshold. So the share is the
    integral of b (1 - b / a) over the readings, over 2 r P (1 - P). The integrand has a corner wherever an end of
    the reach passes a threshold; the integral is taken by Gauss-Legendre quadrature between the corners and
    between the points at which an end of the reach passes exp(mu + sigma t), t from -10 to 10 in steps of 0.25.
    With no spread a reading tells nothing new and all is left; None where the outcome has no variance."""
    pool = [e for e in pool if e is not None and not math.isnan(e)]
    P = _mean([p_exceed(mu, sigma, e) for e in pool])
    var = P * (1.0 - P)
    if var <= 0.0:
        return None
    if sigma <= 0.0:
        return 1.0
    phi = lambda z: 0.5 * math.erfc(-z / _SQRT2)
    inner = [e for e in pool if 0.0 < e < INF]
    c = sorted([0.0 if e <= 0.0 else (1.0 if math.isinf(e) else phi((math.log(e) - mu) / sigma)) for e in pool])
    C = [0.0]
    for v in c:
        C.append(C[-1] + v)
    grid = [mu + sigma * (-T_SPAN + T_STEP * k) for k in range(int(round(2.0 * T_SPAN / T_STEP)) + 1)]
    if factor:
        r = math.log(reach)
        ends = lambda x: (phi((x - r - mu) / sigma), phi((x + r - mu) / sigma))
        marks = [math.log(e) for e in inner] + grid
    else:
        r = float(reach)
        cdf = lambda d: phi((math.log(d) - mu) / sigma) if d > 0.0 else 0.0
        ends = lambda m: (cdf(m - r), cdf(m + r))
        marks = [e for e in inner] + [math.exp(t) for t in grid]
    cuts = sorted(set([m - r for m in marks] + [m + r for m in marks]))
    xs, ws = _gauss(GL_N)
    n, total = len(c), 0.0
    for lo, hi in zip(cuts, cuts[1:]):
        half, mid = 0.5 * (hi - lo), 0.5 * (hi + lo)
        if half <= 0.0:
            continue
        for x, w in zip(xs, ws):
            f_lo, f_hi = ends(mid + half * x)
            a = f_hi - f_lo
            if a <= 0.0:
                continue
            n_lo, n_hi = _count(c, f_lo, False), _count(c, f_hi, True)
            b = (n_lo * a + (n_hi - n_lo) * f_hi - (C[n_hi] - C[n_lo])) / n
            total += w * half * b * (1.0 - b / a)
    return total / (2.0 * r) / var


def _sd(v):
    if len(v) < 2:
        return None
    m = _mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def dependence_c(mu, ex):
    """Beside the independence (D225 (6)): over the joint draws with an estimate (mu not None) whose search of the
    test did not fail (threshold not None), Spearman's rank correlation of mu_j with the threshold, zero lowest and
    above highest; the standard deviations over those of them with a bracket, with the divisor n - 1."""
    both = [(m, e) for m, e in zip(mu, ex) if m is not None and e is not None]
    br = [(m, math.log(e)) for m, e in both if 0.0 < e < INF]
    return {"draws": len(both), "rho": spearman([m for m, _ in both], [e for _, e in both]),
            "with_a_bracket": len(br), "sd_of_mu_less_ln_EX": _sd([m - l for m, l in br]),
            "sd_of_ln_EX": _sd([l for _, l in br]), "sd_of_mu": _sd([m for m, _ in br])}


def pair_c(S, mu, sigma):
    """A pair's items 1 to 4 at one (mu, sigma): S holds the five samples' thresholds of the test, row by row."""
    A, B, ABs = S["A"], S["B"], [S["A" + g] for g in GROUPS_C]
    out = {"margin": margin_c(A, B, ABs, sigma), "outcome": outcome_c(A, B, ABs, mu, sigma)}
    out["P"] = out["outcome"]["P"]
    rows = _not_failed(A, B, ABs)
    pool = [A[k] for k in rows] + [B[k] for k in rows]
    out["left"] = {name: (left_c(pool, mu, sigma, reach, factor) if pool else None)
                   for name, reach, factor in REACHES_C}
    return out


# ---- Part D: the cheap sources (predictions, Part D and P8 to P10; D225 (2), (4), (7) to (12)) ----

MODELS_D = ("E1", "E1c")
SAMPLES_POOL = ("A", "B")                                 # the pool: A's rows, then B's (Stage 17's Part B)
LEVELS_D = ((1, 100), (5, 100), (50, 100))                # the quantiles' levels as whole fractions
PLAN_COSTS = {"E1": 9.67, "E1c": 7.68}                    # s of one threshold in M50_PT_Exp4 (D215 (4), D225 (11))
E3_COST = 4071.98                                         # s of one threshold of E3 (Stage 17)
POPULATION, N0, R_MIN = 50000, 15, 3                      # D225 (11), D202 (2)
BUDGETS_H = (50, 100, 200)
REPS_PLAN = 200
PLANS_D = ("brute", "E1|all", "E1|half", "E1c|all", "E1c|half")
ALLOWED_SE = 2.4                                          # D225 (12) (a)
SEARCHES_D = 5000


def same_draw(a, b):
    """Two draws compared by value (D207 (2)): the same names, the kinetic columns equal, every other value within
    a relative 1e-12."""
    if not isinstance(a, dict) or not isinstance(b, dict) or set(a) != set(b):
        return False
    for k in a:
        if k == "kin":
            if list(a[k]) != list(b[k]):
                return False
        elif abs(float(a[k]) - float(b[k])) > 1.0e-12 * max(abs(float(a[k])), abs(float(b[k]))):
            return False
    return True


def lines_of(folder, start):
    """Every record of the folder's files whose names begin with `start`, in the names' order."""
    out = []
    for path in files_of(folder, start):
        out.extend(read_jsonl(path))
    return out


def seconds_of(searches, runs, ratio=None):
    """The cost of a threshold as item 1 counts it (D225 (8)): the mean over the searches of each one's time, the
    sum over its runs in the run logs, found by model, test and the draw's key, of the run's time over its machine's
    ratio. A run of a search on a machine without a ratio is an error, and so is a search with no run in the logs; a
    search whose runs in the logs are not as many as it records is counted."""
    ratio = RATIO if ratio is None else ratio
    by = {}
    for r in runs:
        by.setdefault((r["model"], r["test"], r["draw_key"]), []).append(r)
    total, short = 0.0, 0
    for s in searches:
        mine = by.get((s["model"], s["test"], s["draw_key"]))
        if not mine:
            raise ValueError("no run in the logs for the search of %s in %s at %s" % (s["model"], s["test"],
                                                                                    s["draw_key"]))
        for r in mine:
            host = r["machine"]["host"]
            if host not in ratio:
                raise ValueError("a run on %r, a machine without a ratio" % (host,))
            total += float(r["out"]["wall_s"]) / ratio[host]
        if len(mine) != int(s["n_runs"]):
            short += 1
    return {"searches": len(searches), "mean_s": (total / len(searches) if searches else None), "not_as_many": short}


def ranks_d(x, y):
    """Spearman's rank correlation over the draws at which neither search failed, zero as 0 J (lowest) and above as
    infinite (highest); the others counted (D225 (9))."""
    both = [(p, q) for p, q in zip(x, y) if p is not None and q is not None]
    return {"draws": len(both), "left_out": len(x) - len(both),
            "rho": spearman([p for p, _ in both], [q for _, q in both])}


def _largest(first):
    if any(v is None for v in first):
        return None
    return GROUPS_C[max(range(len(first)), key=lambda k: (first[k], -k))]


def shares_d(S):
    """A cheap threshold's shares by Stage 17's estimator on the five samples (D225 (9)): a zero enters as 0 J, a
    row with a search above or failed in any sample is left out; the group scored is the one with the largest
    first-order share. Where a zero enters, the same with the zeros' rows left out stands beside."""
    A, B, ABs = S["A"], S["B"], [S["A" + g] for g in GROUPS_C]
    out = shares_of(A, B, ABs)
    out["largest_first_order"] = _largest(out["first_order"])
    every = [A, B] + ABs
    used = [k for k in range(len(A)) if all(_is_number(s[k]) for s in every)]
    zero = [k for k in used if any(s[k] == 0.0 for s in every)]
    out["zeros"] = len(zero)
    out["without_the_zeros"] = None
    if zero:
        keep = [k for k in range(len(A)) if k not in set(zero)]
        w = shares_of([A[k] for k in keep], [B[k] for k in keep], [[s[k] for k in keep] for s in ABs])
        w["largest_first_order"] = _largest(w["first_order"])
        w["left_out"] += len(zero)                       # the zeros' rows are left out of these shares too
        out["without_the_zeros"] = w
    return out


def pool_quantiles(cheap, ex):
    """The pool as item 3 takes it (D225 (10)): the draws at which both searches ended in a value, a zero as 0 J,
    the others counted; and its quantiles by Stage 17's rule, the k-th smallest EX with k = ceil(p M)."""
    keep = sorted(e for c, e in zip(cheap, ex) if _is_number(c) and _is_number(e))
    M = len(keep)
    q = [keep[max((num * M + den - 1) // den, 1) - 1] for num, den in LEVELS_D] if M else [None] * len(LEVELS_D)
    return {"M": M, "left_out": len(ex) - M, "q_J": q}


def _rmse_about(reps, level, target):
    if not reps:
        return None
    d = [r["q"][level] for r in reps]
    if any(not _is_number(v) for v in d):
        return None
    return math.sqrt(_mean([(v - target) ** 2 for v in d]))


def gain_d(reps, pool_q, size=150, level=1):
    """Item 3's gain from the recorded repetitions: the random way's root mean square error of the 5 % quantile
    about the pool's over the optimal proposal's, at N = 150. Not given by this code where a repetition's estimate
    is not a number or a way has no repetition."""
    rnd, opt = reps.get("random|%d" % size) or [], reps.get("optimal|%d" % size) or []
    a, b = _rmse_about(rnd, level, pool_q[level]), _rmse_about(opt, level, pool_q[level])
    return {"rmse_random_J": a, "rmse_optimal_J": b, "repetitions": [len(rnd), len(opt)],
            "gain": (a / b if a is not None and b else None)}


def _hundredths(seconds):
    h = int(round(float(seconds) * 100.0))
    if abs(float(seconds) * 100.0 - h) > 1.0e-6:
        raise ValueError("a cost or a budget that is not a whole number of hundredths of a second: %r" % (seconds,))
    return h


def _r_of(N):
    """r = round(N / 6), a half going to the even neighbour (D202 (2)); 0 where N is not positive."""
    if N <= 0:
        return 0
    q, rem = divmod(int(N), 6)
    return q + (1 if rem > 3 or (rem == 3 and q % 2 == 1) else 0)


def plan_counts(budget_h, cheap_cost, e3_cost=E3_COST, population=POPULATION, n0=N0):
    """What a budget buys (D202 (2), D225 (11)), counted in whole hundredths of a second. Brute force: runs of E3.
    "all": the cheap threshold at every draw of the population, E3 with what is left. "half": half the budget to
    each. Algorithm 2 uses N = the E3 runs less its n0 initial values, r = round(N / 6); a plan is computed only
    where r is at least 3 and the draws it chooses among hold N + n0."""
    B, cc, c3 = _hundredths(float(budget_h) * 3600.0), _hundredths(cheap_cost), _hundredths(e3_cost)
    n3 = B // c3
    out = {"brute": {"E3": n3, "computable": n3 >= 1}}
    n3 = max(B - population * cc, 0) // c3
    N = n3 - n0
    out["all"] = {"cheap": population, "E3": n3, "N": N, "r": _r_of(N),
                  "computable": _r_of(N) >= R_MIN and population >= N + n0}
    nx, n3 = (B // 2) // cc, (B // 2) // c3
    N = n3 - n0
    out["half"] = {"cheap": nx, "E3": n3, "N": N, "r": _r_of(N), "computable": _r_of(N) >= R_MIN and nx >= N + n0}
    return out


def _said(v):
    """A recorded number as it is compared between two lines: what is not a number says the same as any other."""
    return v if (isinstance(v, (int, float)) and _is_number(v)) else None


def plan_errors(lines, reps=REPS_PLAN, plans=PLANS_D):
    """Each plan's error at each budget from its recorded repetitions (D202 (6), D225 (11)): the root mean square of
    estimate less target over the repetitions whose estimate is a number, the others counted, and its standard error
    sd(d^2) / (2 rmse sqrt(n)) with the divisor n - 1 (D225 (12)); given only where every repetition is recorded. A
    line that repeats an earlier one and says the same is counted and passed over; one that says otherwise, a plan
    this code does not know and a repetition beyond the registered number are errors."""
    seen, repeated = {}, {}
    for r in lines:
        b, plan, k = int(round(float(r["budget_h"]))), r["plan"], int(r["k"])
        if plan not in plans:
            raise ValueError("a repetition of a plan that is not registered: %r" % (plan,))
        if not 0 <= k < reps:
            raise ValueError("repetition %d of %s at %d core-hours is beyond the %d registered" % (k, plan, b, reps))
        now = (_said(r.get("estimate_J")), _said(r.get("target_J")))
        if (b, plan, k) in seen:
            if seen[(b, plan, k)] != now:
                raise ValueError("repetition %d of %s at %d core-hours is recorded twice and differs" % (k, plan, b))
            repeated[(b, plan)] = repeated.get((b, plan), 0) + 1
            continue
        seen[(b, plan, k)] = now
    out = {}
    for (b, plan) in sorted(set((b, plan) for b, plan, _ in seen)):
        have = [seen[(b, plan, k)] for k in range(reps) if (b, plan, k) in seen]
        row = {"missing": reps - len(have), "repeated": repeated.get((b, plan), 0), "n_used": None,
               "n_not_finite": None, "rmse_J": None, "se_J": None}
        if row["missing"] == 0:
            if any(t is None for _, t in have):
                raise ValueError("a repetition of %s at %d core-hours without its target" % (plan, b))
            d2 = [(e - t) ** 2 for e, t in have if e is not None]
            row["n_used"], row["n_not_finite"] = len(d2), len(have) - len(d2)
            if d2:
                row["rmse_J"] = math.sqrt(_mean(d2))
                if len(d2) > 1 and row["rmse_J"] > 0.0:
                    row["se_J"] = _sd(d2) / (2.0 * row["rmse_J"] * math.sqrt(len(d2)))
        out[(b, plan)] = row
    return out


def agree_a(a, b, allowed=ALLOWED_SE):
    """The harness's statistical line (D225 (12) (a)): the two root mean square errors differ by at most `allowed`
    times the root of the sum of their squared standard errors. None where either is not there."""
    if any(x.get(k) is None for x in (a, b) for k in ("rmse_J", "se_J")):
        return None
    diff, most = a["rmse_J"] - b["rmse_J"], allowed * math.sqrt(a["se_J"] ** 2 + b["se_J"] ** 2)
    return {"difference_J": diff, "allowed_J": most, "agrees": abs(diff) <= most}


def stage17_records(res):
    """Stage 17's search records of EX (its model "section") for the two tests, by test, sample and row. A search
    recorded twice is an error."""
    seen = {}
    for rec in lines_of(os.path.join(res, "stage17_runs", "parta"), "thr_w"):
        if rec.get("model") != "section" or rec.get("test") not in PAIR_TESTS:
            continue
        key = (rec["test"], rec["sample"], int(rec["i"]))
        if key in seen:
            raise ValueError("Stage 17 recorded the search %r twice" % (key,))
        seen[key] = rec
    return seen


def stage17_ex(res, records=None):
    """Stage 17's recorded thresholds of EX in its five samples for the two tests, row by row: a bracket's midpoint,
    0 J at zero, infinite above, None where the search failed. A search that Stage 17 did not record is an error; a
    bracket whose recorded energy is not its midpoint is a fault."""
    seen = stage17_records(res) if records is None else records
    faults, out = [], {}
    for key in sorted(seen):
        if seen[key]["status"] == "bracket" and not _same(value_of(seen[key]), seen[key]["E_J"]):
            faults.append("%s %s %d: the recorded energy is not the bracket's midpoint" % key)
    for t in PAIR_TESTS:
        rows = [k[2] for k in seen if k[0] == t]
        if not rows:
            raise ValueError("Stage 17 recorded no search of %s" % t)
        n = max(rows) + 1
        out[t] = {}
        for s in SAMPLES_C:
            missing = [i for i in range(n) if (t, s, i) not in seen]
            if missing:
                raise ValueError("Stage 17 did not record %d searches of %s in sample %s" % (len(missing), t, s))
            out[t][s] = [value_of(seen[(t, s, i)]) for i in range(n)]
    extra = sorted(set(k[1] for k in seen) - set(SAMPLES_C))
    if extra:
        faults.append("samples that are not the design's: %s" % ", ".join(extra))
    return out, faults


def stage17_e3(res, records, test="M50_PT_Exp4"):
    """Stage 17's thresholds of E3 at the 150 random positions of its Part C, by the pool's position (A's rows,
    then B's): a value, or None where the search failed. A position recorded twice is an error; a record that is
    not at the pool's draw of its position is a fault."""
    n = 1 + max(k[2] for k in records if k[0] == test and k[1] == "A")
    out, faults = {}, []
    for rec in lines_of(os.path.join(res, "stage17_runs", "partc"), "thr_w"):
        if rec.get("model") != "resolved" or rec.get("test") != test or rec.get("chosen_by") != "C150":
            continue
        p = int(rec["pool"])
        if p in out:
            raise ValueError("Stage 17 recorded E3 at the pool's position %d twice" % p)
        unit = records.get((test, "A", p) if p < n else (test, "B", p - n))
        if unit is None or not same_draw(rec["draw"], unit["draw"]):
            faults.append("E3 at the pool's position %d is not at that position's draw" % p)
        out[p] = value_of(rec)
    return out, faults


def partd_of(res, s17):
    """Part D's searches by model, test, sample and row (D225 (2)). A line that repeats an earlier one and says the
    same (the ending, the bracket's two ends and the energy) is counted and passed over; one that says otherwise is
    an error. Each record must be at the draw of Stage 17's unit, compared by value; a unit Stage 17 did not have,
    and a model that is not one of the two, are errors."""
    said = lambda r: (r.get("status"), r.get("lo_J"), r.get("hi_J"), r.get("E_J"))
    recs, repeated, faults = {}, 0, []
    for rec in lines_of(os.path.join(res, "stage18_runs", "partd"), "srch_w"):
        if rec["model"] not in MODELS_D:
            raise ValueError("a search of %r, which is not a model of Part D" % (rec["model"],))
        unit, key = (rec["test"], rec["sample"], int(rec["i"])), (rec["model"], rec["test"], rec["sample"], int(rec["i"]))
        if unit not in s17:
            raise ValueError("a search at %r, a unit Stage 17 did not have" % (unit,))
        if not same_draw(rec["draw"], s17[unit]["draw"]):
            raise ValueError("the search %r is not at the draw of Stage 17's unit" % (key,))
        if key in recs:
            if said(recs[key]) != said(rec):
                raise ValueError("the search %r is recorded twice and differs" % (key,))
            repeated += 1
            continue
        recs[key] = rec
    values, endings = {}, {}
    for key in sorted(recs):
        rec = recs[key]
        v = value_of(rec)
        if rec["status"] == "bracket" and not _same(v, rec.get("E_J")):
            faults.append("%s %s %s %d: the recorded energy is not the bracket's midpoint" % key)
        values.setdefault(key[:3], {})[key[3]] = v
        e = endings.setdefault(key[:2], {})
        e[rec["status"]] = e.get(rec["status"], 0) + 1
    return {"searches": len(recs), "repeated": repeated, "records": recs, "values": values, "endings": endings,
            "faults": faults}


def counts_d(D, expected=SEARCHES_D):
    """P10's counts of Part D (D225 (4)): the searches that failed, and those that ended without a bracket as a
    fraction of the registered number, given only where all are recorded; the fraction of the recorded beside."""
    n = D["searches"]
    failed = sum(e.get("failed", 0) for e in D["endings"].values())
    without = sum(c for e in D["endings"].values() for s, c in e.items() if s != "bracket")
    return {"searches_expected": expected, "searches": n, "failed": failed, "without_a_bracket": without,
            "fraction_without_a_bracket": (without / expected if n == expected else None),
            "fraction_of_the_recorded_without_a_bracket": (without / n if n else None)}


# ---------------------------------------------------------------------------------------------------------------
# The 26 verdicts, by the predictions' own pass rules (predictions_stage18.md, P1 to P11) and the rule for a part
# that is not there (D225 (3), (4), (12), (13)). Each takes its statistics and gives its parts and its verdict:
# True (holds), False (does not hold), None (not scored).
# ---------------------------------------------------------------------------------------------------------------
VERDICTS = ("P1", "P1b", "P1c", "P2", "P3", "P4", "P5a", "P5b", "P5c", "P5d", "P5e", "P5f", "P5g", "P5h", "P5i",
            "P6", "P6b", "P6c", "P7", "P8a", "P8b", "P8c", "P8d", "P9", "P10", "P11")
P2_FIVE = ("M50_PP_Exp1", "M50_PP_Exp2", "M50_SP_Exp1", "M50_SP_Exp2", "M50_SP_Exp3")
EJECTED_REGISTERED_J = 140280.0                           # P5 (e)'s own figure, 140.28 kJ (D228)
CHEAP_PLANS = ("E1|all", "E1|half", "E1c|all", "E1c|half")


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def part_of(x, rule):
    """One part of a verdict (D225 (3)): its rule where the statistic is a number, not there otherwise."""
    return bool(rule(x)) if _number(x) else None


def pair_of(x, y, rule):
    return bool(rule(x, y)) if _number(x) and _number(y) else None


def _within(lo, hi):
    return lambda x: lo <= x <= hi


def all_of(parts):
    """A rule that asks all its parts (D225 (3)): it fails where a part that is there fails, holds where every part
    is there and holds, and is not scored otherwise."""
    parts = list(parts)
    if any(p is False for p in parts):
        return False
    return True if parts and all(p is True for p in parts) else None


def k_of(parts, k):
    """A rule that asks k of its parts (P8 (d), D225 (3)): it holds where k that are there hold, fails where fewer
    than k can, and is not scored otherwise."""
    parts = list(parts)
    yes, unknown = sum(1 for p in parts if p is True), sum(1 for p in parts if p is None)
    if yes >= k:
        return True
    return False if yes + unknown < k else None


def p9_parts(s):
    """P9's four parts and what is reported beside (D225 (11), (12)). (i) is from the counts alone. (ii) to (iv)
    wait on the harness: they are not there unless it repeats Stage 17's brute force to the last digit and the
    statistical line has been run. A plan that cannot be computed has no error to ask for."""
    parts, beside = {"i": None, "ii": None, "iii": None, "iv": None}, {}
    if s is None:
        return parts, beside
    comp, over = s.get("computable") or {}, s.get("over_brute") or {}
    at50 = [comp.get("50|" + p) for p in CHEAP_PLANS]
    parts["i"] = False if any(c is True for c in at50) else (True if all(c is False for c in at50) else None)
    R = s.get("brute_force_repeats_stage_17") or {}
    if R.get("to_the_last_digit_on_its_stream") is not True or R.get("within_the_repetitions_spread") is None:
        return parts, beside

    def known(keys):
        got, missing = [], False
        for k in keys:
            if comp.get(k) is False:
                continue
            if comp.get(k) is True and _number(over.get(k)):
                got.append((k, over[k]))
            else:
                missing = True
        return got, missing

    got, missing = known(["100|" + p for p in CHEAP_PLANS])
    parts["ii"] = False if any(r < 0.90 for _, r in got) else (None if missing else True)
    got, missing = known(["200|E1c|all", "200|E1c|half"])
    if got and not missing:
        k, best = min(got, key=lambda kr: kr[1])
        parts["iii"] = 0.80 <= best <= 1.10
        beside = {"E1c_better_plan_at_200_over_brute": best, "E1c_better_plan_at_200": k.split("|", 1)[1],
                  "below_brute_force": best < 1.0}
    elif any(r < 0.80 for _, r in got):
        parts["iii"] = False
    got, missing = known(["%d|E1|%s" % (b, w) for b in (100, 200) for w in ("all", "half")])
    parts["iv"] = False if any(r <= 1.0 for _, r in got) else (None if missing else True)
    return parts, beside


def p10_parts(s):
    """P10's five counts (D225 (4)). A failed search among those recorded decides the first whatever is not yet
    recorded; with none failed it is there only where Part A is read and all of Part D's searches are recorded."""
    f, a, d = s.get("failed") or {}, s.get("part_a"), s.get("part_d") or {}
    fa, fd = f.get("part_a"), f.get("part_d")
    if (fa if _number(fa) else 0) + (fd if _number(fd) else 0) > 0:
        none = False
    elif a is not None and _number(fa) and _number(fd) and _number(d.get("searches")) \
            and d.get("searches") == d.get("searches_expected"):
        none = True
    else:
        none = None
    a = a or {}
    return {"no_search_fails": none,
            "part_a_thresholds": part_of(a.get("fraction_without_a_thresholds_bracket"), lambda x: x <= 0.01),
            "part_a_needs": part_of(a.get("fraction_without_a_needs_bracket"), lambda x: x <= 0.05),
            "contradicted_draws": part_of(s.get("contradicted_draws"), lambda x: x <= 2),
            "part_d": part_of(d.get("fraction_without_a_bracket"), lambda x: x <= 0.01)}


def verdicts(st):
    """The 26 verdicts from their statistics, st[name] holding each prediction's statistics under the scorecard's
    own names. Every range is the predictions' text: 'between', 'at most', 'at least', 'within' and 'no more than'
    take their ends in, 'exceeds', 'below', 'less than', 'more than' and 'higher than' do not (D225 (3))."""
    PT, ST = PAIR_TESTS
    V = {}

    def put(name, statistics, parts, holds=None, beside=None):
        e = {"statistics": statistics, "parts": parts, "holds": all_of(parts.values()) if holds is None else holds[0]}
        if beside is not None:
            e["beside"] = beside
        V[name] = e

    s = st["P1"]
    M = s.get("median_J")
    put("P1", dict(s), {"median": part_of(M, _within(4600.0, 6600.0)),
                        "sigma": part_of(s.get("sigma"), _within(0.18, 0.45))})
    s = st["P1b"]
    r, w = s.get("ratio_of_ends") or {}, s.get("width_of_sigma") or {}
    put("P1b", dict(s), {"median": pair_of(r.get("inputs"), r.get("tests"), lambda a, b: a > b),
                         "sigma": pair_of(w.get("tests"), w.get("inputs"), lambda a, b: a > b)})
    s = st["P1c"]
    put("P1c", dict(s), {"np_median_over_M": part_of(s.get("np_median_over_M"), _within(0.85, 1.20))})
    s = st["P2"]
    rules = {t: (lambda x: x <= 0.05) for t in P2_FIVE}
    rules["M50_PP_Exp4"] = lambda x: x <= 0.25
    rules["M50_ST_Exp4"] = _within(0.03, 0.40)
    put("P2", {t: s.get(t) for t in rules}, {t: part_of(s.get(t), rules[t]) for t in rules},
        beside={t: s.get(t) for t in PAIR_TESTS})
    s = st["P3"]
    put("P3", dict(s), {"difference_log": part_of(s.get("difference_log"), lambda x: x <= 0.1)})
    s = st["P4"]
    moves = s.get("moves") or {}
    parts = {"ess_fraction": part_of(s.get("ess_fraction"), _within(0.20, 0.90))}
    for name in ("T_ign_C", "k_r", "k_z", "c_roll"):
        parts[name] = part_of(moves.get(name), lambda x: abs(x) <= 0.5)
    put("P4", dict(s), parts)
    for name, key, rule in (("P5a", "move", _within(0.0, 0.10)), ("P5b", "move", _within(0.03, 0.18)),
                            ("P5d", "move", _within(-0.02, 0.05)), ("P5f", "move", lambda x: abs(x) <= 0.03),
                            ("P5g", "parallel_over_series", _within(0.95, 1.45)),
                            ("P5h", "move", _within(-0.12, 0.0))):
        s = st[name]
        put(name, dict(s), {key: part_of(s.get(key), rule)})
    s = st["P5c"]
    put("P5c", dict(s), {"move": part_of(s.get("move"), _within(-0.10, 0.02)),
                         "fall_of_sigma": part_of(s.get("fall_of_sigma"), lambda x: x > 0.15)})
    s = st["P5e"]
    put("P5e", dict(s), {"spread": part_of(s.get("sigma_over_S"), lambda x: x >= 1.5),
                         "median": pair_of(s.get("median_share"), M,
                                           lambda a, b: abs(a * EJECTED_REGISTERED_J / b - 1.0) <= 0.20)})
    s = st["P5i"]
    put("P5i", dict(s), {"median": part_of(s.get("median_higher_by"), _within(0.05, 0.25)),
                         "spread": part_of(s.get("spread_ratio"), lambda x: x >= 1.4)})
    for name, rules in (("P6", {PT: lambda x: x > 0.5, ST: lambda x: x > 0.5}),
                        ("P6b", {PT: _within(0.08, 0.50), ST: _within(0.005, 0.20)}),
                        ("P6c", {PT: lambda x: x >= 0.5, ST: lambda x: x >= 0.5}),
                        ("P7", {PT: _within(0.35, 0.75), ST: _within(0.35, 0.85)})):
        s = st[name]
        put(name, {t: s.get(t) for t in PAIR_TESTS}, {t: part_of(s.get(t), rules[t]) for t in PAIR_TESTS})
    keys = ["%s|%s" % (m, t) for m in MODELS_D for t in PAIR_TESTS]
    s, whole = st["P8a"], st.get("P8a_pool_whole") or {}
    put("P8a", {k: s.get(k) for k in keys}, {k: None if whole.get(k) is False else part_of(s.get(k), lambda x: x < 0.05)
                                             for k in keys})
    s = st["P8b"]
    bar = {"E1": 0.80, "E1c": 0.90}
    put("P8b", {k: s.get(k) for k in keys},
        {k: part_of(s.get(k), lambda x, b=bar[k.split("|")[0]]: x >= b) for k in keys})
    s = st["P8c"]
    put("P8c", {k: s.get(k) for k in keys},
        {k: ((s.get(k) == "R") if s.get(k) in GROUPS_C else None) for k in keys})
    s = st["P8d"]
    parts = {k: part_of(s.get(k), lambda x: x < 1.0) for k in keys}
    put("P8d", {k: s.get(k) for k in keys}, parts, holds=(k_of(parts.values(), 3),),
        beside={"gains_below_one": sum(1 for p in parts.values() if p is True)})
    s = st.get("P9")
    parts, beside = p9_parts(s)
    put("P9", dict(s) if s is not None else {}, parts, beside=beside or None)
    s = st["P10"]
    put("P10", dict(s), p10_parts(s))
    s = st["P11"]
    put("P11", dict(s), {"in_sample_expected": part_of(s.get("in_sample_expected"), _within(5.5, 8.5))})
    return {name: V[name] for name in VERDICTS}


def registry_label(name):
    """'P5a' is the registry's 'P5(a)' and 'P8a' its 'P8(a)'; 'P1b', 'P1c', 'P6b' and 'P6c' keep their names."""
    return "%s(%s)" % (name[:2], name[2]) if name[:2] in ("P5", "P8") and len(name) == 3 else name


def registry_words(V):
    """The registry's verdict word for each of the 26 rows, in its order (D225 (13))."""
    word = {True: "held", False: "failed", None: "not scored"}
    return [(registry_label(name), word[V[name]["holds"]]) for name in VERDICTS]


def tally(V):
    hold = sum(1 for n in VERDICTS if V[n]["holds"] is True)
    fail = sum(1 for n in VERDICTS if V[n]["holds"] is False)
    return {"scored": hold + fail, "hold": hold, "do_not_hold": fail, "not_scored": len(VERDICTS) - hold - fail}


# ---------------------------------------------------------------------------------------------------------------
# Parts A to D read from the run records (D228). Every search is replayed from its own runs, the joint draws kept
# are counted again, and each part's numbers are made by the functions above. What only the method gives is taken
# from a file and named in TAKEN; what this code does not read again is named in NOT_AGAIN.
# ---------------------------------------------------------------------------------------------------------------
REL_TOL, EST_TOL, CONF_TOL = 1.0e-9, 1.0e-5, 1.0e-4       # the same arithmetic; another numerical route; a quantile
#                                                           of a confidence curve (D228)
INPUTS_B = ("k_r", "k_z", "c_roll")

TAKEN = (
    "the design's joint draws, the number of joint draws asked for, the archive's table for the sixteen tests and "
    "the sixteen searches at the nominal draw (results/stage18_design.json, stage18_a0_costs.json, "
    "stage18_records.json, stage18_runs/a0), all fixed before the predictions",
    "the ignition temperature of each kinetic draw (stage18_tign.json), which only the model gives",
    "item 2's replicates: the joint draw each one picks and its two uniforms, drawn from the registered stream "
    "(stage18_partB.json); every replicate's (mu_b, sigma_b), and the band from them, are made again by this code",
    "Stage 17's recorded searches of EX and of E3 and its run logs (results/stage17_runs)",
    "item 3's repetitions of Part D, estimate by estimate (stage18_partD.json), from which the gain is made again",
    "the plans' repetitions, line by line (stage18_runs/partd_plans), and Stage 17's own of brute force "
    "(stage17_runs/partc_costs)",
    "whether the fixed-budget harness repeats Stage 17's brute force to the last digit on Stage 17's stream "
    "(stage18_partD_plans.json, brute_exact), which only the harness can say",
)
NOT_AGAIN = (
    "the intervals that rest on a stream of this stage: Part C's over the replicates and the resampled rows, and "
    "the resampled intervals of Part D's shares",
    "the interval of the median that assumes no family, and whether that median is a bound",
    "Part D item 4's fitted relations and fits, and item 3's summaries other than the root mean square error of "
    "the 5 % quantile at N = 150 for the random and the optimal way",
    "the plans' bias, standard deviation, mean target and count of repetitions that did not converge",
    "of what stands beside the verdicts: the counts of one-sided intervals with P1b, the intervals with P6, the "
    "nominal costs and the numbers of searches with P8 (a), the verdict without the zeros with P8 (c), and the "
    "sentence on brute force with P9",
    "Part C's counts of failed searches and of searches without a bracket beside the dependence",
    "bookkeeping that no verdict uses: the hours measured on each machine, the cell that holds each median without a "
    "family and its log-likelihood, item 5 (h)'s shift, rank and residual spread, the name of where the ignition "
    "temperature came from, and the replicates' stream",
)


def _load(folder, name):
    with open(os.path.join(folder, name)) as f:
        return json.load(f)


def _load_if(folder, name):
    return _load(folder, name) if os.path.exists(os.path.join(folder, name)) else None


def _equal(a, b):
    """Two recorded values say the same: equal, or both not a number; lists and dicts part by part."""
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return a == b and isinstance(a, bool) == isinstance(b, bool)


def design_draw(design, i, test):
    """The design's joint draw i as a search of the test is made at it."""
    d = design["draws"][i]
    return {"kin": list(d["kin"]), "k_r": d["k_r"], "k_z": d["k_z"], "c_roll": d["c_roll"], "h_c": d["h_c"][test]}


def read_a(res, fix=None, tests=TESTS16):
    """Part A from its records (D223 (2), (3); D225 (2), (4)). A search is taken by its joint draw and test; a line
    that repeats an earlier one and says the same is counted and passed over, one that says otherwise is an error.
    The joint draws kept are counted again from the run logs. Each kept search is replayed from its runs and checked
    against its own record, the design's draw and the archive's test; in the two tests whose thresholds Stage 17
    recorded, against Stage 17's record of the same row. Every difference is a fault, named."""
    fix = res if fix is None else fix
    design, n = _load(fix, "stage18_design.json"), int(_load(fix, "stage18_a0_costs.json")["n"])
    archive = archive_of(fix)
    nominal, faults = nominal_of(fix)
    folder = os.path.join(res, "stage18_runs", "parta")
    recs, repeated = {}, 0
    for rec in lines_of(folder, "srch_"):
        key = (int(rec["i"]), rec["test"])
        if rec["test"] not in tests:
            raise ValueError("a search of %r, which is not one of the tests" % (rec["test"],))
        if key in recs:
            if not (_equal(recs[key]["threshold"], rec["threshold"]) and _equal(recs[key]["need"], rec["need"])):
                raise ValueError("the search of %s at joint draw %d is recorded twice and differs" % (key[1], key[0]))
            repeated += 1
            continue
        recs[key] = rec
    K = kept(lines_of(folder, "runs_"), {k: r["finished_utc"] for k, r in recs.items()}, n, tests)
    kn = K["kept_n"]
    s17 = stage17_records(fix)
    P = {}
    for i in range(kn):
        for t in tests:
            rec, where = recs[(i, t)], "joint draw %d, %s: " % (i, t)
            r = replayed(rec)
            faults += [where + x for x in r["faults"]]
            if not same_draw(rec["draw"], design_draw(design, i, t)):
                faults.append(where + "the record is not at the design's draw")
            a = archive[t]
            if bool(a["propagated"]) != r["propagated"] or not _same(a["t_m_s"], rec["t_m_s"]) \
                    or not _same(a["E_e_J"], rec["E_e_J"]):
                faults.append(where + "the record's propagation, measured time or ejected energy is not the archive's")
            sample = (design.get("recorded") or {}).get(t)
            if sample is not None:
                unit, thr = s17.get((t, sample, i)), r["threshold"]
                if unit is None or not same_draw(rec["draw"], unit["draw"]):
                    faults.append(where + "the record is not at the draw of Stage 17's row %d of sample %s"
                                  % (i, sample))
                elif unit["status"] != thr["status"] or (thr["status"] in ("bracket", "zero") and not (
                        _same(unit["lo_J"], thr["lo_J"]) and _same(unit["hi_J"], thr["hi_J"]))):
                    faults.append(where + "the threshold is not Stage 17's record of row %d of sample %s"
                                  % (i, sample))
            P[(i, t)] = r
    return {"tests": list(tests), "asked_n": n, "kept_n": kn, "count": K,
            "complete": [i for i in range(n) if all((i, t) in recs for t in tests)],
            "searches_recorded": len(recs), "repeated_lines": repeated,
            "searches_beyond_the_kept": sum(1 for (i, _) in recs if i >= kn),
            "P": P, "item1": item1_a(P, tests, kn), "p10": counts_a(P, tests, kn),
            "item2": item2_a(archive, nominal, tests), "design": design, "archive": archive, "nominal": nominal,
            "faults": faults}


def tign_of(res, design, kn):
    """The ignition temperature of each kept joint draw's kinetics from the laptop's table (D225 (5)): its rows must
    be the design's joint draws, one each in order with the same kinetics, or it is an error. None where there is no
    table; a draw whose kinetics has no temperature keeps None."""
    table = _load_if(res, "stage18_tign.json")
    if table is None:
        return None
    rows = table["rows"]
    if len(rows) < kn:
        raise ValueError("the table of ignition temperatures has %d rows for %d kept joint draws" % (len(rows), kn))
    for k, row in enumerate(rows):
        if int(row["i"]) != k or list(row["kin"]) != list(design["draws"][k]["kin"]):
            raise ValueError("row %d of the table of ignition temperatures is not the design's joint draw" % k)
    return [None if rows[i]["T_ign_C"] is None else float(rows[i]["T_ign_C"]) for i in range(kn)]


def read_b(A, res, fix=None):
    """Part B over the kept joint draws, from Part A's replayed searches. None where no joint draw is kept."""
    tests, kn, design = A["tests"], A["kept_n"], A["design"]
    if kn == 0:
        return None
    draws = design["draws"][:kn]
    inputs = {k: [float(d[k]) for d in draws] for k in INPUTS_B}
    tign = tign_of(res, design, kn)
    if tign is not None:
        inputs["T_ign_C"] = tign
    lnh = {t: [math.log(float(d["h_c"][t])) for d in draws] for t in tests}
    ejected = {t: float(A["archive"][t]["E_e_J"]) for t in tests}
    ratios = {t: A["item2"]["tests"][t]["ratio"] for t in tests}
    rec = (_load_if(res, "stage18_partB.json") or {}).get("replicates")
    B = part_b(A["P"], tests, kn, ejected, ratios, inputs, lnh)
    B["i"] = sensitivity_i(A["archive"], A["nominal"], tests)
    B["without_a_value"] = {k: sum(v is None for v in x) for k, x in inputs.items()}
    B["replicates_again"] = None
    if rec:
        have = {r["i"]: r for r in B["draws"] if r["est"]["status"] in HAS}
        bad = sorted(set(int(i) for i in rec["draw"]) - set(have))
        if bad:
            B.setdefault("faults", []).append("item 2's replicates name joint draws without an estimate: %s"
                                              % ", ".join(str(i) for i in bad[:5]))
        B["replicates_again"] = []
        for b in range(len(rec["draw"])):
            r = have.get(int(rec["draw"][b]))
            if r is not None:
                B["replicates_again"].append(replicate_at(r["st"]["S"], r["est"], float(rec["u"][b]),
                                                          float(rec["v"][b])))
        i1 = B["item1"]
        B["item2"] = item2_b([r["est"] for r in B["draws"] if r["est"]["status"] in HAS], i1["median_J"],
                             i1["sigma"], B["replicates_again"] or None)
    return B


def read_c(A, B, fix):
    """Part C's central values (D225 (6)): the two pairs at mu* = ln M and sigma* = S on Stage 17's recorded
    thresholds of EX, and beside the independence the joint draws' mu_j against their own search of each test."""
    ex, faults = stage17_ex(fix)
    out = {"mu_star": None, "sigma_star": None, "pairs": {}, "dependence": {}, "faults": faults}
    if B is None or B["item1"]["median_J"] is None:
        return out
    out.update(mu_star=math.log(B["item1"]["median_J"]), sigma_star=B["item1"]["sigma"])
    mus = [r["est"]["mu"] if r["est"]["status"] in HAS else None for r in B["draws"]]
    for t in PAIR_TESTS:
        out["pairs"][t] = pair_c(ex[t], out["mu_star"], out["sigma_star"])
        out["dependence"][t] = dependence_c(mus, [value_of(A["P"][(r["i"], t)]["threshold"]) for r in B["draws"]])
    return out


def _tally(statuses):
    out = {}
    for s in statuses:
        out[s] = out.get(s, 0) + 1
    return out


def read_d(res, fix=None):
    """Part D from its records (D225 (2), (4), (7) to (11)). Each search is replayed from its runs by A2's rule and
    checked against its own record, a difference being a fault; the values and the endings are the replays'. A
    model's cost, rank correlations and gain in a test are made over its pool (samples A and B), the last two only
    where the pool is whole; its shares where all five samples are recorded."""
    fix = res if fix is None else fix
    s17 = stage17_records(fix)
    D = partd_of(res, s17)
    faults = list(D["faults"])
    values, status = {}, {}
    for key in sorted(D["records"]):
        rec = D["records"][key]
        r = replay(rec["runs"], None, None)
        thr = r["threshold"]
        bad = list(r["faults"])
        if rec["status"] != thr["status"]:
            bad.append("the record ended %r, the replay %r" % (rec["status"], thr["status"]))
        elif thr["status"] in ("bracket", "zero") and not (_same(rec["lo_J"], thr["lo_J"])
                                                           and _same(rec["hi_J"], thr["hi_J"])):
            bad.append("the record's bracket is not the replay's")
        faults += ["%s %s %s %d: " % key + x for x in bad]
        values.setdefault(key[:3], {})[key[3]] = value_of(thr)
        status[key] = thr["status"]
    endings = {}
    for key, s in status.items():
        e = endings.setdefault(key[:2], {})
        e[s] = e.get(s, 0) + 1
    counts = counts_d({"searches": D["searches"], "endings": endings})
    ex, f = stage17_ex(fix, s17)
    faults += f
    e3, f = stage17_e3(fix, s17)
    faults += f
    runs18 = lines_of(os.path.join(res, "stage18_runs", "partd"), "runs_")
    runs17 = lines_of(os.path.join(fix, "stage17_runs", "parta"), "runs_")
    theirs = _load_if(res, "stage18_partD.json") or {}
    out = {"searches": D["searches"], "repeated": D["repeated"], "complete": D["searches"] == SEARCHES_D,
           "counts": counts, "values": values,
           "endings": {m: {t: endings.get((m, t), {}) for t in PAIR_TESTS} for m in MODELS_D},
           "models": {}, "faults": faults,
           "plan_counts": {b: {"brute": plan_counts(b, PLAN_COSTS["E1"])["brute"]} for b in BUDGETS_H}}
    for b in BUDGETS_H:
        for m in MODELS_D:
            c = plan_counts(b, PLAN_COSTS[m])
            out["plan_counts"][b].update({"%s|all" % m: c["all"], "%s|half" % m: c["half"]})
    for m in MODELS_D:
        for t in PAIR_TESTS:
            n = 1 + max(k[2] for k in s17 if k[0] == t and k[1] == "A")
            units = [(s, i) for s in SAMPLES_POOL for i in range(n)]
            have = [(s, i) for s, i in units if (m, t, s, i) in D["records"]]
            whole = len(have) == len(units)
            one = {"pool": len(units), "whole": whole, "cheap": None, "EX": None, "share_of_EX": None,
                   "pool_endings": _tally(status[(m, t, s, i)] for s, i in have),
                   "with_EX": None, "with_E3": None, "quantiles": None, "gain": None, "shares": None}
            if have:
                one["cheap"] = seconds_of([D["records"][(m, t, s, i)] for s, i in have], runs18)
                one["EX"] = seconds_of([s17[(t, s, i)] for s, i in units], runs17)       # EX over the same pool
                one["share_of_EX"] = one["cheap"]["mean_s"] / one["EX"]["mean_s"]
            if whole:
                cheap = [values[(m, t, s)][i] for s, i in units]
                exs = [ex[t][s][i] for s, i in units]
                one["with_EX"] = ranks_d(cheap, exs)
                if t == PAIR_TESTS[0]:
                    pos = sorted(e3)
                    one["with_E3"] = ranks_d([cheap[p] for p in pos], [e3[p] for p in pos])
                one["quantiles"] = pool_quantiles(cheap, exs)
                reps = (((theirs.get("item3") or {}).get(m) or {}).get(t) or {}).get("reps")
                if reps and one["quantiles"]["M"]:
                    one["gain"] = gain_d(reps, one["quantiles"]["q_J"])
            if all((m, t, s, i) in D["records"] for s in SAMPLES_C for i in range(n)):
                one["shares"] = shares_d({s: [values[(m, t, s)][i] for i in range(n)] for s in SAMPLES_C})
            out["models"]["%s|%s" % (m, t)] = one
    return out


def read_plans(res, fix=None):
    """The plans at a fixed budget from their recorded repetitions (D225 (11), (12)): each plan's error where all
    its repetitions are recorded, its ratio to brute force at the same budget, and the statistical line of the
    harness against Stage 17's own repetitions of brute force. Whether the harness repeats Stage 17's to the last
    digit on Stage 17's stream is taken from the analysis's file. None where no repetition is recorded."""
    fix = res if fix is None else fix
    lines = lines_of(os.path.join(res, "stage18_runs", "partd_plans"), "w")
    if not lines:
        return None
    mine = plan_errors(lines)
    old = plan_errors([r for r in lines_of(os.path.join(fix, "stage17_runs", "partc_costs"), "w")
                       if r.get("plan") == "brute"])
    out = {"repetitions_recorded": len(set((int(round(float(r["budget_h"]))), r["plan"], int(r["k"]))
                                           for r in lines)),
           "rows": {}, "brute": {}, "faults": []}
    for b in BUDGETS_H:
        counts = {"brute": plan_counts(b, PLAN_COSTS["E1"])["brute"]}
        for m in MODELS_D:
            c = plan_counts(b, PLAN_COSTS[m])
            counts.update({"%s|all" % m: c["all"], "%s|half" % m: c["half"]})
        base = mine.get((b, "brute")) or {}
        for plan in PLANS_D:
            row = {"counts": counts[plan], "computable": counts[plan]["computable"], "missing": None, "n_used": None,
                   "n_not_finite": None, "rmse_J": None, "over_brute": None}
            if row["computable"]:
                e = mine.get((b, plan)) or {"missing": REPS_PLAN, "n_used": None, "n_not_finite": None,
                                            "rmse_J": None}
                row.update({k: e[k] for k in ("missing", "n_used", "n_not_finite", "rmse_J")})
                if row["rmse_J"] is not None and base.get("rmse_J"):
                    row["over_brute"] = row["rmse_J"] / base["rmse_J"]
            elif (b, plan) in mine:
                out["faults"].append("repetitions of %s at %d core-hours, a plan that cannot be computed" % (plan, b))
            out["rows"]["%d|%s" % (b, plan)] = row
        a, o = mine.get((b, "brute")) or {}, old.get((b, "brute")) or {}
        line = agree_a(a, o) or {"difference_J": None, "allowed_J": None, "agrees": None}
        out["brute"][b] = {"rmse_J": a.get("rmse_J"), "se_J": a.get("se_J"), "stage17_rmse_J": o.get("rmse_J"),
                           "stage17_se_J": o.get("se_J"), **line}
    said = [out["brute"][b]["agrees"] for b in BUDGETS_H]
    out["within_the_repetitions_spread"] = None if any(v is None for v in said) else all(said)
    theirs = _load_if(res, "stage18_partD_plans.json") or {}
    out["to_the_last_digit"] = (theirs.get("brute_exact") or {}).get("agrees")
    return out


def _get(d, *path):
    for k in path:
        if not isinstance(d, dict) or d.get(k) is None:
            return None
        d = d[k]
    return d


def statistics_of(S):
    """Each prediction's statistics under the scorecard's own names, from this code's parts; None where a part is
    not there. P8 (a), (b) and (d) take a model in a test as there where its pool is whole, P8 (c) where all five
    samples are recorded (D225 (7)); P9 where a repetition of a plan is recorded."""
    A, B, C, D, PL = S["A"], S.get("B") or {}, S.get("C") or {}, S.get("D"), S.get("plans")
    i1, i3, i4, i5 = (B.get(k) or {} for k in ("item1", "item3", "item4", "item5"))
    st = {"P1": {"median_J": i1.get("median_J"), "sigma": i1.get("sigma")},
          "P1b": {"ratio_of_ends": i1.get("ratio_of_ends"), "width_of_sigma": i1.get("width_of_sigma")},
          "P1c": {"np_median_over_M": i1.get("np_median_over_M"), "np_median_J": i1.get("np_median_J")},
          "P2": {t: _get(A["item1"]["tests"][t], "need", "fraction") for t in A["tests"]
                 if A["item1"]["tests"][t]["propagated"]},
          "P3": {"difference_log": i3.get("difference_log"), "loo_log": _get(i3, "loo", "log"),
                 "comparator_log": _get(i3, "comparator", "log"), "loo_brier": _get(i3, "loo", "brier"),
                 "comparator_brier": _get(i3, "comparator", "brier")},
          "P4": {"ess_fraction": i4.get("ess_fraction"),
                 "moves": {k: _get(i4, "moves", k) for k in ("T_ign_C",) + INPUTS_B}}}
    for name, key in (("P5a", "a"), ("P5b", "b"), ("P5d", "d"), ("P5f", "f"), ("P5h", "h")):
        st[name] = {"move": _get(i5, key, "move")}
    st["P5c"] = {"move": _get(i5, "c", "move"), "fall_of_sigma": _get(i5, "c", "fall_of_sigma")}
    st["P5e"] = {k: _get(i5, "e", k) for k in ("sigma_over_S", "move", "median_share")}
    st["P5g"] = {"parallel_over_series": _get(i5, "g", "parallel_over_series")}
    st["P5i"] = {k: _get(B, "i", k) for k in ("median_higher_by", "spread_ratio")}
    pairs, dep = C.get("pairs") or {}, C.get("dependence") or {}
    st["P6"] = {t: _get(pairs, t, "margin", "share_of_D") for t in PAIR_TESTS}
    st["P6b"] = {t: _get(pairs, t, "P") for t in PAIR_TESTS}
    st["P6c"] = {t: _get(dep, t, "rho") for t in PAIR_TESTS}
    st["P7"] = {t: _get(pairs, t, "left", "within_1_kJ") for t in PAIR_TESTS}
    M = (D or {}).get("models") or {}
    keys = ["%s|%s" % (m, t) for m in MODELS_D for t in PAIR_TESTS]
    whole = {k: bool(_get(M, k, "whole")) for k in keys}
    st["P8a"] = {k: _get(M, k, "share_of_EX") for k in keys}       # over the recorded part of a pool not whole,
    st["P8a_pool_whole"] = whole                                   # which is no cost over the pool (D225 (7))
    st["P8b"] = {k: _get(M, k, "with_EX", "rho") for k in keys}
    st["P8c"] = {k: _get(M, k, "shares", "largest_first_order") for k in keys}
    st["P8d"] = {k: _get(M, k, "gain", "gain") for k in keys}
    st["P9"] = None
    if PL is not None:
        rows = PL["rows"]
        st["P9"] = {"computable": {k: rows[k]["computable"] for k in rows},
                    "rmse_J": {k: rows[k]["rmse_J"] for k in rows if rows[k]["rmse_J"] is not None},
                    "over_brute": {k: rows[k]["over_brute"] for k in rows if rows[k]["over_brute"] is not None},
                    "brute_force_repeats_stage_17": {
                        "to_the_last_digit_on_its_stream": PL["to_the_last_digit"],
                        "within_the_repetitions_spread": PL["within_the_repetitions_spread"]}}
    a = A["p10"]
    c = (D or {}).get("counts") or {}
    st["P10"] = {"failed": {"part_a": a["failed"], "part_d": c.get("failed")},
                 "part_a": {k: a[k] for k in ("searches", "without_a_thresholds_bracket",
                                              "fraction_without_a_thresholds_bracket", "searches_of_propagated_tests",
                                              "without_a_needs_bracket", "fraction_without_a_needs_bracket")},
                 "contradicted_draws": len(i1["contradicted"]) if "contradicted" in i1 else None,
                 "part_d": {k: c.get(k) for k in ("searches_expected", "searches", "without_a_bracket",
                                                  "fraction_without_a_bracket",
                                                  "fraction_of_the_recorded_without_a_bracket")}}
    st["P11"] = {"in_sample_expected": i3.get("in_sample_expected"), "observed": i3.get("observed")}
    return st


def judged(S):
    """The parts with their statistics, the 26 verdicts and every fault of the reading."""
    S = dict(S)
    S["st"] = statistics_of(S)
    S["verdicts"] = verdicts(S["st"])
    S["joint_draws"] = {"asked": S["A"]["asked_n"], "kept": S["A"]["kept_n"],
                        "with_an_estimate": _get(S.get("B"), "item1", "with_an_estimate")}
    S["part_d_complete"] = bool(S.get("D") and S["D"]["complete"])
    S["faults"] = [f for k in ("A", "B", "C", "D", "plans") for f in ((S.get(k) or {}).get("faults") or [])]
    return S


def read_parts(res, fix=None):
    """Parts A to D and the plans read from the records under `res`, the fixed inputs and Stage 17's records under
    `fix` (the same directory where it is not given)."""
    fix = res if fix is None else fix
    S = {"A": read_a(res, fix)}
    S["B"] = read_b(S["A"], res, fix)
    S["C"] = read_c(S["A"], S["B"], fix)
    S["D"] = read_d(res, fix)
    S["plans"] = read_plans(res, fix)
    return judged(S)


# ---------------------------------------------------------------------------------------------------------------
# The comparison (D228): every value the analysis wrote that this code makes again is compared once, under the
# path it has in the analysis's file, within the tolerance of how the two codes reach it.
# ---------------------------------------------------------------------------------------------------------------
def _numeric(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _close(a, b, tol):
    """Two values agree: numbers within the tolerance relative to the larger (at least one), not-a-number with
    not-a-number and an infinity with the same; anything else equal and of the same kind."""
    if not (_numeric(a) and _numeric(b)):
        return a == b and (isinstance(a, bool) == isinstance(b, bool))
    a, b = float(a), float(b)
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


class _Comparison:
    def __init__(self):
        self.disagreements, self.compared = [], {}

    def put(self, group, path, mine, theirs, tol=REL_TOL):
        """One value, or a list of them element by element, each counted once."""
        if isinstance(theirs, (list, tuple)) or isinstance(mine, (list, tuple)):
            a = list(mine) if isinstance(mine, (list, tuple)) else []
            b = list(theirs) if isinstance(theirs, (list, tuple)) else []
            if len(a) != len(b) or not isinstance(mine, (list, tuple)) or not isinstance(theirs, (list, tuple)):
                self._one(group, path, mine, theirs, tol, force=True)
                return
            for k, (x, y) in enumerate(zip(a, b)):
                self.put(group, list(path) + [k], x, y, tol)
            return
        self._one(group, path, mine, theirs, tol)

    def _one(self, group, path, mine, theirs, tol, force=False):
        self.compared[group] = self.compared.get(group, 0) + 1
        if force or not _close(mine, theirs, tol):
            self.disagreements.append({"where": "/".join([group] + [str(k) for k in path]), "mine": mine,
                                       "theirs": theirs})

    def walk(self, group, path, mine, theirs, tol=REL_TOL):
        """Every value of `theirs`, a structure of dicts and lists, against the same place in `mine`."""
        if isinstance(theirs, dict):
            m = mine if isinstance(mine, dict) else {}
            if not isinstance(mine, dict) and mine is not None:
                self._one(group, path, mine, theirs, tol, force=True)
                return
            for k in theirs:
                self.walk(group, list(path) + [k], m.get(k), theirs[k], tol)
            return
        if isinstance(theirs, list) and theirs and isinstance(theirs[0], (dict, list)):
            if not isinstance(mine, (list, tuple)) or len(mine) != len(theirs):
                self._one(group, path, mine, theirs, tol, force=True)
                return
            for k, (x, y) in enumerate(zip(mine, theirs)):
                self.walk(group, list(path) + [k], x, y, tol)
            return
        self.put(group, path, mine, theirs, tol)

    def keys(self, group, path, mine, theirs, keys, tol=REL_TOL, rename=None):
        """The named keys of `theirs` against `mine`, a key of mine renamed where `rename` says."""
        rename = rename or {}
        m, t = mine or {}, theirs or {}
        for k in keys:
            self.walk(group, list(path) + [k], m.get(rename.get(k, k)), t.get(k), tol)


def _compare_a(c, S, theirs):
    A, g = S["A"], "partA"
    c.keys(g, [], A, theirs, ("asked_n", "kept_n", "searches_recorded", "repeated_lines",
                              "searches_beyond_the_kept"))
    K = dict(A["count"], complete=A["complete"], asked_n=A["asked_n"])
    c.keys(g, ["count"], K, theirs.get("count"), ("kept_n", "passed_at", "counted_h", "runs", "complete", "asked_n"))
    c.put(g, ["item1", "draws"], A["kept_n"], _get(theirs, "item1", "draws"))
    c.walk(g, ["item1", "tests"], A["item1"].get("tests", A["item1"]), _get(theirs, "item1", "tests"))
    c.walk(g, ["item2"], A["item2"], theirs.get("item2"))
    c.walk(g, ["p10"], A["p10"], theirs.get("p10"))


FIT_EST = ("mu", "sigma", "median_J", "loglik", "log_weight")
FIT_SAME = ("status", "left_out", "contradicted_by", "sigma_at_upper_end")


def _compare_fit(c, g, path, est, st, theirs, with_np):
    if theirs is None or est is None:
        c.put(g, path, est, theirs)
        return
    c.keys(g, path, est, theirs, [k for k in FIT_SAME if k in theirs])
    c.keys(g, path, est, theirs, [k for k in FIT_EST if k in theirs], EST_TOL)
    c.put(g, list(path) + ["says_nothing"], list(st["nothing"]), theirs.get("says_nothing"))
    c.put(g, list(path) + ["n_statements"], len(st["tests"]) - len(st["nothing"]), theirs.get("n_statements"))
    for k in ("interval_mu", "interval_sigma"):
        if k in theirs:
            c.keys(g, list(path) + [k], est.get(k), theirs[k], ("lo", "hi"), CONF_TOL)
            c.keys(g, list(path) + [k], est.get(k), theirs[k], ("one_sided",))
    if with_np and theirs.get("np") is not None:
        mine = {"median_J": est.get("np_median_J"), "bound": est.get("np_bound"),
                "cells": [list(x) for x in est["np"][0]] if est.get("np") else None,
                "mass": list(est["np"][1]) if est.get("np") else None}
        c.keys(g, list(path) + ["np"], mine, theirs["np"], ("bound", "cells"))
        c.keys(g, list(path) + ["np"], mine, theirs["np"], ("median_J", "mass"), EST_TOL)


def _compare_b(c, S, theirs):
    A, B, g = S["A"], S["B"], "partB"
    if B is None or theirs is None:
        c.put(g, [], B is None, theirs is None)
        return
    c.keys(g, [], B, theirs, ("n", "tests"))
    rows = B["draws"]
    if len(rows) != len(theirs.get("draws") or []):
        c.put(g, ["draws"], len(rows), len(theirs.get("draws") or []))
    for k, (r, d) in enumerate(zip(rows, theirs.get("draws") or [])):
        p = ["draws", k]
        c.put(g, p + ["i"], r["i"], d.get("i"))
        _compare_fit(c, g, p + ["fit"], r["est"], r["st"], d.get("fit"), True)
        st = r["st"]
        c.keys(g, p + ["statements"], {"tests": st["tests"], "kind": st["kind"],
                                       "lo": [x[0] for x in st["S"]], "hi": [x[1] for x in st["S"]]},
               d.get("statements"), ("tests", "kind", "lo", "hi"))
        c.walk(g, p + ["EX_J"], {t: value_of(A["P"][(r["i"], t)]["threshold"]) for t in A["tests"]}, d.get("EX_J"))
        for t in A["tests"]:
            c.put(g, p + ["loo", t, "p"], r["loo"].get(t), _get(d, "loo", t, "p"), EST_TOL)
        ins = r["in_sample"]
        if ins is None or d.get("in_sample") is None:
            c.put(g, p + ["in_sample"], ins, d.get("in_sample"))
        else:
            c.put(g, p + ["in_sample", "expected"], ins[0], d["in_sample"].get("expected"), EST_TOL)
            c.put(g, p + ["in_sample", "tests"], ins[1], d["in_sample"].get("tests"))
        for name in SENS:
            e, t = r["sens"].get(name), (d.get("sens") or {}).get(name)
            if e is None or t is None:
                c.put(g, p + ["sens", name], e, t)
                continue
            c.keys(g, p + ["sens", name], e, t, [k for k in FIT_SAME if k in t])
            c.keys(g, p + ["sens", name], e, t, [k for k in FIT_EST if k in t], EST_TOL)
    i1, t1 = B["item1"], theirs.get("item1") or {}
    by_i = {r["i"]: r["est"] for r in rows}
    mine1 = dict(i1)
    mine1["contradicted"] = [{"i": i, "tests": list(by_i[i]["contradicted_by"])} for i in i1["contradicted"]]
    mine1["with_a_test_left_out"] = [{"i": i, "tests": list(by_i[i]["left_out"])} for i in i1["with_a_test_left_out"]]
    mine1["mu_star"] = None if i1["median_J"] is None else math.log(i1["median_J"])
    mine1["sigma_star"] = i1["sigma"]
    c.keys(g, ["item1"], mine1, t1, ("draws", "with_an_estimate", "without_spread", "sigma_at_the_upper_end",
                                     "contradicted", "without_a_maximum", "with_a_test_left_out", "one_sided"))
    c.keys(g, ["item1"], mine1, t1, ("median_J", "median_share", "sigma", "mu_star", "sigma_star", "inputs_interval",
                                     "np_median_J", "np_median_over_M"), EST_TOL)
    c.keys(g, ["item1"], mine1, t1, ("tests_interval",), CONF_TOL)
    for k in ("ratio_of_ends", "width_of_sigma"):
        c.put(g, ["item1", k, "tests"], _get(i1, k, "tests"), _get(t1, k, "tests"), CONF_TOL)
        c.put(g, ["item1", k, "inputs"], _get(i1, k, "inputs"), _get(t1, k, "inputs"), EST_TOL)
    c.keys(g, ["combined"], B["combined"], theirs.get("combined"), ("draws",))
    c.keys(g, ["combined"], B["combined"], theirs.get("combined"), ("mu", "median_J", "sigma"), CONF_TOL)
    i2, t2 = B["item2"], theirs.get("item2") or {}
    c.keys(g, ["item2"], i2, t2, ("energies_J", "draws", "replicates"))
    c.keys(g, ["item2"], i2, t2, ("curve", "inputs_band", "np_curve"), EST_TOL)
    c.keys(g, ["item2"], i2, t2, ("band",), CONF_TOL)
    again, rec = B.get("replicates_again") or [], theirs.get("replicates") or {}
    c.put(g, ["replicates", "n"], len(again), rec.get("n"))
    c.put(g, ["replicates", "mu"], [m for m, _ in again], rec.get("mu"), CONF_TOL)
    c.put(g, ["replicates", "sigma"], [s for _, s in again], rec.get("sigma"), CONF_TOL)
    i3, t3 = B["item3"], theirs.get("item3") or {}
    c.keys(g, ["item3"], i3, t3, ("tests", "outcomes", "draws_used", "draws", "comparator_p", "comparator",
                                  "observed", "in_sample_draws", "in_sample_left_out"))
    c.keys(g, ["item3"], i3, t3, ("p", "loo", "difference_log", "in_sample_expected"), EST_TOL)
    i4, t4 = B["item4"], theirs.get("item4") or {}
    c.keys(g, ["item4"], i4, t4, ("completed", "entered", "contradicted", "left_out", "without_a_maximum"))
    c.keys(g, ["item4"], i4, t4, ("ess", "ess_fraction", "moves", "contact_moves", "raw"), EST_TOL)
    c.put(g, ["item4", "largest_contact_move", "test"], _get(i4, "largest_contact_move", "test"),
          _get(t4, "largest_contact_move", "test"))
    c.put(g, ["item4", "largest_contact_move", "move"], _get(i4, "largest_contact_move", "move"),
          _get(t4, "largest_contact_move", "move"), EST_TOL)
    c.walk(g, ["item4", "without_a_value"], B["without_a_value"], t4.get("without_a_value"))
    i5, t5 = B["item5"], theirs.get("item5") or {}
    for k in ("a", "b", "c", "d", "e", "f", "f_connection"):
        m, t = i5.get(k) or {}, t5.get(k) or {}
        c.keys(g, ["item5", k], m, t, ("draws",))
        c.keys(g, ["item5", k], m, t, [x for x in ("median_J", "sigma", "move", "fall_of_sigma", "median_share",
                                                    "sigma_over_S") if x in t or x in m], EST_TOL)
    c.put(g, ["item5", "e", "ejected_median_J"], _get(i5, "e", "ejected_median_J"), _get(t5, "e", "ejected_median_J"))
    c.keys(g, ["item5", "g"], i5.get("g"), t5.get("g"), ("draws",))
    c.keys(g, ["item5", "g"], i5.get("g"), t5.get("g"), ("parallel_J", "series_J", "parallel_sigma", "series_sigma",
                                                         "parallel_over_series"), EST_TOL)
    c.keys(g, ["item5", "h"], i5.get("h"), t5.get("h"), ("draws",))
    c.keys(g, ["item5", "h"], i5.get("h"), t5.get("h"), ("slopes", "sum_of_slopes", "intercept", "move"), EST_TOL)
    c.keys(g, ["item5", "h", "exact"], _get(i5, "h", "exact"), _get(t5, "h", "exact"),
           ("ess_fraction", "median_J", "move"), EST_TOL)
    mi, ti = B["i"], t5.get("i") or {}
    c.keys(g, ["item5", "i"], mi, ti, ("tests",))
    c.keys(g, ["item5", "i"], mi, ti, ("median_higher_by", "spread_ratio"), EST_TOL)
    for k in ("pulse", "over_240_s"):
        c.keys(g, ["item5", "i", k], mi.get(k), ti.get(k), ("status",))
        c.keys(g, ["item5", "i", k], mi.get(k), ti.get(k), ("mu", "sigma", "median_J", "loglik"), EST_TOL)


def _compare_c(c, S, theirs):
    C, g = S["C"], "partC"
    if theirs is None:
        c.put(g, [], C, theirs)
        return
    c.keys(g, [], C, theirs, ("mu_star", "sigma_star"), EST_TOL)
    for t in PAIR_TESTS:
        m, tc = C["pairs"].get(t), _get(theirs, "pairs", t, "central")
        p = ["pairs", t, "central"]
        if m is None or tc is None:
            c.put(g, p, m, tc)
        else:
            c.keys(g, p, {"mu": C["mu_star"], "sigma": C["sigma_star"], "P": m["P"]}, tc, ("mu", "sigma", "P"),
                   EST_TOL)
            o = dict(m["outcome"], variance_of_the_outcome=m["outcome"]["P"] * (1.0 - m["outcome"]["P"]))
            c.keys(g, p + ["outcome"], o, tc.get("outcome"), ("draws_used", "draws_left_out"),
                   rename={"draws_used": "rows_used", "draws_left_out": "rows_left_out"})
            c.keys(g, p + ["outcome"], o, tc.get("outcome"), ("P", "variance_of_the_outcome", "first_order", "total",
                                                               "D_first_order", "D_total"), EST_TOL)
            mg = dict(m["margin"], variance_of_the_margin=m["margin"]["variance_of_ln_EX"] + C["sigma_star"] ** 2)
            ren = {"draws_used": "rows_used", "draws_left_out": "rows_left_out", "D": "share_of_D"}
            c.keys(g, p + ["margin"], mg, tc.get("margin"), ("draws_used", "draws_left_out", "variance_of_ln_EX"),
                   rename=ren)
            c.keys(g, p + ["margin"], mg, tc.get("margin"), ("variance_of_the_margin", "D", "first_order", "total"),
                   EST_TOL, rename=ren)
            c.keys(g, p + ["left"], m["left"], tc.get("left"), ("within_1_kJ", "within_2_kJ",
                                                                 "within_a_factor_of_1.5"), EST_TOL)
        dm, dt = C["dependence"].get(t), _get(theirs, "dependence", t)
        ren = {"rank_correlation": "rho", "draws_in_the_standard_deviations": "with_a_bracket"}
        c.keys(g, ["dependence", t], dm, dt, ("draws", "draws_in_the_standard_deviations"), rename=ren)
        c.keys(g, ["dependence", t], dm, dt, ("rank_correlation", "sd_of_mu_less_ln_EX", "sd_of_ln_EX", "sd_of_mu"),
               EST_TOL, rename=ren)


def _compare_counts(c, g, path, mine, theirs):
    """A plan's numbers at a budget: the cheap source's and E3's evaluations, and the last stage's N and r; brute
    force's N is its number of E3's evaluations, with no r."""
    m, t = dict(mine or {}), theirs or {}
    if "N" not in m and "E3" in m and "cheap" not in m:
        m.update(N=m["E3"], r=None)
    c.keys(g, path, m, t, [k for k in ("cheap", "E3", "computable") if k in t or k in m])
    if "N" in t or "N" in m:
        c.put(g, list(path) + ["N"], m.get("N"), (t.get("N") or [None])[-1])
        c.put(g, list(path) + ["r"], m.get("r"), (t.get("r") or [None])[-1])


def _compare_d(c, S, theirs):
    D, g = S["D"], "partD"
    if theirs is None:
        c.put(g, [], D is None, True)
        return
    c.put(g, ["complete"], D["complete"], theirs.get("complete"))
    c.put(g, ["repeated_lines"], D["repeated"], theirs.get("repeated_lines"))
    c.keys(g, ["searches"], dict(D["counts"], complete=D["complete"]), theirs.get("searches"),
           ("searches_expected", "searches", "complete", "failed", "without_a_bracket", "fraction_without_a_bracket",
            "fraction_of_the_recorded_without_a_bracket"))
    c.walk(g, ["searches", "endings"], D["endings"], _get(theirs, "searches", "endings"))
    for m in MODELS_D:
        for t in PAIR_TESTS:
            one = D["models"]["%s|%s" % (m, t)]
            c.walk(g, ["pool_endings", m, t], one["pool_endings"], _get(theirs, "pool_endings", m, t))
            i1 = _get(theirs, "item1", m, t) or {}
            for side in ("cheap", "EX"):
                c.keys(g, ["item1", m, t, side], one[side], i1.get(side),
                       ("searches", "mean_s", "searches_whose_runs_are_not_as_many_as_recorded"),
                       rename={"searches_whose_runs_are_not_as_many_as_recorded": "not_as_many"})
            c.put(g, ["item1", m, t, "share_of_EX"], one["share_of_EX"], i1.get("share_of_EX"))
            i2 = _get(theirs, "item2", m, t) or {}
            for k in ("with_EX", "with_E3"):
                if one[k] is not None or _get(i2, "ranks", k) is not None:
                    c.keys(g, ["item2", m, t, "ranks", k], one[k], _get(i2, "ranks", k), ("draws", "rho"))
            sh, ts = one["shares"], i2.get("shares") or {}
            if sh is not None or ts.get("shares") is not None:
                ren = {"draws_used": "used", "draws_left_out": "left_out"}
                c.keys(g, ["item2", m, t, "shares", "shares"], sh, ts.get("shares"),
                       ("first_order", "total", "variance", "draws_used", "draws_left_out"), rename=ren)
                c.keys(g, ["item2", m, t, "shares", "shares_without_the_zeros"], (sh or {}).get("without_the_zeros"),
                       ts.get("shares_without_the_zeros"),
                       ("first_order", "total", "variance", "draws_used", "draws_left_out"), rename=ren)
                c.keys(g, ["item2", m, t, "shares"], sh, ts, ("zeros", "largest_first_order"))
                c.walk(g, ["item2", m, t, "shares", "endings"], D["endings"][m][t], ts.get("endings"))
            i3 = _get(theirs, "item3", m, t)
            if one["quantiles"] is not None or i3 is not None:
                q, gn = one["quantiles"] or {}, one["gain"] or {}
                c.keys(g, ["item3", m, t], q, i3, ("M", "left_out", "pool_q_J"), rename={"pool_q_J": "q_J"})
                c.put(g, ["item3", m, t, "gain_q_optimal_150_0.05"], gn.get("gain"),
                      _get(i3, "gain_q_optimal_150_0.05"))
                for way, mk in (("random", "rmse_random_J"), ("optimal", "rmse_optimal_J")):
                    c.put(g, ["item3", m, t, "rows", "%s|150|0.05" % way, "rmse_q"], gn.get(mk),
                          _get(i3, "rows", "%s|150|0.05" % way, "rmse_q"))
    i4 = theirs.get("item4") or {}
    c.put(g, ["item4", "population"], POPULATION, i4.get("population"))
    c.walk(g, ["item4", "costs_s"], dict(PLAN_COSTS, E3=E3_COST), i4.get("costs_s"))
    for b in BUDGETS_H:
        for plan in PLANS_D:
            _compare_counts(c, g, ["item4", "counts", str(b), plan], D["plan_counts"][b][plan],
                            _get(i4, "counts", str(b), plan))


def _compare_plans(c, S, theirs):
    PL, g = S["plans"], "plans"
    if PL is None or theirs is None:
        c.put(g, [], PL is None, theirs is None)
        return
    c.put(g, ["population"], POPULATION, theirs.get("population"))
    c.put(g, ["repetitions_recorded"], PL["repetitions_recorded"], theirs.get("repetitions_recorded"))
    for k, row in PL["rows"].items():
        t = _get(theirs, "rows", k) or {}
        _compare_counts(c, g, ["rows", k], row["counts"], t)
        b = k.split("|", 1)[0]
        _compare_counts(c, g, ["counts", b, k.split("|", 1)[1]], row["counts"], _get(theirs, "counts", b,
                                                                                    k.split("|", 1)[1]))
        c.keys(g, ["rows", k], row, t, ("repetitions_missing", "n_used", "n_not_finite", "rmse_J", "over_brute"),
               rename={"repetitions_missing": "missing"})
    for b in BUDGETS_H:
        c.keys(g, ["brute", str(b)], PL["brute"][b], _get(theirs, "brute", str(b)),
               ("rmse_J", "se_J", "stage17_rmse_J", "stage17_se_J", "difference_J", "allowed_J", "agrees"))
    c.put(g, ["brute", "agrees"], PL["within_the_repetitions_spread"], _get(theirs, "brute", "agrees"))


def _compare_scorecard(c, S, card):
    if card is None:
        c.put("scorecard", [], None, "missing")
        return
    for name in VERDICTS:
        g, mine, t = "scorecard/" + name, S["verdicts"][name], card.get(name) or {}
        tol = CONF_TOL if name == "P1b" else EST_TOL
        c.walk(g, ["statistics"], mine.get("statistics"), t.get("statistics"), tol)
        c.walk(g, ["parts"], mine.get("parts"), t.get("parts"))
        c.put(g, ["holds"], mine.get("holds"), t.get("holds"))
        for k, v in (mine.get("beside") or {}).items():
            c.walk(g, ["beside", k], v, _get(t, "beside", k), tol)
    for k in ("asked", "kept", "with_an_estimate"):
        c.put("scorecard", ["joint_draws", k], S["joint_draws"][k], _get(card, "joint_draws", k))
    c.put("scorecard", ["part_d_complete"], S["part_d_complete"], card.get("part_d_complete"))
    for k, v in tally(S["verdicts"]).items():
        c.put("scorecard", ["counts", k], v, _get(card, "counts", k))


def _compare_registry(c, S, path):
    rows = list(csv.DictReader(open(path))) if os.path.exists(path) else []
    theirs = {r["prediction"]: r["verdict"] for r in rows if str(r.get("stage")) == "18"}
    mine = dict(registry_words(S["verdicts"]))
    for label in mine:
        c.put("registry", [label], mine[label], theirs.get(label))
    for label in sorted(set(theirs) - set(mine)):
        c.put("registry", [label], None, theirs[label])


def compare_parts(S, res):
    """Every number and verdict the analysis wrote under `res` that this code makes again, against this code's."""
    c = _Comparison()
    _compare_a(c, S, _load_if(res, "stage18_partA.json") or {})
    _compare_b(c, S, _load_if(res, "stage18_partB.json"))
    _compare_c(c, S, _load_if(res, "stage18_partC.json"))
    _compare_d(c, S, _load_if(res, "stage18_partD.json"))
    _compare_plans(c, S, _load_if(res, "stage18_partD_plans.json"))
    _compare_scorecard(c, S, _load_if(res, "stage18_scorecard.json"))
    _compare_registry(c, S, os.path.join(res, "stage18_registry_rows.csv"))
    return {"disagreements": c.disagreements, "compared": c.compared, "n_compared": sum(c.compared.values())}


def _plain(x):
    """A value as JSON can hold it: tuples as lists, keys as strings."""
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    return x


def parts(res=RES, fix=None):
    """The independent read of Parts A to D: the parts read from the records, compared with the analysis's files."""
    S = read_parts(res, fix)
    cmp = compare_parts(S, res)
    return {"what": "the independent read of Stage 18's Parts A to D and of its 26 verdicts (D228)",
            "joint_draws": S["joint_draws"], "part_d_complete": S["part_d_complete"],
            "verdicts": {n: _plain(S["verdicts"][n]) for n in VERDICTS}, "counts": tally(S["verdicts"]),
            "n_compared": cmp["n_compared"], "compared": cmp["compared"],
            "disagreements": _plain(cmp["disagreements"]), "faults": list(S["faults"]),
            "taken_from_files": list(TAKEN), "not_read_again": list(NOT_AGAIN),
            "tolerances": {"same_arithmetic": REL_TOL, "another_numerical_route": EST_TOL,
                           "a_quantile_of_a_confidence_curve": CONF_TOL},
            "agrees": not cmp["disagreements"] and not S["faults"]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["gate", "parts"])
    ap.add_argument("--attempt", type=int)
    ap.add_argument("--res", default=RES)
    ap.add_argument("--fix", default=None)
    a = ap.parse_args(argv)
    if a.what == "parts":
        out = parts(a.res, a.fix)
        path = os.path.join(a.res, "stage18_recheck.json")
        with open(path, "w") as f:
            json.dump(out, f, indent=1)
        for d in out["disagreements"][:20]:
            print("disagrees at %s: mine %r, theirs %r" % (d["where"], d["mine"], d["theirs"]))
        for x in out["faults"][:20]:
            print("fault:", x)
        print("the independent read compared %d values: %d disagreements, %d faults; %s"
              % (out["n_compared"], len(out["disagreements"]), len(out["faults"]),
                 "AGREES" if out["agrees"] else "DOES NOT AGREE"))
        print("written", path)
        return 0 if out["agrees"] else 1
    if a.attempt is None:
        ap.error("gate needs --attempt")
    out = gate(a.attempt, a.res)
    path = os.path.join(a.res, "stage18_recheck_gate_attempt%d.json" % a.attempt)
    json.dump(out, open(path, "w"), indent=1)
    for s, v in out["spreads"].items():
        failed = [k for k, okk in v["lines"].items() if not okk]
        print("sigma %s: %d lines, %s" % (s, len(v["lines"]), "all pass" if not failed else "fail: " + ", ".join(failed)))
    print("gate attempt %d by %s: %s; agrees with the record: %s (largest difference %.1e); smallest spread told "
          "from zero %s" % (a.attempt, out["rule"], "PASSES" if out["passes"] else "FAILS",
                            out["agrees_with_the_record"], out["largest_difference_from_the_record"],
                            out["smallest_sigma_told_from_zero"]))
    print("written", os.path.relpath(path, os.path.dirname(HERE)))
    return 0 if out["agrees_with_the_record"] else 1


if __name__ == "__main__":
    sys.exit(main())
