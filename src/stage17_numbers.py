"""Stage 17: every number the stage's own texts quote, gathered from the Stage 17 results files into
results/stage17_paper_numbers.json, so that each one has a source here (Brief 35: every number in the README and the
note is traced by script to a results file). Values from the paper or the authors' code are not here: those are cited
to inputs/mfsampling/SOURCE.md, which records how each was read.

Run: python3 src/stage17_numbers.py
With --check it also reads the texts (note/stage17_method.md, and the README's Stage 17 section once it exists) and
requires every number in them to be either one of the values gathered here, rounded as the text prints it, or in the
list of numbers that are not results (equation and section numbers of the paper, decision numbers, dates, commits).
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
OUT = os.path.join(RES, "stage17_paper_numbers.json")
RUNS_B2 = os.path.join(RES, "stage17_runs", "partb")
D209_UTC = "2026-12-10T05:04:48Z"                 # D209 pushed; Part B item 2's later searches are its second run's
TEXTS = ["note/stage17_method.md", "README.md", "note/neighbour_onset_note.md"]
SECTIONED = {"README.md": "## Stage 17", "note/neighbour_onset_note.md": "## Stage 17"}

# What the texts may print beside the gathered values. Everything else must be one of those values.
#   SKIP: forms that carry no result of this stage, removed from the text before the numbers are read.
#   CONSTANTS: numbers of the method itself, each with the file that records where it comes from.
SKIP = [
    r"`[^`]*`",                                  # code spans: file names, flags, identifiers
    r"\[[^\]]*\]\([^)]*\)",                     # links
    r"eq(?:s)?\.?\s*\(?[0-9]+\.[0-9]+\)?(?:\s*(?:and|to|,)\s*\(?[0-9]+\.[0-9]+\)?)*",
    r"\((?:[0-9]+\.)+[0-9]+\)",                   # bare equation references
    r"Section[s]?\s*[0-9.]+(?:\s*(?:and|to|,)\s*[0-9.]+)*",
    r"Algorithm[s]?\s*[0-9]+(?:\s*and\s*[0-9]+)?",
    r"Table\s*[0-9]+", r"Figure[s]?\s*[0-9]+(?:\s*and\s*[0-9]+)?",
    r"Stage\s*[0-9]+", r"\b[Ss]tep\s*[0-9]+", r"(?m)^[0-9]+\.(?=\s)",     # stages, steps, the note's numbered items
    r"Part\s*[A-Z][0-9](?:\.[0-9]+)?", r"Brief\s*[0-9]+", r"D[0-9]{1,3}\b",
    r"item[s]?\s*\([0-9]+\)(?:\s*(?:to|and|,)\s*\([0-9]+\))*", r"\([0-9]+\)",
    r"version\s*[0-9]+(?:\.[0-9]+)*", r"\bv[0-9]+(?:\.[0-9]+)*", r"arXiv:[0-9.]+(?:v[0-9]+)?",
    r"\b[0-9]{1,2}:[0-9]{2}(?::[0-9]{2})?\s*(?:UTC|IST)?",          # times of day
    r"\b[0-9]{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\b(?!\s+[0-9]{4})",
    r"Example[s]?\s*[0-9]+(?:\.[0-9]+)?", r"\bitem[s]?\s+[0-9]+\b",   # the paper's examples; the brief's items
    r"10\.[0-9]{4,}/[^\s,;)]+", r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
    r"[0-9]{1,2}\s+[A-Z][a-z]+\s+[0-9]{4}",         # dates written out
    r"\b[0-9a-f]{7,40}\b",                        # commits and hashes
    r"\([12][0-9]{3}\)",                          # citation years
    r"\b[a-zA-Z]_[LR0]\b", r"\bN0\b", r"\bm[0-9]\b", r"\bSHA-256\b",
    r"[0-9]+ to [0-9]+(?=,\s*doi)",                # page ranges of the citation
    r"issue\s*[0-9]+", r"Journal on Uncertainty Quantification\s*[0-9]+",
    r"(?m)^#{1,6}\s*[0-9]+\.",                     # the numbered headings of this note
    r"section\s*[0-9]+\s*above",
    r"(?<![0-9.])[A-Za-z][A-Za-z.\-/]*[0-9]+[A-Za-z0-9]*",   # identifiers that carry digits (not an exponent)
]
CONSTANTS = {
    25.0: "the paper's r_L and r_R in its Sections 6.1 and 6.2 (inputs/mfsampling/SOURCE.md)",
    10.0: "the paper's own remark in Section 5.3 that the spread is small once r is about ten or more "
          "(inputs/mfsampling/SOURCE.md)",
    -1.0: "the bound on the shape below which the weighted likelihood is unbounded (DECISIONS.md D197, "
          "src/stage17_mf.py XI_MIN)",
    1.0: "the value a distribution function reaches, and the paper's one quoted sentence (no result)",
    2.0: "the two sources the paper treats (inputs/mfsampling/SOURCE.md)",
    3.0: "the three models of this archive, and the three parts of the sample (DECISIONS.md D196)",
    200.0: "the tail fits of the authors' 100 saved samples, two per sample (results/stage17_ridge_check.json); the low "
           "end of the contact conductance's range, 200 to 3,700 W/(m2 K) (D36, predictions_stage17.md)",
    3700.0: "the high end of the contact conductance's range, W/(m2 K) (D36, predictions_stage17.md)",
    21.39: "the pulse's duration in s, the archive's (predictions_stage17.md, D196)",
    255.7: "the lumped twin's event C2, its temperature reaching 255.7 C (the archive's, predictions_stage17.md)",
    900.0: "the time within which an event counts, s (T_END, predictions_stage17.md)",
    24.0: "D206's limit on a three-dimensional run's wall time, hours (src/stage17_run.py RUN_LIMIT_S); the laptop's "
          "cores are gathered",
    95.0: "the level of every interval the predictions register, per cent (predictions_stage17.md)",
}

def jload(name):
    p = os.path.join(RES, name)
    return json.load(open(p)) if os.path.exists(p) else None


def gather():
    att = jload("stage17_gate_attempts.json")
    a1 = jload("stage17_gate_attempt1.json")
    a2 = jload("stage17_gate_attempt2.json")
    pd1 = jload("stage17_gate_paired_run1.json")
    pd = jload("stage17_gate_paired.json")
    rg = jload("stage17_ridge_check.json")
    rgA = jload("stage17_ridge_check_regions.json")
    mut = jload("stage17_mutations.json")
    n = {"what": "Stage 17's own numbers, each from the results file named in its entry. Values of the paper and of "
                 "the authors' code are cited to inputs/mfsampling/SOURCE.md instead.",
         "sources": {k: v for k, v in [
             ("gate attempts", "results/stage17_gate_attempts.json"),
             ("gate attempt 1", "results/stage17_gate_attempt1.json"),
             ("gate attempt 2", "results/stage17_gate_attempt2.json"),
             ("paired check, numpy's sums", "results/stage17_gate_paired_run1.json"),
             ("paired check, R's arithmetic", "results/stage17_gate_paired.json"),
             ("the fit's region, before the repair", "results/stage17_ridge_check.json"),
             ("the fit's region, after the repair", "results/stage17_ridge_check_regions.json"),
             ("tests and deliberate defects", "results/stage17_mutations.json")]}}
    if a1 and a2 and att:
        n["gate"] = {
            "acceptance": att["acceptance"],
            "attempt1": {"verdict": att["attempts"][0]["verdict"], "true_density_max_relative": a1["T"]["max_rel"],
                         "grid_points": a1["T"]["n_points"],
                         "methods_passed": [m for m, v in a1["methods"].items() if v["M"]["pass"] and v["V"]["pass"]],
                         "methods_failed": [m for m, v in a1["methods"].items()
                                            if not (v["M"]["pass"] and v["V"]["pass"])],
                         "modified_median_abs_z": a1["methods"]["modified"]["M"]["median_abs_z"],
                         "modified_p95_abs_z": a1["methods"]["modified"]["M"]["p95_abs_z"],
                         "modified_median_abs_D": a1["methods"]["modified"]["V"]["median_abs_D"],
                         "modified_p90_abs_D": a1["methods"]["modified"]["V"]["p90_abs_D"]},
            "attempt2": {"verdict": att["attempts"][1]["verdict"], "true_density_max_relative": a2["T"]["max_rel"],
                         "grid_points": a2["T"]["n_points"], "replications": a2["case"]["replications"],
                         "median_abs_z": {m: v["M"]["median_abs_z"] for m, v in a2["methods"].items()},
                         "p95_abs_z": {m: v["M"]["p95_abs_z"] for m, v in a2["methods"].items()},
                         "median_abs_D": {m: v["V"]["median_abs_D"] for m, v in a2["methods"].items()},
                         "p90_abs_D": {m: v["V"]["p90_abs_D"] for m, v in a2["methods"].items()},
                         "wall_s": a2["wall_s"]},
        }
    if pd and pd1:
        mir = "old level, authors' BFGS fit (both mirrored)"
        pub = "published level, maximum likelihood fit"
        n["paired_check"] = {
            "replications": pd["replications"], "grid_points": pd["grid_points"],
            "kernel_median_relative_difference": {m: v["median"] for m, v in pd["E1_kernel_relative_difference"].items()},
            "kernel_largest_relative_difference": {m: v["max"] for m, v in pd["E1_kernel_relative_difference"].items()},
            "stage17_rule_median_relative_difference": {"left_tail": pd["E2_modified_relative_difference"][pub]["left_tail"]["median"],
                                                        "right_tail": pd["E2_modified_relative_difference"][pub]["right_tail"]["median"]},
            "mirrored_left_tail_largest_relative_difference": pd["E2_modified_relative_difference"][mir]["left_tail"]["max"],
            "mirrored_right_tail_median_relative_difference": pd["E2_modified_relative_difference"][mir]["right_tail"]["median"],
            "mirrored_replications_within_1e-6": pd["E2_modified_relative_difference"][mir]["replications_with_both_tails_within_1e-6"],
            "mirrored_replications_within_1e-3": pd["E2_modified_relative_difference"][mir]["replications_with_both_tails_within_1e-3"],
            "with_numpy_sums_replications_within_1e-6": pd1["E2_modified_relative_difference"][mir]["replications_with_both_tails_within_1e-6"],
            "with_numpy_sums_replications_within_1e-3": pd1["E2_modified_relative_difference"][mir]["replications_with_both_tails_within_1e-3"],
        }
    if rg and rgA:
        n["tail_fit_region"] = {
            "fits": rg["left"]["fits"] + rg["right"]["fits"],
            "before_the_repair": {
                "maximum_likelihood_lower": rg["left"]["maximum_likelihood_lower"] + rg["right"]["maximum_likelihood_lower"],
                "ran_past_the_region": rgA["left"]["unrestricted_search_outside_the_region"]
                                       + rgA["right"]["unrestricted_search_outside_the_region"],
                "shapes_the_unrestricted_search_returned_outside_it":
                    sorted(rgA["left"]["unrestricted_search_shapes_outside_the_region"]
                           + rgA["right"]["unrestricted_search_shapes_outside_the_region"])},
            "after_the_repair": {
                "maximum_likelihood_lower": rgA["left"]["maximum_likelihood_lower"] + rgA["right"]["maximum_likelihood_lower"],
                "against_the_boundary": rgA["left"]["maximum_likelihood_against_the_boundary"]
                                        + rgA["right"]["maximum_likelihood_against_the_boundary"],
                "right_tail_median_objective_difference": rgA["right"]["objective_at_stop_minus_at_maximum"]["median"],
                "left_tail_smallest_objective_difference": rgA["left"]["objective_at_stop_minus_at_maximum"]["min"]},
        }
    if mut:
        n["tests"] = {"deliberate_defects": mut["n_mutations"], "made": mut["n_made"], "caught": mut["n_caught"],
                      "unmutated_tests_pass": mut["baseline_all_pass"]}
        log = os.path.join(RES, "stage17_tests.log")
        if os.path.exists(log):
            last = [l for l in open(log).read().splitlines() if l.strip()][-1]
            m = re.match(r"(\d+) tests passed", last)
            if m:
                n["tests"]["tests_passing"] = int(m.group(1))
    r = results_numbers()
    if r:
        n["results"] = r
    return n


def _pct(x):
    return None if x is None else 100.0 * x


def _rule_numbers(rule):
    """The numbers a registered rule states, as written and, for those below 1, as per cents."""
    v = [float(t) for t in re.findall(r"\d+(?:\.\d+)?", rule)]
    return v + [100.0 * x for x in v if x < 1.0]


def results_numbers():
    """Parts A to C, the scorecard, V3 and the counts, each from the results file named beside it; the first
    computation's numbers that D209 changed from the files that keep them (*_first_d209.json)."""
    A = jload("stage17_partA.json")
    if not A:
        return None
    out = {"sources": {"Part A": "results/stage17_partA.json", "Part B item 1": "results/stage17_partB1.json",
                       "Part B item 2": "results/stage17_partB2.json and results/stage17_partb_alg2.json",
                       "Part C": "results/stage17_partC.json", "item 3": "results/stage17_partc_costs.json",
                       "scorecard": "results/stage17_scorecard.json", "V3": "results/stage17_recheck.json",
                       "core-hours": "results/stage17_parta_core_hours.json",
                       "laptop": "results/stage17_laptop_check.json", "nominal": "results/stage17_a0_costs.json",
                       "registry": "manuscript/rebuild/data/predictions_registry.csv (read, not changed)",
                       "first computation": "results/*_first_d209.json"}}
    # Part A
    a = {}
    for t, v in A.items():
        pool = v["pool"]
        a[t] = {"n": v["n"], "samples": len(v["complete_samples"]),
                "searches": v["searches_recorded"],
                "not_bracketing": {m: {k: x for k, x in d.items()} for m, d in v["not_bracketing"].items()},
                "not_bracketing_pct": {m: _pct(d["fraction"]) for m, d in v["not_bracketing"].items()},
                "pool_draws": pool["M"], "n_boot": pool["band"]["n_boot"],
                "quantiles_J": {m: {q: x["value_J"] for q, x in pool["quantiles"][m].items()} for m in pool["quantiles"]},
                "quantile_levels_pct": [100.0 * float(q) for q in pool["quantiles"]["EX"]],
                "spearman_E2_EX": pool["spearman"]["rho"],
                "EX_above_E2_pct": _pct(pool["fraction_EX_above_E2"]["fraction"]),
                "EX_nominal_J": pool["EX_nominal_J"],
                "q05_below_nominal_EX_pct": _pct(pool["q05_below_nominal_EX"]),
                "median_weighted_vs_unweighted_EX_pct": _pct(pool["median_weighted_vs_unweighted_EX"]),
                "median_weighted_vs_unweighted_EX_pct_size": abs(_pct(pool["median_weighted_vs_unweighted_EX"])),
                "shares": {m: {"first_order": s_["first_order"], "total": s_["total"], "rows_used": s_["draws_used"],
                               "rows_left_out": s_["draws_left_out"], "n_boot": s_["n_boot"]}
                           for m, s_ in v["shares"].items()}}
    out["part_a"] = a
    out["part_a_searches"] = sum(sum(v["searches_recorded"].values()) for v in A.values())
    c0 = jload("stage17_a0_costs.json")
    if c0:
        cs = c0["costs"]
        out["nominal"] = {t: {"E2_J": cs["E2_" + t]["threshold_J"], "EX_J": cs["EX_" + t]["threshold_J"],
                              "EX_over_E2": cs["EX_" + t]["threshold_J"] / cs["E2_" + t]["threshold_J"]}
                          for t in A}
    ch = jload("stage17_parta_core_hours.json")
    if ch:
        out["core_hours"] = {"counted_h": ch["counted_h"], "limit_h": ch["limit_h"], "laptop_ratio": ch["ratios"]}
    lc = jload("stage17_laptop_check.json")
    if lc:
        out["laptop_cores"] = lc["machine"]["cores"]
    cloud = 0
    for f in sorted(glob.glob(os.path.join(RES, "stage17_runs", "parta", "thr_wcloud*.jsonl"))):
        cloud += sum(1 for line in open(f) if line.strip())
    out["part_a_searches_in_the_cloud"] = cloud
    # Part B item 1
    B1 = jload("stage17_partB1.json")
    if B1:
        out["part_b1"] = _b1(B1)
    B1f = jload("stage17_partB1_first_d209.json")
    if B1f:
        out["part_b1_first_d209"] = _b1({k: v for k, v in B1f.items() if isinstance(v, dict)})
    # Part B item 2
    for key, b2n, algn in (("part_b2", "stage17_partB2.json", "stage17_partb_alg2.json"),
                           ("part_b2_first_d209", "stage17_partB2_first_d209.json", "stage17_partb_alg2_first_d209.json")):
        B2, AL = jload(b2n), jload(algn)
        if B2 and AL:
            out[key] = {"estimates_J": [x["estimate_J"] for x in B2["scored"]],
                        "intervals_J": [x["interval_J"] for x in B2["scored"]],
                        "inside": [x["inside"] for x in B2["scored"]], "kernel_only_J": B2["kernel_only"],
                        "q001_J": B2["q001_J"], "N": B2["N"], "r": B2["r"], "n0": B2["n0"],
                        "cross_section_searches": AL.get("ex_searched"), "population": AL["population"],
                        "population_counts": AL["population_counts"],
                        "fit_breakpoints": (AL.get("fit") or {}).get("k")}
    if os.path.exists(os.path.join(RUNS_B2, "alg2_thr.jsonl")) and "part_b2" in out:
        recs = [json.loads(line) for line in open(os.path.join(RUNS_B2, "alg2_thr.jsonl")) if line.strip()]
        out["part_b2"]["searches_recorded_in_all"] = len(recs)
        out["part_b2"]["searched_after_d209"] = sum(1 for r_ in recs if r_["finished_utc"] >= D209_UTC)
    # Part C
    for key, name in (("part_c", "stage17_partC.json"), ("part_c_first_d209", "stage17_partC_first_d209.json")):
        C = jload(name)
        if not C:
            continue
        rnd, low = C["random"], C["lowest"]
        sr, sl = set(C["sets"]["random"]), set(C["sets"]["lowest"])
        fr, fl = sr - set(rnd["positions"]), sl - set(low["positions"])
        out[key] = {"random": {"searches": rnd["searches"], "failed": rnd["failed"], "used": rnd["used"],
                               "median_abs_d": rnd["median_abs_d"], "fraction_abs_d_le_0.10": rnd["fraction_abs_d_le_0.10"],
                               "E3_above_EX_pct": _pct(rnd["fraction_E3_above_EX"]),
                               "spearman_E3_EX": rnd["spearman_E3_EX"]["rho"], "spearman_E3_E2": rnd["spearman_E3_E2"]["rho"],
                               "residual_sd_on_EX_J": rnd["residual_sd_on_EX"], "residual_sd_on_E2_J": rnd["residual_sd_on_E2"],
                               "breakpoints_on_EX": rnd["fit_on_EX"]["k"], "breakpoints_on_E2": rnd["fit_on_E2"]["k"],
                               "sd_ratio": rnd["sd_ratio_EX_over_E2"]},
                    "lowest": {"searches": low["searches"], "failed": low["failed"], "used": low["used"],
                               "median_abs_d": low["median_abs_d"], "E3_above_EX_pct": _pct(low["fraction_E3_above_EX"])},
                    "overlap": len(sr & sl), "searches": len(sr | sl), "failed": len(fr | fl),
                    "bracket": len(sr | sl) - len(fr | fl),
                    "resolved_runs": C["resolved_runs"], "energy_residual_rel_largest": C["energy_residual_rel_largest"]}
    # item 3
    for key, name in (("item3", "stage17_partc_costs.json"), ("item3_first_d209", "stage17_partc_costs_first_d209.json")):
        K = jload(name)
        if not K:
            continue
        rows = {}
        for u, r_ in K["rows"].items():
            rows[u] = {k: r_[k] for k in ("E2", "EX", "E3", "N", "r", "computable") if k in r_}
            for k in ("rmse_J", "bias_J", "sd_J", "mean_target_J", "n_used", "n_not_finite", "not_converged", "run_again"):
                if k in r_:
                    rows[u][k] = r_[k]
        out[key] = {"budgets_h": K["budgets_h"], "n_reps": K["n_reps"], "n0": K["n0"], "r_min": K["r_min"],
                    "M": K["M"], "costs_s": K["costs_s"], "rows": rows,
                    "run_again": [{k: x[k] for k in ("k", "estimate_J", "target_J", "first_estimate_J")}
                                  for x in K.get("run_again", [])]}
    for key, name in (("item3_relations", "stage17_partc_costs_relations.json"),
                      ("item3_relations_first_d209", "stage17_partc_costs_relations_first_d209.json")):
        R_ = jload(name)
        if R_:
            out[key] = {"breakpoints_X": R_["m_X"]["k"], "breakpoints_3": R_["m_3"]["k"], "s_X_J": R_["s_X"], "s_3_J": R_["s_3"]}
    # the scorecard and V3
    for key, name in (("scorecard", "stage17_scorecard.json"), ("scorecard_first_d209", "stage17_scorecard_first_d209.json")):
        S = jload(name)
        if S:
            v = [x["verdict"] for x in S["verdicts"]]
            out[key] = {"predictions": len(v), "held": v.count("holds"), "failed": v.count("fails"),
                        "rule_numbers": sorted({x for r_ in S["verdicts"] for x in _rule_numbers(r_["rule"])})}
    V3 = jload("stage17_recheck.json")
    if V3:
        out["v3"] = {"rows": len(V3["rows"]), "agree": sum(1 for r_ in V3["rows"] if r_["agree"]),
                     "all_agree": V3["all_agree"]}
    # the registry's counts, read and not changed, and the study's with Stage 17
    reg = os.path.join(ROOT, "manuscript", "rebuild", "data", "predictions_registry.csv")
    if os.path.exists(reg) and "scorecard" in out:
        import csv
        rr = list(csv.DictReader(open(reg)))
        held = sum(1 for r_ in rr if r_["verdict"] == "held")
        failed = sum(1 for r_ in rr if r_["verdict"] == "failed")
        out["registry"] = {"rows": len(rr), "held": held, "failed": failed,
                           "with_stage17": {"predictions": len(rr) + out["scorecard"]["predictions"],
                                            "held": held + out["scorecard"]["held"],
                                            "failed": failed + out["scorecard"]["failed"]}}
    return out


