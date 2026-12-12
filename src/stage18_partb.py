"""Stage 18, Part B (Brief 37; predictions_stage18.md, "How each statistic is computed"; DECISIONS.md D221, D223): the
heat that reached the neighbour as a distribution over the sixteen tests, over the joint draws of the model's inputs.
No run is made: every function here reads the searches' records (`stage18_run.searches`), and the fit, its profile
and its confidence curves are `stage18_fit`'s, unchanged.

At one joint draw (`at_draw`):
  the statements       what each test says of D, by the method note's table (`stage18_fit.observation`), and under a
                       registered sensitivity's change (`statements`);
  the fit              mu and sigma by maximum likelihood with their profile intervals, the nonparametric estimate
                       and its median, and the draw's weight for item 4 (`fit`). A draw at which a test that did not
                       propagate has a threshold of zero is contradicted: it has no estimate, and the test is named;
  leave-one-out        for each test the fit of the others and P(D >= EX) of the test left out (`loo`), and, in
                       sample, the number of propagations the draw's own fit expects (`in_sample`).

Over the joint draws, each statistic taken over the draws with an estimate, with equal weights:
  item 1   M, the median of the medians, and S, the median of the spreads; the sixteen tests' interval (the median
           of the profile intervals' ends), the inputs' (the 2.5 and 97.5 percentiles of the point estimates) and the
           two combined (`combined`: the 2.5 % and 97.5 % points of the equal-weight mixture of the draws' confidence
           curves);
  item 2   P(D >= E) at the central values, with its band over the replicates (`replicates`: a draw picked at
           random, sigma the u-th quantile of its confidence curve, mu the v-th quantile of its confidence curve at
           that sigma), the inputs' band and the nonparametric curve;
  item 3   the leave-one-out probabilities, scored beside one probability for every test, and the in-sample count;
  item 4   the draws weighted by their maximised likelihood, each bracket entering as a density;
  item 5   the registered sensitivities (a) to (i).

A percentile is numpy's default (linear between the two nearest order statistics) and a median numpy's.
"""
import json
import math
import os
import sys
import time

import numpy as np
from scipy.special import ndtr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage18_fit as FIT                  # noqa: E402

INF = math.inf
SEED = 20261212
HAS = ("fit", "zero_sigma")                # the ends of a fit that are an estimate
HIGH_MAX = ("M50_PT_Exp2", "M50_SP_Exp4")  # classed as not propagated; the neighbour read 808 and 626 C (D89 (5))
WEAK = ("M50_PT_Exp1", "M50_ST_Exp3")      # the two weak triggers
EJECTED_J = 76741.25                       # the calorimetry's median ejected energy (D122)
H_C = (200.0, 3700.0)                      # the contact conductance's range, W/(m2 K) (D36)
# the mean of ln h_c under a density uniform in the conductance less that under one uniform in its logarithm
CONTACT_SHIFT = (H_C[1] * math.log(H_C[1]) - H_C[0] * math.log(H_C[0])) / (H_C[1] - H_C[0]) - 1.0 \
    - 0.5 * (math.log(H_C[0]) + math.log(H_C[1]))
ENERGIES_J = [1000.0 + 250.0 * k for k in range(77)]       # item 2's energies: 1 to 20 kJ in steps of 0.25 kJ
N_REPLICATES = 2000
REPLICATES = (SEED, 2)                     # the replicates' stream
LEVELS = (2.5, 97.5)


# ------------------------------------------------------------------------------------------------ at one joint draw
def threshold_J(rec):
    """A search's threshold as an energy: the bracket's midpoint, 0 where the cross-section runs away with no
    delivery, infinite where it does not run away up to the ceiling, None where the search failed."""
    thr = rec["threshold"]
    if thr["status"] == "bracket":
        return float(thr["E_J"])
    if thr["status"] == "zero":
        return 0.0
    if thr["status"] == "above":
        return INF
    if thr["status"] == "failed":
        return None
    raise ValueError("unknown end of a threshold's search: %r" % thr["status"])


