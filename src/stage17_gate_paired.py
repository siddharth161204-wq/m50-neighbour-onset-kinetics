"""Stage 17, Part A0.2, after the gate's first attempt: a paired, deterministic check on the authors' own saved samples,
which separates what src/stage17_mf.py computes from the noise of the replications.

The authors' file behind the paper's Figures 7 and 8 (github.com/mjkim1001/MFsampling at commit 4bcb3c9,
figures/mexp-homoN6_homo_noise6.rds) holds, beside the 100 replications' estimates, the samples they were made from
(dataUsed: the 150 values of X, Y and the weights of every replication, for random, uniform and optimal; the estimate
with generalized Pareto tails, "modified", uses the optimal sample). For every replication and method the estimate is
computed here from the authors' own sample and compared, point by point on their grid, with their saved estimate of
that same replication:
  random, uniform, optimal: the kernel estimate (3.6), kde_pdf, against the saved curve;
  modified, four ways: the tail level from eq. (4.3) as published (the weighted share beyond the threshold, as the
  authors' current code computes it) or from the authors' Fbar_generator before their commit 866a476
  (stage17_authors_run.old_tail_levels), crossed with the generalized Pareto fit by weighted maximum likelihood
  (gpd_fit_weighted, what Stage 17 uses) or by the authors' optimiser (stage17_authors_run.fgpd_weight_authors, R's
  BFGS ported), each on the saved weights.

What was expected, written before this script was first run:
  E1 The three kernel estimates differ from the saved ones only by the authors' binned evaluation (ks::kde, which
     bins the sample on a grid and interpolates to the evaluation points): relative differences of order 1e-3 where
     the saved estimate is at least 1e-3 of its peak; and the saved "modified" curve equals the saved "optimal" curve
     between the two thresholds.
  E2 With both of the authors' differences mirrored, the tails agree to within 1e-6 relative at the median point, and
     the whole curves to within E1's size; with the published level, or with the maximum likelihood fit, the tails
     disagree by the size the first attempt showed.
This is a check of the cause, not an attempt at the gate: it has no pass mark, and its result decides only whether the
second attempt mirrors the authors' run for "modified" (src/stage17_gate.py --attempt 2).

Runs. The first run (commit fb93459, results/stage17_gate_paired_run1.json) evaluated the authors' objective with
numpy's sums and log: E1 held, and with both differences mirrored every left tail and about two thirds of the right
tails matched, while the rest of the right tails ended elsewhere on the likelihood's flat ridge. Repeating single fits
with R's own arithmetic (a long double accumulator in sum, the C library's log, R's var) repeated the authors' fits in
every replication tried, so the mirror now evaluates the objective that way (stage17_authors_run.r_sum, r_log,
r_var, each tested against R), and the second run writes results/stage17_gate_paired.json.

Run: python3 -I src/stage17_gate_paired.py --rds external/MFsampling/figures/mexp-homoN6_homo_noise6.rds
Writes results/stage17_gate_paired.json: statistics only, since the authors' repository carries no licence and
nothing of their file is copied.
"""
import argparse
import json
import os
import platform
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import stage17_mf as MF                  # noqa: E402
import stage17_authors_run as AR         # noqa: E402
from stage17_gate import AUTHORS_COMMIT, sha256   # noqa: E402

KDE_METHODS = ["random", "uniform", "optimal"]
PEAK_FLOOR = 1e-3        # E1: points where the saved estimate is at least this share of its peak
TAIL_FLOOR = 1e-12       # tails: points where either density is at least this (absolute)
COMBOS = [("published level, maximum likelihood fit", "published", "mle"),
          ("old level, maximum likelihood fit", "old", "mle"),
          ("published level, authors' BFGS fit", "published", "bfgs"),
          ("old level, authors' BFGS fit (both mirrored)", "old", "bfgs")]


def rel(a, b):
    m = np.maximum(np.abs(a), np.abs(b))
    out = np.zeros_like(m)
    nz = m > 0
    out[nz] = np.abs(a[nz] - b[nz]) / m[nz]
    return out