def _b1(B1):
    """Part B item 1's errors at N = 150 and the gains over random choice, each test."""
    out = {}
    for t, v in B1.items():
        rows = v["rows"]
        e = {w: {p: rows["%s|150|%s" % (w, p)]["rmse_q"] for p in ("0.01", "0.05", "0.5")}
             for w in ("random", "uniform", "optimal", "tail")}
        out[t] = {"rmse_q_at_150_J": e, "n_reps": v["n_reps"], "sizes": v["sizes"], "M": v["M"],
                  "fit_breakpoints": v["fit_k"], "fit_monotone": v["fit_monotone"],
                  "gain_at_150_q05": {w: e["random"]["0.05"] / e[w]["0.05"] for w in ("uniform", "optimal", "tail")},
                  "gain_at_150_q01_post_hoc": {w: e["random"]["0.01"] / e[w]["0.01"] for w in ("uniform", "optimal", "tail")}}
    return out


def flat(x, out=None):
    out = [] if out is None else out
    if isinstance(x, dict):
        for v in x.values():
            flat(v, out)
    elif isinstance(x, (list, tuple)):
        for v in x:
            flat(v, out)
    elif isinstance(x, bool):
        pass
    elif isinstance(x, (int, float)):
        out.append(float(x))
    return out


def check(n):
    """Every number a text prints must be one of the gathered values, as the text rounds it, or one of CONSTANTS, or
    inside a form of SKIP. Returns the ones that are not, with their text."""
    vals = flat(n)
    bad = []
    for rel in TEXTS:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            continue
        text = open(p).read()
        if rel in SECTIONED:
            i = text.find(SECTIONED[rel])
            if i < 0:
                continue
            j = text.find("\n## ", i + 4)
            text = text[i:j if j > 0 else len(text)]
        for pat in SKIP:
            text = re.sub(pat, " ", text)
        for tok in re.findall(r"-?\d[\d,]*(?:\.\d+)?(?:e-?\d+)?", text):
            v = float(tok.replace(",", ""))
            if any(_prints_as(c, tok) for c in CONSTANTS):
                continue
            if not any(_prints_as(x, tok) for x in vals):
                bad.append((rel, tok))
    return bad


def _prints_as(x, tok):
    """Whether the gathered value x, printed to the precision of tok, is tok."""
    t = tok.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return False
    if "e" in t.lower():
        mant = t.lower().split("e")[0]
        nd = len(mant.split(".")[1]) if "." in mant else 0
        try:
            return float("%.*e" % (nd, x)) == v
        except (ValueError, OverflowError):
            return False
    if "." in t:
        return round(x, len(t.split(".")[1])) == v
    return round(x) == v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    n = gather()
    with open(OUT, "w") as f:
        json.dump(n, f, indent=1)
    print("wrote %s" % os.path.relpath(OUT, ROOT))
    if args.check:
        bad = check(n)
        for rel, tok in bad:
            print("UNTRACED %s: %s" % (rel, tok))
        print("%d numbers in the texts are not traced to a results file" % len(bad))
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
