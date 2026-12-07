"""Stage 17, Part A0.2, the gate: reproduce one of the paper's own simulated cases with src/stage17_mf.py.

Case: m3 with homoscedastic noise (Section 6.2.2; Table 2, third row): X ~ N(5, 1), Y = exp(X/2) + 6 eps, N0 = 10^6,
N = 150, r = 25, h = 3; four estimates per replication, "random" (150 draws of X, weights 1), "uniform" and "optimal"
(eq. 3.18, p_X proportional to m') with the kernel estimate (3.6), and "modified" (eq. 4.1, generalized Pareto tails
beyond the 25th smallest and 25th largest Y, from the optimal sample), each on the authors' grid of 600 points from -10
to 180. The paper shows this case in Figures 7 and 8 (the estimates of 100 replications, and log10 of their variance
over the replications scaled by the true density squared); it prints no table of results for it. The authors' saved
results behind those figures (github.com/mjkim1001/MFsampling at commit 4bcb3c9, figures/mexp-homoN6_homo_noise6.rds)
hold the same 100 replications' estimates on the same grid, so the reproduction is held to them directly, by
statistics finer than a figure can show. The file is read, not copied: the repository carries no licence, so only
statistics computed from it are written here.

Acceptance, fixed in this file before the comparison was first run (and in note/stage17_method.md):
  T  The true density: this code's f_Y against the file's "true" curve, relative difference at most 1.22e-4 (R's
     integrate() default relative tolerance, .Machine$double.eps^0.25, which made the file's curve) at every grid
     point where f_Y >= 1e-10.
  At each grid point, a replication counts when the point lies within the range of that replication's 150 Y values,
  as the authors' figure counts it (their is_support); a point enters M and V when at least 50 replications count in
  both sets.
  M  Means: z = (mean_py - mean_R) / sqrt(var_py/n_py + var_R/n_R); for each of the four methods, median |z| <= 1.0
     and 95th percentile of |z| <= 3.0. (For two samples from one distribution, |z| has median 0.67 and 95th
     percentile 1.96 at a point; the margins allow for points that are not independent and estimates that are not
     normal.)
  V  The figure's quantity: D = log10(var_py) - log10(var_R), which is the difference of log10 of the scaled variance
     of Figure 8 (the scaling by the true density cancels); for each method, median |D| <= 0.15 and 90th percentile of
     |D| <= 0.35. (For 100 normal replications per set, D has a standard deviation of about 0.087, so median 0.06 and
     90th percentile 0.14; the margins allow for the heavier tails of density estimates.)
  The gate passes when T passes and M and V pass for all four methods.

Attempts (results/stage17_gate_attempts.json). The rules above, the seeds, the true density and the three kernel
estimates are the same in every attempt.
  1  (rules pushed at ad1a8b2, run on 7 December 2026) "modified" as Stage 17 computes it: the tail level of eq. (4.3)
     as the authors' published code counts it and the fit by weighted maximum likelihood. Failed for "modified" alone.
  2  Post hoc, a change of the reproduction's design made after attempt 1 and after the cause was found on the
     authors' own samples (src/stage17_gate_paired.py): "modified" as the authors' saved run computed it, with the tail
     level of their Fbar_generator before their commit 866a476 (stage17_authors_run.old_tail_levels, with the tail
     probabilities of stage17_mf.m3_replication) and their fit by R's optim, BFGS, evaluated with R's arithmetic
     (stage17_authors_run.fgpd_weight_authors), on the weights in the R code's units (eq. 3.8 times c_0 = 100/150).
     Neither is what Stage 17 uses. By the brief's rule of two strikes this is the last attempt.

Run: python3 -I src/stage17_gate.py --attempt N --rds external/MFsampling/figures/mexp-homoN6_homo_noise6.rds
Writes results/stage17_gate_attempt<N>.json and results/stage17_gate_curves_attempt<N>.csv, and never overwrites an
attempt's files: with --repeat an attempt is computed again into ..._repeat files and its curves compared, byte for
byte, with the attempt's own.
"""
import argparse
import hashlib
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

ACCEPT = {"T_rel": 1.22e-4, "T_floor": 1e-10, "min_rep": 50, "M_median": 1.0, "M_p95": 3.0,
          "V_median": 0.15, "V_p90": 0.35}
METHODS = ["random", "uniform", "optimal", "modified"]
N_REP = 100
AUTHORS_COMMIT = "4bcb3c9db3207fa6caa7ae43f97c1b19ab70ae45"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def authors(rds_path):
    import rdata
    obj = rdata.read_rds(rds_path)
    df = obj["df"]
    prop = df["proposal"].astype(str).to_numpy()
    tr = df[prop == "true"].sort_values("y")
    grid = tr["y"].to_numpy(dtype=float)
    f_true = tr["est_dens"].to_numpy(dtype=float)
    est, sup = {}, {}
    for m in METHODS:
        d = df[prop == m].sort_values(["iteration", "y"])
        its = np.sort(d["iteration"].unique())
        e = d["est_dens"].to_numpy(dtype=float).reshape(its.size, grid.size)
        s = d["is_support"].to_numpy(dtype=bool).reshape(its.size, grid.size)
        yy = d["y"].to_numpy(dtype=float).reshape(its.size, grid.size)
        assert np.allclose(yy, grid[None, :], rtol=0, atol=1e-9)
        est[m], sup[m] = e, s
    th = obj["trhold"]
    tprop = th["proposal"].astype(str).to_numpy()
    thr = {m: th[tprop == m][["yL", "yR", "ymin", "ymax"]].to_numpy(dtype=float) for m in METHODS}
    return grid, f_true, est, sup, thr


