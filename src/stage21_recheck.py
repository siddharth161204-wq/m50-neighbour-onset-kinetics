"""Stage 21, Part A: an independent second program for the gate, the registry and the ledger's numbers.

This program was written by the stage's independent reader from the text of the decisions D262 to D273
alone, without the first program having been opened. It derives again, by its own code, (a) the verdict
of rule (a) on each set of tests and of rule (b) on each model of an NCA positive, and whether the stage
goes on; (b) the number of predictions committed, held and failed; (c) the ledger's derived numbers;
and (d) whether the numbers of kind (a) in the ledger stand in the second reading or in the survey.
The four derivations were written and run before any result of the first program was read. Two things
were written after that first run. Part (d), which has no counterpart in the first program, was taught
that a source may print a number in mAh, micrometres or kHz where the ledger prints Ah, mm or Hz, and
to set apart the numbers that the ledger computes and part (c) checks. The comparison was written last,
because it has to know under which names the first program's results stand; it changes no derivation,
and where the two programs differ it says so and alters neither.

It uses the standard library only, writes `results/stage21_recheck.json` with every comparison, and
prints the number of disagreements.

Run: python3 src/stage21_recheck.py
"""
import csv
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "inputs" / "stage21"
RESULTS = ROOT / "results"

OWN = (2, 3, 4, 5)            # size, mass, capacity with the test's state of charge, wall: D264 (1)
NAME = 1                      # maker and type: D264 (1), loosened by the author's word in D266 (2)
SETUP_NEEDED = (6, 7, 8, 9)   # arrangement with gap, trigger, holder with cooling, thermocouples: D264 (2)
SETUP_BRACKETED = (10, 11)    # ambient and sampling may be bracketed where not given: D264 (2)
PASSING_SETUP = ("in print", "open part")  # an open part is a bracketed detail of a thing that is in print


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def short(name):
    for key in ("Lishen", "4.8 Ah", "P42A"):
        if key in name:
            return key
    raise ValueError(name)


# (a) the gate -----------------------------------------------------------------------------------

def rule_a(ledger):
    """A set passes if its cell passes D264 (1), as D266 (2) reads it, and its set-up passes D264 (2)."""
    sets = {}
    for row in ledger:
        sets.setdefault(short(row["cell"]), {})[int(row["n"])] = row
    verdicts = {}
    for key, rows in sets.items():
        if sorted(rows) != list(range(1, 29)):
            raise ValueError("the ledger does not hold the 28 inputs of %s" % key)
        lacking = [n for n in OWN if rows[n]["state"] != "in print"]
        named = rows[NAME]["state"] == "in print"
        # Without a name the cell goes on only if its paper prints every other number of its own.
        if not named and lacking:
            lacking.insert(0, NAME)
        lacking += [n for n in SETUP_NEEDED if rows[n]["state"] not in PASSING_SETUP]
        for n in OWN + SETUP_NEEDED:
            if rows[n]["state"] in PASSING_SETUP and not rows[n]["value"].strip():
                lacking.append(n)
        verdicts[key] = {"passes": not lacking, "named": named, "lacking": lacking,
                         "lacking_names": [rows[n]["input"] for n in lacking],
                         "bracketed": [n for n in SETUP_NEEDED + SETUP_BRACKETED
                                       if rows[n]["state"] != "in print"]}
    return verdicts


def rule_b(models):
    """A model passes if every item that D264 (3) asks for is in print and in hand."""
    verdicts = {}
    for row in models:
        entry = verdicts.setdefault(row["model"], {"items": 0, "lacking": []})
        entry["items"] += 1
        if row["state"] != "in print":
            entry["lacking"].append({"item": row["item"], "state": row["state"]})
    for name, entry in verdicts.items():
        text = " ".join(r["item"] for r in models if r["model"] == name).lower()
        # The five things that D264 (3) asks for; an item that the file does not list counts as lacking.
        asked = {"steps": "steps", "rate parameters": r"parameter|pre-exponential",
                 "starting amounts": "starting amount", "heat": "heat",
                 "a number of its own behaviour": "own behaviour"}
        entry["not_listed"] = [k for k, pattern in asked.items() if not re.search(pattern, text)]
        entry["passes"] = not entry["lacking"] and not entry["not_listed"]
    return verdicts


