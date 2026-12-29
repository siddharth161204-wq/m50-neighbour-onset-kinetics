"""Stage 20 (Brief 46), Part A0 item 11 (D256): one balance of mass and energy for what a breach sends through the
seven-cell ring, and the share of its heat that the six facing halves capture. An estimate with stated ranges: not a
bound, not a fit, and it says nothing of a jet that strikes one place.

The space. Seven cans of radius R = 10.55 mm and height L = 70.1 mm at a pitch s = 24.1 mm. The void inside the ring is
the hexagon through the six neighbours' centres less the trigger and six thirds of a can, A_void = (3 sqrt 3 / 2) s^2 -
3 pi R^2 = 460 mm2 in section. The gas leaves between adjacent neighbours, through six gaps 3 mm wide and L high, and
past the cells' ends: "closed" (the sheets close them) or "open" (both ends of the void, 2 A_void). A flow divides
between them by area.
The surfaces. Each neighbour turns 120 of the 180 degrees of its facing half to the void and 30 degrees to each of two
gaps, so the void wets 6 x 2/3 A_half and the gaps 6 x 1/3 A_half. The trigger neither gives nor takes heat: its own
surface read 1,051.5 to 1,248.1 C in the tests with a rupture, inside the gas's range.
The gas enters mixed at T_in at the rate beta m_gas / tau and is quasi-steady (its residence is milliseconds):
  void (mixed): m' cp (T_in - T1) + Q_burn / tau = A_1 [h_1 (T1 - T_s) + eps sigma (T1^4 - T_s^4)];
  gaps (plug, 60 cells in series): the same exchange on A_2 with the share of the flow that takes them.
h from two relations of the study's textbook (Lienhard and Lienhard, 6th ed.) as the ends of a bracket: low, a duct,
Nu_Dh = 7.541 laminar (eqn 7.63) or Gnielinski's (eqns 7.41, 7.42) where it is larger, on the hydraulic diameters 4 A /
P = 9.25 mm (void) and 6 mm (gaps); high, a cylinder in a staggered bundle's inner rows (eqns 7.72, 7.73) or alone
(Churchill and Bernstein, eqn 7.65), the larger, on 2R. Properties at 1,000 K (Table A.6), air and hydrogen the ends.
The solids carry beta (m_out - m_gas) c_roll at T_sol; either none of them lands on a facing half or all do and give up
their heat down to T_s within the release. Burning inside: none, or beta times the open-air heat (a bound).
The breach's heat is what gas and solids carry above the ambient, with the burning's heat where it is on.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SIGMA = 5.670374419e-8
K0 = 273.15
R, L, GAP = 0.01055, 0.0701, 0.003
S = 2 * R + GAP
A_HALF = math.pi * R * L
A_VOID = 1.5 * math.sqrt(3.0) * S ** 2 - 3.0 * math.pi * R ** 2
P_VOID = 2 * math.pi * R + 6 * (2.0 / 3.0) * math.pi * R
DH_VOID, DH_GAP = 4 * A_VOID / P_VOID, 2 * GAP
A_GAPS, A_ENDS = 6 * GAP * L, 2 * A_VOID
A1, A2 = 6 * (2.0 / 3.0) * A_HALF, 6 * (1.0 / 3.0) * A_HALF
T_AMB_C = 15.0                          # tests 4 to 6: 14.1 to 15.7 C (fig4_digest.json)
C_ROLL = (61.75 - 4.5) / (0.065 - 0.009)  # J/(kg K): the archive's roll (its heat capacity less the can's, over its mass)
AIR = {"k": 0.0677, "mu": 1.227e-4 * 101325 * 0.028965 / (8.314462618 * 1000.0), "Pr": 0.730}     # Table A.6, 1000 K
H2 = {"k": 0.460, "mu": 8.438e-4 * 101325 * 0.002016 / (8.314462618 * 1000.0), "Pr": 0.675}       # Table A.6, 1000 K

# name: (low, central, high, how it is sampled). Sources: inputs/stage20/inputs.csv
RANGES = {
    "beta": (0.05, 0.5, 1.0, "uniform"),          # no source gives it: the share of the ejected mass through the breach
    "tau_s": (1.131, 21.3865, 110.0, "log"),      # Gillich 2024; the archive's release; Chen 2023, a ruptured cell's jet
    "T_in_C": (1000.0, 1250.0, 1500.0, "uniform"),  # Gillich 2024 (above its logger's limit); Stage 14's largest flame
    "m_gas_g": (12.13, 17.47, 22.81, "uniform"),  # this cell, unrecovered mass
    "m_out_g": (33.51, 41.18, 48.85, "uniform"),  # this cell, mass that left the body
    "cp_gas": (1100.0, 1300.0, 1500.0, "uniform"),  # Cardegna 2026 (assumed there); Golubkov 2018, Table 3 (derived)
    "T_sol_C": (200.0, 650.0, 1100.0, "uniform"),  # Elsner 2025, another cell
    "relation": (0.0, 0.5, 1.0, "uniform"),       # duct to bundle, in ln h
    "fluid": (0.0, 0.0, 1.0, "uniform"),          # air to hydrogen, linear in k, mu and Pr
    "eps_gas": (0.0, 0.5, 1.0, "uniform"),        # transparent to black
    "T_s_C": (15.0, 135.0, 255.68, "uniform"),    # the facing surface: the ambient to C1's level
    "ends": (0.0, 1.0, 1.0, "two"),               # closed, open
}
NAMES = list(RANGES)
E_BURN_J = (96200.0, 136500.0)          # Vendra et al. 2022, open air, another cell


def central(**kw):
    d = {k: v[1] for k, v in RANGES.items()}
    d.update(kw)
    return d


def _nu_duct(Re, Pr):
    f = 1.0 / (1.82 * np.log10(np.maximum(Re, 2300.0)) - 1.64) ** 2
    g = (f / 8) * (np.maximum(Re, 2300.0) - 1000.0) * Pr / (1 + 12.7 * np.sqrt(f / 8) * (Pr ** (2 / 3) - 1))
    return np.where(Re < 2300.0, 7.541, np.maximum(g, 7.541))


def _nu_cylinder(Re, Pr):
    cb = 0.3 + 0.62 * Re ** 0.5 * Pr ** (1 / 3) / (1 + (0.4 / Pr) ** (2 / 3)) ** 0.25 * (1 + (Re / 282000.0) ** 0.625) ** 0.8
    st = 2.0 / math.sqrt(3.0)            # S_T / S_L of a hexagonal pitch
    fn = np.where(Re < 1000.0, 0.71 * Re ** 0.5, 0.35 * st ** 0.2 * Re ** 0.6)
    return np.maximum(cb, np.where(Re >= 100.0, Pr ** 0.36 * fn, 0.0))


def _h(mdot, area, dh, k, mu, Pr, w):
    G = mdot / area
    lo = _nu_duct(G * dh / mu, Pr) * k / dh
    hi = _nu_cylinder(G * 2 * R / mu, Pr) * k / (2 * R)
    return np.exp((1 - w) * np.log(lo) + w * np.log(np.maximum(hi, lo)))


def _mixed(T_up, mcp, A, h, eps, Ts, q=0.0):
    """T of a mixed cell: mcp (T_up - T) + q = A [h (T - Ts) + eps sigma (T^4 - Ts^4)], by bisection (K)."""
    lo, hi = np.minimum(Ts, T_up), T_up + q / mcp
    lo, hi = np.broadcast_arrays(lo, hi)
    lo, hi = lo.astype(float).copy(), hi.astype(float).copy()
    for _ in range(80):
        m = 0.5 * (lo + hi)
        g = mcp * (T_up - m) + q - A * (h * (m - Ts) + eps * SIGMA * (m ** 4 - Ts ** 4))
        lo, hi = np.where(g > 0, m, lo), np.where(g > 0, hi, m)
    return 0.5 * (lo + hi)


def balance(x, solids="none", burning="none", n_gap=60):
    """x: a dict of the inputs, scalars or arrays. Returns the outputs and both accounts."""
    x = {k: np.asarray(x[k], dtype=float) for k in NAMES}
    x = dict(zip(NAMES, np.broadcast_arrays(*[x[k] for k in NAMES])))
    beta, tau = x["beta"], x["tau_s"]
    Tin, Ts, T0 = x["T_in_C"] + K0, x["T_s_C"] + K0, T_AMB_C + K0
    mg = beta * x["m_gas_g"] * 1e-3
    ms = beta * np.maximum(x["m_out_g"] - x["m_gas_g"], 0.0) * 1e-3
    cp = x["cp_gas"]
    md = mg / tau
    f = x["fluid"]
    k, mu, Pr = ((1 - f) * AIR[n] + f * H2[n] for n in ("k", "mu", "Pr"))
    phi = np.where(x["ends"] >= 0.5, A_ENDS / (A_ENDS + A_GAPS), 0.0)
    q_b = {"none": 0.0, "low": E_BURN_J[0], "high": E_BURN_J[1]}[burning] * beta / tau
    w, eps = x["relation"], x["eps_gas"]
    h1 = _h(md, A_ENDS, DH_VOID, k, mu, Pr, w)
    T1 = _mixed(Tin, md * cp, A1, h1, eps, Ts, q_b)
    Q1 = A1 * (h1 * (T1 - Ts) + eps * SIGMA * (T1 ** 4 - Ts ** 4))
    md2 = md * (1 - phi)
    h2 = _h(md2, A_GAPS, DH_GAP, k, mu, Pr, w)
    T, Q2 = T1, 0.0
    for _ in range(n_gap):
        Tn = _mixed(T, md2 * cp, A2 / n_gap, h2, eps, Ts)
        Q2 = Q2 + (A2 / n_gap) * (h2 * (Tn - Ts) + eps * SIGMA * (Tn ** 4 - Ts ** 4))
        T = Tn
    out_gas = md * phi * cp * (T1 - T0) + md2 * cp * (T - T0)
    in_gas = md * cp * (Tin - T0) + q_b
    Tsol = np.minimum(x["T_sol_C"] + K0, Tin)
    H_s = ms * C_ROLL * (Tsol - T0)
    E_s = np.where(True, ms * C_ROLL * np.maximum(Tsol - Ts, 0.0), 0.0) if solids == "all" else np.zeros_like(md)
    E_six = (Q1 + Q2) * tau + E_s
    H = in_gas * tau + H_s
    return {"E_six_J": E_six, "E_one_J": E_six / 6, "H_breach_J": H, "share_six": E_six / H, "share_one": E_six / H / 6,
            "flux_mean_W_m2": E_six / (6 * A_HALF * tau), "T_void_C": T1 - K0, "T_out_C": T - K0, "h_void": h1, "h_gap": h2,
            "u_gap_m_s": md2 / A_GAPS * 8.314462618 * T1 / (101325 * 0.0247),
            "energy_residual": np.abs(in_gas - out_gas - (Q1 + Q2)) / in_gas,
            "mass_residual": np.abs(md - md * phi - md2) / md, "flux_conv_rad_W_m2": (Q1 + Q2) / (6 * A_HALF)}


def sample(U):
    """Rows of the unit cube to the inputs' ranges, in NAMES' order."""
    out = {}
    for j, n in enumerate(NAMES):
        lo, _, hi, how = RANGES[n]
        u = U[:, j]
        out[n] = (np.exp(np.log(lo) + u * np.log(hi / lo)) if how == "log" else np.where(u < 0.5, 0.0, 1.0)
                  if how == "two" else lo + u * (hi - lo))
    return out


def stage14_bound(T_C=1500.0, T0_C=25.0):
    """Stage 14's largest flux on a facing half from gas that passes it (path A2, as corrected): W/m2."""
    return 9140.53 / 2.3233805549255993e-3


