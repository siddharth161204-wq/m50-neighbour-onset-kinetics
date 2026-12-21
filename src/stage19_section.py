"""Stage 19 (Brief 40), Part A0 items 4 to 9: the reactive cross-section of a neighbour in the seven-cell module of
Read, Jones and Marco (2024), at a gap from the trigger, and the trigger's lumped history in that module.

`GapSection` is the archive's reactive cross-section (`stage15_section.ReactiveSection`, D173: conduction in r and
theta at mid-height, the can as a surface layer, the kinetics in every roll cell, the delivery as a uniform flux over
the facing half) with its boundary terms at r = R set for a gap. Nothing in the roll, the can, the kinetics, the time
stepping or the event C8 changes. What changes, each a rule of DECISIONS D234 fixed before any run in the module:

  - the link to the trigger is the air of the gap (`stage19_geometry.air_integral`, the archive's wedge with the gap
    added, over the archive's sector theta < 45 degrees) and, in the FR4 case that conducts, the sheets at the cells'
    ends as a conductance G_FR4 to the trigger spread uniformly over the section's circumference (the section has no
    ends); with gap = 0 and r_c = k_air / h_c it is the archive's contact and wedge exactly;
  - the radiation received from the trigger is eps^2 sigma F (T1^4 - Ta^4) with F the two-cylinder view factor at
    the module's pitch, shared over theta by its local value (`stage19_geometry.f_local`), the archive's form;
  - the radiation received from the other six cells' cans (`ring=True`): eps^2 sigma sum_k W[j, k] (T_k^4 - Ta^4),
    the ring rule's kernel (`stage19_geometry.ring_kernel`), explicit like the archive's other radiation;
  - room convection h over the faces beyond conv_from (the archive's 45 degrees in the two-cell check; 105 degrees in
    the module, so that no face within 45 degrees of an adjacent cell, the trigger or a ring neighbour, convects to
    the room, D6's rule applied to every adjacent cell), and room radiation eps sigma (T^4 - Ta^4) over the whole
    circumference, as the archive has them;
  - the emissivity and the convection coefficient are arguments, for A0 item 5's brackets.

`run` is `ReactiveSection.run` with one term added, the ring's radiation; with ring=False it is that method operation
for operation (checked in test_stage19). The thermocouple's three nodes (A0 item 5): the can node next to the line of
centres on the trigger's side (theta = 0.08 degrees), the node nearest 90 degrees inside the facing half (88.93
degrees), and the node next to the line on the far side (176.75 degrees), Stage 10's three angles (D102 (4)).

`trigger_history` is the trigger's lumped history in the module: the archive's lumped pair (`v12_model.lumped_pair`,
explicit Euler at 0.01 s, the triangular release over tau) with the neighbour replaced by six identical lumped
neighbours, each linked to the trigger by the air path and the FR4 case's conductance and by radiation at the
pair's view factor, no tabs (the cells are not connected, Section 2.1), and the trigger's own losses by D5 and D6's
rules in the module: room convection over its ends only (every lateral face lies within 45 degrees of a neighbour)
and room radiation over A_cell - eps sum F A_lat.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)
import stage13_inputs as IN13              # noqa: E402  (unchanged)
import stage15_section as S15              # noqa: E402  (unchanged)
import stage15_model as M15                # noqa: E402  (unchanged)
import stage17_models as MD                # noqa: E402  (unchanged)
import stage19_geometry as G               # noqa: E402

LP, bcrnn, RX = V.LP, V.bcrnn, V.RX
K0 = 273.15
R = G.R
LZ = G.LZ
LENGTH_FACTOR = S15.LENGTH_FACTOR


class GapSection(S15.ReactiveSection):
    def __init__(self, gap=G.GAP_M, r_c=0.0, h_conv=None, eps=None, conv_from_deg=105.0, ring=True, g_fr4=0.0,
                 refine=1.0, region="half", ring_kernel=None):
        super().__init__(2000.0, refine, region)                # h_c here only builds the archive's arrays
        h_conv = IN13.H_CONV if h_conv is None else float(h_conv)
        eps = IN13.EPS if eps is None else float(eps)
        th, tc, dth = self.th, self.tc, self.dth
        nt = self.nt
        self.gap, self.r_c, self.h_conv_coef, self.eps = float(gap), float(r_c), h_conv, eps
        self.conv_from = math.radians(conv_from_deg)
        self.g_fr4_total = float(g_fr4)
        s = G.pitch(gap)
        self.s, self.F = s, G.f_pair(s)
        g_air = np.array([G.air_integral(th[j], th[j + 1], self.gap, self.r_c) for j in range(nt)])
        g_fr4_face = self.g_fr4_total / LENGTH_FACTOR * dth / math.pi
        self.g_air, self.g_fr4 = g_air, g_fr4_face
        self.g_contact = g_air + g_fr4_face                    # the links to the trigger, on the diagonal (implicit)
        self.h_conv = np.where(tc > self.conv_from, h_conv * R * dth, 0.0)
        self.w_rad = eps * IN13.SIGMA * R * dth
        x, w = np.polynomial.legendre.leggauss(64)
        vi = np.array([0.5 * (b - a) * float(np.sum(w * G.f_local(0.5 * (a + b) + 0.5 * (b - a) * x, s)))
                       for a, b in zip(th[:-1], th[1:])])
        self.view_face = vi
        self.g_rad = eps ** 2 * IN13.SIGMA * self.F * math.pi * R * vi / vi.sum()
        self.ring = bool(ring)
        if self.ring:
            W = G.ring_kernel(th, gap) if ring_kernel is None else np.asarray(ring_kernel)
            self.W_ring = W
            self.g_ring = eps ** 2 * IN13.SIGMA * W
        else:
            self.W_ring, self.g_ring = None, None
        self._facts = {}
        cj = np.nonzero(tc < math.pi / 2)[0]
        self.tc_nodes = {"facing": 0, "right": int(cj[-1]), "away": nt - 1}
        self.tc_deg = {k: math.degrees(tc[j]) for k, j in self.tc_nodes.items()}

    def boundary_record(self):
        """The whole cell's links and areas, for the records (W/K and m2)."""
        return {"gap_m": self.gap, "s_m": self.s, "F_pair": self.F, "eps": self.eps, "h_conv": self.h_conv_coef,
                "conv_from_deg": math.degrees(self.conv_from),
                "G_air_W_per_K": float(self.g_air.sum() * LENGTH_FACTOR),
                "G_fr4_W_per_K": float(self.g_fr4.sum() * LENGTH_FACTOR),
                "hA_conv_W_per_K": float(self.h_conv.sum() * LENGTH_FACTOR),
                "ring_eps2sigma_WA_W_per_K4": (float(self.g_ring.sum() * LENGTH_FACTOR) if self.ring else 0.0),
                "trigger_eps2sigmaFA_W_per_K4": float(self.g_rad.sum() * LENGTH_FACTOR),
                "tc_deg": dict(self.tc_deg)}

    def run(self, T1_of_t, sources, t_end, dt_early=0.01, dt_late=0.1, t_switch=60.0, reaction=True, kin=None,
            stop_mean=None, shift_K=0.0, sei0=None, max_sub=4096, Ta=None, record_dt=0.5):
        """`stage15_section.ReactiveSection.run`, operation for operation, with the ring's radiation added to the
        can nodes' explicit terms where ring is on. Returns what that method returns, and the surface history's
        times ("t_surface")."""
        Ta = IN13.T_AMB if Ta is None else Ta
        kin = bcrnn.Kinetics() if kin is None else kin
        import v12_kernel as KN
        import stage7_kernel as K7
        loc = KN.FastKinetics(kin, self.m_roll, self.C_roll)
        loc_src = K7.FastKineticsMax(kin, self.m_roll, self.C_roll, max_sub) if (sources and max_sub) else None
        if shift_K:
            loc = M15.Shifted(loc, shift_K)
            loc_src = M15.Shifted(loc_src, shift_K) if loc_src is not None else None
        t_src = min(s.t0 for s in sources) if sources else None
        nroll, ci = self.n_roll, self.ci
        C = self.C_all
        T = np.full(self.n, Ta)
        c = M15.initial_state(nroll, sei0)
        t = 0.0
        e_rxn = e_src = 0.0
        rec_t, rec_mean, rec_far, rec_max, rec_rxn = [0.0], [Ta], [Ta], [Ta], [0.0]
        surf_hist = [T[ci].copy()]
        surf_t = [0.0]
        next_rec = record_dt
        Tmean_prev = Tmax_prev = Ta
        t_c8 = t_c1 = None
        peak_mean, t_peak_mean = Ta, 0.0
        peak_max, t_peak_max = Ta, 0.0
        peak_far, t_peak_far = Ta, 0.0
        n_steps = n_sub = n_rej = max_imp = 0
        k_prev = 0
        UNIT = 2 ** RX.K_MAX
        ring = self.g_ring if self.ring else None
        Ta4 = Ta ** 4
        while t < t_end - 1e-9:
            dt_b = dt_early if t < t_switch - 1e-9 else dt_late
            dt_b = min(dt_b, t_end - t)
            t_base = t
            off = 0
            while off < UNIT:
                if reaction:
                    R0, H0 = loc.start(T[:nroll], c)
                    H_max = float(np.abs(H0).max())
                else:
                    H_max = 0.0
                k_need = 0 if H_max * dt_b <= RX.DT_TARGET else int(math.ceil(math.log2(H_max * dt_b / RX.DT_TARGET)))
                k = max(k_need, k_prev - 1, 0)
                while k < RX.K_MAX and off % (UNIT >> k) != 0:
                    k += 1
                k = min(k, RX.K_MAX)
                use = loc_src if (loc_src is not None and t >= t_src) else loc
                while True:
                    dt = dt_b / 2 ** k
                    if reaction:
                        Ts_r, cs, n_imp = use.step(T[:nroll], c, R0, H0, dt)
                        if np.abs(Ts_r - T[:nroll]).max() > RX.DT_ACCEPT and k < RX.K_MAX:
                            k += 1; n_rej += 1
                            continue
                    else:
                        Ts_r, cs, n_imp = T[:nroll], c, 0
                    break
                max_imp = max(max_imp, n_imp)
                off_new = off + (UNIT >> k)
                t_new = round(t + dt, 10) if (k == 0 and off == 0) else round(t_base + off_new * (dt_b / UNIT), 12)
                Cf, solve = self.factor(dt)
                Ts = T.copy() if reaction else T
                if reaction:
                    Ts[:nroll] = Ts_r
                rhs = Cf / dt * Ts
                Tsurf = T[ci]
                r = self.h_conv * Ta - self.w_rad * (Tsurf ** 4 - Ta ** 4)
                if ring is not None:
                    r = r + ring @ (Tsurf ** 4 - Ta4)
                if T1_of_t is not None:
                    T1 = T1_of_t(t_new)
                    r = r + self.g_contact * T1 + self.g_rad * (T1 ** 4 - Ta ** 4)
                else:
                    r = r + self.g_contact * Ta
                for s in sources:
                    dQ = s.cumulative(t_new) - s.cumulative(t)
                    if dQ != 0.0:
                        r = r + self.q_share * dQ / dt
                        e_src += dQ
                rhs[ci] += r
                if reaction:
                    e_rxn += float(self.C_roll @ (Ts_r - T[:nroll]))
                    c = cs
                T = solve(rhs)
                t = t_new
                off = off_new
                k_prev = k
                n_sub += 1
                Tmean = float(C @ T) / self.C_total
                imax = int(np.argmax(T))
                Tmax = float(T[imax])
                if t_c1 is None and Tmax >= IN13.T_LEVEL:
                    t_c1 = t - dt + dt * (IN13.T_LEVEL - Tmax_prev) / (Tmax - Tmax_prev) if Tmax > Tmax_prev else t
                if Tmean > peak_mean:
                    peak_mean, t_peak_mean = Tmean, t
                if Tmax > peak_max:
                    peak_max, t_peak_max = Tmax, t
                if T[self.far] > peak_far:
                    peak_far, t_peak_far = float(T[self.far]), t
                if stop_mean is not None and t_c8 is None and Tmean >= stop_mean:
                    t_c8 = t - dt + dt * (stop_mean - Tmean_prev) / (Tmean - Tmean_prev) if Tmean > Tmean_prev else t
                Tmean_prev, Tmax_prev = Tmean, Tmax
                if t >= next_rec - 1e-9 or t_c8 is not None:
                    next_rec = round(next_rec + record_dt, 10)
                    rec_t.append(t); rec_mean.append(Tmean); rec_far.append(float(T[self.far]))
                    rec_max.append(Tmax); rec_rxn.append(e_rxn * LENGTH_FACTOR)
                if t_c8 is not None:
                    break
            n_steps += 1
            surf_hist.append(T[ci].copy())
            surf_t.append(t)
            if t_c8 is not None:
                break
        return {"t_c8_s": t_c8, "t_c1_s": t_c1, "t_end_s": t, "peak_mean_C": peak_mean - K0,
                "t_peak_mean_s": t_peak_mean, "peak_max_C": peak_max - K0, "t_peak_max_s": t_peak_max,
                "peak_far_C": peak_far - K0, "t_peak_far_s": t_peak_far, "mean_end_C": Tmean_prev - K0,
                "rxn_J": e_rxn * LENGTH_FACTOR, "delivered_J": e_src, "base_steps": n_steps, "steps": n_sub,
                "rejected": n_rej, "max_implicit_nodes": max_imp,
                "t": np.array(rec_t), "mean_C": np.array(rec_mean) - K0, "far_C": np.array(rec_far) - K0,
                "max_C": np.array(rec_max) - K0, "rxn_cum_J": np.array(rec_rxn),
                "surface_history": np.array(surf_hist), "t_surface": np.array(surf_t), "T_final": T, "c_final": c}


