"""Stage 19: every number the stage's own texts quote, traced to a results file (Brief 40: every number in the README
and the note is traced by script to a results file).

The numbers of each results file named in SOURCES are gathered into results/stage19_paper_numbers.json under the
file's name, leaving out what holds a value for each draw or each energy (the per-draw lists, and any list longer than
LONG), so that a number of a text cannot be matched by chance by one of thousands. The paper's measured values, as
this stage digitised and transcribed them (inputs/read2024/), are gathered with them, under their own names. Values of
the method that a text may print are the CONSTANTS, each with where it is recorded.

Run: python3 src/stage19_numbers.py
With --check it also reads the texts (the README's and the note's Stage 19 sections) and requires every number in
them, once the forms of SKIP are taken out, to be one of the gathered values as the text rounds it (a number followed
by a per cent sign: a hundred times one of them), or one of the CONSTANTS. It lists the others, and a text or section
that is not there, and fails if there are any.
"""
import argparse
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
OUT = os.path.join(RES, "stage19_paper_numbers.json")
LONG = 40                       # a longer list holds a value per draw, per energy or per repetition: left out

# (name, file under the repository, top-level keys left out)
SOURCES = [
    ("Part A", "results/stage19_partA.json", ()),
    ("Part B", "results/stage19_partB.json", ()),
    ("Part C", "results/stage19_partC.json", ()),
    ("scorecard", "results/stage19_scorecard.json", ()),
    ("the upper bound's direct runs", "results/stage19_ucheck.json", ()),
    ("the three-dimensional checks", "results/stage19_check3d.json", ()),
    ("the independent read", "results/stage19_recheck.json", ()),
    ("the independent read, its first pass (D250)", "results/stage19_recheck_first_pass.json", ()),
    ("the laptop's check", "results/stage19_laptop_check.json", ()),
    ("the trigger fits", "results/stage19_triggers.json", ()),
    ("A0 checks", "results/stage19_a0_checks.json", ()),
    ("A0 estimate", "results/stage19_a0_estimate.json", ()),
    ("the figure's runs", "results/stage19_figure_runs.json", ("runs",)),
    ("the records", "results/stage19_records.json", ()),
    ("the tables", "results/stage19_tables.json", ()),
    ("the registry's totals", "results/stage19_registry_totals.json", ()),
    ("Fig. 4 digitised", "inputs/read2024/fig4_digest.json", ()),
    ("Stage 18, Part B", "results/stage18_partB.json", ("draws", "replicates")),
]
TESTS_CSV = "inputs/read2024/read2024_tests.csv"
# The brief's two texts. The method note is not one: its numbers are the method's, fixed before any outcome.
TEXTS = ["README.md", "note/neighbour_onset_note.md"]
SECTIONED = {"README.md": "## Stage 19", "note/neighbour_onset_note.md": "## Stage 19"}

# Forms that carry no result of this stage, taken out of a text before its numbers are read.
SKIP = [
    r"Advances\s+30\s+\(2024\)\s+100162",                               # the paper's citation
    r"`[^`]*`",                                   # code spans: file names, flags, identifiers
    r"\[[^\]]*\]\([^)]*\)",                       # links
    r"Section[s]?\s*[0-9.]+(?:\s*(?:and|to|,)\s*[0-9.]+)*", r"\bsection\s*[0-9]+\b",
    r"Table\s*[0-9]+", r"Figure[s]?\s*[0-9]+(?:\s*and\s*[0-9]+)?", r"\beq(?:uation)?s?\.?\s*\(?[0-9]+\)?",
    r"Stage[s]?\s*[0-9]+(?:\s*(?:and|to|,)\s*[0-9]+)*", r"\b[Ss]tep\s*[0-9]+", r"(?m)^\s*[0-9]+\.(?=\s)",
    r"Part\s*[A-Z][0-9](?:\.[0-9]+)?", r"Brief\s*[0-9]+", r"\bD[0-9]{1,3}\b(?:\s*\([0-9]+\))*",
    r"item[s]?\s*\([0-9]+\)(?:\s*(?:to|and|,)\s*\([0-9]+\))*", r"\([0-9]+\)", r"\([a-z]\)",
    r"version\s*[0-9]+(?:\.[0-9]+)*", r"\bv[0-9]+(?:\.[0-9]+)*",
    r"\b[0-9]{1,2}:[0-9]{2}(?::[0-9]{2})?\s*(?:UTC|IST)?",              # times of day
    r"\b[0-9]{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"(?:\s+[0-9]{4})?\b",                                               # dates written out
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9:]+Z)?",
    r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,64}\b",          # commits and hashes
    r"\([12][0-9]{3}[a-z]?\)", r"\b(?:19|20)[0-9]{2}\b(?=[,;)])",       # citation years
    r"10\.[0-9]{4,}/[^\s,;)]+",                                          # doi
    r"\bitem[s]?\s+[0-9]+(?:\s*(?:to|and|,)\s*[0-9]+)*\b",               # the brief's items
    r"(?m)^#{1,6}\s*[0-9]+\.",                                          # numbered headings
    r"(?<![0-9.])[A-Za-z][A-Za-z.\-/_]*[0-9]+[A-Za-z0-9_]*",            # identifiers that carry digits
]
# Numbers of the method or of the inputs that a text may print, each with where it is recorded.
CONSTANTS = {
    21.39: "the archive's pulse, s (D237 (2))",
    5.0: "the short pulse, s, the longest of Table 4's times (D237 (2))",
    3.0: "the gap, mm (Read et al. 2024; D234)",
    132.0: "the paper's criterion of propagation, C (D237 (5))",
    255.68: "C8's level, C (D237)",
    900.0: "the time within which the neighbour's event counts, s (D237)",
    1200.0: "the passive run's length, s (D237 (1))",
    100.0: "Stage 18's joint draws (D237 (4))",
    24.0: "the bracket's corners (D236)",
    95.0: "the level of every interval, per cent",
    20.0: "the most worker processes on the laptop (D243)",
    4.0: "the most worker processes on the cloud machine (Brief 40)",
    33222.9: "the most energy calorimetry has measured for this cell, J, the trigger's cap (D236 (3))",
    76741.25: "the median ejected energy of Stage 8's calorimetry, J (D237 (9); stage19_inputs.E_EJECTED_MEDIAN_J)",
    64159.77: "the least ejected energy of Stage 8's calorimetry, J (D122 (2); stage19_inputs.E_EJECTED_RANGE_J)",
}