def modified_estimate(case, Y, w, x, attempt):
    """The estimate with generalized Pareto tails from the optimal sample (Y, w, x in the R code's order), as attempt 1
    or attempt 2 computes it (see the module's docstring)."""
    if attempt == 1:
        return MF.Modified(Y, w, case.h, case.r, case.r, tail_rule="authors", renormalise=False)
    c0 = (case.N - 2 * case.r) / case.N
    ys = np.sort(Y)
    yL, yR = ys[case.r - 1], ys[Y.size - case.r]
    P_L, P_R = case.r / case.N0, (case.r - 1) / case.N0          # as stage17_mf.m3_replication
    levels = AR.old_tail_levels(x, Y, case.f_X, case.r, P_L, P_R, yL, yR)
    return MF.Modified(Y, w * c0, case.h, case.r, case.r, tail_rule="authors", renormalise=False,
                       fitter=AR.fgpd_weight_authors, levels=levels)


def python_replications(case, grid, attempt):
    est = {m: np.full((N_REP, grid.size), np.nan) for m in METHODS}
    sup = {m: np.zeros((N_REP, grid.size), dtype=bool) for m in METHODS}
    thr = {m: np.full((N_REP, 4), np.nan) for m in METHODS}
    gpd = []
    for i in range(N_REP):
        out = MF.m3_replication(case, i + 1)
        for m in ("random", "uniform", "optimal"):
            Y, w, _ = out[m]
            est[m][i] = MF.kde_pdf(grid, Y, w, case.h)
            sup[m][i] = (grid >= Y.min()) & (grid <= Y.max())
            ys = np.sort(Y)
            thr[m][i] = [ys[case.r - 1], ys[Y.size - case.r], ys[0], ys[-1]]
        Y, w, x = out["optimal"]
        M = modified_estimate(case, Y, w, x, attempt)
        est["modified"][i] = M.pdf(grid)
        sup["modified"][i] = sup["optimal"][i]
        thr["modified"][i] = [M.yL, M.yR, Y.min(), Y.max()]
        gpd.append([M.xiL, M.sL, M.xiR, M.sR, float(M.okL), float(M.okR)])
    return est, sup, thr, np.array(gpd)