def _at_or_above_threshold(rec):
    """D at or above the threshold's midpoint: a threshold of zero then says nothing, and one above the ceiling says
    that D lies above the last energy run."""
    thr = rec["threshold"]
    if thr["status"] == "failed":
        return {"kind": "left_out", "lo": None, "hi": None}
    if thr["status"] == "bracket":
        return {"kind": "lower", "lo": float(thr["E_J"]), "hi": INF}
    if thr["status"] == "zero":
        return {"kind": "none", "lo": 0.0, "hi": INF}
    if thr["status"] == "above":
        return {"kind": "lower", "lo": float(thr["lo_J"]), "hi": INF}
    raise ValueError("unknown end of a threshold's search: %r" % thr["status"])


def statements(recs, order, change=None, scale=None):
    """The tests' statements at one joint draw, as `stage18_fit.observations` gives them, under a registered change:
      None  the method note's table
      "a"   M50_PT_Exp2 and M50_SP_Exp4 left out
      "b"   the same two entered as propagated at an unknown time: D at or above the threshold's midpoint
      "c"   M50_PT_Exp1 and M50_ST_Exp3 left out
      "d"   a propagated test whose need is its threshold: D at or above the threshold's midpoint
    scale maps a test to the factor its energies are multiplied by (sensitivities (e) and (f))."""
    if change not in (None, "a", "b", "c", "d"):
        raise ValueError("not a registered change: %r" % (change,))
    out = {"tests": [], "lo": [], "hi": [], "kind": [], "says_nothing": [], "left_out": [], "impossible": []}
    for t in order:
        if (change == "a" and t in HIGH_MAX) or (change == "c" and t in WEAK):
            continue
        rec = recs[t]
        o = FIT.observation(rec)
        if change == "b" and t in HIGH_MAX:
            o = _at_or_above_threshold(rec)
        elif change == "d" and rec["propagated"] and o["kind"] == "interval" and rec["need"].get("at_threshold"):
            o = _at_or_above_threshold(rec)
        if o["kind"] in ("left_out", "impossible"):
            out[o["kind"]].append(t)
            continue
        if o["kind"] == "none":
            out["says_nothing"].append(t)
        k = 1.0 if scale is None else float(scale.get(t, 1.0))
        out["tests"].append(t)
        out["lo"].append(o["lo"] * k)
        out["hi"].append(o["hi"] * k)
        out["kind"].append(o["kind"])
    return out


def fit(obs, full=True):
    """The estimate at one joint draw from its statements. status: 'fit' or 'zero_sigma' (an estimate);
    'contradicted' where a test that did not propagate has a threshold of zero; 'one_sided_data' or 'no_information'
    where the likelihood has no maximum. log_weight is the logarithm of item 4's weight: the maximised
    log-likelihood less the logarithm of each bracket's width in ln energy. With full, the profile intervals and the
    nonparametric estimate are made too."""
    out = {"status": None, "mu": None, "sigma": None, "median_J": None, "loglik": None, "log_weight": None,
           "n_statements": len(obs["tests"]) - len(obs["says_nothing"]), "left_out": list(obs["left_out"]),
           "contradicted_by": list(obs["impossible"]), "says_nothing": list(obs["says_nothing"])}
    if obs["impossible"]:
        out["status"] = "contradicted"
        return out
    lo, hi = obs["lo"], obs["hi"]
    f = FIT.mle(lo, hi)
    out.update(status=f["status"], mu=f["mu"], sigma=f["sigma"], median_J=f["median_J"], loglik=f["loglik"],
               sigma_at_upper_end=bool(f.get("sigma_at_upper_end", False)))
    if f["status"] not in HAS:
        return out
    widths = [math.log(b) - math.log(a) for a, b, k in zip(lo, hi, obs["kind"]) if k == "interval"]
    out["log_weight"] = f["loglik"] - sum(math.log(w) for w in widths)
    if full:
        out["interval_mu"] = FIT.interval_mu(lo, hi, f)
        out["interval_sigma"] = FIT.interval_sigma(lo, hi, f)
        est = FIT.npmle(lo, hi)
        q = FIT.np_quantile(est, 0.5)
        iv = FIT.np_median_interval(lo, hi, est)
        out["np"] = {"median_J": q["value"], "bound": q["bound"], "cell": [q["lo"], q["hi"]],
                     "interval_J": [iv["lo"], iv["hi"]], "cells": est["cells"], "mass": est["mass"],
                     "loglik": est["loglik"]}
    return out


