"""Stage 18, Part A0.2, the gate: what the estimator of src/stage18_fit.py returns on synthetic sets of sixteen tests
whose delivered heat is drawn from a known log-normal (Brief 37; DECISIONS.md D212; note/stage18_method.md).

The synthetic truth. Each of the sixteen tests keeps its archived cross-section threshold at the nominal draw, EX_i
(the midpoint of Stage 15's A2 bracket; results/stage15_cross_section.json). Its delivered heat D_i is drawn from the
log-normal with median exp(mu) and spread sigma, independently over tests. A test whose D_i reaches EX_i propagates
and is observed as the search would observe it: the search's own rule (`stage18_search.search`, unchanged) is run on
a stand-in neighbour that runs away at or above EX_i and runs away by the measured time at or above D_i, and returns
the need's bracket, which holds D_i. A test whose D_i falls short is observed as the upper bound at EX_i. The median
at each spread is the mu at which nine of the sixteen propagate in expectation, sum_i P(D >= EX_i) = 9.

Two arms at each spread, 1,000 sets each:
  registered     sets drawn until 1,000 have exactly nine brackets and seven upper bounds, the nominal draw's
                 pattern by count; which tests propagate is free, because fixing them would condition on sixteen
                 outcomes that the likelihood treats as data.
  unconditional  the first 1,000 sets as drawn, whatever their number of brackets, beside it.
The spreads are 0.1, 0.25 and 0.5: the logarithms of the nine archived needs have a standard deviation of 0.23, and
the three bracket it by a factor of about two either way.

On each set: the log-normal's fit with the 95 % profile intervals of mu and of sigma, and the nonparametric estimate
with its median, the likelihood-ratio interval of the median and a spread read from it (half the distance, in the
logarithm, between its 15.87 % and 84.13 % points; no interval). Over the sets of an arm: the bias of each estimate
(its mean less the truth), its standard deviation, and how often each interval holds the truth. A set on which an
estimate raises is recorded with the error and counts as a set with no fit and no interval of that kind.

Acceptance, fixed in this file before the gate was first run (and in DECISIONS.md D212 and the note). At each of
the three spreads, in the registered arm:
  fitted       at least 99 % of the sets give a fit with a spread and two-sided intervals of mu and of sigma;
  cover_mu     the 95 % interval of mu holds the truth in 0.90 to 0.99 of the sets;
  cover_sigma  the 95 % interval of sigma holds the truth in 0.90 to 0.99 of the sets;
  bias_mu      |mean(mu-hat) - mu| is at most a quarter of mu-hat's standard deviation over the sets;
  bias_sigma   |mean(sigma-hat) - sigma| is at most a half of sigma-hat's standard deviation over the sets;
  np_cover     the nonparametric median's interval holds the truth in at least 0.85 of the sets;
  np_bias      |mean(ln of the nonparametric median) - mu| is at most its standard deviation over the sets.
The gate passes when all seven lines pass at all three spreads. The reasons for the limits are in D212 (8): a
likelihood-ratio interval from sixteen values covers 0.94 where the values are exact, and the sign test's interval,
which the nonparametric one becomes on exact values, covers 0.89 to 0.96 as the number of values runs from 9 to 16;
the fit's spread is biased low by about a quarter of its standard deviation on sixteen exact values. The unconditional
arm is reported beside the registered one and does not enter the verdict.

The rule above is attempt 1's, and attempt 1 failed it on one line: mu's interval held the truth in 0.999 and 1.000
of the sets with nine brackets at the spreads 0.25 and 0.5, above 0.99 (DECISIONS.md D217, with the reading of that
attempt's sets in results/stage18_gate_reading_attempt1.json). The interval was not too wide to be the profile's: it
had the same width on the sets as drawn, where it held the truth in 0.930 to 0.935. Holding the sets to nine brackets
at the median that gives nine in expectation fixes the number of propagations, which carries most of what a set says
about the median, at its expected value, and the estimates of such sets lie closer to the truth than the interval,
which must hold for any number of propagations, is wide. The rule of a later attempt, registered in D217 before that
attempt is run, changes that one line and adds one:
  cover_mu           on the sets with nine brackets, the 95 % interval of mu holds the truth in at least 0.90 of
                     the sets, with no upper limit;
  cover_mu_as_drawn  on the sets as drawn, the 95 % interval of mu holds the truth in 0.90 to 0.99 of the sets.
The other six lines stand as they are, on the sets with nine brackets. A later attempt draws its own sets, from the
streams SEED + (attempt, k, arm) where attempt 1 drew from SEED + (k, arm), so that the changed rule is not scored on
the sets it was written after.

What the gate reads off, whatever its verdict:
  the smallest spread told from zero   over sets drawn with the median midway, in the logarithm, between the ninth
      and the tenth threshold in order (where a spread near zero gives nine propagations) at spreads 0.003, 0.005,
      0.01, 0.02, 0.03 and 0.05: the share of 1,000 sets with nine brackets in which no one energy lies in every
      bracket and under every bound, so that the likelihood at no spread is zero; the smallest of the six at which
      that share is at least 0.95.
  the width of the interval on the median   the median over sets of the ratio of the upper to the lower end of the
      95 % interval of exp(mu), at each of the three spreads, and the same for the nonparametric median.

Attempts (results/stage18_gate_attempts.json): the rule above, the seeds and the code's hashes are part of each
attempt's record, and an attempt's files are never overwritten.

Run: python3 src/stage18_gate.py --attempt N [--workers 4]
"""
import argparse
import csv
import hashlib
import json
import math
import multiprocessing
import os
import sys
import time

