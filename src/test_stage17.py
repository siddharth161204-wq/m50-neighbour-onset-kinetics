"""Stage 17 tests (Part A0.2 and A0.3), run before the predictions: the multifidelity estimator of Kim, O'Connor,
Pipiras and Sapsis (src/stage17_mf.py) on cases whose answers are worked out by hand, and the variance-share estimator
(src/stage17_shares.py) on a function whose shares are known. Each test says in its docstring which defect it is there
to catch; src/stage17_mutations.py makes each of those defects in a copy of the code and records that the test fails.

Run: python3 src/test_stage17.py   (or with pytest)
"""
import math
import os
import sys

import numpy as np
from scipy import special

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_mf as MF                  # noqa: E402
import stage17_authors_run as AR         # noqa: E402

PASSED = []


def ok(name):
    PASSED.append(name)
    print("ok", name, flush=True)


def close(a, b, tol):
    return abs(a - b) <= tol


def phi_std(x):
    x = np.asarray(x, dtype=float)
    return np.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


# ------------------------------------------------------------------------------------------------ kernel estimate
def test_kde_hand_value():
    """Eq. (3.6) at one point worked by hand: Y = (0, 1), w = (1, 3), h = 0.5, y = 0.5. The weights normalised to sum
    to N are (0.5, 1.5); both kernels sit one bandwidth away, so the value is 2 phi(1) / (h N) = 0.48394144903828673.
    Catches: weights not normalised, the bandwidth missing from the kernel's scale, N missing from the denominator."""
    v = MF.kde_pdf([0.5], [0.0, 1.0], [1.0, 3.0], 0.5)[0]
    assert close(v, 0.48394144903828673, 1e-15), v
    # asymmetric point: y = 0.25, kernels at u = 0.5 and u = -1.5, normalised weights 0.5 and 1.5
    v2 = MF.kde_pdf([0.25], [0.0, 1.0], [1.0, 3.0], 0.5)[0]
    want = (0.5 * math.exp(-0.125) + 1.5 * math.exp(-1.125)) / math.sqrt(2 * math.pi) / (0.5 * 2)
    assert close(v2, want, 1e-15), (v2, want)
    ok("kernel estimate, eq. (3.6), against a value worked by hand")


def test_kde_cdf_hand_value_and_derivative():
    """The integral of eq. (3.6): at y = 0.5 for the case above, (1/2)(0.5 Phi(1) + 1.5 Phi(-1)) = 0.32932762696572854;
    and its derivative is the density. Catches: the erfc argument without the sqrt(2), weights left unnormalised."""
    v = MF.kde_cdf([0.5], [0.0, 1.0], [1.0, 3.0], 0.5)[0]
    assert close(v, 0.32932762696572854, 1e-15), v
    Y = np.array([-1.0, 0.3, 2.0, 2.2]); w = np.array([0.2, 1.0, 3.0, 0.7])
    for y0 in (-1.5, 0.0, 1.1, 2.1, 3.0):
        d = (MF.kde_cdf([y0 + 1e-5], Y, w, 0.4)[0] - MF.kde_cdf([y0 - 1e-5], Y, w, 0.4)[0]) / 2e-5
        assert close(d, MF.kde_pdf([y0], Y, w, 0.4)[0], 1e-8), (y0, d)
    assert close(MF.kde_cdf([60.0], Y, w, 0.4)[0], 1.0, 1e-15)
    ok("distribution function of the kernel estimate, by hand and by its derivative")


def test_weighted_ecdf_steps():
    """Y = (3, 1, 2), w = (1, 1, 2): sorted values 1, 2, 3 carry 1/4, 1/2, 1/4. Catches: counting strictly below
    (side='left'), weights not carried with the sort."""
    F = MF.weighted_ecdf([0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 9.0], [3.0, 1.0, 2.0], [1.0, 1.0, 2.0])
    want = [0.0, 0.25, 0.25, 0.75, 0.75, 1.0, 1.0]
    assert np.allclose(F, want, atol=1e-15, rtol=0), F
    ok("weighted empirical distribution function")


# ------------------------------------------------------------------------------------------------ weights (3.8)
def test_weights_38_hand():
    """Eq. (3.8) for N = 10 with r_L = 2, r_R = 3: c_L = 0.2, c_R = 0.3, c_0 = 0.5; with P(X <= x_L) = 0.004,
    P(X >= x_R) = 0.003, f_X = 0.2 and p_X = 0.5 in the middle, the weights are 0.004/0.2 = 0.02 on the left, 0.003/0.3
    = 0.01 on the right and 0.2/(0.5 x 0.5) = 0.8 in the middle. Catches: c_0 left out, the left and right shares
    swapped, the tail weight taken as P rather than P/c."""
    lab = np.array(["L", "L", "0", "0", "0", "0", "0", "R", "R", "R"])
    x = np.linspace(0.0, 1.0, 10)
    w = MF.weights_38(x, lab, lambda v: np.full(np.size(v), 0.2), lambda v: np.full(np.size(v), 0.5), 0.004, 0.003)
    assert np.allclose(w, [0.02, 0.02, 0.8, 0.8, 0.8, 0.8, 0.8, 0.01, 0.01, 0.01], atol=1e-15, rtol=0), w
    # unequal tails: r_L = 1, r_R = 4, P_L = 0.001, P_R = 0.004: 0.001/0.1 = 0.01 and 0.004/0.4 = 0.01; c_0 = 0.5
    lab2 = np.array(["L", "0", "0", "0", "0", "0", "R", "R", "R", "R"])
    w2 = MF.weights_38(x, lab2, lambda v: np.full(np.size(v), 0.3), lambda v: np.full(np.size(v), 0.6), 0.001, 0.004)
    assert np.allclose(w2, [0.01] + [1.0] * 5 + [0.01] * 4, atol=1e-15, rtol=0), w2
    ok("weights of eq. (3.8), worked by hand")


