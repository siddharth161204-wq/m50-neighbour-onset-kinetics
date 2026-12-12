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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["gate"])
    ap.add_argument("--attempt", type=int, required=True)
    ap.add_argument("--res", default=RES)
    a = ap.parse_args(argv)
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
