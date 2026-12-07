"""Stage 17, Part A0.2: how the authors' saved results for the paper's case m3 were made, where that differs from the
code they published, so that the gate compares like with like. Nothing here is used by Stage 17's own estimates.

Two differences were found after the gate's first run (results/stage17_gate.json, first attempt; the record is in
results/stage17_gate_attempts.json):

1. The tail level. The saved estimates with generalized Pareto tails (figures/mexp-homoN6_homo_noise6.rds, committed
   15 Feb 2024) scale their tails by the authors' Fbar_generator as it was before their commit 866a476 of
   21 Dec 2023: the middle values weighted as if drawn from the uniform proposal, (x_R - x_L) mean(1(Y > u) f_X(X))
   (1 - P_L - P_R), plus P_R times the fraction of the right-tail values above u (and the mirror image on the left).
   Computed on the authors' own saved samples this gives the level behind every one of their 100 saved curves to
   six digits; the published code (and eq. 4.3) gives the weighted share of the values beyond the threshold, which
   is what src/stage17_mf.py computes.
2. The generalized Pareto fit. The authors' fgpd.weight maximises the weighted likelihood with R's optim, method
   BFGS, numerical gradient (central differences, step 1e-3), relative tolerance sqrt(machine epsilon), started at
   sigma = sqrt(6 var)/pi and xi = 0.1, on the raw importance weights (their tail weights 1e-4), with the constant
   log(n_u/n) sum(w) in the objective. That optimiser stops short of the maximum on the flat ridge of the generalized
   Pareto likelihood (its xi stays nearer the start); src/stage17_mf.py maximises the likelihood. r_optim_bfgs ports
   R's vmmin and its numerical gradient (R's src/appl/optim.c), so that the authors' fits can be repeated. Where the
   ridge is flat the point at which that optimiser stops turns on the last digits of the objective, so the objective
   is evaluated with R's own arithmetic (r_sum, r_log, r_var): with numpy's sums instead, about a third of the
   authors' right-tail fits are not repeated (results/stage17_gate_paired_run1.json).
"""
import math

import numpy as np

R_RELTOL = math.sqrt(np.finfo(float).eps)        # optim's default reltol, sqrt(.Machine$double.eps)


def r_optim_bfgs(fn, par, maxit=100, reltol=R_RELTOL, ndeps=1e-3):
    """R's optim(par, fn, method = "BFGS") without an analytic gradient: vmmin (variable metric, Nash 1990) with
    stepredn 0.2, acctol 1e-4, reltest 10, and the central-difference gradient of optim's fmingr. Returns (par,
    value, fn count, gradient count, convergence code 0/1)."""
    stepredn, acctol, reltest = 0.2, 0.0001, 10.0
    n = len(par)
    b = np.array(par, dtype=float)
    cnt = {"f": 0, "g": 0}

    def F(p):
        cnt["f"] += 1
        return float(fn(p))

    def G(p):
        g = np.empty(n)
        for i in range(n):
            x = p.copy()
            x[i] = p[i] + ndeps
            v1 = float(fn(x))
            x[i] = p[i] - ndeps
            v2 = float(fn(x))
            g[i] = (v1 - v2) / (2.0 * ndeps)
            if not math.isfinite(g[i]):
                raise FloatingPointError("non-finite finite-difference value [%d]" % (i + 1))
        return g

    f = F(b)
    if not math.isfinite(f):
        raise ValueError("initial value in 'vmmin' is not finite")
    Fmin = f
    funcount = gradcount = 1
    g = G(b)
    it = 1
    ilast = gradcount
    B = np.eye(n)
    count = 0
    while True:
        if ilast == gradcount:
            B = np.eye(n)
        X = b.copy()
        c = g.copy()
        t = np.empty(n)
        gradproj = 0.0
        for i in range(n):
            s = 0.0
            for j in range(i + 1):
                s -= B[i][j] * g[j]
            for j in range(i + 1, n):
                s -= B[j][i] * g[j]
            t[i] = s
            gradproj += s * g[i]
        if gradproj < 0.0:
            steplength = 1.0
            accpoint = False
            while True:
                count = 0
                for i in range(n):
                    b[i] = X[i] + steplength * t[i]
                    if reltest + X[i] == reltest + b[i]:
                        count += 1
                if count < n:
                    f = F(b)
                    funcount += 1
                    accpoint = math.isfinite(f) and (f <= Fmin + gradproj * steplength * acctol)
                    if not accpoint:
                        steplength *= stepredn
                if count == n or accpoint:
                    break
            enough = (f > -math.inf) and abs(f - Fmin) > reltol * (abs(Fmin) + reltol)
            if not enough:
                count = n
                Fmin = f
            if count < n:
                Fmin = f
                g = G(b)
                gradcount += 1
                it += 1
                D1 = 0.0
                for i in range(n):
                    t[i] = steplength * t[i]
                    c[i] = g[i] - c[i]
                    D1 += t[i] * c[i]
                if D1 > 0:
                    D2 = 0.0
                    for i in range(n):
                        s = 0.0
                        for j in range(i + 1):
                            s += B[i][j] * c[j]
                        for j in range(i + 1, n):
                            s += B[j][i] * c[j]
                        X[i] = s
                        D2 += s * c[i]
                    D2 = 1.0 + D2 / D1
                    for i in range(n):
                        for j in range(i + 1):
                            B[i][j] += (D2 * t[i] * t[j] - X[i] * t[j] - t[i] * X[j]) / D1
                else:
                    ilast = gradcount
            else:
                if ilast < gradcount:
                    count = 0
                    ilast = gradcount
        else:
            count = 0
            if ilast == gradcount:
                count = n
            else:
                ilast = gradcount
        if it >= maxit:
            break
        if gradcount - ilast > 2 * n:
            ilast = gradcount
        if not (count != n or ilast != gradcount):
            break
    return b, Fmin, funcount, gradcount, (0 if it < maxit else 1)


