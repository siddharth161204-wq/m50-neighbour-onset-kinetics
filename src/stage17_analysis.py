"""Stage 17: the statistics of Parts A, B and C from the run records, each as `predictions_stage17.md` ("How each
statistic is computed") fixes it, and the scorecard of the predictions by their registered rules (Brief 35; D200).

  python3 src/stage17_analysis.py parta     results/stage17_partA.json, both tests, from what the records hold
  python3 src/stage17_analysis.py partb1    results/stage17_partB1.json, Part B item 1 in both tests
  python3 src/stage17_analysis.py partb2    results/stage17_partB2.json, Part B item 2 scored against the pool
  python3 src/stage17_analysis.py partc     results/stage17_partC.json, Part C items 1 and 2
  python3 src/stage17_analysis.py score     results/stage17_scorecard.json, from the four files above

A statistic is computed only from complete samples, those whose n draws have both searches recorded: where Part A
stopped at a sample (the brief's fifth risk), what needs a missing sample is reported as not computed, and the
prediction that reads it as not scored. Draws enter as the predictions fix: a zero as 0 J, an above as a draw that
never runs away, a failed search left out and counted. In Part C, a draw whose EX did not end in a value (an above or
a failed search) has no d = E3/EX - 1; the predictions do not say how it enters d, so it is left out of d and counted
beside it (none is expected, P9).
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import argparse
import glob
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_models as MD                # noqa: E402
import stage17_run as RUN                  # noqa: E402
import stage17_parta as PA                 # noqa: E402
import stage17_partb as PB                 # noqa: E402
import stage17_shares as SH                # noqa: E402
import stage17_mf as MF                    # noqa: E402

RES = os.path.join(os.path.dirname(HERE), "results")
PT, ST = MD.TESTS
SEED = MD.SEED
GRID = np.arange(0.0, 25000.0 + 1e-6, 25.0)   # the energies at which the distribution functions are tabulated (J)
N_BOOT = 2000                                  # resamples for the bands and the shares' intervals (predictions)
GROUPS = ("K", "R", "C")
VALUE = ("bracket", "zero")                    # a search that ended in a value
REL_TOL_DRAW = 1e-12                           # a record's draw against the design's (D207)


def ex_nominal(test):
    """EX at the nominal draw, Part A0's search (results/stage17_a0/)."""
    return float(json.load(open(os.path.join(RES, "stage17_a0", "EX_%s.json" % test)))["E_J"])


# ------------------------------------------------------------------------------------------------ the records
def same_draw(rec, des, rel=REL_TOL_DRAW):
    """Whether a record's draw is the design's: the same names, the same kinetic columns, every other value within a
    relative rel (D207). The records name a draw by a hash of its values (`stage17_models.draw_key`), which a
    difference in the last bit changes; the laptop's C library computes the contact h_c = exp(...) differently in
    the last bit from this machine's for 4 of the pool's 500 draws, so the values are compared, not the hash."""
    if set(rec) != set(des):
        return False
    for k, v in des.items():
        r = rec[k]
        if isinstance(v, (tuple, list)) or isinstance(r, (tuple, list)):
            if list(r) != list(v):
                return False
        elif r is None or v is None:
            if not (r is None and v is None):
                return False
        elif not math.isclose(float(r), float(v), rel_tol=rel, abs_tol=0.0):
            return False
    return True


def load_part_a(test):
    """Part A's records of one test as arrays per sample, in the design's order: {"n", "samples": {s: {"E2",
    "E2_status", "EX", "EX_status", "draws", "complete"}}}, a search not yet recorded NaN with status None. Each
    record's draw must be the design's (its values are compared, `same_draw`)."""
    n = RUN.N_PART_A[test]
    D = MD.design(n)
    thr = RUN.thresholds("a")
    out = {"test": test, "n": n, "samples": {}}
    for s in RUN.SAMPLES:
        S = {"draws": list(D[s]), "E2": np.full(n, np.nan), "EX": np.full(n, np.nan), "E2_status": [None] * n,
             "EX_status": [None] * n}
        for i in range(n):
            for model, key in (("lumped", "E2"), ("section", "EX")):
                r = thr.get((model, test, s, i))
                if r is None:
                    continue
                if not same_draw(r["draw"], D[s][i]):
                    raise RuntimeError("the record of %s %s %d %s is not the design's draw" % (test, s, i, model))
                S[key + "_status"][i] = r["status"]
                S[key][i] = np.nan if r.get("E_J") is None else float(r["E_J"])
        S["complete"] = all(x is not None for x in S["E2_status"] + S["EX_status"])
        out["samples"][s] = S
    return out


