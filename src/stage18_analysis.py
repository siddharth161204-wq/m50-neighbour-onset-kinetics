"""Stage 18: the statistics of Parts A to D from the run records, each as `predictions_stage18.md` ("How each
statistic is computed") fixes it, and the scorecard of the predictions by their registered rules (Brief 37; D221,
D223, D225).

  python3 src/stage18_analysis.py parta      results/stage18_partA.json, the joint draws kept and Part A's two items
  python3 src/stage18_analysis.py partb      results/stage18_partB.json, the fits over the joint draws (--workers K)
  python3 src/stage18_analysis.py partc      results/stage18_partC.json, the two pairs from Part B's file
  python3 src/stage18_analysis.py partd      results/stage18_partD.json, Part D but for the plans' errors
  python3 src/stage18_analysis.py plans      the plans' repetitions (--worker W --of N; --only a plan's name)
  python3 src/stage18_analysis.py plansfile  results/stage18_partD_plans.json, the plans' rows and the harness's check
  python3 src/stage18_analysis.py score      results/stage18_scorecard.json and results/stage18_registry_rows.csv

The joint draws that enter are those `stage18_run.count` keeps: the design's first onward, each complete with its
sixteen tests no later than the run that took Part A's cost past the limit. Each of their records must be at the
design's draw, compared by value as Stage 17's were (D207 (2)). What ended without a bracket enters as the
predictions fix and is counted; nothing is left out silently.
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import argparse
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage15_inputs as IN15              # noqa: E402
import stage17_analysis as SA              # noqa: E402
import stage17_run as RUN17                # noqa: E402
import stage18_run as RUN                  # noqa: E402
import stage18_parta as PA                 # noqa: E402
import stage18_partb as PB                 # noqa: E402
import stage18_partc as PC                 # noqa: E402
import stage18_partd as PD                 # noqa: E402
import stage17_parta as PA17               # noqa: E402
import stage17_partb as PB17               # noqa: E402
import stage17_shares as SH                # noqa: E402
import stage17_mf as MF                    # noqa: E402
import stage17_partc_costs as C17          # noqa: E402
import stage17_models as MD17              # noqa: E402

RES = RUN.RES
ORDER = list(IN15.TEST_ORDER)


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ------------------------------------------------------------------------------------------------ the joint draws
def joint_draws(S, runs, design, n, order=None, limit_h=None, hosts=None):
    """The joint draws that enter: S the searches keyed (joint draw, test), runs Part A's run records, design the
    design file, n the joint draws asked for. {"asked_n", "kept_n", "count" (`stage18_run.count`), "D" (the kept
    draws' records, [{test: record}]), "searches_recorded", "searches_beyond_the_kept"}. A kept record that is not
    at the design's draw is an error."""
    order = ORDER if order is None else list(order)
    c = RUN.count(runs, S, n, tests=order, limit_h=limit_h, hosts=hosts)
    kept = c["kept_n"]
    D = PA.draws(S, order, kept)
    for i, d in enumerate(D):
        for t in order:
            if not SA.same_draw(d[t]["draw"], RUN.draw_of(design, i, t)):
                raise RuntimeError("the record of joint draw %d, %s, is not at the design's draw" % (i, t))
    beyond = sum(1 for (i, t) in S if not (isinstance(i, int) and i < kept and t in order))
    return {"asked_n": n, "kept_n": kept, "count": c, "D": D, "searches_recorded": len(S),
            "searches_beyond_the_kept": beyond}


def keyed(lines, key, says, what):
    """The records of the lines by their key, with the number of lines that repeat an earlier one: a line whose key
    is already there and which says what the first said (says(line)) is counted and passed over; one that says
    otherwise is an error, named."""
    out, repeats = {}, 0
    for r in lines:
        k = key(r)
        if k not in out:
            out[k] = r
        elif says(out[k]) == says(r):
            repeats += 1
        else:
            raise RuntimeError("two lines of %s %s say different things" % (what, " ".join(str(x) for x in k)))
    return out, repeats


def part_a(lines, runs, design, n, archive, nominal, order=None, limit_h=None, hosts=None):
    """Part A's file and the kept joint draws' records: lines the laptop's search records, runs its run records,
    n the joint draws asked for, archive the tests of the records' table, nominal Part A0's searches at the nominal
    draw ({test: record}), from which item 2 is taken."""
    order = ORDER if order is None else list(order)
    S, repeats = keyed(lines, lambda r: (r["i"], r["test"]), lambda r: (r["threshold"], r["need"]),
                       "the search of joint draw and test")
    J = joint_draws(S, runs, design, n, order, limit_h, hosts)
    D = J["D"]
    out = {"tests": order, "asked_n": n, "kept_n": J["kept_n"], "count": J["count"],
           "searches_recorded": J["searches_recorded"], "repeated_lines": repeats,
           "searches_beyond_the_kept": J["searches_beyond_the_kept"],
           "item1": PA.item1(D, order) if D else None, "item2": PA.item2(archive, nominal, order),
           "p10": p10_part_a(D, order)}
    return out, D


def _tally(statuses):
    out = {}
    for s in statuses:
        out[s] = out.get(s, 0) + 1
    return out


def p10_part_a(D, order):
    """P10's counts over Part A's searches at the joint draws D: the failed searches (the threshold's part or the
    need's, each search once), those without a threshold's bracket over all, and those without a need's bracket
    over the propagated tests' searches; each kind of ending counted beside them."""
    recs = [d[t] for d in D for t in order]
    prop = [r for r in recs if r["propagated"]]
    failed = sum(1 for r in recs if r["threshold"]["status"] == "failed"
                 or (r["need"] is not None and r["need"]["status"] == "failed"))
    no_thr = sum(1 for r in recs if r["threshold"]["status"] != "bracket")
    no_need = sum(1 for r in prop if r["need"]["status"] != "bracket")
    return {"searches": len(recs), "failed": failed, "without_a_thresholds_bracket": no_thr,
            "fraction_without_a_thresholds_bracket": no_thr / len(recs) if recs else None,
            "searches_of_propagated_tests": len(prop), "without_a_needs_bracket": no_need,
            "fraction_without_a_needs_bracket": no_need / len(prop) if prop else None,
            "endings": {"threshold": _tally(r["threshold"]["status"] for r in recs),
                        "need": _tally(r["need"]["status"] for r in prop)}}


# ------------------------------------------------------------------------------------------------ Part B
NO_TABLE = "not computed: the laptop's table of ignition temperatures is not among its files"


def inputs_of(design, n, tign, order=None):
    """What Part B item 4 weighs, over the first n joint draws of the design in their order: {"inputs": {name: its
    values}, "lnh": {test: ln h_c of that test's own contact}, "ignition_temperature", "draws"}. k_r, k_z and c_roll
    are the design's. The ignition temperature of each draw's kinetics is the laptop's table's (tign, the file
    `stage18_tign` writes; None where the laptop sent none, and the input is then absent and said to be): its rows
    must be the design's draws, one each in order with the same three kinetic indices, or it is an error; a draw
    whose kinetics have no ignition temperature keeps a gap (None)."""
    order = ORDER if order is None else list(order)
    draws = design["draws"][:n]
    if len(draws) < n:
        raise RuntimeError("the design holds %d joint draws, fewer than the %d asked for" % (len(draws), n))
    inputs = {}
    if tign is not None:
        rows = tign["rows"]
        if len(rows) < n:
            raise RuntimeError("the table of ignition temperatures holds %d rows, fewer than the %d joint draws"
                               % (len(rows), n))
        for i, d in enumerate(draws):
            if rows[i]["i"] != i or list(rows[i]["kin"]) != list(d["kin"]):
                raise RuntimeError("row %d of the table of ignition temperatures is not the design's joint draw %d"
                                   % (i, i))
        inputs["T_ign_C"] = [None if rows[i]["T_ign_C"] is None else float(rows[i]["T_ign_C"]) for i in range(n)]
    for name in ("k_r", "k_z", "c_roll"):
        inputs[name] = [float(d[name]) for d in draws]
    return {"inputs": inputs, "lnh": {t: [math.log(d["h_c"][t]) for d in draws] for t in order},
            "ignition_temperature": NO_TABLE if tign is None else "the laptop's table", "draws": n}


def item4(D, inp):
    """Part B item 4 as the file holds it: `stage18_partb.item4` on the inputs with a value at every draw of D; an
    input with a gap is moved by the same function over the draws that have its value (its weighted mean, its
    unweighted mean and its standard deviation all over those draws), under the registered weights and under the
    raw likelihood's, and the gaps are counted ("without_a_value"). The effective number of draws and the contacts'
    moves are those of all the draws."""
    inputs = inp["inputs"]
    gaps = {name: [k for k, x in enumerate(v) if x is None] for name, v in inputs.items()}
    out = PB.item4(D, {name: v for name, v in inputs.items() if not gaps[name]}, inp["lnh"])
    part = {}
    for name, v in inputs.items():
        if gaps[name]:
            keep = [k for k in range(len(D)) if v[k] is not None]
            part[name] = PB.item4([D[k] for k in keep], {name: [v[k] for k in keep]}, {}) if len(keep) > 1 else None
    for where in (out, out["raw"]):
        moves = {}
        for name in inputs:
            if not gaps[name]:
                if name in where["moves"]:
                    moves[name] = where["moves"][name]
            elif part[name] is not None:
                sub = part[name] if where is out else part[name]["raw"]
                moves[name] = sub["moves"].get(name)
            else:
                moves[name] = None
        where["moves"] = moves
    out["without_a_value"] = {name: len(g) for name, g in gaps.items()}
    return out


def _one(job):
    recs, order, archive, ratios, i = job
    return PB.one(recs, order, archive, ratios, i=i)


def per_draw(D, order, archive, ratios, workers=1):
    """Each joint draw's record of Part B (`stage18_partb.one`), in the draws' order; over a pool of processes where
    workers is more than one, the records the same and in the same order."""
    jobs = [(D[i], order, archive, ratios, i) for i in range(len(D))]
    if workers <= 1:
        return [_one(j) for j in jobs]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_one, jobs))