def r_sum(a):
    """R's sum() of doubles (rsum in R's summary.c): a sequential sum in a long double accumulator, returned as a
    double. numpy's sum adds in another order and in double, which is enough to move the authors' fits (see
    fgpd_weight_authors)."""
    a = np.asarray(a, dtype=float)
    if a.size == 0:
        return 0.0
    return float(np.cumsum(a.astype(np.longdouble))[-1])


def r_log(a):
    """R's log() of a double vector: the C library's log, value by value (Python's math.log calls the same function;
    numpy's own log differs from it in the last place for about one value in a hundred on this machine). Only called
    where every value is positive."""
    return np.array([math.log(float(v)) for v in np.asarray(a, dtype=float)])


def r_var(x):
    """R's var() of a double vector (cov.c, cov_na_1 with its MEAN_): the mean as a long double sum divided by n, with
    one correcting pass, rounded to double; then the sum of the squared deviations in long double, divided by n - 1
    and rounded to double."""
    LD = np.longdouble
    xl = np.asarray(x, dtype=float).astype(LD)
    n = xl.size
    tmp = np.cumsum(xl)[-1] / LD(n)
    if math.isfinite(float(tmp)):
        tmp = tmp + np.cumsum(xl - tmp)[-1] / LD(n)
    dev = xl - LD(float(tmp))
    return float(np.cumsum(dev * dev)[-1] / LD(n - 1))


def authors_nll(p, xu, wu, u, phiu):
    """The authors' nlgpd.weight with finitelik (fitgpd.R): minus the weighted generalized Pareto log-likelihood of the
    exceedances xu of u with weights wu, -log(sigma) sum(w) - (1/xi + 1) sum(log(1 + xi (x - u)/sigma) w)
    + log(phiu) sum(w) (the exponential form where |xi| < 1e-6), or 1e6 where it is infinite (sigma <= 0 or some
    1 + xi (x - u)/sigma <= 0); with R's sums and log (r_sum, r_log), in the order R evaluates the expression."""
    sigmau, xi = float(p[0]), float(p[1])
    with np.errstate(all="ignore"):
        yu = (xu - u) / sigmau
        syu = 1.0 + xi * yu
        bad = (not np.all(np.isfinite(syu))) or np.min(syu) <= 0 or sigmau <= 0
    if bad:
        return 1e6
    sw = r_sum(wu)
    if abs(xi) < 1e-6:
        ll = -math.log(sigmau) * sw - r_sum(yu * wu) + math.log(phiu) * sw
    else:
        ll = -math.log(sigmau) * sw - (1.0 / xi + 1.0) * r_sum(r_log(syu) * wu) + math.log(phiu) * sw
    return -ll


def authors_start(xu, u):
    """fgpd.weight's starting values: sigma = sqrt(6 var(x - u))/pi (R's var, r_var) and xi = 0.1."""
    return np.array([math.sqrt(6.0 * r_var(np.asarray(xu, dtype=float) - u)) / math.pi, 0.1])


def fgpd_weight_authors(v, w, u):
    """The authors' fgpd.weight (fitgpd.R) on the values v above u with raw weights w: authors_nll with
    phiu = n_u/n, minimised by r_optim_bfgs from authors_start with maxit 10000. Returns (xi, sigma, n_u, converged
    as fgpd.weight judges it: optim's code 0, no parameter left at its start, and a value below 1e6)."""
    v = np.asarray(v, dtype=float); w = np.asarray(w, dtype=float)
    n = v.size
    sel = v > u
    xu = v[sel]; wu = w[sel]; nu = xu.size
    if nu < 2:
        return float("nan"), float("nan"), int(nu), False
    p0 = authors_start(xu, u)
    phiu = nu / n
    par, val, _, _, code = r_optim_bfgs(lambda p: authors_nll(p, xu, wu, u, phiu), p0, maxit=10000)
    conv = not (code != 0 or np.any(par == p0) or abs(val) >= 1e6)
    return float(par[1]), float(par[0]), int(nu), bool(conv)


def old_tail_levels(x, Y, f_X, r, P_L, P_R, yL, yR):
    """The authors' Fbar_generator before their commit 866a476 (sampler.R as of 1faa934), evaluated at y_L (left) and
    y_R (right), for a sample ordered as the R code builds it (the r left-tail values, the middle, the r right-tail
    values): (x_R - x_L) mean over the middle of 1(Y > u) f_X(X) times (1 - P_R - P_L), plus P times the fraction of the
    tail's r values beyond u, with x_L = x[r], x_R = x[n - r + 1] (1-based)."""
    x = np.asarray(x, dtype=float); Y = np.asarray(Y, dtype=float)
    n = Y.size
    xL, xR = x[r - 1], x[n - r]
    mid = slice(r, n - r)
    fx = f_X(x[mid])
    FR = (xR - xL) * np.mean((Y[mid] > yR) * fx) * (1 - P_R - P_L) + P_R * np.mean(Y[n - r:] > yR)
    FL = (xR - xL) * np.mean((-Y[mid] > -yL) * fx) * (1 - P_R - P_L) + P_L * np.mean(-Y[:r] > -yL)
    return float(FL), float(FR)
