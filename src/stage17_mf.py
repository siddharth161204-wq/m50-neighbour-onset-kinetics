"""Stage 17, Part A0.2: the multifidelity estimator of Kim, O'Connor, Pipiras and Sapsis, "Sampling low-fidelity
outputs for estimation of high-fidelity density and its tails", SIAM/ASA Journal on Uncertainty Quantification 13
(2025) 30-62, doi:10.1137/24M1639142, written in Python from the paper (arXiv 2402.17984, version 3, the accepted
version) and the authors' R code (github.com/mjkim1001/MFsampling, commit 4bcb3c9). Equation and algorithm numbers
are the paper's; `note/stage17_method.md` sets the estimator out and says where this code follows the R code.

Symbols (each also defined where it is used):
  X, Y        the low- and the high-fidelity output of one draw (in Stage 17: the lumped threshold E2 and the
              cross-section's threshold EX)
  X0          the N0 low-fidelity values the sample is chosen from (eq. 2.2)
  r_L, r_R    how many of the smallest and of the largest X0 enter the sample whole; x_L, x_R the order statistics
              X0_(r_L) and X0_(N0 - r_R + 1) (eqs. 3.3, 3.5)
  p_X         the proposal on (x_L, x_R); g_X the proposal on the whole line (eq. 3.1); w the weights (eq. 3.8)
  N           the number of high-fidelity values the estimate uses
  f_Y^        the weighted kernel estimate of the density of Y (eq. 3.6); f_Y^(m) the same with generalized Pareto
              tails beyond y_L and y_R (eqs. 4.1 to 4.3)
  m           the mean of Y given X (eqs. 2.7, 2.8); its estimate by piecewise linear regression (eqs. 5.1, 5.2)

Nothing here knows about batteries: the functions take arrays and callables, so that the tests and the reproduction of
the paper's simulated case run the same code as Stage 17's Part B.
"""
import math

import numpy as np
from scipy import optimize, special

SQRT2 = math.sqrt(2.0)
INV_SQRT2PI = 1.0 / math.sqrt(2.0 * math.pi)


# ------------------------------------------------------------------------------------------------ the kernel estimate
def normalised(w):
    """The weights scaled to sum to their number, as the R code passes them to ks::kde (sampler.R, generate_dens)."""
    w = np.asarray(w, dtype=float)
    return w * (w.size / w.sum())


def kde_pdf(y, Y, w, h, chunk=4096):
    """Eq. (3.6): f_Y^(y) = (1/N) sum_i K_h(y - Y_i) w_i with the Gaussian kernel and the weights normalised to sum
    to N (so that the estimate integrates to 1)."""
    y = np.atleast_1d(np.asarray(y, dtype=float))
    Y = np.asarray(Y, dtype=float)
    wn = normalised(w)
    out = np.empty(y.size)
    for a in range(0, y.size, chunk):
        u = (y[a:a + chunk, None] - Y[None, :]) / h
        out[a:a + chunk] = (np.exp(-0.5 * u * u) * wn[None, :]).sum(axis=1) * INV_SQRT2PI / (h * Y.size)
    return out


def kde_cdf(y, Y, w, h, chunk=4096):
    """The integral of eq. (3.6) from minus infinity: (1/N) sum_i w_i Phi((y - Y_i)/h)."""
    y = np.atleast_1d(np.asarray(y, dtype=float))
    Y = np.asarray(Y, dtype=float)
    wn = normalised(w)
    out = np.empty(y.size)
    for a in range(0, y.size, chunk):
        u = (y[a:a + chunk, None] - Y[None, :]) / (h * SQRT2)
        out[a:a + chunk] = (0.5 * special.erfc(-u) * wn[None, :]).sum(axis=1) / Y.size
    return out


def weighted_ecdf(y, Y, w):
    """The weighted empirical distribution function, P(Y <= y), with the weights normalised to sum to 1."""
    y = np.atleast_1d(np.asarray(y, dtype=float))
    o = np.argsort(Y, kind="mergesort")
    Ys = np.asarray(Y, dtype=float)[o]
    cw = np.cumsum(np.asarray(w, dtype=float)[o])
    cw = cw / cw[-1]
    k = np.searchsorted(Ys, y, side="right")
    return np.where(k > 0, cw[np.maximum(k - 1, 0)], 0.0)


# ------------------------------------------------------------------------------------------------ weights (3.8)
def weights_38(x, label, f_X, p_X, P_L, P_R):
    """Eq. (3.8), w(x) = f_X(x) / g_X(x) for g_X of eq. (3.1), with c_L = r_L/N, c_0 = (N - r_L - r_R)/N and
    c_R = r_R/N: P(X <= x_L)/c_L on the left, f_X(x)/(c_0 p_X(x)) in the middle, P(X >= x_R)/c_R on the right.
    label: 'L', '0' or 'R' per point. The R code's weights (IS_sampler) are these times c_0, a common factor that the
    normalisation of eq. (3.6) removes."""
    x = np.asarray(x, dtype=float)
    label = np.asarray(label)
    N = x.size
    r_L, r_R = int((label == "L").sum()), int((label == "R").sum())
    c_L, c_R = r_L / N, r_R / N
    c_0 = (N - r_L - r_R) / N
    w = np.empty(N)
    mid = label == "0"
    if r_L:
        w[label == "L"] = P_L / c_L
    if r_R:
        w[label == "R"] = P_R / c_R
    if mid.any():
        xm = x[mid]
        w[mid] = f_X(xm) / (c_0 * p_X(xm))
    return w


# ------------------------------------------------------------------------------------------------ proposals p_X
class Uniform:
    """p_X uniform on (x_L, x_R) (the paper's Example 3.1: optimal when m is linear)."""

    def __init__(self, xL, xR):
        self.xL, self.xR = float(xL), float(xR)

    def pdf(self, x):
        x = np.asarray(x, dtype=float)
        return np.where((x >= self.xL) & (x <= self.xR), 1.0 / (self.xR - self.xL), 0.0)

    def sample(self, rng, n):
        return rng.uniform(self.xL, self.xR, n)