def part_b(D, order, archive, nominal, design, tign, n_replicates=PB.N_REPLICATES, workers=1):
    """Part B over the joint draws D ([{test: search record}], the design's first len(D) in order), each item by the
    function of `stage18_partb` that makes it. archive: the tests of the records' table; nominal: Part A0's searches
    at the nominal draw, {test: record}, from which the three-dimensional ratios and sensitivity (i) are taken;
    design: the design file; tign: the laptop's table of ignition temperatures, or None."""
    order = list(order)
    ratios = PA.item2(archive, nominal, order)
    draws = per_draw(D, order, archive, ratios, workers)
    inp = inputs_of(design, len(D), tign, order)
    med = PB.scales(archive, ratios, order)["ejected_median_J"]
    i1 = PB.item1(draws)
    out = {"n": len(D), "tests": order, "ratios": ratios, "ejected_median_J": med, "draws": draws, "item1": i1,
           "combined": PB.combined(draws),
           "item3": PB.item3(draws, order, [archive[t]["propagated"] for t in order])}
    i4 = item4(draws, inp)
    i4["ignition_temperature"] = inp["ignition_temperature"]
    out["item4"] = i4
    if i1["with_an_estimate"]:
        reps = PB.replicates(draws, n_replicates)
        out["replicates"] = reps
        out["item2"] = PB.item2(draws, reps, i1["mu_star"], i1["sigma_star"])
        i5 = PB.item5(draws, i1["median_J"], i1["sigma"], med)
        i5["h"] = PB.sensitivity_h(draws, [[inp["lnh"][t][k] for t in order] for k in range(len(D))], order)
    else:
        out["replicates"] = out["item2"] = None
        i5 = {"not_computed": "no joint draw has an estimate"}
    i5["i"] = PB.sensitivity_i(archive, nominal, order)
    out["item5"] = i5
    return out


# ------------------------------------------------------------------------------------------------ Part C
ROWS = (RUN.SEED, 3)                       # the stream of Part C's bootstrap of the rows


def statistics_c(pair):
    """The statistics of one pair (`stage18_partc.pair`) by name: item 1's P; item 2's shares of the margin's
    variance (D's, and the first-order and total shares of K, R and C); item 3's of the outcome's; item 4's shares
    left."""
    out = {"P": pair["P"], "margin.D": pair["margin"]["D"]}
    for kind in ("first_order", "total"):
        for k, g in enumerate(PC.GROUPS):
            out["margin.%s.%s" % (kind, g)] = pair["margin"][kind][k]
    out["outcome.D_first_order"] = pair["outcome"]["D_first_order"]
    out["outcome.D_total"] = pair["outcome"]["D_total"]
    for kind in ("first_order", "total"):
        for k, g in enumerate(PC.GROUPS):
            out["outcome.%s.%s" % (kind, g)] = pair["outcome"][kind][k]
    for name in pair["left"]:
        out["left.%s" % name] = pair["left"][name]
    return {k: float(v) for k, v in out.items()}


def part_c(samples, mu_star, sigma_star, reps, stream=ROWS):
    """Part C for each pair of samples ({test: {sample: thresholds in J}}; every test with the same number of
    rows): the items at the central values, and each statistic's interval, the 2.5 and 97.5 percentiles over Part
    B's replicates. One generator from the stream; at each replicate, in order, one draw of as many rows as there
    are, with replacement, the same rows in all five samples and in every pair, and the pair's items at that
    replicate's (mu_b, sigma_b). A replicate at which a statistic is not a number is left out of that statistic's
    percentiles and counted."""
    tests = list(samples)
    S = {t: {k: np.asarray(v, dtype=float) for k, v in samples[t].items()} for t in tests}
    n = {len(v) for t in tests for v in S[t].values()}
    if len(n) != 1:
        raise RuntimeError("the samples of Part C do not all have the same number of rows: %s" % sorted(n))
    n = n.pop()
    rng = np.random.default_rng(list(stream))
    at = {t: [] for t in tests}
    for mu_b, sigma_b in zip(reps["mu"], reps["sigma"]):
        rows = rng.integers(0, n, size=n)
        for t in tests:
            at[t].append(statistics_c(PC.pair({k: v[rows] for k, v in S[t].items()}, mu_b, sigma_b)))
    out = {}
    for t in tests:
        central = PC.pair(S[t], mu_star, sigma_star)
        st = {}
        for name, value in statistics_c(central).items():
            v = np.array([x[name] for x in at[t]])
            fin = v[np.isfinite(v)]
            st[name] = {"value": value, "not_a_number": int(v.size - fin.size),
                        "interval": [float(x) for x in np.percentile(fin, PB.LEVELS)] if fin.size else None}
        out[t] = {"central": central, "statistics": st, "replicates": len(at[t]), "rows": n,
                  "stream": list(stream)}
    return out


def dependence(draws, tests):
    """Beside Part C's independence, for each named test: over the joint draws with an estimate whose search of the
    test did not fail, Spearman's rank correlation of mu_j with the test's threshold at the same draw (a threshold
    of zero ranked lowest and one above every energy highest, ties sharing their mean rank); and, over those of
    them whose threshold is a bracket, the standard deviations (divisor n - 1) of mu_j - ln EX, of ln EX and of
    mu_j."""
    from scipy.stats import rankdata
    out = {}
    for t in tests:
        est = [d for d in draws if d["fit"]["status"] in PB.HAS]
        have = [d for d in est if d["EX_J"].get(t) is not None]
        mu = np.array([d["fit"]["mu"] for d in have])
        ex = np.array([d["EX_J"][t] for d in have], dtype=float)
        with np.errstate(divide="ignore"):
            lx = np.log(ex)
        fin = np.isfinite(lx)
        r = {"draws": len(have), "failed": len(est) - len(have), "without_a_bracket": int((~fin).sum()),
             "draws_in_the_standard_deviations": int(fin.sum()), "rank_correlation": None,
             "sd_of_mu_less_ln_EX": None, "sd_of_ln_EX": None, "sd_of_mu": None}
        if len(have) > 2:
            a, b = rankdata(mu), rankdata(lx)
            if a.std() > 0 and b.std() > 0:
                r["rank_correlation"] = float(np.corrcoef(a, b)[0, 1])
        if fin.sum() > 1:
            r.update(sd_of_mu_less_ln_EX=float(np.std(mu[fin] - lx[fin], ddof=1)),
                     sd_of_ln_EX=float(np.std(lx[fin], ddof=1)), sd_of_mu=float(np.std(mu[fin], ddof=1)))
        out[t] = r
    return out


# ------------------------------------------------------------------------------------------------ Part D
SAMPLES = tuple(RUN17.SAMPLES)             # A, B, AK, AR, AC: Stage 17's five samples
POOL = ("A", "B")                          # the pool: A's rows, then B's
SHARES_D = (RUN.SEED, 4)                   # the stream of the intervals of Part D's shares


def cheap_thresholds(lines, part17, models=PD.MODELS):
    """Part D's thresholds as arrays in Stage 17's order: lines the laptop's search records, part17 Stage 17's Part
    A of each test (`stage17_analysis.load_part_a`). {"values": {model: {test: {sample: {"E", "status"}}}}}, a unit
    not searched not a number with no status; each record's draw must be the draw of Stage 17's unit."""
    S, repeats = keyed(lines, lambda r: (r["model"], r["test"], r["sample"], r["i"]),
                       lambda r: (r["status"], r["lo_J"], r["hi_J"], r["E_J"]), "Part D's search of")
    V = {m: {t: {s: {"E": np.full(part17[t]["n"], np.nan), "status": [None] * part17[t]["n"]} for s in SAMPLES}
             for t in part17} for m in models}
    for (m, t, s, i), r in S.items():
        if m not in V or t not in V[m] or s not in V[m][t] or not (isinstance(i, int) and 0 <= i < part17[t]["n"]):
            raise RuntimeError("a search of Part D is not one of its units: %s %s %s %s" % (m, t, s, i))
        if not SA.same_draw(r["draw"], part17[t]["samples"][s]["draws"][i]):
            raise RuntimeError("the record of %s in %s, sample %s, row %d is not at Stage 17's draw" % (m, t, s, i))
        V[m][t][s]["status"][i] = r["status"]
        V[m][t][s]["E"][i] = np.nan if r.get("E_J") is None else float(r["E_J"])
    expected = sum(len(models) * len(SAMPLES) * part17[t]["n"] for t in part17)
    return {"values": V, "records": S, "recorded": len(S), "expected": expected, "repeated_lines": repeats,
            "complete": len(S) == expected}


def p10_part_d(C):
    """P10's count over Part D: the failed searches, and those that ended without a bracket as a fraction of the
    searches expected, given only where every one is recorded; of the recorded beside it."""
    st = [x for m in C["values"].values() for t in m.values() for s in t.values() for x in s["status"]
          if x is not None]
    nb = sum(1 for x in st if x != "bracket")
    return {"searches_expected": C["expected"], "searches": len(st), "complete": C["complete"],
            "failed": sum(1 for x in st if x == "failed"), "without_a_bracket": nb,
            "fraction_without_a_bracket": nb / C["expected"] if C["complete"] else None,
            "fraction_of_the_recorded_without_a_bracket": nb / len(st) if st else None,
            "endings": {m: {t: _tally(x for s in SAMPLES for x in C["values"][m][t][s]["status"] if x is not None)
                            for t in C["values"][m]} for m in C["values"]}}


def search_seconds(run_lines, hosts):
    """The time of each search from the run logs, {(model, test, draw's key): {"s", "runs"}}: its runs' wall times,
    each divided by its machine's ratio (D203 (5)); a machine without a ratio is an error."""
    out = {}
    for r in run_lines:
        host = r["machine"]["host"]
        if host not in hosts:
            raise RuntimeError("a run was made on %s, a machine without a ratio" % host)
        e = out.setdefault((r["model"], r["test"], r["draw_key"]), {"s": 0.0, "runs": 0})
        e["s"] += float(r["out"].get("wall_s") or 0.0) / hosts[host]
        e["runs"] += 1
    return out


