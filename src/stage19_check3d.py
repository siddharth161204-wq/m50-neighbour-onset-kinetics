"""Stage 19 (Brief 40), D237 (8): the three registered checks of the cross-section against the three-dimensional cell
at the gap, at the nominal draw, with the ring's radiation off in both (the three-dimensional cell has none).

  3D1  test 2, the central configuration, FR4 "none": passive to 1,200 s;
  3D2  test 2, the central configuration but FR4 "ends": passive to 1,200 s;
  3D3  test 4, the central configuration, the fitted trigger: passive to 1,200 s or C8.
Each is run by the three-dimensional cell (`stage19_resolved.Cell3Gap`, Stage 10's probe nodes) and by the
cross-section without the ring, driven by the same fitted trigger, and compared by the nodes' maxima and their times
and by C8. Writes results/stage19_check3d.json.

Usage: python3 src/stage19_check3d.py CASE     (CASE: 3D1, 3D2, 3D3, or "collect")
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)
import stage15_model as M15                # noqa: E402  (unchanged)
import stage17_models as MD                # noqa: E402  (unchanged)
import stage19_inputs as IN                # noqa: E402
import stage19_resolved as R3              # noqa: E402
import stage19_run as RUN                  # noqa: E402
import stage19_section as S19              # noqa: E402

K0 = 273.15
OUT = os.path.join(IN.RES, "stage19_check3d")
CASES = {"3D1": (2, dict(IN.CENTRAL)), "3D2": (2, dict(IN.CENTRAL, fr4="ends")), "3D3": (4, dict(IN.CENTRAL))}


def run_case(name):
    test, cfg = CASES[name]
    f1, E_b, T1max, t1max = RUN.history(test, cfg, "fit")
    Ta = RUN.t_amb(test, cfg)
    kin = MD.kinetics("mean")
    out = {"case": name, "test": test, "cfg": cfg, "E_b_J": E_b, "T1max_C": T1max}
    # the cross-section, ring off
    t0 = time.time()
    sec = S19.section_at(IN.NOMINAL, h_conv=cfg["h"], eps=cfg["eps"], g_fr4=IN.FR4_CASES[cfg["fr4"]], ring=False)
    r = sec.run(f1, [], IN.T_END_PASSIVE, dt_early=RUN.DT_EARLY, dt_late=RUN.DT_LATE, t_switch=RUN.T_SWITCH,
                kin=kin, stop_mean=IN.T_LEVEL, Ta=Ta)
    out["section"] = {"nodes": RUN.node_summary(sec, r), "t_c8_s": r["t_c8_s"], "peak_mean_C": r["peak_mean_C"],
                      "t_end_s": r["t_end_s"], "wall_s": time.time() - t0}
    # the three-dimensional cell
    t0 = time.time()
    m = R3.Cell3Gap(h_conv=cfg["h"], eps=cfg["eps"])
    g_sheet = IN.FR4_CASES[cfg["fr4"]] / 2.0
    q = M15.run_resolved15(m, f1, g_sheet, g_sheet, kin=kin, t_amb=Ta, t_end=IN.T_END_PASSIVE, stop_level=None,
                           probes=dict(m.probes), keep_series=False, max_facts=6, sources=[], max_sub=None,
                           sei0=None, stop_mean=IN.T_LEVEL, shift_K=0.0, accounts_dt=None)
    sm = q["stop_mean"]
    pk = q["probe_peak"]
    nodes3 = {k: {"max_C": float(pk[k]["T_C"]), "t_max_s": float(pk[k]["t_s"])} for k in m.probes}
    out["resolved"] = {"nodes": nodes3, "t_c8_s": (sm["t_s"] if sm else None),
                       "peak_mean_C": float(q["peak"]["Tmean_C"]), "t_end_s": float(q["t_end_s"]),
                       "energy_residual_rel": float(q["energy_residual_rel"]), "geom": {k: float(v) for k, v in
                                                                                       m.geom.items()},
                       "probes_where": {k: m.where(i) for k, i in m.probes.items()}, "wall_s": time.time() - t0}
    out["difference_section_less_resolved_K"] = {k: out["section"]["nodes"][k]["max_C"] - nodes3[k]["max_C"]
                                                 for k in nodes3}
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
        fh.write("\n")
    print(name, {k: round(v, 2) for k, v in out["difference_section_less_resolved_K"].items()},
          "C8", out["section"]["t_c8_s"], out["resolved"]["t_c8_s"])


def collect():
    res = {}
    for name in CASES:
        p = os.path.join(OUT, name + ".json")
        if os.path.exists(p):
            res[name] = json.load(open(p))
    with open(os.path.join(IN.RES, "stage19_check3d.json"), "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")


if __name__ == "__main__":
    if sys.argv[1] == "collect":
        collect()
    else:
        run_case(sys.argv[1])