def loo(recs, order):
    """Leave-one-out at one joint draw: for each test the fit of the others' statements and P(D >= EX), EX the
    threshold of the test left out (1 at a threshold of zero, 0 at one above the ceiling). No probability where
    another test contradicts the draw ('impossible'), where the others have no fit, or where the left-out test's own
    search failed ('no_threshold'); a failed search among the others leaves that test out of their fit."""
    lo, hi, imp, ex = [], [], [], []
    for t in order:
        o = FIT.observation(recs[t])
        imp.append(o["kind"] == "impossible")
        informs = o["kind"] in ("upper", "interval", "lower")
        lo.append(o["lo"] if informs else 0.0)
        hi.append(o["hi"] if informs else INF)
        ex.append(threshold_J(recs[t]))
    out = {}
    for i, t in enumerate(order):
        if ex[i] is None:
            out[t] = {"status": "no_threshold", "p": None, "EX_J": None, "median_J": None, "sigma": None}
            continue
        r = FIT.loo_probability(lo, hi, i, ex[i], imp)
        out[t] = {"status": r["status"], "p": r["p"], "EX_J": ex[i],
                  "median_J": None if r["mu"] is None else math.exp(r["mu"]), "sigma": r["sigma"]}
    return out


def in_sample(recs, order, f):
    """In sample: the number of propagations the draw's own fit expects among its tests, the sum of P(D >= EX) over
    the tests with a threshold; None where the draw has no estimate."""
    if f["status"] not in HAS:
        return None
    total, n = 0.0, 0
    for t in order:
        e = threshold_J(recs[t])
        if e is None:
            continue
        total += FIT.p_exceed(f["mu"], f["sigma"], e)
        n += 1
    return {"expected": total, "tests": n}


def scales(archive, ratios, order):
    """What sensitivities (e) and (f) multiply each test's energies by. archive: the tests of
    results/stage18_records.json; ratios: Part A item 2 (`stage18_parta.item2`).
      "e"             the median of the tests' fitted ejected energies over the test's own: the energies as shares of
                      the test's ejected energy, carried back to joules by that median
      "f"             the test's three-dimensional ratio, and 1 where it has none
      "f_connection"  the same, a test without a ratio taking the geometric mean of its connection's ratios
    and "ejected_median_J". A connection none of whose tests has a ratio is an error: no mean is made up."""
    med = float(np.median([float(archive[t]["E_e_J"]) for t in order]))
    r = {t: ratios["tests"][t]["ratio"] for t in order}
    mean = {}
    for c in sorted({archive[t]["connection"] for t in order if r[t] is None}):
        have = [math.log(r[t]) for t in order if archive[t]["connection"] == c and r[t] is not None]
        if not have:
            raise ValueError("no test of the %s connection has a three-dimensional ratio" % c)
        mean[c] = math.exp(sum(have) / len(have))
    return {"ejected_median_J": med,
            "e": {t: med / float(archive[t]["E_e_J"]) for t in order},
            "f": {t: 1.0 if r[t] is None else float(r[t]) for t in order},
            "f_connection": {t: mean[archive[t]["connection"]] if r[t] is None else float(r[t]) for t in order}}


def groups(archive, order):
    """Sensitivity (g)'s two groups, each in the tests' order: the parallel tests and the series tests."""
    return {"g_parallel": [t for t in order if archive[t]["connection"] == "parallel"],
            "g_series": [t for t in order if archive[t]["connection"] == "series"]}