def section_at(draw, **kw):
    """The gap section at a draw's roll (K, k_r, k_z, c_roll; the contact has no place at a gap and is not read),
    built under the draw's constants as `stage17_models.section` builds the archive's."""
    p = MD.properties(dict(draw, h_c=V.H_CONTACT["central"]))
    with MD._section_constants(p["k_r"], p["k_z"], p["rho_cp"]):
        return GapSection(**kw)


# ------------------------------------------------------------------------------------------------ the trigger
def trigger_history(e_body, tau, t_amb, gap=G.GAP_M, eps=None, h_conv=None, g_fr4=0.0, n_nb=6, t_end=None,
                    dt=None, dt_series=None):
    """The trigger's lumped history in the module (module docstring): (f(t) in K, rows (t, T1_C, T2_C), T1max_C,
    t_T1max_s). The lumped neighbours stand for the trigger's sink only; the neighbour's response is the section's."""
    eps = LP.EPS if eps is None else float(eps)
    h = LP.H_CONV if h_conv is None else float(h_conv)
    t_end = LP.T_END if t_end is None else t_end
    dt = LP.DT if dt is None else dt
    dt_series = LP.DT_SERIES if dt_series is None else dt_series
    s = G.pitch(gap)
    F = G.f_pair(s)
    g_air = LZ * 2.0 * G.air_integral(0.0, G.SECTOR, gap)        # both sides of the line of centres, whole length
    g_link = g_air + float(g_fr4)
    a_conv1 = LP.A_CELL - LP.A_LAT                                # the ends only
    a_rad1 = LP.A_CELL - eps * n_nb * F * LP.A_LAT
    # the lumped neighbour's own losses by the same rules: convection over its ends and the lateral share beyond
    # 105 degrees; room radiation over A_cell less what the trigger and its two ring neighbours fill
    share_conv2 = (math.pi - math.radians(105.0)) / math.pi
    a_conv2 = LP.A_CELL - LP.A_LAT + share_conv2 * LP.A_LAT
    a_rad2 = LP.A_CELL - eps * 3 * F * LP.A_LAT
    sig = LP.SIGMA

    def q_release(t):
        if t < 0 or t > tau:
            return 0.0
        peak = 2.0 * e_body / tau
        return peak * (t / (tau / 2)) if t <= tau / 2 else peak * ((tau - t) / (tau / 2))

    T1 = T2 = t_amb
    n_steps = int(round(t_end / dt))
    every = int(round(dt_series / dt))
    rows = [(0.0, T1 - K0, T2 - K0)]
    T1max, tmax = T1, 0.0
    for n in range(n_steps):
        t = n * dt
        q12 = g_link * (T1 - T2) + eps ** 2 * sig * F * LP.A_LAT * (T1 ** 4 - T2 ** 4)
        loss1 = h * a_conv1 * (T1 - t_amb) + eps * sig * a_rad1 * (T1 ** 4 - t_amb ** 4)
        loss2 = h * a_conv2 * (T2 - t_amb) + eps * sig * a_rad2 * (T2 ** 4 - t_amb ** 4)
        T1 += (q_release(t) - loss1 - n_nb * q12) / LP.C_CELL * dt
        T2 += (q12 - loss2) / LP.C_CELL * dt
        t_new = (n + 1) * dt
        if T1 > T1max:
            T1max, tmax = T1, t_new
        if (n + 1) % every == 0:
            rows.append((round(t_new, 3), T1 - K0, T2 - K0))
    f, data = V.t1_history(rows)
    return f, data, T1max - K0, tmax