class MonotoneOptimal:
    """Eq. (3.18): p_X(x) = m'(x) / (m(x_R) - m(x_L)) on (x_L, x_R) for a known increasing m, sampled by inverse
    transform (Section 5.2: the proposal's distribution function is proportional to m)."""

    def __init__(self, m, m_prime, m_inv, xL, xR):
        self.m, self.mp, self.minv = m, m_prime, m_inv
        self.xL, self.xR = float(xL), float(xR)
        self.mL, self.mR = float(m(self.xL)), float(m(self.xR))

    def pdf(self, x):
        x = np.asarray(x, dtype=float)
        return np.where((x >= self.xL) & (x <= self.xR), np.abs(self.mp(x)) / abs(self.mR - self.mL), 0.0)

    def sample(self, rng, n):
        u = rng.uniform(0.0, 1.0, n)
        return self.minv(self.mL + u * (self.mR - self.mL))


class OnGrid:
    """A proposal proportional to a given non-negative function on (x_L, x_R), tabulated on a fine grid, normalised by
    the trapezoidal rule and sampled by inverse transform of the piecewise linear density (Section 5.2 allows inverse
    transform sampling for a piecewise monotone m). Used for eq. (3.25)."""

    def __init__(self, unnorm, xL, xR, n_grid=4001):
        self.xL, self.xR = float(xL), float(xR)
        self.xg = np.linspace(self.xL, self.xR, n_grid)
        q = np.maximum(np.asarray(unnorm(self.xg), dtype=float), 0.0)
        q[~np.isfinite(q)] = 0.0
        dx = np.diff(self.xg)
        seg = 0.5 * (q[1:] + q[:-1]) * dx
        Z = seg.sum()
        if not Z > 0:
            raise ValueError("proposal with zero mass")
        self.q = q / Z
        self.cdf = np.concatenate([[0.0], np.cumsum(seg) / Z])

    def pdf(self, x):
        x = np.asarray(x, dtype=float)
        v = np.interp(x, self.xg, self.q)
        return np.where((x >= self.xL) & (x <= self.xR), v, 0.0)

    def sample(self, rng, n):
        u = rng.uniform(0.0, 1.0, n)
        k = np.clip(np.searchsorted(self.cdf, u, side="right") - 1, 0, self.xg.size - 2)
        x0, x1 = self.xg[k], self.xg[k + 1]
        q0, q1 = self.q[k], self.q[k + 1]
        du = u - self.cdf[k]
        dx = x1 - x0
        a = 0.5 * (q1 - q0) / dx                     # density q0 + (q1 - q0)(x - x0)/dx: cumulative q0 t + a t^2
        t = np.where(np.abs(a) > 1e-300,
                     (-q0 + np.sqrt(np.maximum(q0 * q0 + 4.0 * a * du, 0.0))) / np.where(np.abs(a) > 1e-300, 2 * a, 1.0),
                     du / np.maximum(q0, 1e-300))
        return x0 + np.clip(t, 0.0, dx)


def optimal_unnorm(f_X, pieces, eps=1e-10):
    """Eq. (3.25) with eq. (3.22): p_X(x) proportional to f_X(x) / f_Ytilde(m(x)), where f_Ytilde(y) = sum over the
    monotone pieces j of m whose range holds y of f_X(m_j^{-1}(y)) / |m_j'(m_j^{-1}(y))|. pieces: list of
    (x_a, x_b, y_a, y_b) of a piecewise linear m (eqs. 5.1, 5.2); the slopes' magnitudes are floored at eps as the R
    code floors them (plr_sampling.R, build_fYtilde_hat)."""
    xa = np.array([p[0] for p in pieces]); xb = np.array([p[1] for p in pieces])
    ya = np.array([p[2] for p in pieces]); yb = np.array([p[3] for p in pieces])
    slope = (yb - ya) / (xb - xa)
    y_lo, y_hi = np.minimum(ya, yb), np.maximum(ya, yb)

    def m(x):
        """m on the piece holding x, held inside that piece's values as it is in exact arithmetic: at a piece's end
        y_a + slope (x_b - x_a) can fall just outside them by rounding, and where that end is the least or greatest
        value of m no piece then holds it and f_Ytilde, so the proposal, was zero there (D208)."""
        x = np.asarray(x, dtype=float)
        j = np.clip(np.searchsorted(xb, x, side="left"), 0, len(pieces) - 1)
        return np.clip(ya[j] + slope[j] * (x - xa[j]), y_lo[j], y_hi[j])

    def f_ytilde(y):
        y = np.atleast_1d(np.asarray(y, dtype=float))
        out = np.zeros(y.size)
        for j in range(len(pieces)):
            lo, hi = min(ya[j], yb[j]), max(ya[j], yb[j])
            inside = (y >= lo) & (y <= hi)
            if not inside.any():
                continue
            if abs(slope[j]) <= eps:
                xi = np.full(int(inside.sum()), 0.5 * (xa[j] + xb[j]))
            else:
                xi = xa[j] + (y[inside] - ya[j]) / slope[j]
            out[inside] += f_X(xi) / max(abs(slope[j]), eps)
        return out

    def unnorm(x):
        d = f_ytilde(m(x))
        fx = f_X(np.asarray(x, dtype=float))
        return np.where(d > 0, fx / np.where(d > 0, d, 1.0), 0.0)

    return unnorm, m


# ------------------------------------------------------------------------------------------------ the mean function: PLR
# Section 5.2 fits m by continuous piecewise linear regression, the number of breakpoints chosen by AIC, with the R
# package segmented (Muggeo); the authors' fit_plr.R calls segmented(lm(y ~ x), npsi = k) for k = 1, ..., 5, scores each
# with extractAIC and keeps the least (a k whose fit stops with an error is skipped). The functions below port the parts
# of segmented that call runs (version 2.3-0, github.com/cran/segmented at commit 7ea27d8; R/seg.lm.fit.r,
# R/seg.lm.fit.boot.r, R/segmented.lm.R, R/seg.control.R) for one covariate without weights, with its default controls:
# breakpoints started equally spaced over the range of x (quantiles if that fails), kept within the alpha and 1 - alpha
# quantiles of x, alpha = max(0.05, 1/n); Muggeo's iteration with step h = 1.25 and a line search over the step; at
# least 2 values before each breakpoint, a breakpoint that breaks this moved by the factor 0.95 or 1/0.95; convergence
# at a relative change of the residual sum of squares below 1e-5 or after 30 iterations; and bootstrap restarting with 10
# resamples, stopping early when the best sum of squares has not changed over 5. segmented seeds its resampling from the
# digits of the mean of y, so that a fit depends on the data alone; this port does the same with numpy's generator (the
# draws are not R's). A version from before 2.3-0 may have run the authors' code; that is said in the method note.
SEG_H, SEG_TOL, SEG_IT_MAX, SEG_FC = 1.25, 1e-5, 30, 0.95
SEG_N_BOOT, SEG_BREAK_BOOT, SEG_N_BOOT_REV = 10, 5, 3