def compare(e_py, s_py, e_R, s_R):
    G = e_py.shape[1]
    rows = []
    for j in range(G):
        a = e_py[s_py[:, j], j]; b = e_R[s_R[:, j], j]
        b = b[np.isfinite(b)]
        if a.size < ACCEPT["min_rep"] or b.size < ACCEPT["min_rep"]:
            rows.append(None)
            continue
        ma, mb = a.mean(), b.mean()
        va, vb = a.var(ddof=1), b.var(ddof=1)
        se = np.sqrt(va / a.size + vb / b.size)
        z = (ma - mb) / se if se > 0 else 0.0
        D = np.log10(va) - np.log10(vb) if va > 0 and vb > 0 else np.nan
        rows.append((a.size, b.size, ma, mb, va, vb, z, D))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rds", required=True)
    ap.add_argument("--attempt", type=int, choices=(1, 2), required=True)
    ap.add_argument("--repeat", action="store_true")
    args = ap.parse_args()
    tag = "attempt%d%s" % (args.attempt, "_repeat" if args.repeat else "")
    out_json = os.path.join(ROOT, "results", "stage17_gate_%s.json" % tag)
    out_csv = os.path.join(ROOT, "results", "stage17_gate_curves_%s.csv" % tag)
    own_csv = os.path.join(ROOT, "results", "stage17_gate_curves_attempt%d.csv" % args.attempt)
    if not args.repeat and (os.path.exists(out_json) or os.path.exists(out_csv)):
        sys.exit("attempt %d has its files already; an attempt's files are never overwritten (use --repeat)" % args.attempt)
    t0 = time.time()
    case = MF.M3Homoscedastic()
    grid, f_file, est_R, sup_R, thr_R = authors(args.rds)
    f_py = case.f_Y(grid)
    sel = f_py >= ACCEPT["T_floor"]
    relT = np.abs(f_py[sel] - f_file[sel]) / f_py[sel]
    T = {"max_rel": float(relT.max()), "n_points": int(sel.sum()), "pass": bool(relT.max() <= ACCEPT["T_rel"])}

    est_py, sup_py, thr_py, gpd = python_replications(case, grid, args.attempt)
    verdicts, curves = {}, []
    for m in METHODS:
        rows = compare(est_py[m], sup_py[m], est_R[m], sup_R[m])
        ok_rows = [(j, r) for j, r in enumerate(rows) if r is not None]
        az = np.abs([r[6] for _, r in ok_rows])
        aD = np.abs([r[7] for _, r in ok_rows if np.isfinite(r[7])])
        Mres = {"median_abs_z": float(np.median(az)), "p95_abs_z": float(np.percentile(az, 95)), "n_points": len(ok_rows)}
        Vres = {"median_abs_D": float(np.median(aD)), "p90_abs_D": float(np.percentile(aD, 90)), "n_points": int(aD.size)}
        Mres["pass"] = Mres["median_abs_z"] <= ACCEPT["M_median"] and Mres["p95_abs_z"] <= ACCEPT["M_p95"]
        Vres["pass"] = Vres["median_abs_D"] <= ACCEPT["V_median"] and Vres["p90_abs_D"] <= ACCEPT["V_p90"]
        verdicts[m] = {"M": Mres, "V": Vres,
                       "y_range_compared": [float(grid[ok_rows[0][0]]), float(grid[ok_rows[-1][0]])],
                       "thresholds_mean_py": {k: float(v) for k, v in zip(["yL", "yR", "ymin", "ymax"],
                                                                         np.nanmean(thr_py[m], axis=0))},
                       "thresholds_mean_authors": {k: float(v) for k, v in zip(["yL", "yR", "ymin", "ymax"],
                                                                              np.nanmean(thr_R[m], axis=0))}}
        for j, r in ok_rows:
            n_a, n_b, ma, mb, va, vb, z, D = r
            f = f_py[j]
            curves.append([m, grid[j], f, n_a, n_b, ma, mb, va, vb, z, D,
                           np.log10(va / f ** 2) if va > 0 and f > 0 else np.nan,
                           np.log10(vb / f ** 2) if vb > 0 and f > 0 else np.nan])
    passed = T["pass"] and all(v["M"]["pass"] and v["V"]["pass"] for v in verdicts.values())
    out = {
        "what": "Stage 17 Part A0.2 gate: the paper's case m3 with homoscedastic noise, reproduced with "
                "src/stage17_mf.py and compared with the authors' saved results.",
        "case": {"X": "N(5, 1)", "Y": "exp(X/2) + 6 eps", "N0": case.N0, "N": case.N, "r": case.r, "h": case.h,
                 "replications": N_REP, "seeds": "numpy default_rng(1), ..., default_rng(100)",
                 "grid": "%d points from %g to %g" % (grid.size, grid[0], grid[-1])},
        "authors_file": {"repository": "github.com/mjkim1001/MFsampling", "commit": AUTHORS_COMMIT,
                         "path": "figures/mexp-homoN6_homo_noise6.rds", "sha256": sha256(args.rds),
                         "bytes": os.path.getsize(args.rds)},
        "acceptance": ACCEPT, "T": T, "methods": verdicts,
        "gpd_fits_py": {"mean_xi_left": float(np.nanmean(gpd[:, 0])), "mean_xi_right": float(np.nanmean(gpd[:, 2])),
                        "converged_left": int(gpd[:, 4].sum()), "converged_right": int(gpd[:, 5].sum())},
        "attempt": args.attempt, "repeat": bool(args.repeat),
        "modified_as": ("Stage 17's estimate: the tail level of eq. (4.3) as the authors' published code counts it, the "
                        "fit by weighted maximum likelihood" if args.attempt == 1 else
                        "the authors' saved run (post hoc): the tail level of their Fbar_generator before their commit "
                        "866a476, their fit by R's optim (BFGS) with R's arithmetic, on the weights in the R code's units"),
        "gate_passed": bool(passed),
        "machine": {"python": platform.python_version(), "numpy": np.__version__,
                    "scipy": __import__("scipy").__version__},
        "wall_s": round(time.time() - t0, 1),
    }
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(out_json, "w") as f:
        json.dump(out, f, indent=1)
    with open(out_csv, "w") as f:
        f.write("method,y,f_true,n_py,n_authors,mean_py,mean_authors,var_py,var_authors,z,D_log10var,"
                "log10_scaled_var_py,log10_scaled_var_authors\n")
        for r in curves:
            f.write(",".join([r[0]] + ["%.10g" % v for v in r[1:]]) + "\n")
    if args.repeat and os.path.exists(own_csv):
        same = open(out_csv, "rb").read() == open(own_csv, "rb").read()
        print("repeat of attempt %d: curves %s the attempt's own, byte for byte" %
              (args.attempt, "identical to" if same else "DIFFERENT from"))
    print(json.dumps({"T": T, **{m: {"M": v["M"], "V": v["V"]} for m, v in verdicts.items()},
                      "gate_passed": passed, "wall_s": out["wall_s"]}, indent=1))


if __name__ == "__main__":
    main()
