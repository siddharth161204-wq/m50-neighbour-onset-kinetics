#!/usr/bin/env python3
"""Stage 20 (Brief 46), Part A0 item 2: joins the three readers' records and the second reading into survey.json and
writes inputs.csv, the values the stage uses or cites with both readings' verdicts. The planned list is not changed.
Usage: python3 -I inputs/stage20/make_record.py DIR (DIR holds record_A.json, record_B.json, record_C.json,
second_reading.json and rows.csv)"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1]
S = json.load(open(os.path.join(HERE, "survey.json")))
planned = {p["n"]: p["query"] for p in S["searches_planned"]}
run, added, src, nf = {}, [], [], []
for k in "ABC":
    r = json.load(open(os.path.join(D, "record_%s.json" % k)))
    for s in r["searches_run"] + r.get("searches_added", []):
        n = s.get("n")
        if n in planned and s["query"] == planned[n]:
            run[n] = dict(s, reader=k)
        else:
            added.append(dict(s, reader=k))
    for s in r["sources"]:
        s = dict(s, reader=k)
        src.append(s)
    nf += [{"reader": k, "what": x} for x in r["not_found"]]
S["searches_run"] = [run[n] for n in sorted(run)]
S["searches_added"], S["sources"], S["not_found"] = added, src, nf
S = json.loads(re.sub(r"/home/[^\s\"\\,;)]*", "(a working file)", json.dumps(S)))
S["planned_not_run"] = sorted(set(planned) - set(run))
json.dump(S, open(os.path.join(HERE, "survey.json"), "w"), indent=1, ensure_ascii=False)
sec = json.load(open(os.path.join(D, "second_reading.json")))
rows = {r["key"]: r for r in (sec if isinstance(sec, list) else sec.get("rows", [])) if "key" in r}
with open(os.path.join(HERE, "inputs.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["key", "what", "value", "unit", "cell", "source", "place", "second_reading", "value_as_read_again", "words"])
    for r in csv.DictReader(open(os.path.join(D, "rows.csv"))):
        b = rows.get(r["key"], {})
        w.writerow([r["key"], r["what"], r["value"], r["unit"], r["cell"], r["source"], b.get("place") or r["where"],
                    b.get("verdict", "not made"), b.get("value_read", ""), b.get("words", "")])
print(len(S["searches_run"]), "run;", len(added), "added;", "not run:", S["planned_not_run"], ";", len(src), "sources;", len(rows), "second readings")