def pool(part):
    """The pool of a test, the 2n draws of A and B, A's first (`stage17_models.pool_draw`)."""
    A, B = part["samples"]["A"], part["samples"]["B"]
    return {"E2": np.r_[A["E2"], B["E2"]], "E2_status": A["E2_status"] + B["E2_status"],
            "EX": np.r_[A["EX"], B["EX"]], "EX_status": A["EX_status"] + B["EX_status"],
            "draws": A["draws"] + B["draws"], "complete": A["complete"] and B["complete"]}


# ------------------------------------------------------------------------------------------------ Part A
def not_bracketing(statuses):
    """The searches that ended as zero, above or failed, counted, over the searches recorded."""
    st = [s for s in statuses if s is not None]
    c = {k: sum(1 for s in st if s == k) for k in ("zero", "above", "failed")}
    return {"searches": len(st), "zero": c["zero"], "above": c["above"], "failed": c["failed"],
            "fraction": (sum(c.values()) / len(st)) if st else None}


def pool_statistics(E2, s2, EX, sx, h_c, EX_nominal, grid=GRID, n_boot=N_BOOT, seed=(SEED, 6)):
    """The pool's statistics: for E2 and EX the distribution function on the grid with its bounds and its band
    (n_boot resamples of the draws, stream [20261207, 6]), the same weighted by the contact h_c (the registered
    sensitivity), the 1 %, 5 % and 50 % quantiles (the k-th smallest, k = ceil(p M)) and their weighted twins;
    Spearman's rank correlation of E2 with EX and the fraction with EX above E2; P5's 1 - q_0.05/EX_nominal and P11's
    relative difference of the weighted median of EX from the unweighted."""
    w = np.asarray(h_c, dtype=float)
    out = {"M": {}, "failed": {}, "grid_J": np.asarray(grid, dtype=float), "F": {}, "F_weighted": {}, "quantiles": {},
           "quantiles_weighted": {}, "band": {"n_boot": int(n_boot), "seed": list(seed), "percentiles": [2.5, 97.5]}}
    for key, v, st in (("E2", E2, s2), ("EX", EX, sx)):
        F, lo, hi = PA.distribution(v, st, grid)
        blo, bhi = PA.band(v, st, grid, n_boot=n_boot, seed=list(seed))
        val, sts = PA._clean(v, st)
        enter = np.isin(sts, PA.ENTER)
        ve, we = val[enter], w[enter]
        M = int(enter.sum())
        out["M"][key] = M
        out["failed"][key] = int(np.sum(sts == "failed"))
        out["F"][key] = {"F": F, "lower": lo, "upper": hi, "band_lo": blo, "band_hi": bhi}
        out["F_weighted"][key] = np.array([we[ve <= e].sum() for e in np.asarray(grid, dtype=float)]) / we.sum()
        out["quantiles"][key] = {str(p): {"k": max(1, int(math.ceil(p * M - 1e-9))), "value_J": PB.pool_quantile(ve, p)}
                                 for p in PB.P_LEVELS}
        out["quantiles_weighted"][key] = {str(p): {"value_J": PA.weighted_quantile(ve, we, p)} for p in PB.P_LEVELS}
    rho, m = PA.spearman(E2, s2, EX, sx)
    out["spearman"] = {"rho": rho, "draws": m}
    f, m = PA.fraction_above(EX, sx, E2, s2)
    out["fraction_EX_above_E2"] = {"fraction": f, "draws": m}
    out["EX_nominal_J"] = float(EX_nominal)
    out["q05_below_nominal_EX"] = 1.0 - out["quantiles"]["EX"]["0.05"]["value_J"] / float(EX_nominal)
    u = out["quantiles"]["EX"]["0.5"]["value_J"]
    out["median_weighted_vs_unweighted_EX"] = (out["quantiles_weighted"]["EX"]["0.5"]["value_J"] - u) / u
    return out


