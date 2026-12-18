"""Stage 18: every number the stage's own texts quote, traced to a results file (Brief 37: every number in the README
and the note is traced by script to a results file).

The numbers of each results file named in SOURCES are gathered into results/stage18_paper_numbers.json under the
file's name, leaving out what holds a value for each draw or each energy (Part B's per-draw records, and any list
longer than LONG), so that a number of a text cannot be matched by chance by one of thousands. Values of the papers
and of the archive's inputs are not results; the few a text may print are the CONSTANTS, each with where it is
recorded.

Run: python3 src/stage18_numbers.py
With --check it also reads the texts (the README's and the note's Stage 18 sections) and requires every number in them, once the forms of SKIP are taken out, to be one of the gathered values as the text
rounds it (a number followed by a per cent sign: a hundred times one of them), or one of the CONSTANTS. It lists the
others, and a text or section that is not there, and fails if there are any.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
OUT = os.path.join(RES, "stage18_paper_numbers.json")
LONG = 40                       # a longer list holds a value per draw, per energy or per repetition: left out

# (name, file in results/, top-level keys left out)
SOURCES = [
    ("Part A", "stage18_partA.json", ()),
    ("Part B", "stage18_partB.json", ("draws",)),
    ("Part C", "stage18_partC.json", ()),
    ("Part D", "stage18_partD.json", ()),
    ("Part D's plans", "stage18_partD_plans.json", ()),
    ("scorecard", "stage18_scorecard.json", ()),
    ("the independent read", "stage18_recheck.json", ()),
    ("the merge", "stage18_merge.json", ()),
    ("the laptop's check", "stage18_laptop_check.json", ()),
    ("ignition temperatures", "stage18_tign.json", ()),
    ("the records", "stage18_records.json", ()),
    ("the design", "stage18_design.json", ()),
    ("A0, the nominal draw", "stage18_a0_nominal.json", ()),
    ("A0, the costs", "stage18_a0_costs.json", ()),
    ("the cheap models' costs", "stage18_cheap_costs.json", ()),
    ("the cheap models frozen", "stage18_cheap_frozen.json", ()),
    ("the cheap models' ladder", "stage18_cheap_ladder.json", ()),
    ("Part B at the nominal draw", "stage18_partb_nominal.json", ()),
    ("the gate's attempts", "stage18_gate_attempts.json", ()),
    ("the gate, attempt 1", "stage18_gate_attempt1.json", ()),
    ("the gate, attempt 2", "stage18_gate_attempt2.json", ()),
    ("the gate's reading, attempt 1", "stage18_gate_reading_attempt1.json", ()),
    ("the gate's reading, attempt 2", "stage18_gate_reading_attempt2.json", ()),
    ("the gate read again, attempt 1", "stage18_recheck_gate_attempt1.json", ()),
    ("the gate read again, attempt 2", "stage18_recheck_gate_attempt2.json", ()),
    ("the predictions' basis", "stage18_predictions_basis.json", ()),
    ("tests and planted defects", "stage18_mutations.json", ("mutations",)),
    ("Stage 17, Part A", "stage17_partA.json", ()),
    ("Stage 17, Part B item 1", "stage17_partB1.json", ()),
    ("Stage 17, Part C", "stage17_partC.json", ()),
]
# The brief's two texts. The method note is not one: its numbers are the method's, fixed before any outcome.
TEXTS = ["README.md", "note/neighbour_onset_note.md"]
SECTIONED = {"README.md": "## Stage 18", "note/neighbour_onset_note.md": "## Stage 18"}

# Forms that carry no result of this stage, taken out of a text before its numbers are read.
SKIP = [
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
# Numbers of the method or of the archive's inputs that a text may print, each with where it is recorded.
CONSTANTS = {
    21.39: "the pulse's duration in s, the archive's (predictions_stage18.md)",
    900.0: "the time within which the neighbour's event counts, s (predictions_stage18.md)",
    16.0: "the sixteen tests of Fransson et al. (predictions_stage18.md)",
    95.0: "the level of every interval the predictions register, per cent (predictions_stage18.md)",
    20.0: "the most worker processes on the laptop, the brief's rule (Brief 37; src/stage18_laptop.py MAX_WORKERS)",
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
    n = {"what": "Stage 18's numbers, each under the results file it is read from (sources). Lists longer than %d "
                 "(a value per draw, per energy or per repetition) and Part B's per-draw records are left out." % LONG,
         "sources": {}, "missing": [], "values": {}}
    for name, f, leave in SOURCES:
        x = _load(res, f)
        if x is None:
            n["missing"].append("results/" + f)
            continue
        if isinstance(x, dict):
            x = {k: v for k, v in x.items() if k not in leave}
        n["sources"][name] = "results/" + f
        n["values"][name] = prune(x)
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
                bad.append((rel, "no Stage 18 section"))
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
