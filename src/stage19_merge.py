#!/usr/bin/env python3
"""Stage 19 (Brief 40; D243): the laptop's records merged with this machine's, and the count of every record.

  python3 src/stage19_merge.py unpack ZIP     takes the laptop's zip (results_stage19_laptop.zip): every member must
                                              lie under results/ and be a record of the laptop (stage19_runs/*/wL*),
                                              a log of its workers, its lock or its check; a member already here is
                                              written only if it is the same file or longer with the same beginning
                                              (records are only ever appended, also by a second start of the
                                              launcher, whose workers append to the same files), and is otherwise
                                              reported and left; a record file with a line that does not parse, or
                                              without its final newline (a start cut off mid-write), is refused;
  python3 src/stage19_merge.py count          writes results/stage19_records.json: for each part, the jobs, the
                                              records by machine and status, the identities recorded twice (the last
                                              in the files' sorted order is used, as the analysis does) and whether
                                              the two outcomes agree once wall-clock times are left out, the jobs
                                              the list names twice (D246 (1)), the jobs without a record, and
                                              the core-hours.
"""
import glob
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage19_run as RUN                  # noqa: E402

REPO = os.path.dirname(HERE)
RES = os.path.join(REPO, "results")
ALLOWED = [re.compile(p) for p in (r"^results/stage19_runs/(A|B1|F|Tfit|Tcap)/wL[0-9]+\.jsonl$",
                                    r"^results/stage19_logs/laptop_[0-9TZ]+_w[0-9]+\.log$",
                                    r"^results/stage19_laptop_workers\.json$",
                                    r"^results/stage19_laptop_check\.json$")]


def unpack(path):
    done, same, refused = [], [], []
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir():
                continue
            if not any(p.match(name) for p in ALLOWED) or ".." in name.split("/"):
                refused.append((name, "not a file of the laptop's"))
                continue
            data = z.read(info)
            dest = os.path.join(REPO, *name.split("/"))
            if os.path.exists(dest):
                old = open(dest, "rb").read()
                if old == data:
                    same.append(name)
                    continue
                if not (len(data) > len(old) and data.startswith(old)) and name.endswith(".jsonl"):
                    refused.append((name, "differs from the file here and does not extend it"))
                    continue
            if name.endswith(".jsonl"):                     # a start cut off mid-write leaves a partial line
                bad = 0
                for line in data.decode("utf-8", "replace").splitlines():
                    try:
                        json.loads(line)
                    except ValueError:
                        bad += 1
                if bad or (data and not data.endswith(b"\n")):
                    refused.append((name, "%d unreadable lines%s" % (bad, ", no final newline"
                                                                     if data and not data.endswith(b"\n") else "")))
                    continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as fh:
                fh.write(data)
            done.append(name)
    print("written %d, already here %d, refused %d" % (len(done), len(same), len(refused)))
    for name, why in refused:
        print("refused:", name, "-", why)
    return {"written": done, "same": same, "refused": refused}


def _strip(x):
    """A record's outcome without its wall-clock times, which differ between two runs of one job."""
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if "wall" not in k}
    if isinstance(x, list):
        return [_strip(v) for v in x]
    return x


def count():
    out = {"what": "Every record of Stage 19's runs and searches, by part, machine and status (src/stage19_merge.py)",
           "parts": {}}
    for part in RUN.PARTS:
        jobs = {j["id"]: j for j in RUN.jobs(part)}
        seen, twice, by = {}, [], {}
        unreadable = 0
        for p in sorted(glob.glob(os.path.join(RUN.RUNS, part, "w*.jsonl"))):
            for line in open(p):
                try:
                    r = json.loads(line)
                except ValueError:
                    unreadable += 1
                    continue
                if r["id"] in seen:
                    twice.append({"id": r["id"], "same_outcome": _strip(r.get("out")) == _strip(seen[r["id"]].get("out")),
                                  "same_status": r["status"] == seen[r["id"]]["status"]})
                r["_where"] = "laptop" if os.path.basename(p).startswith("wL") else "cloud"
                seen[r["id"]] = r                          # the last in the files' sorted order, as the analysis
        for r in seen.values():
            key = "%s|%s|%s" % (r["_where"], "nominal" if r["draw"]["i"] == "nominal" else "joint", r["status"])
            by[key] = by.get(key, 0) + 1
        missing = [i for i in jobs if i not in seen]
        out["parts"][part] = {
            "jobs": len(jobs), "recorded": len(seen), "by_machine_draw_status": dict(sorted(by.items())),
            "failed": sum(1 for r in seen.values() if r["status"] != "ok"),
            "recorded_twice": len(twice), "recorded_twice_ids": twice[:40],
            "recorded_twice_all_agree": all(t["same_outcome"] and t["same_status"] for t in twice),
            "jobs_listed_twice": len(RUN.jobs(part)) - len(jobs),
            "unreadable_lines": unreadable, "without_record": len(missing),
            "without_record_ids": missing[:40], "not_jobs": sum(1 for i in seen if i not in jobs),
            "core_hours": sum(r.get("wall_s", 0.0) for r in seen.values()) / 3600.0}
    with open(os.path.join(RES, "stage19_records.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for part, v in out["parts"].items():
        print(part, "jobs", v["jobs"], "listed twice", v["jobs_listed_twice"], "recorded", v["recorded"], "failed",
              v["failed"], "twice", v["recorded_twice"], "agree" if v["recorded_twice_all_agree"] else "DISAGREE",
              "without", v["without_record"], "core-hours %.1f" % v["core_hours"])
    return out


if __name__ == "__main__":
    if sys.argv[1] == "unpack":
        unpack(sys.argv[2])
    elif sys.argv[1] == "count":
        count()