def test_weights_equal_the_authors_up_to_c0():
    """The authors' R code (sampler.R, IS_sampler) gives the tails (n - 2r)/r x r/N0 and the middle f_X/p_X; for the
    paper's m3 design (N = 150, r = 25, N0 = 10^6) the tail weight in their saved results
    (figures/mexp-homoN6_homo_noise6.rds, dataUsed) is 1e-4. Eq. (3.8) gives (25/10^6)/(25/150) = 1.5e-4 and the
    middle f_X/(c_0 p_X); both are the R code's times 1/c_0 = 150/100, a common factor that eq. (3.6)'s normalisation
    removes. Catches: a weight that differs from the authors' by more than a common factor."""
    lab = np.array(["L"] * 25 + ["0"] * 100 + ["R"] * 25)
    x = np.linspace(1.0, 9.0, 150)
    xL, xR = 1.0, 9.0
    w = MF.weights_38(x, lab, phi_std, MF.Uniform(xL, xR).pdf, 25 / 1e6, 25 / 1e6)
    c0 = 100 / 150
    assert close(w[0], 1.5e-4, 1e-18) and close(w[-1], 1.5e-4, 1e-18), (w[0], w[-1])
    assert close(w[0] * c0, 1e-4, 1e-18), w[0] * c0
    mid = x[25:125]
    assert np.allclose(w[25:125] * c0, phi_std(mid) * (xR - xL), rtol=1e-14, atol=0)
    ok("weights equal the authors' up to the common factor c_0")


# ------------------------------------------------------------------------------------------------ proposals
def test_uniform_proposal():
    """Uniform on (2, 6): density 0.25 inside, 0 outside; draws inside. Catches: density 1/x_R."""
    p = MF.Uniform(2.0, 6.0)
    assert np.allclose(p.pdf([1.9, 2.0, 4.0, 6.0, 6.1]), [0.0, 0.25, 0.25, 0.25, 0.0], atol=1e-15, rtol=0)
    d = p.sample(np.random.default_rng(1), 1000)
    assert d.min() >= 2.0 and d.max() <= 6.0
    ok("uniform proposal")


def test_monotone_optimal_pdf_and_draws():
    """Eq. (3.18) for m(x) = x^2 on (1, 3): p_X(x) = 2x/(9 - 1) = x/4, so p_X(2) = 0.5 and the mean of the draws is
    the integral of x^2/4 over (1, 3), 26/12; their variance is 5 - (26/12)^2 = 0.3056, so with 200,000 draws the
    standard error of the mean is 0.00124 and the tolerance below is five of them. Catches: draws from the uniform
    (mean 2), the density not normalised by m(x_R) - m(x_L)."""
    p = MF.MonotoneOptimal(lambda x: np.asarray(x) ** 2, lambda x: 2 * np.asarray(x), lambda y: np.sqrt(y), 1.0, 3.0)
    assert np.allclose(p.pdf([1.0, 2.0, 3.0, 3.5]), [0.25, 0.5, 0.75, 0.0], atol=1e-15, rtol=0)
    d = p.sample(np.random.default_rng(2), 200000)
    assert d.min() >= 1.0 and d.max() <= 3.0
    assert close(d.mean(), 26 / 12, 0.0062), d.mean()
    ok("the optimal proposal for a known increasing m, eq. (3.18)")


def test_on_grid_linear_density():
    """A proposal proportional to x on (0, 2): density x/2 (exact on the grid, the trapezoid rule being exact for a
    straight line); the draws' distribution function is x^2/4, so a quarter of them fall below 1 and their mean is
    4/3 (standard errors 0.00097 and 0.00105 with 200,000 draws; tolerances five of them). Catches: an inverse
    transform that treats the density as constant within a cell, or that forgets the cell's starting mass."""
    p = MF.OnGrid(lambda x: np.asarray(x, dtype=float), 0.0, 2.0, n_grid=11)
    assert np.allclose(p.pdf([0.0, 0.5, 1.0, 1.7, 2.0, 2.5]), [0.0, 0.25, 0.5, 0.85, 1.0, 0.0], atol=1e-12, rtol=0)
    d = p.sample(np.random.default_rng(3), 200000)
    assert close((d < 1.0).mean(), 0.25, 0.0049), (d < 1.0).mean()
    assert close(d.mean(), 4 / 3, 0.0053), d.mean()
    assert close((d < 0.3).mean(), 0.0225, 0.0017), (d < 0.3).mean()      # inside one cell: x^2/4 at 0.3
    ok("tabulated proposal and its exact sampler")


def test_piecewise_constant():
    """Heights 2 on (0, 1) and 1 on (1, 3): masses 2 and 2, so the density is 0.5 then 0.25, half the draws fall
    below 1, and the mean is 0.5 x 0.5 + 0.25 x (9 - 1)/2 = 1.25. Catches: heights not weighted by interval widths."""
    p = MF.PiecewiseConstant([0.0, 1.0, 3.0], [2.0, 1.0])
    assert np.allclose(p.pdf([0.5, 2.0, 3.5]), [0.5, 0.25, 0.0], atol=1e-15, rtol=0)
    d = p.sample(np.random.default_rng(4), 200000)
    assert close((d < 1.0).mean(), 0.5, 0.0056), (d < 1.0).mean()
    assert close(d.mean(), 1.25, 0.0045), d.mean()
    ok("piecewise constant proposal")