import numpy as np
from scipy.optimize import brentq

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import stage15_inputs as IN15              # noqa: E402
import stage17_models as MD                # noqa: E402
import stage18_fit as FIT                  # noqa: E402
import stage18_search as SR                # noqa: E402

RES = os.path.join(ROOT, "results")
SIGMAS = (0.1, 0.25, 0.5)
SCAN = (0.003, 0.005, 0.01, 0.02, 0.03, 0.05)
N_SETS = 1000
K = 9                                      # the tests that propagated, of sixteen
SEED = (20261212, 18)
T_M_STAND_IN = 200.0                       # a measured time for a test the paper classes as not propagated
LIMITS = {"fitted": 0.99, "cover": (0.90, 0.99), "bias_mu_sd": 0.25, "bias_sigma_sd": 0.5, "np_cover": 0.85,
          "np_bias_sd": 1.0, "told_from_zero": 0.95}
Q_LO, Q_HI = 0.15865525393145707, 0.8413447460685429       # Phi(-1) and Phi(1)


# ------------------------------------------------------------------------------------------------ the truth
def archive_tests():
    """The sixteen tests in the archive's order, each with its archived cross-section threshold at the nominal
    draw (Stage 15, A2), its bracket, its ejected energy and, where it propagated, its measured time."""
    xs = json.load(open(os.path.join(RES, "stage15_cross_section.json")))
    a2 = {r["test"]: r for r in xs["A2"] if r["shape"] == "tri"}
    T = IN15.tests()
    return [{"test": t, "EX_J": float(a2[t]["E_star_J"]), "lo_J": float(a2[t]["lo_J"]), "hi_J": float(a2[t]["hi_J"]),
             "E_e_J": float(IN15.e_e(t)), "propagated": bool(T[t]["propagated"]),
             "t_m_s": float(T[t]["time_s"]) if T[t]["propagated"] else None} for t in IN15.TEST_ORDER]


def mu_for(sigma, EX, k):
    """The mu at which k of the tests propagate in expectation: sum_i P(D >= EX_i) = k."""
    f = lambda mu: sum(FIT.p_exceed(mu, sigma, e) for e in EX) - k
    return brentq(f, math.log(min(EX)) - 10.0 * sigma - 1.0, math.log(max(EX)) + 10.0 * sigma + 1.0, xtol=1e-13)