def at_draw(recs, order, i=None, scales=None, groups=None):
    """Everything Part B takes from one joint draw: the registered fit with its statements, each test's threshold,
    leave-one-out, the in-sample count, and the fit under each sensitivity that is a change of the statements:
    (a) to (d), each entry of scales (name -> {test: factor}) and each entry of groups (name -> the tests fitted)."""
    s = statements(recs, order)
    f = fit(s)
    sens = {c: fit(statements(recs, order, change=c), full=False) for c in ("a", "b", "c", "d")}
    for name, sc in (scales or {}).items():
        sens[name] = fit(statements(recs, order, scale=sc), full=False)
    for name, tests in (groups or {}).items():
        sens[name] = fit(statements(recs, list(tests)), full=False)
    return {"i": i, "fit": f, "statements": {k: s[k] for k in ("tests", "lo", "hi", "kind")},
            "EX_J": {t: threshold_J(recs[t]) for t in order}, "loo": loo(recs, order),
            "in_sample": in_sample(recs, order, f), "sens": sens}


# ------------------------------------------------------------------------------------------------ item 1
def one(recs, order, archive, ratios, i=None):
    """`at_draw` with the factors of sensitivities (e) and (f) and the groups of (g) taken from the archive."""
    sc = scales(archive, ratios, order)
    return at_draw(recs, order, i=i, scales={k: sc[k] for k in ("e", "f", "f_connection")},
                   groups=groups(archive, order))


def _estimates(D):
    return [d for d in D if d["fit"]["status"] in HAS]


def item1(D):
    """Item 1 over the joint draws D (each as `at_draw` gives it), without the combined interval."""
    est = [d["fit"] for d in _estimates(D)]
    out = {"draws": len(D), "with_an_estimate": len(est),
           "without_spread": sum(f["status"] == "zero_sigma" for f in est),
           "sigma_at_the_upper_end": sum(bool(f.get("sigma_at_upper_end")) for f in est),
           "contradicted": [{"i": d["i"], "tests": list(d["fit"]["contradicted_by"])} for d in D
                            if d["fit"]["status"] == "contradicted"],
           "without_a_maximum": [d["i"] for d in D if d["fit"]["status"] not in HAS + ("contradicted",)],
           "with_a_test_left_out": [{"i": d["i"], "tests": list(d["fit"]["left_out"])} for d in D
                                    if d["fit"]["left_out"]]}
    if not est:
        out.update(median_J=None, median_share=None, sigma=None, mu_star=None, sigma_star=None, tests_interval=None,
                   inputs_interval=None, np_median_J=None, np_median_over_M=None, ratio_of_ends=None,
                   width_of_sigma=None)
        return out
    med = [f["median_J"] for f in est]
    sg = [f["sigma"] for f in est]
    M, S = float(np.median(med)), float(np.median(sg))
    t_med = [float(np.median([math.exp(f["interval_mu"][e]) for f in est])) for e in ("lo", "hi")]
    t_sg = [float(np.median([f["interval_sigma"][e] for f in est])) for e in ("lo", "hi")]
    n_med = [float(x) for x in np.percentile(med, LEVELS)]
    n_sg = [float(x) for x in np.percentile(sg, LEVELS)]
    npm = float(np.median([f["np"]["median_J"] for f in est]))
    out.update(median_J=M, median_share=M / EJECTED_J, sigma=S, mu_star=math.log(M), sigma_star=S,
               tests_interval={"median_J": t_med, "sigma": t_sg},
               inputs_interval={"median_J": n_med, "sigma": n_sg},
               one_sided={"mu": sum(f["interval_mu"].get("one_sided") is not None for f in est),
                          "sigma": sum(f["interval_sigma"].get("one_sided") is not None for f in est)},
               np_median_J=npm, np_median_over_M=npm / M,
               np_median_is_a_bound=sum(f["np"].get("bound") is not None for f in est),
               ratio_of_ends={"tests": t_med[1] / t_med[0], "inputs": n_med[1] / n_med[0]},
               width_of_sigma={"tests": t_sg[1] - t_sg[0], "inputs": n_sg[1] - n_sg[0]})
    return out


def _curves(D):
    est = _estimates(D)
    cm = [lambda x, d=d: FIT.confidence_mu(d["statements"]["lo"], d["statements"]["hi"], x, d["fit"]) for d in est]
    cs = [lambda x, d=d: FIT.confidence_sigma(d["statements"]["lo"], d["statements"]["hi"], x, d["fit"]) for d in est]
    return cm, cs


