"""Stage 19 (D249): MADE-UP laptop records, for a trial of the chain before the laptop's records come (merge, analysis,
scorecard, independent read, figure, numbers). Every joint draw's record is this machine's nominal record of the same
kind, test, configuration, trigger and pulse, with its temperatures' rise, fluxes and energies scaled by a factor set
by the draw's index. They are not results and are never written into this repository's results/: the trial runs in a
scratch copy of the branch (git worktree), and the zip is written outside it.
Usage: python3 src/stage19_trial_records.py REPO OUT.zip   (REPO: the scratch copy)"""
import json, math, os, sys, zipfile, hashlib
repo, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(repo, "src"))
import stage19_run as R
import glob

def key(r):
    c = r["cfg"]
    return (r["kind"], r["test"], c["amb"], float(c["h"]), float(c["eps"]), c["fr4"], r["trigger"], r.get("pulse", ""))

nom = {}
for p in glob.glob(os.path.join(R.RUNS, "*", "w[0-9].jsonl")):
    for line in open(p):
        r = json.loads(line)
        if r["draw"]["i"] == "nominal":
            nom[key(r)] = r

def factor(i):
    h = int(hashlib.sha256(str(i).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return math.exp(0.25 * (h - 0.5))

def scale(out, s, kind):
    o = json.loads(json.dumps(out))
    if kind in ("passive", "ref"):
        for a, h in o["history"].items():
            t0 = h[0]
            o["history"][a] = [t0 + (x - t0) * s for x in h]
            n = o["nodes"][a]
            n["max_C"] = t0 + (n["max_C"] - t0) * s
    elif kind == "flux":
        for node, d in o["flux"].items():
            for t, v in d.items():
                for k in ("q_W_m2", "q_lo_W_m2", "q_hi_W_m2"):
                    if v.get(k) is not None:
                        v[k] *= s
    elif kind == "threshold":
        for k in ("E_J", "lo_J", "hi_J"):
            if o.get(k) is not None:
                o[k] *= s
    return o

files = {}
n = 0
for part in R.PARTS:
    js = [j for j in R.jobs(part) if j["draw"]["i"] != "nominal"]
    for idx, j in enumerate(js):
        base = nom[key(dict(j, pulse=j.get("pulse", "")))]
        rec = dict(j, status="ok", out=scale(base["out"], factor(j["draw"]["i"]), j["kind"]), wall_s=1.0,
                   worker=idx % 20, of=20, host="TRIAL", finished_utc="2026-12-23T00:00:00Z")
        name = "results/stage19_runs/%s/wL%d.jsonl" % (part, idx % 20)
        files.setdefault(name, []).append(json.dumps(rec, default=float))
        n += 1
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name, lines in sorted(files.items()):
        z.writestr(name, "\n".join(lines) + "\n")
    z.writestr("results/stage19_laptop_check.json", json.dumps({"passed": True, "trial": True}))
    z.writestr("results/stage19_laptop_workers.json", json.dumps({"trial": True}))
    z.writestr("results/stage19_logs/laptop_20261223T000000Z_w00.log", "trial\n")
print(n, "made-up records in", len(files), "files")