class SegError(Exception):
    """A segmented fit that R would stop with an error (the authors' fit_plr then skips that number of breakpoints)."""


def _lsq(X, y):
    """Least squares that, like R's solve(crossprod(X), ...) and the aliasing checks in segmented, refuses a design
    that is not of full column rank."""
    coef, _, rank, _ = np.linalg.lstsq(X, y, rcond=None)
    if rank < X.shape[1]:
        raise SegError("design not of full rank")
    r = y - X @ coef
    return coef, float(r @ r)


def _seg_U(z, psi):
    return np.maximum(z[:, None] - psi[None, :], 0.0)


def _far_psi(z, psi, fc):
    """segmented's far.psi: whether each breakpoint has at least 2 values of z before it (counted between it and the
    previous one), and the factor that moves it, 1/fc if the next segment holds more values, else fc."""
    k = psi.size
    nj = np.bincount((z[:, None] > psi[None, :]).sum(axis=1), minlength=k + 1)
    if nj[k] == 0:                                    # R's tabulate drops an empty last segment; it recounts with >=
        nj = np.bincount((z[:, None] >= psi[None, :]).sum(axis=1), minlength=k + 1)
    ok_ = nj >= 2
    far = ok_[:-1].copy()
    if nj[k] == 0:
        far[:] = False
    fac = np.where(np.diff(nj) > 0, 1.0 / fc, fc)
    return far, fac


def _seg_fit(y, z, psi0, alpha, it_max=SEG_IT_MAX, return_all=False):
    """segmented's seg.lm.fit: Muggeo's iteration from the breakpoints psi0. Returns a dict with psi, the residual sum
    of squares ss and the coefficients (intercept, slope, slope changes), or, with return_all and a fit that runs into
    an aliased design part way, the best of the iterates so far (dict without coefficients). Raises SegError where R
    stops."""
    n = y.size
    limZ = np.quantile(z, [alpha[0], alpha[1]])
    psi = np.clip(np.asarray(psi0, dtype=float), limZ[0], limZ[1])
    zc = z - z.min()                                   # segmented centres x at its minimum (intercept only)
    XREG = np.column_stack([np.ones(n), zc])
    far, _ = _far_psi(z, psi, SEG_FC)
    if not far.all():
        raise SegError("psi starting values too close each other or at the boundaries")
    if it_max == 0:
        coef, ss = _lsq(np.column_stack([XREG, _seg_U(z, psi)]), y)
        return {"psi": np.sort(psi), "ss": ss, "coef": coef, "it": 0}
    coef0, L0 = _lsq(np.column_stack([XREG, _seg_U(z, psi)]), y)
    devs, psis = [L0], [psi.copy()]
    tolOp = np.linspace(0.001, np.finfo(float).eps ** 0.25, it_max)
    eps_, it = 10.0, 0
    k = psi.size
    while abs(eps_) > SEG_TOL:
        it += 1
        U = _seg_U(z, psi); V = -(z[:, None] > psi[None, :]).astype(float)
        try:
            coef, _ = _lsq(np.column_stack([XREG, U, V]), y)
            beta, gamma = coef[2:2 + k], coef[2 + k:]
            if np.any(beta == 0.0) or np.any(gamma == 0.0):
                raise SegError("breakpoint estimate too close or at the boundary causing NA estimates")
        except SegError:
            if return_all:
                j = int(np.argmin(devs))
                return {"psi": np.sort(psis[j]), "ss": float(devs[j]), "coef": None, "it": it}
            raise
        psi_old = psi.copy()
        psi = np.sort(np.clip(psi_old + SEG_H * gamma / beta, limZ[0], limZ[1]))

        def search(t, psi_new=psi, psi_old=psi_old):
            pk = psi_new * t + psi_old * (1.0 - t)
            try:
                return _lsq(np.column_stack([XREG, _seg_U(z, pk)]), y)[1]
            except SegError:
                return L0 + 10.0
        res = optimize.minimize_scalar(search, bounds=(0.0, 1.0), method="bounded",
                                       options={"xatol": float(tolOp[it - 1])})
        t, L1 = float(res.x), float(res.fun)
        psi = np.clip(psi * t + psi_old * (1.0 - t), limZ[0], limZ[1])
        eps_ = (L0 - L1) / (abs(L0) + 0.1)
        L0 = L1
        devs.append(L0); psis.append(psi.copy())
        far, fac = _far_psi(z, psi, SEG_FC)
        inn = (psi >= limZ[0]) & (psi <= limZ[1])
        if not (far & inn).all():
            psi = psi * np.where(far, 1.0, fac)
        if it >= it_max:
            break
    psi = np.sort(psi)
    coef, ss = _lsq(np.column_stack([XREG, _seg_U(z, psi)]), y)
    return {"psi": psi, "ss": ss, "coef": coef, "it": it}


def _r_seed(y):
    """segmented's default seed: the first five non-zero digits of the mean of y as R prints it (15 significant
    digits), sign kept."""
    s = "%.15g" % float(np.mean(y))
    neg = s.startswith("-")
    d = [c for c in s if c.isdigit() and c != "0"]
    if "e" in s.lower() or not d:
        return 1
    v = int("".join(d[:5]))
    return -v if neg else v


