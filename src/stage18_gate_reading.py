"""Stage 18, Part A0.2: the reading of a gate attempt's sets by their number of propagations (DECISIONS.md D217).

Attempt 1 of the gate (src/stage18_gate.py) failed one line: on the sets held to nine brackets the 95 % interval of mu
held the truth more often than 0.99 at the spreads 0.25 and 0.5. This script reads the table of sets that an attempt
wrote (results/stage18_gate_sets_attemptN.csv) and fits nothing: for each spread and each arm it gives how often mu's
interval holds the truth and on which side it misses, the standard deviation of the estimates, the median half-width
of the interval, the ratio of that standard deviation to the half-width divided by 1.959964 (one where the interval is
as wide as the estimates scatter), and the same split by the set's number of brackets, with the share of the
estimates' variance that lies within sets of one number of brackets.

What it shows of attempt 1 is in D217: among the sets as drawn, those with nine brackets hold the truth as often as
the arm held to nine does; the misses lie in the sets whose number of brackets is far from nine; the interval's
half-width is the same in the two arms; and the number of brackets carries most of the estimates' variance at the two
larger spreads.

Run: python3 src/stage18_gate_reading.py --attempt N
"""
import argparse
import csv
import hashlib
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
Z = 1.959964                               # the normal's 97.5 % point
TOL = 1e-12                                # an end of an interval counts as inside, as in the gate's summary


def _sd(x):
    return float(np.std(x, ddof=1)) if len(x) > 1 else None


def _cover(rows, mu):
    """The share of the rows whose interval of mu holds the truth; a row with no interval is a miss."""
    hit = [r for r in rows if r["mu_lo"] is not None and r["mu_hi"] is not None
           and r["mu_lo"] - TOL <= mu <= r["mu_hi"] + TOL]
    return len(hit) / len(rows)


def arm_reading(rows, mu):
    """One arm's reading at one spread. Each row is a set: its number of brackets, its estimate of mu and the two
    ends of its interval. Standard deviations are over the sets with an estimate, with divisor n - 1; the share of
    the variance within one number of brackets is the mean over sets of the variance among sets of the same number,
    over the variance of all, both with divisor n."""
    have = [r for r in rows if r["mu_hat"] is not None]
    m = np.array([r["mu_hat"] for r in have])
    nb = np.array([r["n_brackets"] for r in have])
    half = [0.5 * (r["mu_hi"] - r["mu_lo"]) for r in have if r["mu_lo"] is not None and r["mu_hi"] is not None]
    hw = float(np.median(half))
    total = float(np.var(m))
    within = sum(float(np.sum(nb == k)) * float(np.var(m[nb == k])) for k in sorted(set(nb.tolist()))) / len(m)
    by = {}
    for k in sorted(set(r["n_brackets"] for r in rows)):
        sub = [r for r in rows if r["n_brackets"] == k]
        est = [r["mu_hat"] for r in sub if r["mu_hat"] is not None]
        by[str(k)] = {"n": len(sub), "cover_mu": _cover(sub, mu),
                      "mean_error": (float(np.mean(est)) - mu) if est else None, "sd_mu_hat": _sd(est)}
    return {"n": len(rows), "n_with_an_estimate": len(have), "cover_mu": _cover(rows, mu),
            "missed_with_the_interval_below_the_truth": sum(1 for r in have if r["mu_hi"] is not None
                                                            and r["mu_hi"] + TOL < mu),
            "missed_with_the_interval_above_the_truth": sum(1 for r in have if r["mu_lo"] is not None
                                                            and r["mu_lo"] - TOL > mu),
            "sd_mu_hat": _sd(m), "median_half_width": hw, "sd_over_half_width_by_1p96": _sd(m) / (hw / Z),
            "share_of_variance_within_one_number_of_brackets": within / total,
            "correlation_of_mu_hat_with_the_number_of_brackets":
                float(np.corrcoef(m, nb)[0, 1]) if len(set(nb.tolist())) > 1 else None,
            "by_number_of_brackets": by}


def _num(x):
    return float(x) if x not in ("", "None", None) else None


def read_sets(path):
    """The gate's sets from an attempt's table, by spread and arm, with the truth of each spread."""
    out = {}
    for r in csv.DictReader(open(path)):
        if r["part"] != "gate":
            continue
        block = out.setdefault(r["sigma"], {"mu": float(r["mu"]), "registered": [], "unconditional": []})
        block[r["arm"]].append({"n_brackets": int(r["n_brackets"]), "mu_hat": _num(r["mu_hat"]),
                                "mu_lo": _num(r["mu_lo"]), "mu_hi": _num(r["mu_hi"])})
    return out


def spread_reading(block):
    """One spread's reading: the arm held to nine brackets beside the sets as drawn, and what sets them apart."""
    mu = block["mu"]
    reg, unc = arm_reading(block["registered"], mu), arm_reading(block["unconditional"], mu)
    nine = unc["by_number_of_brackets"].get("9")
    return {"mu": mu, "median_J": math.exp(mu), "registered": reg, "unconditional": unc,
            "cover_mu_held_to_nine": reg["cover_mu"],
            "cover_mu_as_drawn": unc["cover_mu"],
            "cover_mu_as_drawn_among_sets_with_nine": nine["cover_mu"] if nine else None,
            "n_as_drawn_with_nine": nine["n"] if nine else 0,
            "half_width_held_to_nine_over_as_drawn": reg["median_half_width"] / unc["median_half_width"],
            "sd_mu_hat_held_to_nine_over_as_drawn": reg["sd_mu_hat"] / unc["sd_mu_hat"],
            "share_of_variance_the_number_of_brackets_carries":
                1.0 - unc["share_of_variance_within_one_number_of_brackets"]}


def reading(attempt):
    path = os.path.join(RES, "stage18_gate_sets_attempt%d.csv" % attempt)
    sets = read_sets(path)
    return {"what": "Stage 18, Part A0.2: a gate attempt's sets read by their number of propagations (D217)",
            "attempt": attempt, "source": os.path.basename(path),
            "source_sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
            "spreads": {sigma: spread_reading(block) for sigma, block in sets.items()}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--attempt", type=int, required=True)
    a = ap.parse_args()
    out = reading(a.attempt)
    path = os.path.join(RES, "stage18_gate_reading_attempt%d.json" % a.attempt)
    json.dump(out, open(path, "w"), indent=1, sort_keys=True)
    for sigma, b in out["spreads"].items():
        print("sigma %s: mu's interval holds the truth in %.3f held to nine, %.3f as drawn, %.3f as drawn among the "
              "%d sets with nine; half-width held to nine over as drawn %.3f; sd of the estimate %.3f; the number of "
              "brackets carries %.3f of the variance"
              % (sigma, b["cover_mu_held_to_nine"], b["cover_mu_as_drawn"],
                 b["cover_mu_as_drawn_among_sets_with_nine"], b["n_as_drawn_with_nine"],
                 b["half_width_held_to_nine_over_as_drawn"], b["sd_mu_hat_held_to_nine_over_as_drawn"],
                 b["share_of_variance_the_number_of_brackets_carries"]))
    print("written", os.path.relpath(path, os.path.dirname(HERE)))


if __name__ == "__main__":
    main()