def combined(D):
    """The two intervals combined by the predictions' rule: the 2.5 % and 97.5 % points of the equal-weight mixture
    of the confidence curves of the joint draws with an estimate, for mu (and so the median) and for sigma."""
    cm, cs = _curves(D)
    if not cm:
        return {"mu": None, "median_J": None, "sigma": None, "draws": 0}
    mu = [FIT.mixture_quantile(cm, q / 100.0, FIT.MU_LO, FIT.MU_HI) for q in LEVELS]
    sg = [FIT.mixture_quantile(cs, q / 100.0, 0.0, FIT.SIGMA_MAX) for q in LEVELS]
    return {"mu": mu, "median_J": [math.exp(x) for x in mu], "sigma": sg, "draws": len(cm)}


# ------------------------------------------------------------------------------------------------ item 2
def quantile_sigma(lo, hi, f, u):
    """The u-th quantile of one draw's confidence curve of sigma: the lowest sigma at which the curve reaches u. A
    fit without spread holds half the curve at zero."""
    return FIT.mixture_quantile([lambda x: FIT.confidence_sigma(lo, hi, x, f)], u, 0.0, FIT.SIGMA_MAX)


def quantile_mu_at(lo, hi, sigma, v):
    """The v-th quantile of one draw's confidence curve of mu at one sigma: Phi of the signed root of twice the fall
    of the log-likelihood at that sigma from its largest value over mu. A sigma of zero is taken at the lowest
    spread the profile is evaluated at."""
    s = max(float(sigma), FIT.SIGMA_MIN)
    ll = FIT._ll_fun(*FIT._informative(lo, hi))
    top, at = FIT._max_over_mu(ll, s)

    def c(x):
        r = math.sqrt(2.0 * max(top - float(ll(x, s)), 0.0))
        return float(ndtr(r if x >= at else -r))
    return FIT.mixture_quantile([c], v, FIT.MU_LO, FIT.MU_HI)


def replicates(D, n=N_REPLICATES, stream=REPLICATES):
    """The replicates (mu_b, sigma_b): from the stream, n joint draws with an estimate picked at random, then n
    uniforms u and n uniforms v; sigma_b is the u-th quantile of the picked draw's confidence curve of sigma and
    mu_b the v-th quantile of its confidence curve of mu at that sigma."""
    est = _estimates(D)
    rng = np.random.default_rng(list(stream))
    pick = rng.integers(0, len(est), size=n)
    u, v = rng.random(n), rng.random(n)
    mu, sg = [], []
    for k in range(n):
        d = est[pick[k]]
        lo, hi = d["statements"]["lo"], d["statements"]["hi"]
        s = quantile_sigma(lo, hi, d["fit"], float(u[k]))
        sg.append(float(s))
        mu.append(float(quantile_mu_at(lo, hi, s, float(v[k]))))
    return {"n": n, "stream": list(stream), "draw": [est[k]["i"] for k in pick], "u": [float(x) for x in u],
            "v": [float(x) for x in v], "mu": mu, "sigma": sg}


def curve(mu, sigma, energies):
    """P(D >= E) at each energy for D log-normal with median exp(mu) and spread sigma."""
    return [FIT.p_exceed(mu, sigma, E) for E in energies]


def band(mus, sigmas, energies):
    """The 2.5 and 97.5 percentiles, energy by energy, of P(D >= E) over the given pairs (mu, sigma)."""
    P = np.array([curve(m, s, energies) for m, s in zip(mus, sigmas)])
    lo, hi = np.percentile(P, LEVELS, axis=0)
    return [float(x) for x in lo], [float(x) for x in hi]


def np_curve(est, energies):
    """P(D >= E) under a nonparametric estimate: the mass of the cells whose value lies at or above E, a cell's value
    being `stage18_fit.np_quantile`'s (the middle in the logarithm; the upper end of a cell that starts at zero; the
    lower end of a cell without an upper end)."""
    val = []
    for a, b in est["cells"]:
        val.append(b if a <= 0 else (a if not math.isfinite(b) else math.sqrt(a * b)))
    return [float(sum(m for x, m in zip(val, est["mass"]) if x >= E)) for E in energies]