def fit_body_energy(T_target_C, tau, t_amb, e_hi=110833.0, tol_K=0.01, max_iter=200, **kw):
    """Stage 7's fit (D54 (5), D64): the body energy whose trigger peak equals the measured maximum, by bisection on
    [0, e_hi] until the peak lies within tol_K of the target. Out of range is recorded, and the nearer end returned."""
    lo, hi = 0.0, float(e_hi)
    p_hi = trigger_history(hi, tau, t_amb, **kw)[2]
    if p_hi < T_target_C:
        return {"E_b_J": hi, "status": "above_range", "peak_C": p_hi, "n_iter": 0}
    p_lo = t_amb - K0
    if p_lo > T_target_C:
        return {"E_b_J": 0.0, "status": "below_range", "peak_C": p_lo, "n_iter": 0}
    for it in range(max_iter):
        mid = 0.5 * (lo + hi)
        p = trigger_history(mid, tau, t_amb, **kw)[2]
        if abs(p - T_target_C) <= tol_K:
            return {"E_b_J": mid, "status": "fitted", "peak_C": p, "n_iter": it + 1}
        if p < T_target_C:
            lo = mid
        else:
            hi = mid
    return {"E_b_J": 0.5 * (lo + hi), "status": "max_iter", "peak_C": p, "n_iter": max_iter}