def selftest():
    """The balance's checks (A0 item 11): both accounts close; the captured share falls to zero as the duration goes to
    zero and rises to its limit as it grows; every flux lies below Stage 14's bound for gas that passes the
    neighbour. Limits: with the release infinitely slow the gas gives up all it can, down to T_s."""
    rng = np.random.default_rng(20)
    X = sample(rng.random((20000, len(NAMES))))
    ok, rep = True, {}
    for sol in ("none", "all"):
        for burn in ("none", "low", "high"):
            y = balance(X, sol, burn)
            r = {"energy": float(y["energy_residual"].max()), "mass": float(y["mass_residual"].max())}
            ok &= r["energy"] < 1e-9 and r["mass"] < 1e-12
            rep["%s_%s" % (sol, burn)] = r
    y = balance(X)
    rep["largest_flux_over_stage14_bound"] = float(y["flux_conv_rad_W_m2"].max() / stage14_bound())
    ok &= rep["largest_flux_over_stage14_bound"] < 1.0
    ladder = np.logspace(-9, 7, 161)          # to 1e7 s: beyond it T - T_s is lost to round-off (D257, X5's first pass)
    for eps in (0.0, 1.0):
        for w in (0.0, 1.0):
            for ends in (0.0, 1.0):
                c = central(tau_s=ladder, eps_gas=eps, relation=w, ends=ends)
                c["m_out_g"] = c["m_gas_g"]                      # the gas alone, so that the limit is exact
                s = balance(c)["share_six"]
                lim = (c["T_in_C"] - c["T_s_C"]) / (c["T_in_C"] - T_AMB_C)
                mono = bool(np.all(np.diff(s) >= -1e-9))
                key = "limits_eps%g_rel%g_ends%g" % (eps, w, ends)
                rep[key] = {"share_at_1e-9_s": float(s[0]), "share_at_1e7_s": float(s[-1]), "limit": float(lim),
                            "monotone": mono}
                ok &= s[0] < 0.02 and abs(s[-1] - lim) < 1e-3 and mono
    rep["pass"] = bool(ok)
    return rep


if __name__ == "__main__":
    print(json.dumps(selftest(), indent=1))
