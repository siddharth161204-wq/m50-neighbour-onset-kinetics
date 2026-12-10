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
import stage17_shares as SH             # noqa: E402
import json                              # noqa: E402
RES_DIR = os.path.join(os.path.dirname(HERE), "results")
try:
    import stage17_models as MD          # noqa: E402
except ModuleNotFoundError as _e:     # the tests of the models report it one by one
    MD = None
    _MD_ERROR = _e
import v12_model as V12                 # noqa: E402
import stage17_run as RUN               # noqa: E402
import tempfile                         # noqa: E402
import time                             # noqa: E402
import stage13_inputs as IN13           # noqa: E402
import stage15_inputs as IN15           # noqa: E402
import stage3_draws as S3D              # noqa: E402
LP15 = V12.LP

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


def test_optimal_proposal_positive_at_the_ends():
    """D208: on its last piece m(x_R) is computed as y_a + slope (x_R - x_a), which rounding can put just outside
    the piece's values; where m(x_R) is the least (or greatest) value of m, no piece then holds it, f_Ytilde(m(x_R))
    is zero and the tabulated proposal's density at x_R was zero, so that a draw at x_R had an infinite weight (Part C
    item 3's two failed repetitions). A fit with knots 0, 0.3, 0.9 and values 0, 1.1, -1.3 has that rounding at x_R =
    0.9. Catches: m not held inside its own piece's values."""
    xa, xb, ya, yb = 0.3, 0.9, 1.1, -1.3
    assert ya + (yb - ya) / (xb - xa) * (xb - xa) < yb          # the rounding this test needs
    un, m = MF.optimal_unnorm(phi_std, [(0.0, 0.3, 0.0, 1.1), (xa, xb, ya, yb)])
    assert m(np.array([0.9]))[0] == yb, m(np.array([0.9]))
    assert np.all(un(np.array([0.0, 0.45, 0.9])) > 0), un(np.array([0.0, 0.45, 0.9]))
    p = MF.plr_proposal(_fit([0.0, 0.3, 0.9], [0.0, 1.1, -1.3]), phi_std, 0.0, 0.9)
    assert isinstance(p, MF.OnGrid) and p.q[0] > 0 and p.q[-1] > 0, (p.q[0], p.q[-1])
    assert p.pdf(np.array([0.9]))[0] > 0
    ok("estimated optimal proposal positive at both ends of its range")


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


def test_plr_fit_is_least_squares_at_its_breakpoints():
    """segmented.lm (2.3-0, R/segmented.lm.R, after its check for NA coefficients) fits its final model with the hinge
    and step columns only to stop on an aliased one and to give the breakpoints' standard errors; it then takes the
    coefficients of x and of the hinges from seg.lm.fit's last fit, least squares on x and the hinges at the final
    breakpoints, sets the step coefficients to 0, and takes that fit's fitted values and residuals. So extractAIC scores
    the residual sum of squares of least squares at the breakpoints, and predict draws that fit (D209). Data: 40 points
    of a line with noise (x uniform on 0 to 10, y = x + N(0, 0.5^2), both to 2 decimals, stream 0), on which the best fit
    the restarts find is not converged at any k from 1 to 5. For every k that does not stop, the fit's coefficients and
    its sum of squares are least squares at its breakpoints, and AIC scores that sum of squares; the fit AIC keeps has
    its values at the knots and its residual sum of squares from that least squares. Catches: the final model's own
    coefficients and sum of squares kept (the step terms left in: at k = 2 the curve lies 1.02 from least squares and
    the score is 9.72 against 10.06)."""
    rng = np.random.default_rng(0)
    x = np.round(rng.uniform(0.0, 10.0, 40), 2)
    y = np.round(x + rng.normal(0.0, 0.5, 40), 2)
    n = x.size
    aic = {}
    for k in range(1, 6):
        try:
            f = MF._seg_boot(y, x, k, np.random.default_rng(MF._r_seed(y)))
        except MF.SegError:
            continue
        psi = np.sort(np.asarray(f["psi"], dtype=float))
        A = np.column_stack([np.ones(n), x - x.min(), MF._seg_U(x, psi)])
        c = np.linalg.lstsq(A, y, rcond=None)[0]
        ss = float(np.sum((y - A @ c) ** 2))
        assert np.allclose(np.asarray(f["coef"], dtype=float), c, rtol=1e-9, atol=1e-9), (k, f["coef"], c)
        assert abs(f["ss"] - ss) <= 1e-9 * ss, (k, f["ss"], ss)
        aic[k] = n * math.log(ss / n) + 2.0 * (2 + 2 * k)
    assert len(aic) >= 3, aic
    fit = MF.fit_plr(x, y)
    for k, a in aic.items():
        assert abs(fit["aic"][k] - a) < 1e-9, (k, fit["aic"][k], a)
    psi = np.asarray(fit["psi"], dtype=float)
    A = np.column_stack([np.ones(n), x - x.min(), MF._seg_U(x, psi)])
    c = np.linalg.lstsq(A, y, rcond=None)[0]
    rss = float(np.sum((y - A @ c) ** 2))
    kn = np.asarray(fit["knots"], dtype=float)
    Ak = np.column_stack([np.ones(kn.size), kn - x.min(), MF._seg_U(kn, psi)])
    assert np.allclose(np.asarray(fit["values"], dtype=float), Ak @ c, rtol=0, atol=1e-9), (fit["values"], Ak @ c)
    assert abs(fit["rss"] - rss) <= 1e-9 * rss, (fit["rss"], rss)
    assert abs(fit["aic"][fit["k"]] - (n * math.log(rss / n) + 2.0 * (2 + 2 * fit["k"]))) < 1e-9
    ok("the fit of the mean function is least squares at its breakpoints, as segmented returns it")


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


def test_modified_lower_tail_only():
    """Part B's way with the lower tail fitted (D200 (2)): rr_R = None fits a generalized Pareto tail below y_L alone
    and keeps the kernel estimate above it, renormalised. On 4,000 standard normal values with rr_L = 25: no fit is
    made above (a fitter that counts its calls is called once, on the negated values); the level of the lower tail is
    the two-tailed estimate's, 24/4000; above y_L the density is the kernel estimate's divided by the total
    c_L + (1 - K(y_L)); the distribution function is continuous at y_L and reaches 1 (to 1e-12) at 60; below y_L it
    equals the two-tailed estimate's times the ratio of their totals. Catches: the upper tail fitted anyway, the
    kernel's mass above y_L cut short in the total, a jump at y_L."""
    Y = np.random.default_rng(7).normal(0.0, 1.0, 4000)
    w = np.ones(Y.size)
    calls = []

    def fitter(v, ww, u):
        calls.append(float(u))
        return MF.gpd_fit_weighted(v, ww, u)
    L = MF.Modified(Y, w, 0.15, 25, None, fitter=fitter)
    T = MF.Modified(Y, w, 0.15, 25, 25)
    assert len(calls) == 1 and calls[0] == -L.yL, calls
    assert L.cR == 0.0 and close(L.cL, 0.006, 1e-15), (L.cL, L.cR)
    assert L.xiL == T.xiL and L.sL == T.sL
    kL = float(MF.kde_cdf([L.yL], Y, w, 0.15)[0])
    assert close(L.total, L.cL + (1.0 - kL), 1e-12), (L.total, L.cL, kL)
    up = np.linspace(L.yL + 0.01, 5.0, 50)
    assert np.allclose(L.pdf(up), MF.kde_pdf(up, Y, w, 0.15) / L.total, rtol=1e-12, atol=0)
    assert abs(L.cdf([L.yL + 1e-9])[0] - L.cdf([L.yL - 1e-9])[0]) < 1e-8
    assert abs(L.cdf([60.0])[0] - 1.0) < 1e-12
    lo = np.linspace(-6.0, L.yL, 40)
    assert np.allclose(L.cdf(lo) * L.total, T.cdf(lo) * T.total, rtol=1e-12, atol=1e-15)
    ok("estimate with the lower tail fitted alone")


def test_quantile_of_normal():
    """The 5 % quantile of the standard normal is -1.6448536269514722; starting from the bracket (0, 1), which does
    not hold it, the search must widen to the left. Catches: a bracket widened in one direction only."""
    q = MF.quantile_of(special.ndtr, 0.05, 0.0, 1.0)
    assert close(q, -1.6448536269514722, 1e-9), q
    q2 = MF.quantile_of(special.ndtr, 0.999, -1.0, 0.0)
    assert close(q2, 3.090232306167813, 1e-9), q2
    ok("quantile by bracket and bisection")


def test_quantile_of_not_a_number():
    """D208: where the distribution function is not a number at an end of the bracket, or 200 doublings of the
    bracket do not bring it to p, there is no quantile, and the search says so rather than returning the end of its
    widened bracket (near -1e64 J for Part C item 3's two failed repetitions). Catches: a distribution function that
    is not a number taken as above p at either end, a bracket never found used for the bisection at either end."""
    nan_cdf = lambda y: np.full(np.size(y), np.nan)
    assert math.isnan(MF.quantile_of(nan_cdf, 0.05, 0.0, 1.0))
    nan_left = lambda y: np.where(np.abs(np.asarray(y, dtype=float)) < 0.5, np.nan, special.ndtr(y))
    assert math.isnan(MF.quantile_of(nan_left, 0.05, 0.0, 1.0))          # a number again further left
    nan_right = lambda y: np.where(np.abs(np.asarray(y, dtype=float) - 1.0) < 0.5, np.nan, special.ndtr(y - 1.0))
    assert math.isnan(MF.quantile_of(nan_right, 0.6, 0.0, 1.0))          # a number again further right
    half = lambda y: np.full(np.size(y), 0.5)
    assert math.isnan(MF.quantile_of(half, 0.05, 0.0, 1.0))      # never comes down to 0.05
    assert math.isnan(MF.quantile_of(half, 0.95, 0.0, 1.0))      # never comes up to 0.95
    assert close(MF.quantile_of(special.ndtr, 0.05, 0.0, 1.0), -1.6448536269514722, 1e-9)
    ok("no quantile where the distribution function has none")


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


# ------------------------------------------------------------------------------------------------ variance shares
# The sample size and the tolerance of each test below were measured rather than guessed, because a first attempt at
# 8,192 draws per sample set tolerances of about one standard deviation of the estimator and so passed or failed by
# the seed. src/stage17_shares_spread.py measures the spread of every estimate over repetitions at fixed seeds: at the
# first size over 200 repetitions (60 for the Ishigami function, which ran at 65,536), and at the size used here,
# 262,144, over 40. Every tolerance is at least four standard deviations and above the worst deviation in those 40.
# The tolerances were set on the first record (results/stage17_shares_spread.json), made before the first-order
# estimator centred the outputs (D199 (1)); its first-order spreads, 2.9 to 15.2 times the total estimator's on the
# two additive functions, were what led to the centring. The record of the centred estimator, which these tests hold,
# is results/stage17_shares_spread_centred.json: its first-order spreads at 262,144 draws per sample are 0.8 to 5.0
# times the total's, so the first-order tolerances, unchanged, are now the wider margins. The measured standard
# deviations of the centred estimator at that size are quoted in each docstring.
SHARE_DRAWS = 262144


def test_shares_on_an_additive_function():
    """A function whose shares are known exactly: f = 3 x1 + 2 x2 with x1, x2 independent and uniform on (0, 1). The
    variances are 9/12 and 4/12, so the first-order shares are 9/13 = 0.6923076923076923 and 4/13 =
    0.3076923076923077, the total shares are the same because there is no interaction, and both sets sum to 1. At
    262,144 draws per sample the measured standard deviation of one run is 0.0022 and 0.0011 for the first-order
    estimates and 0.0020 and 0.0007 for the total, so the tolerances are 0.03 and 0.01, and 0.03 and 0.01 on the two
    sums, whose measured spreads are 0.0021 and 0.0018. Catches: a factor of two left out of the total share, Jansen's
    difference taken against the second sample rather than the first, Saltelli's multiplier taken from the first sample
    rather than the second, the variance taken as the sum of the two samples' variances, and a first-order share taken
    from a product of outputs without the squared mean subtracted. It does not catch the two estimators swapped,
    because on a function with no interaction the two agree, which is what the next test is for."""
    rng = np.random.default_rng(17)
    A, B = rng.random((SHARE_DRAWS, 2)), rng.random((SHARE_DRAWS, 2))
    f = lambda M: 3.0 * M[:, 0] + 2.0 * M[:, 1]
    r = SH.shares(f, A, B, groups=[[0], [1]])
    assert np.allclose(r["first_order"], [9 / 13, 4 / 13], atol=0.03), r["first_order"]
    assert np.allclose(r["total"], [9 / 13, 4 / 13], atol=0.01), r["total"]
    assert abs(sum(r["first_order"]) - 1.0) < 0.03 and abs(sum(r["total"]) - 1.0) < 0.01, r
    ok("variance shares of an additive function")


def test_shares_on_a_pure_interaction():
    """f = x1 x2 with x1, x2 independent and uniform on (-1, 1): each first-order share is 0 and each total share is 1,
    because the whole variance is the interaction. At 262,144 draws per sample the measured standard deviation of one
    run is 0.0034 for the first-order estimates and 0.0028 for the total, so the tolerance is 0.02 on both, which is
    six standard deviations. Catches: the two estimators swapped, and the total share taken equal to the first-order
    share. Both are invisible on a function with no interaction and show up here as a 1 where a 0 belongs, or a 0
    where a 1 belongs."""
    rng = np.random.default_rng(18)
    A, B = rng.uniform(-1, 1, (SHARE_DRAWS, 2)), rng.uniform(-1, 1, (SHARE_DRAWS, 2))
    r = SH.shares(lambda M: M[:, 0] * M[:, 1], A, B, groups=[[0], [1]])
    assert np.allclose(r["first_order"], [0.0, 0.0], atol=0.02), r["first_order"]
    assert np.allclose(r["total"], [1.0, 1.0], atol=0.02), r["total"]
    ok("variance shares of a pure interaction")


def test_shares_on_ishigami():
    """The Ishigami function, sin(x1) + a sin(x2)^2 + b x3^4 sin(x1) with a = 7 and b = 0.1 and the three inputs
    uniform on (-pi, pi), whose shares are known in closed form: V1 = (1 + b pi^4/5)^2/2, V2 = a^2/8, V3 = 0,
    V13 = 8 b^2 pi^8/225 and V = V1 + V2 + V13, giving first-order shares 0.3139, 0.4424 and 0 and total shares
    0.5576, 0.4424 and 0.2437. The third input matters only through its interaction with the first, which is the case
    that separates the two estimators. At 262,144 draws per sample the measured standard deviation of one run is at
    most 0.0021 for the first-order estimates and 0.0027 for the total, so the tolerances are 0.02 and 0.015, which
    are nine and five standard deviations. Catches: the total share taken as one minus the other groups' first-order
    shares, which on this function is 0.24 out on the second input, and the groups taken in the wrong order, which
    needs three shares that differ from each other to show up at all."""
    rng = np.random.default_rng(19)
    A = rng.uniform(-np.pi, np.pi, (SHARE_DRAWS, 3))
    B = rng.uniform(-np.pi, np.pi, (SHARE_DRAWS, 3))
    a, b = 7.0, 0.1
    f = lambda M: np.sin(M[:, 0]) + a * np.sin(M[:, 1]) ** 2 + b * M[:, 2] ** 4 * np.sin(M[:, 0])
    V1 = 0.5 * (1.0 + b * np.pi ** 4 / 5.0) ** 2
    V2 = a ** 2 / 8.0
    V13 = 8.0 * b ** 2 * np.pi ** 8 / 225.0
    V = V1 + V2 + V13
    S = [V1 / V, V2 / V, 0.0]
    ST = [(V1 + V13) / V, V2 / V, V13 / V]
    assert np.allclose(S, [0.31390519114781146, 0.44241114479318045, 0.0], atol=5e-9), S
    assert np.allclose(ST, [0.5575888552068195, 0.44241114479318045, 0.243683664059008], atol=5e-9), ST
    r = SH.shares(f, A, B, groups=[[0], [1], [2]])
    assert np.allclose(r["first_order"], S, atol=0.02), (r["first_order"], S)
    assert np.allclose(r["total"], ST, atol=0.015), (r["total"], ST)
    ok("variance shares of the Ishigami function")


def test_shares_of_a_group():
    """Grouped inputs: f = 3 x1 + 4 x2 + x3 with three independent uniforms on (0, 1), the first two taken as one
    group. The group's variance is 25/12 and the third input's is 1/12, so the group's share is 25/26 =
    0.9615384615384616 and the third's 1/26 = 0.038461538461538464, first-order and total alike. The coefficients are
    chosen so that the defect this test exists for is far outside the tolerance: a group taken as its first column
    alone would put the group's share at 9/26 = 0.346, which is 0.615 away from the right answer, where the same
    defect on a group of two equal columns beside a dominant third input moves the answer by only a few hundredths.
    At 262,144 draws per sample the measured standard deviation of one run is 0.0031 and 0.0005 for the first-order
    estimates and 0.0023 and 0.0001 for the total, so the tolerances are 0.03 and 0.01. Catches: a group taken as its
    first column alone, and a group's columns taken from the first sample rather than the second, which leaves the
    group's sample equal to the first sample and both of its shares at 0."""
    rng = np.random.default_rng(20)
    A, B = rng.random((SHARE_DRAWS, 3)), rng.random((SHARE_DRAWS, 3))
    f = lambda M: 3.0 * M[:, 0] + 4.0 * M[:, 1] + M[:, 2]
    r = SH.shares(f, A, B, groups=[[0, 1], [2]])
    assert np.allclose(r["first_order"], [25 / 26, 1 / 26], atol=0.03), r["first_order"]
    assert np.allclose(r["total"], [25 / 26, 1 / 26], atol=0.01), r["total"]
    ok("variance shares of a group of inputs")


def test_first_order_share_unmoved_by_a_constant():
    """The output's mean does not enter a share, and a threshold's mean lies about seven of its standard deviations
    from zero. Adding 1e6 to the grouped function of the test above must leave every share as it was, to 1e-6, at
    4,096 draws per sample: Saltelli et al.'s estimator is applied to the outputs less their mean (D199 (1)), which
    removes a constant exactly, and Jansen's differences the outputs. Catches: the first-order estimator applied to
    outputs that are not centred, whose expectation is the same but whose summand then carries 1e6 times
    f(A_B) - f(A), so that one run lands hundreds of thousands away from the share."""
    rng = np.random.default_rng(22)
    A, B = rng.random((4096, 3)), rng.random((4096, 3))
    f = lambda M: 3.0 * M[:, 0] + 4.0 * M[:, 1] + M[:, 2]
    a = SH.shares(f, A, B, groups=[[0, 1], [2]])
    b = SH.shares(lambda M: f(M) + 1.0e6, A, B, groups=[[0, 1], [2]])
    assert np.allclose(a["first_order"], b["first_order"], rtol=0, atol=1e-6), (a["first_order"], b["first_order"])
    assert np.allclose(a["total"], b["total"], rtol=0, atol=1e-6), (a["total"], b["total"])
    ok("the first-order share is unmoved by a constant added to the output")


def test_shares_intervals_and_draws_kept():
    """The bootstrap intervals and the record of what was used. On the additive function of the first test with 8,192
    draws per sample and 200 resamples: each interval must contain its own estimate, the interval of the first share
    must not contain the second share's value (the two are 0.69 and 0.31 and the interval is about 0.04 wide at this
    size), the intervals must be narrower with four times as many draws, and the record must say how many draws
    entered and how many were left out. All three properties held in 200 of 200 trials at different seeds, which is
    why this test runs at a smaller size than the four above. A draw left out of one sample is left out of all five,
    and the count is reported.

    The interval's width is held to the spread of the estimator measured without any resampling, which is what a
    resampled interval is for: over 200 repetitions at different seeds the standard deviation of the first-order
    estimate is 0.0111 and 0.0076 at 8,192 draws per sample and 0.0061 and 0.0038 at 32,768, so a 95 per cent
    interval should be about 3.92 of those, and each width here must be within a factor of 1.5 of that. Over thirty
    other seeds the widths came out between 0.77 and 1.19 of the expected width at the two sizes (the record is
    results/stage17_shares_spread_centred.json). Resampling without replacement leaves a width of
    floating-point noise, which fails this and which the narrowing test alone did not catch, because the noise
    happened to be ordered the right way.

    Catches: a resample that breaks the pairing between the five samples, a resample drawn without replacement, the
    count of draws left out not added to the record, and a row with a non-finite value kept rather than left out."""
    rng = np.random.default_rng(21)
    f = lambda M: 3.0 * M[:, 0] + 2.0 * M[:, 1]
    r = SH.shares(f, rng.random((8192, 2)), rng.random((8192, 2)), groups=[[0], [1]], n_boot=200, seed=5)
    assert r["draws_used"] == 8192 and r["draws_left_out"] == 0, r
    for k in ("first_order", "total"):
        for i in range(2):
            lo, hi = r[k + "_interval"][i]
            assert lo <= r[k][i] <= hi, (k, i, lo, r[k][i], hi)
    lo, hi = r["first_order_interval"][0]
    assert not (lo <= r["first_order"][1] <= hi), (lo, hi, r["first_order"][1])
    r4 = SH.shares(f, rng.random((32768, 2)), rng.random((32768, 2)), groups=[[0], [1]], n_boot=200, seed=5)
    w = lambda d, i: d["first_order_interval"][i][1] - d["first_order_interval"][i][0]
    assert w(r4, 0) < w(r, 0) and w(r4, 1) < w(r, 1), (w(r, 0), w(r4, 0))
    SD = {8192: (0.0111, 0.0076), 32768: (0.0061, 0.0038)}   # measured over 200 repetitions, see the docstring
    for d, n in ((r, 8192), (r4, 32768)):
        for i in range(2):
            want = 3.92 * SD[n][i]
            assert want / 1.5 <= w(d, i) <= want * 1.5, (n, i, w(d, i), want)
    A = rng.random((64, 2)); B = rng.random((64, 2))
    A[3, 0] = np.nan
    r5 = SH.shares(f, A, B, groups=[[0], [1]], n_boot=20, seed=5)
    assert r5["draws_used"] == 63 and r5["draws_left_out"] == 1, r5
    ok("the shares' intervals and the record of the draws used")