def mu_scan(EX, k=K):
    """The median, in the logarithm, midway between the k-th and the (k+1)-th threshold in order."""
    s = sorted(EX)
    return 0.5 * (math.log(s[k - 1]) + math.log(s[k]))


def observe(t, D):
    """What the search says of a test whose delivered heat is D: (0, EX] where D falls short of the threshold; the
    need's bracket, by the search's own rule on a stand-in, where it reaches it."""
    if D < t["EX_J"]:
        return 0.0, t["EX_J"]
    t_m = t["t_m_s"] if t["t_m_s"] is not None else T_M_STAND_IN

    def run_at(E):
        event = E >= t["EX_J"]
        return {"event": event, "t_s": ((t_m - 100.0) if E >= D else (t_m + 100.0)) if event else None,
                "peak_C": None}
    need = SR.search(run_at, t_m=t_m, E_e=t["E_e_J"])["need"]
    if need["status"] != "bracket":
        raise RuntimeError("the stand-in's search ended %r for %s at D = %r" % (need["status"], t["test"], D))
    return need["lo_J"], need["hi_J"]


def synthetic_set(rng, mu, sigma, tests):
    D = np.exp(mu + sigma * rng.standard_normal(len(tests)))
    obs = [observe(t, float(d)) for t, d in zip(tests, D)]
    prop = [bool(d >= t["EX_J"]) for t, d in zip(tests, D)]
    return {"D": [float(d) for d in D], "propagated": prop, "lo": [o[0] for o in obs], "hi": [o[1] for o in obs],
            "n_brackets": int(sum(prop))}


def told_from_zero(lo, hi):
    """True where no one energy lies in every bracket and under every bound."""
    return not (max(lo) < min(hi))


# ------------------------------------------------------------------------------------------------ one set
def fit_set(obs):
    """One set's record: the log-normal's fit with its two intervals, and the nonparametric estimate. An estimate
    that raises on a set is recorded with the error's own words ("error" for the log-normal's, "np_error" for the
    nonparametric one) and leaves the other's record standing; such a set has no estimate and no interval of that
    kind, and counts against the gate."""
    lo, hi = obs
    rec = {"status": "error", "error": None, "mu": None, "sigma": None, "mu_lo": None, "mu_hi": None,
           "sigma_lo": None, "sigma_hi": None, "two_sided": False, "ratio_median": None,
           "n_brackets": int(sum(1 for a in lo if a > 0)), "told_from_zero": bool(told_from_zero(lo, hi)),
           "np_error": None, "np_ln_median": None, "np_bound": None, "np_lo": None, "np_hi": None,
           "np_spread": None, "np_ratio_median": None}
    try:
        f = FIT.mle(lo, hi)
        new = {"status": f["status"], "mu": f["mu"], "sigma": f["sigma"]}
        if f["status"] in ("fit", "zero_sigma"):
            im, isg = FIT.interval_mu(lo, hi, f), FIT.interval_sigma(lo, hi, f)
            new.update(mu_lo=im["lo"], mu_hi=im["hi"], sigma_lo=isg["lo"], sigma_hi=isg["hi"],
                       two_sided=bool(im["one_sided"] is None and isg["one_sided"] is None),
                       ratio_median=math.exp(im["hi"] - im["lo"]))
        rec.update(new)
    except Exception as e:                              # recorded, never dropped: the set counts against the gate
        rec["error"] = "%s: %s" % (type(e).__name__, e)
    try:
        est = FIT.npmle(lo, hi)
        q, ni = FIT.np_quantile(est, 0.5), FIT.np_median_interval(lo, hi, est)
        a, b = FIT.np_quantile(est, Q_LO), FIT.np_quantile(est, Q_HI)
        ok = all(x["value"] > 0 and math.isfinite(x["value"]) for x in (q, a, b))
        rec.update(np_ln_median=math.log(q["value"]) if q["value"] > 0 and math.isfinite(q["value"]) else None,
                   np_bound=q["bound"], np_lo=ni["lo"], np_hi=ni["hi"],
                   np_spread=0.5 * (math.log(b["value"]) - math.log(a["value"])) if ok else None,
                   np_ratio_median=(ni["hi"] / ni["lo"]) if ni["lo"] and ni["lo"] > 0 and math.isfinite(ni["hi"])
                   else None)
    except Exception as e:
        rec["np_error"] = "%s: %s" % (type(e).__name__, e)
    return rec


