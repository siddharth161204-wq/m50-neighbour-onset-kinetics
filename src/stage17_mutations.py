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
FILES = ["stage17_mf.py", "stage17_authors_run.py", "stage17_shares.py", "stage17_models.py", "stage17_run.py",
         "stage17_a0.py", "stage17_partb.py", "stage17_parta.py", "test_stage17.py"]
SKIP_TOP = {"src", ".git"}                    # every other top-level entry is linked beside the copy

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
    ("stage17_shares.py", "test_shares_on_an_additive_function", "np.mean((yB - c) * (y - yA))",
     "np.mean((yA - c) * (y - yA))",
     "Saltelli's multiplier taken from the first sample rather than the second"),
    ("stage17_shares.py", "test_shares_on_an_additive_function",
     "V = float(np.var(np.concatenate([yA, yB]), ddof=1))", "V = float(np.var(yA, ddof=1) + np.var(yB, ddof=1))",
     "variance taken as the sum of the two samples' variances"),
    ("stage17_shares.py", "test_shares_on_an_additive_function",
     "first = [float(np.mean((yB - c) * (y - yA)) / V) for y in yAB]",
     "first = [float(np.mean(yA * y) / V) for y in yAB]",
     "first-order share from a product of outputs without the squared mean subtracted"),
    ("stage17_shares.py", "test_shares_on_a_pure_interaction",
     "    first = [float(np.mean((yB - c) * (y - yA)) / V) for y in yAB]\n    total = [float(np.mean((yA - y) ** 2) / (2.0 * V)) for y in yAB]",
     "    total = [float(np.mean((yB - c) * (y - yA)) / V) for y in yAB]\n    first = [float(np.mean((yA - y) ** 2) / (2.0 * V)) for y in yAB]",
     "the two estimators swapped"),
    ("stage17_shares.py", "test_shares_on_a_pure_interaction",
     "total = [float(np.mean((yA - y) ** 2) / (2.0 * V)) for y in yAB]",
     "total = [float(np.mean((yB - c) * (y - yA)) / V) for y in yAB]",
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
    ("stage17_shares.py", "test_first_order_share_unmoved_by_a_constant",
     "c = float(np.mean(np.concatenate([yA, yB] + list(yAB))))", "c = 0.0",
     "the first-order estimator applied to outputs that are not centred"),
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
    # Part B's way with the lower tail fitted alone (D200 (2))
    ("stage17_mf.py", "test_modified_lower_tail_only",
     "            self.cR = 0.0\n            self.xiR = self.sR = self.nR = self.okR = None",
     "            self.cR = 0.0\n            self.xiR, self.sR, self.nR, self.okR = fitter(self.Y, self.w, float(ys[n - rr_L]))",
     "the upper tail fitted where the lower alone is asked for"),
    ("stage17_mf.py", "test_modified_lower_tail_only",
     "self.yR = float(ys[n - rr_R]) if self.upper else math.inf",
     "self.yR = float(ys[n - rr_R]) if self.upper else float(ys[-1])",
     "the kernel's mass above y_L cut short at the largest value in the total"),
    ("stage17_mf.py", "test_modified_lower_tail_only",
     "out[mid] = self.cL + kde_cdf(y[mid], self.Y, self.w, self.h) - self.kL",
     "out[mid] = self.cL + kde_cdf(y[mid], self.Y, self.w, self.h)",
     "a jump at y_L in the estimate with the lower tail alone"),
    # A2's rule (stage17_models.search)
    ("stage17_models.py", "test_search_replays_the_archived_a2_searches", 'E0_J = XS.E0["tri"]', "E0_J = 7999.0",
     "the search started at another energy"),
    ("stage17_models.py", "test_search_replays_the_archived_a2_searches", "FACTOR = XS.FACTOR", "FACTOR = 1.6",
     "another factor"),
    ("stage17_models.py", "test_search_replays_the_archived_a2_searches", "WIDTH = XS.WIDTH", "WIDTH = 0.02",
     "another width"),
    ("stage17_models.py", "test_search_replays_the_archived_a2_searches", "E = 0.5 * (lo + hi)",
     "E = math.sqrt(lo * hi)", "the geometric rather than the arithmetic midpoint"),
    ("stage17_models.py", "test_search_replays_the_archived_a2_searches", "hi = E if hi is None else min(hi, E)",
     "hi = E if hi is None else max(hi, E)", "the bracket's upper end updated the wrong way"),
    ("stage17_models.py", "test_search_replays_the_archived_a2_searches", "E = 0.5 * (lo + hi)",
     "E = round(0.5 * (lo + hi), 0)", "the search's state rounded where only the run's energy is"),
    ("stage17_models.py", "test_search_ends_zero_above_and_failed", 'if r0["event"]:', "if False:",
     "the run with no delivery not deciding a zero threshold"),
    ("stage17_models.py", "test_search_ends_zero_above_and_failed", 'status = "above"', 'status = "bracket"',
     "a search with no upper end reported as a bracket"),
    ("stage17_models.py", "test_search_ends_zero_above_and_failed", 'return {"status": "failed"',
     'return {"status": "above"', "a failed run reported as no event"),
    # a draw's inputs
    ("stage17_models.py", "test_draw_properties_nominal_and_drawn",
     'else IN13.C_CAN + M_ROLL_KG * float(draw["c_roll"])', 'else IN13.C_CAN + 0.065 * float(draw["c_roll"])',
     "the specific heat applied to the cell's 65 g rather than the roll's 56 g"),
    ("stage17_models.py", "test_draw_properties_nominal_and_drawn",
     'else IN13.C_CAN + M_ROLL_KG * float(draw["c_roll"])', 'else M_ROLL_KG * float(draw["c_roll"])',
     "the can's heat capacity left out"),
    ("stage17_models.py", "test_draw_properties_nominal_and_drawn",
     "if draw.get(k) is not None and not (lo <= float(draw[k]) <= hi):", "if False:",
     "the roll's ranges not enforced"),
    ("stage17_models.py", "test_draw_properties_nominal_and_drawn",
     "if not (H_C_RANGE[0] <= h_c <= H_C_RANGE[1]):", "if False:", "the contact's range not enforced"),
    ("stage17_models.py", "test_draw_properties_nominal_and_drawn",
     'k_r = LP.K_RADIAL if draw.get("k_r") is None', 'k_r = 1.3000001 if draw.get("k_r") is None',
     "a nominal value not exactly the archive's"),
    ("stage17_models.py", "test_section_built_at_a_draw",
     "IN13.K_R, IN13.K_Z, IN13.RHO_CP = float(k_r), float(k_z), float(rho_cp)",
     "IN13.K_R, IN13.K_Z, IN13.RHO_CP = float(k_z), float(k_r), float(rho_cp)",
     "the conductivities applied to each other's direction"),
    ("stage17_models.py", "test_section_built_at_a_draw", 'return S15.ReactiveSection(p["h_c"])',
     "return S15.ReactiveSection(2000.0)", "the central case's contact kept"),
    ("stage17_models.py", "test_section_built_at_a_draw", "        IN13.K_R, IN13.K_Z, IN13.RHO_CP = old",
     "        pass", "the section's constants left patched"),
    ("stage17_models.py", "test_history_and_kinetics_of_a_draw",
     'V.G_TAB["central"], IN15.TAU_TRIGGER,', 'V.G_TAB["low"], IN15.TAU_TRIGGER,', "the history with the wrong tab"),
    ("stage17_models.py", "test_history_and_kinetics_of_a_draw",
     'IN15.TAU_TRIGGER,\n                                 float(t["E_b_J"])',
     'IN15.TAU_TRIGGER * 1.01,\n                                 float(t["E_b_J"])', "the history with another pulse length"),
    ("stage17_models.py", "test_history_and_kinetics_of_a_draw", 'float(t["E_b_J"]), IN15.T_AMB)',
     'float(t["E_b_J"]) * 1.01, IN15.T_AMB)', "the history with another body energy"),
    ("stage17_models.py", "test_history_and_kinetics_of_a_draw", "_KIN[key] = S3.draw_kinetics(_P, *key)",
     "_KIN[key] = S3.draw_kinetics(_P, key[1], key[0], key[2])", "the kinetic columns taken in the wrong order"),
    ("stage17_models.py", "test_lumped_twin_reproduces_two_archived_runs",
     'with heat_capacity(p["C_cell"]):\n        lr = M15.run_lumped15', 'with heat_capacity(p["C_cell"] * 1.001):\n        lr = M15.run_lumped15',
     "the lumped twin's heat capacity not the archive's"),
    ("stage17_models.py", "test_lumped_twin_reproduces_two_archived_runs", 'g_link=V.g_contact(p["h_c"])',
     'g_link=V.g_contact(p["h_c"] * 1.01)', "the lumped twin's link not the archive's"),
    ("stage17_models.py", "test_lumped_twin_reproduces_two_archived_runs", "M15.run_lumped15(t1f, g_pos + g_neg,",
     "M15.run_lumped15(t1f, g_pos,", "one tab left out of the lumped twin"),
    ("stage17_models.py", "test_lumped_twin_reproduces_two_archived_runs", "f_view=V.F_TOUCH, kin=kin,",
     "f_view=0.5 * V.F_TOUCH, kin=kin,", "the lumped twin's view factor not the archive's"),
    ("stage17_models.py", "test_lumped_twin_reproduces_two_archived_runs", "return M15.Triangular(E, IN15.TAU_TRIGGER, 0.0)",
     "return M15.Triangular(E * 1.001, IN15.TAU_TRIGGER, 0.0)", "the pulse not the archive's"),
    ("stage17_models.py", "test_lumped_twin_reproduces_two_archived_runs", 't_x = lr["cross_s"]["T_onset_low"]',
     't_x = lr["cross_s"]["T_onset_mean"]', "the lumped twin's event at another level"),
    # the draws
    ("stage17_models.py", "test_draws_design", 'out["A" + g] = [dict(a, **{k: b[k] for k in keys}) for a, b in zip(A, B)]',
     'out["A" + g] = [dict(b, **{k: a[k] for k in keys}) for a, b in zip(A, B)]', "a group replaced in the wrong sample"),
    ("stage17_models.py", "test_draws_design", 'd["h_c"] = float(math.exp(lh0 + (lh1 - lh0) * U[i, 3]))',
     'd["h_c"] = float(H_C_RANGE[0] + (H_C_RANGE[1] - H_C_RANGE[0]) * U[i, 3])', "the contact drawn uniform in itself"),
    ("stage17_models.py", "test_draws_design", "d[k] = float(lo + (hi - lo) * U[i, j])",
     "d[k] = float(lo + 1.1 * (hi - lo) * U[i, j])", "a roll's range not respected"),
    ("stage17_models.py", "test_draws_design", "B = [_draw(ae, sep, cat, U, n_max + i) for i in range(n)]",
     "B = [_draw(ae, sep, cat, U, n + i) for i in range(n)]", "a design that changes with n"),
    ("stage17_models.py", "test_new_draws_and_part_c_choice", "U = np.random.default_rng([seed, 2]).random((n, 4))",
     "U = np.random.default_rng([seed, 1]).random((n, 4))", "the new draws' roll and contact from Part A's stream"),
    ("stage17_models.py", "test_new_draws_and_part_c_choice", "def new_draws(n, seed_k=SEED_NEW, seed=SEED):",
     "def new_draws(n, seed_k=SEED, seed=SEED):", "the new draws' kinetics from Part A's seed"),
    ("stage17_models.py", "test_new_draws_and_part_c_choice", "SEED_NEW = SEED + 1", "SEED_NEW = SEED + 2",
     "the new draws' kinetic seed not the recorded one"),
    ("stage17_models.py", "test_new_draws_and_part_c_choice", ".choice(2 * n, k, replace=False)",
     ".choice(2 * n, k, replace=True)", "Part C's choice with repeats"),
    ("stage17_models.py", "test_new_draws_and_part_c_choice", "np.random.default_rng([seed, 3]).choice",
     "np.random.default_rng().choice", "Part C's choice changing when made again"),
    # the runs' bookkeeping (stage17_run)
    ("stage17_run.py", "test_run_units_order_and_partition", 'for s in ("AK", "AR", "AC") for i in range(n)]',
     'for i in range(n) for s in ("AK", "AR", "AC")]', "AK, AR and AC not each completed in turn"),
    ("stage17_run.py", "test_run_units_order_and_partition", 'for i in range(n) for s in ("A", "B")]',
     'for s in ("A", "B") for i in range(n)]', "A and B not taken together draw by draw"),
    ("stage17_run.py", "test_run_units_order_and_partition", "for test in (PT, ST):\n            n = N_PART_A[test]",
     "for test in (ST, PT):\n            n = N_PART_A[test]", "ST-Exp3 before PT-Exp4"),
    ("stage17_run.py", "test_run_units_order_and_partition", "if k % of == worker - 1]", "if k % of <= worker - 1]",
     "workers' shares that overlap"),
    ("stage17_run.py", "test_run_units_order_and_partition", "if not 1 <= worker <= of:", "if not 0 <= worker <= of + 1:",
     "a worker number outside 1 to W accepted"),
    ("stage17_run.py", "test_run_records_resume_and_lowest_ex",
     "            if (model, test, s, i) in done:\n                continue",
     "            if False:\n                continue", "a threshold searched and recorded again on a restart"),
    ("stage17_run.py", "test_run_records_resume_and_lowest_ex", 'for test, s, i in mine(units("A"), worker, of):',
     'for test, s, i in mine(units("A"), worker, of)[1:]:', "a unit left out"),
    ("stage17_run.py", "test_run_records_resume_and_lowest_ex", 'r = thr.get(("section", PT, s, i))',
     'r = thr.get(("lumped", PT, s, i))', "Part C's lowest taken from the lumped threshold"),
    ("stage17_run.py", "test_run_records_resume_and_lowest_ex", 'if r["status"] in ("bracket", "zero"):',
     'if r["E_J"] is not None or True:', "a failed search taken as a value"),
    ("stage17_run.py", "test_run_records_resume_and_lowest_ex",
     'raise RuntimeError("EX of %s %d in %s is not recorded yet" % (s, i, PT))', "continue",
     "Part C's lowest chosen before every EX of A and B is recorded"),
    # A0.6's rule
    ("stage17_a0.py", "test_a0_size_rule", '"chosen": max(fit) if fit else None', '"chosen": min(fit) if fit else None',
     "the smallest size taken where a larger one fits"),
    ("stage17_a0.py", "test_a0_size_rule", "if c <= limit_core_hours]", "if c <= 2 * limit_core_hours]",
     "a size taken whose cost is over the limit"),
    ("stage17_a0.py", "test_a0_size_rule", "ch = [o * float(per_unit_s) / 3600.0 for o in options]",
     "ch = [o * float(per_unit_s) / 60.0 for o in options]", "the cost counted in core-minutes"),
    # Part B's helpers
    ("stage17_partb.py", "test_partb_bandwidth_and_weighted_quantiles",
     "n_eff = float(w.sum()) ** 2 / float(np.sum(w ** 2))", "n_eff = float(v.size)", "n where Kish's size belongs"),
    ("stage17_partb.py", "test_partb_bandwidth_and_weighted_quantiles", "lo = min(s, iqr / 1.34)", "lo = min(s, iqr)",
     "the interquartile range without its 1.34"),
    ("stage17_partb.py", "test_partb_bandwidth_and_weighted_quantiles",
     "/ (1.0 - float(np.sum(wn ** 2))))", "/ 1.0)", "the population standard deviation"),
    ("stage17_partb.py", "test_partb_bandwidth_and_weighted_quantiles", "pos = (np.cumsum(ws) - ws) / (1.0 - ws)",
     "pos = np.cumsum(ws)", "quantile positions that are not the linear rule's"),
    ("stage17_partb.py", "test_partb_pool_quantiles_intervals_and_ends", "k = int(math.ceil(p * v.size - 1e-9))",
     "k = int(math.floor(p * v.size))", "the pool's quantile at floor(p M)"),
    ("stage17_partb.py", "test_partb_pool_quantiles_intervals_and_ends",
     "l = max(j + 1 for j in range(M) if cdf[j] <= a)", "l = max(j for j in range(M) if cdf[j] <= a)",
     "the interval's lower end one order statistic off"),
    ("stage17_partb.py", "test_partb_pool_quantiles_intervals_and_ends", "return int(round(N / 6.0))",
     "return int(N // 6)", "r not round(N/6)"),
    # Part B item 1
    ("stage17_partb.py", "test_partb_item1_one_repetition", "rng = np.random.default_rng([SEED, 5, N, k, w_i])",
     "rng = np.random.default_rng([SEED, 5, N, k + 1, w_i])", "the repetitions' streams not the registered ones"),
    ("stage17_partb.py", "test_partb_item1_one_repetition", 'idx = rng.choice(S["M"], N, replace=False)',
     'idx = rng.choice(S["M"], N, replace=True)', "the random way drawing with repeats"),
    ("stage17_partb.py", "test_partb_item1_one_repetition", 'w_i = WAYS.index("optimal" if way == "tail" else way)',
     "w_i = WAYS.index(way)", "the tail fit made on a sample of its own"),
    ("stage17_partb.py", "test_partb_item1_one_repetition", 'MF.algorithm1(S["X"], N, r, r, prop, rng, S["f_X"])',
     'MF.algorithm1(S["X"], N, 0, 0, prop, rng, S["f_X"])', "the ends not taken whole"),
    ("stage17_partb.py", "test_partb_item1_one_repetition",
     'prop = (lambda xL, xR: MF.Uniform(xL, xR)) if way == "uniform" else _optimal_of(S)', "prop = _optimal_of(S)",
     "the uniform way given the optimal proposal"),
    ("stage17_partb.py", "test_partb_item1_one_repetition", "est = MF.Modified(Ys, w, h, r, None)",
     "est = MF.Modified(Ys, w, h, r, r)", "both tails fitted where the lower alone is registered"),
    ("stage17_partb.py", "test_partb_item1_errors_and_gains", 'dq = np.array([r["q"][j] for r in R]) - S["q"][j]',
     'dq = np.array([r["q"][j] for r in R]) - float(np.quantile(S["Y"], p))',
     "the error taken against another value than the pool's own quantile"),
    ("stage17_partb.py", "test_partb_item1_errors_and_gains", '"rmse_q": float(np.sqrt(np.mean(dq ** 2)))',
     '"rmse_q": float(np.mean(np.abs(dq)))', "a mean absolute error where the root mean square belongs"),
    ("stage17_partb.py", "test_partb_item1_errors_and_gains", 'row["gain_q"] = ref["rmse_q"] / row["rmse_q"]',
     'row["gain_q"] = row["rmse_q"] / ref["rmse_q"]', "the gain inverted"),
    # Part B item 2's driver
    ("stage17_partb.py", "test_partb_item2_driver_records_and_resumes",
     '        if r["status"] in ("bracket", "zero"):\n            X.append(', '        if r["status"] != "above":\n            X.append(',
     "a failed E2 entered as a value"),
    ("stage17_partb.py", "test_partb_item2_driver_records_and_resumes", "    if missing:\n        raise RuntimeError(",
     "    if False:\n        raise RuntimeError(", "the item started before the population is complete"),
    ("stage17_partb.py", "test_partb_item2_driver_records_and_resumes",
     'done = {rec["j"]: rec for rec in RUN.read_lines(path)}', "done = {}", "a search made again on a restart"),
    ("stage17_partb.py", "test_partb_item2_driver_records_and_resumes",
     '        if rec["status"] not in ("bracket", "zero"):\n            raise _Stop(j, rec)',
     '        if rec["status"] == "above":\n            raise _Stop(j, rec)', "a failed EX entered as a value"),
    ("stage17_partb.py", "test_partb_item2_driver_records_and_resumes", "np.random.default_rng([SEED, 4]))",
     "np.random.default_rng([SEED, 5]))", "the algorithm's stream not the registered one"),
    ("stage17_partb.py", "test_partb_item2_score", '"interval_J": [float(ps[l - 1]), float(ps[u - 1])],',
     '"interval_J": [float(np.sort(y)[l - 1]), float(np.sort(y)[u - 1])],',
     "the interval's ends taken from the estimate's sample rather than the pool"),
    ("stage17_partb.py", "test_partb_item2_score", '"inside": bool(ps[l - 1] <= q <= ps[u - 1])',
     '"inside": bool(ps[l - 1] < q < ps[u - 1])', "an end equal to the estimate counted outside"),
    ("stage17_partb.py", "test_partb_item2_score", "        q = float(MF.quantile_of(est.cdf, p, lo, hi))",
     "        q = float(MF.quantile_of(lambda v: MF.kde_cdf(v, y, w, h), p, lo, hi))",
     "the kernel estimate scored where the lower tail fit is registered"),
    # Part A's statistics
    ("stage17_parta.py", "test_parta_distribution_and_bounds", 'ENTER = ("bracket", "zero", "above")',
     'ENTER = ("bracket", "zero")', "an above left out of the denominator"),
    ("stage17_parta.py", "test_parta_distribution_and_bounds", 'ENTER = ("bracket", "zero", "above")',
     'ENTER = ("bracket", "zero", "above", "failed")', "a failed search counted"),
    ("stage17_parta.py", "test_parta_distribution_and_bounds", 'v[st == "zero"] = 0.0', 'v[st == "zero"] = np.nan',
     "a zero entered as missing"),
    ("stage17_parta.py", "test_parta_distribution_and_bounds", "return F, below / n_all, (below + n_fail) / n_all",
     "return F, (below + n_fail) / n_all, below / n_all", "the bounds swapped"),
    ("stage17_parta.py", "test_parta_order_statistics_with_aboves", 'v[st == "above"] = np.inf',
     'v[st == "above"] = np.nan', "an above entered as missing"),
    ("stage17_parta.py", "test_parta_order_statistics_with_aboves", "keep = ~np.isnan(a) & ~np.isnan(b)",
     "keep = ~np.isnan(b)", "a draw with a failed search kept"),
    ("stage17_parta.py", "test_parta_order_statistics_with_aboves", "return float(np.mean(x > y)), int(x.size)",
     "return float(np.mean(x >= y)), int(x.size)", "EX above E2 counted with >="),
    ("stage17_parta.py", "test_parta_order_statistics_with_aboves",
     'return float(v[o][int(np.searchsorted(S, p - 1e-12, side="left"))])', "return float(np.interp(p, S, v[o]))",
     "the weighted quantile as an interpolation"),
]