# ------------------------------------------------------------------------------------------------ the three models at one draw
# src/stage17_models.py runs the archive's three models, unchanged, at one draw of the uncertain inputs, and finds each
# threshold by A2's rule (D174 (3)). These tests hold it to the archive without running a whole search: the rule is
# replayed against the archive's own recorded searches, the inputs a draw changes are compared with what the archive's
# code builds at its central values, and the lumped twin is held to two archived runs to the last digit.
def _a2_archived(test):
    d = json.load(open(os.path.join(RES_DIR, "stage15_cross_section.json")))
    return next(r for r in d["A2"] if r["test"] == test and r["shape"] == "tri")


def test_search_replays_the_archived_a2_searches():
    """A2's rule (D174 (3)): from 8,000 J, multiply or divide by 1.5 until a run with the event lies above one without,
    then halve until the bracket is no wider than 1 % of its midpoint, which is the threshold. Fed the outcomes the
    archive recorded for its two searches of the cross-section's E*(C8) at the central draw (M50_PT_Exp4 and
    M50_ST_Exp3), the rule must ask for the same eight energies in the same order and end with the same bracket and
    midpoint, 7062.5 and 10281.25 J. Catches: a different start, factor or width, the geometric rather than the
    arithmetic midpoint, the bracket's ends updated the wrong way, the search state rounded where only the run's
    energy is."""
    for test, mid in (("M50_PT_Exp4", 7062.5), ("M50_ST_Exp3", 10281.25)):
        rec = _a2_archived(test)
        outcome = {round(E, 6): bool(c8) for E, c8, _t, _p in rec["runs"]}
        asked = []

        def run_at(E):
            asked.append(E)
            return {"event": outcome[round(E, 6)], "t_s": None, "peak_C": None}

        r = MD.search(run_at)
        assert [round(e, 6) for e in asked] == [round(E, 6) for E, *_ in rec["runs"]], (test, asked)
        assert r["status"] == "bracket" and r["lo_J"] == rec["lo_J"] and r["hi_J"] == rec["hi_J"], (test, r)
        assert r["E_J"] == mid == rec["E_star_J"] and r["n_runs"] == 8, (test, r)
    ok("A2's search rule replays the archive's two searches")


class _LazyPool:
    """An executor that begins a task only when its result is asked for, so that a task made ahead and never asked for
    stays unbegun and can be cancelled: it makes the cancelling exact, not a matter of timing."""

    def __init__(self):
        self.cancelled = 0
        pool = self
        from concurrent.futures import Future, CancelledError

        class _F(Future):
            def __init__(self, fn, a):
                super().__init__()
                self._call = (fn, a)

            def cancel(self):
                done = super().cancel()
                pool.cancelled += done
                return done

            def result(self, timeout=None):
                if not self.done():
                    if not self.set_running_or_notify_cancel():
                        raise CancelledError()
                    try:
                        self.set_result(self._call[0](*self._call[1]))
                    except Exception as exc:
                        self.set_exception(exc)
                return super().result(timeout)

        self._F = _F

    def submit(self, fn, *a):
        return self._F(fn, a)


def test_search_with_runs_ahead_is_the_search():
    """Part B item 2's searches with runs made ahead (D210): `threshold_ahead` makes, beside the run A2's rule asks for,
    the runs it could ask for next under either outcome of that run, in a pool's other workers, and reads the asked
    ones back. The rule decides every energy from the outcomes before it, so the search must be `threshold`'s: the
    same status, bracket, threshold and runs in the same order, every run asked for recorded once in the run log at its
    own energy with its own output, a run read from the log before the call marked as read, and the runs made ahead
    and never asked for recorded apart, never in the run log or the search. Over a zero, an "above", a failed run,
    thresholds at and between the energies the rule visits, and a search resumed from its first three recorded runs.
    With a pool that begins a run only when it is asked for, every run made ahead on a path the search has left is
    cancelled, and the search and its records are the same. Catches: a supposed outcome taken for a run's own, a run
    recorded at another run's energy, a run made ahead and not asked for entering the run log or the search, a run read
    from the log marked as made in the call, a failed run taken as an outcome, the runs on a path left not cancelled."""
    from concurrent.futures import ThreadPoolExecutor
    saved = MD.RUNNERS["lumped"]
    tmp = tempfile.mkdtemp(prefix="s17ahead_")

    def fake(test, draw, E):
        if draw.get("c_roll") is not None and E <= draw["c_roll"]:
            raise FloatingPointError("integration broke")
        ev = E >= draw["h_c"]
        return {"event": ev, "t_s": (100.0 + E / 1000.0) if ev else None, "peak_C": 200.0 + E / 100.0, "wall_s": 0.0}

    def draw_at(thr, boom=None):
        return {"kin": "mean", "k_r": None, "k_z": None, "c_roll": boom, "h_c": thr}

    def runs_of(logdir):
        out = {}
        for fn in sorted(os.listdir(logdir)):
            if fn.startswith("runs_w"):
                for line in open(os.path.join(logdir, fn)):
                    r = json.loads(line)
                    out.setdefault(r["draw_key"], []).append(r)
        return out

    keys = ("status", "lo_J", "hi_J", "E_J", "n_runs", "failed_at_J")
    cases = [draw_at(t) for t in (0.0, 2.0e6, 0.5, 8000.0, 12000.0, 7062.5, 4680.56, 5333.333333, 10093.75)]
    cases.append(draw_at(3000.0, boom=4000.0))
    try:
        MD.RUNNERS["lumped"] = fake
        da, db = os.path.join(tmp, "a"), os.path.join(tmp, "b")
        la, lb = MD.RunLog(da, "a"), MD.RunLog(db, "b")
        unused = os.path.join(tmp, "unused.jsonl")
        pool = ThreadPoolExecutor(max_workers=3)
        for d in cases:
            ra = MD.threshold("lumped", "M50_PT_Exp4", d, la, "x")
            rb = MD.threshold_ahead("lumped", "M50_PT_Exp4", d, lb, "x", pool, unused)
            assert [ra.get(k) for k in keys] == [rb.get(k) for k in keys], (d["h_c"], ra, rb)
            strip = [{k: v for k, v in r.items() if k != "wall_s"} for r in ra["runs"]]
            assert strip == [{k: v for k, v in r.items() if k != "wall_s"} for r in rb["runs"]], (d["h_c"], rb["runs"])
            assert not any(r["from_record"] for r in rb["runs"]), rb["runs"]
            if ra["status"] == "failed":
                assert "integration broke" in rb["error"] and len(rb["runs"]) == 2, rb
        pool.shutdown(wait=True)
        A, B = runs_of(da), runs_of(db)
        assert sorted(A) == sorted(B), (len(A), len(B))
        for dk in A:
            ea = {r["E_run_J"]: r["out"] for r in A[dk]}
            eb = [r["E_run_J"] for r in B[dk]]
            assert len(eb) == len(set(eb)) and sorted(eb) == sorted(ea), (dk, sorted(eb), sorted(ea))
            assert all(r["out"] == ea[r["E_run_J"]] and r["E_search_J"] == {q["E_run_J"]: q["E_search_J"] for q in
                       A[dk]}[r["E_run_J"]] for r in B[dk]), dk
        un = [json.loads(line) for line in open(unused)]
        assert un and all(u["asked"] is False for u in un), len(un)
        for u in un:
            assert u["E_run_J"] not in {r["E_run_J"] for r in A.get(u["draw_key"], [])}, u
        # resumed: the first three runs of a search recorded before the call are read, the rest made
        d = draw_at(4680.56)
        dc = os.path.join(tmp, "c")
        os.makedirs(dc)
        first = A[MD.draw_key(d)][:3]
        with open(os.path.join(dc, "runs_wc.jsonl"), "w") as fh:
            for r in first:
                fh.write(json.dumps(r) + "\n")
        lc = MD.RunLog(dc, "c")
        pool = ThreadPoolExecutor(max_workers=3)
        rc = MD.threshold_ahead("lumped", "M50_PT_Exp4", d, lc, "x", pool, os.path.join(tmp, "unused_c.jsonl"))
        pool.shutdown(wait=True)
        ra = MD.threshold("lumped", "M50_PT_Exp4", d, MD.RunLog(os.path.join(tmp, "a2"), "a"), "x")
        assert [ra.get(k) for k in keys] == [rc.get(k) for k in keys], rc
        assert [r["from_record"] for r in rc["runs"]] == [True] * 3 + [False] * (rc["n_runs"] - 3), rc["runs"]
        assert [(r["E_J"], r["event"]) for r in rc["runs"]] == [(r["E_J"], r["event"]) for r in ra["runs"]]
        made = [json.loads(line)["E_run_J"] for line in open(os.path.join(dc, "runs_wc.jsonl"))][3:]
        assert sorted(made) == sorted(round(r["E_J"], 6) for r in rc["runs"][3:]), made
        # runs begun only when asked for: those on a path left are cancelled, and nothing else changes
        dl, lazy = os.path.join(tmp, "l"), _LazyPool()
        ll = MD.RunLog(dl, "l")
        for d in cases:
            ra = MD.threshold("lumped", "M50_PT_Exp4", d, MD.RunLog(os.path.join(tmp, "a3"), "a"), "x")
            rl = MD.threshold_ahead("lumped", "M50_PT_Exp4", d, ll, "x", lazy, os.path.join(tmp, "unused_l.jsonl"))
            assert [ra.get(k) for k in keys] == [rl.get(k) for k in keys], (d["h_c"], rl)
            assert [(r["E_J"], r["event"], r["t_s"]) for r in ra["runs"]] == [(r["E_J"], r["event"], r["t_s"])
                                                                             for r in rl["runs"]], d["h_c"]
        L = runs_of(dl)
        assert sorted(L) == sorted(A) and all(sorted(r["E_run_J"] for r in L[k]) == sorted(r["E_run_J"] for r in A[k])
                                              for k in A), "the lazy pool's run log"
        assert lazy.cancelled >= len(cases) and not os.path.exists(os.path.join(tmp, "unused_l.jsonl")), lazy.cancelled
    finally:
        MD.RUNNERS["lumped"] = saved
    ok("the search with runs made ahead is A2's search, every asked run recorded once and the others apart")


def test_search_ends_zero_above_and_failed():
    """The rule's other ends, as A2's code has them. An event at every energy: the energy is divided by 1.5 until it is
    below 1 J (23 runs from 8,000 J), then a run with no delivery is made, and with the event there too the threshold is
    0 ("zero"). No event up to 1e6 J: the energy is multiplied by 1.5 until it passes 1e6 J (12 runs) and there is no
    bracket ("above"). A run that raises ends the search as "failed" with the energy and the error recorded, and the
    runs before it kept. Catches: a zero threshold missed or the delivery-free run left out, a search with no upper
    end reported as a value, a failure dropped silently."""
    seen = []
    r = MD.search(lambda E: (seen.append(E), {"event": True, "t_s": 1.0, "peak_C": 300.0})[1])
    assert r["status"] == "zero" and r["E_J"] == 0.0 and r["lo_J"] == 0.0 and r["hi_J"] == 0.0, r
    # the last run with a delivery is at 8,000/1.5^22 = 1.07 J; the next division, 0.71 J, is below 1 J and is
    # replaced by the run with no delivery
    assert r["n_runs"] == 24 and seen[-1] == 0.0 and 1.0 <= seen[-2] < 1.5, (r["n_runs"], seen[-3:])
    r = MD.search(lambda E: {"event": False, "t_s": None, "peak_C": 100.0})
    assert r["status"] == "above" and r["E_J"] is None and r["hi_J"] is None and r["n_runs"] == 12, r

    def boom(E):
        if E > 9000.0:
            raise FloatingPointError("integration broke")
        return {"event": False, "t_s": None, "peak_C": 100.0}

    r = MD.search(boom)
    assert r["status"] == "failed" and r["n_runs"] == 1 and "integration broke" in r["error"], r
    assert r["failed_at_J"] == 12000.0 and r["E_J"] is None, r
    ok("A2's rule at a zero threshold, with no upper end, and at a failed run")


def test_draw_properties_nominal_and_drawn():
    """A draw's roll and contact (D27 (a) to (c), D36, D111 (2)). The nominal draw must give the archive's central
    values exactly: 1.3 and 25 W/(m K), the cell's 61.75 J/K, the section's 2.336e6 J/(m3 K) and 2,000 W/(m2 K). A
    drawn specific heat c sets the cell's heat capacity to the can's 4.5 J/K plus 0.056 kg times c, and the section's
    volumetric heat capacity to 0.056 kg times c over the cell's volume. Values outside D27's ranges or D36's contact
    range are refused. Catches: the specific heat applied to the whole 65 g rather than the 56 g roll, the can's heat
    capacity left out or drawn, a range not enforced, the nominal not exactly the archive's."""
    p = MD.properties(MD.NOMINAL)
    assert (p["k_r"], p["k_z"], p["C_cell"], p["rho_cp"], p["h_c"]) == (LP15.K_RADIAL, LP15.K_AXIAL, LP15.C_CELL,
                                                                          IN13.RHO_CP, 2000.0), p
    assert (p["k_r"], p["k_z"], p["C_cell"], p["h_c"]) == (1.3, 25.0, 61.75, 2000.0), p
    d = {"kin": "mean", "k_r": 1.0, "k_z": 25.5, "c_roll": 900.0, "h_c": 500.0}
    p = MD.properties(d)
    assert close(p["C_cell"] / (4.5 + 0.056 * 900.0), 1.0, 1e-14), p
    assert close(p["rho_cp"] / (0.056 * 900.0 / IN13.V_CELL), 1.0, 1e-14), p
    assert (p["k_r"], p["k_z"], p["h_c"]) == (1.0, 25.5, 500.0), p
    for bad in ({"k_r": 0.99}, {"k_r": 1.39}, {"k_z": 24.8}, {"k_z": 25.9}, {"c_roll": 841.0}, {"c_roll": 1111.0},
                {"h_c": 199.0}, {"h_c": 3701.0}):
        try:
            MD.properties(dict(d, **bad))
        except ValueError:
            continue
        raise AssertionError("accepted %r" % bad)
    ok("a draw's roll and contact")


def test_section_built_at_a_draw():
    """The cross-section at a draw: at the nominal draw every array the run uses must equal, exactly, those of the
    archive's own `ReactiveSection(2000.0)`; at a drawn roll and contact the conductances across and along the layers
    must scale with the drawn conductivities, the roll's heat capacity with the drawn volumetric heat capacity, the
    reacting mass must not change, and the contact must be the archive's section at that conductance. The module's
    constants must be back at their values after the build, and after a build that fails. Catches: a conductivity
    applied to the wrong direction, the contact of the central case kept, the constants left patched. The reacting
    mass is checked as well: the archive's section reads the patched heat capacity for the roll's capacity alone."""
    import stage15_section as S15X
    ref = S15X.ReactiveSection(2000.0)
    sec = MD.section(MD.NOMINAL)
    for a in ("g_r", "g_t", "g_rc", "g_cc", "cap_roll", "cap_can", "m_roll", "C_all", "g_contact", "q_share",
              "h_conv", "w_rad", "g_rad"):
        assert np.array_equal(getattr(sec, a), getattr(ref, a)), a
    d = {"kin": "mean", "k_r": 1.0, "k_z": 25.5, "c_roll": 900.0, "h_c": 500.0}
    s2 = MD.section(d)
    p = MD.properties(d)
    assert np.allclose(s2.g_r, ref.g_r * 1.0 / 1.3, rtol=1e-14, atol=0) and np.allclose(s2.g_rc, ref.g_rc / 1.3, rtol=1e-14, atol=0)
    assert np.allclose(s2.g_t, ref.g_t * 25.5 / 25.0, rtol=1e-14, atol=0)
    assert np.allclose(s2.cap_roll, ref.cap_roll * p["rho_cp"] / IN13.RHO_CP, rtol=1e-14, atol=0)
    assert np.allclose(s2.m_roll, ref.m_roll, rtol=1e-14, atol=0) and np.array_equal(s2.cap_can, ref.cap_can)
    assert np.array_equal(s2.g_contact, S15X.ReactiveSection(500.0).g_contact)
    assert (IN13.K_R, IN13.K_Z, IN13.RHO_CP) == (LP15.K_RADIAL, LP15.K_AXIAL, (LP15.C_CELL - IN13.C_CAN) / IN13.V_CELL)
    try:
        MD.section(dict(d, h_c=0.0), check=False)
    except ZeroDivisionError:
        pass
    assert (IN13.K_R, IN13.K_Z, IN13.RHO_CP) == (LP15.K_RADIAL, LP15.K_AXIAL, (LP15.C_CELL - IN13.C_CAN) / IN13.V_CELL)
    ok("the cross-section built at a draw")


def test_history_and_kinetics_of_a_draw():
    """The trigger's history at the central contact must be the archive's exactly (the fitted trigger, the central tab,
    the archive's pulse length and body energy), and a kinetic draw given by its three columns must be Stage 3's draw
    with those columns: draw 188, columns 71, 52 and 3 of the anode-electrolyte, separator and cathode files (D111
    (1)). Catches: the wrong tab, pulse length or body energy in the history, the three columns taken in the wrong
    order."""
    import v12_run as RUNX
    for test in MD.TESTS:
        t = IN15.tests()[test]
        ref = V12.stage5_t1(t["connection"], V12.H_CONTACT["central"], V12.G_TAB["central"], IN15.TAU_TRIGGER,
                            float(t["E_b_J"]), IN15.T_AMB)
        mine = MD.history(test, 2000.0)
        assert np.array_equal(mine[1], ref[1]) and mine[2] == ref[2] and mine[3] == ref[3], test
    k_ref = RUNX.Context().kinetics(188)[0]
    k = MD.kinetics((71, 52, 3))
    for a in ("lnA", "Ea", "b", "dH", "order", "stoich"):
        assert np.array_equal(np.asarray(getattr(k, a)), np.asarray(getattr(k_ref, a))), a
    k_wrong = MD.kinetics((52, 71, 3))
    assert not np.array_equal(np.asarray(k_wrong.lnA), np.asarray(k_ref.lnA))
    ok("the trigger's history and a kinetic draw")


def test_lumped_twin_reproduces_two_archived_runs():
    """The lumped twin at the nominal draw, with M50_PT_Exp4's pulse at the energies of Stage 15's two B1 runs, must
    cross 255.68 C at the times those runs recorded for it, 106.50997257379136 s and 127.54330846833646 s, to the last
    digit; and with M50_ST_Exp3's pulse at its B1 runs' energies it must not cross, as recorded. Catches: the heat
    capacity, the link, the tabs, the view factor, the pulse or the level differing from the archive's in any way that
    moves a crossing."""
    import glob as _g
    recs = {}
    for p_ in _g.glob(os.path.join(RES_DIR, "stage15_runs", "s15_B1_*_s[+-]1.json")):
        r_ = json.load(open(p_))
        recs[r_["id"]] = r_
    for rid in ("s15_B1_PT_Exp4_s+1", "s15_B1_PT_Exp4_s-1", "s15_B1_ST_Exp3_s+1", "s15_B1_ST_Exp3_s-1"):
        rec = recs[rid]
        E = rec["deliveries"][0]["E_J"]
        out = MD.run_lumped(rec["test"], MD.NOMINAL, E)
        assert out["event"] == (rec["lumped"]["t_prop_s"] is not None), rid
        assert out["t_s"] == rec["lumped"]["t_prop_s"], (rid, out["t_s"], rec["lumped"]["t_prop_s"])
    ok("the lumped twin reproduces Stage 15's runs to the last digit")


