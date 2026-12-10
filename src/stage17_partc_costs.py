"""Stage 17, Part C item 3 (Brief 35; DECISIONS.md D200 (7) and D202): the error of the 5 % quantile of E3 for a
fixed budget in core-hours under four plans.

This step is computed from fitted relations, not measured, and the chain applies the paper's estimator twice. It is
this study's construction, not the paper's. Both facts are said wherever its numbers appear (the brief).

The truth is synthetic. The 50,000 new draws' E2 in PT-Exp4 (Part B item 2's population); EX* = m_X(E2) + e_X, m_X
the paper's piecewise linear fit of EX on E2 over the pool of A and B in PT-Exp4 and e_X normal with that fit's
residual standard deviation; E3* = m_3(EX*) + e_3, m_3 the same fit of E3 on EX over Part C's random 150; a new truth
for each repetition, its target its own 5 % quantile of E3* (the 2,500th smallest). The costs are Part A0's at the
nominal draw of PT-Exp4. Four plans at budgets of 50, 100 and 200 core-hours:

  brute    E3 at draws chosen at random with the whole budget; the estimate the k-th smallest, k = ceil(0.05 n).
  lumped   E2 at all 50,000, E3 at the draws the paper's Algorithm 2 chooses with the rest.
  section  half the budget for EX at draws chosen at random, half for E3 at the draws Algorithm 2 chooses among
           those, EX their low-fidelity value and their unweighted kernel estimate its density.
  chain    E2 at all 50,000, then half the rest for EX at the draws Algorithm 2 chooses on E2 and half for E3 at the
           draws Algorithm 2 chooses among those on EX; each E3 weighted by the product of its draw's two weights,
           the second application's density of EX the unweighted kernel estimate of the first one's chosen EX
           (D202 (1), which corrects D200 (7)'s weighted estimate).

Each application of Algorithm 2 takes n_0 = 15 initial values inside the budget and r = round(N/6) whole at each
end, and a plan is computed at a budget only where every r is at least 3 (D202 (2)). The three sampled plans'
estimate is Part B's: the lower tail fitted on r values (`stage17_mf.Modified`). The error is the root mean square of
the estimate minus the target over 200 repetitions per plan and budget, each seeded [20261207, 8, budget,
repetition, plan]; the truth is drawn first from that stream, then the plan.

Usage:
  python3 src/stage17_partc_costs.py check-chain                   # D202 (1)'s stand-ins, results/stage17_partc_costs_chain_check.json
  python3 src/stage17_partc_costs.py relations                     # the fitted relations, once Part A's A and B and Part C's random 150 are in
  python3 src/stage17_partc_costs.py work --worker K --of W        # repetitions, resumable (results/stage17_runs/partc_costs/)
  python3 src/stage17_partc_costs.py run-again --units B:PLAN:K ... # repetitions run again after a registered repair (D208)
  python3 src/stage17_partc_costs.py report                        # results/stage17_partc_costs.json
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import argparse
import glob
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_mf as MF                    # noqa: E402
import stage17_partb as PB                 # noqa: E402

RES = os.path.join(os.path.dirname(HERE), "results")
RUNS = os.path.join(RES, "stage17_runs", "partc_costs")
SEED = 20261207                            # this stage's seed (stage17_models.SEED)
STREAM = 8                                 # Part C item 3's streams [SEED, 8, budget, repetition, plan] (D200 (6), (7))
P = 0.05                                   # the quantile whose error is computed (the brief)
BUDGETS_H = (50, 100, 200)                 # core-hours (D200 (7))
PLANS = ("brute", "lumped", "section", "chain")
N_REPS = 200                               # repetitions per plan and budget (D200 (7))
N_INIT = 15                                # Algorithm 2's initial values, inside the budget (D200 (3), (7))
R_MIN = 3                                  # the least r with a lower-tail fit: r - 1 values lie below y_L (D202 (2))
TAB_POINTS = 8193                          # the tabulated density of E2 (D202 (5))
TAB_REACH = 8.0                            # the table reaches this many bandwidths beyond the values


# ------------------------------------------------------------------------------------------------ budgets
def _alg2_sizes(n_high, n0):
    N = n_high - n0
    return N, (PB.r_of(N) if N > 0 else 0)


def counts(budget_h, costs, M, n0=N_INIT, n_e2=None):
    """What each plan buys with budget_h core-hours at costs (seconds of one E2, EX and E3 threshold) and M draws:
    the thresholds of each model, Algorithm 2's N (the values its estimate uses, after the n0 initial ones) and r at
    each application (a random choice's N its count, with r None), and whether the plan can be computed: every r at
    least R_MIN and every population at least N + n0 (D202 (2)). n_e2: the E2 searches paid for, every new draw's,
    where some are left out of the population of M (D202 (6)); M where not given."""
    n_e2 = M if n_e2 is None else int(n_e2)
    B = float(budget_h) * 3600.0
    out = {}
    n3 = int(B // costs["E3"])
    out["brute"] = {"E2": 0, "EX": 0, "E3": n3, "N": [n3], "r": [None], "computable": n3 >= 1}
    rest = max(B - n_e2 * costs["E2"], 0.0)
    n3 = int(rest // costs["E3"])
    N, r = _alg2_sizes(n3, n0)
    out["lumped"] = {"E2": n_e2, "EX": 0, "E3": n3, "N": [N], "r": [r],
                     "computable": r >= R_MIN and M >= N + n0}
    nx = int((B / 2.0) // costs["EX"])
    n3 = int((B / 2.0) // costs["E3"])
    N, r = _alg2_sizes(n3, n0)
    out["section"] = {"E2": 0, "EX": nx, "E3": n3, "N": [nx, N], "r": [None, r],
                      "computable": r >= R_MIN and nx >= N + n0}
    nx = int((rest / 2.0) // costs["EX"])
    n3 = int((rest / 2.0) // costs["E3"])
    N1, r1 = _alg2_sizes(nx, n0)
    N2, r2 = _alg2_sizes(n3, n0)
    out["chain"] = {"E2": n_e2, "EX": nx, "E3": n3, "N": [N1, N2], "r": [r1, r2],
                    "computable": r1 >= R_MIN and r2 >= R_MIN and M >= N1 + n0 and N1 >= N2 + n0}
    return out


# ------------------------------------------------------------------------------------------------ the truth
def relation(fit, x):
    """A fitted piecewise linear relation (its knots and values) at x, carried beyond the end knots by the end
    slopes, as R's predict carries a segmented fit (D202 (3))."""
    kn = np.asarray(fit["knots"], dtype=float)
    v = np.asarray(fit["values"], dtype=float)
    x = np.atleast_1d(np.asarray(x, dtype=float))
    out = np.interp(x, kn, v)
    lo, hi = x < kn[0], x > kn[-1]
    out[lo] = v[0] + (v[1] - v[0]) / (kn[1] - kn[0]) * (x[lo] - kn[0])
    out[hi] = v[-1] + (v[-1] - v[-2]) / (kn[-1] - kn[-2]) * (x[hi] - kn[-1])
    return out


def _k(n):
    return max(int(math.ceil(P * n - 1e-9)), 1)


def truth(X, rel, rng):
    """One synthetic truth over the draws X (their E2): EX* and then E3*, the two noises drawn in that order from rng,
    and the target, the k-th smallest E3*, k = ceil(0.05 M)."""
    X = np.asarray(X, dtype=float)
    ex = relation(rel["m_X"], X) + rng.normal(0.0, rel["s_X"], X.size)
    e3 = relation(rel["m_3"], ex) + rng.normal(0.0, rel["s_3"], X.size)
    return {"EX": ex, "E3": e3, "target": float(np.sort(e3)[_k(X.size) - 1])}


# ------------------------------------------------------------------------------------------------ densities and the estimate
def unweighted_kde(v):
    """The kernel estimate of the values v, each counted once, bandwidth `stage17_partb.bandwidth`."""
    v = np.asarray(v, dtype=float)
    h = PB.bandwidth(v)
    ones = np.ones(v.size)

    def f(x):
        return MF.kde_pdf(x, v, ones, h)
    f.h = h
    return f


def tabulated_kde(X, points=TAB_POINTS):
    """The kernel estimate of X (bandwidth `stage17_partb.bandwidth`) tabulated once on `points` energies reaching
    TAB_REACH bandwidths beyond the values and interpolated linearly between them, zero outside (D202 (5))."""
    X = np.asarray(X, dtype=float)
    h = PB.bandwidth(X)
    grid = np.linspace(float(X.min()) - TAB_REACH * h, float(X.max()) + TAB_REACH * h, points)
    dens = MF.kde_pdf(grid, X, np.ones(X.size), h)

    def f(x):
        return np.interp(np.atleast_1d(np.asarray(x, dtype=float)), grid, dens, left=0.0, right=0.0)
    f.h = h
    return f


def estimate(y, w, r, detail=False):
    """A sampled plan's estimate of the 5 % quantile of E3: Part B's estimate with the lower tail fitted on r values
    (`stage17_mf.Modified` with rr_R None), its bandwidth `stage17_partb.bandwidth` of the weighted values. Not a
    number where the tail has no fit."""
    y = np.asarray(y, dtype=float)
    w = np.asarray(w, dtype=float)
    est = MF.Modified(y, w, PB.bandwidth(y, w), r, None)
    if not (np.isfinite(est.xiL) and np.isfinite(est.sL)):
        q = float("nan")
    else:
        q = float(MF.quantile_of(est.cdf, P, float(y.min()), float(y.max())))
    if detail:
        return q, {"converged": bool(est.okL), "xi": float(est.xiL), "y_L": est.yL}
    return q


# ------------------------------------------------------------------------------------------------ the plans
def plan_brute(t, n3, rng):
    sel = rng.choice(t["E3"].size, n3, replace=False)
    return float(np.sort(t["E3"][sel])[_k(n3) - 1]), {"sel": sel}


def plan_lumped(X, fX, t, N, r, rng, n0=N_INIT):
    E3 = t["E3"]
    idx, lab, x, y, w, init, fit, xL, xR = MF.algorithm2_pool(
        np.asarray(X, dtype=float), N, r, r, n0, fX, lambda i: float(E3[i]), rng)
    q, d = estimate(y, w, r, detail=True)
    return q, dict(d, idx=idx, y=y, w=w, init=init)


def plan_section(t, nx, N, r, rng, n0=N_INIT):
    sel = rng.choice(t["EX"].size, nx, replace=False)
    pool = t["EX"][sel]
    f = unweighted_kde(pool)
    E3 = t["E3"]
    idx, lab, x, y, w, init, fit, xL, xR = MF.algorithm2_pool(pool, N, r, r, n0, f, lambda i: float(E3[sel[i]]), rng)
    q, d = estimate(y, w, r, detail=True)
    return q, dict(d, sel=sel, idx=idx, y=y, w=w, f=f, init=init)


def plan_chain(X, fX, t, N, r, rng, n0=N_INIT):
    """The chain: Algorithm 2 on E2 for EX, then Algorithm 2 on those draws' EX for E3, the second application's
    density the unweighted kernel estimate of the first one's chosen EX, and each E3 weighted by the product of its
    draw's two weights (D202 (1))."""
    EX, E3 = t["EX"], t["E3"]
    idx1, lab1, x1, y1, w1, init1, fit1, _, _ = MF.algorithm2_pool(
        np.asarray(X, dtype=float), N[0], r[0], r[0], n0, fX, lambda i: float(EX[i]), rng)
    f2 = unweighted_kde(y1)
    idx2, lab2, x2, y2, w2, init2, fit2, _, _ = MF.algorithm2_pool(
        y1, N[1], r[1], r[1], n0, f2, lambda j: float(E3[idx1[j]]), rng)
    w = w1[idx2] * w2
    y = E3[idx1[idx2]]
    q, d = estimate(y, w, r[1], detail=True)
    return q, dict(d, idx1=idx1, w1=w1, y1=y1, idx2=idx2, w2=w2, w=w, y=y, f2=f2)


def one(plan, X, fX, rel, c, budget, k, n0=N_INIT):
    """Repetition k of a plan at a budget: the truth and then the plan from the stream [SEED, 8, budget, k, plan]."""
    rng = np.random.default_rng([SEED, STREAM, int(budget), int(k), PLANS.index(plan)])
    t = truth(X, rel, rng)
    if plan == "brute":
        q, d = plan_brute(t, c["N"][0], rng)
    elif plan == "lumped":
        q, d = plan_lumped(X, fX, t, c["N"][0], c["r"][0], rng, n0)
    elif plan == "section":
        q, d = plan_section(t, c["N"][0], c["N"][1], c["r"][1], rng, n0)
    else:
        q, d = plan_chain(X, fX, t, c["N"], c["r"], rng, n0)
    return {"estimate_J": q, "target_J": t["target"], "converged": d.get("converged")}


def summarise(est, target):
    """The error of a plan's estimates against their targets: root mean square, mean and standard deviation of the
    differences over the repetitions whose estimate is a number; the others counted (D202 (6))."""
    e = np.asarray(est, dtype=float)
    t = np.asarray(target, dtype=float)
    ok = np.isfinite(e)
    out = {"n_used": int(ok.sum()), "n_not_finite": int((~ok).sum())}
    if ok.any():
        d = e[ok] - t[ok]
        out.update(rmse_J=float(np.sqrt(np.mean(d ** 2))), bias_J=float(np.mean(d)),
                   sd_J=float(np.std(d, ddof=1)) if d.size > 1 else 0.0, mean_target_J=float(np.mean(t[ok])))
        out["rmse_over_mean_target"] = out["rmse_J"] / out["mean_target_J"]
    return out


def run(X, rel, costs, budgets=BUDGETS_H, n_reps=N_REPS, plans=PLANS, n0=N_INIT, done=None, record=None,
        n_e2=None):
    """Every plan at every budget, n_reps repetitions each, in one process. done maps (budget, plan, k) to a recorded
    repetition, which is used and not computed again; record(budget, plan, k, rep) is called with each new one."""
    X = np.asarray(X, dtype=float)
    done = {} if done is None else done
    fX = tabulated_kde(X)
    rows = {}
    for b in budgets:
        n = counts(b, costs, X.size, n0, n_e2)
        for plan in PLANS:
            if plan not in plans:
                continue
            c = n[plan]
            row = dict(c)
            rows["%s|%s" % (b, plan)] = row
            if not c["computable"]:
                continue
            reps = []
            for k in range(n_reps):
                rep = done.get((int(b), plan, k))
                if rep is None:
                    t0 = time.time()
                    rep = one(plan, X, fX, rel, c, b, k, n0)
                    rep["wall_s"] = time.time() - t0
                    if record is not None:
                        record(b, plan, k, rep)
                reps.append(rep)
            row.update(summarise([r["estimate_J"] for r in reps], [r["target_J"] for r in reps]))
            row["not_converged"] = sum(1 for r in reps if r.get("converged") is False)
            row["run_again"] = sum(1 for r in reps if "replaced" in r)
            row["wall_s"] = float(sum(r.get("wall_s", 0.0) for r in reps))
    return {"rows": rows, "budgets_h": list(budgets), "plans": [p for p in PLANS if p in plans], "n_reps": n_reps,
            "n0": n0, "r_min": R_MIN, "M": int(X.size), "costs_s": dict(costs)}


# ------------------------------------------------------------------------------------------------ D202 (1)'s evidence
def _wF(v, w, t):
    w = np.asarray(w, dtype=float)
    return float(w[np.asarray(v) <= t].sum() / w.sum())


def chain_composition_check(n_reps=300, M=20000, N1=400, N2=80):
    """Two importance samplings composed by the product of their weights, on a stand-in population (E2-like X
    lognormal, an S-shaped mean function for Y, Z linear in Y, normal noises) with Algorithm 1 and a uniform proposal at
    both steps, so that the first step's sample is far from the population's spread. The second step's density is the
    unweighted kernel estimate of the first step's chosen Y, or (as D200 (7) first had it) their kernel estimate
    weighted by the first weights; both from the same streams. Reports the composed estimate of the distribution
    function of Z at the population's 5 % and 50 % quantiles, averaged over the repetitions, beside the first step
    alone."""
    g = np.random.default_rng([SEED, STREAM, 0])
    X = g.lognormal(8.4, 0.25, M)
    Y = 1.2 * X + 400.0 * np.tanh((X - 4500.0) / 800.0) + g.normal(0.0, 150.0, M)
    Z = 0.9 * Y + g.normal(0.0, 100.0, M)
    qZ = [PB.pool_quantile(Z, 0.05), PB.pool_quantile(Z, 0.5)]
    fX = unweighted_kde(X)
    r1, r2 = PB.r_of(N1), PB.r_of(N2)
    F = {"first": [], "unweighted": [], "weighted": []}
    for k in range(n_reps):
        rng = np.random.default_rng([SEED, STREAM, 0, k])
        idx1, _, _, w1, _, _, _ = MF.algorithm1(X, N1, r1, r1, lambda a, b: MF.Uniform(a, b), rng, fX)
        y1, z1 = Y[idx1], Z[idx1]
        F["first"].append([_wF(z1, w1, q) for q in qZ])
        for kind in ("unweighted", "weighted"):
            if kind == "unweighted":
                f2 = unweighted_kde(y1)
            else:
                h2 = PB.bandwidth(y1, w1)
                f2 = (lambda v, h2=h2: MF.kde_pdf(v, y1, w1, h2))
            rng2 = np.random.default_rng([SEED, STREAM, 0, k, 1])
            idx2, _, _, w2, _, _, _ = MF.algorithm1(y1, N2, r2, r2, lambda a, b: MF.Uniform(a, b), rng2, f2)
            F[kind].append([_wF(z1[idx2], w1[idx2] * w2, q) for q in qZ])
    out = {"what": "D202 (1): two importance samplings composed by the product of their weights, on a stand-in",
           "M": M, "N1": N1, "N2": N2, "r1": r1, "r2": r2, "n_reps": n_reps, "levels": [0.05, 0.5],
           "population_quantiles": qZ}
    for kind, v in F.items():
        v = np.array(v)
        out[kind] = {"mean_F": [float(a) for a in v.mean(0)],
                     "se_F": [float(a) for a in v.std(0, ddof=1) / math.sqrt(len(v))]}
    return out


# ------------------------------------------------------------------------------------------------ from the records
REL = os.path.join(RES, "stage17_partc_costs_relations.json")


def relations():
    """The fitted relations from the records (D200 (7), D202 (4)): m_X, the paper's piecewise linear fit of EX on E2
    over the pool of A and B in PT-Exp4, and m_3 of E3 on EX over Part C's random 150, each over the draws whose two
    thresholds are values, with the residual standard deviation (divisor n - 1); the others counted. The population
    (Part B item 2's) and the costs (Part A0's at the nominal draw of PT-Exp4) beside them."""
    import stage17_analysis as AN
    import stage17_run as RUN
    Pl = AN.pool(AN.load_part_a(RUN.PT))
    if not Pl["complete"]:
        raise RuntimeError("the pool of A and B in PT-Exp4 is not complete")
    C = AN.part_c_inputs(len(Pl["draws"]))
    rand = list(RUN.units("C150"))
    if any(C["E3_status"][j] is None for j in rand):
        raise RuntimeError("Part C's random 150 are not all recorded")
    out = {"what": "Part C item 3's fitted relations (D200 (7), D202 (4))"}
    for name, x, sx, y, sy, pos in (("m_X", Pl["E2"], Pl["E2_status"], Pl["EX"], Pl["EX_status"],
                                     range(len(Pl["E2"]))),
                                    ("m_3", Pl["EX"], Pl["EX_status"], C["E3"], C["E3_status"], rand)):
        use = [j for j in pos if sx[j] in AN.VALUE and sy[j] in AN.VALUE]
        xv = np.array([0.0 if sx[j] == "zero" else x[j] for j in use])
        yv = np.array([0.0 if sy[j] == "zero" else y[j] for j in use])
        f = MF.fit_plr(xv, yv)
        s = float(np.std(yv - MF.plr_eval(f, xv), ddof=1))
        out[name] = {"knots": [float(v) for v in f["knots"]], "values": [float(v) for v in f["values"]],
                     "k": f["k"], "monotone": f["monotone"], "draws": len(use), "left_out": len(list(pos)) - len(use)}
        out["s_X" if name == "m_X" else "s_3"] = s
    import stage17_partb as PBm
    X, J, cnt = PBm.alg2_population()
    out["population"] = {"draws": int(X.size), "counts": cnt}
    a0 = json.load(open(os.path.join(RES, "stage17_a0_costs.json")))["costs"]
    out["costs_s"] = {m: float(a0["%s_%s" % (m, RUN.PT)]["threshold_s_at_a_draw"]) for m in ("E2", "EX", "E3")}
    json.dump(out, open(REL, "w"), indent=1)
    return out


def _load_rel():
    d = json.load(open(REL))
    rel = {"m_X": {"knots": np.array(d["m_X"]["knots"]), "values": np.array(d["m_X"]["values"])}, "s_X": d["s_X"],
           "m_3": {"knots": np.array(d["m_3"]["knots"]), "values": np.array(d["m_3"]["values"])}, "s_3": d["s_3"]}
    return d, rel


def _units():
    return [(b, plan, k) for b in BUDGETS_H for plan in PLANS for k in range(N_REPS)]


RUN_AGAIN = "run_again_d208.jsonl"         # repetitions run again after D208's repair, beside the workers' records


def _recorded():
    """The recorded repetitions by (budget, plan, repetition): each worker's first record, replaced by its record in
    RUN_AGAIN where it was run again after a registered repair, the record replaced kept with it under "replaced"
    (D208). A repetition run again that was never recorded is an error."""
    done = {}
    for f in sorted(glob.glob(os.path.join(RUNS, "w*.jsonl"))):
        for line in open(f):
            line = line.strip()
            if line:
                r = json.loads(line)
                done.setdefault((int(r["budget_h"]), r["plan"], int(r["k"])), r)
    again = os.path.join(RUNS, RUN_AGAIN)
    if os.path.exists(again):
        for line in open(again):
            line = line.strip()
            if line:
                r = json.loads(line)
                key = (int(r["budget_h"]), r["plan"], int(r["k"]))
                if key not in done:
                    raise RuntimeError("repetition %s was run again but never recorded" % (key,))
                first = done[key]
                done[key] = dict(r, replaced=first.get("replaced", first))
    return done


def work(worker, of):
    """Worker `worker` of `of`: the repetitions whose position in (budget, plan, repetition) order is worker - 1
    modulo of, skipping the recorded ones and the plans not computable at their budget."""
    import stage17_partb as PBm
    import stage17_run as RUN
    d, rel = _load_rel()
    X, J, cnt = PBm.alg2_population()
    fX = tabulated_kde(X)
    os.makedirs(RUNS, exist_ok=True)
    path = os.path.join(RUNS, "w%d.jsonl" % worker)
    done = _recorded()
    for u, (b, plan, k) in enumerate(_units()):
        if u % of != worker - 1 or (b, plan, k) in done:
            continue
        c = counts(b, d["costs_s"], X.size, n_e2=RUN.N0)[plan]
        if not c["computable"]:
            continue
        if RUN.stopped():
            return
        t0 = time.time()
        rep = one(plan, X, fX, rel, c, b, k)
        rep.update(budget_h=b, plan=plan, k=k, wall_s=time.time() - t0, worker=worker,
                   finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        with open(path, "a") as fh:
            fh.write(json.dumps(rep) + "\n")
        print(rep["finished_utc"], "w%d" % worker, b, plan, k, "%.1f s" % rep["wall_s"], flush=True)


def run_again(units, X, rel, costs, n_e2=None, label="D208"):
    """The repetitions `units`, each (budget, plan, repetition), computed again from their own streams after a
    registered repair and appended to RUN_AGAIN with the decision that registered it, the machine and the time; the
    report then uses them in place of their first records (D208). A repetition never recorded is an error, raised
    before any is computed."""
    import stage17_models as MD
    done = _recorded()
    units = [(int(b), plan, int(k)) for b, plan, k in units]
    for u in units:
        if u not in done:
            raise RuntimeError("repetition %s was never recorded" % (u,))
    X = np.asarray(X, dtype=float)
    fX = tabulated_kde(X)
    path = os.path.join(RUNS, RUN_AGAIN)
    out = []
    for b, plan, k in units:
        c = counts(b, costs, X.size, n_e2=n_e2)[plan]
        t0 = time.time()
        rep = one(plan, X, fX, rel, c, b, k)
        rep.update(budget_h=b, plan=plan, k=k, wall_s=time.time() - t0, run_again=label, machine=MD.machine(),
                   finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        with open(path, "a") as fh:
            fh.write(json.dumps(rep) + "\n")
        out.append(rep)
        print(rep["finished_utc"], "run again", b, plan, k, rep["estimate_J"], "%.1f s" % rep["wall_s"], flush=True)
    return out


def report():
    import stage17_partb as PBm
    d, rel = _load_rel()
    X, J, cnt = PBm.alg2_population()
    done = _recorded()
    import stage17_run as RUN
    missing = [u for u in _units()
               if u not in done and counts(u[0], d["costs_s"], X.size, n_e2=RUN.N0)[u[1]]["computable"]]
    if missing:
        raise RuntimeError("%d repetitions are not recorded yet" % len(missing))
    out = run(X, rel, d["costs_s"], done=done, n_e2=RUN.N0)
    out["what"] = ("Part C item 3: the error of the 5 % quantile of E3 for a fixed budget, computed from fitted "
                   "relations, not measured; the chain applies the paper's estimator twice; this study's "
                   "construction, not the paper's (D200 (7), D202)")
    out["relations"] = d
    out["run_again"] = [{"budget_h": b, "plan": plan, "k": k, "decision": r.get("run_again"),
                         "estimate_J": r["estimate_J"], "target_J": r["target_J"],
                         "first_estimate_J": r["replaced"]["estimate_J"], "first_target_J": r["replaced"]["target_J"]}
                        for (b, plan, k), r in sorted(done.items()) if "replaced" in r]
    json.dump(out, open(os.path.join(RES, "stage17_partc_costs.json"), "w"), indent=1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("check-chain", "relations", "work", "run-again", "report"))
    ap.add_argument("--worker", type=int, default=1)
    ap.add_argument("--of", type=int, default=1)
    ap.add_argument("--units", nargs="*", default=[], help="run-again: budget:plan:repetition, e.g. 100:lumped:11")
    a = ap.parse_args()
    if a.what == "check-chain":
        out = {"N1_400": chain_composition_check(), "N1_1600": chain_composition_check(n_reps=150, N1=1600)}
        json.dump(out, open(os.path.join(RES, "stage17_partc_costs_chain_check.json"), "w"), indent=1)
        for case, o in out.items():
            for kind in ("first", "unweighted", "weighted"):
                print(case, kind, o[kind])
    elif a.what == "relations":
        relations()
    elif a.what == "work":
        work(a.worker, a.of)
    elif a.what == "run-again":
        import stage17_partb as PBm
        import stage17_run as RUN
        d, rel = _load_rel()
        X, J, cnt = PBm.alg2_population()
        units = [(int(u.split(":")[0]), u.split(":")[1], int(u.split(":")[2])) for u in a.units]
        run_again(units, X, rel, d["costs_s"], n_e2=RUN.N0)
    else:
        report()


if __name__ == "__main__":
    main()