def test_optimal_linear_is_uniform():
    """Example 3.1: for a linear m the optimal proposal of eq. (3.25) is uniform. For m(x) = 3x + 1 and a standard
    normal f_X, f_Ytilde(m(x)) = f_X(x)/3, so f_X(x)/f_Ytilde(m(x)) = 3 everywhere. Catches: the Jacobian 1/|m'| left
    out of eq. (3.22)."""
    un, m = MF.optimal_unnorm(phi_std, [(-10.0, 10.0, -29.0, 31.0)])
    xs = np.array([-2.0, -0.4, 0.0, 0.3, 1.7])
    assert np.allclose(un(xs), 3.0, rtol=1e-12, atol=0), un(xs)
    assert np.allclose(m(xs), 3 * xs + 1, rtol=0, atol=1e-12)
    ok("optimal proposal for a linear m is uniform, Example 3.1")


def test_optimal_two_branches():
    """Eq. (3.22) with two monotone pieces: m(x) = |x| on (-1, 2) and f_X = 1/3 there. A y in (0, 1) has two
    preimages, so f_Ytilde = 2/3 and eq. (3.25) gives (1/3)/(2/3) = 0.5 for |x| < 1; a y in (1, 2) has one, giving
    1. Catches: only the piece holding x counted in f_Ytilde (would give 1 everywhere)."""
    fX = lambda x: np.where((np.asarray(x) >= -1) & (np.asarray(x) <= 2), 1 / 3, 0.0)
    un, m = MF.optimal_unnorm(fX, [(-1.0, 0.0, 1.0, 0.0), (0.0, 2.0, 0.0, 2.0)])
    assert np.allclose(un([-0.5, -0.2, 0.5, 0.9]), 0.5, rtol=1e-12, atol=0), un([-0.5, -0.2, 0.5, 0.9])
    assert np.allclose(un([1.2, 1.5, 1.9]), 1.0, rtol=1e-12, atol=0), un([1.2, 1.5, 1.9])
    ok("optimal proposal for a two-branch m, eqs. (3.22) and (3.25)")


# ------------------------------------------------------------------------------------------------ PLR
def _fit(knots, values):
    kn = np.array(knots, dtype=float); v = np.array(values, dtype=float)
    return {"knots": kn, "values": v, "slopes": np.diff(v) / np.diff(kn)}


def test_plr_eval_and_extension():
    """A fitted line with knots 0, 1, 2 and values 0, 1, 0: 0.5 at 0.5 and at 1.5; carried to (-1, 3) by extending
    its end segments it is -1 at -1 and -1 at 3. Catches: an extension that holds the end value flat."""
    f = _fit([0, 1, 2], [0, 1, 0])
    assert np.allclose(MF.plr_eval(f, [0.5, 1.5]), [0.5, 0.5], atol=1e-15, rtol=0)
    pcs = MF.plr_extended(f, -1.0, 3.0)
    assert np.allclose(pcs, [(-1.0, 1.0, -1.0, 1.0), (1.0, 3.0, 1.0, -1.0)], atol=1e-15, rtol=0), pcs
    ok("piecewise linear fit evaluated and extended")


def test_plr_proposal_monotone_and_not():
    """A monotone fit with slopes 2 on (0, 1) and 0.5 on (1, 3) gives a proposal proportional to the slopes (eq.
    3.18): masses 2 and 1, densities 2/3 and 1/6. A V-shaped fit (slopes -1 then 1, knots -1, 0, 2) with f_X = 1/3
    gives eq. (3.25)'s 0.5 on (-1, 1) and 1 on (1, 2), normalised by their mass 2: 0.25 and 0.5. Catches: the monotone
    shortcut applied to a fit that is not monotone, or slopes not taken in magnitude."""
    p = MF.plr_proposal(_fit([0, 1, 3], [0, 2, 3]), phi_std, 0.0, 3.0)
    assert np.allclose(p.pdf([0.5, 2.0]), [2 / 3, 1 / 6], atol=1e-12, rtol=0), p.pdf([0.5, 2.0])
    pdec = MF.plr_proposal(_fit([0, 1, 3], [3, 1, 0]), phi_std, 0.0, 3.0)
    assert np.allclose(pdec.pdf([0.5, 2.0]), [2 / 3, 1 / 6], atol=1e-12, rtol=0), pdec.pdf([0.5, 2.0])
    fX = lambda x: np.where((np.asarray(x) >= -1) & (np.asarray(x) <= 2), 1 / 3, 0.0)
    q = MF.plr_proposal(_fit([-1, 0, 2], [1, 0, 2]), fX, -1.0, 2.0)
    assert np.allclose(q.pdf([-0.5, 0.5, 1.5]), [0.25, 0.25, 0.5], atol=2e-3, rtol=0), q.pdf([-0.5, 0.5, 1.5])
    ok("estimated optimal proposal from a piecewise linear fit")