def test_draws_design():
    """The draws of Part A (brief; D22, D27, D36). Generated for 1,000 draws per sample so that any smaller size is a
    prefix: the kinetic draws are Stage 3's generator (`stage3_draws.draw_indices`) with this stage's recorded seed,
    2,000 joint draws, the first 1,000 to A and the next 1,000 to B; the roll's three properties uniform in D27's
    ranges and the contact uniform in its logarithm over D36's range, from a second generator with the same seed;
    the three further samples are A with one group taken from B. The design must be the same when generated again,
    and a prefix of the design for 1,000 must be the design for 250. Catches: a group replaced in the wrong sample,
    the contact drawn uniform in itself, a range not respected, a design that changes with n."""
    D = MD.design(250)
    D2 = MD.design(250)
    Dmax = MD.design(1000)
    ae, sep, cat = S3D.draw_indices(2000, MD.SEED)
    assert len(D["A"]) == len(D["B"]) == 250
    for i in (0, 1, 249):
        a, b = D["A"][i], D["B"][i]
        assert a["kin"] == (int(ae[i]), int(sep[i]), int(cat[i])) and b["kin"] == (int(ae[1000 + i]), int(sep[1000 + i]), int(cat[1000 + i]))
        assert D["AK"][i] == dict(a, kin=b["kin"]), i
        assert D["AR"][i] == dict(a, k_r=b["k_r"], k_z=b["k_z"], c_roll=b["c_roll"]), i
        assert D["AC"][i] == dict(a, h_c=b["h_c"]), i
        assert Dmax["A"][i] == a and Dmax["B"][i] == b and D2["A"][i] == a and D2["AC"][i] == D["AC"][i]
    for s in ("A", "B", "AK", "AR", "AC"):
        for d in D[s]:
            MD.properties(d)                              # raises outside the ranges
    hc = np.array([d["h_c"] for d in Dmax["A"] + Dmax["B"]])
    z = (np.log(hc) - math.log(200.0)) / (math.log(3700.0) - math.log(200.0))
    assert 0.45 < np.mean(z) < 0.55 and 0.27 < np.std(z) < 0.31, (np.mean(z), np.std(z))   # uniform: 0.5, 0.289
    assert np.mean(hc < 860.2) > 0.45, np.mean(hc < 860.2)                                 # the median of a log-uniform
    ok("the design of Part A's five samples")


def test_new_draws_and_part_c_choice():
    """Part B item 2's new draws and Part C's random 150 (brief; D199). The new draws are a population of their own:
    the kinetic draws by Stage 3's generator with a seed of their own, recorded (MD.SEED_NEW, this stage's seed plus
    one), and the roll and the contact from a third stream of this stage's seed, mapped to the inputs exactly as
    Part A's are. Part C's 150 are pool positions 0 to 2n - 1 (A's draws, then B's) chosen without replacement by a
    fourth stream. Catches: the new draws taken from Part A's streams (then the first new draw is A's first draw),
    the kinetic seed not the recorded one, the contact drawn uniform in itself, a choice with repeats, a choice that
    changes when made again."""
    D = MD.design(250)
    N = MD.new_draws(2000)
    assert MD.SEED_NEW == MD.SEED + 1 == 20261208
    ae, sep, cat = S3D.draw_indices(2000, MD.SEED_NEW)
    U = np.random.default_rng([MD.SEED, 2]).random((2000, 4))
    for i in (0, 1, 1999):
        d = N[i]
        assert d["kin"] == (int(ae[i]), int(sep[i]), int(cat[i])), i
        assert close(d["k_r"], 0.998 + (1.38 - 0.998) * U[i, 0], 1e-15) and close(d["c_roll"], 842.0 + 268.0 * U[i, 2], 1e-12)
        assert close(math.log(d["h_c"]), math.log(200.0) + (math.log(3700.0) - math.log(200.0)) * U[i, 3], 1e-12)
    assert N[0] != D["A"][0] and N[0]["kin"] != D["A"][0]["kin"]
    for d in N:
        MD.properties(d)
    hc = np.array([d["h_c"] for d in N])
    assert np.mean(hc < 860.2) > 0.45 and np.mean(hc < 860.2) < 0.55, np.mean(hc < 860.2)
    c = MD.part_c_random(250)
    c2 = MD.part_c_random(250)
    assert len(c) == 150 and len(set(c)) == 150 and c == c2 and min(c) >= 0 and max(c) < 500, (len(c), len(set(c)))
    assert list(c) == [int(x) for x in np.random.default_rng([MD.SEED, 3]).choice(500, 150, replace=False)]
    assert MD.pool_draw(D, 0) == D["A"][0] and MD.pool_draw(D, 250) == D["B"][0] and MD.pool_draw(D, 499) == D["B"][249]
    ok("Part B's new draws and Part C's random choice")


# ------------------------------------------------------------------------------------------------ the runs' bookkeeping
def test_run_units_order_and_partition():
    """The order of Part A's units is the brief's order of completion (A and B together, draw by draw, then AK, AR
    and AC), PT-Exp4 before ST-Exp3, and the workers split every part's units between them without overlap.
    Catches: AK, AR or AC taken before A and B are complete, A and B not interleaved, ST-Exp3 before PT-Exp4, a
    worker's share that overlaps another's or leaves a unit out, a worker number outside 1 to W accepted."""
    u = RUN.units("A")
    n = RUN.N_PART_A[RUN.PT]
    assert len(u) == 5 * (RUN.N_PART_A[RUN.PT] + RUN.N_PART_A[RUN.ST])
    assert u[:4] == [(RUN.PT, "A", 0), (RUN.PT, "B", 0), (RUN.PT, "A", 1), (RUN.PT, "B", 1)], u[:4]
    assert u[2 * n] == (RUN.PT, "AK", 0) and u[3 * n] == (RUN.PT, "AR", 0) and u[4 * n] == (RUN.PT, "AC", 0)
    assert u[5 * n] == (RUN.ST, "A", 0) and u[-1] == (RUN.ST, "AC", RUN.N_PART_A[RUN.ST] - 1)
    for W in (1, 3, 4, 12):
        parts = [RUN.mine(u, k, W) for k in range(1, W + 1)]
        flat = [x for p in parts for x in p]
        assert sorted(flat) == sorted(u) and len(flat) == len(set(flat)) == len(u), W
        assert parts[0][0] == u[0] and (W == 1 or parts[1][0] == u[1])
    for bad in ((0, 4), (5, 4)):
        try:
            RUN.mine(u, *bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    assert RUN.units("C150") == MD.part_c_random(n) and len(RUN.units("B2L")) == RUN.N0
    ok("the order and the split of the runs' units")


def _fake_threshold(model, test, draw, log=None, label=None):
    """A stand-in for a search: a bracket whose midpoint is a fixed function of the draw, so that the bookkeeping can
    be checked without a model run."""
    E = 1000.0 + draw["h_c"] if model == "lumped" else 9000.0 - 2.0 * draw["h_c"]     # the two order draws oppositely
    return {"status": "bracket", "lo_J": E - 1.0, "hi_J": E + 1.0, "E_J": E, "n_runs": 2, "model": model,
            "test": test, "draw_key": MD.draw_key(draw), "draw": draw, "label": label, "wall_s_this_call": 0.0,
            "wall_s_of_runs": 0.0, "runs": [{"E_J": E - 1.0, "event": False, "t_s": None, "peak_C": 1.0,
                                              "wall_s": 0.0, "from_record": False},
                                             {"E_J": E + 1.0, "event": True, "t_s": 1.0, "peak_C": 2.0,
                                              "wall_s": 0.0, "from_record": False}]}


def test_run_records_resume_and_lowest_ex():
    """Part A's records on a reduced design with a stand-in search: one line per threshold, two models for every draw
    of the five samples in both tests; a second start makes no search again; and Part C's lowest EX are the draws of
    A and B whose recorded EX is smallest, a draw whose search ended without a bracket or a zero left out, and a
    draw not yet recorded refusing the choice. Catches: a threshold recorded twice on a restart, a unit left out, the
    lowest taken from the wrong model, a failed search taken as a value, the choice made before every draw of A and
    B is recorded."""
    saved = (RUN.RUNS, dict(RUN.N_PART_A), MD.threshold)
    tmp = tempfile.mkdtemp(prefix="s17run_")
    try:
        RUN.RUNS = tmp
        RUN.N_PART_A[RUN.PT] = 3
        RUN.N_PART_A[RUN.ST] = 2
        MD.threshold = _fake_threshold
        RUN.work_a(1, 2)
        try:
            RUN.lowest_ex(2)
        except RuntimeError:
            pass
        else:
            raise AssertionError("lowest_ex chose before every EX of A and B was recorded")
        RUN.work_a(2, 2)
        recs = RUN.read_lines(os.path.join(tmp, "parta", "thr_w*.jsonl"))
        assert len(recs) == 2 * 5 * (3 + 2), len(recs)
        RUN.work_a(1, 2); RUN.work_a(2, 2)
        assert len(RUN.read_lines(os.path.join(tmp, "parta", "thr_w*.jsonl"))) == 2 * 5 * (3 + 2)
        D = MD.design(3)
        ex = sorted((9000.0 - 2.0 * MD.pool_draw(D, j)["h_c"], j) for j in range(6))
        assert RUN.lowest_ex(2) == [ex[0][1], ex[1][1]], (RUN.lowest_ex(2), ex)
        j0 = ex[0][1]
        s0, i0 = ("A", j0) if j0 < 3 else ("B", j0 - 3)
        bad = dict(RUN.thresholds("a")[("section", RUN.PT, s0, i0)], status="failed", E_J=None)
        RUN._append(os.path.join(tmp, "parta", "thr_w9.jsonl"), bad)
        assert RUN.lowest_ex(2) == [ex[1][1], ex[2][1]], RUN.lowest_ex(2)
    finally:
        RUN.RUNS, MD.threshold = saved[0], saved[2]
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("the runs' records, the restart and Part C's lowest draws")


def test_run_part_c_union_once_each():
    """Part C's two sets run as one list (part C, D201): the random choice first, then the draws of the lowest EX not
    already in it, so that a draw in both is searched once; each record names the set that brought it; a second
    start searches nothing again. Catches: a draw in both sets searched twice, a draw of the lowest set left out, the
    set named wrongly, a search made again on a restart."""
    saved = (RUN.RUNS, dict(RUN.N_PART_A), MD.threshold, MD.part_c_random, RUN.N_C50)
    tmp = tempfile.mkdtemp(prefix="s17runc_")
    calls = []

    def fake(model, test, draw, log=None, label=None):
        calls.append((model, MD.draw_key(draw)))
        return _fake_threshold(model, test, draw, log, label)
    try:
        RUN.RUNS = tmp
        RUN.N_PART_A[RUN.PT] = 3
        RUN.N_PART_A[RUN.ST] = 2
        RUN.N_C50 = 2
        MD.threshold = fake
        RUN.work_a(1, 1)
        low = RUN.lowest_ex(2)
        other = [j for j in range(6) if j not in low][0]
        MD.part_c_random = lambda n, *a, **k: [other, low[1]]
        u = RUN.units("C")
        assert u == [other, low[1], low[0]], (u, low, other)
        calls.clear()
        RUN.work_c("C", 1, 2)
        RUN.work_c("C", 2, 2)
        recs = RUN.read_lines(os.path.join(tmp, "partc", "thr_w*.jsonl"))
        assert sorted(r["pool"] for r in recs) == sorted(u) and len(calls) == 3, (recs, calls)
        by = {r["pool"]: r["chosen_by"] for r in recs}
        assert by == {other: "C150", low[1]: "C150", low[0]: "C50"}, by
        assert all(m == "resolved" for m, _ in calls)
        RUN.work_c("C", 1, 1)
        assert len(calls) == 3
    finally:
        RUN.RUNS, MD.threshold, MD.part_c_random, RUN.N_C50 = saved[0], saved[2], saved[3], saved[4]
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("Part C's two sets as one list, each draw searched once")


def _ended_pid():
    """The process id of a process that has ended (it ran, printed its id and exited)."""
    import subprocess
    out = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True, text=True)
    return int(out.stdout.strip())


def test_run_part_c_free_worker_takes_next_draw():
    """Part C's draws go to whichever worker is free, in the part's order (D205), not by a fixed share: three workers
    in three processes, one of them six times slower, search every draw exactly once, the slow one fewer than the three
    a fixed share of nine would give it and each fast one at least one. Catches: a fixed share kept, a worker ending
    at the first draw held by another. (Claims that do not exclude another worker it catches only when two workers
    claim a draw at the same moment, so that defect is test_run_part_c_claims's, D206 (5).)"""
    import multiprocessing
    saved = (RUN.RUNS, dict(RUN.N_PART_A), MD.threshold, MD.part_c_random, RUN.N_C50)
    tmp = tempfile.mkdtemp(prefix="s17free_")
    pace = {"s": 0.0}

    def fake(model, test, draw, log=None, label=None):
        time.sleep(pace["s"])
        return _fake_threshold(model, test, draw, log, label)

    def worker(k):
        pace["s"] = 0.6 if k == 1 else 0.1
        RUN.work_c("C", k, 3)
    try:
        RUN.RUNS = tmp
        RUN.N_PART_A[RUN.PT] = 6
        RUN.N_PART_A[RUN.ST] = 2
        RUN.N_C50 = 0
        MD.threshold = fake
        RUN.work_a(1, 1)
        MD.part_c_random = lambda n, *a, **k: list(range(9))
        ctx = multiprocessing.get_context("fork")
        procs = [ctx.Process(target=worker, args=(k,)) for k in (1, 2, 3)]
        for p in procs:
            p.start()
        for p in procs:
            p.join(120)
        assert all(p.exitcode == 0 for p in procs), [p.exitcode for p in procs]
        recs = RUN.read_lines(os.path.join(tmp, "partc", "thr_w*.jsonl"))
        pools = sorted(r["pool"] for r in recs)
        assert pools == list(range(9)), pools
        by = {k: sum(r["worker"] == k for r in recs) for k in (1, 2, 3)}
        assert by[1] < 3 and by[2] >= 1 and by[3] >= 1, by
    finally:
        RUN.RUNS, MD.threshold, MD.part_c_random, RUN.N_C50 = saved[0], saved[2], saved[3], saved[4]
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("Part C's draws taken by whichever worker is free, each once")


def test_run_part_c_claims():
    """A claim on a draw (D205) is this process's when it makes it, and stays its own; a claim of a process that still
    runs is left to it; a claim of a process that has ended is taken over by making the claim of the next generation,
    a file only one process can make, so that two workers taking over at once cannot both win; a claim file still
    being written (empty, made under two minutes ago) is left, and one left empty for ten minutes is taken over; a
    draw taken over twice already is left alone, so that a draw on which workers fail does not stop them one after
    another; a claim file held for a moment by another program (a scanner, on Windows) is tried again. Catches: a
    claim of a running process taken, a claim of an ended process never taken, a claim being written taken, this
    process's own claim refused, no limit on takeovers, a worker failing when a claim file is held, a worker that
    loses a takeover to another taking the draw too, claims that do not exclude another worker (a claim another
    worker made after this one looked, which must not be overwritten)."""
    import subprocess
    tmp = tempfile.mkdtemp(prefix="s17claim_")
    cd = os.path.join(tmp, "claims")

    def write(name, pid, t):
        os.makedirs(cd, exist_ok=True)
        with open(os.path.join(cd, name), "w") as fh:
            json.dump({"pid": pid, "t": t, "utc": "then"}, fh)

    def owner(name):
        return json.load(open(os.path.join(cd, name)))["pid"]
    assert RUN.claim(tmp, "C0") and RUN.claim(tmp, "C0")
    assert owner("C0.0.json") == os.getpid() and not os.path.exists(os.path.join(cd, "C0.1.json"))
    live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        write("C1.0.json", live.pid, time.time())
        assert not RUN.claim(tmp, "C1")
        assert owner("C1.0.json") == live.pid and not os.path.exists(os.path.join(cd, "C1.1.json"))
    finally:
        live.kill()
        live.wait()
    assert RUN.claim(tmp, "C1")                                      # its process has ended: taken over
    assert owner("C1.1.json") == os.getpid() and owner("C1.0.json") == live.pid
    write("C2.0.json", _ended_pid(), time.time() - 5)
    assert RUN.claim(tmp, "C2") and owner("C2.1.json") == os.getpid()
    open(os.path.join(cd, "C3.0.json"), "w").close()                 # made by a worker, not yet written
    assert not RUN.claim(tmp, "C3")
    old = time.time() - 600
    os.utime(os.path.join(cd, "C3.0.json"), (old, old))
    assert RUN.claim(tmp, "C3") and owner("C3.1.json") == os.getpid()
    dead = _ended_pid()
    for g in (0, 1, 2):
        write("C4.%d.json" % g, dead, time.time() - 5)
    assert not RUN.claim(tmp, "C4")                                  # taken over twice already: left alone
    assert not os.path.exists(os.path.join(cd, "C4.3.json"))
    write("C6.0.json", _ended_pid(), time.time() - 5)
    real_open, trips = os.open, []

    def beaten(path, flags, *a):                     # another worker makes the next generation first
        if path.endswith("C6.1.json") and not trips:
            trips.append(path)
            other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            beaten.other = other
            write("C6.1.json", other.pid, time.time())
            raise FileExistsError(17, "made by another worker first")
        return real_open(path, flags, *a)
    os.open = beaten
    try:
        assert not RUN.claim(tmp, "C6") and len(trips) == 1
        assert owner("C6.1.json") == beaten.other.pid and not os.path.exists(os.path.join(cd, "C6.2.json"))
    finally:
        os.open = real_open
        beaten.other.kill()
        beaten.other.wait()
    trips.clear()
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:                                             # another worker claims C7 after this one looked: only one wins
        write("C7.0.json", other.pid, time.time())
        real_gens, scans = RUN._generations, []

        def missed(cd_, name):                       # this worker's first look, made before the other's claim
            scans.append(name)
            return {} if len(scans) == 1 else real_gens(cd_, name)
        RUN._generations = missed
        try:
            assert not RUN.claim(tmp, "C7") and len(scans) >= 2
        finally:
            RUN._generations = real_gens
        assert owner("C7.0.json") == other.pid and not os.path.exists(os.path.join(cd, "C7.1.json"))
    finally:
        other.kill()
        other.wait()

    def held_once(path, flags, *a):
        if path.endswith("C5.0.json") and not trips:
            trips.append(path)
            raise PermissionError(13, "held for a moment by another program")
        return real_open(path, flags, *a)
    os.open = held_once
    try:
        assert RUN.claim(tmp, "C5") and len(trips) == 1
    finally:
        os.open = real_open
    assert owner("C5.0.json") == os.getpid()
    ok("claims: own kept, running left, ended and abandoned taken over by generation, twice taken over left, "
       "a lost takeover left, held tried again")


def test_run_part_c_recorded_meanwhile():
    """A draw recorded by a worker that has since ended, after this worker read the records and before it took the
    draw's claim (a claim of an ended process, so taken), is not searched again (D205). Catches: the records not read
    again once a draw is claimed."""
    saved = (RUN.RUNS, dict(RUN.N_PART_A), MD.threshold, MD.part_c_random, RUN.N_C50, RUN.thresholds)
    tmp = tempfile.mkdtemp(prefix="s17meanwhile_")
    calls = []

    def fake(model, test, draw, log=None, label=None):
        calls.append(label)
        return _fake_threshold(model, test, draw, log, label)
    try:
        RUN.RUNS = tmp
        RUN.N_PART_A[RUN.PT] = 3
        RUN.N_PART_A[RUN.ST] = 2
        RUN.N_C50 = 0
        MD.threshold = fake
        RUN.work_a(1, 1)
        MD.part_c_random = lambda n, *a, **k: [0, 1]
        d = os.path.join(tmp, "partc")
        os.makedirs(os.path.join(d, "claims"))
        with open(os.path.join(d, "claims", "C0.0.json"), "w") as fh:
            json.dump({"pid": _ended_pid(), "t": time.time() - 5, "utc": "then"}, fh)
        rec = dict(RUN._compact(_fake_threshold("resolved", RUN.PT, MD.pool_draw(MD.design(3), 0))), pool=0,
                   chosen_by="C150", worker=9, finished_utc="then")
        real = RUN.thresholds
        first = []

        def stale(part):                          # the records as this worker read them before draw 0's was written
            if part == "c" and not first:
                first.append(1)
                return {}
            return real(part)
        RUN._append(os.path.join(d, "thr_w9.jsonl"), rec)
        RUN.thresholds = stale
        calls.clear()
        RUN.work_c("C", 1, 1)
        assert calls == ["partC_1"], calls
    finally:
        RUN.RUNS, MD.threshold, MD.part_c_random, RUN.N_C50, RUN.thresholds = (saved[0], saved[2], saved[3],
                                                                               saved[4], saved[5])
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("a draw recorded meanwhile not searched again")


