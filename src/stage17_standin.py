"""Stage 17: the analysis and the independent check V3 run end to end on stand-in thresholds, before any threshold of
Part A is read (DECISIONS.md D204). No model is run. Every search is A2's rule (`stage17_models.search`) on a stand-in
event, "the energy is at least a threshold that is a smooth function of the draw", so that the records have the form
and the runs of real ones; three draws are made to end as a zero, an above and a failed search. The tree is a scratch
directory (never results/); the check's verdict on it is written to results/stage17_recheck_standin.json.

These thresholds are stand-ins: nothing computed from them is a result of this stage.

Run: python3 src/stage17_standin.py [scratch directory]
"""
import json
import math
import os
import shutil
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_models as MD                # noqa: E402
import stage17_run as RUN                  # noqa: E402
import stage17_analysis as AN              # noqa: E402
import stage17_recheck as RC               # noqa: E402

PT, ST = MD.TESTS
ODD = {("lumped", PT, 257): "zero", ("section", ST, 11): "failed"}   # pool positions made to end otherwise
ODD_AK = {("section", ST, 3): "above"}                               # AK row 3


def standin_E(model, test, d):
    """A stand-in threshold of a draw: the contact and the specific heat set E2 after the strong trigger, the roll's
    conductivity and the kinetics add to EX, E3 a little above EX; after the weak trigger the roll sets both."""
    kin = (sum(d["kin"]) % 97) / 97.0 - 0.5
    lh = math.log(3700.0 / d["h_c"]) / math.log(18.5)
    c, kr = d["c_roll"] / 1022.0, d["k_r"] / 1.3
    if test == PT:
        E2 = (2200.0 + 7300.0 * lh ** 1.3) * c * (1.0 + 0.01 * kin)
        EX = (6500.0 + 2500.0 * lh) * math.sqrt(c * kr) * (1.0 + 0.02 * kin)
    else:
        E2 = 12000.0 * c * (1.0 + 0.02 * kin)
        EX = 10281.0 * math.sqrt(c * kr) * (1.0 + 0.01 * kin)
    return {"lumped": E2, "section": EX, "resolved": EX * (1.01 + 0.03 * d["h_c"] / 3700.0)}[model]


def install(tree):
    """Point the runner and the analysis at the scratch tree and replace the models by the stand-in."""
    RUN.RUNS = os.path.join(tree, "stage17_runs")
    a0 = os.path.join(AN.RES, "stage17_a0")             # Part A0's records, read for the nominal draw's EX
    AN.RES = tree
    if not os.path.exists(os.path.join(tree, "stage17_a0")):
        os.symlink(a0, os.path.join(tree, "stage17_a0"))
    D = MD.design(RUN.N_PART_A[PT])
    pos = {}
    for j in range(2 * RUN.N_PART_A[PT]):
        pos[MD.draw_key(MD.pool_draw(D, j))] = j
    ak = {MD.draw_key(D["AK"][i]): i for i in range(RUN.N_PART_A[PT])}

    def fake(model, test, draw, log=None, label=None):
        dk = MD.draw_key(draw)
        odd = ODD.get((model, test, pos.get(dk))) or ODD_AK.get((model, test, ak.get(dk)))
        target = {"zero": -1.0, "above": 2.0e6}.get(odd, standin_E(model, test, draw))

        def run_at(E):
            if odd == "failed" and E != 8000.0:
                raise RuntimeError("a stand-in failure at the second run")
            return {"event": E >= target, "t_s": 300.0 if E >= target else None, "peak_C": 300.0, "wall_s": 0.0}
        res = MD.search(run_at)
        res.update({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label,
                    "wall_s_this_call": 0.0, "wall_s_of_runs": 0.0})
        return res
    MD.threshold = fake


def main(tree=None):
    tree = tree or tempfile.mkdtemp(prefix="stage17_standin_")
    if os.path.exists(os.path.join(tree, "stage17_runs")):
        shutil.rmtree(os.path.join(tree, "stage17_runs"))
    install(tree)
    import builtins
    quiet, builtins.print = builtins.print, (lambda *a, **k: None)
    try:
        RUN.work_a(1, 1)
        RUN.work_c("C", 1, 1)
    finally:
        builtins.print = quiet
    w = lambda f, o: json.dump(AN._jsonable(o), open(os.path.join(tree, f), "w"))
    w("stage17_partA.json", {t: AN.part_a(t) for t in MD.TESTS})
    w("stage17_partB1.json", {t: AN.part_b1(t, sizes=(150,)) for t in MD.TESTS})
    w("stage17_partC.json", AN.part_c())
    load = lambda f: json.load(open(os.path.join(tree, f)))
    w("stage17_scorecard.json", {"verdicts": AN.score({"A": load("stage17_partA.json"), "B1": load("stage17_partB1.json"),
                                                       "B2": None, "C": load("stage17_partC.json")})})
    out = RC.recheck(tree)
    keep = {k: out[k] for k in ("all_agree", "disagreements", "verdicts", "part_a_searches", "part_a_conflicts",
                                "part_a_replay_differences", "design_differences")}
    keep["numbers_compared"] = len(out["rows"])
    keep["what"] = ("V3 on stand-in thresholds (no model run): the analysis and the separate check, set against each "
                    "other; the numbers are stand-ins, not results")
    keep["odd_searches"] = {"zero": "E2 at pool position 257 in PT-Exp4", "failed": "EX at pool position 11 in ST-Exp3",
                            "above": "EX at AK row 3 in ST-Exp3"}
    keep["rows"] = out["rows"]
    json.dump(keep, open(os.path.join(AN.HERE, "..", "results", "stage17_recheck_standin.json"), "w"), indent=1,
              default=float)
    print("stand-in: %d numbers and verdicts compared, %d disagree; all agree: %s"
          % (len(out["rows"]), len(out["disagreements"]), out["all_agree"]))
    for r in out["disagreements"]:
        print("  ", r["number"], r["recheck"], r["analysis"])
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