def test_fit_plr_kink_and_line():
    """Continuous piecewise linear regression with the number of breakpoints chosen by AIC (Section 5.2, through the
    port of segmented). Data: a line of slope 2 that turns to slope -1 at x = 2.2 (away from segmented's start at the
    middle of the range), at 200 points with noise of standard deviation 0.05. AIC keeps one breakpoint, within 0.1 of
    2.2, at the least-squares optimum found by brute force over a
    grid of step 0.001 (within 0.002), and the fit is within 0.05 of the truth. On a straight line with the same noise,
    whatever number AIC keeps (segmented's AIC often keeps spurious ones, as it does in the authors' runs), the fit stays
    within 0.1 of the line, every breakpoint lies inside the 5 % and 95 % quantiles of x with at least 2 values before
    it, and the fit depends on the data alone. Catches: the AIC penalty dropped (keeps the most breakpoints), the
    hinge columns or Muggeo's update wrong (misses the optimum), breakpoints let out of segmented's limits."""
    rng = np.random.default_rng(17)
    x = np.linspace(0.0, 6.0, 200)
    truth = np.where(x <= 2.2, 1 + 2 * x, 5.4 - (x - 2.2))
    y = truth + 0.05 * rng.standard_normal(x.size)
    fit = MF.fit_plr(x, y)
    assert fit["k"] == 1, fit["k"]
    assert abs(fit["psi"][0] - 2.2) < 0.1, fit["psi"]
    grid = np.arange(np.quantile(x, 0.05), np.quantile(x, 0.95), 0.001)
    rss = [np.linalg.lstsq(np.column_stack([np.ones_like(x), x, np.maximum(x - g, 0)]), y, rcond=None)[1][0]
           for g in grid]
    assert abs(fit["psi"][0] - grid[int(np.argmin(rss))]) < 0.002, (fit["psi"], grid[int(np.argmin(rss))])
    assert np.max(np.abs(MF.plr_eval(fit, x) - truth)) < 0.05
    assert not fit["monotone"]
    y2 = 1 + 2 * x + 0.05 * rng.standard_normal(x.size)
    line = MF.fit_plr(x, y2)
    assert np.max(np.abs(MF.plr_eval(line, x) - (1 + 2 * x))) < 0.1
    q05, q95 = np.quantile(x, [0.05, 0.95])
    prev = -np.inf
    for p_ in line["psi"]:
        assert q05 <= p_ <= q95, (p_, q05, q95)
        assert ((x > prev) & (x <= p_)).sum() >= 2
        prev = p_
    again = MF.fit_plr(x, y2, rng=np.random.default_rng(99))
    assert again["k"] == line["k"] and np.allclose(again["psi"], line["psi"], rtol=0, atol=0)
    ok("piecewise linear regression with AIC (segmented's algorithm)")


def test_segmented_limits_breakpoints():
    """segmented keeps breakpoints inside the alpha and 1 - alpha quantiles of x, alpha = max(0.05, 1/n). A kink at
    x = 5.85, beyond the 95 % quantile (5.7) of 200 points on (0, 6), cannot be reached: every breakpoint kept lies at
    or below 5.7. Catches: the limits dropped (the breakpoint would go to 5.85)."""
    rng = np.random.default_rng(23)
    x = np.linspace(0.0, 6.0, 200)
    truth = np.where(x <= 5.85, 1 + 2 * x, 12.7 - 10 * (x - 5.85))
    fit = MF.fit_plr(x, truth + 0.05 * rng.standard_normal(x.size))
    q95 = np.quantile(x, 0.95)
    assert fit["k"] >= 1 and max(fit["psi"]) <= q95 + 1e-12, (fit["k"], fit["psi"], q95)
    ok("segmented's limits on breakpoints")


def test_segmented_seed_rule():
    """segmented seeds its resampling from the first five non-zero digits of mean(y) as R prints it: 13.8045741860671
    gives 13845 and -0.0123 gives -123 (R: paste(-0.0123) is "-0.0123"; dropping the point and the zeros leaves
    "-123"). Catches: zeros kept, the sign lost."""
    assert MF._r_seed(np.array([13.8045741860671])) == 13845
    assert MF._r_seed(np.array([-0.0123])) == -123
    ok("segmented's seed from the data")


# ------------------------------------------------------------------------------------------------ the finite pool
def test_pool_nearest_without_replacement():
    """X0 = (5, 1, 3, 2, 4). The tails r_L = r_R = 1 take 1 (index 1) and 5 (index 0), x_L = 1, x_R = 5. Nearest to
    2.4 is 2 (index 3); asked again, 2 and 1 are taken, so 3 (index 2); then only 4 (index 4) is left; then nothing.
    A tie (X0 = (1, 3), x = 2) goes to the smaller value. Catches: a value picked twice, ties sent to the larger."""
    P = MF.Pool([5.0, 1.0, 3.0, 2.0, 4.0])
    L, R, xL, xR = P.tails(1, 1)
    assert (L, R, xL, xR) == ([1], [0], 1.0, 5.0), (L, R, xL, xR)
    assert P.nearest(2.4) == 3
    assert P.nearest(2.4) == 2
    assert P.nearest(2.5) == 4
    assert P.nearest(2.5) is None
    Q = MF.Pool([1.0, 3.0])
    assert Q.nearest(2.0) == 0
    ok("nearest untaken neighbour in the pool")


def test_algorithm1_tails_and_weights():
    """Algorithm 1 on a pool of 1,000 standard normal values with N = 30 and r_L = r_R = 5: 30 distinct values, the 5
    smallest and 5 largest among them, tail weights (5/1000)/(5/30) = 0.03, and for the uniform proposal middle weights
    f_X(x)(x_R - x_L)/c_0 with c_0 = 20/30 and x_L, x_R the 5th smallest and 5th largest. Catches: tails not whole,
    a pool value used twice, the tail probability taken from the true f_X rather than the pool's fractions."""
    X0 = np.random.default_rng(3).normal(0.0, 1.0, 1000)
    idx, lab, x, w, prop, xL, xR = MF.algorithm1(X0, 30, 5, 5, MF.Uniform, np.random.default_rng(9), phi_std)
    s = np.sort(X0)
    assert len(set(idx.tolist())) == 30 and idx.size == 30
    o = np.argsort(X0)
    assert set(o[:5].tolist()) <= set(idx.tolist()) and set(o[-5:].tolist()) <= set(idx.tolist())
    assert xL == s[4] and xR == s[995]
    assert (lab == "L").sum() == 5 and (lab == "R").sum() == 5 and (lab == "0").sum() == 20
    assert np.allclose(w[lab != "0"], 0.03, rtol=1e-14, atol=0), w[lab != "0"]
    xm = x[lab == "0"]
    assert np.all((xm >= xL) & (xm <= xR))
    assert np.allclose(w[lab == "0"], phi_std(xm) * (xR - xL) / (20 / 30), rtol=1e-12, atol=0)
    ok("Algorithm 1 on a finite pool")