def item2(D, reps, mu_star, sigma_star, energies=None):
    """Item 2: the curve at the central values, its band over the replicates, the inputs' band (over the joint
    draws' own fits) and the nonparametric curve (the median over the joint draws, energy by energy)."""
    E = list(ENERGIES_J if energies is None else energies)
    est = [d["fit"] for d in _estimates(D)]
    lo, hi = band(reps["mu"], reps["sigma"], E)
    ilo, ihi = band([f["mu"] for f in est], [f["sigma"] for f in est], E)
    npc = np.median(np.array([np_curve(f["np"], E) for f in est]), axis=0)
    return {"energies_J": E, "curve": curve(mu_star, sigma_star, E), "band": [lo, hi], "inputs_band": [ilo, ihi],
            "np_curve": [float(x) for x in npc], "replicates": len(reps["mu"]), "draws": len(est)}


# ------------------------------------------------------------------------------------------------ item 3
def item3(D, order, outcomes):
    """Item 3: each test's leave-one-out probability, the mean over the joint draws at which it has one; the scores
    beside the comparator's; and, in sample, the number of propagations expected, averaged over the joint draws with
    an estimate. A draw at which a search failed has a sum over fewer tests than the outcomes it stands against: it
    is left out of that average and named."""
    y = [bool(v) for v in outcomes]
    p, used = [], []
    for t in order:
        v = [d["loo"][t]["p"] for d in D if d["loo"][t]["p"] is not None]
        used.append(len(v))
        p.append(sum(v) / len(v) if v else None)
    cp = FIT.comparator(y)
    out = {"tests": list(order), "outcomes": y, "p": p, "draws_used": used, "draws": len(D), "comparator_p": cp,
           "comparator": FIT.scores(cp, y), "observed": int(sum(y))}
    if any(x is None for x in p):
        out.update(loo=None, difference_log=None)
    else:
        out["loo"] = FIT.scores(p, y)
        out["difference_log"] = out["loo"]["log"] - out["comparator"]["log"]
    whole = [d for d in D if d["in_sample"] is not None and d["in_sample"]["tests"] == len(order)]
    ins = [d["in_sample"]["expected"] for d in whole]
    out["in_sample_expected"] = sum(ins) / len(ins) if ins else None
    out["in_sample_draws"] = len(ins)
    out["in_sample_left_out"] = [d["i"] for d in D if d["in_sample"] is not None and d not in whole]
    return out


# ------------------------------------------------------------------------------------------------ item 4
def _weighted(D, enter, key, inputs, lnh):
    lw = [None if D[k]["fit"]["status"] == "contradicted" else D[k]["fit"][key] for k in enter]
    top = max([x for x in lw if x is not None], default=0.0)
    w = np.array([0.0 if x is None else math.exp(x - top) for x in lw])
    ess = float(w.sum() ** 2 / (w ** 2).sum()) if w.sum() > 0 else 0.0

    def move(x):
        x = np.asarray(x, float)
        return float((np.sum(w * x[enter]) / w.sum() - x.mean()) / x.std(ddof=1))
    moves = {name: move(x) for name, x in inputs.items()} if w.sum() > 0 else {}
    contacts = {t: move(x) for t, x in lnh.items()} if w.sum() > 0 else {}
    largest = max(contacts, key=lambda t: abs(contacts[t])) if contacts else None
    return {"ess": ess, "ess_fraction": ess / len(D), "moves": moves, "contact_moves": contacts,
            "largest_contact_move": None if largest is None else {"test": largest, "move": contacts[largest]}}