def test_run_part_c_time_limit():
    """D206: once installed, a three-dimensional run that has taken more than the limit of wall time since its first
    step raises RunLimit at its next step; each run's clock starts at its own first step (model time 0); below the
    limit the model's own step level is returned unchanged; installed twice, the limit wraps the model's rule once.
    Catches: no limit; the limit counted from the process's start, or not started again at a run's first step; a
    level other than the model's; the limit taken as reached at it rather than past it."""
    RX = MD.M15.RX
    before = RX.choose_level                    # the limit of an earlier work_c in this process, if any
    saved = getattr(before, "orig", before)     # the model's own rule
    now = [0.0]
    try:
        RUN.limit_runs(10.0, clock=lambda: now[0])
        RUN.limit_runs(10.0, clock=lambda: now[0])
        assert RX.choose_level.orig is saved
        for clock, args in ((0.0, (0.0, 3.3, 0)), (5.0, (4.6625, 159.0, 4)), (10.0, (9.4, 43140.0, 10))):
            now[0] = clock
            assert RX.choose_level(*args) == saved(*args), (clock, args)
        now[0] = 10.5
        try:
            RX.choose_level(9.41, 50000.0, 16)
        except RUN.RunLimit as e:
            assert "D206" in str(e) and "9.41" in str(e), e
        else:
            raise AssertionError("a run past its limit was not stopped")
        now[0] = 11.0
        assert RX.choose_level(0.0, 3.3, 0) == saved(0.0, 3.3, 0)       # the next run: its own clock
        now[0] = 20.0
        assert RX.choose_level(1.0, 3.3, 0) == saved(1.0, 3.3, 0)
        now[0] = 21.5
        try:
            RX.choose_level(2.0, 3.3, 0)
        except RUN.RunLimit:
            pass
        else:
            raise AssertionError("the second run past its limit was not stopped")
    finally:
        RX.choose_level = before
    ok("a run past the time limit raises, each run on its own clock")


def test_run_part_c_limit_ends_search_as_failed():
    """D206: in Part C a three-dimensional run past the limit ends its search as failed, recorded with the limit
    named and with the runs made before it, and the draw is not searched again; the other draws go on. Catches: the
    limit not installed for Part C; a failed search not recorded; a recorded failure searched again."""
    saved = (RUN.RUNS, dict(RUN.N_PART_A), MD.threshold, MD.part_c_random, RUN.N_C50, RUN.RUN_LIMIT_S,
             MD.M15.RX.choose_level)
    tmp = tempfile.mkdtemp(prefix="s17limit_")
    calls = []

    def fake(model, test, draw, log=None, label=None):
        if model == "resolved" and label in calls:
            raise AssertionError("%s searched again" % label)
        calls.append(label)
        if model == "resolved" and label == "partC_1":
            n = [0]

            def run_at(E):                          # the first run ends at once; the next take 2 s each
                n[0] += 1
                t = 0.0
                for _ in range(100):
                    MD.M15.RX.choose_level(t, 1.0, 0)
                    if n[0] == 1 and t >= 0.3:
                        return {"event": False, "t_s": None, "peak_C": 1.0, "wall_s": 0.0}
                    time.sleep(0.02)
                    t += 0.1
                return {"event": True, "t_s": 1.0, "peak_C": 2.0, "wall_s": 2.0}
            res = MD.search(run_at)
            res.update(model=model, test=test, draw_key=MD.draw_key(draw), draw=draw, label=label,
                       wall_s_this_call=0.0, wall_s_of_runs=0.0)
            return res
        return _fake_threshold(model, test, draw, log, label)
    try:
        RUN.RUNS = tmp
        RUN.N_PART_A[RUN.PT] = 3
        RUN.N_PART_A[RUN.ST] = 2
        RUN.N_C50 = 0
        RUN.RUN_LIMIT_S = 0.2
        MD.threshold = _fake_threshold
        RUN.work_a(1, 1)
        MD.part_c_random = lambda n, *a, **k: [0, 1, 2]
        MD.threshold = fake
        RUN.work_c("C", 1, 1)
        recs = {r["pool"]: r for r in RUN.read_lines(os.path.join(tmp, "partc", "thr_w*.jsonl"))}
        assert sorted(recs) == [0, 1, 2], sorted(recs)
        assert recs[1]["status"] == "failed" and "RunLimit" in recs[1]["error"] and "D206" in recs[1]["error"]
        assert recs[1]["n_runs"] == 1 and len(recs[1]["runs"]) == 1, recs[1]
        assert recs[0]["status"] == recs[2]["status"] == "bracket"
        calls.clear()
        RUN.work_c("C", 1, 1)
        assert calls == [], calls
    finally:
        (RUN.RUNS, MD.threshold, MD.part_c_random, RUN.N_C50, RUN.RUN_LIMIT_S,
         MD.M15.RX.choose_level) = (saved[0], saved[2], saved[3], saved[4], saved[5], saved[6])
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("a Part C run past the limit: its search recorded as failed, not searched again")


def test_runs_stop_at_the_stop_file():
    """A worker stops before its next search once results/stage17_STOP exists, in Part A, Part B's population, Part C
    and Algorithm 2 alike, and goes on from where it stopped once the file is gone (the laptop's stop, D201); a
    paused Algorithm 2 is recorded as paused. Catches: the file read only when a worker starts, a search started
    after the file appears, a paused Algorithm 2 recorded as completed or as stopped by a failed search."""
    import stage17_partb as PB
    saved = (RUN.RUNS, dict(RUN.N_PART_A), RUN.N0, RUN.STOP, MD.threshold, MD.part_c_random, PB.RES)
    tmp = tempfile.mkdtemp(prefix="s17stop_")
    calls = []

    def fake(model, test, draw, log=None, label=None):
        calls.append(model)
        if len(calls) == 1:
            open(RUN.STOP, "w").close()                   # the file appears while the first search runs
        return _fake_threshold(model, test, draw, log, label)
    try:
        RUN.RUNS = tmp
        PB.RES = tmp
        RUN.STOP = os.path.join(tmp, "stage17_STOP")
        RUN.N_PART_A[RUN.PT] = 3
        RUN.N_PART_A[RUN.ST] = 2
        RUN.N0 = 40
        MD.threshold = fake
        MD.part_c_random = lambda n, *a, **k: [0, 1]
        RUN.work_a(1, 1)
        assert len(calls) == 1 and len(RUN.read_lines(os.path.join(tmp, "parta", "thr_w*.jsonl"))) == 1, calls
        RUN.work_b2l(1, 1)
        RUN.work_c("C150", 1, 1)
        assert len(calls) == 1 and not RUN.read_lines(os.path.join(tmp, "partb", "lumped_w*.jsonl"))
        assert not RUN.read_lines(os.path.join(tmp, "partc", "thr_w*.jsonl"))
        os.remove(RUN.STOP)
        RUN.work_a(1, 1)
        RUN.work_b2l(1, 1)
        RUN.work_c("C150", 1, 1)
        assert len(RUN.read_lines(os.path.join(tmp, "parta", "thr_w*.jsonl"))) == 2 * 5 * (3 + 2)
        assert len(RUN.read_lines(os.path.join(tmp, "partb", "lumped_w*.jsonl"))) == 40
        assert len(RUN.read_lines(os.path.join(tmp, "partc", "thr_w*.jsonl"))) == 2
        n_before = len(calls)
        open(RUN.STOP, "w").close()
        res = PB.run_alg2(N=10, r=2, n0=3)
        assert res["status"] == "paused" and len(calls) == n_before, (res["status"], len(calls) - n_before)
        os.remove(RUN.STOP)
        res = PB.run_alg2(N=10, r=2, n0=3)
        assert res["status"] == "completed" and len(calls) == n_before + 13, (res["status"], len(calls) - n_before)
    finally:
        RUN.RUNS, RUN.N0, RUN.STOP, MD.threshold, MD.part_c_random, PB.RES = (saved[0], saved[2], saved[3],
                                                                               saved[4], saved[5], saved[6])
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("a stop file stops every worker before its next search")


def test_laptop_check_compare():
    """The laptop check (D201) passes a search that repeats Part A0's record within 0.01 s and 0.01 K and fails one
    that differs in an energy, an outcome or the bracket, or by more than either tolerance. Catches: a tolerance not
    applied, outcomes or energies not compared, the bracket not compared."""
    import stage17_laptop as LP
    ref = {"status": "bracket", "lo_J": 10.0, "hi_J": 12.0,
           "runs": [{"E_J": 8.0, "event": False, "t_s": None, "peak_C": 200.0},
                    {"E_J": 12.0, "event": True, "t_s": 100.0, "peak_C": 256.0},
                    {"E_J": 10.0, "event": False, "t_s": None, "peak_C": 250.0}]}

    def res(**kw):
        r = json.loads(json.dumps(ref))
        k, field, v = kw.get("run", (None, None, None))
        if k is not None:
            r["runs"][k][field] = v
        r.update(kw.get("top", {}))
        return r
    assert LP.compare(res(), ref)["passed"]
    c = LP.compare(res(run=(1, "t_s", 100.006), top={}), ref)
    assert c["passed"] and close(c["t_C8_largest_difference_s"], 0.006, 1e-9)
    c = LP.compare(res(run=(2, "peak_C", 250.009)), ref)
    assert c["passed"] and close(c["peak_largest_difference_K"], 0.009, 1e-9)
    assert not LP.compare(res(run=(1, "t_s", 100.02)), ref)["passed"]
    assert not LP.compare(res(run=(0, "peak_C", 200.02)), ref)["passed"]
    assert not LP.compare(res(run=(2, "E_J", 10.5)), ref)["passed"]
    assert not LP.compare(res(run=(0, "event", True)), ref)["passed"]
    assert not LP.compare(res(top={"hi_J": 11.0}), ref)["passed"]
    assert not LP.compare(res(top={"status": "failed"}), ref)["passed"]
    ok("the laptop check's comparison with Part A0's records")


def test_laptop_phases_in_order():
    """The laptop's phases (D203 (3)): Part B's population first, then Part A, then Part C, then Part C item 3, each
    once the one before is complete; Algorithm 2 due from its population's completion until it has ended, a paused
    one due again; each phase's workers split K of N. Catches: a phase started before the one it needs is complete,
    Algorithm 2 due before its population exists or after it has ended, Part C item 3 taken as complete with a
    repetition missing, a phase's workers not split."""
    import stage17_laptop as LP
    import stage17_partb as PB
    import stage17_partc_costs as PC
    saved = (RUN.RUNS, dict(RUN.N_PART_A), RUN.N0, RUN.N_C50, MD.threshold, MD.part_c_random, PB.RES, LP.ALG2_OUT,
             PC.REL, PC.RUNS, PC.N_REPS, PC.BUDGETS_H)
    tmp = tempfile.mkdtemp(prefix="s17lap_")
    costs = {"E2": 1.0, "EX": 300.0, "E3": 4000.0}
    try:
        RUN.RUNS = tmp
        PB.RES = tmp
        LP.ALG2_OUT = os.path.join(tmp, "stage17_partb_alg2.json")
        PC.REL = os.path.join(tmp, "stage17_partc_costs_relations.json")
        PC.RUNS = os.path.join(tmp, "partc_costs")
        PC.N_REPS = 2
        PC.BUDGETS_H = (50, 100)
        RUN.N_PART_A[RUN.PT] = 3
        RUN.N_PART_A[RUN.ST] = 2
        RUN.N0 = 40
        RUN.N_C50 = 2
        MD.threshold = _fake_threshold
        MD.part_c_random = lambda n, *a, **k: [0, 1]
        assert LP.next_phase() == "B2L" and not LP.alg2_due()
        assert [a[3] + a[5] + a[7] for _, a in LP.commands("B2L", 3)] == ["B2L13", "B2L23", "B2L33"]
        RUN.work_b2l(1, 2)
        assert LP.next_phase() == "B2L" and not LP.alg2_due()
        RUN.work_b2l(2, 2)
        assert LP.next_phase() == "A" and LP.alg2_due()
        cmd = LP.commands("A", 11)
        assert [nm for nm, _ in cmd] == ["w%02d" % k for k in range(1, 12)], cmd
        assert all(a[:4] == ["stage17_run.py", "work", "--part", "A"] and a[4:] == ["--worker", str(k), "--of", "11"]
                   for k, (_, a) in enumerate(cmd, 1)), cmd
        RUN.work_a(1, 2)
        assert LP.next_phase() == "A"
        RUN.work_a(2, 2)
        assert LP.next_phase() == "C"
        assert [a[3] + a[5] + a[7] for _, a in LP.commands("C", 4)] == ["C14", "C24", "C34", "C44"]
        RUN.work_c("C", 1, 1)
        assert LP.next_phase() == "D"
        assert LP.commands("D", 2) == [("w01", ["stage17_partc_costs.py", "work", "--worker", "1", "--of", "2"]),
                                       ("w02", ["stage17_partc_costs.py", "work", "--worker", "2", "--of", "2"])]
        json.dump({"costs_s": costs}, open(PC.REL, "w"))
        X, _J, _cnt = PB.alg2_population()
        units = [u for u in PC._units() if PC.counts(u[0], costs, X.size, n_e2=RUN.N0)[u[1]]["computable"]]
        assert units and len(units) < len(PC._units()), units       # some plans are not computable here
        os.makedirs(PC.RUNS)
        with open(os.path.join(PC.RUNS, "w1.jsonl"), "w") as fh:
            for b, plan, k in units[:-1]:
                fh.write(json.dumps({"budget_h": b, "plan": plan, "k": k}) + "\n")
        assert LP.next_phase() == "D"
        with open(os.path.join(PC.RUNS, "w2.jsonl"), "w") as fh:
            b, plan, k = units[-1]
            fh.write(json.dumps({"budget_h": b, "plan": plan, "k": k}) + "\n")
        assert LP.next_phase() is None
        assert LP.alg2_due()
        json.dump({"status": "paused"}, open(LP.ALG2_OUT, "w"))
        assert LP.alg2_due()
        json.dump({"status": "stopped"}, open(LP.ALG2_OUT, "w"))
        assert not LP.alg2_due()
        json.dump({"status": "completed"}, open(LP.ALG2_OUT, "w"))
        assert not LP.alg2_due()
        os.remove(os.path.join(tmp, "partc", "thr_w1.jsonl"))
        assert LP.next_phase() == "C"
    finally:
        (RUN.RUNS, RUN.N0, RUN.N_C50, MD.threshold, MD.part_c_random, PB.RES, LP.ALG2_OUT, PC.REL, PC.RUNS,
         PC.N_REPS, PC.BUDGETS_H) = (saved[0], saved[2], saved[3], saved[4], saved[5], saved[6], saved[7], saved[8],
                                     saved[9], saved[10], saved[11])
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("the laptop's phases in order, each with the processes it needs")


def _laptop_loop(alg2_lives, phase_done=None, stop_before=None, n=24):
    """Runs the laptop's loop (`stage17_laptop.run_phases`) with every process stood in for: a phase is complete after
    its launch unless phase_done says otherwise; Algorithm 2's k-th start runs for alg2_lives[k][0] of the loop's
    waits and then has ended if alg2_lives[k][1] (else it stopped without ending); the stop file appears before the
    phase stop_before. Returns the launches (phase, workers, Algorithm 2 running) and the loop's own record."""
    import stage17_laptop as LP
    names = ("launch", "monitor", "start_alg2", "alg2_alive", "make_zip", "next_phase", "alg2_due")
    saved = {k: getattr(LP, k) for k in names}
    saved_stop, saved_mem = RUN.STOP, LP.L5.mem_gb
    tmp = tempfile.mkdtemp(prefix="s17loop_")
    order = ["B2L", "A", "C", "D"]
    st = {"done": [], "ended": False, "live": False, "left": 0, "starts": 0, "launches": [], "waits": 0}
    phase_done = phase_done or {}

    def launch(phase, m, alg2=None):
        st["launches"].append((phase, m, st["live"]))
        if phase_done.get(phase, True):
            st["done"].append(phase)
        return [7]

    def start_alg2():
        assert not st["live"], "Algorithm 2 started while it runs"
        assert "B2L" in st["done"], "Algorithm 2 started before its population"
        st["live"], st["left"] = True, alg2_lives[st["starts"]][0]
        st["starts"] += 1
        return {"pid": 99, "started_utc": "2026-12-07T16:30:00Z"}

    def monitor(pids, limits=None, alg2=None):
        st["waits"] += 1
        if st["live"]:
            st["left"] -= 1
            if st["left"] <= 0:
                st["live"] = False
                st["ended"] = alg2_lives[st["starts"] - 1][1]

    def next_phase():
        p = next((q for q in order if q not in st["done"]), None)
        if p is not None and p == stop_before:
            open(RUN.STOP, "w").close()
        return p
    try:
        RUN.STOP = os.path.join(tmp, "stage17_STOP")
        LP.launch, LP.monitor, LP.start_alg2, LP.make_zip, LP.next_phase = launch, monitor, start_alg2, (
            lambda: None), next_phase
        LP.alg2_alive = lambda a: st["live"]
        LP.alg2_due = lambda: "B2L" in st["done"] and not st["ended"]
        LP.L5.mem_gb = lambda: (128.0, 120.0)            # memory to spare: the counts are the cores' alone
        out = LP.run_phases(n)
    finally:
        for k, v in saved.items():
            setattr(LP, k, v)
        RUN.STOP, LP.L5.mem_gb = saved_stop, saved_mem
    return st, out


def test_laptop_run_loop():
    """The laptop's loop (D203 (3)): Part B's population with N workers, then each phase with N - 1 beside Algorithm
    2, which starts once its population is complete, is never started while it runs, is started again once if it
    stops without ending and not a third time, and is waited for after the last phase; a phase not complete after
    two starts is not started a third time; the stop file ends the loop before the next phase. Catches: Algorithm 2
    started twice at once or a third time, a phase given N workers while Algorithm 2 runs, the loop ending before
    Algorithm 2 has ended, a phase started a third time, a phase started after the stop file appears."""
    st, out = _laptop_loop([(2, True)])
    assert st["launches"] == [("B2L", 24, False), ("A", 23, True), ("C", 23, True), ("D", 24, False)], st
    assert out["complete"] and out["alg2_starts"] == 1 and st["ended"], out
    st, out = _laptop_loop([(9, True)])
    assert [x[1] for x in st["launches"]] == [24, 23, 23, 23] and st["ended"] and st["waits"] == 9 + 1, st
    assert out["complete"], out
    st, out = _laptop_loop([(1, False), (5, True)])
    assert out["alg2_starts"] == 2 and st["ended"] and out["complete"], (st, out)
    assert st["launches"] == [("B2L", 24, False), ("A", 23, True), ("C", 23, True), ("D", 23, True)], st
    st, out = _laptop_loop([(1, False), (1, False), (1, True)])
    assert out["alg2_starts"] == 2 and not st["ended"] and not out["complete"] and out["notes"], (st, out)
    st, out = _laptop_loop([(1, True)], phase_done={"C": False})
    assert [x[0] for x in st["launches"]] == ["B2L", "A", "C", "C"] and not out["complete"] and out["notes"], st
    st, out = _laptop_loop([(1, True)], stop_before="C")
    assert [x[0] for x in st["launches"]] == ["B2L", "A"] and not out["complete"], st
    ok("the laptop's loop: Algorithm 2 beside the phases, each started at most twice")


def test_laptop_workers_by_memory():
    """A phase's workers (D203 (8)): N, one fewer while Algorithm 2 runs, and no more than the free memory allows,
    measured as the phase starts, at the phase's own allowance: 0.3 GB a worker for Part B's population and Part C
    item 3, 0.4 GB for Part A, STAGE17_GB_PER_WORKER for Part C's three-dimensional runs; 2 GB left free; at least
    one. Catches: the three-dimensional runs given a small allowance, Algorithm 2's core not left free, the memory
    not consulted, the 2 GB not left free."""
    import stage17_laptop as LP
    saved, saved_env = LP.L5.mem_gb, os.environ.get("STAGE17_GB_PER_WORKER")
    try:
        os.environ["STAGE17_GB_PER_WORKER"] = "0.8"
        LP.L5.mem_gb = lambda: (31.6, 19.2)
        got = [LP.workers_for(p, 24, a) for p, a in (("B2L", False), ("A", True), ("C", True), ("C", False),
                                                      ("D", False))]
        assert got == [24, 23, 21, 21, 24], got
        LP.L5.mem_gb = lambda: (31.6, 6.6)
        got = [LP.workers_for(p, 24, False) for p in ("B2L", "A", "C", "D")]
        assert got == [15, 11, 5, 15], got
        LP.L5.mem_gb = lambda: (31.6, 2.4)
        got = [LP.workers_for(p, 24, True) for p in ("A", "C")]
        assert got == [1, 1], got
    finally:
        LP.L5.mem_gb = saved
        if saved_env is None:
            os.environ.pop("STAGE17_GB_PER_WORKER", None)
        else:
            os.environ["STAGE17_GB_PER_WORKER"] = saved_env
    ok("the laptop's workers: each phase as many as its memory allows, one core left to Algorithm 2")