def _seg_boot(y, z, k, rng):
    """segmented's seg.lm.fit.boot with its defaults (10 nonparametric resamples, random restarts when a fit fails,
    stop after 5 unchanged), from the equally spaced start (quantiles if that fails). Raises SegError where R's
    segmented would stop or fall back to the plain line."""
    n = y.size
    a = max(0.05, 1.0 / n)
    alpha = (a, 1.0 - a)
    limZ = np.quantile(z, alpha)
    psiE = z.min() + (z.max() - z.min()) * np.arange(1, k + 1) / (k + 1)
    psiQ = np.quantile(z, np.linspace(0.0, 1.0, k + 2)[1:-1])
    o0 = None
    for start in (psiE, psiQ):
        try:
            o0 = _seg_fit(y, z, start, alpha)
            break
        except SegError:
            o0 = None
    if o0 is None:
        o0 = _seg_fit(y, z, psiE, alpha, return_all=True)   # raises if the start itself is refused, as in R
    est0 = np.sort(o0["psi"])
    sel_ss = []
    alpha_b = 0.1
    for _ in range(SEG_N_BOOT):
        ss_ok = [v for v in sel_ss if v == v]
        d = np.diff(ss_ok)[::-1] if len(ss_ok) > 1 else np.array([])
        if d.size >= SEG_N_BOOT_REV - 1 and np.all(np.round(d[:SEG_N_BOOT_REV - 1], 6) == 0):
            q = np.array([np.mean(e >= z) for e in est0])
            q = np.where(np.abs(q - 0.5) < 0.1, alpha_b, q)
            alpha_b = 1.0 - alpha_b
            est0 = np.quantile(z, 1.0 - q)
        idb = rng.integers(0, n, n)
        try:
            pb = _seg_fit(y[idb], z[idb], est0, alpha)["psi"]
        except SegError:
            pb = np.sort(rng.uniform(limZ[0], limZ[1], k))
        try:
            o = _seg_fit(y, z, pb, alpha, return_all=True)
        except SegError:
            o = None
            est0 = rng.uniform(limZ[0], limZ[1], k)
            try:
                o = _seg_fit(y, z, est0, alpha, it_max=0)
            except SegError:
                o = None
        if o is not None:
            if o["ss"] <= o0["ss"]:
                o0 = o
            est0 = o0["psi"]
            sel_ss.append(o0["ss"])
        else:
            sel_ss.append(float("nan"))
        est0 = np.sort(est0)
        ss_ok = [v for v in sel_ss if v == v]
        if len(ss_ok) > SEG_BREAK_BOOT and np.all(np.round(np.diff(ss_ok), 6)[::-1][:SEG_BREAK_BOOT - 1] == 0):
            break
    if o0["coef"] is None:                             # best found part way: breakpoints moved off the data, refit
        zu = np.unique(z)
        ps = np.sort(o0["psi"]).copy()
        for j in range(ps.size):
            g = np.searchsorted(np.concatenate([[limZ[0] - 1e8], ps, [limZ[1] + 1e8]]), zu, side="left")
            nj = np.bincount(g, minlength=ps.size + 2)
            lo_set, hi_set = zu[g == j + 1], zu[g == j + 2]
            Mjk = (lo_set.max() if lo_set.size else 0.0) - 1e6 * (nj[j + 1] <= 1)
            mjk = (hi_set.min() if hi_set.size else 0.0) + 1e6 * (nj[j + 2] <= 1 if hi_set.size else nj[j + 1] <= 1)
            ps[j] += (Mjk - ps[j] - 1e-4) if abs(Mjk - ps[j]) < abs(mjk - ps[j]) else (mjk - ps[j] + 1e-4)
        o0 = _seg_fit(y, z, ps, alpha, it_max=0)
    # segmented.lm's final model is lm(y ~ x + U + V x beta): a fit with an aliased coefficient there stops. It is fitted
    # for that check and the breakpoints' standard errors only: segmented.lm then gives it the coefficients of x and of
    # the hinges U from seg.lm.fit's last fit, least squares on x and U at the final breakpoints, sets the step
    # coefficients to 0 and takes that fit's fitted values and residuals (R/segmented.lm.R, after the check for NA
    # coefficients). So extractAIC scores the residual sum of squares of least squares at the breakpoints, and predict
    # draws that fit. Keeping the final model's own coefficients and sum of squares instead left the step terms in
    # wherever the best fit found had not converged (D209).
    psi = np.sort(o0["psi"])
    U = _seg_U(z, psi)
    beta = o0["coef"][2:2 + k]
    Vxb = -(z[:, None] > psi[None, :]).astype(float) * beta[None, :]
    _lsq(np.column_stack([np.ones(n), z - z.min(), U, Vxb]), y)
    coefF, ssF = _lsq(np.column_stack([np.ones(n), z - z.min(), U]), y)
    return {"psi": psi, "ss": ssF, "coef": coefF, "it": o0.get("it")}


def fit_plr(x, y, max_breaks=5, rng=None):
    """Section 5.2's mean function: the plain line and segmented fits with 1, ..., max_breaks breakpoints, scored by
    AIC = n log(RSS/n) + 2 (2 + 2k) as extractAIC scores them (intercept, slope, and per breakpoint its slope change
    and its location), a k whose fit stops skipped, the least AIC kept (ties to fewer breakpoints, as which.min). The
    authors' fit_plr.R. rng is not used: the fit depends on the data alone (segmented's own seeding, _r_seed). Returns
    dict with k, the breakpoints, the knots (min x, breakpoints, max x) and the fitted values there, the pieces
    (x_a, x_b, y_a, y_b), the slopes, whether the fit is monotone (all slopes >= 0 or all < 0, as sample_plr tests),
    and the AIC table."""
    x = np.asarray(x, dtype=float); y = np.asarray(y, dtype=float)
    n = x.size
    A0 = np.column_stack([np.ones(n), x - x.min()])
    c0, ss0 = _lsq(A0, y)
    fits = {0: {"psi": np.array([]), "ss": ss0, "coef": c0}}
    for k in range(1, max_breaks + 1):
        try:
            fits[k] = _seg_boot(y, x, k, np.random.default_rng(_r_seed(y)))
        except SegError:
            continue
    aic = {k: n * math.log(max(f["ss"], 1e-300) / n) + 2.0 * (2 + 2 * k) for k, f in fits.items()}
    k = min(aic, key=lambda kk: (aic[kk], kk))
    f = fits[k]
    psi = np.sort(f["psi"])
    knots = np.concatenate([[x.min()], psi, [x.max()]])
    A = np.column_stack([np.ones(knots.size), knots - x.min(), _seg_U(knots, psi)])
    vals = A @ f["coef"]
    slopes = np.diff(vals) / np.diff(knots)
    mono = bool(np.all(slopes >= 0) or np.all(slopes < 0))
    pieces = [(knots[j], knots[j + 1], vals[j], vals[j + 1]) for j in range(knots.size - 1)]
    return {"k": k, "psi": list(map(float, psi)), "knots": knots, "values": vals, "pieces": pieces, "aic": aic,
            "rss": f["ss"], "monotone": mono, "slopes": slopes}


