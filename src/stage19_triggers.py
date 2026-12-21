"""Stage 19 (Brief 40): the triggers' body energies, fitted by D236 (3) at every test and configuration (D242).

For each of the six tests and each of the 24 configurations of D235 (7), the body energy on [0, 110,833.0 J] at
which the trigger's lumped history in the module peaks at the test's Table 2 maximum within 0.01 K, by bisection;
and whether it exceeds Stage 12's cap of 33,222.9 J. The histories run to 1,200 s, the passive runs' window (D237
(1)); the window does not move the peak. Writes results/stage19_triggers.json.

Usage: python3 src/stage19_triggers.py [workers]   (at most 4)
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
import stage19_inputs as IN                # noqa: E402
import stage19_section as S19              # noqa: E402

K0 = 273.15
PATH = os.path.join(IN.RES, "stage19_triggers.json")


def cfg_key(test, cfg):
    return "%d|%d|%g|%g|%s" % (test, cfg["amb"], cfg["h"], cfg["eps"], cfg["fr4"])


def trigger_kw(test, cfg):
    """The keyword arguments of `stage19_section.trigger_history` at a test and configuration (but the energy)."""
    amb = IN.ambient(test)["levels_C"][cfg["amb"]]
    return {"tau": IN.TAU_TRIGGER, "t_amb": amb + K0, "eps": cfg["eps"], "h_conv": cfg["h"],
            "g_fr4": IN.FR4_CASES[cfg["fr4"]], "t_end": IN.T_END_PASSIVE}


def _fit(args):
    test, cfg = args
    t0 = time.time()
    kw = trigger_kw(test, cfg)
    target = IN.tests()[test]["trigger_max_C"]
    r = S19.fit_body_energy(target, kw.pop("tau"), kw.pop("t_amb"), e_hi=IN.E_FIT_HI_J, **kw)
    _, _, Tmax_cap, tmax_cap = S19.trigger_history(IN.E_CAP_J, IN.TAU_TRIGGER, trigger_kw(test, cfg)["t_amb"],
                                                   **{k: v for k, v in trigger_kw(test, cfg).items()
                                                      if k not in ("tau", "t_amb")})
    r.update({"test": test, "cfg": cfg, "key": cfg_key(test, cfg), "target_C": target,
              "above_cap": bool(r["E_b_J"] > IN.E_CAP_J), "cap_J": IN.E_CAP_J, "capped_peak_C": Tmax_cap,
              "capped_t_peak_s": tmax_cap, "wall_s": time.time() - t0})
    return r


def load():
    return {r["key"]: r for r in json.load(open(PATH))["fits"]}


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    jobs = [(t, c) for t in range(1, 7) for c in IN.configs()]
    t0 = time.time()
    with ProcessPoolExecutor(workers) as ex:
        fits = list(ex.map(_fit, jobs))
    out = {"fits": fits, "n": len(fits), "workers": workers, "wall_s": time.time() - t0,
           "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with open(PATH, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for f in fits:
        if f["cfg"] == IN.CENTRAL:
            print(f["test"], f["status"], round(f["E_b_J"], 1), round(f["peak_C"], 2), "above cap", f["above_cap"],
                  "capped peak", round(f["capped_peak_C"], 1))


if __name__ == "__main__":
    main()