def gate(verdicts_a, verdicts_b):
    """D264 (7): a set goes on if it passes rule (a) and at least one model passes rule (b)."""
    model = any(v["passes"] for v in verdicts_b.values())
    on = sorted(k for k, v in verdicts_a.items() if v["passes"] and model)
    return {"a_model_passes": model, "sets_that_go_on": on, "stage_goes_on": bool(on)}


# (b) the registry --------------------------------------------------------------------------------

def registry():
    files = [ROOT / "manuscript" / "rebuild" / "data" / "predictions_registry.csv"]
    files += [RESULTS / ("stage%d_registry_rows.csv" % n) for n in range(17, 22)]
    out, seen = {"files": {}}, set()
    total = {"committed": 0, "held": 0, "failed": 0}
    for path in files:
        rows = read_csv(path)
        count = {"committed": len(rows), "held": 0, "failed": 0}
        for row in rows:
            key = (row["stage"], row["prediction"])
            if key in seen:
                raise ValueError("counted twice: %s %s" % key)
            seen.add(key)
            count[row["verdict"]] += 1     # any other verdict stops the program
        for k in total:
            total[k] += count[k]
        out["files"][str(path.relative_to(ROOT))] = count
    out["total"] = total
    return out


# (c) the derived numbers -------------------------------------------------------------------------