def plr_eval(fit, x):
    return np.interp(np.asarray(x, dtype=float), fit["knots"], fit["values"])


def plr_extended(fit, xL, xR):
    """The PLR's pieces carried to (x_L, x_R) by extending its first and last segments, as R's predict does outside
    the data (plr_sampling.R, sample_plr)."""
    kn = np.array(fit["knots"], dtype=float)
    v = np.array(fit["values"], dtype=float)
    s = fit["slopes"]
    kn2 = kn.copy(); v2 = v.copy()
    if xL < kn[0]:
        v2[0] = v[0] + s[0] * (xL - kn[0]); kn2[0] = xL
    if xR > kn[-1]:
        v2[-1] = v[-1] + s[-1] * (xR - kn[-1]); kn2[-1] = xR
    return [(kn2[j], kn2[j + 1], v2[j], v2[j + 1]) for j in range(len(kn2) - 1)]


def plr_proposal(fit, f_X, xL, xR):
    """The estimated optimal proposal of Algorithm 2 (lines 6 to 8) from a PLR fit: eq. (3.25) with eq. (3.22) on
    (x_L, x_R). For a monotone fit it is proportional to |m'| (eq. 3.18), piecewise constant, as in the R code's
    sample_plr; otherwise eq. (3.25) is tabulated (OnGrid)."""
    pieces = plr_extended(fit, xL, xR)
    unnorm, _ = optimal_unnorm(f_X, pieces)
    slopes = np.array([(p[3] - p[2]) / (p[1] - p[0]) for p in pieces])
    if np.all(slopes >= 0) or np.all(slopes <= 0):
        return PiecewiseConstant([p[0] for p in pieces] + [pieces[-1][1]], np.maximum(np.abs(slopes), 1e-10))
    return OnGrid(unnorm, xL, xR)


class PiecewiseConstant:
    """A density proportional to `heights` on the intervals between `edges`, sampled exactly by inverse transform."""

    def __init__(self, edges, heights):
        self.e = np.asarray(edges, dtype=float)
        h = np.asarray(heights, dtype=float)
        mass = h * np.diff(self.e)
        self.h = h / mass.sum()
        self.cum = np.concatenate([[0.0], np.cumsum(mass) / mass.sum()])
        self.xL, self.xR = self.e[0], self.e[-1]

    def pdf(self, x):
        x = np.asarray(x, dtype=float)
        j = np.clip(np.searchsorted(self.e, x, side="right") - 1, 0, self.h.size - 1)
        return np.where((x >= self.xL) & (x <= self.xR), self.h[j], 0.0)

    def sample(self, rng, n):
        u = rng.uniform(0.0, 1.0, n)
        j = np.clip(np.searchsorted(self.cum, u, side="right") - 1, 0, self.h.size - 1)
        return self.e[j] + (u - self.cum[j]) / self.h[j]


# ------------------------------------------------------------------------------------------------ Algorithm 1 (finite pool)
class Pool:
    """X0, the low-fidelity values the sample is chosen from, with nearest-neighbour picking without replacement
    (Algorithm 1, line 4; the authors' ship.Rmd, save_seeds). Indices refer to the order X0 was given in."""

    def __init__(self, X0):
        self.X0 = np.asarray(X0, dtype=float)
        self.order = np.argsort(self.X0, kind="mergesort")
        self.xs = self.X0[self.order]
        self.taken = np.zeros(self.X0.size, dtype=bool)     # by position in the sorted order

    def take_sorted(self, pos):
        self.taken[pos] = True
        return int(self.order[pos])

    def tails(self, r_L, r_R):
        """The r_L smallest and r_R largest values, taken; x_L, x_R as eqs. (3.3), (3.5)."""
        n = self.xs.size
        L = [self.take_sorted(i) for i in range(r_L)]
        R = [self.take_sorted(i) for i in range(n - r_R, n)]
        xL = self.xs[r_L - 1] if r_L else -np.inf
        xR = self.xs[n - r_R] if r_R else np.inf
        return L, R, float(xL), float(xR)

    def nearest(self, x):
        """The index of the untaken value nearest to x, taken (ties: the smaller value). None if all are taken."""
        n = self.xs.size
        j = int(np.searchsorted(self.xs, x))
        a, b = j - 1, j
        while a >= 0 and self.taken[a]:
            a -= 1
        while b < n and self.taken[b]:
            b += 1
        if a < 0 and b >= n:
            return None
        if a < 0:
            pos = b
        elif b >= n:
            pos = a
        else:
            pos = a if (x - self.xs[a]) <= (self.xs[b] - x) else b
        return self.take_sorted(pos)


def algorithm1(X0, N, r_L, r_R, proposal_of, rng, f_X):
    """Algorithm 1 on a finite pool: the r_L smallest and r_R largest of X0 whole, N - r_L - r_R values drawn from the
    proposal and replaced by their nearest untaken neighbours. proposal_of(xL, xR) builds p_X once x_L and x_R are
    known. Returns (indices into X0, labels, x, weights by eq. (3.8), the proposal, x_L, x_R). P(X <= x_L) and
    P(X >= x_R) are the pool's own fractions r_L/N0 and r_R/N0 (the R code's true_FX = FALSE)."""
    pool = Pool(X0)
    N0 = pool.xs.size
    L, R, xL, xR = pool.tails(r_L, r_R)
    prop = proposal_of(xL, xR)
    mid = []
    for xd in prop.sample(rng, N - r_L - r_R):
        i = pool.nearest(float(xd))
        if i is None:
            break
        mid.append(i)
    idx = np.array(L + mid + R, dtype=int)
    lab = np.array(["L"] * len(L) + ["0"] * len(mid) + ["R"] * len(R))
    x = pool.X0[idx]
    w = weights_38(x, lab, f_X, prop.pdf, r_L / N0, r_R / N0)
    return idx, lab, x, w, prop, xL, xR