def part_a_shares(samples, n_boot=N_BOOT, seed=(SEED, 7)):
    """The first-order and total shares of K, R and C in E2, EX and EX/E2 (D198, D199 (1)), the samples A with K,
    then R, then C taken from B, intervals from n_boot resamples of the rows (stream [20261207, 7]); a row whose
    output is not finite in any sample is left out of all five and counted."""
    y = {}
    for s in RUN.SAMPLES:
        e2, _ = PA._clean(samples[s]["E2"], samples[s]["E2_status"])
        ex, _ = PA._clean(samples[s]["EX"], samples[s]["EX_status"])
        with np.errstate(divide="ignore", invalid="ignore"):
            y[s] = {"E2": e2, "EX": ex, "ratio": ex / e2}
    return {key: SH.shares_from_outputs(y["A"][key], y["B"][key], [y["AK"][key], y["AR"][key], y["AC"][key]],
                                        n_boot=n_boot, seed=list(seed))
            for key in ("E2", "EX", "ratio")}


def part_a(test, n_boot=N_BOOT):
    """Everything Part A gives for one test from the records as they stand."""
    part = load_part_a(test)
    S = part["samples"]
    out = {"test": test, "n": part["n"], "complete_samples": [s for s in RUN.SAMPLES if S[s]["complete"]],
           "searches_recorded": {m: sum(x is not None for s in RUN.SAMPLES for x in S[s][k + "_status"])
                                 for m, k in (("lumped", "E2"), ("section", "EX"))}}
    out["not_bracketing"] = {m: not_bracketing([x for s in RUN.SAMPLES for x in S[s][k + "_status"]])
                             for m, k in (("lumped", "E2"), ("section", "EX"))}
    P = pool(part)
    out["pool"] = None
    if P["complete"]:
        h = np.array([d["h_c"] for d in P["draws"]])
        out["pool"] = pool_statistics(P["E2"], P["E2_status"], P["EX"], P["EX_status"], h, ex_nominal(test),
                                      n_boot=n_boot)
    out["shares"] = part_a_shares(S, n_boot=n_boot) if all(S[s]["complete"] for s in RUN.SAMPLES) else None
    return out


# ------------------------------------------------------------------------------------------------ Part B
def b1_population(test):
    """Part B item 1's population in one test: the pool's draws with E2 and EX both values (a zero as 0 J), a draw
    with an above or a failed search in either left out and counted."""
    P = pool(load_part_a(test))
    if not P["complete"]:
        return None
    keep = [j for j in range(len(P["draws"])) if P["E2_status"][j] in VALUE and P["EX_status"][j] in VALUE]
    x, _ = PA._clean(P["E2"], P["E2_status"])
    y, _ = PA._clean(P["EX"], P["EX_status"])
    return {"X": x[keep], "Y": y[keep], "positions": keep, "left_out": len(P["draws"]) - len(keep)}


def part_b1(test, n_reps=PB.N_REPS, sizes=PB.SIZES):
    pop = b1_population(test)
    if pop is None:
        return None
    r = PB.item1(pop["X"], pop["Y"], n_reps=n_reps, sizes=sizes)
    rows = {"%s|%d|%s" % (w, N, p): v for (w, N, p), v in r["rows"].items()}
    reps = {"%s|%d" % (w, N): [{"q": [float(v) for v in q], "F": [float(v) for v in F]} for q, F in R]
            for (w, N), R in r["reps"].items()}
    return {"test": test, "M": r["M"], "left_out": pop["left_out"], "positions": [int(j) for j in pop["positions"]],
            "pool_q_J": list(map(float, r["pool_q"])), "bandwidth_X_J": r["hX"], "fit_k": r["fit_k"],
            "fit_monotone": r["fit_monotone"], "n_reps": r["n_reps"], "sizes": r["sizes"], "rows": rows,
            "reps": reps, "gain_q_optimal_150_0.05": rows["optimal|150|0.05"]["gain_q"] if 150 in sizes else None}


def part_b2():
    """Part B item 2 scored against PT-Exp4's pool (P7), when Algorithm 2 has completed."""
    path = os.path.join(RES, "stage17_partb_alg2.json")
    if not os.path.exists(path):
        return None
    alg = json.load(open(path))
    if alg.get("status") != "completed":
        return {"status": alg.get("status"), "scored": None}
    P = pool(load_part_a(PT))
    if not P["complete"]:
        return {"status": "completed", "scored": None, "reason": "PT-Exp4's pool is not complete"}
    v, st = PA._clean(P["EX"], P["EX_status"])
    sc = PB.score_alg2(alg["y"], alg["w"], v[np.isin(st, PA.ENTER)])
    return dict(sc, status="completed", N=alg["N"], r=alg["r"], n0=alg["n0"], ex_searched=alg["ex_searched"])