def _load(res, name):
    p = os.path.join(res, name)
    return json.load(open(p)) if os.path.exists(p) else None


def prune(x):
    """x without its long lists: a list longer than LONG becomes None, at any depth."""
    if isinstance(x, dict):
        return {k: prune(v) for k, v in x.items()}
    if isinstance(x, list):
        return None if len(x) > LONG else [prune(v) for v in x]
    return x


def gather(res=RES):
    """Each named file's numbers under its name, without the keys left out and without long lists; the files not
    found are listed as missing."""
    n = {"what": "Stage 19's numbers, each under the results file it is read from (sources). Lists longer than %d "
                 "(a value per draw, per energy or per repetition) are left out." % LONG,
         "sources": {}, "missing": [], "values": {}}
    for name, f, leave in SOURCES:
        x = _load(os.path.dirname(res), f)
        if x is None:
            n["missing"].append(f)
            continue
        if isinstance(x, dict):
            x = {k: v for k, v in x.items() if k not in leave}
        n["sources"][name] = f
        n["values"][name] = prune(x)
    p = os.path.join(os.path.dirname(res), TESTS_CSV)
    if os.path.exists(p):
        rows = []
        for r in csv.DictReader(open(p)):
            row = {}
            for k, v in r.items():
                try:
                    row[k] = float(v)
                except (TypeError, ValueError):
                    pass
            rows.append(row)
        n["sources"]["Tables 2 to 4 transcribed"] = TESTS_CSV
        n["values"]["Tables 2 to 4 transcribed"] = rows
    else:
        n["missing"].append(TESTS_CSV)
    return n


def flat(x, out=None):
    """The numbers of x, booleans left out."""
    out = [] if out is None else out
    if isinstance(x, dict):
        for v in x.values():
            flat(v, out)
    elif isinstance(x, (list, tuple)):
        for v in x:
            flat(v, out)
    elif isinstance(x, bool) or x is None:
        pass
    elif isinstance(x, (int, float)):
        out.append(float(x))
    return out


def prints_as(x, tok, percent=False):
    """Whether the value x, printed to the precision of tok, is tok; with percent, whether 100 x is."""
    t = tok.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return False
    if percent:
        x = 100.0 * x
    if x != x or x in (float("inf"), float("-inf")):
        return False
    if "e" in t.lower():
        mant = t.lower().split("e")[0]
        nd = len(mant.split(".")[1]) if "." in mant else 0
        return float("%.*e" % (nd, x)) == v
    if "." in t:
        return round(x, len(t.split(".")[1])) == v
    return round(x) == v


NUMBER = re.compile(r"(?<![0-9.])-?\d[\d,]*(?:\.\d+)?(?:e-?\d+)?(?:\s*%)?")


def numbers_in(text):
    """The numbers of a text once the forms of SKIP are taken out, each as (token, whether a per cent sign follows)."""
    for pat in SKIP:
        text = re.sub(pat, " ", text)
    out = []
    for m in NUMBER.finditer(text):
        tok = m.group(0)
        pct = tok.endswith("%")
        tok = tok.rstrip("%").rstrip().rstrip(",")
        out.append((tok, pct))
    return out


def section(text, head):
    """The section that starts at the heading head, to the next heading of its level; '' if there is none."""
    i = text.find(head)
    if i < 0:
        return ""
    j = text.find("\n## ", i + len(head))
    return text[i:j if j > 0 else len(text)]


def check(n, root=ROOT):
    """Every number a text prints must be one of the gathered values as the text rounds it, or a constant. Returns
    the ones that are not, as (text, number), and a text or section that is not there, as (text, what is missing)."""
    vals = flat(n["values"])
    bad = []
    for rel in TEXTS:
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            bad.append((rel, "no such text"))
            continue
        text = open(p).read()
        if rel in SECTIONED:
            text = section(text, SECTIONED[rel])
            if not text:
                bad.append((rel, "no Stage 19 section"))
                continue
        for tok, pct in numbers_in(text):
            if any(prints_as(c, tok) for c in CONSTANTS):
                continue
            if not any(prints_as(x, tok, percent=pct) for x in vals):
                bad.append((rel, tok))
    return bad


def main(argv=None, res=RES, root=ROOT, out=OUT):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    n = gather(res)
    with open(out, "w") as f:
        json.dump(n, f, indent=1)
    print("wrote %s; files not found: %s" % (out, ", ".join(n["missing"]) or "none"))
    if not args.check:
        return 0
    bad = check(n, root)
    for rel, tok in bad:
        print("UNTRACED %s: %s" % (rel, tok))
    print("%d numbers in the texts are not traced to a results file" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
