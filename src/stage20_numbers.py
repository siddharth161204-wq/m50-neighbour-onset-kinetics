"""Stage 20 (Brief 46): every number of the README's and the note's Stage 20 sections traced to a results file, by
Stage 19's rule and functions (`stage19_numbers`, unchanged): the numbers of the files named here are gathered into
results/stage20_paper_numbers.json, and with --check every number the two sections print must be one of them as the
text rounds it, in its own unit or a thousandth of it (J as kJ, W as kW), or one of the constants named here.
Run: python3 src/stage20_numbers.py [--check]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage19_numbers as N                # noqa: E402

N.OUT = os.path.join(N.RES, "stage20_paper_numbers.json")
N.SOURCES = [
    ("Part A, the histories", "results/stage20_histories.json", ()),
    ("Part B, the clocks, needs and ring", "results/stage20_partB.json", ()),
    ("the direct runs of the needs", "results/stage20_need_check.json", ()),
    ("Part C, the balance", "results/stage20_partC.json", ()),
    ("Part D, the thresholds", "results/stage20_partD.json", ()),
    ("Part F, the synthesis", "results/stage20_synthesis.json", ()),
    ("post hoc", "results/stage20_posthoc.json", ()),
    ("post hoc, the draws", "results/stage20_l2_draws.json", ()),
    ("Stage 19, Part C (its own rows of the cases)", "results/stage19_tables.json", ()),
    ("Stage 19, Part C", "results/stage19_partC.json", ()),
    ("the scorecard", "results/stage20_scorecard.json", ()),
    ("the independent read", "results/stage20_recheck.json", ()),
    ("the registry's totals", "results/stage20_registry_totals.json", ()),
    ("the tables", "results/stage20_tables.json", ()),
    ("A0 checks", "results/stage20_a0_checks.json", ()),
    ("the brief's claims", "results/stage20_brief_claims.json", ()),
]
N.SECTIONED = {"README.md": "## Stage 20", "note/neighbour_onset_note.md": "## Stage 20"}
N.CONSTANTS = {
    138.5: "C4's level, C (D253 (3))", 255.68: "C1's and C8's level, C (D253 (3))", 132.0: "the paper's criterion, C",
    900.0: "the time within which a neighbour's event counts, s", 60.0: "the time within which C1 and C4 count, s (D259 (3))",
    1.131: "the shortest pulse, s (D253 (5))", 5.0: "the 5 s pulse", 21.39: "the archive's pulse, s", 110.0: "the longest release, s",
    100.0: "Stage 18's joint draws, and the ceiling, MW/m2", 3.0: "the gap, mm", 90.0: "the second node's angle, degrees",
    65520.0: "the stored electrical energy, J (D253 (4))", 76741.25: "the median ejected energy, J", 64159.77: "the least",
    89337.78: "the largest", 225837.78: "Stage 14's E_avail, J", 20.0: "the laptop's workers", 1.0: "the 1 Hz record; whole of it",
    29.0: "the predictions", 40.0: "the survey's registered searches", 67.0: "the survey's sources",
}


def close(x, tok, percent=False, _f=N.prints_as):
    return _f(x, tok, percent) or (not percent and _f(x * 1e-3, tok))


N.prints_as = close

if __name__ == "__main__":
    sys.exit(N.main(out=N.OUT))