# ------------------------------------------------------------------------------------------------ Part C
def part_c_statistics(E3, s3, EX, sx, E2, s2, random_pos, lowest_pos):
    """Part C items 1 and 2 over pool positions: d = E3/EX - 1 (an above E3 infinite, a failed one left out and
    counted), its median and spread in each set, Spearman's rank correlations of E3 with EX and with E2 in the random
    set, and the residual standard deviation (divisor n - 1) of E3 about the paper's piecewise linear fit on EX and
    on E2 over the random set's draws whose three searches all ended in a value."""
    E3 = np.asarray(E3, dtype=float); EX = np.asarray(EX, dtype=float); E2 = np.asarray(E2, dtype=float)

    def d_of(j):
        if s3[j] == "above":
            return math.inf
        e3 = 0.0 if s3[j] == "zero" else float(E3[j])
        ex = 0.0 if sx[j] == "zero" else float(EX[j])
        if ex == 0.0:                                     # the cross-section runs away with no delivery
            return math.inf if e3 > 0.0 else 0.0
        return e3 / ex - 1.0

    def dset(pos):
        pos = [j for j in pos if s3[j] is not None]
        failed = [j for j in pos if s3[j] == "failed"]
        no_ex = [j for j in pos if s3[j] != "failed" and sx[j] not in VALUE]
        use = [j for j in pos if j not in failed and j not in no_ex]
        d = np.array([d_of(j) for j in use])
        a = np.abs(d)
        return pos, use, {"searches": len(pos), "failed": len(failed), "EX_not_a_value": len(no_ex),
                          "above": sum(1 for j in use if s3[j] == "above"), "used": len(use),
                          "median_abs_d": float(np.median(a)) if a.size else None,
                          "fraction_abs_d_le_0.10": float(np.mean(a <= 0.10)) if a.size else None,
                          "fraction_E3_above_EX": float(np.mean(d > 0)) if a.size else None,
                          "d": [float(x) for x in d], "positions": [int(j) for j in use]}
    pos, use, R = dset(random_pos)
    _, _, L = dset(lowest_pos)
    e3, _ = PA._clean(E3, [x if x is not None else "missing" for x in s3])
    ex, _ = PA._clean(EX, sx)
    e2, _ = PA._clean(E2, s2)
    sub = lambda a, st: (np.asarray([a[j] for j in pos]), [st[j] for j in pos])
    R["spearman_E3_EX"] = dict(zip(("rho", "draws"), PA.spearman(*sub(E3, s3), *sub(EX, sx))))
    R["spearman_E3_E2"] = dict(zip(("rho", "draws"), PA.spearman(*sub(E3, s3), *sub(E2, s2))))
    fit = [j for j in pos if s3[j] in VALUE and sx[j] in VALUE and s2[j] in VALUE]
    R["fit_draws"] = len(fit)
    R["fit_left_out"] = len(pos) - len(fit)
    y = e3[fit]
    for key, x in (("EX", ex[fit]), ("E2", e2[fit])):
        f = MF.fit_plr(x, y)
        res = y - MF.plr_eval(f, x)
        R["residual_sd_on_" + key] = float(np.std(res, ddof=1))
        R["fit_on_" + key] = {"k": f["k"], "psi": f["psi"], "knots": [float(v) for v in f["knots"]],
                              "values": [float(v) for v in f["values"]], "monotone": f["monotone"]}
    R["sd_ratio_EX_over_E2"] = R["residual_sd_on_EX"] / R["residual_sd_on_E2"]
    return {"random": R, "lowest": L}


def part_c_inputs(m):
    """E3 and its search's status by pool position (m positions) in PT-Exp4, from Part C's records: not a number and
    None where a position has not been searched. Refuses a record whose draw is not the design's (`same_draw`)."""
    c = RUN.thresholds("c")
    E3 = np.full(m, np.nan)
    s3 = [None] * m
    D = MD.design(RUN.N_PART_A[PT])
    for (model, test, j), r in c.items():
        if not same_draw(r["draw"], MD.pool_draw(D, j)):
            raise RuntimeError("the record of pool position %d is not the design's draw" % j)
        s3[j] = r["status"]
        E3[j] = np.nan if r.get("E_J") is None else float(r["E_J"])
    return {"E3": E3, "E3_status": s3}