def test_laptop_one_window():
    """A second window of the launcher, while the first one's process lives, only shows the progress and starts
    nothing; once that process has ended a new window goes on. Catches: two windows each starting the next phase
    and Algorithm 2, so that every search is made twice."""
    import subprocess
    import stage17_laptop as LP
    saved = (LP.LOCK, LP.check, LP.NEEDS)
    tmp = tempfile.mkdtemp(prefix="s17win_")
    calls = []
    try:
        LP.LOCK = os.path.join(tmp, "stage17_laptop_workers.json")
        LP.NEEDS = []
        LP.check = lambda: calls.append("check") or False
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        json.dump({"phase": "A", "started_utc": now, "workers": 0, "pids": [],
                   "launcher": {"pid": os.getppid(), "started_utc": now}}, open(LP.LOCK, "w"))
        assert LP.main() == 0 and calls == [], calls
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        json.dump({"phase": "A", "started_utc": now, "workers": 0, "pids": [],
                   "launcher": {"pid": p.pid, "started_utc": now}}, open(LP.LOCK, "w"))
        assert LP.main() == 1 and calls == ["check"], calls
        assert json.load(open(LP.LOCK))["launcher"]["pid"] == os.getpid()
    finally:
        LP.LOCK, LP.check, LP.NEEDS = saved
    ok("one window of the launcher at a time")


def test_a0_size_rule():
    """A0.6's rule for a size: the largest of the offered sizes whose cost, the size times the cost of one unit, is
    within the limit, and none where none is. Worked by hand: at 5 (1.18 + 327.8) s per draw, 1,000 draws cost
    1,000 x 1,644.9 / 3,600 = 456.9 core-hours, 500 cost 228.5 and 250 cost 114.2, so the limit of 200 takes 250; at
    1.18 s per draw 50,000 cost 16.39 core-hours, within 20; at 2 s, 50,000 cost 27.8 and 20,000 cost 11.1, so 20,000.
    Catches: the smallest size taken where a larger one fits, a size taken whose cost is over the limit, the cost
    counted in core-seconds or core-minutes."""
    import stage17_a0 as A0
    r = A0.size_rule(5 * (1.18 + 327.8), (1000, 500, 250), 200.0)
    assert r["chosen"] == 250, r
    assert np.allclose(r["core_hours"], [456.9167, 228.4583, 114.2292], atol=1e-4), r
    r = A0.size_rule(1.18, (50000, 20000, 5000), 20.0)
    assert r["chosen"] == 50000 and abs(r["core_hours"][0] - 16.3889) < 1e-4, r
    r = A0.size_rule(2.0, (50000, 20000, 5000), 20.0)
    assert r["chosen"] == 20000, r
    r = A0.size_rule(14.4, (50000, 20000, 5000), 20.0)          # 5,000 cost exactly 20
    assert r["chosen"] == 5000, r
    r = A0.size_rule(15.0, (50000, 20000, 5000), 20.0)
    assert r["chosen"] is None, r
    ok("A0.6's rule for a size")


# ------------------------------------------------------------------------------------------------ Part B's helpers
def test_partb_bandwidth_and_weighted_quantiles():
    """Part B's bandwidth (D200 (2)): Silverman's rule as R's bw.nrd0, 0.9 min(s, IQR/1.34) n^(-1/5). On 1, ..., 10 the
    sample standard deviation is 3.0276503540974917 and the interquartile range (R's default quantile, numpy's linear)
    4.5, so the bandwidth is 0.9 x 3.0276503540974917 x 10^(-1/5) = 1.7192862; equal weights of any size give the same.
    With weights, the standard deviation is the weighted one with the reliability correction (sum w_i (x_i - m)^2 /
    (1 - sum w_i^2), w normalised), the quartiles the weighted quantiles below, and n Kish's effective size
    (sum w)^2 / sum w^2: weights 2 on 1 to 5 and 1 on 6 to 10 give 9. The weighted quantile interpolates the sorted
    values at positions (S_i - w_i) / (1 - w_i), S_i the cumulative normalised weight, which with equal weights are
    (i - 1)/(n - 1), numpy's linear rule. A run of equal values (IQR 0) falls back to the standard deviation as R does.
    Catches: n where Kish's size belongs, the IQR without its 1.34, the population standard deviation, quantile
    positions that are not the linear rule's."""
    import stage17_partb as PB
    x = np.arange(1.0, 11.0)
    assert close(PB.bandwidth(x), 0.9 * 3.0276503540974917 * 10 ** -0.2, 1e-15), PB.bandwidth(x)
    assert close(PB.bandwidth(x, np.full(10, 3.7)), PB.bandwidth(x), 1e-14)
    rng = np.random.default_rng(31)
    v = rng.normal(size=37)
    for p in (0.0, 0.1, 0.25, 0.5, 0.75, 0.93, 1.0):
        assert close(PB.wquantile(v, np.ones(37), p), float(np.quantile(v, p)), 1e-14), p
    w = np.r_[np.full(5, 2.0), np.ones(5)]
    wn = w / w.sum()
    m = float(np.sum(wn * x))
    s = math.sqrt(float(np.sum(wn * (x - m) ** 2)) / (1.0 - float(np.sum(wn ** 2))))
    q1, q3 = PB.wquantile(x, w, 0.25), PB.wquantile(x, w, 0.75)
    assert close(PB.bandwidth(x, w), 0.9 * min(s, (q3 - q1) / 1.34) * 9.0 ** -0.2, 1e-14)
    pos = (np.cumsum(wn) - wn) / (1.0 - wn)
    assert close(q1, float(np.interp(0.25, pos, x)), 1e-15) and np.all(np.diff(pos) > 0)
    tied = np.r_[np.full(8, 5.0), 1.0, 9.0]
    assert close(PB.bandwidth(tied), 0.9 * float(np.std(tied, ddof=1)) * 10 ** -0.2, 1e-14)
    far = np.r_[np.arange(9.0), 100.0]                  # an outlier: the IQR/1.34 term (3.358) is the smaller
    iqr = float(np.quantile(far, 0.75) - np.quantile(far, 0.25))
    assert close(PB.bandwidth(far), 0.9 * iqr / 1.34 * 10 ** -0.2, 1e-14), (PB.bandwidth(far), iqr)
    ok("Part B's bandwidth and weighted quantiles")


def test_partb_pool_quantiles_intervals_and_ends():
    """The pool's own values (D200 (2) and (3)): its p-quantile is its k-th smallest value, k = ceil(p M) (with M = 500:
    the 5th, 25th and 250th; with M = 498: the 5th, 25th and 249th); its distribution-free 95 % interval for the
    p-quantile is (X_(l), X_(u)), l the largest with P(K <= l - 1) <= 0.025 and u the smallest with P(K <= u - 1) >=
    0.975, K binomial with M and p: with M = 500 the 1st and 11th, the 16th and 36th, and the 228th and 273rd. The
    number taken whole at each end is round(N/6): 8, 17, 25 and 33 at N = 50, 100, 150 and 200. Catches: k = floor
    rather than ceil, the interval's ends one order statistic off, r not the paper's 25 at 150."""
    import stage17_partb as PB
    v = np.arange(500.0)[::-1] * 3.0
    assert [PB.pool_quantile(v, p) for p in (0.01, 0.05, 0.5)] == [12.0, 72.0, 747.0]
    assert [PB.pool_quantile(np.arange(498.0), p) for p in (0.01, 0.05, 0.5)] == [4.0, 24.0, 248.0]
    assert [PB.pool_interval(500, p) for p in (0.01, 0.05, 0.5)] == [(1, 11), (16, 36), (228, 273)]
    assert [PB.r_of(N) for N in PB.SIZES] == [8, 17, 25, 33] and PB.SIZES == (50, 100, 150, 200)
    ok("the pool's quantiles and intervals, and the ends taken whole")


def _stand_in_pool(M=300, seed=41):
    """A stand-in pool for Part B's bookkeeping: X and Y rising together with noise, no tie."""
    g = np.random.default_rng(seed)
    X = np.sort(g.uniform(2000.0, 10000.0, M))
    Y = 4000.0 + 0.4 * X + g.normal(0.0, 300.0, M)
    return X, Y


def test_partb_item1_one_repetition():
    """One repetition of each of Part B item 1's four ways (D200 (2)) on a stand-in pool of 300: the random way's N
    indices are those of numpy's choice without replacement from the stream [20261207, 5, N, k, 0], with equal
    weights; the uniform and optimal ways hold the r smallest and r largest X whole and N distinct draws; the tail
    way is made on the optimal way's sample of the same repetition (the same indices and weights) and differs from it
    by the estimate alone; a repetition made again is the same; and each estimate's quantiles are those of its own
    distribution function; the tail way's estimate is eq. (4.1) with the lower tail alone and the others' the kernel
    estimate, each with `bandwidth` of its weighted sample. Catches: the repetitions' streams not the registered ones,
    the random way drawing with repeats, the tail fit made on a sample of its own, the ends not taken whole, the
    uniform way given the optimal proposal, both tails fitted where the lower alone is registered."""
    import stage17_partb as PB
    X, Y = _stand_in_pool()
    S = PB.setup(X, Y)
    N, k = 50, 3
    r = PB.r_of(N)
    out = {w: PB.one(w, S, N, k) for w in PB.WAYS}
    exp = np.random.default_rng([20261207, 5, N, k, 0]).choice(X.size, N, replace=False)
    assert np.array_equal(out["random"]["idx"], exp) and np.all(out["random"]["w"] == 1.0)
    order = np.argsort(X, kind="mergesort")
    for w in ("uniform", "optimal", "tail"):
        idx = out[w]["idx"]
        assert idx.size == N and np.unique(idx).size == N, w
        assert set(order[:r]) <= set(idx) and set(order[-r:]) <= set(idx), w
    assert np.array_equal(out["tail"]["idx"], out["optimal"]["idx"]) and np.array_equal(out["tail"]["w"], out["optimal"]["w"])
    assert not np.array_equal(out["uniform"]["idx"], out["optimal"]["idx"])
    assert out["tail"]["q"] != out["optimal"]["q"]
    fit = MF.fit_plr(X, Y)
    for w, w_i, prop in (("uniform", 1, lambda a, b: MF.Uniform(a, b)),
                         ("optimal", 2, lambda a, b: MF.plr_proposal(fit, S["f_X"], a, b))):
        e = MF.algorithm1(X, N, r, r, prop, np.random.default_rng([20261207, 5, N, k, w_i]), S["f_X"])
        assert np.array_equal(out[w]["idx"], e[0]) and np.array_equal(out[w]["w"], e[3]), w
    Ys, wt = Y[out["tail"]["idx"]], out["tail"]["w"]
    g = np.linspace(Ys.min() - 500.0, Ys.max() + 500.0, 41)
    ref = MF.Modified(Ys, wt, PB.bandwidth(Ys, wt), r, None)
    assert np.allclose(out["tail"]["cdf"](g), ref.cdf(g), rtol=0, atol=1e-14)
    assert np.allclose(out["optimal"]["cdf"](g), MF.kde_cdf(g, Ys, wt, PB.bandwidth(Ys, wt)), rtol=0, atol=1e-14)
    again = PB.one("optimal", S, N, k)
    assert np.array_equal(again["idx"], out["optimal"]["idx"]) and again["q"] == out["optimal"]["q"]
    for w in PB.WAYS:
        F_at_q = out[w]["cdf"](np.array(out[w]["q"]))
        assert np.allclose(F_at_q, PB.P_LEVELS, atol=1e-8), (w, F_at_q)
    ok("one repetition of Part B item 1's four ways")


def test_partb_item1_errors_and_gains():
    """Part B item 1's scoring (D200 (2)): over the repetitions, the root mean square error of each estimate's
    p-quantile against the pool's own (its k-th smallest Y) and of its distribution function at that value against p,
    and the gain of a way over random choice, the random way's error divided by the way's. Checked against the
    repetitions themselves, computed again here from `one`, on the stand-in pool with 4 repetitions at N = 50.
    Catches: the error taken against the sample's quantile rather than the pool's, a mean error where the root mean
    square belongs, the gain inverted."""
    import stage17_partb as PB
    X, Y = _stand_in_pool()
    S = PB.setup(X, Y)
    t = PB.item1(X, Y, n_reps=4, sizes=(50,))
    for w in PB.WAYS:
        reps = [PB.one(w, S, 50, k) for k in range(4)]
        for j, p in enumerate(PB.P_LEVELS):
            qp = PB.pool_quantile(Y, p)
            e_q = math.sqrt(np.mean([(r["q"][j] - qp) ** 2 for r in reps]))
            e_F = math.sqrt(np.mean([(r["F"][j] - p) ** 2 for r in reps]))
            row = t["rows"][(w, 50, p)]
            assert close(row["rmse_q"], e_q, 1e-12) and close(row["rmse_F"], e_F, 1e-12), (w, p, row, e_q, e_F)
            if w != "random":
                ref = t["rows"][("random", 50, p)]
                assert close(row["gain_q"], ref["rmse_q"] / row["rmse_q"], 1e-12), (w, p)
    ok("Part B item 1's errors and gains")


def test_partb_item2_driver_records_and_resumes():
    """Part B item 2's driver (D200 (3)) on a reduced population with stand-in searches: the population is the new
    draws' recorded E2, a zero entering as 0 J and an above or failed search left out and counted, and the driver
    refuses to start while any new draw's E2 is missing; it runs the paper's Algorithm 2 from the stream
    [20261207, 4], one EX search per chosen draw, each recorded; started again it replays the algorithm from the
    records and searches nothing again; and a chosen draw whose EX search fails stops the item, recorded as not
    completed. Catches: a failed E2 entered as a value, the start before the population is complete, a search made
    again on a restart, a failed EX entered as a value, the algorithm's stream not the registered one."""
    import stage17_partb as PB
    saved = (RUN.RUNS, RUN.N0, MD.threshold, PB.RES)
    tmp = tempfile.mkdtemp(prefix="s17alg2_")
    calls = []

    def fake_ex(model, test, draw, log=None, label=None):
        calls.append(MD.draw_key(draw))
        r = _fake_threshold(model, test, draw, log, label)
        if draw["h_c"] > 3650.0 and fake_ex.fail:
            r = dict(r, status="failed", E_J=None, hi_J=None, error="stand-in")
        return r
    fake_ex.fail = False
    try:
        RUN.RUNS = tmp
        RUN.N0 = 400
        PB.RES = tmp
        MD.threshold = fake_ex
        d = os.path.join(tmp, "partb")
        os.makedirs(d)
        draws = MD.new_draws(400)
        for j in range(400):
            if j == 7:
                continue
            st, E = ("bracket", 1000.0 + 3.0 * j + draws[j]["h_c"])
            if j == 3:
                st, E = "zero", 0.0
            if j in (11, 12):
                st, E = ("above", None) if j == 11 else ("failed", None)
            RUN._append(os.path.join(d, "lumped_w1.jsonl"), {"j": j, "status": st, "E_J": E})
        try:
            PB.run_alg2(N=30, r=5, n0=5)
        except RuntimeError:
            pass
        else:
            raise AssertionError("started with a new draw's E2 missing")
        RUN._append(os.path.join(d, "lumped_w2.jsonl"), {"j": 7, "status": "bracket", "E_J": 1500.0})
        X, J, counts = PB.alg2_population()
        assert X.size == 398 and counts == {"bracket": 397, "zero": 1, "above": 1, "failed": 1}, counts
        assert 3 in J and 11 not in J and 12 not in J and X[list(J).index(3)] == 0.0
        res = PB.run_alg2(N=30, r=5, n0=5)
        assert res["status"] == "completed" and len(calls) == 35 and len(res["sample_j"]) == 30, (res["status"], len(calls))
        ref = MF.algorithm2_pool(X, 30, 5, 5, 5, lambda x: MF.kde_pdf(x, X, np.ones(X.size), PB.bandwidth(X)),
                                 lambda i: _fake_threshold("section", RUN.PT, draws[J[i]])["E_J"],
                                 np.random.default_rng([20261207, 4]))
        assert [J[i] for i in ref[0]] == res["sample_j"] and np.allclose(ref[4], res["w"], rtol=1e-12, atol=0)
        n_before = len(calls)
        again = PB.run_alg2(N=30, r=5, n0=5)
        assert len(calls) == n_before and again["sample_j"] == res["sample_j"]
        fake_ex.fail = True
        for f in os.listdir(d):
            if f.startswith("alg2"):
                os.remove(os.path.join(d, f))
        res = PB.run_alg2(N=30, r=5, n0=5)
        if res["status"] == "stopped":
            assert res["stopped_at"]["status"] == "failed" and draws[res["stopped_at"]["j"]]["h_c"] > 3650.0
        else:
            assert all(draws[j]["h_c"] <= 3650.0 for j in res["sample_j"] + res["init_j"])
    finally:
        RUN.RUNS, RUN.N0, MD.threshold, PB.RES = saved
    ok("Part B item 2's driver: its population, records and restart")


def test_partb_item2_driver_with_runs_ahead():
    """Part B item 2's driver with runs made ahead (D210): asked for `ahead` workers it makes one pool of them, makes
    every new search by `threshold_ahead` with that pool and the record of unused runs beside the run log
    (results/stage17_runs/partb_alg2/ahead_unused.jsonl), and shuts the pool down at its end; the sample and weights
    are those it makes without. Catches: the searches made one run at a time when runs ahead are asked for, the pool
    left running, a pool of another size, the unused runs recorded in the run log's directory under a run log's
    name."""
    import stage17_partb as PB
    from concurrent.futures import ThreadPoolExecutor
    saved = (RUN.RUNS, RUN.N0, MD.threshold, MD.threshold_ahead, PB.RES, PB._pool)
    seen = {"one": 0, "ahead": [], "pools": []}

    def fake_one(model, test, draw, log=None, label=None):
        seen["one"] += 1
        return _fake_threshold(model, test, draw, log, label)

    def fake_ahead(model, test, draw, log, label, pool, unused):
        seen["ahead"].append((pool, unused))
        return _fake_threshold(model, test, draw, log, label)

    def fake_pool(n):
        p = ThreadPoolExecutor(max_workers=n)
        seen["pools"].append((n, p))
        return p

    out = {}
    try:
        MD.threshold, MD.threshold_ahead, PB._pool = fake_one, fake_ahead, fake_pool
        RUN.N0 = 400
        draws = MD.new_draws(400)
        for ahead in (0, 3):
            tmp = tempfile.mkdtemp(prefix="s17alg2ahead_")
            RUN.RUNS, PB.RES = tmp, tmp
            d = os.path.join(tmp, "partb")
            os.makedirs(d)
            for j in range(400):
                RUN._append(os.path.join(d, "lumped_w1.jsonl"),
                            {"j": j, "status": "bracket", "E_J": 1000.0 + 3.0 * j + draws[j]["h_c"]})
            out[ahead] = PB.run_alg2(N=30, r=5, n0=5, ahead=ahead)
            if ahead:
                assert seen["one"] == 35 and len(seen["ahead"]) == 35, (seen["one"], len(seen["ahead"]))
                assert len(seen["pools"]) == 1 and seen["pools"][0][0] == 3, seen["pools"]
                p = seen["pools"][0][1]
                assert all(q is p for q, _u in seen["ahead"]) and p._shutdown, "the pool not the one made, or left running"
                u = os.path.join(tmp, "partb_alg2", "ahead_unused.jsonl")
                assert all(un == u for _q, un in seen["ahead"]), seen["ahead"][0][1]
            else:
                assert seen["one"] == 35 and not seen["ahead"] and not seen["pools"], seen
        assert out[0]["status"] == out[3]["status"] == "completed"
        assert out[0]["sample_j"] == out[3]["sample_j"] and out[0]["w"] == out[3]["w"]
    finally:
        RUN.RUNS, RUN.N0, MD.threshold, MD.threshold_ahead, PB.RES, PB._pool = saved
    ok("Part B item 2's driver with runs made ahead: one pool, every search by it, the same sample")


