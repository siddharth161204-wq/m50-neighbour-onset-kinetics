"""Stage 17, Part A0.2: each test in src/test_stage17.py names the defect it is there to catch; this script makes each
of those defects, one at a time, in a copy of the code, runs the test that should catch it, and records whether it
did. A test that still passes with its defect in place would be a test that cannot fail, so the script exits non-zero
if any mutation survives. The unmutated tests are run first and must pass.

Run: python3 src/stage17_mutations.py            (writes results/stage17_mutations.json)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "stage17_mutations.json")
FILES = ["stage17_mf.py", "stage17_authors_run.py", "stage17_shares.py", "test_stage17.py"]

# (module, test that must fail, text in the module, its replacement, the defect)
MUTATIONS = [
    ("stage17_mf.py", "test_kde_hand_value", "    wn = normalised(w)\n    out = np.empty(y.size)\n    for a in range(0, y.size, chunk):\n        u = (y[a:a + chunk, None] - Y[None, :]) / h\n",
     "    wn = np.asarray(w, dtype=float)\n    out = np.empty(y.size)\n    for a in range(0, y.size, chunk):\n        u = (y[a:a + chunk, None] - Y[None, :]) / h\n",
     "kernel estimate with the weights not normalised"),
    ("stage17_mf.py", "test_kde_hand_value", "INV_SQRT2PI / (h * Y.size)", "INV_SQRT2PI / (Y.size)",
     "kernel estimate without the bandwidth in its scale"),
    ("stage17_mf.py", "test_kde_cdf_hand_value_and_derivative", "/ (h * SQRT2)", "/ (h)",
     "distribution function of the kernel estimate without the sqrt(2)"),
    ("stage17_mf.py", "test_weighted_ecdf_steps", 'k = np.searchsorted(Ys, y, side="right")',
     'k = np.searchsorted(Ys, y, side="left")', "empirical distribution counting strictly below"),
    ("stage17_mf.py", "test_weights_38_hand", "w[mid] = f_X(xm) / (c_0 * p_X(xm))", "w[mid] = f_X(xm) / p_X(xm)",
     "eq. (3.8) without c_0"),
    ("stage17_mf.py", "test_weights_38_hand", 'w[label == "L"] = P_L / c_L', 'w[label == "L"] = P_L',
     "tail weight P rather than P/c"),
    ("stage17_mf.py", "test_weights_38_hand", 'w[label == "L"] = P_L / c_L', 'w[label == "L"] = P_R / c_R',
     "left and right tail shares swapped"),
    ("stage17_mf.py", "test_weights_equal_the_authors_up_to_c0", "c_0 = (N - r_L - r_R) / N", "c_0 = 1.0",
     "weights differing from the authors' by more than a common factor"),
    ("stage17_mf.py", "test_monotone_optimal_pdf_and_draws", "return self.minv(self.mL + u * (self.mR - self.mL))",
     "return self.xL + u * (self.xR - self.xL)", "optimal proposal drawn from the uniform"),
    ("stage17_mf.py", "test_on_grid_linear_density",
     "t = np.where(np.abs(a) > 1e-300,", "t = np.where(np.abs(a) > 1e300,",
     "tabulated proposal sampled as if constant within a cell"),
    ("stage17_mf.py", "test_piecewise_constant", "mass = h * np.diff(self.e)", "mass = h.copy()",
     "piecewise constant heights not weighted by widths"),
    ("stage17_mf.py", "test_optimal_linear_is_uniform", "out[inside] += f_X(xi) / max(abs(slope[j]), eps)",
     "out[inside] += f_X(xi)", "eq. (3.22) without the Jacobian"),
    ("stage17_mf.py", "test_optimal_two_branches", "out[inside] += f_X(xi) / max(abs(slope[j]), eps)",
     "out[inside] = f_X(xi) / max(abs(slope[j]), eps)", "eq. (3.22) counting one branch only"),
    ("stage17_mf.py", "test_plr_eval_and_extension", "v2[0] = v[0] + s[0] * (xL - kn[0]); kn2[0] = xL",
     "v2[0] = v[0]; kn2[0] = xL", "fit extended flat beyond its ends"),
    ("stage17_mf.py", "test_plr_proposal_monotone_and_not", "    if np.all(slopes >= 0) or np.all(slopes <= 0):\n        return PiecewiseConstant",
     "    if True:\n        return PiecewiseConstant", "monotone shortcut applied to a fit that is not monotone"),
    ("stage17_mf.py", "test_plr_proposal_monotone_and_not", "np.maximum(np.abs(slopes), 1e-10)",
     "np.maximum(slopes, 1e-10)", "slopes not taken in magnitude"),
    ("stage17_mf.py", "test_fit_plr_kink_and_line", "+ 2.0 * (2 + 2 * k) for k, f in fits.items()",
     "+ 0.0 * (2 + 2 * k) for k, f in fits.items()", "AIC without its penalty"),
    ("stage17_mf.py", "test_fit_plr_kink_and_line", "psi_old + SEG_H * gamma / beta", "psi_old - SEG_H * gamma / beta",
     "Muggeo's update in the wrong direction"),
    ("stage17_mf.py", "test_segmented_limits_breakpoints", "a = max(0.05, 1.0 / n)", "a = 0.0",
     "breakpoints let out of segmented's limits"),
    ("stage17_mf.py", "test_segmented_seed_rule", 'c.isdigit() and c != "0"', "c.isdigit()",
     "segmented's seed with the zeros kept"),
    ("stage17_mf.py", "test_pool_nearest_without_replacement", "self.taken[pos] = True", "pass",
     "pool value picked twice"),
    ("stage17_mf.py", "test_pool_nearest_without_replacement", "<= (self.xs[b] - x) else b", "< (self.xs[b] - x) else b",
     "ties sent to the larger value"),
    ("stage17_mf.py", "test_algorithm1_tails_and_weights", "prop.pdf, r_L / N0, r_R / N0)", "prop.pdf, r_L / N, r_R / N)",
     "tail probability not the pool's fraction"),
    ("stage17_mf.py", "test_algorithm2_initial_excluded_and_runs_counted",
     "    idx = np.array(L + mid + R, dtype=int)\n    lab = np.array([\"L\"] * len(L) + [\"0\"] * len(mid) + [\"R\"] * len(R))\n    x = pool.X0[idx]\n    c_L",
     "    idx = np.array(L + init + mid + R, dtype=int)\n    lab = np.array([\"L\"] * len(L) + [\"0\"] * len(mid) + [\"R\"] * len(R))\n    x = pool.X0[idx[:len(lab)]]\n    c_L",
     "Algorithm 2 keeping the initial values in the estimate"),
    ("stage17_mf.py", "test_algorithm2_initial_excluded_and_runs_counted", "/ prop.pdf(np.array([xi]))[0]))", "/ 1.0))",
     "Algorithm 2 weight with the wrong proposal density"),
    ("stage17_mf.py", "test_gpd_hand_values", "np.power(np.maximum(base, 1e-300), -1.0 / xi - 1.0) / sigma",
     "np.power(np.maximum(base, 1e-300), -1.0 / xi) / sigma", "generalized Pareto density exponent -1/xi"),
    ("stage17_mf.py", "test_gpd_fit_recovers_and_uses_weights",
     "return float(math.log(sigma) * w.sum() + (1.0 / xi + 1.0) * (w * np.log(t)).sum())",
     "return float(math.log(sigma) * w.size + (1.0 / xi + 1.0) * np.log(t).sum())", "likelihood ignoring the weights"),
    ("stage17_mf.py", "test_gpd_fit_recovers_and_uses_weights", "z = v[sel] - u", "z = v[sel]",
     "threshold not subtracted"),
    ("stage17_mf.py", "test_modified_tail_rule_and_scale", "self.cL = float(wn[self.Y < self.yL].sum())",
     "self.cL = float(wn[self.Y <= self.yL].sum())", ">= where the authors' rule has >"),
    ("stage17_mf.py", "test_modified_tail_rule_and_scale", "wn = normalised(self.w) / n", "wn = self.w / n",
     "tail shares with the weights not normalised"),
    ("stage17_mf.py", "test_modified_distribution", "self.cL + kde_cdf(y[mid], self.Y, self.w, self.h) - self.kL",
     "self.cL + kde_cdf(y[mid], self.Y, self.w, self.h)", "kernel piece's offset at y_L wrong"),
    ("stage17_mf.py", "test_modified_distribution", "self.total = self.cL + self.k_mid + self.cR if renormalise else 1.0",
     "self.total = 1.0", "renormalisation missing"),
    ("stage17_mf.py", "test_quantile_of_normal", "a -= span; span *= 2", "span *= 2",
     "bracket widened in one direction only"),
    ("stage17_mf.py", "test_m3_true_density", "self.f_X(2.0 * np.log(y[pos])) * 2.0 / y[pos]",
     "self.f_X(2.0 * np.log(y[pos]))", "density of exp(X/2) without its Jacobian"),
    ("stage17_mf.py", "test_m3_replication_structure", "x = np.concatenate([xl, xm, xr])",
     "x = np.concatenate([prop.sample(rng, r), xm, prop.sample(rng, r)])", "tails drawn rather than taken whole"),
    ("stage17_mf.py", "test_m3_replication_structure", "(case.sample_y(rng, xrand), np.ones(N), xrand)",
     "(case.sample_y(rng, xrand), case.f_X(xrand), xrand)", "random sample weighted"),
    ("stage17_mf.py", "test_m3_replication_structure", "P_L, P_R = r / case.N0, (r - 1) / case.N0",
     "P_L, P_R = r / case.N0, r / case.N0", "tail probabilities not the R code's"),
    # src/stage17_authors_run.py: the mirror of the authors' run, used only by the gate
    ("stage17_authors_run.py", "test_r_optim_bfgs_reproduces_R_on_rosenbrock", "stepredn, acctol, reltest = 0.2, 0.0001, 10.0",
     "stepredn, acctol, reltest = 0.5, 0.0001, 10.0", "BFGS step reduction not R's"),
    ("stage17_authors_run.py", "test_r_optim_bfgs_reproduces_R_on_rosenbrock", "stepredn, acctol, reltest = 0.2, 0.0001, 10.0",
     "stepredn, acctol, reltest = 0.2, 0.001, 10.0", "BFGS acceptance constant not R's"),
    ("stage17_authors_run.py", "test_r_optim_bfgs_reproduces_R_on_rosenbrock",
     "B[i][j] += (D2 * t[i] * t[j] - X[i] * t[j] - t[i] * X[j]) / D1",
     "B[i][j] += (D2 * t[i] * t[j] - X[i] * t[j] + t[i] * X[j]) / D1", "BFGS update with a wrong sign"),
    ("stage17_authors_run.py", "test_r_optim_bfgs_reproduces_R_on_rosenbrock",
     "g[i] = (v1 - v2) / (2.0 * ndeps)", "g[i] = (v1 - float(fn(p))) / ndeps",
     "forward rather than central differences"),
    ("stage17_authors_run.py", "test_r_optim_bfgs_reproduces_R_on_rosenbrock",
     "def r_optim_bfgs(fn, par, maxit=100, reltol=R_RELTOL, ndeps=1e-3):",
     "def r_optim_bfgs(fn, par, maxit=100, reltol=R_RELTOL, ndeps=1e-4):", "gradient step not R's 1e-3"),
    ("stage17_authors_run.py", "test_authors_objective_hand_values",
     "ll = -math.log(sigmau) * sw - (1.0 / xi + 1.0) * r_sum(r_log(syu) * wu) + math.log(phiu) * sw",
     "ll = -math.log(sigmau) * sw - (1.0 / xi + 1.0) * r_sum(r_log(syu) * wu)",
     "objective without the log(phiu) term"),
    ("stage17_authors_run.py", "test_authors_objective_hand_values",
     "ll = -math.log(sigmau) * sw - (1.0 / xi + 1.0) * r_sum(r_log(syu) * wu) + math.log(phiu) * sw",
     "ll = -math.log(sigmau) * sw - (1.0 / xi) * r_sum(r_log(syu) * wu) + math.log(phiu) * sw",
     "objective with the exponent 1/xi"),
    ("stage17_authors_run.py", "test_authors_objective_hand_values",
     "ll = -math.log(sigmau) * sw - r_sum(yu * wu) + math.log(phiu) * sw",
     "ll = -math.log(sigmau) * sw - r_sum(yu) + math.log(phiu) * sw",
     "exponential form without the weights"),
    ("stage17_authors_run.py", "test_authors_objective_hand_values", "    if bad:\n        return 1e6\n",
     "    if bad:\n        return float('inf')\n", "infinite rather than 1e6 at the end point (finitelik off)"),
    ("stage17_authors_run.py", "test_fgpd_weight_authors_reproduces_R",
     "return np.array([math.sqrt(6.0 * r_var(np.asarray(xu, dtype=float) - u)) / math.pi, 0.1])",
     "return np.array([math.sqrt(6.0 * r_var(np.asarray(xu, dtype=float) - u) * (xu.size - 1) / xu.size) / math.pi, 0.1])",
     "start's variance with divisor n"),
    ("stage17_authors_run.py", "test_r_arithmetic_matches_R",
     "    return float(np.cumsum(a.astype(np.longdouble))[-1])\n", "    return float(np.sum(a))\n", "numpy's sum for R's"),
    ("stage17_authors_run.py", "test_r_arithmetic_matches_R",
     "    return float(np.cumsum(dev * dev)[-1] / LD(n - 1))\n",
     "    return float(np.var(np.asarray(x, dtype=float), ddof=1))\n", "numpy's var for R's"),
    ("stage17_authors_run.py", "test_r_arithmetic_matches_R",
     "    return np.array([math.log(float(v)) for v in np.asarray(a, dtype=float)])\n",
     "    return np.log(np.asarray(a, dtype=float))\n", "numpy's log for R's"),
    ("stage17_authors_run.py", "test_fgpd_weight_authors_reproduces_R", "/ math.pi, 0.1])", "/ math.pi, 0.0])",
     "start of xi not 0.1"),
    ("stage17_authors_run.py", "test_fgpd_weight_authors_reproduces_R", "    sel = v > u\n    xu = v[sel]",
     "    sel = v >= u\n    xu = v[sel]", "the threshold counted as an exceedance"),
    ("stage17_authors_run.py", "test_old_tail_levels_hand_case", "xL, xR = x[r - 1], x[n - r]",
     "xL, xR = x[r], x[n - r]", "x_L one place off"),
    ("stage17_authors_run.py", "test_old_tail_levels_hand_case", "np.mean((Y[mid] > yR) * fx)",
     "np.mean((Y[mid] >= yR) * fx)", "the threshold counted in the old level"),
    ("stage17_authors_run.py", "test_old_tail_levels_hand_case", "+ P_R * np.mean(Y[n - r:] > yR)",
     "+ P_L * np.mean(Y[n - r:] > yR)", "P_L and P_R swapped in the old level"),
    ("stage17_authors_run.py", "test_old_tail_levels_hand_case",
     "FR = (xR - xL) * np.mean((Y[mid] > yR) * fx) * (1 - P_R - P_L)", "FR = (xR - xL) * np.mean((Y[mid] > yR) * fx)",
     "old level without 1 - P_L - P_R"),
    ("stage17_authors_run.py", "test_old_tail_levels_hand_case", "    fx = f_X(x[mid])\n", "    fx = f_X(Y[mid])\n",
     "old level with f_X at the wrong values"),
    # the repair of the fit's region (D197)
    ("stage17_mf.py", "test_gpd_fit_stays_where_the_likelihood_has_a_maximum", "    if sigma <= 0 or xi <= XI_MIN:",
     "    if sigma <= 0:", "the fit's region not restricted to where the likelihood has a maximum"),
    ("stage17_mf.py", "test_gpd_fit_stays_where_the_likelihood_has_a_maximum", "XI_MIN = -1.0 ", "XI_MIN = -2.0 ",
     "the restriction on xi at the wrong place"),
    ("stage17_mf.py", "test_gpd_fit_stays_where_the_likelihood_has_a_maximum",
     '"at_boundary": bool(xi - XI_MIN <= XI_BOUNDARY_TOL)', '"at_boundary": bool(xi - XI_MIN >= XI_BOUNDARY_TOL)',
     "the boundary flag the wrong way round"),
    # --- the variance shares (src/stage17_shares.py), one defect for each claim in the five tests' docstrings
    ("stage17_shares.py", "test_shares_on_an_additive_function", "/ (2.0 * V)) for y in yAB]", "/ (V)) for y in yAB]",
     "factor of two left out of the total share"),
    ("stage17_shares.py", "test_shares_on_an_additive_function", "np.mean((yA - y) ** 2)", "np.mean((yB - y) ** 2)",
     "Jansen's difference taken against the second sample rather than the first"),
    ("stage17_shares.py", "test_shares_on_an_additive_function", "np.mean(yB * (y - yA))", "np.mean(yA * (y - yA))",
     "Saltelli's multiplier taken from the first sample rather than the second"),
    ("stage17_shares.py", "test_shares_on_an_additive_function",
     "V = float(np.var(np.concatenate([yA, yB]), ddof=1))", "V = float(np.var(yA, ddof=1) + np.var(yB, ddof=1))",
     "variance taken as the sum of the two samples' variances"),
    ("stage17_shares.py", "test_shares_on_an_additive_function",
     "first = [float(np.mean(yB * (y - yA)) / V) for y in yAB]", "first = [float(np.mean(yA * y) / V) for y in yAB]",
     "first-order share from a product of outputs without the squared mean subtracted"),
    ("stage17_shares.py", "test_shares_on_a_pure_interaction",
     "    first = [float(np.mean(yB * (y - yA)) / V) for y in yAB]\n    total = [float(np.mean((yA - y) ** 2) / (2.0 * V)) for y in yAB]",
     "    total = [float(np.mean(yB * (y - yA)) / V) for y in yAB]\n    first = [float(np.mean((yA - y) ** 2) / (2.0 * V)) for y in yAB]",
     "the two estimators swapped"),
    ("stage17_shares.py", "test_shares_on_a_pure_interaction",
     "total = [float(np.mean((yA - y) ** 2) / (2.0 * V)) for y in yAB]",
     "total = [float(np.mean(yB * (y - yA)) / V) for y in yAB]",
     "total share taken equal to the first-order share"),
    ("stage17_shares.py", "test_shares_on_ishigami",
     "total = [float(np.mean((yA - y) ** 2) / (2.0 * V)) for y in yAB]",
     "total = [float(1.0 - sum(first[j] for j in range(len(yAB)) if j != i)) for i in range(len(yAB))]",
     "total share taken as one minus the other groups' first-order shares"),
    ("stage17_shares.py", "test_shares_on_ishigami",
     "yAB = [np.asarray(f(replace_group(A, B, g)), dtype=float) for g in groups]",
     "yAB = [np.asarray(f(replace_group(A, B, g)), dtype=float) for g in groups[::-1]]",
     "groups taken in the wrong order"),
    ("stage17_shares.py", "test_shares_of_a_group", "M[:, list(cols)] = np.asarray(B, dtype=float)[:, list(cols)]",
     "M[:, list(cols)[:1]] = np.asarray(B, dtype=float)[:, list(cols)[:1]]",
     "group taken as its first column alone"),
    ("stage17_shares.py", "test_shares_of_a_group", "M[:, list(cols)] = np.asarray(B, dtype=float)[:, list(cols)]",
     "M[:, list(cols)] = np.asarray(A, dtype=float)[:, list(cols)]",
     "group's columns taken from the first sample rather than the second"),
    ("stage17_shares.py", "test_shares_intervals_and_draws_kept",
     "f1, t1, _ = _estimates(a[idx], b[idx], [y[idx] for y in ab])",
     "f1, t1, _ = _estimates(a[idx], b[rng.integers(0, m, m)], [y[idx] for y in ab])",
     "resample breaking the pairing between the five samples"),
    ("stage17_shares.py", "test_shares_intervals_and_draws_kept", "idx = rng.integers(0, m, m)",
     "idx = rng.permutation(m)", "resample drawn without replacement"),
    ("stage17_shares.py", "test_shares_intervals_and_draws_kept",
     'out["draws_left_out"] += int(A.shape[0] - keep.sum())', 'out["draws_left_out"] += 0',
     "count of draws left out not added to the record"),
    ("stage17_shares.py", "test_shares_intervals_and_draws_kept",
     "keep &= np.isfinite(a).all(axis=1) if a.ndim > 1 else np.isfinite(a)",
     "keep &= np.ones(a.shape[0], dtype=bool)", "row with a non-finite value kept rather than left out"),
]


def run_test(d, test):
    code = "import sys; sys.path.insert(0, %r); import test_stage17 as T; T.%s()" % (d, test)
    p = subprocess.run([sys.executable, "-c", code], cwd=d, capture_output=True, text=True, timeout=900)
    last = (p.stderr.strip().splitlines() or [""])[-1]
    return p.returncode, last


def main():
    base = tempfile.mkdtemp(prefix="stage17_mut_base_")
    for f in FILES:
        if os.path.exists(os.path.join(HERE, f)):
            shutil.copy(os.path.join(HERE, f), base)
    tests = sorted({m[1] for m in MUTATIONS})
    baseline = {}
    for t in tests:
        rc, last = run_test(base, t)
        baseline[t] = rc
        if rc != 0:
            print("BASELINE FAILS", t, last)
    rows = []
    for mod, test, old, new, what in MUTATIONS:
        d = tempfile.mkdtemp(prefix="stage17_mut_")
        for f in FILES:
            if os.path.exists(os.path.join(HERE, f)):
                shutil.copy(os.path.join(HERE, f), d)
        src = open(os.path.join(d, mod)).read()
        n_occ = src.count(old)
        if n_occ != 1:
            rows.append({"defect": what, "test": test, "made": False, "occurrences": n_occ, "caught": None})
            print("NOT MADE (%d occurrences): %s" % (n_occ, what))
            continue
        open(os.path.join(d, mod), "w").write(src.replace(old, new))
        rc, last = run_test(d, test)
        caught = rc != 0
        rows.append({"defect": what, "test": test, "made": True, "caught": caught, "failure": last[:300]})
        print("%-8s %-55s %s" % ("caught" if caught else "SURVIVED", what, last[:90]))
        shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(base, ignore_errors=True)
    out = {"what": "Each defect a Stage 17 test names, made in a copy of the code; the test must then fail.",
           "baseline_all_pass": all(v == 0 for v in baseline.values()),
           "n_mutations": len(rows), "n_made": sum(r["made"] for r in rows),
           "n_caught": sum(bool(r["caught"]) for r in rows), "mutations": rows}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), indent=1)
    print("%d of %d made, %d caught; baseline passes: %s" % (out["n_made"], out["n_mutations"], out["n_caught"],
                                                              out["baseline_all_pass"]))
    ok_all = out["baseline_all_pass"] and out["n_made"] == out["n_mutations"] == out["n_caught"]
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
