"""Stage 18: what the archive's records already fix or bound, written down for the predictions before any search at
a draw. Nothing here is a run and nothing here is a fit of the sixteen tests: every number is read from Stage 17's
records of its two tests (results/stage17_runs), from Part A0's table of the archive (results/stage18_records.json)
and from Part A0's searches at the nominal draw (results/stage18_a0_nominal.json).

  1. At the joint draws that Stage 17 already holds (M50_PT_Exp4 at sample A, M50_ST_Exp3 at sample AC): the
     threshold over the first n rows, and how often the need is the threshold, read from the recorded runs by the
     search's own rule.
  2. Over Stage 17's pool of 500 draws: the threshold's median and the spread of its logarithm, and the shares of
     the variance of ln EX owned by the kinetics, the roll and the contact.
  3. Part C's numbers at ASSUMED values of the delivered heat's median and spread. The values are the hand estimates
     written in the predictions; they are not fitted here, and the table says what each of Part C's numbers would be
     if the fit came out there.
  4. A stand-in for Part D's item 3, with no cheap model run: a made-up cheap threshold that ranks with Stage 17's
     EX over its pool as the predictions ASSUME a cheap model will (ln X = ln EX + s z, one draw of noise), handed
     to Stage 17's Part B item 1, unchanged, for the gain of the optimal proposal at N = 150 for the 5 % quantile.
     What a cheap model's own scatter about EX looks like is not known before it is run, so this says what the gain
     would be if the scatter were even in the logarithm, and no more.
     The gain differs from one draw of the noise to the next, so it is made again at further draws, each from
     its own stream, and reported with its median and its range.

Run: python3 src/stage18_predictions_basis.py           (writes results/stage18_predictions_basis.json)
     python3 src/stage18_predictions_basis.py standin   (writes results/stage18_predictions_standin.json)
     python3 src/stage18_predictions_basis.py spread    (writes results/stage18_predictions_standin_spread.json)
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scipy.stats import spearmanr          # noqa: E402
import stage17_analysis as SA              # noqa: E402
import stage17_parta as PA17               # noqa: E402
import stage17_partb as PB17               # noqa: E402
import stage17_run as RUN17                # noqa: E402
import stage18_partc as PC                 # noqa: E402
import stage18_run as RUN                  # noqa: E402
import stage18_search as SR                # noqa: E402

RES = RUN.RES
OUT = os.path.join(RES, "stage18_predictions_basis.json")
RECORDS = os.path.join(RES, "stage18_records.json")
NOMINAL = os.path.join(RES, "stage18_a0_nominal.json")
COSTS = os.path.join(RES, "stage18_a0_costs.json")
ASSUMED_MEDIAN_J = (4800.0, 5650.0, 6600.0)        # the predictions' central value and the ends of its range
ASSUMED_SIGMA = (0.20, 0.28, 0.42)
STANDIN = os.path.join(RES, "stage18_predictions_standin.json")
ASSUMED_RHO = (0.80, 0.90, 0.97, 0.99)             # rank correlations of a cheap threshold with EX, assumed
STANDIN_STREAM = (20261212, 6)                     # the stand-in's noise: [20261212, 6, test, rank correlation]
STANDIN_REPS = 500                                 # Stage 17's repetitions of Part B item 1
SPREAD = os.path.join(RES, "stage18_predictions_standin_spread.json")
SPREAD_REPS = 200                         # repetitions of each way at each further draw of the noise
SPREAD_DRAWS = 8                          # further draws of the noise a test and assumed rank correlation


def at_joint_draws(test, n, table):
    """Item 1 for one of Stage 17's two tests: the first n rows of the sample whose records Stage 18 takes."""
    sample = RUN.RECORDED[test]
    a = RUN17.thresholds("a")
    t_m = table[test]["t_m_s"]
    e, at_thr, other = [], 0, {}
    for i in range(n):
        rec = a[(SR.MODEL, test, sample, i)]
        runs = [{"E_J": float(x[0]), "event": bool(x[1]), "t_s": x[2]} for x in rec["runs"]]
        if rec["status"] != "bracket":
            other[rec["status"]] = other.get(rec["status"], 0) + 1
            continue
        e.append(float(rec["E_J"]))
        lo, hi, monotone = SR._ends(runs, t_m)
        at_thr += bool(hi is not None and hi["E_J"] == rec["hi_J"])
    le = np.log(e)
    return {"sample": sample, "rows": n, "with_a_bracket": len(e), "other_statuses": other,
            "median_J": float(np.median(e)), "sd_ln": float(np.std(le, ddof=1)),
            "need_is_the_threshold": at_thr, "measured_time_s": t_m}