def item4(D, inputs, lnh):
    """Item 4: the joint draws weighted by their maximised likelihood, each bracket as a density (`fit`'s
    log_weight), a contradicted draw with the weight zero; a draw with a test left out, or with no maximum, is left
    out of the weighted analysis and counted. The effective number of draws, (sum w)^2 / sum w^2, as a fraction of
    the completed draws; the weighted mean of each input less the unweighted one, in units of the unweighted standard
    deviation over the completed draws (inputs: name -> its values over D; lnh: test -> ln h_c over D). Beside
    them, the same under the raw likelihood's weights."""
    enter = [k for k, d in enumerate(D) if not d["fit"]["left_out"] and d["fit"]["status"] in HAS + ("contradicted",)]
    out = {"completed": len(D), "entered": len(enter),
           "contradicted": sum(D[k]["fit"]["status"] == "contradicted" for k in enter),
           "left_out": [d["i"] for d in D if d["fit"]["left_out"]],
           "without_a_maximum": [d["i"] for d in D if not d["fit"]["left_out"]
                                 and d["fit"]["status"] not in HAS + ("contradicted",)]}
    out.update(_weighted(D, enter, "log_weight", inputs, lnh))
    out["raw"] = _weighted(D, enter, "loglik", inputs, lnh)
    return out


# ------------------------------------------------------------------------------------------------ item 5
def _median_under(D, name):
    v = [d["sens"][name] for d in D if name in d.get("sens", {}) and d["sens"][name]["status"] in HAS]
    if not v:
        return None, None, 0
    return float(np.median([x["median_J"] for x in v])), float(np.median([x["sigma"] for x in v])), len(v)


def item5(D, M, S, ejected_median_J):
    """Item 5, the sensitivities that are a fit made again at every joint draw: each one's median, taken as M is
    over the draws at which its own fit has an estimate, and its move M_s / M - 1. (c) also the fall of the spread;
    (e) the median share (its statements were multiplied by the median ejected energy over each test's own) and the
    spread over S; (g) the parallel median over the series one. Where S is zero the fall and the ratio are None."""
    out = {}
    for name in ("a", "b", "c", "d", "e", "f", "f_connection"):
        m, s, n = _median_under(D, name)
        out[name] = {"draws": n, "median_J": m, "sigma": s, "move": None if n == 0 else m / M - 1.0}
    if out["c"]["draws"]:
        out["c"]["fall_of_sigma"] = None if S == 0 else 1.0 - out["c"]["sigma"] / S
    if out["e"]["draws"]:
        out["e"]["median_share"] = out["e"]["median_J"] / ejected_median_J
        out["e"]["sigma_over_S"] = None if S == 0 else out["e"]["sigma"] / S
        out["e"]["ejected_median_J"] = ejected_median_J
    mp, sp, n_p = _median_under(D, "g_parallel")
    ms, ss, n_s = _median_under(D, "g_series")
    out["g"] = {"draws": [n_p, n_s], "parallel_J": mp, "series_J": ms, "parallel_sigma": sp, "series_sigma": ss,
                "parallel_over_series": None if not (n_p and n_s) else mp / ms}
    return out


def sensitivity_h(D, lnh, tests):
    """Item 5 (h), the contact weighted to a density uniform in the conductance. First-order, the registered
    reading: mu_j regressed by least squares on the tests' ln h_c (lnh: one row a draw of D, one column a test) over
    the joint draws with an estimate, and the median moved by exp(CONTACT_SHIFT times the sum of the slopes). Beside
    it the exact weighting, the product over the tests of h_c: its effective number of draws and the weighted median
    of the medians (the lowest at which the cumulated weight reaches half)."""
    rows = [k for k, d in enumerate(D) if d["fit"]["status"] in HAS]
    L = np.asarray(lnh, float)[rows]
    mu = np.array([D[k]["fit"]["mu"] for k in rows])
    n, p = L.shape
    out = {"tests": list(tests), "draws": n, "shift": CONTACT_SHIFT}
    if n <= p + 1:
        out.update(slopes=None, sum_of_slopes=None, move=None,
                   not_computed="fewer draws with an estimate than the regression needs (%d against %d)"
                   % (n, p + 2))
    else:
        X = np.column_stack([np.ones(n), L])
        coef, _, rank, _ = np.linalg.lstsq(X, mu, rcond=None)
        res = mu - X @ coef
        total = float(np.sum(coef[1:]))
        out.update(slopes=[float(x) for x in coef[1:]], sum_of_slopes=total, intercept=float(coef[0]),
                   rank=int(rank), residual_sd=float(np.sqrt(np.sum(res ** 2) / (n - p - 1))),
                   move=math.exp(CONTACT_SHIFT * total) - 1.0)
    if n:
        s = L.sum(axis=1)
        w = np.exp(s - s.max())
        med = np.exp(mu)
        o = np.argsort(med, kind="stable")
        k = int(np.searchsorted(np.cumsum(w[o]), 0.5 * w.sum(), side="left"))
        ess = float(w.sum() ** 2 / (w ** 2).sum())
        out["exact"] = {"ess": ess, "ess_fraction": ess / n, "median_J": float(med[o][k]),
                        "move": float(med[o][k] / np.median(med) - 1.0)}
    return out


