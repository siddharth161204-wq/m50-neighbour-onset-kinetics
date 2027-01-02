#!/usr/bin/env python3
"""Stage 21 (Brief 49), Part A: the gate, by the rule of D264 applied to the two tables of the ledger and to nothing else.
Rule (a): a set goes on if none of its inputs of kind (a), numbers 1 to 11, is "not in print". An "open part" of the
set-up, numbers 6 to 11, is bracketed (D264 (2)); one of the cell's own, numbers 1 to 5, passes by the author's word
alone, which he gave for a cell without a name (D266 (2)).
Rule (b): a model of an NCA positive passes if each of its items is "in print" (D264 (3)); only then is its check run.
The gate (D264 (7)): a set goes on if it passes (a) and a model passes (b); if no model passes, the stage ends with Part A.
Writes results/stage21_gate.json. Run: python3 src/stage21_gate.py"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN = os.path.join(ROOT, "inputs", "stage21")


def read(name):
    return list(csv.DictReader(open(os.path.join(IN, name), encoding="utf-8")))


def main():
    led, mod = read("ledger.csv"), read("nca_models.csv")
    sets, models = {}, {}
    for cell in dict.fromkeys(r["cell"] for r in led):
        own = [r for r in led if r["cell"] == cell and int(r["n"]) <= 11]
        assert len(own) == 11 and all(r["kind"].startswith("a") for r in own)
        miss = [r["input"] for r in own if r["state"] == "not in print"]
        sets[cell] = {"rule_a": "falls" if miss else "passes", "not_in_print": miss,
                      "by_the_authors_word": [r["input"] for r in own if r["state"] == "open part" and int(r["n"]) <= 5],
                      "bracketed": [r["input"] for r in own if r["state"] == "open part" and int(r["n"]) >= 6]}
    for m in dict.fromkeys(r["model"] for r in mod):
        rows = [r for r in mod if r["model"] == m]
        models[m] = {"rule_b": "passes" if all(r["state"] == "in print" for r in rows) else "does not pass",
                     "lacks": {r["item"]: r["state"] for r in rows if r["state"] != "in print"}}
    any_model = any(m["rule_b"] == "passes" for m in models.values())
    for s in sets.values():
        s["goes_on"] = s["rule_a"] == "passes" and any_model
    out = {"what": "the gate of Stage 21, by D264 from inputs/stage21/ledger.csv and nca_models.csv", "sets": sets, "nca_models": models,
           "a_model_passes": any_model, "stage": "goes on" if any(s["goes_on"] for s in sets.values()) else "ends with Part A",
           "predictions_registered": 0, "runs_made": 0}
    with open(os.path.join(ROOT, "results", "stage21_gate.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    for c, s in sets.items():
        print(c, "|", s["rule_a"], s["not_in_print"], "| goes on:", s["goes_on"])
    for m, v in models.items():
        print(m, "|", v["rule_b"], list(v["lacks"]))
    print(out["stage"])


if __name__ == "__main__":
    main()