def samples_of(test):
    """Stage 17's five samples of one test as thresholds in joules: 0 for a search that ended at zero, inf for one
    above every energy, not a number for one that failed."""
    part = SA.load_part_a(test)["samples"]
    return {s: PA17._clean(part[s]["EX"], part[s]["EX_status"])[0] for s in RUN17.SAMPLES}


def over_the_pool(S):
    """Item 2 for one test."""
    pool = np.concatenate([S["A"], S["B"]])
    fin = pool[np.isfinite(pool) & (pool > 0)]
    m = PC.margin_shares(S["A"], S["B"], [S["A" + g] for g in PC.GROUPS], 0.0)
    return {"draws": int(pool.size), "with_a_logarithm": int(fin.size), "median_J": float(np.median(fin)),
            "sd_ln": float(np.std(np.log(fin), ddof=1)), "variance_of_ln_EX": m["variance_of_ln_EX"],
            "groups": list(PC.GROUPS), "first_order_of_ln_EX": m["first_order"], "total_of_ln_EX": m["total"],
            "rows_used": m["draws_used"], "rows_left_out": m["draws_left_out"]}


def part_c_at(S, median_J, sigma):
    """Item 3 for one test at one assumed median and spread."""
    p = PC.pair(S, math.log(median_J), sigma)
    rest = {g: p["margin"]["first_order"][i] for i, g in enumerate(PC.GROUPS)}
    return {"assumed_median_J": median_J, "assumed_sigma": sigma, "P": p["P"], "margin_share_of_D": p["margin"]["D"],
            "margin_first_order": p["margin"]["first_order"], "margin_total": p["margin"]["total"],
            "largest_of_the_rest": max(rest, key=rest.get),
            "outcome_D_first_order": p["outcome"]["D_first_order"], "outcome_D_total": p["outcome"]["D_total"],
            "outcome_first_order": p["outcome"]["first_order"], "outcome_total": p["outcome"]["total"],
            "left": p["left"]}


def standin_cheap(EX, rho, rng):
    """Item 4's made-up cheap threshold for the thresholds EX (J): ln X = ln EX + s z, z one standard normal draw
    a threshold from rng, s the scatter at which Spearman's rank correlation of X with EX is rho, found by
    bisection with z held. Returns X and s; at rho = 1 it is EX itself."""
    EX = np.asarray(EX, dtype=float)
    z = rng.standard_normal(EX.size)
    if rho >= 1.0:
        return EX.copy(), 0.0
    made = lambda s: np.exp(np.log(EX) + s * z)
    lo, hi = 0.0, 1.0
    while spearmanr(made(hi), EX)[0] > rho:
        hi *= 2.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if spearmanr(made(mid), EX)[0] > rho:
            lo = mid
        else:
            hi = mid
    return made(hi), hi


def standin_gain(EX, rho, rng, n_reps=STANDIN_REPS, item1=None):
    """Item 4 for one pool of thresholds at one assumed rank correlation: Stage 17's Part B item 1 with the stand-in
    as the low-fidelity value and EX as the high, at N = 150, read for the 5 % quantile."""
    X, s = standin_cheap(EX, rho, rng)
    r = (item1 or PB17.item1)(X, EX, n_reps=n_reps, sizes=(150,))
    rows = r["rows"]
    return {"assumed_rank_correlation": rho, "scatter_ln": s, "n_reps": n_reps,
            "rmse_random_J": rows[("random", 150, 0.05)]["rmse_q"],
            "rmse_optimal_J": rows[("optimal", 150, 0.05)]["rmse_q"],
            "gain_optimal_150_q05": rows[("optimal", 150, 0.05)]["gain_q"],
            "fit_k": r["fit_k"], "fit_monotone": r["fit_monotone"]}


def standin_spread(EX, rho, rngs, n_reps, item1=None):
    """The stand-in's gain at separate draws of the noise, one a stream: the gains in the streams' order, their
    median, least and greatest, and how many are above one."""
    g = [standin_gain(EX, rho, rng, n_reps, item1)["gain_optimal_150_q05"] for rng in rngs]
    return {"assumed_rank_correlation": rho, "n_reps": n_reps, "draws_of_the_noise": len(g), "gains": g,
            "median": float(np.median(g)), "least": min(g), "greatest": max(g),
            "above_one": sum(1 for x in g if x > 1.0)}


def _spread_case(a):
    t, test, i, rho, n_reps, n_draws = a
    S = samples_of(test)
    EX = np.concatenate([S["A"], S["B"]])
    rngs = [np.random.default_rng(list(STANDIN_STREAM) + [t, i, m]) for m in range(1, n_draws + 1)]
    return test, standin_spread(EX, rho, rngs, n_reps)