def q(v):
    v = np.asarray(v, dtype=float)
    if v.size == 0:
        return {"n": 0}
    return {"n": int(v.size), "median": float(np.median(v)), "p95": float(np.percentile(v, 95)),
            "max": float(v.max())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rds", required=True)
    args = ap.parse_args()
    t0 = time.time()
    import rdata
    obj = rdata.read_rds(args.rds)
    d = obj["dataUsed"]
    df = obj["df"]
    prop_df = df["proposal"].astype(str).to_numpy()
    tr = df[prop_df == "true"].sort_values("y")
    grid = tr["y"].to_numpy(dtype=float)
    saved = {}
    for m in KDE_METHODS + ["modified"]:
        s = df[prop_df == m].sort_values(["iteration", "y"])
        saved[m] = s["est_dens"].to_numpy(dtype=float).reshape(-1, grid.size)
    prop_d = d["proposal"].astype(str).to_numpy()
    case = MF.M3Homoscedastic()
    r, h = case.r, case.h
    P_L, P_R = r / case.N0, (r - 1) / case.N0      # as stage17_mf.m3_replication and the R code
    n_rep = saved["optimal"].shape[0]

    kde_rel = {m: [] for m in KDE_METHODS}
    mid_saved = []
    combo_rel = {c[0]: {"left": [], "middle": [], "right": [], "per_rep_max_tail": []} for c in COMBOS}
    fits = []
    for i in range(n_rep):
        it = i + 1
        for m in KDE_METHODS:
            g = d[(prop_d == m) & (d["itr"].to_numpy() == it)]
            Y = g["y_vec"].to_numpy(dtype=float); w = g["weights"].to_numpy(dtype=float)
            py = MF.kde_pdf(grid, Y, w, h)
            sv = saved[m][i]
            sel = sv >= PEAK_FLOOR * sv.max()
            kde_rel[m].append(rel(py[sel], sv[sel]))
        g = d[(prop_d == "optimal") & (d["itr"].to_numpy() == it)]
        Y = g["y_vec"].to_numpy(dtype=float); w = g["weights"].to_numpy(dtype=float)
        x = g["x_vec"].to_numpy(dtype=float)
        ys = np.sort(Y); n = Y.size
        yL, yR = ys[r - 1], ys[n - r]
        lo = grid <= yL; hi = grid > yR; mid = ~lo & ~hi
        so, sm = saved["optimal"][i], saved["modified"][i]
        selm = mid & (so >= PEAK_FLOOR * so.max())
        mid_saved.append(rel(sm[selm], so[selm]))
        old = AR.old_tail_levels(x, Y, case.f_X, r, P_L, P_R, yL, yR)
        for name, lev, fit in COMBOS:
            M = MF.Modified(Y, w, h, r, r, tail_rule="authors", renormalise=False,
                            fitter=AR.fgpd_weight_authors if fit == "bfgs" else None,
                            levels=old if lev == "old" else None)
            assert abs(M.yL - yL) == 0 and abs(M.yR - yR) == 0
            py = M.pdf(grid)
            rec = combo_rel[name]
            tails = []
            for side, sel in (("left", lo), ("right", hi)):
                s2 = sel & (np.maximum(py, sm) >= TAIL_FLOOR)
                rr = rel(py[s2], sm[s2])
                rec[side].append(rr)
                tails.append(rr.max() if rr.size else 0.0)
            s3 = mid & (sm >= PEAK_FLOOR * sm.max())
            rec["middle"].append(rel(py[s3], sm[s3]))
            rec["per_rep_max_tail"].append(max(tails))
            if lev == "old" and fit == "bfgs":
                fits.append([M.xiL, M.sL, M.xiR, M.sR, float(M.okL), float(M.okR)])
    out = {
        "what": "Stage 17 Part A0.2, after the gate's first attempt: estimates computed from the authors' own saved "
                "samples of the case m3 with homoscedastic noise, compared point by point with their saved estimates "
                "of the same replications.",
        "authors_file": {"repository": "github.com/mjkim1001/MFsampling", "commit": AUTHORS_COMMIT,
                         "path": "figures/mexp-homoN6_homo_noise6.rds", "sha256": sha256(args.rds),
                         "bytes": os.path.getsize(args.rds)},
        "replications": int(n_rep), "grid_points": int(grid.size),
        "floors": {"kernel_and_middle_share_of_peak": PEAK_FLOOR, "tails_absolute": TAIL_FLOOR},
        "E1_kernel_relative_difference": {m: q(np.concatenate(v)) for m, v in kde_rel.items()},
        "E1_saved_modified_middle_vs_saved_optimal": q(np.concatenate(mid_saved)),
        "E2_modified_relative_difference": {
            name: {"left_tail": q(np.concatenate(v["left"])), "right_tail": q(np.concatenate(v["right"])),
                   "middle": q(np.concatenate(v["middle"])),
                   "replications_with_both_tails_within_1e-6": int(np.sum(np.array(v["per_rep_max_tail"]) <= 1e-6)),
                   "replications_with_both_tails_within_1e-3": int(np.sum(np.array(v["per_rep_max_tail"]) <= 1e-3)),
                   "per_replication_max_tail_difference": q(v["per_rep_max_tail"])}
            for name, v in combo_rel.items()},
        "both_mirrored_fits": {"mean_xi_left": float(np.nanmean([f[0] for f in fits])),
                               "mean_xi_right": float(np.nanmean([f[2] for f in fits])),
                               "converged_left": int(sum(f[4] for f in fits)),
                               "converged_right": int(sum(f[5] for f in fits))},
        "machine": {"python": platform.python_version(), "numpy": np.__version__,
                    "scipy": __import__("scipy").__version__},
        "wall_s": round(time.time() - t0, 1),
    }
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", "stage17_gate_paired.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
