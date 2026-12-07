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
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
OUT = os.path.join(RES, "stage17_paper_numbers.json")
TEXTS = ["note/stage17_method.md", "README.md"]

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
    r"Stage\s*[0-9]+", r"Part\s*[A-Z][0-9](?:\.[0-9]+)?", r"Brief\s*[0-9]+", r"D[0-9]{1,3}\b",
    r"item[s]?\s*\([0-9]+\)(?:\s*(?:to|and|,)\s*\([0-9]+\))*", r"\([0-9]+\)",
    r"version\s*[0-9]+", r"\bv[0-9]+(?:\.[0-9]+)*", r"arXiv:[0-9.]+(?:v[0-9]+)?",
    r"10\.[0-9]{4,}/[^\s,;)]+", r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
    r"[0-9]{1,2}\s+[A-Z][a-z]+\s+[0-9]{4}",         # dates written out
    r"\b[0-9a-f]{7,40}\b",                        # commits and hashes
    r"\([12][0-9]{3}\)",                          # citation years
    r"\b[a-zA-Z]_[LR0]\b", r"\bN0\b", r"\bm[0-9]\b", r"\bSHA-256\b",
    r"[0-9]+ to [0-9]+(?:,| )",                   # page ranges of the citation
    r"issue\s*[0-9]+", r"Journal on Uncertainty Quantification\s*[0-9]+",
    r"(?m)^#{1,6}\s*[0-9]+\.",                     # the numbered headings of this note
    r"section\s*[0-9]+\s*above",
    r"[A-Za-z][A-Za-z.\-/]*[0-9]+[A-Za-z0-9]*",     # identifiers that carry digits (repositories, article numbers)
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
    200.0: "the tail fits of the authors' 100 saved samples, two per sample (results/stage17_ridge_check.json)",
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
    return n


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
        if rel == "README.md":
            i = text.find("## Stage 17")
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