def algorithm2_pool(X0, N, r_L, r_R, n0, f_X, y_of, rng, max_breaks=5):
    """Algorithm 2 on a finite pool, as a user with no high-fidelity value beforehand runs it: the tails as in
    Algorithm 1; n0 initial values drawn uniformly on (x_L, x_R) (each replaced by its nearest untaken neighbour)
    whose high-fidelity values start the PLR fit; then one value at a time from the proposal estimated from the fit
    (eq. 3.25), its high-fidelity value obtained and the PLR refitted with it. The n0 initial values are left out of
    the estimate (Section 5.2), so the estimate uses N values and the user pays for N + n0 high-fidelity runs.
    Whether the tails' high-fidelity values join the PLR fit: the paper's D^(t) holds the initial and the sequential
    values only (Algorithm 2, lines 3 and 11), as does the R code's plrSampler, so they do not. y_of(i) returns the
    high-fidelity value of pool index i. Returns (indices of the N, labels, x, y, weights, indices of the n0, the
    last fit, x_L, x_R)."""
    pool = Pool(X0)
    N0 = pool.xs.size
    L, R, xL, xR = pool.tails(r_L, r_R)
    init = []
    for xd in rng.uniform(xL, xR, n0):
        i = pool.nearest(float(xd))
        if i is not None:
            init.append(i)
    dx = list(pool.X0[init]); dy = [y_of(i) for i in init]
    mid, wmid = [], []
    fit = None
    for _ in range(N - r_L - r_R):
        fit = fit_plr(np.array(dx), np.array(dy), max_breaks=max_breaks, rng=rng)
        prop = plr_proposal(fit, f_X, xL, xR)
        xd = float(prop.sample(rng, 1)[0])
        i = pool.nearest(xd)
        if i is None:
            break
        xi = float(pool.X0[i])
        mid.append(i)
        wmid.append(float(f_X(np.array([xi]))[0] / prop.pdf(np.array([xi]))[0]))
        dx.append(xi); dy.append(y_of(i))
    idx = np.array(L + mid + R, dtype=int)
    lab = np.array(["L"] * len(L) + ["0"] * len(mid) + ["R"] * len(R))
    x = pool.X0[idx]
    c_L, c_R = r_L / idx.size, r_R / idx.size
    c_0 = len(mid) / idx.size
    w = np.concatenate([np.full(len(L), (r_L / N0) / c_L), np.array(wmid) / c_0, np.full(len(R), (r_R / N0) / c_R)])
    y = np.array([y_of(i) for i in idx])
    return idx, lab, x, y, w, np.array(init, dtype=int), fit, xL, xR


# ------------------------------------------------------------------------------------------------ the tails: GPD (4.1)-(4.3)
XI_MIN = -1.0        # the weighted likelihood has a maximum only where xi > XI_MIN (gpd_nll_weighted)


def gpd_nll_weighted(params, z, w):
    """The weighted negative log-likelihood of the generalized Pareto exceedances z > 0 with scale sigma and shape xi
    (the authors' fitgpd.R, lgpd.weight, with phiu = 1, which does not move the maximum), over the region in which it
    has a minimum: sigma > 0, every 1 + xi z/sigma > 0, and xi > XI_MIN = -1. The restriction on xi is not a
    convenience. For xi < -1 the factor 1/xi + 1 lies in (0, 1), so (1/xi + 1) sum(w log(1 + xi z/sigma)) runs to minus
    infinity as the generalized Pareto end point -sigma/xi comes down to the largest exceedance, where the density
    diverges; the likelihood is unbounded and there is nothing to maximise. At xi = -1 the distribution is uniform on
    (0, sigma) and the objective is log(sigma) sum(w), least at sigma = max(z), so the boundary itself is attainable
    and a fit that sits against it is recorded as such (gpd_fit_weighted's detail, at_boundary)."""
    sigma, xi = params
    if sigma <= 0 or xi <= XI_MIN:
        return np.inf
    t = 1.0 + xi * z / sigma
    if np.any(t <= 0):
        return np.inf
    if abs(xi) < 1e-6:
        return float(math.log(sigma) * w.sum() + (w * z).sum() / sigma)
    return float(math.log(sigma) * w.sum() + (1.0 / xi + 1.0) * (w * np.log(t)).sum())


XI_BOUNDARY_TOL = 1e-4      # a fit within this of XI_MIN is recorded as sitting against the boundary


def gpd_fit_weighted(v, w, u, detail=False):
    """Section 4: the weighted maximum likelihood fit of the generalized Pareto distribution (eq. 4.2) to the values
    of v above u, weighted by the importance weights (eq. 3.8), over the region where the weighted likelihood has a
    maximum (gpd_nll_weighted: sigma > 0, the end point above the largest exceedance, and xi > XI_MIN = -1). Starting
    values as the R code's fgpd.weight (sigma = sqrt(6 var)/pi, xi = 0.1), and three more inside the region; minimised
    by Nelder-Mead from each, the R code using BFGS. Returns (xi, sigma, number of exceedances, converged), or with
    detail=True a dict that adds the objective, whether the fit sits against the boundary xi = XI_MIN (within
    XI_BOUNDARY_TOL), and the uniform tail that the boundary stands for."""
    v = np.asarray(v, dtype=float); w = np.asarray(w, dtype=float)
    sel = v > u
    z = v[sel] - u
    ww = w[sel]
    if z.size < 2:
        out = {"xi": float("nan"), "sigma": float("nan"), "n_exceed": int(z.size), "converged": False,
               "nll": float("nan"), "at_boundary": False, "starts_used": 0}
        return out if detail else (out["xi"], out["sigma"], out["n_exceed"], out["converged"])
    s0 = math.sqrt(6.0 * np.var(z, ddof=1)) / math.pi
    zmax = float(z.max())
    starts = (np.array([max(s0, 1e-12), 0.1]), np.array([max(s0, 1e-12), -0.1]),
              np.array([max(z.mean(), 1e-12), 0.0]), np.array([zmax * 1.5, -0.5]),
              np.array([zmax * (1.0 + XI_BOUNDARY_TOL), XI_MIN + 10.0 * XI_BOUNDARY_TOL]))
    best = None
    used = 0
    for start in starts:
        if not np.isfinite(gpd_nll_weighted(start, z, ww)):
            continue
        used += 1
        res = optimize.minimize(lambda p: gpd_nll_weighted(p, z, ww), start, method="Nelder-Mead",
                                options={"xatol": 1e-10, "fatol": 1e-12, "maxiter": 20000})
        if best is None or res.fun < best.fun:
            best = res
    if best is None:
        out = {"xi": float("nan"), "sigma": float("nan"), "n_exceed": int(z.size), "converged": False,
               "nll": float("nan"), "at_boundary": False, "starts_used": used}
        return out if detail else (out["xi"], out["sigma"], out["n_exceed"], out["converged"])
    sigma, xi = float(best.x[0]), float(best.x[1])
    out = {"xi": xi, "sigma": sigma, "n_exceed": int(z.size), "converged": bool(best.success),
           "nll": float(best.fun), "at_boundary": bool(xi - XI_MIN <= XI_BOUNDARY_TOL),
           "uniform_end_point": zmax, "starts_used": used}
    return out if detail else (out["xi"], out["sigma"], out["n_exceed"], out["converged"])


