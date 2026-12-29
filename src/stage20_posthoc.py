"""Stage 20 (Brief 46), post hoc (D261): not registered, made after the histories were read, scored by nothing.

How fast can a cell that has failed as a whole cool, against how fast the neighbours' readings fall? Take a cell whose
mean is at C8's level, 255.68 C, at the peak, with no heat of its own left, bare on every surface to a room at the
test's ambient (convection 10 W/(m2 K), radiation at emissivity 0.95: more loss than the module allows). Its can stands
below its mean by q R / (4 k_r), q the loss per area (a cylinder that cools evenly). A reading below that can is not the
can of a cell that had failed as a whole by its peak, unless something else cooled it; the mean loss per area that
would be needed instead is given.
Writes results/stage20_posthoc.json. Usage: python3 src/stage20_posthoc.py
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_histories as H              # noqa: E402

RES = os.path.join(HERE, "..", "results")
C_CELL, T8, H_CONV, EPS, SIG, R_CELL, K_R = 61.75, 255.68, 10.0, 0.95, 5.670374419e-8, 0.01055, 1.3
A_CELL = 2 * math.pi * 0.01055 * 0.0701 + 2 * math.pi * 0.01055 ** 2
TIMES = (30, 60, 120)


def cooled(s, Ta):
    """The can's temperature s seconds later (C)."""
    T, dt = T8 + 273.15, 0.1
    Ta = Ta + 273.15
    for _ in range(int(round(s / dt))):
        T -= dt * A_CELL * (H_CONV * (T - Ta) + EPS * SIG * (T ** 4 - Ta ** 4)) / C_CELL
    q = H_CONV * (T - Ta) + EPS * SIG * (T ** 4 - Ta ** 4)
    return T - q * R_CELL / (4 * K_R) - 273.15


def main():
    rec, R = json.load(open(os.path.join(RES, "stage20_histories.json"))), H.load()
    dig = json.load(open(os.path.join(HERE, "..", "inputs", "read2024", "fig4_digest.json")))["ambient"]
    out = {"cell_that_failed_whole_cools_to_C": {}, "neighbours": {}, "below": {}}
    for t in (4, 5, 6):
        out["cell_that_failed_whole_cools_to_C"][str(t)] = {str(s): cooled(s, dig[str(t)]["median_C"]) for s in TIMES}
    for k, h in rec.items():
        if h["cell"] == 1:
            continue
        t, v, _ = H.classify(*R[(h["test"], h["cell"])])
        d = dict(zip(t.tolist(), v.tolist()))
        row = {}
        for s in TIMES:                                       # the visible second nearest to s after the peak, within 3 s
            near = sorted((abs(u - h["peak"]["t_s"] - s), u) for u in d if np.isfinite(d[u]) and abs(u - h["peak"]["t_s"] - s) <= 3)
            if near:
                u = near[0][1]
                lim = cooled(u - h["peak"]["t_s"], dig[str(h["test"])]["median_C"])
                row[str(s)] = {"t_s": u, "reading_C": d[u], "limit_C": lim, "below": bool(d[u] < lim),
                               "loss_needed_kW_m2": 1e-3 * C_CELL * max(T8 - d[u], 0.0) / (A_CELL * (u - h["peak"]["t_s"]))}
        out["neighbours"][k] = dict(row, confirmed=h["peak"]["confirmed"])
    for s in TIMES:
        x = [v[str(s)]["below"] for v in out["neighbours"].values() if str(s) in v]
        c = [v[str(s)]["below"] for v in out["neighbours"].values() if str(s) in v and v["confirmed"]]
        q = [v[str(s)]["loss_needed_kW_m2"] for v in out["neighbours"].values() if str(s) in v and v[str(s)]["below"]]
        out["below"][str(s)] = {"all": [sum(x), len(x)], "confirmed": [sum(c), len(c)], "loss_needed_kW_m2": [min(q), max(q)]}
    with open(os.path.join(RES, "stage20_posthoc.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(out["cell_that_failed_whole_cools_to_C"], out["below"])
    print({k: {s: (round(v[s]["reading_C"]), round(v[s]["limit_C"])) for s in v if s != "confirmed"} for k, v in out["neighbours"].items()})


if __name__ == "__main__":
    main()