def part_c():
    """Part C from the records: E3 by pool position in PT-Exp4, beside the pool's EX and E2."""
    P = pool(load_part_a(PT))
    C = part_c_inputs(len(P["draws"]))
    E3, s3 = C["E3"], C["E3_status"]
    random_pos = RUN.units("C150")
    lowest_pos = RUN.lowest_ex(RUN.N_C50) if P["complete"] else []
    out = part_c_statistics(E3, s3, P["EX"], P["EX_status"], P["E2"], P["E2_status"], random_pos, lowest_pos)
    done = [j for j in random_pos if s3[j] is not None]
    if done:                       # the figure's third model: E3 over the random set, its band as the pool's (seed 6)
        v, st = E3[done], [s3[j] for j in done]
        F, lo, hi = PA.distribution(v, st, GRID)
        blo, bhi = PA.band(v, st, GRID, n_boot=N_BOOT, seed=[SEED, 6])
        out["random_distribution"] = {"grid_J": GRID, "F": F, "lower": lo, "upper": hi, "band_lo": blo,
                                      "band_hi": bhi, "draws": len(done)}
    res = []
    for f in glob.glob(os.path.join(RUN.RUNS, "partc", "runs_w*.jsonl")):
        res += [abs(r["out"]["energy_residual_rel"]) for r in RUN.read_lines(f) if "energy_residual_rel" in r["out"]]
    out["energy_residual_rel_largest"] = max(res) if res else None
    out["resolved_runs"] = len(res)
    out["sets"] = {"random": random_pos, "lowest": lowest_pos}
    return out


# ------------------------------------------------------------------------------------------------ the scorecard
def _get(d, *keys):
    for k in keys:
        if d is None:
            return None
        d = d.get(k) if isinstance(d, dict) else None
    return d


def _largest(sh, key, kind, group):
    v = _get(sh, key, kind)
    if v is None:
        return None
    g = GROUPS.index(group)
    return all(v[g] > v[k] for k in range(len(GROUPS)) if k != g)