def pool_cost(S, sec, model, test):
    """The cost of one threshold of a model in a test: the mean over the pool's recorded searches, whatever their
    ending, of the search's time (`search_seconds`). S: the search records by (model, test, sample, row). A search
    without a run in the logs is an error; one whose runs there are not as many as it records is counted."""
    t, other = [], 0
    for (m, tt, s, i), r in sorted(S.items()):
        if m != model or tt != test or s not in POOL:
            continue
        e = sec.get((model, test, r["draw_key"]))
        if e is None:
            raise RuntimeError("the search of %s in %s, sample %s, row %d has no run in the logs" % (m, tt, s, i))
        t.append(e["s"])
        other += int(e["runs"] != r["n_runs"])
    return {"searches": len(t), "mean_s": float(np.mean(t)) if t else None,
            "searches_whose_runs_are_not_as_many_as_recorded": other}


def item1_d(S18, sec18, thr17, sec17, models, tests, nominal):
    """Part D item 1: the cost of one threshold of each cheap model in each test beside EX's from Stage 17's records
    on the same count, and the nominal draw's costs (D215)."""
    out = {}
    for m in models:
        out[m] = {}
        for t in tests:
            c, x = pool_cost(S18, sec18, m, t), pool_cost(thr17, sec17, PD.EX, t)
            both = c["mean_s"] is not None and x["mean_s"] is not None
            out[m][t] = {"cheap": c, "EX": x, "share_of_EX": c["mean_s"] / x["mean_s"] if both else None,
                         "nominal": {"cheap_s": nominal[m][t], "EX_s": nominal["EX"][t],
                                     "share_of_EX": nominal[m][t] / nominal["EX"][t]}}
    return out


def _pool_of(samples, key, status):
    return np.r_[samples["A"][key], samples["B"][key]], list(samples["A"][status]) + list(samples["B"][status])


def ranks_d(cheap, ex, E3, s3, random_pos):
    """Part D item 2's rank correlations of one cheap threshold in one test: with EX over the pool and, where E3 is
    given by pool position, with E3 over the random positions searched; by Stage 17's rule (an above highest, a
    failed search left out)."""
    c, sc = _pool_of(cheap, "E", "status")
    x, sx = _pool_of(ex, "EX", "EX_status")
    out = {"with_EX": dict(zip(("rho", "draws"), PA17.spearman(c, sc, x, sx))), "with_E3": None}
    if E3 is not None:
        pos = [j for j in random_pos if s3[j] is not None]
        e3 = np.asarray(E3, dtype=float)
        out["with_E3"] = dict(zip(("rho", "draws"), PA17.spearman(e3[pos], [s3[j] for j in pos], c[pos],
                                                                  [sc[j] for j in pos])))
    return out


def shares_d(cheap, n_boot=SA.N_BOOT, seed=SHARES_D):
    """Part D item 2's shares of K, R and C in one cheap threshold in one test by Stage 17's estimator on the five
    samples, a zero as 0 J as Stage 17's code takes it, an above and a failed search left out with their rows and
    counted. Where a zero occurs the shares with the zeros left out stand beside."""
    def of(y):
        return SH.shares_from_outputs(y["A"], y["B"], [y["AK"], y["AR"], y["AC"]], n_boot=n_boot, seed=list(seed))
    y = {s: PA17._clean(cheap[s]["E"], cheap[s]["status"])[0] for s in SAMPLES}
    st = [x for s in SAMPLES for x in cheap[s]["status"] if x is not None]
    zeros = sum(1 for x in st if x == "zero")
    out = {"shares": of(y), "endings": _tally(st), "zeros": zeros, "shares_without_the_zeros": None}
    if zeros:
        out["shares_without_the_zeros"] = of({s: np.where(np.asarray(cheap[s]["status"], dtype=object) == "zero",
                                                          np.nan, y[s]) for s in SAMPLES})
    out["largest_first_order"] = SA.GROUPS[int(np.argmax(out["shares"]["first_order"]))]
    return out


def item3_d(cheap, sc, EX, sx, n_reps=PB17.N_REPS, sizes=PB17.SIZES):
    """Part D item 3 in one test: Stage 17's Part B item 1 (`stage17_partb.item1`, its streams unchanged) with the
    cheap threshold as the low-fidelity value and EX as the high, over the pool's draws at which both ended in a
    value (a zero as 0 J), the others counted, as `stage17_analysis.b1_population` took E2 and EX."""
    keep = [j for j in range(len(sc)) if sc[j] in SA.VALUE and sx[j] in SA.VALUE]
    x, _ = PA17._clean(cheap, sc)
    y, _ = PA17._clean(EX, sx)
    r = PB17.item1(x[keep], y[keep], n_reps=n_reps, sizes=sizes)
    rows = {"%s|%d|%s" % (w, N, p): v for (w, N, p), v in r["rows"].items()}
    reps = {"%s|%d" % (w, N): [{"q": [float(v) for v in q], "F": [float(v) for v in F]} for q, F in R]
            for (w, N), R in r["reps"].items()}
    return {"M": r["M"], "left_out": len(sc) - len(keep), "positions": [int(j) for j in keep],
            "pool_q_J": [float(v) for v in r["pool_q"]], "bandwidth_X_J": r["hX"], "fit_k": r["fit_k"],
            "fit_monotone": r["fit_monotone"], "n_reps": r["n_reps"], "sizes": r["sizes"], "rows": rows, "reps": reps,
            "gain_q_optimal_150_0.05": rows["optimal|150|0.05"]["gain_q"] if 150 in sizes else None}


def fits_d(E3, s3, cheap, sc, E2, s2, random_pos):
    """Part D item 4's fits in M50_PT_Exp4: Stage 17's Part C statistics with the cheap threshold by pool position
    in place of EX: its rank correlation with E3, and the spread of E3 left about the paper's piecewise linear fit
    on it over the random draws whose three searches ended in a value."""
    R = SA.part_c_statistics(E3, s3, cheap, sc, E2, s2, random_pos, [])["random"]
    return {"rank_correlation_with_E3": R["spearman_E3_EX"], "residual_sd_J": R["residual_sd_on_EX"],
            "fit_draws": R["fit_draws"], "fit_left_out": R["fit_left_out"], "fit": R["fit_on_EX"],
            "searches": R["searches"]}


# ------------------------------------------------------------------------------------------------ Part D item 4's plans
PLANS_D = ("brute", "E1|all", "E1|half", "E1c|all", "E1c|half")     # a plan's place here is its number in the stream
PLANS_STREAM = (RUN.SEED, 5)               # [20261212, 5, budget, repetition, plan]
BUDGETS_H = tuple(C17.BUDGETS_H)           # 50, 100 and 200 core-hours
N_REPS_D = C17.N_REPS                      # 200 repetitions
PLANS_DIR = os.path.join(RUN.RUNS, "partd_plans")
PT = MD17.TESTS[0]                         # M50_PT_Exp4, the test whose E3 Stage 17 searched


def nominal_costs():
    """The costs of one threshold at a draw as D215 (4) states them, to the hundredth of a second: a cheap model's
    search at the nominal draw (`results/stage18_cheap_costs.json`) plus what Stage 17 added for a new draw to
    EX's (the trigger's history at the nominal contact, one kinetic draw and the cross-section's build); EX's and
    E3's are Stage 17's (`results/stage17_a0_costs.json`)."""
    ch = json.load(open(os.path.join(RES, "stage18_cheap_costs.json")))["models"]
    a0 = json.load(open(os.path.join(RES, "stage17_a0_costs.json")))["costs"]
    out = {m: {} for m in tuple(PD.MODELS) + ("EX", "E3")}
    for t in MD17.TESTS:
        added = sum(a0["EX_%s" % t]["added_at_a_draw_s"].values())
        for m in PD.MODELS:
            out[m][t] = round(float(ch[m][t]["wall_s"]) + added, 2)
        for m in ("EX", "E3"):
            out[m][t] = round(float(a0["%s_%s" % (m, t)]["threshold_s_at_a_draw"]), 2)
    return out


def counts_d(budget_h, cost_cheap, cost_E3, M, n_all):
    """What brute force and the two plans with a cheap model buy with budget_h core-hours, by Stage 17's counting
    (`stage17_partc_costs.counts`) with the cheap threshold's cost where the low-fidelity model's stood: "all" is
    its plan with E2 at every draw (n_all of them paid for), "half" its plan with half the budget for EX."""
    c = C17.counts(budget_h, {"E2": cost_cheap, "EX": cost_cheap, "E3": cost_E3}, M, n_e2=n_all)
    out = {"brute": dict(c["brute"])}
    for name, slot, key in (("all", "lumped", "E2"), ("half", "section", "EX")):
        out[name] = {"cheap": c[slot][key], "E3": c[slot]["E3"], "N": c[slot]["N"], "r": c[slot]["r"],
                     "computable": c[slot]["computable"]}
    return out


def cheap_relation(EX, sx, cheap, sc):
    """m_c and its spread s: the paper's piecewise linear fit of a cheap threshold on EX over the pool's draws at
    which both ended in a value (a zero as 0 J), with the residual standard deviation (divisor n - 1), formed as
    Stage 17 formed its relations (`stage17_partc_costs.relations`); the other draws counted."""
    use = [j for j in range(len(sx)) if sx[j] in SA.VALUE and sc[j] in SA.VALUE]
    x = np.array([0.0 if sx[j] == "zero" else float(EX[j]) for j in use])
    y = np.array([0.0 if sc[j] == "zero" else float(cheap[j]) for j in use])
    f = MF.fit_plr(x, y)
    return {"knots": [float(v) for v in f["knots"]], "values": [float(v) for v in f["values"]], "k": f["k"],
            "monotone": f["monotone"], "draws": len(use), "left_out": len(sx) - len(use),
            "s": float(np.std(y - MF.plr_eval(f, x), ddof=1))}