# ------------------------------------------------------------------------------------------------ over sets
def _sd(x):
    return float(np.std(x, ddof=1)) if len(x) > 1 else None


def _med(x):
    x = [v for v in x if v is not None]
    return float(np.median(x)) if x else None


def summary(recs, mu, sigma):
    """The gate's statistics over the sets of one arm at one spread. An estimate's bias and standard deviation are
    over the sets that have one; a coverage is over every set, a set with no interval counting as a miss, and an end
    of an interval counts as inside."""
    n = len(recs)
    have = [r for r in recs if r["status"] in ("fit", "zero_sigma")]
    m = [r["mu"] for r in have]
    s = [r["sigma"] for r in have]
    nm = [r["np_ln_median"] for r in recs if r["np_ln_median"] is not None]
    ns = [r["np_spread"] for r in recs if r.get("np_spread") is not None]
    tol = 1e-12
    inside = lambda a, x, b: a is not None and b is not None and a - tol <= x <= b + tol
    return {"n": n, "n_with_an_estimate": len(have),
            "n_errors": sum(1 for r in recs if r["status"] == "error"),
            "np_n_errors": sum(1 for r in recs if r.get("np_error")),
            "share_fit_two_sided": sum(1 for r in recs if r["status"] == "fit" and r["two_sided"]) / n,
            "n_zero_sigma": sum(1 for r in recs if r["status"] == "zero_sigma"),
            "bias_mu": float(np.mean(m)) - mu, "sd_mu": _sd(m),
            "cover_mu": sum(1 for r in have if inside(r["mu_lo"], mu, r["mu_hi"])) / n,
            "bias_sigma": float(np.mean(s)) - sigma, "sd_sigma": _sd(s),
            "mean_sigma_over_truth": float(np.mean(s)) / sigma,
            "cover_sigma": sum(1 for r in have if inside(r["sigma_lo"], sigma, r["sigma_hi"])) / n,
            "median_sigma_lo_over_truth": _med([r["sigma_lo"] / sigma for r in have if r["sigma_lo"] is not None]),
            "median_sigma_hi_over_truth": _med([r["sigma_hi"] / sigma for r in have if r["sigma_hi"] is not None]),
            "median_ratio_of_the_medians_interval": _med([r.get("ratio_median") for r in have]),
            "np_n": len(nm), "np_bias": float(np.mean(nm)) - mu, "np_sd": _sd(nm),
            "np_cover": sum(1 for r in recs if inside(r["np_lo"], math.exp(mu), r["np_hi"])) / n,
            "np_n_median_bounded_on_one_side": sum(1 for r in recs if r.get("np_bound")),
            "np_spread_mean_over_truth": (float(np.mean(ns)) / sigma) if ns else None,
            "np_median_ratio_of_the_medians_interval": _med([r.get("np_ratio_median") for r in recs])}