def test_algorithm2_initial_excluded_and_runs_counted():
    """Algorithm 2 on a pool of 2,000 standard normal values with a noise-free linear high-fidelity value 2x + 1,
    N = 20, r = 3, n0 = 5: the 5 initial values are not among the 20 the estimate uses, the user pays for 25
    high-fidelity values, tails weigh (3/2000)/(3/20) = 0.01, and since m is linear the estimated proposal is uniform
    (Example 3.1) so the middle weights are f_X(x)(x_R - x_L)/c_0 with c_0 = 14/20. Catches: the initial values left
    in the estimate, a high-fidelity value asked for twice counted as two runs, the wrong proposal density in the
    weight."""
    X0 = np.random.default_rng(5).normal(0.0, 1.0, 2000)
    asked = []

    def y_of(i):
        asked.append(int(i))
        return 2.0 * X0[i] + 1.0
    idx, lab, x, y, w, init, fit, xL, xR = MF.algorithm2_pool(X0, 20, 3, 3, 5, phi_std, y_of,
                                                              np.random.default_rng(6))
    assert idx.size == 20 and len(set(idx.tolist())) == 20
    assert init.size == 5 and not (set(init.tolist()) & set(idx.tolist()))
    assert len(set(asked)) == 25, len(set(asked))
    assert np.allclose(y, 2 * X0[idx] + 1, rtol=0, atol=1e-12)
    assert (lab == "L").sum() == 3 and (lab == "R").sum() == 3
    assert np.allclose(w[lab != "0"], 0.01, rtol=1e-12, atol=0)
    xm = x[lab == "0"]
    assert np.allclose(w[lab == "0"], phi_std(xm) * (xR - xL) / (14 / 20), rtol=1e-8, atol=0)
    ok("Algorithm 2 on a finite pool")


# ------------------------------------------------------------------------------------------------ GPD
def test_gpd_fit_stays_where_the_likelihood_has_a_maximum():
    """Six exceedances of u = 0 with unequal weights, z = (1.927, 3.569, 4.105, 6.105, 8.255, 9.798) and w = (1.289,
    1.348, 1.418, 0.471, 0.993, 0.631), for which the weighted likelihood has no maximum over all of (sigma, xi): for
    xi < -1 the factor 1/xi + 1 lies in (0, 1), so (1/xi + 1) sum(w log(1 + xi z/sigma)) runs to minus infinity as the
    generalized Pareto end point -sigma/xi comes down to the largest exceedance, and the negative log-likelihood with
    it. The fit must stay in xi > -1, where the maximum exists, return a finite objective, and be no worse there than
    the best point of a grid over the region. Catches: a fit that leaves xi > -1 (unrepaired it returns xi = -1.468
    with its end point exactly at 9.798, where its own objective is -infinity in the limit)."""
    z = np.array([1.927, 3.569, 4.105, 6.105, 8.255, 9.798])
    w = np.array([1.289, 1.348, 1.418, 0.471, 0.993, 0.631])
    v = np.concatenate([[0.0], z]); ww = np.concatenate([[1.0], w])
    xi, sigma, nex, conv = MF.gpd_fit_weighted(v, ww, 0.0)
    assert nex == 6 and conv, (nex, conv)
    assert xi > -1.0, xi
    f = MF.gpd_nll_weighted((sigma, xi), z, w)
    assert np.isfinite(f), (sigma, xi, f)
    best = min(MF.gpd_nll_weighted((ss, xx), z, w)
               for ss in np.linspace(0.05, 60.0, 400) for xx in np.linspace(-0.999, 2.0, 400))
    assert f <= best + 1e-6, (f, best)
    # here the maximum sits against the boundary, where the tail is uniform on (0, max z) and the objective is
    # log(max z) sum(w) = log(9.798) x 6.15 = 14.035395648646563
    d = MF.gpd_fit_weighted(v, ww, 0.0, detail=True)
    assert d["at_boundary"] and close(d["sigma"], 9.798, 1e-3) and close(d["nll"], 14.035395648646563, 1e-6), d
    assert (d["xi"], d["sigma"], d["n_exceed"], d["converged"]) == (xi, sigma, nex, conv)
    # and a sample from a long tail is nowhere near the boundary
    zl = np.array([0.4, 0.9, 1.6, 2.1, 3.8, 7.5, 14.0, 31.0])
    dl = MF.gpd_fit_weighted(np.concatenate([[0.0], zl]), np.ones(zl.size + 1), 0.0, detail=True)
    assert dl["xi"] > 0 and not dl["at_boundary"], dl
    ok("the generalized Pareto fit stays where the likelihood has a maximum")


def test_gpd_hand_values():
    """Generalized Pareto with xi = 0.5, sigma = 2 at t = 2: 1 + xi t/sigma = 1.5, survival 1.5^-2 = 0.4444, density
    1.5^-3/2 = 0.14815; xi = 0: exp(-1) and exp(-1)/2; xi = -0.5, sigma = 1 ends at 2, so t = 3 has survival and
    density 0. Catches: the exponent -1/xi - 1 of the density written as -1/xi."""
    assert close(MF.gpd_sf(2.0, 0.5, 2.0), 0.4444444444444444, 1e-15)
    assert close(MF.gpd_pdf(2.0, 0.5, 2.0), 0.14814814814814814, 1e-15)
    assert close(MF.gpd_sf(2.0, 0.0, 2.0), 0.36787944117144233, 1e-15)
    assert close(MF.gpd_pdf(2.0, 0.0, 2.0), 0.18393972058572117, 1e-15)
    assert MF.gpd_sf(3.0, -0.5, 1.0) == 0.0 and MF.gpd_pdf(3.0, -0.5, 1.0) == 0.0
    ok("generalized Pareto survival and density")


def _gpd_draws(rng, n, xi, sigma):
    u = rng.uniform(0.0, 1.0, n)
    return sigma / xi * ((1.0 - u) ** (-xi) - 1.0)