def one_d(plan, X, rel, relc, c, budget, k, stream=PLANS_STREAM):
    """Repetition k of a plan at a budget, from the stream [20261212, 5, budget, k, the plan's number]: Stage 17's
    truth first (EX*, then E3*); then, for a plan with a cheap model, the cheap value c* = m_c(EX*) + e_c at every
    draw, e_c normal with the fit's spread, so that it bears on E3 only through EX; then the plan by Stage 17's
    function, "all" by `plan_lumped` on c* and its tabulated density, "half" by `plan_section` with c* where EX
    stood. relc: {model: m_c with its spread "s"}; c: the plan's counts (`counts_d`). stream: the stream's first
    two numbers, the registered ones but in the harness's exact check, which gives it Stage 17's."""
    rng = np.random.default_rng(list(stream) + [int(budget), int(k), PLANS_D.index(plan)])
    t = C17.truth(X, rel, rng)
    if plan == "brute":
        q, d = C17.plan_brute(t, c["N"][0], rng)
    else:
        model, way = plan.split("|")
        cs = C17.relation(relc[model], t["EX"]) + rng.normal(0.0, relc[model]["s"], np.asarray(X).size)
        if way == "all":
            q, d = C17.plan_lumped(cs, C17.tabulated_kde(cs), t, c["N"][0], c["r"][0], rng)
        else:
            q, d = C17.plan_section({"EX": cs, "E3": t["E3"]}, c["N"][0], c["N"][1], c["r"][1], rng)
    return {"estimate_J": q, "target_J": t["target"], "converged": d.get("converged")}


def plan_counts(nominal, M, budgets=BUDGETS_H, test=PT):
    """What each of the five plans buys at each budget, {budget: {plan: counts}}: `counts_d` at the costs of one
    threshold in the test whose E3 the plans are for, the strong trigger's; M the population's draws, all of them
    paid for in "all"."""
    out = {}
    for b in budgets:
        out[b] = {}
        for plan in PLANS_D:
            model, way = (PD.MODELS[0], "brute") if plan == "brute" else plan.split("|")
            out[b][plan] = counts_d(b, nominal[model][test], nominal["E3"][test], M, M)[way]
    return out


def plan_units(counts, budgets=BUDGETS_H, plans=PLANS_D, n_reps=N_REPS_D):
    """The repetitions to make, (budget, plan, repetition), of the plans that can be computed at their budget."""
    return [(b, plan, k) for b in budgets for plan in plans if counts[b][plan]["computable"] for k in range(n_reps)]


def plans_recorded(directory=PLANS_DIR):
    """The recorded repetitions by (budget, plan, repetition), each one's first record."""
    done = {}
    for r in RUN17.read_lines(os.path.join(directory, "w*.jsonl")):
        done.setdefault((int(r["budget_h"]), r["plan"], int(r["k"])), r)
    return done


def plans_work(directory, units, X, rel, relc, counts, worker, of):
    """Worker `worker` of `of`: the repetitions whose place among the units is worker - 1 modulo of and which are
    not yet recorded, each written as a line as it ends. Returns those it made."""
    os.makedirs(directory, exist_ok=True)
    done = plans_recorded(directory)
    made = []
    for u, (b, plan, k) in enumerate(units):
        if u % of != worker - 1 or (b, plan, k) in done or not counts[b][plan]["computable"]:
            continue
        t0 = time.time()
        rep = one_d(plan, X, rel, relc, counts[b][plan], b, k)
        rep.update(budget_h=b, plan=plan, k=k, wall_s=time.time() - t0, worker=worker, finished_utc=_now())
        with open(os.path.join(directory, "w%d.jsonl" % worker), "a") as fh:
            fh.write(json.dumps(rep) + "\n")
        made.append((b, plan, k))
    return made


def plan_rows(done, counts, budgets=BUDGETS_H, plans=PLANS_D, n_reps=N_REPS_D):
    """Each plan's row at each budget: what it buys, and where it can be computed and every repetition is recorded
    its error as Stage 17 summarises it (`stage17_partc_costs.summarise`) with its ratio to brute force's error at
    the same budget in this harness."""
    rows = {}
    for b in budgets:
        for plan in plans:
            row = dict(counts[b][plan])
            rows["%d|%s" % (b, plan)] = row
            if not row["computable"]:
                continue
            reps = [done.get((b, plan, k)) for k in range(n_reps)]
            row["repetitions_missing"] = sum(1 for r in reps if r is None)
            if row["repetitions_missing"]:
                continue
            row.update(C17.summarise([r["estimate_J"] for r in reps], [r["target_J"] for r in reps]))
            row["not_converged"] = sum(1 for r in reps if r.get("converged") is False)
        brute = rows["%d|brute" % b].get("rmse_J")
        for plan in plans:
            row = rows["%d|%s" % (b, plan)]
            if brute and "rmse_J" in row:
                row["over_brute"] = row["rmse_J"] / brute
    return rows


def rmse_and_its_error(est, target):
    """The root mean square error of estimates against their targets over the estimates that are numbers, and its
    standard error from the repetitions' spread: sd(d^2) / (2 rmse sqrt(n)), d the differences (the divisor of the
    sd n - 1)."""
    e, t = np.asarray(est, dtype=float), np.asarray(target, dtype=float)
    ok = np.isfinite(e)
    d2 = (e[ok] - t[ok]) ** 2
    rmse = float(np.sqrt(np.mean(d2)))
    return {"rmse_J": rmse, "se_J": float(np.std(d2, ddof=1) / (2.0 * rmse * math.sqrt(d2.size))), "n": int(d2.size)}


ALLOWED_SE = 2.4                           # the standard errors of their difference two errors may differ by


def brute_agreement(done18, done17, budgets=BUDGETS_H, n_reps=N_REPS_D):
    """Whether brute force, computed again in this harness, repeats Stage 17's errors within the repetitions'
    spread: at each budget the two root mean square errors differ by at most ALLOWED_SE times the root of the sum
    of their squared standard errors (`rmse_and_its_error`). Three budgets are compared: at 2.4 a harness that is
    right fails one of them by chance about one time in twenty, where at 2 it would about one time in eight."""
    out = {}
    for b in budgets:
        e = {}
        for name, done in (("stage18", done18), ("stage17", done17)):
            reps = [done[(b, "brute", k)] for k in range(n_reps)]
            e[name] = rmse_and_its_error([r["estimate_J"] for r in reps], [r["target_J"] for r in reps])
        diff = e["stage18"]["rmse_J"] - e["stage17"]["rmse_J"]
        allowed = ALLOWED_SE * math.sqrt(e["stage18"]["se_J"] ** 2 + e["stage17"]["se_J"] ** 2)
        out[str(b)] = {"rmse_J": e["stage18"]["rmse_J"], "se_J": e["stage18"]["se_J"],
                       "stage17_rmse_J": e["stage17"]["rmse_J"], "stage17_se_J": e["stage17"]["se_J"],
                       "difference_J": diff, "allowed_J": allowed, "agrees": bool(abs(diff) <= allowed)}
    out["agrees"] = all(out[str(b)]["agrees"] for b in budgets)
    out["allowed_standard_errors"] = ALLOWED_SE
    return out


def brute_exact(X, rel, counts, done17, budgets=BUDGETS_H, n_reps=N_REPS_D):
    """Whether this harness is Stage 17's: its own repetition of brute force (`one_d`) on the population X, the
    relations rel and the counts this harness loads, given Stage 17's stream in place of its own ([20261207, 8,
    budget, repetition, 0]), against each recorded repetition of Stage 17's brute force, estimate and target, to
    the last digit. Where it agrees, brute force here differs from Stage 17's by its stream alone. A repetition
    that is not recorded is an error."""
    same, first = 0, None
    for b in budgets:
        for k in range(n_reps):
            rec = done17.get((b, "brute", k))
            if rec is None:
                raise RuntimeError("repetition %d of Stage 17's brute force at %d core-hours is not recorded" % (k, b))
            r = one_d("brute", X, rel, None, counts[b]["brute"], b, k, stream=(C17.SEED, C17.STREAM))
            if r["estimate_J"] == rec["estimate_J"] and r["target_J"] == rec["target_J"]:
                same += 1
            elif first is None:
                first = {"budget_h": b, "k": k, "here": [r["estimate_J"], r["target_J"]],
                         "recorded": [rec["estimate_J"], rec["target_J"]]}
    n = len(budgets) * n_reps
    return {"repetitions": n, "same": same, "first_difference": first, "agrees": same == n}


# ------------------------------------------------------------------------------------------------ Part D's file
NO_SHARES = "the shares need all five samples of the model in the test, and a search of them is not recorded"
NO_POOL = "a search of the model in the test's pool is not recorded, so nothing over that pool is computed"


def part_d(C, sec18, part17, thr17, sec17, E3, s3, random_pos, nominal, population, n_reps=PB17.N_REPS,
           sizes=PB17.SIZES, n_boot=SA.N_BOOT, budgets=BUDGETS_H, pt=PT):
    """Part D's file but for the plans' errors, each item by its function. C: the cheap thresholds
    (`cheap_thresholds`); sec18 and sec17: the searches' times from Part D's and Stage 17's run logs; part17:
    Stage 17's Part A of each test; thr17: its search records; E3, s3: E3 and its ending by pool position in pt,
    searched at random_pos; nominal: the nominal costs (`nominal_costs`); population: the draws of the plans'
    population. Item 1 is over the pool's searches recorded, whose endings are counted beside it (a zero enters
    every item as 0 J, as Stage 17 took it). The shares of a model in a test are computed where all five of its
    samples are recorded, and its ranks, item 3 and, in pt, item 4's fit and relation where its pool is; what is
    not computed is named with the reason."""
    V = C["values"]
    models, tests = list(V), list(part17)
    out = {"models": models, "tests": tests, "complete": C["complete"], "repeated_lines": C["repeated_lines"],
           "searches": p10_part_d(C),
           "item1": item1_d(C["records"], sec18, thr17, sec17, models, tests, nominal),
           "pool_endings": {m: {t: _tally(x for s in POOL for x in V[m][t][s]["status"] if x is not None)
                                for t in tests} for m in models},
           "item2": {m: {} for m in models}, "item3": {m: {} for m in models},
           "item4": {"test": pt, "population": population,
                     "costs_s": dict({m: nominal[m][pt] for m in models}, E3=nominal["E3"][pt]),
                     "counts": plan_counts(nominal, population, budgets, pt), "fits": {}, "relations": {}},
           "not_computed": {}}
    for m in models:
        for t in tests:
            v = V[m][t]
            whole = {s: all(x is not None for x in v[s]["status"]) for s in SAMPLES}
            shares = ranks = gain = fit = rel = None
            if all(whole.values()):
                shares = shares_d(v, n_boot=n_boot)
            else:
                out["not_computed"]["%s|%s|shares" % (m, t)] = NO_SHARES
            if all(whole[s] for s in POOL):
                c, sc = _pool_of(v, "E", "status")
                P = SA.pool(part17[t])
                at = t == pt
                ranks = ranks_d(v, part17[t]["samples"], E3 if at else None, s3 if at else None,
                                random_pos if at else None)
                gain = item3_d(c, sc, P["EX"], P["EX_status"], n_reps=n_reps, sizes=sizes)
                if at:
                    fit = fits_d(E3, s3, c, sc, P["E2"], P["E2_status"], random_pos)
                    rel = cheap_relation(P["EX"], P["EX_status"], c, sc)
            else:
                out["not_computed"]["%s|%s|pool" % (m, t)] = NO_POOL
            out["item2"][m][t] = {"ranks": ranks, "shares": shares}
            out["item3"][m][t] = gain
            if t == pt:
                out["item4"]["fits"][m], out["item4"]["relations"][m] = fit, rel
    return out


