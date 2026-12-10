"""Stage 17: the count of D203 (5), applied to Part A's records in PT-Exp4 (Brief 35; D207).

The predictions: "If Part A in PT-Exp4 passes 200 core-hours of searches after it has begun, its runs stop at the last
completed sample, A and B first, then AK, AR and AC." The author chose to count the laptop's hours divided by the
measured 1.40 with this machine's hours, in which the sizes were set (D203 (5)). The launcher does not stop at the
limit; the count is applied to the records here: every recorded run of Part A in PT-Exp4, in the order the runs
ended, at its wall time divided by 1.40 where the laptop made it. If the total passes 200 core-hours, the samples not
complete when it passed are left out, in the predictions' order. It reads wall times, machines, times of completion
and the search records' times, never an energy.

  python3 src/stage17_limit_count.py      results/stage17_parta_core_hours.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_run as RUN                  # noqa: E402

LIMIT_H = 200.0                                   # the predictions' limit, in core-hours of this machine
LAPTOP_RATIO = 1.40                               # a laptop core's time over this machine's under full load (D203 (4))
HOSTS = {"vm": 1.0, "LAPTOP-L491N5O5": LAPTOP_RATIO}    # each machine's hours per hour of this machine
ORDER = (("A", "B"), ("AK",), ("AR",), ("AC",))         # the order of completion (predictions)
OUT = os.path.join(os.path.dirname(HERE), "results", "stage17_parta_core_hours.json")


def count(runs, searches, n, test=RUN.PT, limit_h=LIMIT_H, hosts=HOSTS):
    """runs: run records (machine host, test, wall time in out, time of completion); searches: search records keyed
    (model, test, sample, i), each with its time of completion; n: draws per sample. Returns the hours by machine as
    measured and the total as counted, the time of the run that took the count above limit_h (None if none did),
    each sample's end (its last search, None if a search is missing), and the samples kept: every sample if the
    limit was not passed, else the longest run of ORDER whose samples were complete when it was."""
    rows, measured = [], {}
    for r in runs:
        if r["test"] != test:
            continue
        host = r["machine"]["host"]
        if host not in hosts:
            raise ValueError("a run on a machine with no ratio: %r" % host)
        h = float(r["out"]["wall_s"]) / 3600.0
        measured[host] = measured.get(host, 0.0) + h
        rows.append((r["finished_utc"], h / hosts[host]))
    rows.sort(key=lambda x: x[0])
    total, passed_at = 0.0, None
    for t, h in rows:
        total += h
        if passed_at is None and total > limit_h:
            passed_at = t
    times = {}
    for (model, t, s, i), rec in searches.items():
        if t == test:
            times.setdefault(s, []).append(rec["finished_utc"])
    ends = {s: (max(times[s]) if len(times.get(s, ())) == 2 * n else None) for _g in ORDER for s in _g}
    kept = []
    for group in ORDER:
        if any(ends[s] is None or (passed_at is not None and ends[s] > passed_at) for s in group):
            break
        kept += list(group)
    return {"test": test, "limit_h": limit_h, "ratios": dict(hosts), "runs": len(rows), "measured_h": measured,
            "counted_h": total, "passed_at": passed_at, "sample_ends_utc": ends, "kept": kept}


def main():
    runs = RUN.read_lines(os.path.join(RUN.RUNS, "parta", "runs_*.jsonl"))
    out = count(runs, RUN.thresholds("a"), RUN.N_PART_A[RUN.PT])
    out["note"] = ("D203 (5): the laptop's hours divided by 1.40, this machine's as they are; every recorded run of "
                   "Part A in PT-Exp4, in the order the runs ended")
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    print("Part A in %s: %d runs, %s measured hours, %.1f counted; limit %.0f %s; samples kept: %s"
          % (out["test"], out["runs"], {k: round(v, 1) for k, v in out["measured_h"].items()}, out["counted_h"],
             out["limit_h"], "passed at " + out["passed_at"] if out["passed_at"] else "not passed",
             ", ".join(out["kept"])))


if __name__ == "__main__":
    main()