def test_partb_item2_score():
    """Part B item 2's scoring (D200 (3); P7): the estimate is eq. (4.1) with the lower tail alone (r = 25) on the
    algorithm's weighted values, the kernel estimate beside it; each of its 1 %, 5 % and 50 % quantiles is inside when
    it lies between the pool's l-th and u-th smallest EX (ends included), (l, u) the distribution-free 95 % interval
    for that quantile of M values; the 0.1 % quantile is reported and scored against nothing. Catches: the interval's
    ends taken from the estimate's sample rather than the pool, an end equal to the estimate counted outside, the
    kernel estimate scored where the lower tail fit is registered."""
    import stage17_partb as PB
    g = np.random.default_rng(43)
    pool = np.sort(g.normal(7000.0, 500.0, 500))
    y = g.normal(7000.0, 500.0, 150)
    w = g.uniform(0.5, 1.5, 150)
    sc = PB.score_alg2(y, w, pool)
    est = MF.Modified(y, w, PB.bandwidth(y, w), 25, None)
    for j, p in enumerate((0.01, 0.05, 0.5)):
        l, u = PB.pool_interval(500, p)
        row = sc["scored"][j]
        q = MF.quantile_of(est.cdf, p, y.min(), y.max())
        assert close(row["estimate_J"], q, 1e-9) and row["interval_J"] == [pool[l - 1], pool[u - 1]], row
        assert row["inside"] == (pool[l - 1] <= q <= pool[u - 1])
    assert close(sc["q001_J"], MF.quantile_of(est.cdf, 0.001, y.min(), y.max()), 1e-9)
    kq = MF.quantile_of(lambda v: MF.kde_cdf(v, y, w, PB.bandwidth(y, w)), 0.05, y.min(), y.max())
    assert close(sc["kernel_only"][1], kq, 1e-9)
    l, u = PB.pool_interval(500, 0.05)
    edge = PB.score_alg2(y, w, pool, _override_q=[None, pool[u - 1], None])
    assert edge["scored"][1]["inside"] is True
    ok("Part B item 2's score against the pool's intervals")


# ------------------------------------------------------------------------------------------------ Part A's statistics
def test_parta_distribution_and_bounds():
    """The probability of runaway against delivered heat (predictions, How each statistic is computed): the fraction
    of the draws that enter whose threshold is at most E, a zero entering at 0 J, an above in the denominator only, a
    failed search left out, with the two bounds that count every failed draw as running away at 0 J and as never.
    Worked by hand on six draws (1,000 and 3,000 J, a zero, an above, a failed search, 2,000 J): at 1,500 J, 2 of 5
    (the zero and 1,000 J), bounds 2/6 and 3/6; at 0 J, 1 of 5; at 1e9 J, 4 of 5. The band resamples the draws with
    replacement and is the 2.5 and 97.5 percentiles. Catches: an above left out of the denominator, a failed search
    counted, a zero entered as missing, the bounds swapped."""
    import stage17_parta as PA
    v = np.array([1000.0, 3000.0, 0.0, np.nan, np.nan, 2000.0])
    st = ["bracket", "bracket", "zero", "above", "failed", "bracket"]
    F, lo, hi = PA.distribution(v, st, np.array([0.0, 1500.0, 1e9]))
    assert np.allclose(F, [1 / 5, 2 / 5, 4 / 5]) and np.allclose(lo, [1 / 6, 2 / 6, 4 / 6]), (F, lo)
    assert np.allclose(hi, [2 / 6, 3 / 6, 5 / 6]), hi
    g = np.array([500.0, 2500.0])
    b = PA.band(v, st, g, n_boot=400, seed=[1, 2])
    rng = np.random.default_rng([1, 2])
    Fs = []
    for _ in range(400):
        i = rng.integers(0, 6, 6)
        Fs.append(PA.distribution(v[i], [st[k] for k in i], g)[0])
    assert np.allclose(b[0], np.nanpercentile(Fs, 2.5, axis=0)) and np.allclose(b[1], np.nanpercentile(Fs, 97.5, axis=0))
    ok("Part A's distribution function, its bounds and its band")


def test_parta_order_statistics_with_aboves():
    """Spearman's rank correlation and the fraction with EX above E2 (predictions): an above ranks above every finite
    value, aboves tied with each other; a failed search leaves its draw out of both; a zero enters as 0 J. The
    weighted quantile of the contact's sensitivity is the smallest value whose weighted share of the draws reaches p,
    which with equal weights is the pool's k-th smallest, k = ceil(p M). Catches: an above entered as missing, a draw
    with a failed search kept, EX > E2 counted with >=, the weighted median as an interpolation."""
    import stage17_parta as PA
    E2 = np.array([1.0, 2.0, 3.0, 4.0, np.nan, 6.0, 0.0])
    s2 = ["bracket"] * 4 + ["failed", "bracket", "zero"]
    EX = np.array([2.0, 1.0, np.nan, 5.0, 1.0, 6.0, 0.5])
    sx = ["bracket", "bracket", "above", "bracket", "bracket", "bracket", "bracket"]
    rho, m = PA.spearman(E2, s2, EX, sx)
    from scipy import stats as _st
    ref = _st.spearmanr([1, 2, 3, 4, 6, 0], [2, 1, np.inf, 5, 6, 0.5])[0]
    assert m == 6 and close(rho, ref, 1e-12), (rho, ref, m)
    frac, m = PA.fraction_above(EX, sx, E2, s2)
    assert m == 6 and close(frac, 4 / 6, 1e-15), (frac, m)     # draws 1, 3 (above), 4 and 7 (0.5 > 0); not 6 = 6
    v = np.arange(1.0, 501.0)
    assert PA.weighted_quantile(v, np.ones(500), 0.5) == 250.0 and PA.weighted_quantile(v, np.ones(500), 0.05) == 25.0
    w = np.r_[np.full(250, 1.0), np.full(250, 3.0)]
    assert PA.weighted_quantile(v, w, 0.5) == 334.0           # 250 + 3 k >= 500: k = 84
    ok("Part A's rank correlation, its fraction above, and the weighted quantile")


# ------------------------------------------------------------------------------------------------ the analysis of the runs
def test_analysis_loads_part_a_in_the_design_order():
    """Part A's records read back as arrays in the design's order (`stage17_analysis.load_part_a`): sample by sample,
    draw i of a sample at position i, E2 from the lumped search and EX from the cross-section's, the pool A then B
    as `stage17_models.pool_draw` orders it, a sample complete only when both of every draw's searches are recorded.
    Catches: the two models swapped, the samples mixed, B before A in the pool, a sample with a search missing taken
    as complete."""
    import stage17_analysis as AN
    saved = (RUN.RUNS, dict(RUN.N_PART_A), MD.threshold)
    tmp = tempfile.mkdtemp(prefix="s17an_")
    try:
        RUN.RUNS = tmp
        RUN.N_PART_A[RUN.PT] = 3
        RUN.N_PART_A[RUN.ST] = 2
        MD.threshold = _fake_threshold
        RUN.work_a(1, 2)
        part = AN.load_part_a(RUN.PT)
        flags = {s: part["samples"][s]["complete"] for s in RUN.SAMPLES}
        assert flags == {"A": True, "B": False, "AK": False, "AR": False, "AC": False}, flags
        RUN.work_a(2, 2)
        part = AN.load_part_a(RUN.PT)
        D = MD.design(3)
        assert part["n"] == 3 and all(part["samples"][s]["complete"] for s in RUN.SAMPLES)
        for s in RUN.SAMPLES:
            S = part["samples"][s]
            for i in range(3):
                assert S["E2"][i] == 1000.0 + D[s][i]["h_c"] and S["EX"][i] == 9000.0 - 2.0 * D[s][i]["h_c"], (s, i)
                assert S["E2_status"][i] == "bracket" and S["draws"][i] == D[s][i]
        P = AN.pool(part)
        assert [d["h_c"] for d in P["draws"]] == [MD.pool_draw(D, j)["h_c"] for j in range(6)]
        assert np.array_equal(P["EX"], np.array([9000.0 - 2.0 * MD.pool_draw(D, j)["h_c"] for j in range(6)]))
        assert AN.load_part_a(RUN.ST)["n"] == 2
    finally:
        RUN.RUNS, MD.threshold = saved[0], saved[2]
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("Part A's records read back in the design's order")


def test_analysis_draws_compared_by_value():
    """A record's draw is the design's when its values are (`stage17_analysis.same_draw`): the same names, the
    kinetic columns equal, every other value within a relative 1e-12. The laptop's C library computes the contact's
    exp differently in the last bit from this machine's for 4 of the pool's 500 draws, which changes a record's key,
    a hash of the values, and not its draw (D207). Part A's and Part C's loaders take such a record and refuse one
    whose contact differs by a relative 1e-9 or whose kinetic columns differ. Catches: the hash compared again in
    either loader, a tolerance that takes another draw, an absolute tolerance, the kinetic columns not compared, a
    draw with a value the design's lacks taken."""
    import stage17_analysis as AN
    d = MD.design(3)["A"][1]
    rec = json.loads(json.dumps(d))                          # as the records hold it: the kinetic columns a list
    bit = dict(rec, h_c=math.nextafter(rec["h_c"], math.inf))
    assert AN.same_draw(rec, d) and AN.same_draw(bit, d) and MD.draw_key(bit) != MD.draw_key(d)
    other_kin = dict(rec, kin=[rec["kin"][0] + 1] + list(rec["kin"][1:]))
    for bad in (dict(rec, h_c=rec["h_c"] * (1 + 1e-9)), dict(rec, k_z=rec["k_z"] * (1 - 1e-9)), other_kin,
                {k: v for k, v in rec.items() if k != "c_roll"}, dict(rec, extra=1.0)):
        assert not AN.same_draw(bad, d), bad
    saved = (RUN.RUNS, dict(RUN.N_PART_A), MD.threshold)
    tmp = tempfile.mkdtemp(prefix="s17draw_")
    try:
        RUN.RUNS = tmp
        RUN.N_PART_A[RUN.PT] = 3
        RUN.N_PART_A[RUN.ST] = 2
        MD.threshold = _fake_threshold
        RUN.work_a(1, 1)
        d_a = os.path.join(tmp, "parta")
        paths = [os.path.join(d_a, f) for f in sorted(os.listdir(d_a)) if f.startswith("thr_w")]
        lines = {p_: [json.loads(x) for x in open(p_) if x.strip()] for p_ in paths}

        def rewrite(h_c):                    # PT's lumped record of A 1 at another contact, named as the laptop does
            for p_, recs in lines.items():
                with open(p_, "w") as f:
                    for r in recs:
                        if (r["model"], r["test"], r["sample"], r["i"]) == ("lumped", RUN.PT, "A", 1):
                            r = dict(r, draw=dict(r["draw"], h_c=h_c))
                            r["draw_key"] = MD.draw_key(r["draw"])
                        f.write(json.dumps(r) + "\n")
        rewrite(bit["h_c"])
        part = AN.load_part_a(RUN.PT)
        assert part["samples"]["A"]["E2_status"][1] == "bracket" and part["samples"]["A"]["complete"]
        rewrite(rec["h_c"] * (1 + 1e-9))
        try:
            AN.load_part_a(RUN.PT)
            raise AssertionError("Part A: a record of another draw taken")
        except RuntimeError as e:
            assert "not the design's draw" in str(e), e
        os.makedirs(os.path.join(tmp, "partc"))

        def c_record(draw):                  # Part C's record of pool position 1, A's draw 1
            r = {"model": "resolved", "test": RUN.PT, "pool": 1, "status": "bracket", "E_J": 5000.0, "draw": draw,
                 "draw_key": MD.draw_key(draw)}
            with open(os.path.join(tmp, "partc", "thr_w1.jsonl"), "w") as f:
                f.write(json.dumps(r) + "\n")
        c_record(bit)
        assert AN.part_c_inputs(6)["E3_status"][1] == "bracket"
        c_record(other_kin)
        try:
            AN.part_c_inputs(6)
            raise AssertionError("Part C: a record of another draw taken")
        except RuntimeError as e:
            assert "not the design's draw" in str(e), e
    finally:
        RUN.RUNS, MD.threshold = saved[0], saved[2]
        RUN.N_PART_A.clear(); RUN.N_PART_A.update(saved[1])
    ok("a record's draw compared with the design's by value")


def test_limit_count_of_part_a():
    """The count of D203 (5) on stand-in records (`stage17_limit_count.count`): each run of PT-Exp4's Part A counted
    at its wall time divided by 1.40 where the laptop made it and as it is where this machine made it, ST-Exp3's runs
    not counted, the limit passed by the run that takes the total above it (reaching it is not passing it), and the
    samples kept the longest run of A and B, then AK, AR and AC, whose searches had all ended by then; under the
    limit every sample is kept, a sample with a search missing is not complete, and a run on another machine is
    refused. Catches: the laptop's hours multiplied by 1.40, this machine's divided, ST-Exp3's runs counted, the
    limit passed when reached, a sample's end taken at its first search, a sample kept after one before it was left
    out, a sample with a search missing taken as complete."""
    import stage17_limit_count as LC
    L, V, PT_, ST_ = "LAPTOP-L491N5O5", "vm", RUN.PT, RUN.ST

    def run(host, test, wall_s, t):
        return {"machine": {"host": host}, "test": test, "out": {"wall_s": float(wall_s)}, "finished_utc": t}
    runs = [run(V, PT_, 7200, "2026-12-07T10:00:00Z"),       # 2 h here: 2
            run(L, PT_, 10080, "2026-12-07T12:00:00Z"),      # 2.8 laptop hours: 2.8 / 1.4 = 2, so 4
            run(L, ST_, 360000, "2026-12-07T12:30:00Z"),     # ST-Exp3: not counted
            run(V, PT_, 3600, "2026-12-07T13:00:00Z"),       # 5
            run(V, PT_, 1800, "2026-12-07T14:00:00Z")]       # 5.5

    def searches(ends, n=2):                    # each sample's lumped searches end an hour before its last
        out = {}
        for s_, t in ends.items():
            first = "%s%02d%s" % (t[:11], int(t[11:13]) - 1, t[13:])
            for i in range(n):
                out[("lumped", PT_, s_, i)] = {"finished_utc": first}
                out[("section", PT_, s_, i)] = {"finished_utc": t}
                out[("lumped", ST_, s_, i)] = {"finished_utc": "2026-12-09T00:00:00Z"}
        return out
    ends = {"A": "2026-12-07T11:00:00Z", "B": "2026-12-07T12:30:00Z", "AK": "2026-12-07T12:59:59Z",
            "AR": "2026-12-07T13:00:01Z", "AC": "2026-12-07T11:30:00Z"}
    c = LC.count(runs, searches(ends), 2, limit_h=4.5)
    assert c["counted_h"] == 5.5 and c["measured_h"] == {L: 2.8, V: 3.5} and c["runs"] == 4, c
    assert c["passed_at"] == "2026-12-07T13:00:00Z" and c["kept"] == ["A", "B", "AK"], c
    c = LC.count(runs, searches(ends), 2, limit_h=2.0)
    assert c["passed_at"] == "2026-12-07T12:00:00Z" and c["kept"] == [], c      # reached at 10:00, passed at 12:00
    c = LC.count(runs, searches(ends), 2, limit_h=6.0)
    assert c["passed_at"] is None and c["kept"] == ["A", "B", "AK", "AR", "AC"], c
    gone = searches(ends)
    del gone[("lumped", PT_, "AK", 1)]
    assert LC.count(runs, gone, 2, limit_h=6.0)["kept"] == ["A", "B"]
    try:
        LC.count(runs + [run("elsewhere", PT_, 60, "2026-12-07T15:00:00Z")], searches(ends), 2)
        raise AssertionError("a run on an unknown machine counted")
    except ValueError:
        pass
    ok("the count of D203 (5) on Part A's records")


def test_analysis_pool_statistics_by_hand():
    """The pool's statistics (predictions, How each statistic is computed), worked by hand on eight draws. EX: 1,500,
    1,800, 900, an above, 4,100, 2,000, 4,500 and 7,000 J; E2: 1,000, 2,000, a zero, 3,000, 4,000, a failed search,
    5,000 and 6,000 J; contact weights 1 except 9 for the last draw. Quantiles of EX, k = ceil(p M) with M = 8 and the
    above last: the 1 % and 5 % are the smallest, 900 J, the median the 4th, 2,000 J; with EX at nominal 2,000 J the
    5 % quantile lies 0.55 below it. Weighted by the contact, the median is the smallest value whose share reaches
    half: 7,000 J (shares 1/16 to 6/16, then 15/16), 2.5 above the unweighted. The distribution function of EX at
    1,000 and 2,000 J: 1/8 and 4/8, weighted 1/16 and 4/16; of E2 (the failed search out, the zero at 0 J): 2/7 and
    3/7. EX above E2 in 5 of the 7 draws where neither failed. Catches: the above left out of M, the failed draw kept,
    the quantile's k off by one, the weights not applied, the median's relative difference against the wrong value."""
    import stage17_analysis as AN
    EX = np.array([1500.0, 1800.0, 900.0, np.nan, 4100.0, 2000.0, 4500.0, 7000.0])
    sx = ["bracket", "bracket", "bracket", "above", "bracket", "bracket", "bracket", "bracket"]
    E2 = np.array([1000.0, 2000.0, 0.0, 3000.0, 4000.0, np.nan, 5000.0, 6000.0])
    s2 = ["bracket", "bracket", "zero", "bracket", "bracket", "failed", "bracket", "bracket"]
    hc = np.array([1.0] * 7 + [9.0])
    st = AN.pool_statistics(E2, s2, EX, sx, hc, 2000.0, grid=np.array([1000.0, 2000.0]), n_boot=50)
    q = st["quantiles"]["EX"]
    assert [q[k]["value_J"] for k in ("0.01", "0.05", "0.5")] == [900.0, 900.0, 2000.0], q
    assert [q[k]["k"] for k in ("0.01", "0.05", "0.5")] == [1, 1, 4] and st["M"]["EX"] == 8 and st["M"]["E2"] == 7
    assert close(st["q05_below_nominal_EX"], 0.55, 1e-12)
    assert st["quantiles_weighted"]["EX"]["0.5"]["value_J"] == 7000.0
    assert close(st["median_weighted_vs_unweighted_EX"], 2.5, 1e-12)
    assert np.allclose(st["F"]["EX"]["F"], [1 / 8, 4 / 8]) and np.allclose(st["F"]["E2"]["F"], [2 / 7, 3 / 7])
    assert np.allclose(st["F_weighted"]["EX"], [1 / 16, 4 / 16]), st["F_weighted"]["EX"]
    assert close(st["fraction_EX_above_E2"]["fraction"], 5 / 7, 1e-15) and st["fraction_EX_above_E2"]["draws"] == 7
    assert st["failed"] == {"E2": 1, "EX": 0}
    rho, m = __import__("stage17_parta").spearman(E2, s2, EX, sx)
    assert st["spearman"] == {"rho": rho, "draws": m}
    nb = AN.not_bracketing(["bracket", "zero", "above", "failed", "bracket", "bracket", "bracket", "bracket"])
    assert nb == {"searches": 8, "zero": 1, "above": 1, "failed": 1, "fraction": 3 / 8}, nb
    ok("the pool's statistics, worked by hand")


def test_analysis_shares_wiring():
    """Part A's shares (predictions): E2, EX and EX/E2 from the five samples, the samples A with K, then R, then C
    taken from B in that order, intervals from the stream [20261207, 7]. On the design's draws with E2 a function of
    the contact alone and EX one of the specific heat alone, C owns E2 and R owns EX. Catches: the samples given to
    the estimator in another order, the ratio formed the wrong way up, the seed of the intervals not the registered
    one."""
    import stage17_analysis as AN
    D = MD.design(250)
    samples = {}
    for s in RUN.SAMPLES:
        h = np.array([d["h_c"] for d in D[s]])
        c = np.array([d["c_roll"] for d in D[s]])
        samples[s] = {"E2": 1000.0 + h, "E2_status": ["bracket"] * 250, "EX": 5.0 * c, "EX_status": ["bracket"] * 250,
                      "complete": True}
    sh = AN.part_a_shares(samples, n_boot=20)
    K, R, C = 0, 1, 2
    assert sh["E2"]["first_order"][C] > 0.85 and max(sh["E2"]["first_order"][K], sh["E2"]["first_order"][R]) < 0.15
    assert sh["EX"]["first_order"][R] > 0.85 and max(sh["EX"]["first_order"][K], sh["EX"]["first_order"][C]) < 0.15
    y = {s: (samples[s]["EX"] / samples[s]["E2"]) for s in RUN.SAMPLES}
    ref = SH.shares_from_outputs(y["A"], y["B"], [y["AK"], y["AR"], y["AC"]], n_boot=20, seed=[20261207, 7])
    assert sh["ratio"]["first_order"] == ref["first_order"] and sh["ratio"]["total"] == ref["total"]
    assert sh["ratio"]["first_order_interval"] == ref["first_order_interval"]
    assert sh["ratio"]["total_interval"] == ref["total_interval"]
    ok("Part A's shares wired to the five samples in order")


