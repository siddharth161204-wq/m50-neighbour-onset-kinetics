"""Stage 20 (Brief 46), Part C: the balance over its registered inputs (DECISIONS D256 (2), (3)). Run only after the
predictions' push. Writes results/stage20_partC.json and results/stage20_partC_rows.csv (the first 200 rows, for the
independent read).
Usage: python3 src/stage20_partC.py
"""
import csv
import json
import os
import sys

import numpy as np
from scipy.stats import qmc

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_shares as SH                # noqa: E402
import stage20_balance as B                # noqa: E402

RES = os.path.join(HERE, "..", "results")
N_LOG2, SEED = 14, 20
TAUS = (1.131, 2.0, 4.0, 6.0, 9.0, 13.0, 21.3865, 40.0, 67.0, 110.0)
BETAS = (0.05, 0.1, 0.25, 0.5, 0.75, 1.0)
PCT = (0, 2.5, 5, 25, 50, 75, 95, 97.5, 100)
KEYS = ("share_six", "flux_mean_W_m2", "E_one_J", "E_six_J")
CASES = (("none", "none"), ("all", "none"), ("none", "low"), ("none", "high"), ("all", "high"))


def pct(y):
    return {str(p): float(np.percentile(y, p)) for p in PCT}


def held(X, **kw):
    Y = dict(X)
    for k, v in kw.items():
        Y[k] = np.full_like(np.asarray(X["beta"], float), v)
    return Y


def main():
    k = len(B.NAMES)
    U = qmc.Sobol(2 * k, scramble=True, seed=SEED).random_base2(N_LOG2)
    UA, UB = U[:, :k], U[:, k:]
    X = B.sample(UA)
    out = {"rows": len(UA), "seed": SEED, "central": {}, "sun_138.5C": {}, "mishra_cp": {}, "over": {}, "fixed": {}}
    for tau in TAUS:
        for beta in BETAS:
            key = "%g|%g" % (tau, beta)
            for name, kw in (("central", {}), ("sun_138.5C", {"T_in_C": 138.5}), ("mishra_cp", {"cp_gas": 3386.0})):
                y = B.balance(B.central(tau_s=tau, beta=beta, **kw))
                out[name][key] = {q: float(y[q]) for q in KEYS + ("T_void_C", "h_void", "h_gap", "H_breach_J")}
            out["over"][key] = {}
            for sol, burn in CASES:
                y = B.balance(held(X, tau_s=tau, beta=beta), sol, burn)
                out["over"][key]["%s_%s" % (sol, burn)] = {q: pct(y[q]) for q in KEYS}
    for sol, burn in CASES:                                   # every input over its range, the release and share too
        y = B.balance(X, sol, burn)
        out["fixed"]["all_inputs_%s_%s" % (sol, burn)] = {q: pct(y[q]) for q in KEYS}
    for tau in TAUS:                                          # the breach's share over its range, the duration held
        y = B.balance(held(X, tau_s=tau))
        out["fixed"]["tau_%g" % tau] = {q: pct(y[q]) for q in KEYS}
    out["variance"] = {}
    for name, hold in (("all_twelve", {}), ("beta_0.5_tau_4", {"beta": 0.5, "tau_s": 4.0})):
        names = [n for n in B.NAMES if n not in hold]
        f = lambda V: B.balance(held(B.sample(V), **hold) if hold else B.sample(V))["share_six"]
        r = SH.shares(f, UA, UB, [[B.NAMES.index(n)] for n in names], n_boot=200, seed=SEED)
        r["names"] = names
        out["variance"][name] = r
    H = json.load(open(os.path.join(RES, "stage20_histories.json")))
    T = float(np.median([h["peak"]["t_s"] for h in H.values() if h["cell"] != 1 and h["peak"]["confirmed"]]))
    out["by_time"] = {"median_confirmed_peak_s": T}           # D259 (1), L5: given by T, E min(1, T / tau)
    for t in (T, 110.0):
        part = np.minimum(1.0, t / X["tau_s"])
        out["by_time"]["%g" % t] = {"one_neighbour_J": pct(B.balance(X)["E_one_J"] * part),
                                    "ring_on_one_all_solids_and_burning_J": pct(B.balance(X, "all", "high")["E_six_J"] * part)}
    y = B.balance(X)
    with open(os.path.join(RES, "stage20_partC_rows.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(list(B.NAMES) + list(KEYS))
        for i in range(200):
            w.writerow([repr(float(X[n][i])) for n in B.NAMES] + [repr(float(y[q][i])) for q in KEYS])
    with open(os.path.join(RES, "stage20_partC.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for name, r in out["variance"].items():
        print(name, sorted(((round(t, 3), round(s, 3), n) for n, s, t in zip(r["names"], r["first_order"], r["total"])),
                           reverse=True)[:5])


if __name__ == "__main__":
    main()
