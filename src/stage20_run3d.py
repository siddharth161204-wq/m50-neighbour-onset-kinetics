"""Stage 20 (Brief 46), Part D's three-dimensional searches (DECISIONS D259 (2), (3)). Written before the predictions;
run only after their push, and after the cross-section's nominal searches of test 4 without the ring's radiation.

Test 4, the nominal draw, the central configuration, the fitted trigger for C8 and C1 and the capped one for C4 (D260): the thresholds of C8 (within 900 s), C1 and C4
(within 60 s) for four footprints and three pulses. Each search starts at the middle of the cross-section's bracket for
the same angle (for the lower half of the height, C8 from the same energy and C1 and C4 from half of it, the same flux),
moves by steps of 10 % until it has a bracket, at most 40 steps, then halves it until it is at most 5 % wide.
Every run is written at once to results/stage20_runs/D3/runs3d_<worker>.jsonl, and a job taken up again reads it there.
Usage: python3 src/stage20_run3d.py WORKER OF | status
"""
import glob
import hashlib
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_run as RUN                  # noqa: E402  (first: it sets the thread counts)
import stage15_model as M15                # noqa: E402
import stage17_models as MD                # noqa: E402
import stage19_inputs as IN                # noqa: E402
import stage19_resolved as R3              # noqa: E402
import stage19_run as R19                  # noqa: E402
import stage20_resolved as R               # noqa: E402

OUT = os.path.join(RUN.RUNS, "D3")
STEP, WIDTH, MOST = 1.10, 0.05, 40


def jobs():
    return [{"id": "|".join((fp, p, ck)), "footprint": fp, "pulse": p, "clock": ck}
            for ck in ("C8", "C1", "C4") for p in ("p5", "p21", "p1") for fp in ("half", "sixth", "half_low", "sixth_low")]


def lines(name):
    out = []
    for p in sorted(glob.glob(os.path.join(OUT, name))):
        for x in open(p):
            try:
                out.append(json.loads(x))
            except ValueError:
                pass
    return out


def append(path, rec):
    with open(path, "a") as fh:
        fh.write("\n" + json.dumps(rec, default=float) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def start(job):
    fp = job["footprint"].replace("_low", "")
    r = RUN.recorded("D")["D|4|nominal|%s|%s|%s|%s|False" % (fp, job["pulse"], job["clock"], RUN.TRIG[job["clock"]])]["out"]
    if r["status"] != "bracket":
        return 1000.0, r["status"]
    half = 0.5 if job["footprint"].endswith("_low") and job["clock"] != "C8" else 1.0
    return 0.5 * (r["lo_J"] + r["hi_J"]) * half, r["status"]


def search(run_at, E):
    lo = hi = None
    runs = []
    for _ in range(MOST):
        ev, t, peak = run_at(E)
        runs.append([E, ev, t, peak])
        if ev:
            hi = E if hi is None else min(hi, E)
        else:
            lo = E if lo is None else max(lo, E)
        if lo is not None and hi is not None:
            if hi - lo <= WIDTH * 0.5 * (lo + hi):
                break
            E = 0.5 * (lo + hi)
        else:
            E = E / STEP if ev else E * STEP
    ok = lo is not None and hi is not None and hi - lo <= WIDTH * 0.5 * (lo + hi)
    return {"status": "bracket" if ok else "no bracket", "lo_J": lo, "hi_J": hi, "E_J": 0.5 * (lo + hi) if ok else None,
            "runs": runs}


def main(k, of):
    os.makedirs(OUT, exist_ok=True)
    done = {r["id"] for r in lines("w*.jsonl")}
    kept = {r["key"]: r["out"] for r in lines("runs3d_*.jsonl")}
    c = IN.CENTRAL
    model = R3.Cell3Gap(h_conv=c["h"], eps=c["eps"])
    f1s = {t: R19.history(4, c, t)[0] for t in ("fit", "cap")}
    kin, Ta = MD.kinetics("mean"), R19.t_amb(4, c)
    for i, job in enumerate(jobs()):
        if i % of != k or job["id"] in done:
            continue
        tau, ck = RUN.PULSES[job["pulse"]], job["clock"]

        def run_at(E):
            E = round(float(E), 6)
            key = hashlib.sha256(json.dumps([job["footprint"], job["pulse"], ck, E]).encode()).hexdigest()[:24]
            if key not in kept:
                t0 = time.time()
                q = R.run(model, f1s[RUN.TRIG[ck]], M15.Triangular(E, tau, 0.0), job["footprint"], kin, Ta,
                          t_end=IN.T_END if ck == "C8" else RUN.T_HOT, stop=ck, probes=False)
                hit = q["stop_mean"] if ck == "C8" else q["stop"]
                kept[key] = {"t_s": hit["t_s"] if hit else None, "peak_mean_C": q["peak"]["Tmean_C"],
                             "peak_max_C": q["peak"]["Tmax_C"], "energy_residual_rel": q["energy_residual_rel"],
                             "t_end_s": q["t_end_s"], "wall_s": time.time() - t0}
                append(os.path.join(OUT, "runs3d_%d.jsonl" % k), {"key": key, "job": job["id"], "E_J": E, "out": kept[key]})
            o = kept[key]
            return o["t_s"] is not None, o["t_s"], o["peak_mean_C" if ck == "C8" else "peak_max_C"]
        t0 = time.time()
        try:
            E0, why = start(job)
            out, status = dict(search(run_at, E0), E_start_J=E0, start=why), "ok"
        except Exception as e:             # noqa: BLE001  a search that breaks: recorded, never dropped
            out, status = {"error": "%r\n%s" % (e, traceback.format_exc())}, "failed"
        append(os.path.join(OUT, "w%d.jsonl" % k), dict(job, status=status, out=out, wall_s=time.time() - t0,
               finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
        print(job["id"], status, out.get("lo_J"), out.get("hi_J"), round(time.time() - t0), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "status":
        print("D3", len(lines("w*.jsonl")), "of", len(jobs()))
    else:
        main(int(sys.argv[1]), int(sys.argv[2]))