def test_analysis_part_b1_keeps_every_repetition():
    """Part B item 1's record keeps every repetition's estimates (its quantiles and its distribution function at the
    pool's quantiles) by way and size, and the pool positions of the population, so that the independent check (V3)
    can recompute every error from them. Catches: the repetitions dropped, a repetition of another way or size kept
    under a key, the positions not carried."""
    import stage17_analysis as AN
    import stage17_partb as PB
    g = np.random.default_rng(9)
    X = g.uniform(2000.0, 9000.0, 300)
    Y = 0.8 * X + 3000.0 + g.normal(0.0, 100.0, 300)
    keep = list(range(0, 600, 2))
    saved = AN.b1_population
    AN.b1_population = lambda test: {"X": X, "Y": Y, "positions": keep, "left_out": 300}
    try:
        out = AN.part_b1(AN.PT, n_reps=3, sizes=(50,))
    finally:
        AN.b1_population = saved
    assert out["positions"] == keep and out["left_out"] == 300
    S = PB.setup(X, Y)
    for way in PB.WAYS:
        reps = out["reps"]["%s|50" % way]
        assert len(reps) == 3
        for k in range(3):
            r = PB.one(way, S, 50, k)
            assert reps[k]["q"] == [float(v) for v in r["q"]] and reps[k]["F"] == [float(v) for v in r["F"]], (way, k)
    ok("Part B item 1's record keeps every repetition")


def test_analysis_part_c_by_hand():
    """Part C's statistics (predictions), worked by hand on fourteen pool positions: the random set 0 to 9 and the
    lowest set 10, 11 and 0. d = E3/EX - 1; an above E3 enters with d infinite; a failed E3 is left out and counted.
    In the random set d is 0.02, -0.04, infinite, 0.08, 0.20, none (failed), 0.02, 0.05, 0 and 0.05, so the median of
    |d| over nine is 0.05 and 7 of 9 lie within 0.10; in the lowest set d is 0.10, 0.12 and 0.02 (median 0.10), and
    E3 lies above EX in all three. The fits of E3 on EX and on E2 leave out every draw with an above or a failed
    search among the three and use the other eight of the random set, the residuals' standard deviation with
    divisor n - 1. Catches: an above E3 left out rather than infinite, the failed draw kept, the lowest set's median
    over the random set, a fit given a draw whose search did not end in a value, the standard deviation with divisor
    n."""
    import stage17_analysis as AN
    EX = np.array([1000.0, 2000.0, 3000.0, 4000.0, 5000.0, 6000.0, 7000.0, 8000.0, 9000.0, 10000.0, 500.0, 600.0,
                   11000.0, 12000.0])
    E3 = np.array([1020.0, 1920.0, np.nan, 4320.0, 6000.0, np.nan, 7140.0, 8400.0, 9000.0, 10500.0, 550.0, 672.0,
                   np.nan, np.nan])
    s3 = ["bracket", "bracket", "above", "bracket", "bracket", "failed"] + ["bracket"] * 6 + [None, None]
    E2 = np.array([800.0, 1500.0, 2500.0, 3500.0, 3900.0, 4000.0, 5200.0, 6100.0, 7000.0, 8300.0, 400.0, 450.0,
                   9000.0, 9500.0])
    sx = ["bracket"] * 14
    s2 = ["bracket"] * 14
    c = AN.part_c_statistics(E3, s3, EX, sx, E2, s2, list(range(10)), [10, 11, 0])
    r = c["random"]
    assert r["searches"] == 10 and r["failed"] == 1 and r["above"] == 1 and r["used"] == 9, r
    assert close(r["median_abs_d"], 0.05, 1e-12) and close(r["fraction_abs_d_le_0.10"], 7 / 9, 1e-15), r
    lo = c["lowest"]
    assert close(lo["median_abs_d"], 0.10, 1e-12) and close(lo["fraction_E3_above_EX"], 1.0, 0), lo
    keep = [0, 1, 3, 4, 6, 7, 8, 9]
    for key, X in (("EX", EX), ("E2", E2)):
        f = MF.fit_plr(X[keep], E3[keep])
        res = E3[keep] - MF.plr_eval(f, X[keep])
        assert close(r["residual_sd_on_" + key], float(np.std(res, ddof=1)), 1e-9), (key, r)
    assert r["fit_draws"] == 8 and r["residual_sd_on_E2"] > 0
    assert close(r["sd_ratio_EX_over_E2"], r["residual_sd_on_EX"] / r["residual_sd_on_E2"], 1e-15)
    import stage17_parta as PA
    assert r["spearman_E3_EX"]["rho"] == PA.spearman(E3[:10], s3[:10], EX[:10], sx[:10])[0]
    assert r["spearman_E3_E2"]["rho"] == PA.spearman(E3[:10], s3[:10], E2[:10], s2[:10])[0]
    ok("Part C's statistics, worked by hand")


def _score_stats(**over):
    """A stand-in for the statistics the scorecard reads, every prediction holding; `over` changes one entry."""
    sh = lambda K, R, C: {"first_order": [K, R, C], "total": [K + 0.01, R + 0.01, C + 0.01]}
    A = {RUN.PT: {"shares": {"E2": sh(0.02, 0.1, 0.85), "EX": sh(0.03, 0.2, 0.75), "ratio": sh(0.0, 0.3, 0.6)},
                  "pool": {"spearman": {"rho": 0.85}, "fraction_EX_above_E2": {"fraction": 0.92},
                           "q05_below_nominal_EX": 0.15, "median_weighted_vs_unweighted_EX": -0.10},
                  "not_bracketing": {"lumped": {"fraction": 0.004}, "section": {"fraction": 0.0}}},
         RUN.ST: {"shares": {"E2": sh(0.07, 0.85, 0.05), "EX": sh(0.03, 0.85, 0.05), "ratio": sh(0.1, 0.6, 0.1)},
                  "pool": {"spearman": {"rho": 0.65}, "fraction_EX_above_E2": {"fraction": 0.01},
                           "q05_below_nominal_EX": 0.15, "median_weighted_vs_unweighted_EX": -0.005},
                  "not_bracketing": {"lumped": {"fraction": 0.0}, "section": {"fraction": 0.0}}}}
    stats = {"A": A, "B1": {RUN.PT: {"gain_q_optimal_150_0.05": 1.1}, RUN.ST: {"gain_q_optimal_150_0.05": 1.3}},
             "B2": {"status": "completed", "scored": [{"inside": True}, {"inside": True}, {"inside": True}]},
             "C": {"random": {"median_abs_d": 0.02, "fraction_abs_d_le_0.10": 0.95, "sd_ratio_EX_over_E2": 0.2},
                   "lowest": {"median_abs_d": 0.05}}}
    for path, v in over.items():
        keys = path.split("__")
        d = stats
        for k in keys[:-1]:
            d = d[{"PT": RUN.PT, "ST": RUN.ST}.get(k, k)]
        d[{"PT": RUN.PT, "ST": RUN.ST}.get(keys[-1], keys[-1])] = v
    return stats


def test_scorecard_rules_at_their_ends():
    """Each prediction's registered rule (predictions_stage17.md), tried at and just beyond its ends: P1 below 0.15
    (strictly); P2 eight comparisons; P3 at least 0.70, and between 0.40 and 0.90; P4 at least 80 % and at most 5 %;
    P5 between 0.05 and 0.30; P6 between 0.8 and 2.0; P7 all three inside; P8 at most 0.05 with at least 90 %, and
    at most 0.10; P9 at most 0.02; P10 the largest share of the ratio C's and R's; P11 at least 5 % below, and within
    2 %; P12 below 0.5. A part that was not run leaves its predictions not scored. Catches: a strict end made
    inclusive or an inclusive one strict, a test's statistic scored against the other test's range, a missing part
    scored as failing."""
    import stage17_analysis as AN

    def v(**over):
        return {r["id"]: r["verdict"] for r in AN.score(_score_stats(**over))}
    base = v()
    assert all(x == "holds" for x in base.values()) and sorted(base) == sorted("P%d" % k for k in range(1, 13)), base
    sh = lambda K, R, C: {"first_order": [K, R, C], "total": [K + 0.01, R + 0.01, C + 0.01]}
    assert v(A__PT__shares__EX=sh(0.15, 0.1, 0.75))["P1"] == "fails"
    assert v(A__PT__shares__EX=sh(0.1499, 0.1, 0.75))["P1"] == "holds"
    assert v(A__ST__shares__E2=sh(0.07, 0.30, 0.50))["P2"] == "fails"
    assert v(A__PT__shares__EX={"first_order": [0.03, 0.2, 0.75], "total": [0.04, 0.8, 0.76]})["P2"] == "fails"
    assert v(A__PT__pool__spearman={"rho": 0.70})["P3"] == "holds"
    assert v(A__PT__pool__spearman={"rho": 0.6999})["P3"] == "fails"
    assert v(A__ST__pool__spearman={"rho": 0.90})["P3"] == "holds" and v(A__ST__pool__spearman={"rho": 0.91})["P3"] == "fails"
    assert v(A__ST__pool__spearman={"rho": 0.40})["P3"] == "holds" and v(A__ST__pool__spearman={"rho": 0.39})["P3"] == "fails"
    assert v(A__PT__pool__fraction_EX_above_E2={"fraction": 0.80})["P4"] == "holds"
    assert v(A__PT__pool__fraction_EX_above_E2={"fraction": 0.79})["P4"] == "fails"
    assert v(A__ST__pool__fraction_EX_above_E2={"fraction": 0.05})["P4"] == "holds"
    assert v(A__ST__pool__fraction_EX_above_E2={"fraction": 0.052})["P4"] == "fails"
    for x, want in ((0.05, "holds"), (0.30, "holds"), (0.049, "fails"), (0.301, "fails")):
        assert v(A__ST__pool__q05_below_nominal_EX=x)["P5"] == want, x
    for x, want in ((0.8, "holds"), (2.0, "holds"), (0.79, "fails"), (2.01, "fails")):
        assert v(B1__PT={"gain_q_optimal_150_0.05": x})["P6"] == want, x
    assert v(B2={"status": "completed", "scored": [{"inside": True}, {"inside": False}, {"inside": True}]})["P7"] == "fails"
    assert v(C__random__median_abs_d=0.05)["P8"] == "holds" and v(C__random__median_abs_d=0.051)["P8"] == "fails"
    assert v(**{"C__random__fraction_abs_d_le_0.10": 0.90})["P8"] == "holds"
    assert v(**{"C__random__fraction_abs_d_le_0.10": 0.89})["P8"] == "fails"
    assert v(C__lowest__median_abs_d=0.10)["P8"] == "holds" and v(C__lowest__median_abs_d=0.11)["P8"] == "fails"
    assert v(A__ST__not_bracketing__section={"fraction": 0.02})["P9"] == "holds"
    assert v(A__ST__not_bracketing__section={"fraction": 0.021})["P9"] == "fails"
    assert v(A__PT__shares__ratio=sh(0.0, 0.6, 0.3))["P10"] == "fails"
    assert v(A__PT__pool__median_weighted_vs_unweighted_EX=-0.05)["P11"] == "holds"
    assert v(A__PT__pool__median_weighted_vs_unweighted_EX=-0.049)["P11"] == "fails"
    assert v(A__ST__pool__median_weighted_vs_unweighted_EX=0.02)["P11"] == "holds"
    assert v(A__ST__pool__median_weighted_vs_unweighted_EX=-0.021)["P11"] == "fails"
    assert v(C__random__sd_ratio_EX_over_E2=0.4999)["P12"] == "holds"
    assert v(C__random__sd_ratio_EX_over_E2=0.5)["P12"] == "fails"
    gone = v(C=None, B2=None)
    assert all(gone[k] == "not scored" for k in ("P7", "P8", "P12")) and gone["P1"] == "holds", gone
    ok("the scorecard's rules at their ends")


# ------------------------------------------------------------------------------------------------ Part C item 3
def test_partc_costs_budget_arithmetic():
    """Part C item 3's budgets (D200 (7), D202): at costs of 1 s, 300 s and 4,000 s for E2, EX and E3, 50,000 draws
    and 50 core-hours (180,000 s): brute force 45 E3; the lumped plan 50,000 s of E2 and 32 E3, N = 17 after the 15
    initial values, r = 3; the cross-section plan 300 EX at random and 22 E3, N = 7, r = 1, below the least r of 3, so
    not computable; the chain 216 EX (N = 201, r = 34) and 16 E3, N = 1, not computable. At 48 and 49 core-hours the
    lumped plan has N = 15 (r = round(2.5) = 2, not computable) and N = 16 (r = 3, computable); at 200 the chain has
    N = 1,101 and 68; E2 is paid for every new draw, those left out of the population included. Catches: the initial
    values not paid from the budget, the halves not halved, the lumped thresholds not paid, r not round(N/6), the
    least r not 3, a plan below it computed, E2 paid for the population alone."""
    import stage17_partc_costs as PC
    c = {"E2": 1.0, "EX": 300.0, "E3": 4000.0}
    n = PC.counts(50, c, 50000)
    assert n["brute"] == {"E2": 0, "EX": 0, "E3": 45, "N": [45], "r": [None], "computable": True}, n["brute"]
    assert n["lumped"] == {"E2": 50000, "EX": 0, "E3": 32, "N": [17], "r": [3], "computable": True}, n["lumped"]
    assert n["section"] == {"E2": 0, "EX": 300, "E3": 22, "N": [300, 7], "r": [None, 1], "computable": False}, \
        n["section"]
    assert n["chain"] == {"E2": 50000, "EX": 216, "E3": 16, "N": [201, 1], "r": [34, 0], "computable": False}, \
        n["chain"]
    lo, hi = PC.counts(48, c, 50000)["lumped"], PC.counts(49, c, 50000)["lumped"]
    assert (lo["N"], lo["r"], lo["computable"]) == ([15], [2], False), lo
    assert (hi["N"], hi["r"], hi["computable"]) == ([16], [3], True), hi
    n = PC.counts(200, c, 50000)
    assert n["chain"]["computable"] and n["chain"]["N"] == [1101, 68] and n["chain"]["r"] == [184, 11], n["chain"]
    paid = PC.counts(49, c, 46000, n_e2=50000)       # every new draw's E2 is paid for, a draw left out of the
    assert paid["lumped"]["E3"] == 31 and paid["lumped"]["E2"] == 50000, paid["lumped"]     # population included
    assert PC.counts(49, c, 46000)["lumped"]["E3"] == 32
    assert n["section"]["N"] == [1200, 75] and n["section"]["computable"], n["section"]
    ok("Part C item 3's budgets")


def _pc_standin(m=3000, seed=7):
    g = np.random.default_rng(seed)
    X = np.sort(g.uniform(2000.0, 9000.0, m))
    rel = {"m_X": {"knots": np.array([2000.0, 9000.0]), "values": np.array([6000.0, 9000.0])}, "s_X": 150.0,
           "m_3": {"knots": np.array([5000.0, 10000.0]), "values": np.array([5100.0, 10300.0])}, "s_3": 80.0}
    return X, rel


def test_partc_costs_truth_and_plans():
    """Part C item 3's truth and plans (D200 (7), D202) on a stand-in: EX* = m_X(E2) + e_X and E3* = m_3(EX*) + e_3,
    with the two noises drawn in that order from the stream [20261207, 8, budget, repetition, plan]; the target the
    truth's k-th smallest E3*, k = ceil(0.05 M); brute force the k-th smallest of a random choice; the cross-section
    plan's population EX at a random choice, its density their unweighted kernel estimate; the chain's E3 values
    weighted by the product of their two weights, the second application's density of EX the unweighted kernel
    estimate of the EX at the first application's chosen draws (D202 (1)). Catches: the noises drawn in another order
    or from another stream, the target's k off by one, the chain's weights not multiplied, the second application's
    density weighted by the first weights, the cross-section plan's E3 read at the wrong draws."""
    import stage17_partc_costs as PC
    X, rel = _pc_standin()
    rng = np.random.default_rng([20261207, 8, 50, 3, 1])
    t = PC.truth(X, rel, rng)
    ref = np.random.default_rng([20261207, 8, 50, 3, 1])
    ex = np.interp(X, [2000.0, 9000.0], [6000.0, 9000.0]) + ref.normal(0.0, 150.0, X.size)
    e3 = np.interp(ex, [5000.0, 10000.0], [5100.0, 10300.0]) + ref.normal(0.0, 80.0, X.size)
    assert np.array_equal(t["EX"], ex) and np.array_equal(t["E3"], e3)
    k = math.ceil(0.05 * X.size)
    assert t["target"] == float(np.sort(e3)[k - 1]) and k == 150
    est, det = PC.plan_brute(t, 60, np.random.default_rng(1))
    sel = np.random.default_rng(1).choice(X.size, 60, replace=False)
    assert est == float(np.sort(e3[sel])[math.ceil(0.05 * 60) - 1]) and np.array_equal(det["sel"], sel)
    fX = PC.tabulated_kde(X)
    est, det = PC.plan_chain(X, fX, t, [60, 20], [10, 3], np.random.default_rng(2), n0=5)
    w = det["w1"][det["idx2"]] * det["w2"]
    assert np.allclose(det["w"], w, rtol=0, atol=0) and np.array_equal(det["y"], t["E3"][det["idx1"][det["idx2"]]])
    y1 = det["y1"]
    assert np.array_equal(y1, t["EX"][det["idx1"]])
    v = np.linspace(y1.min(), y1.max(), 7)
    assert np.allclose(det["f2"](v), MF.kde_pdf(v, y1, np.ones(y1.size), PB_bandwidth(y1)), rtol=1e-12, atol=0)
    assert np.isfinite(est) and det["y"].size == 20 and det["w1"].size == 60
    est, det = PC.plan_section(t, 200, 20, 3, np.random.default_rng(4), n0=5)
    sel = np.random.default_rng(4).choice(X.size, 200, replace=False)
    assert np.array_equal(det["sel"], sel) and np.array_equal(det["y"], t["E3"][sel[det["idx"]]])
    v = np.linspace(t["EX"][sel].min(), t["EX"][sel].max(), 5)
    assert np.allclose(det["f"](v), MF.kde_pdf(v, t["EX"][sel], np.ones(200), PB_bandwidth(t["EX"][sel])),
                       rtol=1e-12, atol=0)
    est2, det2 = PC.plan_lumped(X, fX, t, 20, 3, np.random.default_rng(5), n0=5)
    assert np.array_equal(det2["y"], t["E3"][det2["idx"]]) and det2["y"].size == 20 and np.isfinite(est2)
    ok("Part C item 3's truth and plans")


def test_partc_costs_relation_beyond_the_fit():
    """The truth's relations (D202 (3)) are the fitted pieces carried beyond the fitted range by the end slopes, as R's
    predict carries a segmented fit (and `stage17_mf.plr_extended`), not held at the end values. Catches: the end
    values held (numpy's interp), the slopes of the wrong ends."""
    import stage17_partc_costs as PC
    f = {"knots": np.array([0.0, 1.0, 3.0]), "values": np.array([0.0, 2.0, 3.0])}
    got = PC.relation(f, np.array([-1.0, 0.5, 2.0, 5.0]))
    assert np.allclose(got, [-2.0, 1.0, 2.5, 4.0], rtol=0, atol=1e-12), got
    ok("the truth's relations beyond the fitted range")


def test_partc_costs_tabulated_density():
    """The density of E2 over 50,000 draws is tabulated once (D202 (5)): on a stand-in of 3,000 values its largest
    difference from the exact kernel estimate (`stage17_mf.kde_pdf`, bandwidth `stage17_partb.bandwidth`) is below
    1e-4 of the density's largest value, and it is zero well outside the values. Catches: a coarse grid, the wrong
    bandwidth, the table not reaching the ends."""
    import stage17_partc_costs as PC
    X, _ = _pc_standin()
    f = PC.tabulated_kde(X)
    v = np.linspace(X.min() - 300.0, X.max() + 300.0, 2001)
    exact = MF.kde_pdf(v, X, np.ones(X.size), PB_bandwidth(X))
    err = float(np.max(np.abs(f(v) - exact)) / exact.max())
    assert err < 1e-4, err
    assert float(f(np.array([X.min() - 1e5]))[0]) == 0.0
    ok("the tabulated density of E2")