def test_gpd_fit_recovers_and_uses_weights():
    """Weighted maximum likelihood (Section 4): 20,000 generalized Pareto exceedances with xi = 0.2 and sigma = 1.5 above
    u = 10 give xi within 0.04 and sigma within 0.08 (about five standard errors). Two samples, one with xi = 0.3 and
    one with xi = -0.2, fitted with the second weighted 1e-9, give the first's fit; unweighted they give something
    else. Catches: the weights ignored in the likelihood, the threshold not subtracted."""
    rng = np.random.default_rng(11)
    v = 10.0 + _gpd_draws(rng, 20000, 0.2, 1.5)
    xi, sg, n, conv = MF.gpd_fit_weighted(v, np.ones(v.size), 10.0)
    assert conv and n == 20000 and close(xi, 0.2, 0.04) and close(sg, 1.5, 0.08), (xi, sg, n, conv)
    a = _gpd_draws(rng, 3000, 0.3, 1.0); b = _gpd_draws(rng, 3000, -0.2, 1.0)
    both = np.concatenate([a, b])
    wa = np.concatenate([np.ones(a.size), np.full(b.size, 1e-9)])
    xa, sa, _, _ = MF.gpd_fit_weighted(a, np.ones(a.size), 0.0)
    xw, sw, _, _ = MF.gpd_fit_weighted(both, wa, 0.0)
    xu, su, _, _ = MF.gpd_fit_weighted(both, np.ones(both.size), 0.0)
    assert close(xw, xa, 2e-4) and close(sw, sa, 2e-4), (xw, xa, sw, sa)
    assert abs(xu - xa) > 0.05, (xu, xa)
    ok("weighted generalized Pareto fit")


# ------------------------------------------------------------------------------------------------ eq. (4.1)
def test_modified_tail_rule_and_scale():
    """Eq. (4.3)'s tail shares on 4,000 standard normal values (no ties), rr = 25: the authors' rule counts the 24
    values strictly beyond each threshold (24/4000 = 0.006), the paper's printed rule 25 (0.00625). Multiplying every
    weight by 2.5 changes nothing beyond the generalized Pareto fit's own stopping tolerance (1e-9 here; the fit's
    parameters agree to about 1e-8). Catches: >= where the authors' rule has >, weights not normalised in the shares
    (would move the distribution function by about 0.009)."""
    Y = np.random.default_rng(5).normal(0.0, 1.0, 4000)
    A = MF.Modified(Y, np.ones(Y.size), 0.15, 25, 25)
    P = MF.Modified(Y, np.ones(Y.size), 0.15, 25, 25, tail_rule="paper")
    assert close(A.cL, 0.006, 1e-15) and close(A.cR, 0.006, 1e-15), (A.cL, A.cR)
    assert close(P.cL, 0.00625, 1e-15) and close(P.cR, 0.00625, 1e-15), (P.cL, P.cR)
    B = MF.Modified(Y, np.full(Y.size, 2.5), 0.15, 25, 25)
    g = np.linspace(-6.0, 6.0, 241)
    assert np.allclose(A.cdf(g), B.cdf(g), rtol=0, atol=1e-9)
    s = np.sort(Y)
    assert A.yL == s[24] and A.yR == s[-25]
    ok("tail shares of eq. (4.3), authors' and printed rule")


def test_modified_distribution():
    """Eq. (4.1) renormalised on 4,000 standard normal values: the distribution function rises from below 1e-4 at -8
    to above 1 - 1e-4 at 8, is 1 (to 1e-12) at 60, where the fitted right tail (shape below 0) has ended, although its
    pieces' total mass is not 1 (here 1.00009), and below 1e-9 at -60 (the left tail's fitted shape is above 0, so it
    has not ended); it never falls, is continuous at both thresholds, and its 1 % and 99 % quantiles lie within
    0.24 (four standard errors of a 1 % quantile from 4,000 values) of -2.3263 and 2.3263; the density integrates to 1
    within 2e-3 over (-8, 8). Catches: the kernel piece's offset at y_L wrong (a jump), a tail fitted on the wrong side,
    the renormalisation missing."""
    Y = np.random.default_rng(7).normal(0.0, 1.0, 4000)
    M = MF.Modified(Y, np.ones(Y.size), 0.15, 25, 25)
    g = np.linspace(-8.0, 8.0, 16001)
    F = M.cdf(g)
    assert F[0] < 1e-4 and F[-1] > 1 - 1e-4, (F[0], F[-1])
    assert abs(M.total - 1.0) > 1e-5
    ends = M.cdf([-60.0, 60.0])
    assert M.xiR < 0 and M.xiL > 0, (M.xiR, M.xiL)
    assert abs(ends[0]) < 1e-9 and abs(ends[1] - 1.0) < 1e-12, ends
    assert np.all(np.diff(F) >= -1e-15)
    for t in (M.yL, M.yR):
        assert abs(M.cdf([t + 1e-9])[0] - M.cdf([t - 1e-9])[0]) < 1e-8
    q01 = MF.quantile_of(M.cdf, 0.01, -3.0, 3.0)
    q99 = MF.quantile_of(M.cdf, 0.99, -3.0, 3.0)
    assert close(q01, -2.3263478740408408, 0.24) and close(q99, 2.3263478740408408, 0.24), (q01, q99)
    f = M.pdf(g)
    assert close(float(np.sum(0.5 * (f[1:] + f[:-1]) * np.diff(g))), 1.0, 2e-3)
    ok("estimate with generalized Pareto tails, eq. (4.1)")


def test_quantile_of_normal():
    """The 5 % quantile of the standard normal is -1.6448536269514722; starting from the bracket (0, 1), which does
    not hold it, the search must widen to the left. Catches: a bracket widened in one direction only."""
    q = MF.quantile_of(special.ndtr, 0.05, 0.0, 1.0)
    assert close(q, -1.6448536269514722, 1e-9), q
    q2 = MF.quantile_of(special.ndtr, 0.999, -1.0, 0.0)
    assert close(q2, 3.090232306167813, 1e-9), q2
    ok("quantile by bracket and bisection")


