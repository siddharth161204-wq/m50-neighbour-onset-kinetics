"""Stage 19 (Brief 40), Part A0 item 10: the two checks made before the predictions (DECISIONS D238).

X1. With the gap set to zero and the contact restored (r_c = k_air / h_c, the archive's sector of 45 degrees for the
    room convection, no ring), the new code path (`stage19_section.GapSection` and its run) repeats the archived
    two-cell results of the cross-section run for run: every run of the nominal draw's Stage 18 search of
    M50_PT_Exp4 and M50_ST_Exp3 (`results/stage18_runs/a0/`), made again at the recorded energy, gives the recorded
    event and, within 1e-9 s and 1e-9 K, the recorded time of C8 and peak mean. Before any run, the section's arrays
    are compared with the archive's (`stage15_section.ReactiveSection`) and must be equal bit for bit.
X2. The radiation exchange of two cylinders at the 3 mm gap agrees with the numerical integration within 0.1 % of the
    analytic value, in total and in its local distribution (`stage19_geometry.check_view`).

Usage: python3 src/stage19_checks.py [workers]   (at most 4; writes results/stage19_a0_checks.json)
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)
import stage15_section as S15              # noqa: E402  (unchanged)
import stage17_models as MD                # noqa: E402  (unchanged)
import stage19_geometry as G               # noqa: E402
import stage19_section as S19              # noqa: E402

ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
TESTS = ("M50_PT_Exp4", "M50_ST_Exp3")
TOL_T_S, TOL_PEAK_K = 1e-9, 1e-9
TOL_VIEW = 1e-3


def recorded():
    out = []
    for w in range(1, 5):
        p = os.path.join(RES, "stage18_runs", "a0", "runs_w%d.jsonl" % w)
        for line in open(p):
            r = json.loads(line)
            if r["test"] in TESTS:
                out.append(r)
    return sorted(out, key=lambda r: (r["test"], r["E_run_J"]))


def check_section(sec):
    """The archive's arrays and the gap section's at zero gap with the contact restored, compared bit for bit."""
    h = float(sec.r_c and V.LP.K_AIR / sec.r_c)
    a = S15.ReactiveSection(h)
    out = {}
    for k in ("g_contact", "h_conv", "w_rad", "g_rad", "q_share", "C_all", "m_roll", "C_roll"):
        x, y = getattr(a, k), getattr(sec, k)
        out[k] = {"equal": bool(np.array_equal(x, y)), "max_abs_diff": float(np.max(np.abs(x - y)))}
    return out


def _one(rec):
    draw = rec["draw"]
    h_c = float(draw["h_c"])
    sec = S19.section_at(draw, gap=0.0, r_c=V.LP.K_AIR / h_c, conv_from_deg=45.0, ring=False)
    arrays = check_section(sec)
    out = MD.run_section(rec["test"], draw, float(rec["E_run_J"]), sec)
    o = rec["out"]
    same_event = bool(out["event"]) == bool(o["event"])
    dt = None if (out["t_s"] is None or o["t_s"] is None) else abs(out["t_s"] - o["t_s"])
    if (out["t_s"] is None) != (o["t_s"] is None):
        dt = float("inf")
    dp = abs(out["peak_C"] - o["peak_C"])
    ok = same_event and (dt is None or dt <= TOL_T_S) and dp <= TOL_PEAK_K and all(v["equal"] for v in arrays.values())
    return {"test": rec["test"], "E_J": rec["E_run_J"], "recorded": o, "new": out, "same_event": same_event,
            "abs_dt_s": dt, "abs_dpeak_K": dp, "arrays": arrays, "passed": bool(ok)}


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    t0 = time.time()
    x2 = G.check_view(n=4000, tol_rel=TOL_VIEW)
    recs = recorded()
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(_one, recs))
    x1_pass = all(r["passed"] for r in rows) and len(rows) == len(recs)
    res = {"X1": {"tests": list(TESTS), "n_runs": len(rows), "tol_t_s": TOL_T_S, "tol_peak_K": TOL_PEAK_K,
                  "passed": bool(x1_pass), "runs": rows,
                  "largest_abs_dt_s": max((r["abs_dt_s"] or 0.0) for r in rows),
                  "largest_abs_dpeak_K": max(r["abs_dpeak_K"] for r in rows)},
           "X2": x2, "workers": workers, "wall_s": time.time() - t0,
           "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with open(os.path.join(RES, "stage19_a0_checks.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=float)
        fh.write("\n")
    print("X1", x1_pass, len(rows), "runs; X2", x2["passed"], "; wall", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