def test_partc_costs_estimate_and_rmse():
    """A plan's estimate (D200 (7)): the 5 % quantile of the estimate with the lower tail fitted on its r values
    (`stage17_mf.Modified`, as Part B) for the three sampled plans; the error the root mean square of estimate minus
    target over the repetitions, a repetition whose estimate is not finite counted and left out (D202 (6)); a plan
    not computable at a budget has no error and says so. Catches: the tail fitted with another r, the error not a
    root mean square, a failed repetition entering it, a not-computable plan computed."""
    import stage17_partc_costs as PC
    g = np.random.default_rng(3)
    y = g.normal(5000.0, 300.0, 60)
    w = g.uniform(0.5, 1.5, 60)
    h = PB_bandwidth(y, w)
    est = MF.Modified(y, w, h, 10, None)
    ref = float(MF.quantile_of(est.cdf, 0.05, float(y.min()), float(y.max())))
    assert PC.estimate(y, w, 10) == ref
    assert PC.estimate(y, w, 9) != ref
    s = PC.summarise([1.0, -3.0, float("nan"), 2.0], [0.0, 0.0, 0.0, 1.0])
    assert s["n_used"] == 3 and s["n_not_finite"] == 1
    assert math.isclose(s["rmse_J"], math.sqrt((1.0 + 9.0 + 1.0) / 3.0), rel_tol=1e-12)
    assert math.isclose(s["bias_J"], (1.0 - 3.0 + 1.0) / 3.0, rel_tol=1e-12)
    c = {"E2": 1.0, "EX": 300.0, "E3": 4000.0}
    X, rel = _pc_standin(m=2000)
    out = PC.run(X, rel, c, budgets=(50,), n_reps=2, plans=("brute", "section"))
    assert set(out["rows"]["50|section"]) == {"E2", "EX", "E3", "N", "r", "computable"}, out["rows"]["50|section"]
    assert out["rows"]["50|section"]["computable"] is False
    assert out["rows"]["50|brute"]["n_used"] == 2 and out["rows"]["50|brute"]["rmse_J"] >= 0.0
    ok("a plan's estimate and its error")


def test_partc_costs_run_again_replaces():
    """D208: a repetition run again after a registered repair is recorded in a file of its own beside the workers'
    records; it replaces its first record, which is kept with it under "replaced", and each row of the report counts
    the repetitions run again; it is computed from its own stream, as at first; a repetition run again that was never
    recorded is an error, whether met in the records or asked for. Catches: the first record kept over the one run
    again, the record replaced lost, a row that does not count them, a repetition run again from another stream, a
    stray repetition taken or computed."""
    import stage17_partc_costs as PC
    saved = PC.RUNS
    tmp = tempfile.mkdtemp(prefix="s17again_")
    try:
        PC.RUNS = os.path.join(tmp, "partc_costs")
        os.makedirs(PC.RUNS)
        rec = lambda b, plan, k, e: json.dumps({"budget_h": b, "plan": plan, "k": k, "estimate_J": e,
                                               "target_J": 5000.0, "converged": True}) + "\n"
        with open(os.path.join(PC.RUNS, "w1.jsonl"), "w") as fh:
            fh.write(rec(50, "brute", 0, -1e64) + rec(50, "brute", 1, 5100.0))
        assert PC._recorded()[(50, "brute", 0)]["estimate_J"] == -1e64
        with open(os.path.join(PC.RUNS, PC.RUN_AGAIN), "w") as fh:
            fh.write(rec(50, "brute", 0, 5300.0))
        done = PC._recorded()
        assert done[(50, "brute", 0)]["estimate_J"] == 5300.0, done
        assert done[(50, "brute", 0)]["replaced"]["estimate_J"] == -1e64, done
        assert done[(50, "brute", 1)]["estimate_J"] == 5100.0 and "replaced" not in done[(50, "brute", 1)]
        X, rel = _pc_standin(m=2000)
        out = PC.run(X, rel, {"E2": 1.0, "EX": 300.0, "E3": 4000.0}, budgets=(50,), n_reps=2, plans=("brute",),
                     done=done)
        row = out["rows"]["50|brute"]
        assert row["run_again"] == 1 and math.isclose(row["rmse_J"], math.sqrt((300.0 ** 2 + 100.0 ** 2) / 2.0)), row
        costs = {"E2": 1.0, "EX": 300.0, "E3": 4000.0}
        again = PC.run_again([(50, "brute", 1)], X, rel, costs)
        c = PC.counts(50, costs, X.size)["brute"]
        ref = PC.one("brute", X, PC.tabulated_kde(X), rel, c, 50, 1)
        assert again[0]["estimate_J"] == ref["estimate_J"] and again[0]["run_again"] == "D208", (again, ref)
        done = PC._recorded()
        assert done[(50, "brute", 1)]["estimate_J"] == ref["estimate_J"], done
        assert done[(50, "brute", 1)]["replaced"]["estimate_J"] == 5100.0, done
        n_lines = len(open(os.path.join(PC.RUNS, PC.RUN_AGAIN)).readlines())
        try:
            PC.run_again([(50, "brute", 9)], X, rel, costs)
        except RuntimeError:
            pass
        else:
            raise AssertionError("a repetition never recorded was run again")
        assert len(open(os.path.join(PC.RUNS, PC.RUN_AGAIN)).readlines()) == n_lines
        with open(os.path.join(PC.RUNS, PC.RUN_AGAIN), "a") as fh:
            fh.write(rec(50, "brute", 7, 1.0))
        try:
            PC._recorded()
        except RuntimeError:
            pass
        else:
            raise AssertionError("a repetition run again that was never recorded was taken")
    finally:
        PC.RUNS = saved
    ok("a repetition run again after a repair replaces its first record")


def test_partc_costs_chain_composition():
    """D202 (1)'s evidence: two importance samplings composed by the product of their weights estimate the
    population's distribution only when the second one's density is the unweighted kernel estimate of what it samples
    from. On a stand-in population (Algorithm 1 with a uniform proposal at both steps, 60 repetitions), the composed
    estimate of the distribution function at the population's 5 % quantile averages within 3 standard errors of
    0.05 with the unweighted density, and below 0.035 with the first application's weighted estimate (D200 (7) as first
    written). Catches: the second density weighted, the weights not multiplied."""
    import stage17_partc_costs as PC
    out = PC.chain_composition_check(n_reps=60, M=8000, N1=300, N2=60)
    u, wt = out["unweighted"], out["weighted"]
    assert abs(u["mean_F"][0] - 0.05) < 3.0 * u["se_F"][0], u
    assert wt["mean_F"][0] < 0.035, wt
    ok("the chain's two weights composed")


# ------------------------------------------------------------------------------------------------ V3, the independent recheck
def test_recheck_imports_nothing_of_the_stage():
    """V3 is code separate from the code that made the numbers (the brief): `src/stage17_recheck.py` imports only the
    standard library and numpy, no module of this stage or of the archive, and not scipy, whose special functions the
    analysis uses. Catches: an import of any other module, at the top or inside a function."""
    import ast
    tree = ast.parse(open(os.path.join(HERE, "stage17_recheck.py")).read())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    assert names <= {"argparse", "glob", "json", "math", "os", "sys", "numpy"}, names
    ok("V3 imports nothing of the stage")


def test_recheck_values_ranks_and_spearman():
    """V3's reading of a search and its rank correlation (predictions): a bracket its midpoint, a zero 0 J, an above
    infinite, a failed one left out; ranks with ties averaged and every above larger than every finite value, tied with
    the others; Spearman's coefficient the correlation of the ranks over the draws where neither search failed. Worked
    by hand: x = (1, 2, 2, inf, inf, failed), y = (5, 3, 4, 9, 8, 1) gives ranks (1, 2.5, 2.5, 4.5, 4.5) and
    (3, 1, 2, 5, 4) over five draws, and rho = 6 / sqrt(9 * 10). Catches: ties not averaged, an above ranked as a
    value, a failed draw kept, the correlation of the values."""
    import stage17_recheck as RC
    assert RC.value("bracket", 4500.0) == 4500.0 and RC.value("zero", None) == 0.0
    assert RC.value("above", None) == math.inf and RC.value("failed", None) is None
    assert list(RC.avg_ranks([1.0, 2.0, 2.0, math.inf, math.inf])) == [1.0, 2.5, 2.5, 4.5, 4.5]
    rho, n = RC.spearman([1.0, 2.0, 2.0, math.inf, math.inf, None], [5.0, 3.0, 4.0, 9.0, 8.0, 1.0])
    assert n == 5 and abs(rho - 6.0 / math.sqrt(9.0 * 10.0)) < 1e-12, rho
    ok("V3's values, ranks and Spearman's coefficient")


def test_recheck_order_statistics():
    """V3's quantiles (predictions): the k-th smallest of the M values that enter, k = ceil(p M); weighted, the
    smallest value whose cumulative share of the weight reaches p, which with equal weights is the same; the 95 %
    interval of a p-quantile the l-th and u-th smallest by the binomial rule, which for M = 500 gives the registered
    (1, 11), (16, 36) and (228, 273). Catches: k = floor, the weighted rule interpolating, the binomial ends off by
    one."""
    import stage17_recheck as RC
    v = [3.0, 1.0, None, 2.0, math.inf]
    assert RC.kth_smallest(v, 0.5) == 2.0 and RC.kth_smallest(v, 0.75) == 3.0 and RC.kth_smallest(v, 0.76) == math.inf
    assert RC.kth_smallest(list(range(1, 501)), 0.05) == 25
    assert RC.wquantile_step([1.0, 2.0, 3.0, math.inf], [1.0, 1.0, 1.0, 5.0], 0.5) == math.inf
    assert RC.wquantile_step([1.0, 2.0, 3.0, math.inf], [1.0, 1.0, 1.0, 5.0], 0.375) == 3.0
    vv = list(np.random.default_rng(4).normal(size=500))
    assert RC.wquantile_step(vv, [1.0] * 500, 0.5) == RC.kth_smallest(vv, 0.5)
    assert [RC.binom_interval(500, p) for p in (0.01, 0.05, 0.5)] == [(1, 11), (16, 36), (228, 273)]
    ok("V3's order statistics")


def test_recheck_shares_by_hand():
    """V3's shares (D198, D199 (1)): first order the mean of (f(B) - f0)(f(A_B) - f(A)) over the variance, f0 the mean
    of every output of the five samples; total the mean of (f(A) - f(A_B))^2 over twice the variance; the variance over
    the 2n outputs of A and B with divisor 2n - 1; a row not finite in any sample left out of all five. Worked by hand
    on three rows and a fourth left out (an infinite AR output). Catches: the outputs not centred, the variance with
    divisor 2n, the total halved twice, a row with an infinite output kept."""
    import stage17_recheck as RC
    out = {"A": [1.0, 2.0, 4.0, 1.0], "B": [2.0, 2.0, 3.0, 1.0], "AK": [1.0, 3.0, 4.0, 1.0],
           "AR": [2.0, 2.0, 3.0, math.inf], "AC": [1.0, 2.0, 5.0, 1.0]}
    sh = RC.shares(out)
    a, b = np.array([1.0, 2.0, 4.0]), np.array([2.0, 2.0, 3.0])
    ak, ar, ac = np.array([1.0, 3.0, 4.0]), np.array([2.0, 2.0, 3.0]), np.array([1.0, 2.0, 5.0])
    f0 = (a.sum() + b.sum() + ak.sum() + ar.sum() + ac.sum()) / 15.0
    both = np.r_[a, b]
    V = float(((both - both.mean()) ** 2).sum() / 5.0)
    for g, ab in enumerate((ak, ar, ac)):
        assert abs(sh["first_order"][g] - float(np.mean((b - f0) * (ab - a))) / V) < 1e-12
        assert abs(sh["total"][g] - float(np.mean((a - ab) ** 2)) / (2.0 * V)) < 1e-12
    assert sh["rows_used"] == 3 and sh["rows_left_out"] == 1
    ok("V3's shares worked by hand")


def test_recheck_kernel_estimate_and_tail():
    """V3's estimates of a distribution (predictions; D200 (2)): Silverman's bandwidth from weighted values (weighted
    standard deviation with the reliability correction, weighted quartiles at the positions (S_i - w_i)/(1 - w_i),
    Kish's effective size), the Gaussian kernel estimate and its quantile, and eq. (4.1) with the lower tail alone: a
    generalized Pareto tail fitted by weighted maximum likelihood to the values strictly below the r-th smallest, the
    kernel estimate above it, renormalised. Written apart from `stage17_mf` and `stage17_partb`; on a weighted sample
    the two agree on the bandwidth, the kernel estimate's quantiles and the tail's quantiles, and on the bandwidth of a
    second sample, weighted towards its low values, whose quartiles set it. Catches: the reliability
    correction left out, the quartiles of the unweighted values, the tail's shares counting the threshold itself, no
    renormalisation, a tail fit that is not the maximum."""
    import stage17_recheck as RC
    import stage17_partb as PB
    g = np.random.default_rng(12)
    y = np.r_[g.normal(7000.0, 600.0, 120), g.normal(5200.0, 300.0, 30)]
    w = g.uniform(0.3, 2.0, y.size)
    h = RC.bandwidth(y, w)
    assert abs(h - PB.bandwidth(y, w)) <= 1e-9 * h, (h, PB.bandwidth(y, w))
    assert abs(RC.bandwidth(y) - PB.bandwidth(y)) <= 1e-9 * h
    g2 = np.random.default_rng(13)                  # a far low cluster: here the quartiles, not s, set the bandwidth
    y2 = np.r_[g2.normal(7000.0, 300.0, 140), g2.normal(3000.0, 200.0, 10)]
    w2 = 0.2 + 1.0 / (1.0 + np.exp((y2 - 7000.0) / 300.0))
    h2 = RC.bandwidth(y2, w2)
    assert abs(h2 - PB.bandwidth(y2, w2)) <= 1e-9 * h2, (h2, PB.bandwidth(y2, w2))
    for p in (0.01, 0.05, 0.5):
        q = RC.kde_quantile(y, w, h, p)
        ref = MF.quantile_of(lambda v: MF.kde_cdf(v, y, w, h), p, float(y.min()), float(y.max()))
        assert abs(q - ref) <= 1e-6 * abs(ref), (p, q, ref)
    est = MF.Modified(y, w, PB.bandwidth(y, w), 25, None)
    tail = RC.LowerTail(y, w, 25)
    assert abs(tail.xi - est.xiL) < 1e-4 and abs(tail.sigma - est.sL) < 1e-4 * est.sL, (tail.xi, est.xiL)
    for p in (0.001, 0.01, 0.05, 0.5):
        ref = MF.quantile_of(est.cdf, p, float(y.min()), float(y.max()))
        assert abs(tail.quantile(p) - ref) <= 1e-5 * abs(ref), (p, tail.quantile(p), ref)
    ok("V3's kernel estimate and lower tail, written apart, agree with the analysis's")


def test_recheck_d_values():
    """V3's d = E3/EX - 1 (predictions; D202 (4)): an above E3 infinite; a failed E3 left out; a draw whose EX did not
    end in a value left out; a zero EX infinite where E3 is positive and 0 where E3 is zero. Catches: each rule
    swapped for its neighbour."""
    import stage17_recheck as RC
    assert RC.d_value("bracket", 7100.0, "bracket", 7000.0) == 7100.0 / 7000.0 - 1.0
    assert RC.d_value("above", None, "bracket", 7000.0) == math.inf
    assert RC.d_value("failed", None, "bracket", 7000.0) is None
    assert RC.d_value("bracket", 7100.0, "above", None) is None and RC.d_value("bracket", 7100.0, "failed", None) is None
    assert RC.d_value("bracket", 7100.0, "zero", None) == math.inf and RC.d_value("zero", None, "zero", None) == 0.0
    ok("V3's d")


def _rc_stats(**over):
    S = {"shares": {t: {"E2": {"first_order": [0.02, 0.1 if t == "PT" else 0.8, 0.8 if t == "PT" else 0.1],
                              "total": [0.03, 0.12 if t == "PT" else 0.85, 0.85 if t == "PT" else 0.12]},
                       "EX": {"first_order": [0.03, 0.15 if t == "PT" else 0.8, 0.75 if t == "PT" else 0.1],
                              "total": [0.04, 0.2 if t == "PT" else 0.85, 0.8 if t == "PT" else 0.15]},
                       "ratio": {"first_order": [0.01, 0.2 if t == "PT" else 0.7, 0.7 if t == "PT" else 0.2],
                                 "total": [0.02, 0.25 if t == "PT" else 0.75, 0.75 if t == "PT" else 0.25]}}
                    for t in ("PT", "ST")},
         "spearman": {"PT": 0.85, "ST": 0.65}, "fraction_EX_above_E2": {"PT": 0.92, "ST": 0.01},
         "q05_below_nominal_EX": {"PT": 0.15, "ST": 0.15}, "gain_optimal_150_q05": {"PT": 1.1, "ST": 1.3},
         "B2_inside": [True, True, True], "C_random_median_abs_d": 0.02, "C_random_fraction_abs_d_le_0.10": 0.95,
         "C_lowest_median_abs_d": 0.05, "not_bracketing": {t: {"E2": 0.0, "EX": 0.0} for t in ("PT", "ST")},
         "median_weighted_vs_unweighted_EX": {"PT": -0.10, "ST": -0.005}, "sd_ratio_EX_over_E2": 0.2}
    for k, v in over.items():
        keys = k.split("__")
        d = S
        for kk in keys[:-1]:
            d = d[kk]
        d[keys[-1]] = v
    return S


def test_recheck_verdict_rules_at_their_ends():
    """V3's verdicts, the registered rules restated apart from the scorecard's code, each at its end. Catches: any
    rule's end on the wrong side, a largest share not strictly largest, a missing statistic scored."""
    import stage17_recheck as RC
    v = lambda **o: RC.verdicts(_rc_stats(**o))
    base = v()
    assert all(base[k] == "holds" for k in ["P%d" % i for i in range(1, 13)]), base
    assert v(shares__ST__EX__first_order=[0.1499, 0.8, 0.05])["P1"] == "holds"
    assert v(shares__ST__EX__first_order=[0.15, 0.8, 0.05])["P1"] == "fails"
    assert v(shares__PT__E2__total=[0.03, 0.85, 0.85])["P2"] == "fails"
    assert v(shares__ST__EX__total=[0.9, 0.85, 0.15])["P2"] == "fails"
    assert v(spearman__PT=0.70)["P3"] == "holds" and v(spearman__PT=0.6999)["P3"] == "fails"
    assert v(spearman__ST=0.40)["P3"] == "holds" and v(spearman__ST=0.9001)["P3"] == "fails"
    assert v(fraction_EX_above_E2__PT=0.80)["P4"] == "holds" and v(fraction_EX_above_E2__PT=0.798)["P4"] == "fails"
    assert v(fraction_EX_above_E2__ST=0.05)["P4"] == "holds" and v(fraction_EX_above_E2__ST=0.052)["P4"] == "fails"
    assert v(q05_below_nominal_EX__PT=0.05)["P5"] == "holds" and v(q05_below_nominal_EX__ST=0.3001)["P5"] == "fails"
    assert v(gain_optimal_150_q05__PT=0.8)["P6"] == "holds" and v(gain_optimal_150_q05__ST=2.0001)["P6"] == "fails"
    assert v(B2_inside=[True, False, True])["P7"] == "fails" and v(B2_inside=None)["P7"] == "not scored"
    assert v(C_random_median_abs_d=0.05)["P8"] == "holds" and v(C_random_median_abs_d=0.0501)["P8"] == "fails"
    assert v(**{"C_random_fraction_abs_d_le_0.10": 0.899})["P8"] == "fails"
    assert v(C_lowest_median_abs_d=0.10)["P8"] == "holds" and v(C_lowest_median_abs_d=0.1001)["P8"] == "fails"
    assert v(not_bracketing__ST__EX=0.02)["P9"] == "holds" and v(not_bracketing__ST__EX=0.0208)["P9"] == "fails"
    assert v(shares__PT__ratio__first_order=[0.01, 0.7, 0.7])["P10"] == "fails"
    assert v(median_weighted_vs_unweighted_EX__PT=-0.05)["P11"] == "holds"
    assert v(median_weighted_vs_unweighted_EX__PT=-0.0499)["P11"] == "fails"
    assert v(median_weighted_vs_unweighted_EX__ST=0.02)["P11"] == "holds"
    assert v(median_weighted_vs_unweighted_EX__ST=-0.0201)["P11"] == "fails"
    assert v(sd_ratio_EX_over_E2=0.4999)["P12"] == "holds" and v(sd_ratio_EX_over_E2=0.5)["P12"] == "fails"
    gone = v(C_random_median_abs_d=None, sd_ratio_EX_over_E2=None, gain_optimal_150_q05=None)
    assert gone["P8"] == gone["P12"] == gone["P6"] == "not scored" and gone["P1"] == "holds", gone
    ok("V3's verdict rules at their ends")


def PB_bandwidth(v, w=None):
    import stage17_partb as PB
    return PB.bandwidth(v, w)


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    for t in TESTS:
        t()
    print("%d tests passed" % len(PASSED))