# ------------------------------------------------------------------------------------------------ the paper's m3 case
def test_m3_true_density():
    """The m3 case's true density (Y = exp(X/2) + 6 eps, X ~ N(5, 1)) integrates to 1 less the mass of |eps| > 5 that
    the authors' integral leaves out (5.7e-7), and its mean is that of exp(X/2), exp(5/2 + 1/8) = 13.804574186067095
    (the lognormal mean), within 1e-4 relative. Catches: the Jacobian 2/y of exp(X/2) left out, the noise's scale
    wrong."""
    C = MF.M3Homoscedastic()
    y = np.linspace(-35.0, 260.0, 2951)
    f = C.f_Y(y)
    mass = float(np.sum(0.5 * (f[1:] + f[:-1]) * np.diff(y)))
    mean = float(np.sum(0.5 * (y[1:] * f[1:] + y[:-1] * f[:-1]) * np.diff(y))) / mass
    assert close(mass, 1.0 - 5.733e-7, 1e-5), mass
    assert close(mean, 13.804574186067095, 13.8 * 1e-4), mean
    ok("true density of the paper's m3 case")


def test_m3_replication_structure():
    """One replication of the authors' design (N = 150, r = 25, N0 = 10^6): uniform and optimal samples of 150 whose
    first and last 25 lie below and above all 100 middle values (the tails taken whole from the population, the middle
    drawn on (x_L, x_R)), with tail weights (25/10^6)/(25/150) = 1.5e-4 on the left and (24/10^6)/(25/150) = 1.44e-4 on
    the right (eq. 3.8 with the R code's tail probabilities), which times c_0 = 100/150 are the authors' saved 1e-4 and
    9.6e-5, and a random sample with weights all 1. Catches: the tails drawn rather than taken whole, the random sample
    weighted, the tail probabilities not the R code's."""
    C = MF.M3Homoscedastic()
    out = MF.m3_replication(C, 1)
    assert sorted(out) == ["optimal", "random", "uniform"]
    for k in ("uniform", "optimal"):
        Y, w, x = out[k]
        assert Y.size == 150 and w.size == 150 and x.size == 150
        assert x[:25].max() <= x[25:125].min() and x[-25:].min() >= x[25:125].max()
        assert np.allclose(w[:25], 1.5e-4, rtol=1e-12, atol=0) and np.allclose(w[-25:], 1.44e-4, rtol=1e-12, atol=0)
        assert np.allclose(w[:25] * 100 / 150, 1e-4, rtol=1e-12, atol=0)
        assert np.allclose(w[-25:] * 100 / 150, 9.6e-5, rtol=1e-12, atol=0)
    assert np.all(out["random"][1] == 1.0) and out["random"][0].size == 150
    ok("one replication of the paper's m3 design")


# ------------------------------------------------------------------------------------------------ the authors' run
# src/stage17_authors_run.py mirrors how the authors' saved results for the case m3 were made where that differs from
# their published code; Stage 17's estimates do not use it. The reference values below are R 4.3.3's (this machine,
# Rscript --vanilla), from a script of this stage's own that defines the objectives inline and calls optim; the
# authors' code was not run.
GPD_V = np.array([1.12, 1.35, 1.07, 2.41, 1.88, 1.02, 3.65, 1.51, 1.23, 2.07, 1.66, 4.92, 1.31, 1.09, 2.88,
                  1.44, 1.73, 1.16, 2.25, 1.98, 1.04, 3.12, 1.58, 1.27, 2.63, 0.5, 0.9, 1.0, 0.2])
GPD_W = np.array([9.6e-5] * 5 + [0.0013, 0.0067, 0.0121, 0.0031, 0.0089, 0.0004, 0.0156, 0.0072, 0.0025, 0.0110,
                                 0.0048, 0.0093, 0.0017, 0.0139, 0.0061, 0.0036, 0.0081, 0.0105, 0.0029, 0.0054,
                                 0.002, 0.003, 0.004, 0.005])


def test_r_optim_bfgs_reproduces_R_on_rosenbrock():
    """R's documented example, optim(c(-1.2, 1), fr, NULL, method = "BFGS") on Rosenbrock's function (?optim): R
    gives par (0.99980443323139745, 0.99960838062348123), value 3.8273827561079511e-08, 118 function and 38 gradient
    evaluations, convergence 0; and on exp(x1) + exp(-x1) + 10 (x2 - 1)^2 from (5, 5), where one line search turns on
    the acceptance constant, par (-6.7989210846375986e-10, 1.000000003300094), value 2, 25 and 10 evaluations. The port
    must give the same doubles and counts. Catches: the step reduction, the acceptance constant, a sign or term of the
    update, the gradient's step or its central form."""
    fr = lambda x: 100 * (x[1] - x[0] * x[0]) ** 2 + (1 - x[0]) ** 2
    par, val, fc, gc, code = AR.r_optim_bfgs(fr, np.array([-1.2, 1.0]))
    assert (fc, gc, code) == (118, 38, 0), (fc, gc, code)
    assert close(par[0], 0.99980443323139745, 1e-15) and close(par[1], 0.99960838062348123, 1e-15), par
    assert close(val, 3.8273827561079511e-08, 1e-22), val
    fe = lambda x: math.exp(x[0]) + math.exp(-x[0]) + (x[1] - 1) ** 2 * 10
    par, val, fc, gc, code = AR.r_optim_bfgs(fe, np.array([5.0, 5.0]))
    assert (fc, gc, code) == (25, 10, 0), (fc, gc, code)
    assert close(par[0], -6.7989210846375986e-10, 1e-24) and close(par[1], 1.000000003300094, 1e-15), par
    assert val == 2.0, val
    ok("R's BFGS port reproduces R on two functions")