def score(stats):
    """The verdict of each prediction by its registered rule (predictions_stage17.md): holds, fails, or not scored
    where its statistic could not be computed because its runs were not made."""
    A, B1, B2, C = stats.get("A") or {}, stats.get("B1") or {}, stats.get("B2"), stats.get("C")
    out = []

    def add(pid, values, rule, test):
        missing = [k for k, v in values.items() if v is None]
        verdict = "not scored" if missing else ("holds" if test(values) else "fails")
        out.append({"id": pid, "verdict": verdict, "statistic": values, "rule": rule,
                    "reason": ("not computed: " + ", ".join(missing)) if missing else None})

    sh = {t: _get(A, t, "shares") for t in (PT, ST)}

    def s_k(t, key):
        v = _get(sh[t], key, "first_order")
        return None if v is None else v[GROUPS.index("K")]
    add("P1", {"S_K %s %s" % (key, t): s_k(t, key) for t in (PT, ST) for key in ("E2", "EX")},
        "the first-order share of K below 0.15 for E2 and EX in each test", lambda v: all(x < 0.15 for x in v.values()))
    p2 = {}
    for t, g in ((PT, "C"), (ST, "R")):
        for key in ("E2", "EX"):
            for kind in ("first_order", "total"):
                p2["%s largest %s %s %s" % (g, kind, key, t)] = _largest(sh[t], key, kind, g)
    add("P2", p2, "C has the largest first-order and total share of E2 and of EX in PT-Exp4, R in ST-Exp3",
        lambda v: all(v.values()))
    add("P3", {"rho %s" % PT: _get(A, PT, "pool", "spearman", "rho"), "rho %s" % ST: _get(A, ST, "pool", "spearman", "rho")},
        "rho at least 0.70 in PT-Exp4, between 0.40 and 0.90 in ST-Exp3",
        lambda v: v["rho %s" % PT] >= 0.70 and 0.40 <= v["rho %s" % ST] <= 0.90)
    add("P4", {"fraction %s" % t: _get(A, t, "pool", "fraction_EX_above_E2", "fraction") for t in (PT, ST)},
        "EX above E2 in at least 80 % of the pool in PT-Exp4 and at most 5 % in ST-Exp3",
        lambda v: v["fraction %s" % PT] >= 0.80 and v["fraction %s" % ST] <= 0.05)
    add("P5", {"1 - q05/EX_nominal %s" % t: _get(A, t, "pool", "q05_below_nominal_EX") for t in (PT, ST)},
        "1 - q_0.05 / EX_nominal in [0.05, 0.30] in each test", lambda v: all(0.05 <= x <= 0.30 for x in v.values()))
    add("P6", {"gain %s" % t: _get(B1, t, "gain_q_optimal_150_0.05") for t in (PT, ST)},
        "the optimal proposal's gain over random choice for the 5 % quantile at N = 150 in [0.8, 2.0] in each test",
        lambda v: all(0.8 <= x <= 2.0 for x in v.values()))
    sc = _get(B2, "scored") if _get(B2, "status") == "completed" else None
    add("P7", {"inside %s" % p: (sc[j]["inside"] if sc else None) for j, p in enumerate(("1 %", "5 %", "50 %"))},
        "Part B item 2's 1 %, 5 % and 50 % quantiles each inside the pool's 95 % interval", lambda v: all(v.values()))
    add("P8", {"median |d| random": _get(C, "random", "median_abs_d"),
               "fraction |d| <= 0.10 random": _get(C, "random", "fraction_abs_d_le_0.10"),
               "median |d| lowest": _get(C, "lowest", "median_abs_d")},
        "(a) median |d| at most 0.05 and at least 90 % within 0.10 in the random 150; (b) median |d| at most 0.10 in "
        "the lowest 50", lambda v: (v["median |d| random"] <= 0.05 and v["fraction |d| <= 0.10 random"] >= 0.90
                                   and v["median |d| lowest"] <= 0.10))
    add("P9", {"%s %s" % (m, t): _get(A, t, "not_bracketing", m, "fraction") for t in (PT, ST) for m in ("lumped", "section")},
        "at most 2 % of Part A's searches end as zero, above or failed, in each test and model",
        lambda v: all(x <= 0.02 for x in v.values()))
    add("P10", {"C largest first-order EX/E2 %s" % PT: _largest(sh[PT], "ratio", "first_order", "C"),
                "R largest first-order EX/E2 %s" % ST: _largest(sh[ST], "ratio", "first_order", "R")},
        "the largest first-order share of EX/E2 is C's in PT-Exp4 and R's in ST-Exp3", lambda v: all(v.values()))
    add("P11", {"weighted vs unweighted median EX %s" % t: _get(A, t, "pool", "median_weighted_vs_unweighted_EX")
                for t in (PT, ST)},
        "at least 5 % below in PT-Exp4, within 2 % in ST-Exp3",
        lambda v: (v["weighted vs unweighted median EX %s" % PT] <= -0.05
                   and abs(v["weighted vs unweighted median EX %s" % ST]) <= 0.02))
    add("P12", {"sd on EX / sd on E2": _get(C, "random", "sd_ratio_EX_over_E2")},
        "the residual standard deviation on EX less than half that on E2", lambda v: v["sd on EX / sd on E2"] < 0.5)
    return out


# ------------------------------------------------------------------------------------------------ files
def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return [_jsonable(v) for v in o.tolist()]
    if isinstance(o, (np.floating, float)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def write(name, obj):
    path = os.path.join(RES, name)
    json.dump(_jsonable(obj), open(path, "w"), indent=1)
    print("wrote", os.path.relpath(path, os.path.dirname(RES)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("parta", "partb1", "partb2", "partc", "score"))
    a = ap.parse_args()
    if a.what == "parta":
        write("stage17_partA.json", {t: part_a(t) for t in (PT, ST)})
    elif a.what == "partb1":
        write("stage17_partB1.json", {t: part_b1(t) for t in (PT, ST)})
    elif a.what == "partb2":
        write("stage17_partB2.json", part_b2())
    elif a.what == "partc":
        write("stage17_partC.json", part_c())
    else:
        load = lambda f: json.load(open(os.path.join(RES, f))) if os.path.exists(os.path.join(RES, f)) else None
        stats = {"A": load("stage17_partA.json"), "B1": load("stage17_partB1.json"), "B2": load("stage17_partB2.json"),
                 "C": load("stage17_partC.json")}
        write("stage17_scorecard.json", {"verdicts": score(stats)})


if __name__ == "__main__":
    main()