# ------------------------------------------------------------------------------------------------ the scorecard
NOT_MADE = "Part %s's file is not made"
ST = MD17.TESTS[1]                         # M50_ST_Exp3, the weak trigger
P2_RANGES = {"M50_PP_Exp1": (0.0, 0.05), "M50_PP_Exp2": (0.0, 0.05), "M50_SP_Exp1": (0.0, 0.05),
             "M50_SP_Exp2": (0.0, 0.05), "M50_SP_Exp3": (0.0, 0.05), "M50_PP_Exp4": (0.0, 0.25),
             "M50_ST_Exp4": (0.03, 0.40)}
P4_INPUTS = ("T_ign_C", "k_r", "k_z", "c_roll")
P6B_RANGES = {PT: (0.08, 0.50), ST: (0.005, 0.20)}
P7_RANGES = {PT: (0.35, 0.75), ST: (0.35, 0.85)}
P8B_AT_LEAST = {"E1": 0.80, "E1c": 0.90}
BRUTE_DISAGREES = ("brute force's error in this harness and Stage 17's differ at a budget by more than is allowed, so "
                   "the predictions' sentence that brute force must repeat Stage 17's errors within the repetitions' "
                   "spread fails, which is strike one on that check; this harness, given Stage 17's stream, repeats "
                   "Stage 17's recorded brute force to the last digit, so the difference is the two streams' and "
                   "there is nothing to repair")
NOT_EXACT = ("this harness, given Stage 17's stream, does not repeat Stage 17's recorded brute force to the last "
             "digit, which is a gate's failure under the two-strikes rule: the plans' errors are not scored until "
             "it is repaired")
CHECK_NOT_MADE = "the harness's check of brute force against Stage 17's is not made"
NO_PLANS = "Part D's plans are not run"


def _number(x):
    """x where it is a number, None where it is missing or is not one."""
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def _at(d, *path):
    """What stands at a path of keys in nested dicts, None where a key is missing."""
    for p in path:
        if not isinstance(d, dict) or p not in d:
            return None
        d = d[p]
    return d


def _is(x, rule):
    """Whether a statistic meets its rule, None where the statistic is not a number."""
    x = _number(x)
    return None if x is None else bool(rule(x))


def _between(lo, hi):
    return lambda x: lo <= x <= hi


def _all(parts):
    """What a rule that asks all of its parts gives: false where a part fails, true where every part holds, and
    None, undecided, where none fails and a part is not there."""
    v = list(parts.values())
    return False if any(x is False for x in v) else None if any(x is None for x in v) else True


def _at_least(k):
    """What a rule that asks k of its parts gives, None where the parts that are there do not decide it."""
    def decide(parts):
        v = list(parts.values())
        yes, unknown = sum(1 for x in v if x is True), sum(1 for x in v if x is None)
        return True if yes >= k else False if yes + unknown < k else None
    return decide


def _entry(statistics, parts, why=None, beside=None, decide=_all):
    """One prediction's entry: its statistics, each part of its rule (true, false, or None where its statistic is
    not there), the verdict the rule gives where the parts decide it and, where they do not, why it is not scored:
    why is one reason for every part or {part: its reason}, a part without one named as not computed."""
    e = {"statistics": statistics, "parts": parts, "holds": decide(parts)}
    if e["holds"] is None:
        reasons = []
        for k, v in parts.items():
            r = (why.get(k) if isinstance(why, dict) else why) or "%s is not computed" % k
            if v is None and r not in reasons:
                reasons.append(r)
        e["not_scored"] = "; ".join(reasons)
    if beside:
        e["beside"] = beside
    return e


def _p9(D, nD):
    """P9 from the plans' rows (`plan_rows`), each error over brute force's at the same budget in this harness."""
    plans = _at(D, "plans")
    rows = _at(plans, "rows")
    names = ("i", "ii", "iii", "iv")
    if rows is None:
        return _entry({}, {k: None for k in names}, nD or NO_PLANS)
    cheap = [p for p in PLANS_D if p != "brute"]
    key = lambda b, p: "%d|%s" % (b, p)
    over = lambda b, ps: {key(b, p): _number(rows[key(b, p)].get("over_brute")) for p in ps
                          if rows[key(b, p)].get("computable")}
    agrees, exact = _at(plans, "brute", "agrees"), _at(plans, "brute_exact", "agrees")
    of = lambda model: [p for p in cheap if p.startswith(model + "|")]
    parts = {"i": not any(rows[key(50, p)].get("computable") for p in cheap), "ii": None, "iii": None, "iv": None}
    stats = {"computable": {k: bool(r.get("computable")) for k, r in rows.items()},
             "rmse_J": {k: r["rmse_J"] for k, r in rows.items() if "rmse_J" in r},
             "over_brute": {k: r["over_brute"] for k, r in rows.items() if "over_brute" in r},
             "brute_force_repeats_stage_17": {"to_the_last_digit_on_its_stream": exact,
                                              "within_the_repetitions_spread": agrees}}
    if exact is not True or agrees is None:    # the errors of a harness that is not Stage 17's, or whose checks
        return _entry(stats, parts, NOT_EXACT if exact is False else CHECK_NOT_MADE)       # are not made, are not read
    why = {"ii": "(ii): a plan's repetitions at 100 core-hours are not all recorded",
           "iii": "(iii): a plan's repetitions with E1c at 200 core-hours are not all recorded",
           "iv": "(iv): a plan's repetitions with E1 are not all recorded"}

    def none(x, fails):
        """Whether no error in x fails: false where one does, None where none does and one is not there."""
        v = list(x.values())
        return False if any(e is not None and fails(e) for e in v) else None if any(e is None for e in v) else True

    parts["ii"] = none(over(100, cheap), lambda e: e < 0.90)
    parts["iv"] = none(dict(over(100, of("E1")), **over(200, of("E1"))), lambda e: e <= 1.0)
    c200 = over(200, of("E1c"))
    known = [e for e in c200.values() if e is not None]
    beside = None
    if not c200:
        why["iii"] = "(iii): no plan with E1c can be computed at 200 core-hours"
    elif len(known) == len(c200):
        best = min(c200, key=c200.get)
        parts["iii"] = bool(0.80 <= c200[best] <= 1.10)
        beside = {"E1c_better_plan_at_200_over_brute": c200[best], "E1c_better_plan_at_200": best.split("|", 1)[1],
                  "below_brute_force": bool(c200[best] < 1.0)}
    elif known and min(known) < 0.80:      # the better plan is at or below the lowest error that is there
        parts["iii"] = False
    if agrees is False:                        # the harness is Stage 17's to the last digit: the streams' difference
        beside = dict(beside or {}, brute_force=BRUTE_DISAGREES)
    return _entry(stats, parts, why, beside)


