"""Stage 19 (Brief 40), D237 (6): the direct runs that check the upper bound U read from two runs. For each of tests
1 to 3 and each angle, at the nominal draw and the central configuration, U for the test's largest measured maximum
is computed from the passive and the 1,000 J runs (`stage19_analysis.upper_bound`), and the run with U delivered as
the 21.39 s pulse is made; its node's maximum is set beside the measured one. Writes results/stage19_ucheck.json.

Usage: python3 src/stage19_ucheck.py [workers]
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage15_model as M15                # noqa: E402  (unchanged)
import stage19_analysis as AN              # noqa: E402
import stage19_inputs as IN                # noqa: E402
import stage19_run as RUN                  # noqa: E402


def cases():
    ok, _ = AN.index(AN.records("A"))
    meas = AN.measured()
    out = []
    for test in (1, 2, 3):
        p = ok[("passive", test, "nominal", AN.CENTRAL, "fit", "")]
        r = ok[("ref", test, "nominal", AN.CENTRAL, "fit", "")]
        T = max(v["max_C"] for v in meas[test].values())
        for a in AN.ANGLES:
            U, st = AN.upper_bound(p["out"]["history"][a], r["out"]["history"][a], T)
            out.append({"test": test, "angle": a, "T_meas_C": T, "U_J": U, "status": st})
    return out


def _run(c):
    if not c["U_J"]:
        return dict(c, max_C=None, note="no energy to check")
    t0 = time.time()
    src = [M15.Triangular(round(c["U_J"], 6), IN.TAU_TRIGGER, 0.0)]
    sec, r, info = RUN.run_one(c["test"], IN.NOMINAL, IN.CENTRAL, "fit", src, IN.T_END_PASSIVE)
    ns = RUN.node_summary(sec, r)
    return dict(c, max_C=ns[c["angle"]]["max_C"], t_max_s=ns[c["angle"]]["t_max_s"], wall_s=time.time() - t0)


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    cs = cases()
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_run, cs))
    checks = [x for x in res if x["max_C"] is not None]
    out = {"checks": checks, "not_checked": [x for x in res if x["max_C"] is None],
           "largest_abs_diff_K": max((abs(x["max_C"] - x["T_meas_C"]) for x in checks), default=None),
           "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with open(os.path.join(IN.RES, "stage19_ucheck.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(out["largest_abs_diff_K"], len(checks))


if __name__ == "__main__":
    main()