def spread_main(n_reps=SPREAD_REPS, n_draws=SPREAD_DRAWS, workers=4):
    import multiprocessing as mp
    cases = [(t, test, i, rho, n_reps, n_draws) for t, test in enumerate((RUN.PT, RUN.ST))
             for i, rho in enumerate(ASSUMED_RHO)]
    out = {"what": "The stand-in's gain (see the stand-in's own file) at %d further draws of the noise a test and "
                   "assumed rank correlation, streams [20261212, 6, test, rank-correlation index, draw], draws "
                   "numbered from 1, %d repetitions each." % (n_draws, n_reps),
           "stream": list(STANDIN_STREAM), "tests": {RUN.PT: [], RUN.ST: []}}
    with mp.Pool(workers) as pool:
        for test, r in pool.map(_spread_case, cases):
            out["tests"][test].append(r)
            print("%s: assumed rank correlation %.2f: gains %s; median %.3f, %.3f to %.3f, %d of %d above one"
                  % (test, r["assumed_rank_correlation"], " ".join("%.3f" % x for x in r["gains"]), r["median"],
                     r["least"], r["greatest"], r["above_one"], r["draws_of_the_noise"]), flush=True)
    json.dump(out, open(SPREAD, "w"), indent=1)
    print("wrote", os.path.relpath(SPREAD, os.path.dirname(HERE)))


def standin_main(n_reps=STANDIN_REPS):
    out = {"what": "A stand-in for Part D's item 3 before any cheap model is run at a draw: an assumed relation, "
                   "ln X = ln EX + s z, on Stage 17's recorded EX over its pool, through Stage 17's Part B item 1.",
           "stream": list(STANDIN_STREAM), "tests": {}}
    for t, test in enumerate((RUN.PT, RUN.ST)):
        S = samples_of(test)
        EX = np.concatenate([S["A"], S["B"]])
        out["tests"][test] = [standin_gain(EX, rho, np.random.default_rng(list(STANDIN_STREAM) + [t, i]), n_reps)
                              for i, rho in enumerate(ASSUMED_RHO)]
        for r in out["tests"][test]:
            print("%s: assumed rank correlation %.2f (scatter %.4f in ln): rmse random %.1f J, optimal %.1f J, "
                  "gain %.3f" % (test, r["assumed_rank_correlation"], r["scatter_ln"], r["rmse_random_J"],
                                 r["rmse_optimal_J"], r["gain_optimal_150_q05"]), flush=True)
    json.dump(out, open(STANDIN, "w"), indent=1)
    print("wrote", os.path.relpath(STANDIN, os.path.dirname(HERE)))


def main():
    table = json.load(open(RECORDS))["tests"]
    n = json.load(open(COSTS))["n"]
    out = {"what": __doc__.split("\n\n")[0].replace("\n", " "), "n_joint_draws": n, "tests": {}}
    for test in (RUN.PT, RUN.ST):
        S = samples_of(test)
        out["tests"][test] = {
            "at_the_joint_draws": at_joint_draws(test, n, table),
            "over_the_pool": over_the_pool(S),
            "part_c_at_assumed_values": [part_c_at(S, m, s) for m in ASSUMED_MEDIAN_J for s in ASSUMED_SIGMA]}
    json.dump(out, open(OUT, "w"), indent=1)
    for test, r in out["tests"].items():
        j, p = r["at_the_joint_draws"], r["over_the_pool"]
        print("%s: first %d rows of sample %s: median %.1f J, sd ln %.4f, need is the threshold in %d of %d"
              % (test, j["rows"], j["sample"], j["median_J"], j["sd_ln"], j["need_is_the_threshold"],
                 j["with_a_bracket"]))
        print("  pool: median %.1f J, sd ln %.4f; shares of ln EX first %s total %s"
              % (p["median_J"], p["sd_ln"], [round(x, 3) for x in p["first_order_of_ln_EX"]],
                 [round(x, 3) for x in p["total_of_ln_EX"]]))
        for c in r["part_c_at_assumed_values"]:
            print("  median %5.0f J sigma %.2f: P %.3f; margin D %.3f, rest %s (largest %s); outcome D %.3f/%.3f, "
                  "groups first %s total %s; left %s"
                  % (c["assumed_median_J"], c["assumed_sigma"], c["P"], c["margin_share_of_D"],
                     [round(x, 3) for x in c["margin_first_order"]], c["largest_of_the_rest"],
                     c["outcome_D_first_order"], c["outcome_D_total"], [round(x, 3) for x in c["outcome_first_order"]],
                     [round(x, 3) for x in c["outcome_total"]], [round(x, 3) for x in c["left"].values()]))
    print("wrote", os.path.relpath(OUT, os.path.dirname(HERE)))


if __name__ == "__main__":
    if sys.argv[1:] == ["standin"]:
        standin_main()
    elif sys.argv[1:] == ["spread"]:
        spread_main()
    else:
        main()