def scorecard(A, B, C, D):
    """Each prediction with its verdict by its registered rule alone (`predictions_stage18.md`), from the four
    parts' files as dicts, None where a file is not made. An entry holds the statistics, each part of the rule
    (true, false, or None where its statistic is not there), "holds" (what the rule gives where the parts decide
    it: a part that fails decides a rule that asks all; None where they do not, with the reason under
    "not_scored") and, under "beside", what the predictions report without scoring. A range's ends are in it;
    "exceeds", "below", "higher" and "more than" are strict."""
    made = lambda f, x: None if f is not None else NOT_MADE % x
    nA, nB, nC, nD = made(A, "A"), made(B, "B"), made(C, "C"), made(D, "D")
    out = {"joint_draws": {"asked": _at(A, "asked_n"), "kept": _at(A, "kept_n"),
                           "with_an_estimate": _at(B, "item1", "with_an_estimate")},
           "part_d_complete": _at(D, "complete")}
    # Part B item 1
    i1 = _at(B, "item1") or {}
    M, S = i1.get("median_J"), i1.get("sigma")
    out["P1"] = _entry({"median_J": M, "sigma": S}, {"median": _is(M, _between(4600.0, 6600.0)),
                                                     "sigma": _is(S, _between(0.18, 0.45))}, nB)
    ends, width = i1.get("ratio_of_ends") or {}, i1.get("width_of_sigma") or {}

    def wider(d, a, b):
        x, y = _number(d.get(a)), _number(d.get(b))
        return None if x is None or y is None else bool(x > y)
    out["P1b"] = _entry({"ratio_of_ends": ends, "width_of_sigma": width},
                        {"median": wider(ends, "inputs", "tests"), "sigma": wider(width, "tests", "inputs")}, nB,
                        beside={"one_sided": i1.get("one_sided")} if i1.get("one_sided") else None)
    npm = i1.get("np_median_over_M")
    out["P1c"] = _entry({"np_median_over_M": npm, "np_median_J": i1.get("np_median_J")},
                        {"np_median_over_M": _is(npm, _between(0.85, 1.20))}, nB,
                        beside={"np_median_is_a_bound": i1["np_median_is_a_bound"]}
                        if i1.get("np_median_is_a_bound") else None)
    # Part A item 1
    need = lambda t: _at(A, "item1", "tests", t, "need", "fraction")
    f = {t: need(t) for t in P2_RANGES}
    out["P2"] = _entry(f, {t: _is(f[t], _between(*P2_RANGES[t])) for t in P2_RANGES},
                       nA or {t: "the fraction of %s is not computed" % t for t in P2_RANGES},
                       beside={t: need(t) for t in MD17.TESTS})
    # Part B item 3
    i3 = _at(B, "item3") or {}
    d = i3.get("difference_log")
    out["P3"] = _entry({"difference_log": d, "loo_log": _at(i3, "loo", "log"),
                        "comparator_log": _at(i3, "comparator", "log"), "loo_brier": _at(i3, "loo", "brier"),
                        "comparator_brier": _at(i3, "comparator", "brier")},
                       {"difference_log": _is(d, lambda x: x <= 0.1)}, nB)
    # Part B item 4
    i4 = _at(B, "item4") or {}
    mv = i4.get("moves") or {}
    parts = {"ess_fraction": _is(i4.get("ess_fraction"), _between(0.20, 0.90))}
    parts.update({n: _is(mv.get(n), lambda x: abs(x) <= 0.5) for n in P4_INPUTS})
    why = {n: "the move of %s is not computed" % n for n in P4_INPUTS}
    if i4.get("ignition_temperature") == NO_TABLE:
        why["T_ign_C"] = "the move of T_ign_C is " + NO_TABLE
    out["P4"] = _entry({"ess_fraction": i4.get("ess_fraction"), "moves": {n: mv.get(n) for n in P4_INPUTS}}, parts,
                       nB or why, beside={"without_a_value": i4["without_a_value"]}
                       if any((i4.get("without_a_value") or {}).values()) else None)
    # Part B item 5
    i5 = _at(B, "item5") or {}
    g = lambda name, k: _at(i5, name, k)

    def five(x, statistics, parts, beside=None):
        said = _at(i5, x, "not_computed")
        out["P5" + x] = _entry(statistics, parts, nB or ("(%s) is not computed: %s" % (x, said) if said else None),
                               beside)
    move = lambda x, lo, hi: five(x, {"move": g(x, "move")}, {"move": _is(g(x, "move"), _between(lo, hi))})
    move("a", 0.0, 0.10)
    move("b", 0.03, 0.18)
    five("c", {"move": g("c", "move"), "fall_of_sigma": g("c", "fall_of_sigma")},
         {"move": _is(g("c", "move"), _between(-0.10, 0.02)),
          "fall_of_sigma": _is(g("c", "fall_of_sigma"), lambda v: v > 0.15)})
    move("d", -0.02, 0.05)
    five("e", {"sigma_over_S": g("e", "sigma_over_S"), "move": g("e", "move"), "median_share": g("e", "median_share")},
         {"spread": _is(g("e", "sigma_over_S"), lambda v: v >= 1.5),
          "median": _is(g("e", "move"), lambda v: abs(v) <= 0.20)})
    five("f", {"move": g("f", "move")}, {"move": _is(g("f", "move"), lambda v: abs(v) <= 0.03)},
         beside={"move_with_the_connections_mean_ratio": g("f_connection", "move")})
    five("g", {"parallel_over_series": g("g", "parallel_over_series")},
         {"parallel_over_series": _is(g("g", "parallel_over_series"), _between(0.95, 1.45))})
    move("h", -0.12, 0.0)
    five("i", {"median_higher_by": g("i", "median_higher_by"), "spread_ratio": g("i", "spread_ratio")},
         {"median": _is(g("i", "median_higher_by"), _between(0.05, 0.25)),
          "spread": _is(g("i", "spread_ratio"), lambda v: v >= 1.4)})
    # Part C
    two = list(MD17.TESTS)
    stat = lambda t, name, k="value": _at(C, "pairs", t, "statistics", name, k)

    def pairs(name, rule):
        v = {t: stat(t, name) for t in two}
        return v, {t: _is(v[t], rule(t)) for t in two}
    v, parts = pairs("margin.D", lambda t: lambda x: x > 0.5)
    out["P6"] = _entry(v, parts, nC, beside={"intervals": {t: stat(t, "margin.D", "interval") for t in two}})
    v, parts = pairs("P", lambda t: _between(*P6B_RANGES[t]))
    out["P6b"] = _entry(v, parts, nC)
    v = {t: _at(C, "dependence", t, "rank_correlation") for t in two}
    out["P6c"] = _entry(v, {t: _is(v[t], lambda x: x >= 0.5) for t in two}, nC)
    v, parts = pairs("left.within_1_kJ", lambda t: _between(*P7_RANGES[t]))
    out["P7"] = _entry(v, parts, nC)
    # Part D items 1 to 3
    keys = [(m, t) for m in (_at(D, "models") or list(PD.MODELS)) for t in (_at(D, "tests") or two)]
    name = lambda m, t: "%s|%s" % (m, t)
    over = lambda *path: {name(m, t): _at(D, path[0], m, t, *path[1:]) for m, t in keys}
    not_computed = _at(D, "not_computed") or {}
    because = lambda kind: nD or {name(m, t): not_computed.get("%s|%s|%s" % (m, t, kind)) for m, t in keys}
    v = over("item1", "share_of_EX")           # a cost over a part of the pool is not the pool's, and is not scored
    out["P8a"] = _entry(v, {k: _is(x, lambda s: s < 0.05) if not_computed.get(k + "|pool") is None else None
                            for k, x in v.items()}, because("pool"),
                        beside={"nominal_share_of_EX": over("item1", "nominal", "share_of_EX"),
                                "searches": over("item1", "cheap", "searches")})
    v = over("item2", "ranks", "with_EX", "rho")
    out["P8b"] = _entry(v, {name(m, t): _is(v[name(m, t)], lambda r, m=m: r >= P8B_AT_LEAST[m]) for m, t in keys},
                        because("pool"))
    v = over("item2", "shares", "largest_first_order")
    parts = {k: None if x is None else x == "R" for k, x in v.items()}
    without = {k: SA.GROUPS[int(np.argmax(w["first_order"]))]
               for k, w in over("item2", "shares", "shares_without_the_zeros").items() if w is not None}
    out["P8c"] = _entry(v, parts, because("shares"), beside={
        "without_the_zeros": without,
        "holds_without_the_zeros": _all({k: without[k] == "R" if k in without else x for k, x in parts.items()})}
        if without else None)
    v = over("item3", "gain_q_optimal_150_0.05")
    parts = {k: _is(x, lambda q: q < 1.0) for k, x in v.items()}
    out["P8d"] = _entry(v, parts, because("pool"), decide=_at_least(3),
                        beside={"gains_below_one": sum(1 for x in parts.values() if x is True)})
    out["P9"] = _p9(D, nD)
    # the searches
    pa, sd = _at(A, "p10") or {}, _at(D, "searches") or {}
    fa, fd = _number(pa.get("failed")), _number(sd.get("failed"))
    not_all = None
    if D is not None and sd.get("complete") is not True:
        not_all = "Part D is not complete (%s of %s searches recorded)" % (sd.get("searches"),
                                                                           sd.get("searches_expected"))
    con = _at(B, "item1", "contradicted")
    n_con = len(con) if isinstance(con, list) else None
    parts = {"no_search_fails": False if (fa or 0) > 0 or (fd or 0) > 0
             else None if fa is None or fd is None or not_all else True,
             "part_a_thresholds": _is(pa.get("fraction_without_a_thresholds_bracket"), lambda x: x <= 0.01),
             "part_a_needs": _is(pa.get("fraction_without_a_needs_bracket"), lambda x: x <= 0.05),
             "contradicted_draws": _is(n_con, lambda x: x <= 2),
             "part_d": _is(sd.get("fraction_without_a_bracket"), lambda x: x <= 0.01)}
    out["P10"] = _entry(
        {"failed": {"part_a": fa, "part_d": fd}, "part_a": {k: pa.get(k) for k in (
            "searches", "without_a_thresholds_bracket", "fraction_without_a_thresholds_bracket",
            "searches_of_propagated_tests", "without_a_needs_bracket", "fraction_without_a_needs_bracket")},
         "contradicted_draws": n_con, "part_d": {k: sd.get(k) for k in (
             "searches_expected", "searches", "without_a_bracket", "fraction_without_a_bracket",
             "fraction_of_the_recorded_without_a_bracket")}}, parts,
        {"no_search_fails": nA or nD or ("no_search_fails: " + not_all if not_all else None),
         "part_a_thresholds": nA, "part_a_needs": nA, "contradicted_draws": nB,
         "part_d": nD or ("part_d: " + not_all if not_all else None)})
    e = i3.get("in_sample_expected")
    out["P11"] = _entry({"in_sample_expected": e, "observed": i3.get("observed")},
                        {"in_sample_expected": _is(e, _between(5.5, 8.5))}, nB)
    verdicts = [v["holds"] for k, v in out.items() if k.startswith("P")]
    out["counts"] = {"scored": sum(1 for h in verdicts if h is not None), "hold": sum(1 for h in verdicts if h is True),
                     "do_not_hold": sum(1 for h in verdicts if h is False),
                     "not_scored": sum(1 for h in verdicts if h is None)}
    return out


# ------------------------------------------------------------------------------------------------ Part C's samples
def samples_c(part17):
    """Part C's samples: for each test of Stage 17, its recorded thresholds of EX in each of the five samples, in
    the design's order and as `stage18_partc.pair` takes them (a search that ended at zero 0 J, one that ended
    above every energy infinite, one that failed not a number). part17: Stage 17's Part A of each test
    (`stage17_analysis.load_part_a`). A search that is not recorded is an error."""
    out = {}
    for t, P in part17.items():
        out[t] = {}
        for s in SAMPLES:
            S = P["samples"][s]
            if any(x is None for x in S["EX_status"]):
                raise RuntimeError("a search of EX in %s, sample %s, is not recorded by Stage 17" % (t, s))
            out[t][s] = PA17._clean(S["EX"], S["EX_status"])[0]
    return out