def numbers(text):
    """All numbers in a text, with thousands commas taken out, as they are printed."""
    return re.findall(r"(?<![\w.])\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text))


def agrees(value, printed):
    """True if the value rounds to the printed number within half of its last digit."""
    digits = len(printed.split(".")[1]) if "." in printed else 0
    return abs(value - float(printed)) <= 0.5 * 10 ** -digits * (1 + 1e-9)


def derived(ledger, second):
    cell = {}
    for row in ledger:
        cell.setdefault(short(row["cell"]), {})[int(row["n"])] = row
    checks = []

    def check(what, value, key, n, field="value"):
        text = cell[key][n][field]
        hits = [p for p in numbers(text) if agrees(value, p)]
        checks.append({"what": what, "cell": key, "input": n, "computed": round(value, 4),
                       "printed": hits[0] if hits else None, "text": text, "agrees": bool(hits)})

    def first(text, unit):
        return float(re.search(r"(\d+(?:\.\d+)?)[^,;]*? ?" + unit, text).group(1))

    # Energies: capacity times voltage.
    for key, volt in (("Lishen", 3.60), ("4.8 Ah", 3.62), ("P42A", 3.6)):
        text = cell[key][4]["value"]
        ampere_hours = first(text, "Ah")
        if str(volt) not in text and "%.2f" % volt not in text:
            raise ValueError("the voltage of %s is not in the ledger" % key)
        check("energy, Wh", ampere_hours * volt, key, 4)
        if key != "P42A":
            check("energy, J", ampere_hours * volt * 3600, key, 4)
    check("energy from the specific energy, Wh", 257 * 67.5 / 1000, "4.8 Ah", 4)

    # Heat capacities: the cell's own mass times the range of specific heats.
    masses = {key: float(numbers(cell[key][3]["value"])[0]) for key in cell}
    for key, mass in masses.items():
        low, high = [float(p) for p in numbers(cell[key][19]["value"])[:2]]
        check("heat capacity, lower end, J/K", mass * low / 1000, key, 19)
        check("heat capacity, upper end, J/K", mass * high / 1000, key, 19)

    # The trigger's energies: Walker et al.'s totals times the share through the body.
    walker = {"K500": [(85.8, 0.32), (82.5, 0.33), (96.4, 0.30)], "M50": [(85.2, 0.17), (98.3, 0.24)]}
    body = {k: [t * s for t, s in v] for k, v in walker.items()}
    ejected = {k: [t * (1 - s) for t, s in v] for k, v in walker.items()}
    for key in cell:
        for n, part in ((24, body), (25, ejected)):
            every = part["K500"] + part["M50"]
            check("trigger, least, kJ", min(every), key, n)
            check("trigger, largest, kJ", max(every), key, n)
            for name in part:
                check("trigger, %s, least, kJ" % name, min(part[name]), key, n, "note")
                check("trigger, %s, largest, kJ" % name, max(part[name]), key, n, "note")
        # Energy over mean heat rate, the K500's three triggers (rates from the second reading).
        rate = {}
        for row in second:
            if "average heat rate" in row["quantity"]:
                rate[row["quantity"].split(":")[0]] = json.loads(row["value_read"])[0]
        lengths = [85.8 / rate["Heater (ISC)"], 82.5 / rate["Heater (Non-ISC)"],
                   96.4 / rate["Nail Penetration"]]
        check("length of the K500's event, least, s", min(lengths), key, 26, "note")
        check("length of the K500's event, largest, s", max(lengths), key, 26, "note")
        # The upper end of the positive's share: 25.19 g of paste in a cell of 67.02 g.
        check("positive's share, upper end", 25.19 / 67.02, key, 17)

    # The eighth cell's distance: it touches two neighbours in the ring that touch each other.
    # The trigger is at the origin; the two are at 60 degrees from each other, one pitch away.
    ax, ay, bx, by = 1.0, 0.0, 0.5, math.sqrt(3) / 2
    distance = math.hypot(ax + bx, ay + by)
    text = cell["4.8 Ah"][6]["value"]
    checks.append({"what": "distance of the eighth cell, pitches", "cell": "4.8 Ah", "input": 6,
                   "computed": round(distance, 4), "printed": "square root of three pitches",
                   "text": text, "agrees": "square root of three pitches" in text
                   and abs(distance - math.sqrt(3)) < 1e-12})
    tests = re.search(r"(\d+) tests \((\d+), (\d+), (\d+)\)", text)
    parts = [int(tests.group(i)) for i in range(1, 5)]
    checks.append({"what": "tests at the three gaps, sum", "cell": "4.8 Ah", "input": 6,
                   "computed": sum(parts[1:]), "printed": str(parts[0]), "text": text,
                   "agrees": sum(parts[1:]) == parts[0]})

    # The mean, least and largest of the ten masses of the P42A.
    ten = [json.loads(r["value_read"]) for r in second if r["quantity"].startswith("masses before test T1")]
    if len(ten) != 1 or len(ten[0]) != 10:
        raise ValueError("the ten masses are not in the second reading")
    check("mean of the ten masses, g", sum(ten[0]) / 10, "P42A", 3)
    check("least of the ten masses, g", min(ten[0]), "P42A", 3)
    check("largest of the ten masses, g", max(ten[0]), "P42A", 3)

    # The differences between the Lishen cell's two sizes.
    check("difference of the two diameters, mm", 21.7 - 21, "Lishen", 2, "note")
    check("difference of the two lengths, mm", 70.9 - 70, "Lishen", 2, "note")
    return checks


# (d) the cells' own numbers in the second reading or the survey ----------------------------------

def sourced(ledger, second, survey, computed):
    own = {"Lishen": lambda r: re.match(r"1[a-o]", r["row"]) or "LR2170SF" in r["place"],
           "4.8 Ah": lambda r: re.match(r"2[a-h]", r["row"]) or "the second set's article" in r["place"],
           "P42A": lambda r: r["row"].startswith("3-") or "P42A" in r["place"]}
    fields = ("value_read", "unit", "words", "note")

    def found(number, texts):
        value = float(number)
        return any(float(p) == value for t in texts for p in numbers(t))

    def strings(node):
        if isinstance(node, dict):
            for v in node.values():
                yield from strings(v)
        elif isinstance(node, list):
            for v in node:
                yield from strings(v)
        elif node is not None:
            yield str(node)

    def survey_of(key):
        names = {"Lishen": ("lao", "lishen", "lr2170"), "4.8 Ah": ("128144",), "P42A": ("p42a", "fransson", "234916", "the chamber's paper")}
        out = []
        for source in survey["sources"]:
            head = " ".join(str(source.get(k, "")) for k in ("key", "reference", "doi_or_url", "cell")).lower()
            if any(n in head for n in names[key]):
                out += list(strings(source))
        part = {"Lishen": "L", "4.8 Ah": "M"}.get(key)
        if part:
            out += list(strings(survey["setups_read"][part]))
        return out

    out = []
    for row in ledger:
        key, n = short(row["cell"]), int(row["n"])
        if n not in (2, 3, 4, 5, 6, 11):
            continue
        near = [r[f] for r in second if own[key](r) for f in fields]
        survey_near = survey_of(key)
        for number in numbers(row["value"]):
            # The same quantity in the unit that the source may print: mAh, micrometres, kHz.
            factor = {4: 1000, 5: 1000, 11: 0.001}.get(n)
            scaled = [number] + (["%g" % (float(number) * factor)] if factor else [])
            if any(found(s, near) for s in scaled):
                where = "second reading, the cell's own rows"
            elif any(found(s, survey_near) for s in scaled):
                where = "survey, the cell's own sources"
            elif (key, n, number) in computed:
                where = "computed by the ledger, checked in part (c)"
            else:
                where = None
            out.append({"cell": key, "input": n, "name": row["input"], "number": number,
                        "stands_in": where})
    return out


# the comparison ------------------------------------------------------------------------------------

def compare(a, b, go, counted, ledger):
    """Sets every verdict and count beside the first program's and the brief's figures."""
    first = json.loads((RESULTS / "stage21_gate.json").read_text(encoding="utf-8"))
    totals = json.loads((RESULTS / "stage21_registry_totals.json").read_text(encoding="utf-8"))
    names = {(short(r["cell"]), int(r["n"])): r["input"] for r in ledger}
    out = []

    def put(what, here, there):
        out.append({"what": what, "here": here, "first_program": there, "agrees": here == there})

    sets = {short(k): v for k, v in first["sets"].items()}
    put("the sets", sorted(a), sorted(sets))
    for key, v in a.items():
        put("rule (a), %s" % key, "passes" if v["passes"] else "falls", sets[key]["rule_a"])
        put("rule (a), %s, not in print" % key, v["lacking_names"], sets[key]["not_in_print"])
        put("rule (a), %s, bracketed" % key, [names[key, n] for n in v["bracketed"]], sets[key]["bracketed"])
        put("goes on, %s" % key, key in go["sets_that_go_on"], sets[key]["goes_on"])
    put("the models", sorted(b), sorted(first["nca_models"]))
    for name, v in b.items():
        put("rule (b), %s" % name, "passes" if v["passes"] else "does not pass", first["nca_models"][name]["rule_b"])
        put("rule (b), %s, lacks" % name, {x["item"]: x["state"] for x in v["lacking"]}, first["nca_models"][name]["lacks"])
    put("a model passes", go["a_model_passes"], first["a_model_passes"])
    put("the stage", "goes on" if go["stage_goes_on"] else "ends with Part A", first["stage"])
    put("predictions registered", counted["files"]["results/stage21_registry_rows.csv"]["committed"],
        first["predictions_registered"])
    for label, path in totals["files"].items():
        for k in ("committed", "held", "failed"):
            put("registry, %s, %s" % (label, k), counted["files"][path][k], totals["by_file"][label][k])
    brief = {"committed": 189, "held": 117, "failed": 72}
    for k in brief:
        put("registry, all, %s" % k, counted["total"][k], totals["with_stage21"][k])
        out.append({"what": "registry, all, %s, beside the brief" % k, "here": counted["total"][k],
                    "brief": brief[k], "agrees": counted["total"][k] == brief[k]})
    return out


def main():
    ledger = read_csv(INPUTS / "ledger.csv")
    models = read_csv(INPUTS / "nca_models.csv")
    second = read_csv(INPUTS / "second_reading.csv")
    survey = json.loads((INPUTS / "survey.json").read_text(encoding="utf-8"))
    a, b = rule_a(ledger), rule_b(models)
    go, counted = gate(a, b), registry()
    numbers_checked = derived(ledger, second)
    computed = {(c["cell"], c["input"], c["printed"]) for c in numbers_checked if c["agrees"]}
    stands = sourced(ledger, second, survey, computed)
    compared = compare(a, b, go, counted, ledger)
    groups = {"with the first program and the brief": [c for c in compared if not c["agrees"]],
              "derived numbers": [c for c in numbers_checked if not c["agrees"]],
              "numbers of kind (a) that stand nowhere": [c for c in stands if not c["stands_in"]]}
    count = sum(len(v) for v in groups.values())
    out = {"what": "Stage 21, Part A, derived a second time by src/stage21_recheck.py from D262 to D273",
           "comparisons": len(compared) + len(numbers_checked) + len(stands),
           "disagreements": count, "disagreements_listed": groups,
           "rule_a": a, "rule_b": b, "gate": go, "registry": counted,
           "compared": compared, "derived": numbers_checked, "sourced": stands}
    with open(RESULTS / "stage21_recheck.json", "w", encoding="utf-8") as handle:
        json.dump(out, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    print("compared with the first program and the brief:", len(compared), "| derived numbers:",
          len(numbers_checked), "| numbers of kind (a):", len(stands))
    print("disagreements:", count)
    for label, items in groups.items():
        for item in items:
            print(" ", label, "|", json.dumps(item, ensure_ascii=False))


if __name__ == "__main__":
    main()