def sensitivity_i(table, nominal, order):
    """Item 5 (i), at the nominal draw only: the needs under constant power over 240 s (the archive's, by step 16's
    rule) fitted alone, against the same tests' needs under the pulse (Part A0's searches) fitted alone."""
    tests, pl, ph, al, ah = [], [], [], [], []
    for t in order:
        need = nominal[t].get("need")
        x = (table[t].get("xs_240") or {}).get("need")
        if not table[t]["propagated"] or x is None or need is None or need["status"] != "bracket":
            continue
        b = x["by_step16s_rule_from_the_archives_runs"]
        tests.append(t)
        pl.append(float(need["lo_J"]))
        ph.append(float(need["hi_J"]))
        al.append(float(b["lo_J"]))
        ah.append(float(b["hi_J"]))
    fp, fa = FIT.mle(pl, ph), FIT.mle(al, ah)
    keep = ("status", "mu", "sigma", "median_J", "loglik")
    out = {"tests": tests, "pulse": {k: fp[k] for k in keep}, "over_240_s": {k: fa[k] for k in keep},
           "median_higher_by": None, "spread_ratio": None}
    if fp["status"] in HAS and fa["status"] in HAS:
        out["median_higher_by"] = math.exp(fa["mu"] - fp["mu"]) - 1.0
        out["spread_ratio"] = fa["sigma"] / fp["sigma"] if fp["sigma"] > 0 else None
    return out



def nominal(archive, recs, order):
    """The fit at the nominal draw: Part B's items made on that one draw, each by the function that makes it over
    the joint draws, the three-dimensional ratios of Part A item 2, and sensitivity (i)."""
    import stage18_parta as PA
    ratios = PA.item2(archive, recs, order)
    d = one(recs, order, archive, ratios, i="nominal")
    i1 = item1([d])
    med = scales(archive, ratios, order)["ejected_median_J"]
    return {"draw": d, "ratios": ratios, "ejected_median_J": med, "item1": i1,
            "item3": item3([d], order, [archive[t]["propagated"] for t in order]),
            "item5": item5([d], i1["median_J"], i1["sigma"], med),
            "i": sensitivity_i(archive, recs, order)}


def nominal_file(path, archive, searches, order):
    """Writes the nominal draw's record to path and returns it. searches: Part A0's, keyed ("nominal", test)."""
    out = {"what": "Stage 18, Part B at the nominal draw alone: the fit of the sixteen tests' statements, the items "
                   "of Part B made on that one draw by the functions that make them over the joint draws, the "
                   "three-dimensional ratios of Part A item 2, and sensitivity (i). The registered statistics are "
                   "those over the joint draws; this is the first outcome made after the predictions' push.",
           "made_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tests": list(order),
           "nominal": nominal(archive, {t: searches[("nominal", t)] for t in order}, order)}
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    return out


if __name__ == "__main__":
    import argparse
    import stage15_inputs as IN15
    import stage18_parta as PA
    import stage18_run as RUN
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("nominal",))
    a = ap.parse_args()
    if a.cmd == "nominal":
        res = nominal_file(os.path.join(RUN.RES, "stage18_partb_nominal.json"), PA.read_archive(),
                           RUN.searches("a0"), IN15.TEST_ORDER)
        print("wrote results/stage18_partb_nominal.json", res["made_utc"])