def gpd_sf(t, xi, sigma):
    """The generalized Pareto survival function P(U > t), t >= 0 (eq. 4.2's distribution)."""
    t = np.maximum(np.asarray(t, dtype=float), 0.0)
    if abs(xi) < 1e-12:
        return np.exp(-t / sigma)
    base = 1.0 + xi * t / sigma
    return np.where(base > 0, np.power(np.maximum(base, 1e-300), -1.0 / xi), 0.0)


def gpd_pdf(t, xi, sigma):
    t = np.asarray(t, dtype=float)
    if abs(xi) < 1e-12:
        return np.where(t >= 0, np.exp(-t / sigma) / sigma, 0.0)
    base = 1.0 + xi * t / sigma
    return np.where((t >= 0) & (base > 0), np.power(np.maximum(base, 1e-300), -1.0 / xi - 1.0) / sigma, 0.0)


class Modified:
    """Eq. (4.1): the kernel estimate (3.6) between y_L and y_R, generalized Pareto tails beyond them, fitted by
    weighted maximum likelihood (Section 4) to the values beyond y_L and y_R, each tail scaled by its weighted share of
    the sample (eq. 4.3). y_L and y_R are the rr_L-th smallest and the rr_R-th largest Y (the R code's generate_dens;
    the paper uses 25 in Section 6).

    tail_rule "authors" (the default, used throughout Stage 17) follows the R code (sampler.R, generate_dens and
    Fbar_generator): the shares count the values strictly beyond the thresholds, c_L = (1/N) sum 1(Y_i < y_L) w_i and
    c_R = (1/N) sum 1(Y_i > y_R) w_i with the weights normalised to sum to N, which are the values the generalized
    Pareto fits use (exceedances strictly above the threshold, fitgpd.R); the right tail takes over for y > y_R and the
    left for y <= y_L. tail_rule "paper" counts 1(Y_i >= y_R) as eq. (4.3) is printed (and 1(Y_i <= y_L)); the
    difference is the threshold value itself.

    renormalise: the paper allows a further normalisation, the pieces not integrating to one; True divides every piece
    by the total mass c_L + (kernel mass between y_L and y_R) + c_R, so that the distribution function reaches 1.
    The R code does not renormalise; the reproduction of the paper's case compares densities with renormalise=False.

    rr_R = None fits the lower tail alone (Part B's way with the lower tail fitted, D200 (2)): no generalized Pareto
    fit above, the kernel estimate kept above y_L, and the total c_L + (kernel mass above y_L)."""

    def __init__(self, Y, w, h, rr_L, rr_R, tail_rule="authors", renormalise=True, fitter=None, levels=None):
        """fitter(v, w, u) -> (xi, sigma, n_exceed, converged) replaces the weighted maximum likelihood fit and levels
        = (c_L, c_R) replaces the tail shares; both exist only so that src/stage17_gate.py can mirror how the authors'
        saved results were made. Stage 17 uses neither."""
        if tail_rule not in ("authors", "paper"):
            raise ValueError(tail_rule)
        fitter = gpd_fit_weighted if fitter is None else fitter
        self.Y = np.asarray(Y, dtype=float); self.w = np.asarray(w, dtype=float); self.h = float(h)
        self.rule = tail_rule
        ys = np.sort(self.Y)
        n = ys.size
        self.upper = rr_R is not None          # rr_R = None: the lower tail alone, the kernel estimate above y_L
        self.yL = float(ys[rr_L - 1])
        self.yR = float(ys[n - rr_R]) if self.upper else math.inf
        wn = normalised(self.w) / n
        if tail_rule == "authors":
            self.cL = float(wn[self.Y < self.yL].sum())
            self.cR = float(wn[self.Y > self.yR].sum())
        else:
            self.cL = float(wn[self.Y <= self.yL].sum())
            self.cR = float(wn[self.Y >= self.yR].sum())
        if levels is not None:
            self.cL, self.cR = float(levels[0]), float(levels[1])
        if self.upper:
            self.xiR, self.sR, self.nR, self.okR = fitter(self.Y, self.w, self.yR)
        else:
            self.cR = 0.0
            self.xiR = self.sR = self.nR = self.okR = None
        self.xiL, self.sL, self.nL, self.okL = fitter(-self.Y, self.w, -self.yL)
        kL, kR = kde_cdf([self.yL, self.yR], self.Y, self.w, self.h)
        self.k_mid = float(kR - kL)
        self.kL = float(kL)
        self.total = self.cL + self.k_mid + self.cR if renormalise else 1.0

    def _sides(self, y):
        lo = y <= self.yL
        if not self.upper:
            return lo, np.zeros(y.shape, dtype=bool)
        hi = (y > self.yR) if self.rule == "authors" else (y >= self.yR)
        return lo, hi & ~lo

    def pdf(self, y):
        y = np.atleast_1d(np.asarray(y, dtype=float))
        out = kde_pdf(y, self.Y, self.w, self.h)
        lo, hi = self._sides(y)
        if lo.any():
            out[lo] = self.cL * gpd_pdf(self.yL - y[lo], self.xiL, self.sL)
        if hi.any():
            out[hi] = self.cR * gpd_pdf(y[hi] - self.yR, self.xiR, self.sR)
        return out / self.total

    def cdf(self, y):
        y = np.atleast_1d(np.asarray(y, dtype=float))
        out = np.empty(y.size)
        lo, hi = self._sides(y)
        mid = ~lo & ~hi
        out[lo] = self.cL * gpd_sf(self.yL - y[lo], self.xiL, self.sL)
        if mid.any():
            out[mid] = self.cL + kde_cdf(y[mid], self.Y, self.w, self.h) - self.kL
        if hi.any():
            out[hi] = self.cL + self.k_mid + self.cR * (1.0 - gpd_sf(y[hi] - self.yR, self.xiR, self.sR))
        return out / self.total


