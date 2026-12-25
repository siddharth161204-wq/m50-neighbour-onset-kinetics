#!/usr/bin/env python3
"""Stage 19's rows for the predictions registry (Brief 40), in the registry's columns as Stage 18 wrote them
(`results/stage18_registry_rows.csv`): one row per prediction P0 to P12, its statement the pass rule and its
expectation the central value, each in the words of its line of `predictions_stage19.md`, its verdict the scorecard's
(`results/stage19_scorecard.json`): held, failed, or not scored. No expectation in the predictions is of a failure,
so a failed prediction was not foreseen. The registry itself lies under `manuscript/`, which this stage does not
touch; the rows are written to `results/stage19_registry_rows.csv`. The study's totals with these rows (the
registry, read and not changed, and Stages 17 to 19's rows, each counted from its file) are written to
`results/stage19_registry_totals.json` (D250), so that the README's count is traced to a file.

Run: python3 src/stage19_registry.py
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
COLUMNS = ("stage", "prediction", "statement", "expectation", "verdict", "foreseen", "foreseen_basis", "source",
           "in_table_s2", "not_listed_because", "expectation_in_table_s2")
NOT_LISTED = "Stage 19 was made after the manuscript, and neither document reports it"
ORDER = ["P%d" % k for k in range(13)]


def lines_of(path):
    """{label: (line number, line)} for each prediction's line, '**P<k>. ...'."""
    out = {}
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        m = re.match(r"\*\*(P\d+)\.", line)
        if m:
            out[m.group(1)] = (n, line.rstrip("\n"))
    return out


def pieces(line):
    """The central value ('Central: ...' to the next 'Reason:' or 'Pass rule:') and the pass rule ('Pass rule: ...' to
    the line's end), each the line's own words."""
    c = re.search(r"Central(?: \([^)]*\))?: (.*?)(?= Reason: | Pass rule: |$)", line)
    r = re.search(r"Pass rule: (.*)$", line)
    if not c or not r:
        raise RuntimeError("no central value or pass rule on: %s" % line[:80])
    return c.group(1).strip(), r.group(1).strip()


def rows(card, lines):
    out = []
    for key in ORDER:
        if key not in lines:
            raise RuntimeError("predictions_stage19.md has no line for %s" % key)
        n, line = lines[key]
        central, rule = pieces(line)
        v = card.get(key)
        verdict = ("held" if v["held"] else "failed") if isinstance(v, dict) else "not scored"
        out.append(dict(zip(COLUMNS, ("19", key, rule, central, verdict, "no" if verdict == "failed" else "", "",
                                      "predictions_stage19.md:%d" % n, "no", NOT_LISTED, ""))))
    return out


def main(root=ROOT):
    card = json.load(open(os.path.join(root, "results", "stage19_scorecard.json")))["predictions"]
    rs = rows(card, lines_of(os.path.join(root, "predictions_stage19.md")))
    with open(os.path.join(root, "results", "stage19_registry_rows.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rs)
    print("wrote results/stage19_registry_rows.csv: %s" % ", ".join("%s %s" % (r["prediction"], r["verdict"])
                                                                    for r in rs))
    write_totals(root)
    return 0


TOTALS_FROM = [("registry", "manuscript/rebuild/data/predictions_registry.csv"),
               ("stage17", "results/stage17_registry_rows.csv"), ("stage18", "results/stage18_registry_rows.csv"),
               ("stage19", "results/stage19_registry_rows.csv")]


def write_totals(root=ROOT):
    """The number committed, held and failed in each file of TOTALS_FROM, before Stage 19 and with it (D250)."""
    out = {"what": "predictions committed, held and failed: the registry under manuscript/ (read, not changed) and "
                   "the registry rows of Stages 17, 18 and 19, each counted from its file by src/stage19_registry.py",
           "files": {}, "by_file": {}}
    for name, f in TOTALS_FROM:
        rs = list(csv.DictReader(open(os.path.join(root, f), encoding="utf-8")))
        out["files"][name] = f
        out["by_file"][name] = {"committed": len(rs), "held": sum(r["verdict"] == "held" for r in rs),
                                "failed": sum(r["verdict"] == "failed" for r in rs),
                                "not_scored": sum(r["verdict"] not in ("held", "failed") for r in rs)}
    for label, names in (("before_stage19", ("registry", "stage17", "stage18")),
                         ("with_stage19", ("registry", "stage17", "stage18", "stage19"))):
        out[label] = {k: sum(out["by_file"][n][k] for n in names) for k in ("committed", "held", "failed", "not_scored")}
    with open(os.path.join(root, "results", "stage19_registry_totals.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/stage19_registry_totals.json: before %s, with Stage 19 %s"
          % (out["before_stage19"], out["with_stage19"]))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ROOT))
