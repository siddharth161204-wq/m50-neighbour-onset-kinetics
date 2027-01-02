#!/usr/bin/env python3
"""Stage 21 (Brief 49), Part A: joins the readers' records into survey.json, without changing the planned list, and
writes second_reading.csv. Readers: K, C, S ran the planned searches; F read open files; W is the writer of the
predictions, kinetics and brackets only; L and M read one set-up each; N read the ledger's values again. What a source's title or abstract let out of an outcome is withheld here by rule: the title
of the second set's article is replaced wherever it stands, and no accident is described beyond its place and kind.
Names of institutes are left out; an address held by one is replaced by a note.
Usage: python3 -I inputs/stage21/make_record.py DIR (the readers' record_*.json, second_reading.json, names.json)"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1]
S = json.load(open(os.path.join(HERE, "survey.json"), encoding="utf-8"))
R = {k: json.load(open(os.path.join(D, "record_%s.json" % k), encoding="utf-8")) for k in "KCSFW"}
ONE = {k: json.load(open(os.path.join(D, "record_%s.json" % k), encoding="utf-8")) for k in "LMN"}
SETUP = {"L": ("how_read", "caption_words", "module", "positions", "pipe", "holder", "thermocouples", "wire", "other", "cannot_be_seen"),
         "M": ("how_read", "cell", "arrangement", "trigger", "holding_cooling", "sensors", "ambient", "single_cell_facts",
               "data_availability", "not_given")}
HELD = "[title withheld until the predictions are pushed]"


def titles(x, out):
    """Every title that stands beside an address or a reference of the second set's article."""
    if isinstance(x, dict):
        s = json.dumps(x, ensure_ascii=False)
        if any(b in s for b in SET_B):
            for k in ("title",):
                if isinstance(x.get(k), str) and len(x[k]) > 25:
                    out.add(x[k])
        for v in x.values():
            titles(v, out)
    elif isinstance(x, list):
        for v in x:
            titles(v, out)
    return out


# the patterns that find the institutes' names and addresses name institutes themselves, so they stay out of the
# repository: names.json, in DIR, holds HOST, BARE and NAMES, the marks and the address of the second set's article
# (ADDRESS, SET_B), and the keys that held an institute's name (KEYS)
P = json.load(open(os.path.join(D, "names.json"), encoding="utf-8"))
HOST, BARE, NAMES, ADDRESS = (re.compile(P[k]) for k in ("HOST", "BARE", "NAMES", "ADDRESS"))
SET_B = P["SET_B"]


def clean(t, held):
    for h in sorted(held, key=len, reverse=True):
        t = t.replace(json.dumps(h, ensure_ascii=False)[1:-1], HELD)
    t = ADDRESS.sub("(address withheld, D273)", t)
    for old, new in P["KEYS"].items():
        t = re.sub(r"\b%s\b" % old, new, t)
    t = HOST.sub("(an institute's open repository)", t)
    t = BARE.sub("an institute's open repository", t)
    t = NAMES.sub("(an institute)", t)
    return re.sub(r"/home/[^\s\"\\,;)]*", "(a working file)", t)


def unquoted(x):
    """A set-up of the second set without the article's own words, some of which point at what its authors concluded."""
    if isinstance(x, dict):
        return {k: unquoted(v) for k, v in x.items() if "words" not in k}
    return [unquoted(v) for v in x] if isinstance(x, list) else x


def main():
    planned = {p["n"]: p["query"] for p in S["searches_planned"]}
    held = set()
    for r in R.values():
        titles(r, held)
    for s in R["S"]["sources"]:
        if any(b in json.dumps(s) for b in SET_B) and s["key"] == "Chen2026":
            m = re.sub(r"\s+", " ", s["reference"])
            held |= {p.strip(" '\"“”") for p in re.split(r"(?<=[a-z]\.)\s|,\s(?=Applied|Appl)|:\s", m) if len(p.split()) > 5}
            keep = {k: s[k] for k in ("key", "doi_or_url", "access", "licence", "kind", "cell") if k in s}
            keep["reference"] = "Chen H., Abaza, Page, Barai, Applied Energy 420 (2026) 128144; " + HELD
            keep["setup"] = "not read at this step; held for a separate reader"
            keep["accident"] = "title and abstract: see accidents.md"
            s.clear()
            s.update(keep)
    for r in R.values():
        for s in r["sources"]:
            if s.get("accident") and s["key"] != "Chen2026":
                s["accident"] = "see accidents.md"
            if r["reader"] == "F":
                s.pop("outcomes_withheld", None)
    run, added, src, nf, files = {}, [], [], [], []
    for k, r in R.items():
        for s in r["searches_run"]:
            assert planned[s["n"]] == s["query"], (k, s["n"])
            run[s["n"]] = dict(s, reader=k)
        added += [dict(s, reader=k) for s in r["searches_added"]]
        src += [dict(s, reader=k) for s in r["sources"]]
        nf += [{"reader": k, "what": x} for x in r["not_found"]]
        files += [{"reader": k, "what": f.get("what", ""), "access": f.get("access", ""), "licence": f.get("licence", ""),
                   "needed_for": f.get("needed_for", "")} for f in r["files_to_download"]
                  if not any(b in json.dumps(f) for b in SET_B)]
    out = dict(S, searches_run=[run[n] for n in sorted(run)], searches_added=added, sources=src, not_found=nf,
               files_asked_for=files, setups_read={k: {x: unquoted(ONE[k][x]) if k == "M" else ONE[k][x] for x in v}
                                                           for k, v in SETUP.items()}, planned_not_run=sorted(set(planned) - set(run)))
    t = clean(json.dumps(out, ensure_ascii=False, indent=1), held)
    out = json.loads(t)
    assert out["searches_planned"] == S["searches_planned"]
    with open(os.path.join(HERE, "survey.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    with open(os.path.join(HERE, "second_reading.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        cols = ["row", "quantity", "value_read", "unit", "words", "place", "status", "note"]
        w.writerow(cols)
        for r in json.load(open(os.path.join(D, "second_reading.json"), encoding="utf-8")):
            w.writerow([clean(str(r.get(c, "")), held) for c in cols])
        for part in ("part1", "part2"):
            for r in ONE["N"][part]:
                none = str(r.get("value")).startswith("not given")
                # the second set's own words are left out: some of them point at what its authors concluded
                row = {"row": "N", "quantity": r["q"], "value_read": r.get("value"), "unit": r.get("unit"),
                       "words": "" if part == "part1" else r.get("words"),
                       "place": "%s; %s" % (r.get("source", "the second set's article"), r.get("place")),
                       "status": "not given" if none else "read", "note": "reader N"}
                w.writerow([clean(str(row[c] if row[c] is not None else ""), held) for c in cols])
    # the withheld title's own words must not stand together anywhere: counted here, never printed
    low = t.lower()
    left = sum(1 for h in held for i in range(len(h.split()) - 3) if " ".join(h.split()[i:i + 4]).lower() in low)
    assert not any(x.search(t) for x in (BARE, HOST, NAMES, ADDRESS))
    # what is left of the withheld titles are the plain words of the subject, which other papers' titles share
    print(len(run), "run;", len(added), "added;", len(src), "sources; titles withheld:", len(held), "; shared phrases left:", left)


if __name__ == "__main__":
    main()
