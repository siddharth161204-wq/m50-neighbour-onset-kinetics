"""Stage 17, Part A0.2, after the gate's first attempt: do the authors' generalized Pareto fits stop short of the maximum
of the weighted likelihood they maximise? A check of a post hoc reading (results/stage17_gate_attempts.json), not part
of the gate.

On each of the authors' 100 saved optimal samples (github.com/mjkim1001/MFsampling at commit 4bcb3c9,
figures/mexp-homoN6_homo_noise6.rds, dataUsed), for each tail (the values above y_R, and the negated values above
-y_L, y_L and y_R the 25th smallest and largest Y), the authors' objective (stage17_authors_run.authors_nll, their
nlgpd.weight, on their saved weights) is evaluated at two points: where their optimiser stops (fgpd_weight_authors,
R's BFGS with R's arithmetic, which repeats their saved fits; results/stage17_gate_paired.json) and at the maximum of
the weighted likelihood that src/stage17_mf.gpd_fit_weighted finds (the term log(phiu) sum(w) does not depend on the
parameters, so both maximise the same function). The objective is a negative log-likelihood: lower is better.

Reported: in how many fits the maximum likelihood point is lower, by how much (absolute, and as a multiple of the
optimiser's own stopping step, reltol (|f| + reltol) with reltol = sqrt(machine epsilon)), how far apart the two
points' xi lie, how many of the maximum likelihood fits sit against the boundary of the region, and how many fits the
search this code made before the repair of D197 takes outside that region (unrestricted_fit, here only to count
them).

Run: python3 -I src/stage17_ridge_check.py --rds external/MFsampling/figures/mexp-homoN6_homo_noise6.rds [--tag T]
Writes results/stage17_ridge_check[_T].json (statistics only), and never overwrites a run's record. Its runs:
no tag, before the repair of src/stage17_mf.gpd_fit_weighted that it prompted, the record the repair rests on;
--tag after_repair, the same check once the maximum is taken over the region in which the weighted likelihood has one;
--tag after_repair_full, that run again with the count of fits against the boundary added, identical in every number
the two share; and --tag regions, that again with the unrestricted search counted as well, which is the record the
texts quote.
"""
import argparse
import json
import math
import os
import sys

import numpy as np
from scipy import optimize

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import stage17_mf as MF                  # noqa: E402
import stage17_authors_run as AR         # noqa: E402
from stage17_gate import AUTHORS_COMMIT, sha256   # noqa: E402


def unrestricted_fit(z, w):
    """The search this code made before the repair of D197: the same weighted objective with the restriction on the
    shape lifted, minimised by Nelder-Mead from the three starting values it then used (the authors' fgpd.weight start,
    the same scale with the shape at -0.1, and the mean exceedance with the shape at 0). Here only to count how often
    it leaves the region in which the likelihood has a maximum; nothing in Stage 17 calls it."""
    def nll(p):
        sigma, xi = float(p[0]), float(p[1])
        if sigma <= 0:
            return np.inf
        t = 1.0 + xi * z / sigma
        if np.any(t <= 0):
            return np.inf
        if abs(xi) < 1e-6:
            return float(np.log(sigma) * w.sum() + (w * z).sum() / sigma)
        return float(np.log(sigma) * w.sum() + (1.0 / xi + 1.0) * (w * np.log(t)).sum())
    s0 = math.sqrt(6.0 * np.var(z, ddof=1)) / math.pi
    best = None
    for start in (np.array([max(s0, 1e-12), 0.1]), np.array([max(s0, 1e-12), -0.1]),
                  np.array([max(z.mean(), 1e-12), 0.0])):
        if not np.isfinite(nll(start)):
            continue
        res = optimize.minimize(nll, start, method="Nelder-Mead",
                                options={"xatol": 1e-10, "fatol": 1e-12, "maxiter": 20000})
        if best is None or res.fun < best.fun:
            best = res
    if best is None:
        return float("nan"), float("nan")
    return float(best.x[1]), float(best.x[0])


def q(v):
    v = np.asarray(v, dtype=float)
    return {"n": int(v.size), "min": float(v.min()), "median": float(np.median(v)), "max": float(v.max())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rds", required=True)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    out_path = os.path.join(ROOT, "results", "stage17_ridge_check%s.json" % (("_" + args.tag) if args.tag else ""))
    if os.path.exists(out_path):
        sys.exit("%s exists; a record of a run is never overwritten (use --tag)" % out_path)
    import rdata
    obj = rdata.read_rds(args.rds)
    d = obj["dataUsed"]
    d = d[d["proposal"].astype(str) == "optimal"]
    r = MF.M3Homoscedastic.r
    rows = {"left": [], "right": []}
    for it in sorted(d["itr"].unique()):
        g = d[d["itr"] == it]
        Y = g["y_vec"].to_numpy(dtype=float); w = g["weights"].to_numpy(dtype=float)
        ys = np.sort(Y); n = Y.size
        for side, v, u in (("right", Y, ys[n - r]), ("left", -Y, -ys[r - 1])):
            sel = v > u
            xu, wu = v[sel], w[sel]
            phiu = xu.size / n
            xi_b, s_b, _, ok_b = AR.fgpd_weight_authors(v, w, u)
            det = MF.gpd_fit_weighted(v, w, u, detail=True)
            xi_m, s_m, ok_m = det["xi"], det["sigma"], det["converged"]
            f_b = AR.authors_nll([s_b, xi_b], xu, wu, u, phiu)
            f_m = AR.authors_nll([s_m, xi_m], xu, wu, u, phiu)
            step = AR.R_RELTOL * (abs(f_b) + AR.R_RELTOL)
            xi_u, s_u = unrestricted_fit(xu - u, wu)
            rows[side].append([f_b - f_m, (f_b - f_m) / step, xi_b - xi_m, s_b / s_m - 1, float(ok_b), float(ok_m),
                               float(det.get("at_boundary", False)), float(xi_u <= MF.XI_MIN), xi_u])
    out = {"what": "The authors' objective where their optimiser stops and at the maximum of the weighted likelihood, on "
                   "their 100 saved optimal samples, for each tail (lower is better).",
           "authors_file": {"repository": "github.com/mjkim1001/MFsampling", "commit": AUTHORS_COMMIT,
                            "path": "figures/mexp-homoN6_homo_noise6.rds", "sha256": sha256(args.rds)},
           "reltol": AR.R_RELTOL, "tag": args.tag,
           "maximum_likelihood_fit": "src/stage17_mf.gpd_fit_weighted"}
    for side, rr in rows.items():
        a = np.array(rr)
        out[side] = {"fits": int(a.shape[0]),
                     "maximum_likelihood_lower": int(np.sum(a[:, 0] > 0)),
                     "maximum_likelihood_lower_by_more_than_one_stopping_step": int(np.sum(a[:, 1] > 1)),
                     "objective_at_stop_minus_at_maximum": q(a[:, 0]),
                     "same_in_stopping_steps": q(a[:, 1]),
                     "xi_at_stop_minus_at_maximum": q(a[:, 2]),
                     "sigma_at_stop_over_at_maximum_minus_1": q(a[:, 3]),
                     "authors_converged_flag": int(a[:, 4].sum()), "maximum_likelihood_converged": int(a[:, 5].sum()),
                     "maximum_likelihood_against_the_boundary": int(a[:, 6].sum()),
                     "unrestricted_search_outside_the_region": int(a[:, 7].sum()),
                     "unrestricted_search_smallest_shape": float(np.nanmin(a[:, 8])),
                     "unrestricted_search_shapes_outside_the_region":
                         sorted(float(x) for x in a[a[:, 7] > 0, 8])}
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
