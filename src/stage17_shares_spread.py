"""Stage 17, Part A0.3: the measurements the tolerances of the variance-share tests rest on.

The first version of the five tests in src/test_stage17.py ran at 8,192 draws per sample with tolerances that turned
out to be about one standard deviation of the estimator, so they passed or failed by the seed. This script measures,
for each test's design, how far the estimates fall from the known shares over many repetitions at different seeds,
and the tests' sizes and tolerances are set from what it records. It measures:

  convergence   the grouped function of the first version at 2,048 to 131,072 draws per sample, to show that the
                estimators are unbiased and that the first version's failure was the seed and not the code;
  first size    the spread of every estimate at 8,192 draws per sample over 200 repetitions;
  test size     the spread and the worst deviation of every estimate at 262,144 draws per sample over 40 repetitions,
                and of the sum of the shares on the two additive functions;
  intervals     the three properties the interval test asserts, over 200 trials at 8,192 and 32,768 draws per sample;
                the standard deviation of the first-order estimate at those two sizes over 200 repetitions; and the
                width of the resampled 95 per cent interval at 30 further seeds, as a ratio to 3.92 of that deviation.

Every seed is fixed and recorded. Run: python3 src/stage17_shares_spread.py (writes
results/stage17_shares_spread_centred.json, and refuses to overwrite it unless --force is given).

The first record, results/stage17_shares_spread.json, was made by this script at commit 1bfc43b with the first-order
estimator applied to outputs that were not centred; it is kept as written. Its first-order spreads, 2.9 to 15.2 times
the total estimator's on the additive functions, were the sign that led to the centring (D199 (1)). This version
measures the centred estimator, which the tests now hold, and adds two measurements:

  offset        the additive function plus a constant, so that the output's mean lies 2.4 (no constant), 7 and 16
                of its standard deviations from zero, the range the thresholds of Stage 17 are expected to span,
                at 250 and 8,192 draws per sample over 400 repetitions: the spread of the first-order estimate
                with the centring and, computed here only for this comparison, without it, as committed at 1bfc43b;
  part A size   at 250 draws per sample, Part A's size: the spread of every estimate on the additive and the grouped
                function over 400 repetitions, and how often the 95 per cent interval from 2,000 resamples holds the
                known share, over 200 trials.
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_shares as SH  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "results", "stage17_shares_spread_centred.json")
TEST_DRAWS = 262144

A_, B_ = 7.0, 0.1
V1 = 0.5 * (1.0 + B_ * np.pi ** 4 / 5.0) ** 2
V2 = A_ ** 2 / 8.0
V13 = 8.0 * B_ ** 2 * np.pi ** 8 / 225.0
VI = V1 + V2 + V13

DESIGNS = {
    "additive": dict(fn="3 x1 + 2 x2, uniform on (0, 1)", d=2, lo=0.0, hi=1.0, groups=[[0], [1]],
                     f=lambda M: 3.0 * M[:, 0] + 2.0 * M[:, 1],
                     first=[9 / 13, 4 / 13], total=[9 / 13, 4 / 13]),
    "pure_interaction": dict(fn="x1 x2, uniform on (-1, 1)", d=2, lo=-1.0, hi=1.0, groups=[[0], [1]],
                             f=lambda M: M[:, 0] * M[:, 1], first=[0.0, 0.0], total=[1.0, 1.0]),
    "ishigami": dict(fn="sin x1 + 7 sin^2 x2 + 0.1 x3^4 sin x1, uniform on (-pi, pi)", d=3, lo=-np.pi, hi=np.pi,
                     groups=[[0], [1], [2]],
                     f=lambda M: np.sin(M[:, 0]) + A_ * np.sin(M[:, 1]) ** 2 + B_ * M[:, 2] ** 4 * np.sin(M[:, 0]),
                     first=[V1 / VI, V2 / VI, 0.0], total=[(V1 + V13) / VI, V2 / VI, V13 / VI]),
    "group": dict(fn="3 x1 + 4 x2 + x3, uniform on (0, 1), x1 and x2 one group", d=3, lo=0.0, hi=1.0,
                  groups=[[0, 1], [2]], f=lambda M: 3.0 * M[:, 0] + 4.0 * M[:, 1] + M[:, 2],
                  first=[25 / 26, 1 / 26], total=[25 / 26, 1 / 26]),
    "group_first_version": dict(fn="x1 + x2 + 5 x3, uniform on (0, 1), x1 and x2 one group", d=3, lo=0.0, hi=1.0,
                                groups=[[0, 1], [2]], f=lambda M: M[:, 0] + M[:, 1] + 5.0 * M[:, 2],
                                first=[2 / 27, 25 / 27], total=[2 / 27, 25 / 27]),
}


def draw(rng, D, n):
    return rng.uniform(D["lo"], D["hi"], (n, D["d"]))


def repeat(D, n, reps, seed0):
    F, T = [], []
    for s in range(reps):
        rng = np.random.default_rng(seed0 + s)
        r = SH.shares(D["f"], draw(rng, D, n), draw(rng, D, n), groups=D["groups"])
        F.append(r["first_order"]); T.append(r["total"])
    return np.array(F), np.array(T)


def summary(D, F, T, reps, seed0, n):
    out = {"draws_per_sample": n, "repetitions": reps, "seeds": [seed0, seed0 + reps - 1]}
    for key, M, tr in (("first_order", F, D["first"]), ("total", T, D["total"])):
        tr = np.array(tr)
        out[key] = {"truth": tr.tolist(), "mean": M.mean(axis=0).tolist(),
                    "sd_of_one_run": M.std(ddof=1, axis=0).tolist(),
                    "bias_over_se_of_mean": ((M.mean(axis=0) - tr) / (M.std(ddof=1, axis=0) / np.sqrt(reps))).tolist(),
                    "worst_deviation": np.abs(M - tr).max(axis=0).tolist()}
    return out


def main():
    if os.path.exists(OUT) and "--force" not in sys.argv:
        sys.exit("%s exists; pass --force to measure again and replace it" % OUT)
    t0 = time.time()
    rec = {"what": "The spread of the Stage 17 variance-share estimates on functions with known shares, measured over "
                   "repetitions at fixed seeds; the sizes and tolerances of the five shares tests in "
                   "src/test_stage17.py are set from it.",
           "estimators": {"first_order": "Saltelli et al. (2010) on the outputs less their mean (D199 (1))",
                          "total": "Jansen (1999)"},
           "functions": {k: v["fn"] for k, v in DESIGNS.items()}}

    # convergence of the first version's grouped function
    conv = []
    for n, reps in ((2048, 200), (8192, 200), (32768, 100), (131072, 40)):
        F, T = repeat(DESIGNS["group_first_version"], n, reps, 1000)
        conv.append(summary(DESIGNS["group_first_version"], F, T, reps, 1000, n))
    rec["convergence_group_first_version"] = conv

    # the spread at the first version's size
    rec["first_size"] = {}
    for k in ("additive", "pure_interaction", "ishigami", "group_first_version", "group"):
        reps = 60 if k == "ishigami" else 200
        n = 65536 if k == "ishigami" else 8192
        F, T = repeat(DESIGNS[k], n, reps, 5000)
        rec["first_size"][k] = summary(DESIGNS[k], F, T, reps, 5000, n)

    # the spread at the tests' size, and the sums on the additive functions
    rec["test_size"] = {}
    for k in ("additive", "pure_interaction", "ishigami", "group"):
        F, T = repeat(DESIGNS[k], TEST_DRAWS, 40, 7000)
        rec["test_size"][k] = summary(DESIGNS[k], F, T, 40, 7000, TEST_DRAWS)
        ratio = (F.std(ddof=1, axis=0) / T.std(ddof=1, axis=0)).tolist()
        rec["test_size"][k]["first_over_total_spread"] = ratio
    for k in ("additive", "group"):
        F, T = repeat(DESIGNS[k], TEST_DRAWS, 40, 9000)
        sf, st = F.sum(axis=1), T.sum(axis=1)
        rec["test_size"][k]["sum_of_shares"] = {
            "seeds": [9000, 9039], "first_order_sd": float(sf.std(ddof=1)),
            "first_order_worst": float(np.abs(sf - 1).max()), "total_sd": float(st.std(ddof=1)),
            "total_worst": float(np.abs(st - 1).max())}

    # the interval test
    D = DESIGNS["additive"]
    bad = {"interval_misses_its_estimate": 0, "first_interval_holds_second_share": 0, "does_not_narrow": 0}
    for s in range(200):
        rng = np.random.default_rng(11000 + s)
        r = SH.shares(D["f"], draw(rng, D, 8192), draw(rng, D, 8192), groups=D["groups"], n_boot=200, seed=5)
        r4 = SH.shares(D["f"], draw(rng, D, 32768), draw(rng, D, 32768), groups=D["groups"], n_boot=200, seed=5)
        for k in ("first_order", "total"):
            for i in (0, 1):
                lo, hi = r[k + "_interval"][i]
                bad["interval_misses_its_estimate"] += int(not (lo <= r[k][i] <= hi))
        lo, hi = r["first_order_interval"][0]
        bad["first_interval_holds_second_share"] += int(lo <= r["first_order"][1] <= hi)
        w = lambda d, i: d["first_order_interval"][i][1] - d["first_order_interval"][i][0]
        bad["does_not_narrow"] += int(not (w(r4, 0) < w(r, 0) and w(r4, 1) < w(r, 1)))
    iv = {"trials": 200, "seeds": [11000, 11199], "failures": bad, "sizes": {}}
    for n in (8192, 32768):
        F, _ = repeat(D, n, 200, 13000)
        sd = F.std(ddof=1, axis=0)
        W = []
        for s in range(30):
            rng = np.random.default_rng(14000 + s)
            r = SH.shares(D["f"], draw(rng, D, n), draw(rng, D, n), groups=D["groups"], n_boot=200, seed=5)
            W.append([hi - lo for lo, hi in r["first_order_interval"]])
        W = np.array(W)
        iv["sizes"][str(n)] = {"sd_of_one_run": sd.tolist(), "sd_seeds": [13000, 13199],
                               "width_seeds": [14000, 14029], "width_mean": W.mean(axis=0).tolist(),
                               "width_min": W.min(axis=0).tolist(), "width_max": W.max(axis=0).tolist(),
                               "width_over_3.92_sd_min": (W.min(axis=0) / (3.92 * sd)).tolist(),
                               "width_over_3.92_sd_max": (W.max(axis=0) / (3.92 * sd)).tolist()}
    rec["intervals"] = iv

    # the offset: the spread of the first-order estimate against the output's mean, with and without the centring
    D = DESIGNS["additive"]
    sd_f = float(np.sqrt(13.0 / 12.0))
    off = {"function": "3 x1 + 2 x2 + k, uniform on (0, 1); its mean is 2.5 + k and its standard deviation sqrt(13/12)",
           "uncentred": "mean f(B) (f(A_B) - f(A)) / V, the estimator as committed at 1bfc43b, computed here only for "
                        "this comparison", "repetitions": 400, "cases": []}
    for ratio in (2.5 / sd_f, 7.0, 16.0):
        k = ratio * sd_f - 2.5
        for n in (250, 8192):
            Fc, Fu = [], []
            for s_ in range(400):
                rng = np.random.default_rng(15000 + s_)
                A, B = draw(rng, D, n), draw(rng, D, n)
                yA, yB = D["f"](A) + k, D["f"](B) + k
                yAB = [D["f"](SH.replace_group(A, B, g)) + k for g in D["groups"]]
                Fc.append(SH.shares_from_outputs(yA, yB, yAB)["first_order"])
                V = float(np.var(np.concatenate([yA, yB]), ddof=1))
                Fu.append([float(np.mean(yB * (y - yA)) / V) for y in yAB])
            Fc, Fu = np.array(Fc), np.array(Fu)
            off["cases"].append({"mean_over_sd": float(ratio), "k": float(k), "draws_per_sample": n,
                                 "seeds": [15000, 15399], "truth": D["first"],
                                 "centred_mean": Fc.mean(axis=0).tolist(), "centred_sd": Fc.std(ddof=1, axis=0).tolist(),
                                 "uncentred_mean": Fu.mean(axis=0).tolist(),
                                 "uncentred_sd": Fu.std(ddof=1, axis=0).tolist(),
                                 "sd_ratio_uncentred_over_centred": (Fu.std(ddof=1, axis=0)
                                                                     / Fc.std(ddof=1, axis=0)).tolist()})
    rec["offset"] = off

    # Part A's size: the spread and the coverage of the resampled intervals at 250 draws per sample
    pa = {"draws_per_sample": 250, "n_boot": 2000, "boot_seed": 5}
    for k in ("additive", "group"):
        D = DESIGNS[k]
        F, T = repeat(D, 250, 400, 16000)
        pa[k] = summary(D, F, T, 400, 16000, 250)
        cover = {"first_order": [0] * len(D["groups"]), "total": [0] * len(D["groups"])}
        for s_ in range(200):
            rng = np.random.default_rng(17000 + s_)
            r = SH.shares(D["f"], draw(rng, D, 250), draw(rng, D, 250), groups=D["groups"], n_boot=2000, seed=5)
            for key in ("first_order", "total"):
                for i in range(len(D["groups"])):
                    lo, hi = r[key + "_interval"][i]
                    cover[key][i] += int(lo <= D["first" if key == "first_order" else "total"][i] <= hi)
        pa[k]["interval_holds_the_share"] = {"trials": 200, "seeds": [17000, 17199], "counts": cover}
    rec["part_a_size"] = pa
    rec["seconds"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(rec, open(OUT, "w"), indent=1)
    print("wrote %s in %.0f s" % (OUT, rec["seconds"]))


if __name__ == "__main__":
    main()