def copy_tree():
    """A tree in which every module imports the copy: <tmp>/src holds a copy of each file of FILES and a link to every
    other module of src/, and every other top-level entry of the repository (results, inputs, external, ...) is linked
    beside it, so that each module's paths, all relative to its own file, read what the original's read. Links rather
    than the real src/ on the path, because the archive's modules put their own directory first on the path when they
    are imported, which would put the originals of FILES in front of the copies (found when the first run of this
    check let every defect of stage17_run.py and stage17_a0.py survive). numba's compiled kernels are copied into the
    copy's __pycache__, so that a copy does not compile them again; numba checks each against its source's time and
    size, which a link shares, and compiles afresh where they do not match."""
    root = tempfile.mkdtemp(prefix="stage17_mut_")
    d = os.path.join(root, "src")
    os.mkdir(d)
    for f in sorted(os.listdir(HERE)):
        if not f.endswith(".py"):
            continue
        if f in FILES:
            shutil.copy(os.path.join(HERE, f), d)
        else:
            os.symlink(os.path.join(HERE, f), os.path.join(d, f))
    cache = os.path.join(HERE, "__pycache__")
    if os.path.isdir(cache):
        os.mkdir(os.path.join(d, "__pycache__"))
        for f in os.listdir(cache):
            if f.endswith((".nbi", ".nbc")):
                shutil.copy(os.path.join(cache, f), os.path.join(d, "__pycache__"))
    for name in sorted(os.listdir(ROOT)):
        if name not in SKIP_TOP:
            os.symlink(os.path.join(ROOT, name), os.path.join(root, name))
    return root, d