def verdict(s):
    """The registered rule on one spread's summary of the registered arm."""
    L = LIMITS
    tol = 1e-12
    lines = {"fitted": s["share_fit_two_sided"] >= L["fitted"] - tol,
             "cover_mu": L["cover"][0] - tol <= s["cover_mu"] <= L["cover"][1] + tol,
             "cover_sigma": L["cover"][0] - tol <= s["cover_sigma"] <= L["cover"][1] + tol,
             "bias_mu": abs(s["bias_mu"]) <= L["bias_mu_sd"] * s["sd_mu"] + tol,
             "bias_sigma": abs(s["bias_sigma"]) <= L["bias_sigma_sd"] * s["sd_sigma"] + tol,
             "np_cover": s["np_cover"] >= L["np_cover"] - tol,
             "np_bias": abs(s["np_bias"]) <= L["np_bias_sd"] * s["np_sd"] + tol}
    lines = {k: bool(v) for k, v in lines.items()}
    return {"lines": lines, "passes": all(lines.values())}


def verdict2(reg, unc):
    """The rule of a later attempt on one spread's two summaries (D217): the registered rule's lines on the sets
    with nine brackets, mu's coverage there held from below only; and mu's coverage on the sets as drawn, held from
    both sides."""
    L = LIMITS
    tol = 1e-12
    lines = dict(verdict(reg)["lines"])
    lines["cover_mu"] = bool(reg["cover_mu"] >= L["cover"][0] - tol)
    lines["cover_mu_as_drawn"] = bool(L["cover"][0] - tol <= unc["cover_mu"] <= L["cover"][1] + tol)
    return dict(lines=lines, passes=all(lines.values()))


def verdict_of(attempt, block):
    """An attempt's verdict at one spread: attempt 1 by the rule registered before it (D212), a later one by D217's."""
    if attempt == 1:
        return verdict(block["registered"])
    return verdict2(block["registered"], block["unconditional"])


def seed_of(attempt, k, arm):
    """The stream of one arm: attempt 1's are SEED + (k, arm), as it ran; a later attempt draws its own sets."""
    return SEED + ((k, arm) if attempt == 1 else (attempt, k, arm))


def row_of(rec, arm, sigma, mu, j):
    """One set's row in the gate's table: the truth as mu and sigma, the estimates as mu_hat and sigma_hat."""
    row = {c: v for c, v in rec.items() if c not in ("mu", "sigma")}
    return dict(row, part="gate", arm=arm, sigma=sigma, mu=mu, set=j, mu_hat=rec["mu"], sigma_hat=rec["sigma"])


def draw_sets(seed, mu, sigma, tests, n_sets, nine_only):
    """n_sets sets from one stream; with nine_only, sets are drawn until n_sets have exactly nine brackets."""
    rng = np.random.default_rng(list(seed))
    sets, drawn, counts = [], 0, {}
    while len(sets) < n_sets:
        s = synthetic_set(rng, mu, sigma, tests)
        drawn += 1
        counts[s["n_brackets"]] = counts.get(s["n_brackets"], 0) + 1
        if not nine_only or s["n_brackets"] == K:
            sets.append(s)
        if drawn > 1000 * n_sets:
            raise RuntimeError("fewer than one set in a thousand has nine brackets")
    return sets, drawn, {str(k): v for k, v in sorted(counts.items())}