# ------------------------------------------------------------------------------------------------ the registry's rows
REGISTRY_COLUMNS = ("stage", "prediction", "statement", "expectation", "verdict", "foreseen", "foreseen_basis",
                    "source", "in_table_s2", "not_listed_because", "expectation_in_table_s2")
NOT_LISTED = "Stage 18 was made after the manuscript, and neither document reports it"
PREDICTIONS = os.path.join(os.path.dirname(HERE), "predictions_stage18.md")
_P5 = "The median under the registered sensitivities."
_P8 = "Each cheap model of Part D."
# the scorecard's entry, the registry's label, the line of predictions_stage18.md, the statement's pieces and the
# expectation's, each piece the line's own words
REGISTRY = (
    ("P1", "P1", 54, ("The sixteen tests put the median of the delivered heat between 4.6 and 6.6 kJ, 6.0 to 8.6 % "
                      "of the calorimetry's median ejected energy, and its spread sigma between 0.18 and 0.45.",),
     ("M about 5.5 kJ (7.2 %) and S about 0.28",)),
    ("P1b", "P1b", 54, ("for the median the inputs' interval is wider than the sixteen tests' (the ratio of its ends "
                        "larger), and for sigma the tests' interval is the wider.",),
     ("holds, the ratio of the ends about 1.7 against 1.4 for the median",)),
    ("P1c", "P1c", 54, ("the nonparametric median over the joint draws lies within a factor of 0.85 to 1.20 of M.",),
     ()),
    ("P2", "P2", 56, ("In the seven propagated tests other than Stage 17's two, the need is the threshold rarely "
                      "where the nominal need lies well above the nominal threshold and sometimes where it lies "
                      "close: in M50_PP_Exp1, M50_PP_Exp2, M50_SP_Exp1, M50_SP_Exp2 and M50_SP_Exp3 in at most 5 % "
                      "of the joint draws; in M50_PP_Exp4 in at most 25 %; in M50_ST_Exp4 in 3 to 40 %.",),
     ("0 to 1 % in the five, about 8 % in M50_PP_Exp4 and about 15 % in M50_ST_Exp4",)),
    ("P3", "P3", 58, ("Leave-one-out does not beat one probability for every test by more than 0.1 in the mean log "
                      "score.",),
     ("holds, the leave-one-out score lower than the comparator's, about -0.9 to -1.1, with a Brier score near 0.28 "
      "to 0.32 against 0.2778",)),
    ("P4", "P4", 60, ("The tests tell the model little about its own inputs: the effective number of joint draws "
                      "under the tests' likelihood is between 0.20 and 0.90 of n, and the weighted mean of each of "
                      "the four inputs (the ignition temperature, k_r, k_z, c_roll) lies within 0.5 of its standard "
                      "deviation of the unweighted one.",),
     ("a fraction near 0.55; moves of 0.1 to 0.3, the largest the ignition temperature's",)),
    ("P5a", "P5(a)", 62, (_P5, "(a) The two high-maximum tests left out: the median rises by 0 to 10 % (expected "
                               "3 %)."), ("expected 3 %",)),
    ("P5b", "P5(b)", 62, (_P5, "(b) The same two counted as propagated: it rises by 3 to 18 % (expected 8 %)."),
     ("expected 8 %",)),
    ("P5c", "P5(c)", 62, (_P5, "(c) The two weak triggers left out: it moves by -10 to +2 % (expected -3 %), and "
                               "the spread falls by more than 15 % (expected to about 0.20)."),
     ("expected -3 %", "expected to about 0.20")),
    ("P5d", "P5(d)", 62, (_P5, "(d) A need at its threshold entered as a lower bound: it moves by -2 to +5 % "
                               "(expected +1 %)."), ("expected +1 %",)),
    ("P5e", "P5(e)", 62, (_P5, "(e) As a share of each test's own ejected energy: the spread is at least 1.5 times "
                               "S (expected about 2), and the median share, expected near 4.1 %, times 140.28 kJ "
                               "lies within 20 % of M."), ("expected about 2", "expected near 4.1 %")),
    ("P5f", "P5(f)", 62, (_P5, "(f) The three-dimensional ratio: the median moves by no more than 3 % either way "
                               "(expected under 1 %)."), ("expected under 1 %",)),
    ("P5g", "P5(g)", 62, (_P5, "(g) Parallel and series apart: the parallel median is 0.95 to 1.45 times the series "
                               "median (expected 1.15)."), ("expected 1.15",)),
    ("P5h", "P5(h)", 62, (_P5, "(h) The contact uniform in the conductance: the median moves by -12 to 0 % "
                               "(expected -4 %)."), ("expected -4 %",)),
    ("P5i", "P5(i)", 62, (_P5, "(i) At the nominal draw, the nine needs under 240 s against the same nine under the "
                               "pulse: the median is 5 to 25 % higher (expected 13 %) and the spread at least 1.4 "
                               "times as large."), ("expected 13 %",)),
    ("P6", "P6", 64, ("The probability of propagation is the delivered heat's uncertainty before it is the model's: "
                      "in both pairs the delivered heat owns more than half of the variance of the margin.",),
     ("0.77 and 0.80, with intervals of about 0.6 to 0.9",)),
    ("P6b", "P6b", 64, ("the probability of propagation is between 0.08 and 0.50 for the pair like M50_PT_Exp4 "
                        "(expected 0.24) and between 0.005 and 0.20 for the pair like M50_ST_Exp3 (expected 0.05).",),
     ("expected 0.24", "expected 0.05")),
    ("P6c", "P6c", 64, ("over the joint draws mu_j rises with ln EX at the same draw, a rank correlation of at "
                        "least 0.5 in both tests (expected 0.8 and 0.7)",), ("expected 0.8 and 0.7",)),
    ("P7", "P7", 66, ("Knowing the delivered heat to within 1 kJ leaves between 0.35 and 0.75 of the outcome's "
                      "variance in the pair like M50_PT_Exp4 and between 0.35 and 0.85 in the pair like "
                      "M50_ST_Exp3.",),
     ("0.54 and 0.60; within 2 kJ 0.66 and 0.69, within a factor of 1.5 0.73 and 0.79",)),
    ("P8a", "P8(a)", 68, (_P8, "(a) Cost: one threshold of each costs less than a twentieth of one of EX in both "
                               "tests."), ("costs of a thirtieth to a fortieth",)),
    ("P8b", "P8(b)", 68, (_P8, "(b) Rank correlation with EX over the pool: at least 0.90 for E1c and at least 0.80 "
                               "for E1, in both tests."), ("correlations near 0.97 (E1c) and 0.90 (E1)",)),
    ("P8c", "P8(c)", 68, (_P8, "(c) The group with the largest first-order share of each cheap threshold's variance "
                               "is R in both tests."), ("R with the weak trigger's K close behind it",)),
    ("P8d", "P8(d)", 68, (_P8, "(d) The gain of the optimal proposal at N = 150 for the 5 % quantile of EX is below "
                               "1 for each model in each test: neither cheap model makes the sampling pay there."),
     ("a gain near 0.6 for E1c and near 0.75 for E1, each anywhere between 0.45 and 1.4",)),
    ("P9", "P9", 70, ("No budget of the three gives a plan with a cheap model of Part D clearly less error than "
                      "three-dimensional runs at random draws. (i) At 50 core-hours no plan with a cheap model can "
                      "be computed. (ii) At 100 core-hours no plan with a cheap model has an error below 0.90 of "
                      "brute force's. (iii) At 200 core-hours the better plan with E1c has an error between 0.80 "
                      "and 1.10 of brute force's. (iv) Both plans with E1, where they can be computed, have a higher "
                      "error than brute force at 100 and at 200 core-hours.",),
     ("at 200 core-hours about 156 J for E1c's better plan against brute force's 155 J if E1c ranks with EX at "
      "0.97, and about 135 J at 0.99; at 100 core-hours about 261 and 230 J against 225 J; for E1 at 0.90, about "
      "205 J at 200 core-hours",)),
    ("P10", "P10", 72, ("Few searches end without what they were made for: no search fails, and at most 1 % of the "
                        "1,600 searches of Part A end without a threshold's bracket; at most 5 % of the 900 searches "
                        "of the propagated tests end without a need's bracket; no joint draw contradicts a test, or "
                        "at most two do; and at most 1 % of Part D's 5,000 searches end without a bracket.",),
     ("none of any kind",)),
    ("P11", "P11", 74, ("In sample, the fitted log-normal expects fewer propagations among the sixteen than the "
                        "nine observed: between 5.5 and 8.5.",),
     ("about 6.7, which is what one step by hand gives at the nominal thresholds",)),
)
VERDICTS = {True: "held", False: "failed", None: "not scored"}


def registry_rows(card, lines):
    """Stage 18's rows for the predictions registry, in the registry's columns: one row for each statement the
    predictions score apart, its statement and its expectation in the predictions' own words (lines: the lines of
    `predictions_stage18.md`; words that are not on the line named are an error), its verdict the scorecard's
    (held, failed, or not scored where the scorecard gives none). No expectation in the predictions is of a
    failure, so a failed prediction was not foreseen."""
    rows = []
    for key, label, n, statement, expectation in REGISTRY:
        if key not in card:
            raise RuntimeError("the scorecard has no entry for %s" % key)
        line = lines[n - 1]
        for piece in statement + expectation:
            if piece not in line:
                raise RuntimeError("%s: these are not the words of line %d of the predictions: %s" % (label, n, piece))
        verdict = VERDICTS[card[key]["holds"]]
        rows.append(dict(zip(REGISTRY_COLUMNS, (
            "18", label, " ".join(statement), "; ".join(expectation) if expectation else "none recorded", verdict,
            "no" if verdict == "failed" else "", "", "predictions_stage18.md:%d" % n, "no", NOT_LISTED, ""))))
    return rows