def run_test(d, test):
    code = "import sys; sys.path.insert(0, %r); import test_stage17 as T; T.%s()" % (d, test)
    p = subprocess.run([sys.executable, "-c", code], cwd=d, capture_output=True, text=True, timeout=900)
    last = (p.stderr.strip().splitlines() or [""])[-1]
    return p.returncode, last


def main():
    base_root, base = copy_tree()
    tests = sorted({m[1] for m in MUTATIONS})
    baseline = {}
    for t in tests:
        rc, last = run_test(base, t)
        baseline[t] = rc
        if rc != 0:
            print("BASELINE FAILS", t, last)
    rows = []
    for mod, test, old, new, what in MUTATIONS:
        root, d = copy_tree()
        src = open(os.path.join(d, mod)).read()
        n_occ = src.count(old)
        if n_occ != 1:
            rows.append({"defect": what, "test": test, "made": False, "occurrences": n_occ, "caught": None})
            print("NOT MADE (%d occurrences): %s" % (n_occ, what))
            shutil.rmtree(root, ignore_errors=True)
            continue
        open(os.path.join(d, mod), "w").write(src.replace(old, new))
        rc, last = run_test(d, test)
        caught = rc != 0
        rows.append({"defect": what, "test": test, "made": True, "caught": caught, "failure": last[:300]})
        print("%-8s %-55s %s" % ("caught" if caught else "SURVIVED", what, last[:90]))
        shutil.rmtree(root, ignore_errors=True)
    shutil.rmtree(base_root, ignore_errors=True)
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
