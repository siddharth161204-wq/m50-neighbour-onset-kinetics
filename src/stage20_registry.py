#!/usr/bin/env python3
"""Stage 20's rows for the predictions registry (Brief 46), in the registry's columns as Stage 19 wrote them: one row a
prediction, its statement the pass rule and its expectation the central value, each in the words of its line of
`predictions_stage20.md`, its verdict the scorecard's, and its mark in the column "foreseen_basis". The registry itself
lies under `manuscript/`, which this stage does not touch; the rows go to `results/stage20_registry_rows.csv`, and the
study's totals with them to `results/stage20_registry_totals.json`.
Run: python3 src/stage20_registry.py
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage19_registry as R19             # noqa: E402  (unchanged: COLUMNS, pieces, TOTALS_FROM)

RES = os.path.join(R19.ROOT, "results")
NOT_LISTED = "Stage 20 was made after the manuscript, and neither document reports it"


def main():
    card = json.load(open(os.path.join(RES, "stage20_scorecard.json")))["predictions"]
    rows = []
    for n, line in enumerate(open(os.path.join(R19.ROOT, "predictions_stage20.md"), encoding="utf-8"), 1):
        m = re.match(r"\*\*(P\d+[a-z]?)\.", line)
        if not m:
            continue
        central, rule = R19.pieces(line.rstrip("\n"))
        v = card[m.group(1)]
        rows.append(dict(zip(R19.COLUMNS, ("20", m.group(1), rule, central, v["verdict"], "no" if v["verdict"] == "failed" else "",
                                           "mark: " + v["mark"], "predictions_stage20.md:%d" % n, "no", NOT_LISTED, ""))))
    assert len(rows) == len(card)
    with open(os.path.join(RES, "stage20_registry_rows.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=R19.COLUMNS)
        w.writeheader()
        w.writerows(rows)
    out = {"what": "predictions committed, held and failed: the registry under manuscript/ (read, not changed) and the rows of "
                   "Stages 17 to 20, each counted from its file by src/stage20_registry.py", "files": {}, "by_file": {}}
    names = R19.TOTALS_FROM + [("stage20", "results/stage20_registry_rows.csv")]
    for name, f in names:
        rs = list(csv.DictReader(open(os.path.join(R19.ROOT, f), encoding="utf-8")))
        out["files"][name] = f
        out["by_file"][name] = {"committed": len(rs), "held": sum(r["verdict"] == "held" for r in rs),
                                "failed": sum(r["verdict"] == "failed" for r in rs),
                                "not_scored": sum(r["verdict"] not in ("held", "failed") for r in rs)}
    for label, keep in (("before_stage20", names[:-1]), ("with_stage20", names)):
        out[label] = {k: sum(out["by_file"][n][k] for n, _f in keep) for k in ("committed", "held", "failed", "not_scored")}
    with open(os.path.join(RES, "stage20_registry_totals.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(out["by_file"]["stage20"], out["before_stage20"], out["with_stage20"])


if __name__ == "__main__":
    main()
