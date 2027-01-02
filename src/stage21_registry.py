#!/usr/bin/env python3
"""Stage 21 (Brief 49): the registry's rows and totals. The stage ended with Part A and registered no prediction, so its
file of rows holds the header alone; the totals are counted again from the registry under `manuscript/` (read, not
changed) and from the rows of Stages 17 to 21, as src/stage20_registry.py did.
Run: python3 src/stage21_registry.py"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage19_registry as R19             # noqa: E402  (unchanged: COLUMNS, TOTALS_FROM, ROOT)

KEYS = ("committed", "held", "failed", "not_scored")
NAMES = R19.TOTALS_FROM + [("stage20", "results/stage20_registry_rows.csv"), ("stage21", "results/stage21_registry_rows.csv")]


def main():
    assert not os.path.exists(os.path.join(R19.ROOT, "predictions_stage21.md"))
    with open(os.path.join(R19.ROOT, "results", "stage21_registry_rows.csv"), "w", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, fieldnames=R19.COLUMNS).writeheader()
    out = {"what": "predictions committed, held and failed, each counted from its file by src/stage21_registry.py; Stage 21 "
                   "ended with Part A and registered none", "files": dict(NAMES), "by_file": {}}
    for name, f in NAMES:
        v = [r["verdict"] for r in csv.DictReader(open(os.path.join(R19.ROOT, f), encoding="utf-8"))]
        out["by_file"][name] = dict(zip(KEYS, (len(v), v.count("held"), v.count("failed"), len(v) - v.count("held") - v.count("failed"))))
    for label, names in (("before_stage21", NAMES[:-1]), ("with_stage21", NAMES)):
        out[label] = {k: sum(out["by_file"][n][k] for n, _f in names) for k in KEYS}
    with open(os.path.join(R19.ROOT, "results", "stage21_registry_totals.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(out["by_file"]["stage21"], out["before_stage21"], out["with_stage21"])


if __name__ == "__main__":
    main()