def _sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def run(attempt, workers):
    out_json = os.path.join(RES, "stage18_gate_attempt%d.json" % attempt)
    out_csv = os.path.join(RES, "stage18_gate_sets_attempt%d.csv" % attempt)
    if os.path.exists(out_json) or os.path.exists(out_csv):
        raise SystemExit("attempt %d has its files already; an attempt is never overwritten" % attempt)
    t0 = time.time()
    tests = archive_tests()
    EX = [t["EX_J"] for t in tests]
    out = {"what": "Stage 18, Part A0.2: the gate of the estimator on synthetic sets of sixteen tests",
           "attempt": attempt, "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "rule": "D212 (8)" if attempt == 1 else "D217 (5)",
           "streams": "SEED + (k, arm)" if attempt == 1 else "SEED + (attempt, k, arm)",
           "limits": LIMITS, "n_sets": N_SETS, "seed": list(SEED), "sigmas": list(SIGMAS), "scan_sigmas": list(SCAN),
           "thresholds_J": {t["test"]: t["EX_J"] for t in tests},
           "code_sha256": {f: _sha(os.path.join(HERE, f)) for f in ("stage18_fit.py", "stage18_gate.py",
                                                                    "stage18_search.py", "stage17_models.py")},
           "machine": MD.machine(), "workers": workers, "spreads": {}, "scan": {}}
    rows = []
    pool = multiprocessing.Pool(workers)
    try:
        for k, sigma in enumerate(SIGMAS):
            mu = mu_for(sigma, EX, K)
            block = {"mu": mu, "median_J": math.exp(mu), "sigma": sigma}
            for arm, nine_only in (("registered", True), ("unconditional", False)):
                sets, drawn, counts = draw_sets(seed_of(attempt, k, 0 if nine_only else 1), mu, sigma, tests,
                                                N_SETS, nine_only)
                recs = pool.map(fit_set, [(s["lo"], s["hi"]) for s in sets], chunksize=10)
                block[arm] = dict(summary(recs, mu, sigma), sets_drawn=drawn, sets_by_number_of_brackets=counts)
                rows.extend(row_of(r, arm, sigma, mu, j) for j, r in enumerate(recs))
                print("sigma %.3f %-13s done at %.0f s" % (sigma, arm, time.time() - t0), flush=True)
            block["verdict"] = verdict_of(attempt, block)
            out["spreads"]["%g" % sigma] = block
        mu = mu_scan(EX)
        for k, sigma in enumerate(SCAN):
            sets, drawn, counts = draw_sets(seed_of(attempt, 100 + k, 0), mu, sigma, tests, N_SETS, True)
            told = [told_from_zero(s["lo"], s["hi"]) for s in sets]
            out["scan"]["%g" % sigma] = {"mu": mu, "median_J": math.exp(mu), "sigma": sigma, "n": len(sets),
                                         "sets_drawn": drawn, "sets_by_number_of_brackets": counts,
                                         "share_told_from_zero": sum(told) / len(told)}
            for j, (s, t) in enumerate(zip(sets, told)):
                rows.append({"part": "scan", "arm": "registered", "sigma": sigma, "mu": mu, "set": j,
                             "n_brackets": s["n_brackets"], "told_from_zero": t})
    finally:
        pool.close()
        pool.join()
    told = [s for s in SCAN if out["scan"]["%g" % s]["share_told_from_zero"] >= LIMITS["told_from_zero"]]
    out["smallest_sigma_told_from_zero"] = min(told) if told else None
    out["passes"] = all(b["verdict"]["passes"] for b in out["spreads"].values())
    out["wall_s"] = time.time() - t0
    out["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    cols = ["part", "arm", "sigma", "mu", "set", "n_brackets", "told_from_zero", "status", "mu_hat", "sigma_hat",
            "mu_lo", "mu_hi", "sigma_lo", "sigma_hi", "two_sided", "ratio_median", "np_ln_median", "np_bound",
            "np_lo", "np_hi", "np_spread", "np_ratio_median", "error", "np_error"]
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c) for c in cols])
    json.dump(out, open(out_json, "w"), indent=1, sort_keys=True, default=float)
    log = os.path.join(RES, "stage18_gate_attempts.json")
    attempts = json.load(open(log)) if os.path.exists(log) else []
    attempts.append({"attempt": attempt, "started_utc": out["started_utc"], "finished_utc": out["finished_utc"],
                     "passes": out["passes"], "rule": out["rule"], "code_sha256": out["code_sha256"],
                     "lines": {s: b["verdict"]["lines"] for s, b in out["spreads"].items()},
                     "file": os.path.basename(out_json)})
    json.dump(attempts, open(log, "w"), indent=1, sort_keys=True)
    print("gate attempt %d: %s in %.0f s" % (attempt, "PASSES" if out["passes"] else "FAILS", out["wall_s"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--attempt", type=int, required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    run(a.attempt, a.workers)


if __name__ == "__main__":
    main()