# ------------------------------------------------------------------------------------------------ the parts' files
FILES = {"A": "stage18_partA.json", "B": "stage18_partB.json", "C": "stage18_partC.json", "D": "stage18_partD.json",
         "plans": "stage18_partD_plans.json", "scorecard": "stage18_scorecard.json",
         "registry": "stage18_registry_rows.csv"}
NO_DRAW = "no joint draw is kept, so Part B is not made"


def fixed(fix=None):
    """What does not come from the laptop, from the repository's results (fix: another directory that holds them):
    the design, the joint draws asked for (Part A0's rule, in its costs' file), the archive's table of the sixteen
    tests and Part A0's searches at the nominal draw, {test: record}. A test without its search there is an error."""
    fix = RES if fix is None else fix
    S, _ = keyed(RUN17.read_lines(os.path.join(fix, "stage18_runs", "a0", "srch_w*.jsonl")),
                 lambda r: (r["i"], r["test"]), lambda r: (r["threshold"], r["need"]), "Part A0's search of")
    for t in ORDER:
        if ("nominal", t) not in S:
            raise RuntimeError("Part A0's search of %s at the nominal draw is not recorded" % t)
    return {"design": RUN.read_design(os.path.join(fix, "stage18_design.json")),
            "n": int(json.load(open(os.path.join(fix, "stage18_a0_costs.json")))["n"]),
            "archive": PA.read_archive(os.path.join(fix, "stage18_records.json")),
            "nominal": {t: S[("nominal", t)] for t in ORDER}}


def _write(res, name, obj):
    """Writes a part's file into res as Stage 17's were written, and returns what it holds as the file gives it
    back."""
    path = os.path.join(res, name)
    with open(path, "w") as fh:
        json.dump(SA._jsonable(obj), fh, indent=1)
        fh.write("\n")
    return _read(res, name)


def _read(res, name):
    """A part's file in res, None where it is not made."""
    path = os.path.join(res, name)
    return json.load(open(path)) if os.path.exists(path) else None


def _same(a, b):
    return json.dumps(SA._jsonable(a), sort_keys=True) == json.dumps(SA._jsonable(b), sort_keys=True)


def _part_a(res, F):
    """Part A from the laptop's records in res: its search lines and its run records, under the registered limit."""
    d = os.path.join(res, "stage18_runs", "parta")
    return part_a(RUN17.read_lines(os.path.join(d, "srch_w*.jsonl")), RUN17.read_lines(os.path.join(d, "runs_*.jsonl")),
                  F["design"], F["n"], F["archive"], F["nominal"])


def file_a(res, fix=None):
    """Part A's file, written into res from the laptop's records there; it is written where no joint draw is kept
    too, and says so."""
    return _write(res, FILES["A"], _part_a(res, fixed(fix))[0])


def file_b(res, fix=None, workers=1, n_replicates=PB.N_REPLICATES):
    """Part B's file, written into res: over the joint draws Part A keeps of the laptop's records there, with the
    laptop's table of ignition temperatures where res holds it. Refused where no joint draw is kept."""
    F = fixed(fix)
    D = _part_a(res, F)[1]
    if not D:
        raise RuntimeError(NO_DRAW)
    return _write(res, FILES["B"], part_b(D, ORDER, F["archive"], F["nominal"], F["design"],
                                          _read(res, "stage18_tign.json"), n_replicates, workers))


def file_c(res):
    """Part C's file, written into res: the two pairs' statistics with their intervals at the central values and
    over the replicates of Part B's file there, on Stage 17's five samples of each of its two tests, and the
    dependence of the fitted median on EX over that file's joint draws. Refused where Part B's file is not made or
    holds no estimate."""
    B = _read(res, FILES["B"])
    if B is None:
        raise RuntimeError(NOT_MADE % "B")
    if B["replicates"] is None:
        raise RuntimeError("no joint draw of Part B's file has an estimate, so Part C is not made")
    mu, sigma = B["item1"]["mu_star"], B["item1"]["sigma_star"]
    part17 = {t: SA.load_part_a(t) for t in MD17.TESTS}
    return _write(res, FILES["C"], {"mu_star": mu, "sigma_star": sigma,
                                    "pairs": part_c(samples_c(part17), mu, sigma, B["replicates"]),
                                    "dependence": dependence(B["draws"], list(MD17.TESTS))})


def file_d(res, n_reps=PB17.N_REPS, sizes=PB17.SIZES, n_boot=SA.N_BOOT):
    """Part D's file but for the plans' errors, written into res: `part_d` on the laptop's search lines and run
    records there, with Stage 17's records of its two tests, its run logs, its E3 and its population beside them,
    each from the repository."""
    d = os.path.join(res, "stage18_runs", "partd")
    part17 = {t: SA.load_part_a(t) for t in MD17.TESTS}
    c3 = SA.part_c_inputs(len(SA.pool(part17[PT])["draws"]))
    sec17 = search_seconds(RUN17.read_lines(os.path.join(RUN17.RUNS, "parta", "runs_w*.jsonl")), RUN.HOSTS)
    out = part_d(cheap_thresholds(RUN17.read_lines(os.path.join(d, "srch_w*.jsonl")), part17),
                 search_seconds(RUN17.read_lines(os.path.join(d, "runs_w*.jsonl")), RUN.HOSTS), part17,
                 RUN17.thresholds("a"), sec17, c3["E3"], c3["E3_status"], RUN17.units("C150"), nominal_costs(),
                 PB17.alg2_population()[0].size, n_reps=n_reps, sizes=sizes, n_boot=n_boot)
    return _write(res, FILES["D"], out)


def _plans(res):
    """What the plans are run and read with: Stage 17's population and relations, the plans' counts as this
    harness makes them, and Part D's file in res (None where it is not made). A file whose counts are not these is
    refused."""
    X = PB17.alg2_population()[0]
    counts = plan_counts(nominal_costs(), X.size)
    D = _read(res, FILES["D"])
    if D is not None and not _same(D["item4"]["counts"], counts):
        raise RuntimeError("the plans' counts in Part D's file are not the counts this harness makes")
    return X, C17._load_rel()[1], counts, D


def plans_run(res, worker=1, of=1, only=None):
    """Worker `worker` of `of` on the plans' repetitions, recorded in res: every unit that can be computed, or
    those of the plans whose name holds `only` (the workers share what is left after that choice). Brute force
    needs no file; a plan with a cheap model takes its relation from Part D's file in res and is refused without
    it. Returns the repetitions it made."""
    X, rel, counts, D = _plans(res)
    units = [u for u in plan_units(counts) if only is None or only in u[1]]
    relc = None
    models = sorted({u[1].split("|")[0] for u in units if u[1] != "brute"})
    if models:
        if D is None:
            raise RuntimeError("a plan with a cheap model needs Part D's file, which is not made")
        relc = D["item4"]["relations"]
        for m in models:
            if relc.get(m) is None:
                raise RuntimeError("Part D's file holds no relation of %s, so its plans are not run" % m)
    return plans_work(os.path.join(res, "stage18_runs", "partd_plans"), units, X, rel, relc, counts, worker, of)


def file_plans(res):
    """The plans' file, written into res from the repetitions recorded there: each plan's row at each budget; the
    comparison of brute force's errors with Stage 17's (D225 (12), its first line) once every repetition of brute
    force is recorded, None before; and the harness's exact check on Stage 17's stream (its second line)."""
    X, rel, counts, _ = _plans(res)
    done, done17 = plans_recorded(os.path.join(res, "stage18_runs", "partd_plans")), C17._recorded()
    whole = all((b, "brute", k) in done for b in BUDGETS_H for k in range(N_REPS_D))
    return _write(res, FILES["plans"], {"population": int(X.size), "counts": counts, "repetitions_recorded": len(done),
                                        "rows": plan_rows(done, counts),
                                        "brute": brute_agreement(done, done17) if whole else None,
                                        "brute_exact": brute_exact(X, rel, counts, done17)})


def file_scorecard(res, predictions=PREDICTIONS):
    """The scorecard and the registry's rows, written into res from the parts' files there, a part whose file is
    not made given as None and the plans' file read beside Part D's."""
    import csv
    A, B, C, D = (_read(res, FILES[k]) for k in "ABCD")
    if D is not None:
        D = dict(D, plans=_read(res, FILES["plans"]))
    card = _write(res, FILES["scorecard"], scorecard(A, B, C, D))
    with open(os.path.join(res, FILES["registry"]), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(REGISTRY_COLUMNS))
        w.writeheader()
        w.writerows(registry_rows(card, open(predictions).read().split("\n")))
    return card


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=("parta", "partb", "partc", "partd", "plans", "plansfile", "score"))
    ap.add_argument("--workers", type=int, default=1, help="partb: the processes that fit the joint draws")
    ap.add_argument("--worker", type=int, default=1, help="plans: this worker's number, from 1")
    ap.add_argument("--of", type=int, default=1, help="plans: the workers that share the repetitions")
    ap.add_argument("--only", default=None, help="plans: only the plans whose name holds this")
    a = ap.parse_args()
    if a.what == "parta":
        out = file_a(RES)
        print("wrote results/%s: %d of %d joint draws kept" % (FILES["A"], out["kept_n"], out["asked_n"]))
    elif a.what == "partb":
        out = file_b(RES, workers=a.workers)
        print("wrote results/%s over %d joint draws" % (FILES["B"], out["n"]))
    elif a.what == "partc":
        file_c(RES)
        print("wrote results/%s" % FILES["C"])
    elif a.what == "partd":
        out = file_d(RES)
        print("wrote results/%s: %d of %d searches recorded" % (FILES["D"], out["searches"]["searches"],
                                                               out["searches"]["searches_expected"]))
    elif a.what == "plans":
        print("made %d repetitions" % len(plans_run(RES, a.worker, a.of, a.only)))
    elif a.what == "plansfile":
        out = file_plans(RES)
        print("wrote results/%s: %d repetitions recorded" % (FILES["plans"], out["repetitions_recorded"]))
    else:
        file_scorecard(RES)
        print("wrote results/%s and results/%s" % (FILES["scorecard"], FILES["registry"]))


if __name__ == "__main__":
    main()