# ------------------------------------------------------------------------------------------------ quantiles
def quantile_of(cdf, p, lo, hi, tol=1e-10):
    """The value q with cdf(q) = p, by bisection on a bracket [lo, hi] widened until it holds p (cdf increasing). Not
    a number where the distribution function is not a number at an end of the bracket, or 200 doublings do not bring
    it to p: there is no quantile, where the search had gone on to return the end of its widened bracket (D208)."""
    a, b = float(lo), float(hi)
    span = max(b - a, 1.0)
    for _ in range(200):
        Fa = float(cdf(np.array([a]))[0])
        if math.isnan(Fa):
            return float("nan")
        if Fa <= p:
            break
        a -= span; span *= 2
    else:
        return float("nan")
    span = max(b - a, 1.0)
    for _ in range(200):
        Fb = float(cdf(np.array([b]))[0])
        if math.isnan(Fb):
            return float("nan")
        if Fb >= p:
            break
        b += span; span *= 2
    else:
        return float("nan")
    for _ in range(300):
        c = 0.5 * (a + b)
        if cdf(np.array([c]))[0] < p:
            a = c
        else:
            b = c
        if b - a <= tol * max(1.0, abs(c)):
            break
    return 0.5 * (a + b)


# ------------------------------------------------------------------------------------------------ the paper's m3 case
class M3Homoscedastic:
    """The paper's Section 6.2.2 case m3 with homoscedastic noise (Table 2, third row; the authors' simulation.Rmd,
    "m3 homoscedastic setting"): X ~ N(5, 1), Y = exp(X/2) + 6 eps, eps ~ N(0, 1), N0 = 10^6, N = 150,
    r_L = r_R = 25, h = 3. The true density of Y is the convolution of Ytilde = exp(X/2) (zero for y <= 0, the R
    code's ytlim = 0) with N(0, 6^2), integrated over |z| <= 5 sigma as the R code integrates it."""

    mu, sd, sigma = 5.0, 1.0, 6.0
    N0, N, r, h = 10 ** 6, 150, 25, 3.0

    @staticmethod
    def m(x):
        return np.exp(np.asarray(x, dtype=float) / 2.0)

    @staticmethod
    def m_prime(x):
        return 0.5 * np.exp(np.asarray(x, dtype=float) / 2.0)

    @staticmethod
    def m_inv(y):
        return 2.0 * np.log(np.asarray(y, dtype=float))

    def f_X(self, x):
        x = np.asarray(x, dtype=float)
        return np.exp(-0.5 * ((x - self.mu) / self.sd) ** 2) * INV_SQRT2PI / self.sd

    def f_ytilde(self, y):
        y = np.asarray(y, dtype=float)
        out = np.zeros_like(y)
        pos = y > 0
        out[pos] = self.f_X(2.0 * np.log(y[pos])) * 2.0 / y[pos]
        return out

    def f_Y(self, y, n=20001):
        """The true density, by the composite Simpson rule over z in [-5 sigma, 5 sigma] split at y (where the
        density of Ytilde starts)."""
        y = np.atleast_1d(np.asarray(y, dtype=float))
        out = np.empty(y.size)
        s = self.sigma
        for i, yy in enumerate(y):
            # f_Ytilde(yy - z) is zero for z >= yy: integrate z over [-5s, min(5s, yy)]
            b = min(5 * s, yy)
            if b <= -5 * s:
                out[i] = 0.0
                continue
            z = np.linspace(-5 * s, b, n)
            g = self.f_ytilde(yy - z) * np.exp(-0.5 * (z / s) ** 2) * INV_SQRT2PI / s
            hstep = (b + 5 * s) / (n - 1)
            out[i] = hstep / 3.0 * (g[0] + g[-1] + 4.0 * g[1:-1:2].sum() + 2.0 * g[2:-1:2].sum())
        return out

    def sample_y(self, rng, x):
        return self.m(x) + self.sigma * rng.standard_normal(np.size(x))


def m3_replication(case, seed):
    """One replication of the paper's design for the m3 case as the authors ran it (generate100.R, generate_ldens,
    plr = F; sampler.R, IS_sampler with true_FX = FALSE): the population X0 of N0 draws; the r smallest and r largest
    whole; the middle N - 2r from the uniform or the optimal proposal (drawn continuously, as the R code draws them,
    not picked from X0); the tail probabilities from the population's distribution function F0 as the R code computes
    them, P(X <= x_L) = F0(x_L) = r/N0 and P(X >= x_R) = 1 - F0(x_R) = (r - 1)/N0 (eqs. 3.2 and 3.5 count x_R itself,
    r/N0; the authors' saved weights, 1e-4 and 9.6e-5 for their tails, show the R code's values); the true f_X for the
    middle weights; new noise for every Y; and "random", N values drawn from f_X with weights 1. Returns
    {method: (Y, w, x)} for random, uniform and optimal (modified uses the optimal sample)."""
    rng = np.random.default_rng(seed)
    X0 = rng.normal(case.mu, case.sd, case.N0)
    X0.sort()
    r, N = case.r, case.N
    xl, xr = X0[:r], X0[-r:]
    xL, xR = X0[r - 1], X0[case.N0 - r]
    P_L, P_R = r / case.N0, (r - 1) / case.N0
    out = {}
    for name in ("uniform", "optimal"):
        prop = Uniform(xL, xR) if name == "uniform" else MonotoneOptimal(case.m, case.m_prime, case.m_inv, xL, xR)
        xm = prop.sample(rng, N - 2 * r)
        x = np.concatenate([xl, xm, xr])
        lab = np.array(["L"] * r + ["0"] * (N - 2 * r) + ["R"] * r)
        w = weights_38(x, lab, case.f_X, prop.pdf, P_L, P_R)
        out[name] = (case.sample_y(rng, x), w, x)
    xrand = rng.normal(case.mu, case.sd, N)
    out["random"] = (case.sample_y(rng, xrand), np.ones(N), xrand)
    return out