def test_authors_objective_hand_values():
    """The authors' weighted generalized Pareto objective (nlgpd.weight with finitelik) at points worked in R: x = (1.5,
    2, 3), u = 1, w = (0.5, 1, 2), phiu = 0.3; at sigma = 2, xi = 0.25 the value is 9.6118321930656876; at xi = 0 (the
    exponential form) 9.2649199471005836; at sigma = 1, xi = -1 the point x = 2 sits on the end point, so 1e6.
    Catches: the log(phiu) term dropped, the exponent 1/xi + 1 written 1/xi, the weights left out of a sum, the
    penalty missing."""
    xu, wu = np.array([1.5, 2.0, 3.0]), np.array([0.5, 1.0, 2.0])
    assert close(AR.authors_nll([2.0, 0.25], xu, wu, 1.0, 0.3), 9.6118321930656876, 1e-13)
    assert close(AR.authors_nll([2.0, 0.0], xu, wu, 1.0, 0.3), 9.2649199471005836, 1e-13)
    assert AR.authors_nll([1.0, -1.0], xu, wu, 1.0, 0.3) == 1e6
    ok("the authors' generalized Pareto objective matches R at three points")


def test_fgpd_weight_authors_reproduces_R():
    """The authors' fit on 29 values with weights like theirs (five of 9.6e-5), u = 1: 25 values lie strictly above
    u (one equals it), phiu = 25/29; R's optim, BFGS, maxit 10000, from (sqrt(6 var)/pi, 0.1) = (0.74047637319957393,
    0.1) gives sigma 1.7840553672904456, xi -0.29472394811230407, value 0.1941995285445835, 32 and 28 evaluations. The
    port, evaluating with R's arithmetic, must give the same doubles. Catches: the variance's divisor, the start of xi,
    the threshold counted as an exceedance, phiu from the wrong counts."""
    sel = GPD_V > 1.0
    xu, wu = GPD_V[sel], GPD_W[sel]
    p0 = AR.authors_start(xu, 1.0)
    assert close(p0[0], 0.74047637319957393, 1e-15) and p0[1] == 0.1, p0
    par, val, fc, gc, code = AR.r_optim_bfgs(lambda p: AR.authors_nll(p, xu, wu, 1.0, 25 / 29), p0, maxit=10000)
    assert (fc, gc, code) == (32, 28, 0), (fc, gc, code)
    assert val == 0.1941995285445835, val
    xi, sigma, nu, conv = AR.fgpd_weight_authors(GPD_V, GPD_W, 1.0)
    assert nu == 25 and conv
    assert sigma == 1.7840553672904456 and xi == -0.29472394811230407, (sigma, xi)
    ok("the authors' generalized Pareto fit reproduces R's optim")


def test_r_arithmetic_matches_R():
    """R's sum, var and log as the mirror evaluates them, against R 4.3.3 (sprintf("%.17g")): sum(c(1e16, 1, -1e16,
    3.5, 0.1, 0.7, 1e-3, 2.25)) = 7.5510000000000002 (its long double accumulator keeps the 1; numpy's sum gives
    7.051), var(c(1, 2, 4)) = 2.3333333333333335 and var(c(0.1, ..., 1.7)) = 0.22515151515151516 (numpy's var gives
    2.333333333333333 and 0.22515151515151513), and log at four values where numpy's log differs from the C library's
    in the last place. Catches: numpy's sum, numpy's var, numpy's log."""
    assert AR.r_sum(np.array([1e16, 1, -1e16, 3.5, 0.1, 0.7, 1e-3, 2.25])) == 7.5510000000000002
    assert AR.r_var(np.array([1.0, 2.0, 4.0])) == 2.3333333333333335
    y12 = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1, 1.3, 1.7])
    assert AR.r_var(y12) == 0.22515151515151516
    lg = AR.r_log(np.array([0.818508, 2.234961, 0.957107, 1.747523]))
    assert list(lg) == [-0.20027210824192565, 0.8042237782488556, -0.043840086046704016, 0.558199356698728], lg
    ok("R's sum, var and log as the mirror evaluates them")


def test_old_tail_levels_hand_case():
    """The authors' tail level before their commit 866a476 on a sample of nine in their order (two left-tail values,
    five middle, two right-tail), x = (0, 1, 2, 3, 4, 5, 6, 7, 9), f_X(x) = 0.01 x^2, P_L = 0.01, P_R = 0.02,
    Y = (10, -3, 7, 5, 8, 1.5, -1, 2, 12), y_L = 1.5, y_R = 5: x_L = 1 and x_R = 7 (the second and the eighth x), so
    F_R = 6 (0.04 + 0.16)/5 (0.97) + 0.02 (1/2) = 0.2428 and F_L = 6 (0.36/5)(0.97) + 0.01 (1/2) = 0.42404 (values on
    a threshold do not count). Catches: x_L or x_R one place off, the thresholds counted, P_L and P_R swapped, the
    factor 1 - P_L - P_R left out, f_X taken at the wrong values."""
    x = np.array([0, 1, 2, 3, 4, 5, 6, 7, 9], dtype=float)
    Y = np.array([10, -3, 7, 5, 8, 1.5, -1, 2, 12], dtype=float)
    FL, FR = AR.old_tail_levels(x, Y, lambda t: 0.01 * np.asarray(t) ** 2, 2, 0.01, 0.02, 1.5, 5.0)
    assert close(FR, 0.2428, 1e-15) and close(FL, 0.42404, 1e-15), (FL, FR)
    ok("the authors' old tail level matches a hand case")


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    for t in TESTS:
        t()
    print("%d tests passed" % len(PASSED))
