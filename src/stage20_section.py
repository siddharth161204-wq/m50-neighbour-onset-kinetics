"""Stage 20 (Brief 46), Part A0 items 4, 7, 8 and 9: the neighbour's cross-section with the stage's clocks, footprints
and stored-energy event.

`ClockSection` is Stage 19's `GapSection` with nothing in its physics changed. Added:
  - the footprint ("half": theta <= 90 degrees, the archive's region, its own array; "sixth": theta <= 30 degrees, a
    sixth of the circumference, a face cut by the region's edge taking its overlap; "whole": every theta), each a
    uniform flux over the region with the region's own area;
  - the clocks of D253: C4, the hottest node at 138.5 C; C4r, the hottest node of the roll at 138.5 C; C1, the hottest
    node at 255.68 C; C1r, the same in the roll; C8, the heat-capacity-weighted mean at 255.68 C; each interpolated
    within its step as the archive interpolates C1 and C8, with where the hottest node lay;
  - the event of D253 (4): the cell's stored electrical energy released in the roll by volume as Stage 7 released it
    (a triangular pulse, `stage7_model.Event`), from C4's crossing in the same run; its heating enters the choice of
    the step as Stage 7's does.
`run_clock` is `GapSection.run` operation for operation where no event is given and the footprint is "half"
(test_stage20 and stage20_checks X1 hold it to the archived records).
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage13_inputs as IN13              # noqa: E402  (unchanged)
import stage7_model as M7                  # noqa: E402  (unchanged)
import stage15_model as M15                # noqa: E402  (unchanged)
import stage17_models as MD                # noqa: E402  (unchanged)
import stage19_section as S19              # noqa: E402  (unchanged)
import v12_model as V                      # noqa: E402  (unchanged)

bcrnn, RX = V.bcrnn, V.RX
K0 = 273.15
R, LZ = S19.R, S19.LZ
LENGTH_FACTOR = S19.LENGTH_FACTOR
T_C4 = 138.5 + K0                          # D5, D67 (2)
T_LEVEL = IN13.T_LEVEL                     # 528.83 K: C1 and C8
THETA = {"half": math.pi / 2, "sixth": math.pi / 6, "whole": math.pi}


def footprint_area(theta_max, z_share=1.0):
    """The area (m2) of the footprint |theta| <= theta_max over a share of the height."""
    return 2.0 * theta_max * R * LZ * z_share


class ClockSection(S19.GapSection):
    def __init__(self, footprint="half", **kw):
        super().__init__(**kw)
        self._exact = {}
        self.set_footprint(footprint)

    def factor(self, dt):
        """The factorised step, kept under its exact length. The archive keeps it under the length rounded to 1e-12 s,
        so that a run's last step, whose length differs in the last bit, leaves its factors to the next run made on
        the same section, and a fast run then differs from the same run made alone (up to 1.6e-7 s; D257, X1). Kept
        exactly, a run is the same whatever was run before it, paused or not."""
        if dt not in self._exact:
            if len(self._exact) > 64:
                self._exact.clear()
            self._facts.clear()
            self._exact[dt] = super().factor(dt)
        return self._exact[dt]

    def set_footprint(self, name):
        """The delivery's share of each can node: W per unit length of the half section per W of the whole cell."""
        th = self.th
        if name != "half":                               # "half" keeps the archive's array
            top = THETA[name]
            over = np.clip(np.minimum(th[1:], top) - th[:-1], 0.0, None)
            self.q_share = over * R / footprint_area(top)
        self.footprint = name
        self.area = footprint_area(THETA[name])

    def run_clock(self, T1_of_t, sources, t_end, dt_early=0.01, dt_late=0.1, t_switch=30.0, reaction=True, kin=None,
                  Ta=None, max_sub=4096, event=None, stop=("C8",), surface_every=1, keeper=None):
        """event: None, or (E_J, tau_s), released in the roll from C4's crossing. stop: the clocks after which the
        run may end (it ends when every one of them has been read). keeper: None, or an object that keeps the run's
        state (`stage20_run.Keeper`): asked after every sub-step, it may save the whole state and end the run with
        `Paused`; a run given a kept state goes on from that sub-step. The state is every variable the loop carries,
        so a run in pieces is the unbroken run, number for number (test_stage20). Returns the clocks, the peaks, the
        accounts and the can's history."""
        Ta = IN13.T_AMB if Ta is None else Ta
        kin = bcrnn.Kinetics() if kin is None else kin
        import v12_kernel as KN
        import stage7_kernel as K7
        loc = KN.FastKinetics(kin, self.m_roll, self.C_roll)
        loc_src = K7.FastKineticsMax(kin, self.m_roll, self.C_roll, max_sub) if (sources and max_sub) else None
        t_src = min(s.t0 for s in sources) if sources else None
        nroll, ci, C = self.n_roll, self.ci, self.C_all
        T = np.full(self.n, Ta)
        c = M15.initial_state(nroll, None)
        t, e_rxn, e_src, e_ev = 0.0, 0.0, 0.0, 0.0
        surf, surf_t = [T[ci].copy()], [0.0]
        mean_h = [Ta]
        lv = {"C4": T_C4, "C4r": T_C4, "C1": T_LEVEL, "C1r": T_LEVEL, "C8": T_LEVEL}
        prev = {k: Ta for k in lv}
        clock = {k: None for k in lv}
        where = {}
        peak_mean, t_peak_mean, peak_max, t_peak_max = Ta, 0.0, Ta, 0.0
        n_base = n_sub = n_rej = max_imp = 0
        k_prev = 0
        UNIT = 2 ** RX.K_MAX
        ring = self.g_ring if self.ring else None
        Ta4 = Ta ** 4
        ev = None
        if event is not None:
            ev_share = self.C_roll / self.C_roll.sum()              # by volume: the roll's capacity is uniform
            ev_rate = 1.0 / (self.C_roll.sum() * LENGTH_FACTOR)     # K/s per W of the whole cell
        t_base, off, dt_b, inside = 0.0, 0, 0.0, False
        kept = keeper.load() if keeper is not None else None
        if kept is not None:
            (t, off, t_base, dt_b, k_prev, T, c, clock, where, prev, e_rxn, e_src, e_ev, surf, surf_t, mean_h, peak_mean,
             t_peak_mean, peak_max, t_peak_max, n_base, n_sub, n_rej, max_imp) = kept
            inside = True
            if event is not None and clock["C4"] is not None:
                ev = M7.Event(event[0], event[1], clock["C4"])
        while inside or t < t_end - 1e-9:
            if not inside:
                dt_b = dt_early if t < t_switch - 1e-9 else dt_late
                dt_b = min(dt_b, t_end - t)
                t_base, off = t, 0
            inside = False
            while off < UNIT:
                if reaction:
                    R0, H0 = loc.start(T[:nroll], c)
                    H_max = float(np.abs(H0).max())
                else:
                    H_max = 0.0
                if ev is not None:
                    H_max = H_max + ev_rate * ev.max_power(t, t + dt_b)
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
                if ev is not None:
                    dQ = ev.cumulative(t_new) - ev.cumulative(t)
                    if dQ != 0.0:
                        rhs[:nroll] += ev_share * (dQ / LENGTH_FACTOR) / dt
                        e_ev += dQ
                if reaction:
                    e_rxn += float(self.C_roll @ (Ts_r - T[:nroll]))
                    c = cs
                T = solve(rhs)
                t, off, k_prev = t_new, off_new, k
                n_sub += 1
                Tmean = float(C @ T) / self.C_total
                imax, iroll = int(np.argmax(T)), int(np.argmax(T[:nroll]))
                now = {"C4": float(T[imax]), "C4r": float(T[iroll]), "C1": float(T[imax]), "C1r": float(T[iroll]),
                       "C8": Tmean}
                for name in lv:
                    if clock[name] is None and now[name] >= lv[name]:
                        a, b = prev[name], now[name]
                        clock[name] = t - dt + dt * (lv[name] - a) / (b - a) if b > a else t
                        if name != "C8":
                            i = imax if name in ("C4", "C1") else iroll
                            can = i >= nroll
                            j = (i - nroll) if can else i % self.nt
                            where[name] = {"in": "can" if can else "roll", "theta_deg": math.degrees(self.tc[j]),
                                           "depth_mm": 0.0 if can else 1e3 * (R - 0.5 * (self.rho[i // self.nt]
                                                                                  + self.rho[i // self.nt + 1]))}
                        if name == "C4" and event is not None:
                            ev = M7.Event(event[0], event[1], clock[name])
                if now["C8"] > peak_mean:
                    peak_mean, t_peak_mean = now["C8"], t
                if now["C1"] > peak_max:
                    peak_max, t_peak_max = now["C1"], t
                prev = now
                if all(clock[s] is not None for s in stop) and stop:
                    break
                if keeper is not None and keeper.due():
                    keeper.save((t, off, t_base, dt_b, k_prev, T, c, clock, where, prev, e_rxn, e_src, e_ev, surf, surf_t,
                                 mean_h, peak_mean, t_peak_mean, peak_max, t_peak_max, n_base, n_sub, n_rej, max_imp))
            n_base += 1
            if n_base % surface_every == 0:
                surf.append(T[ci].copy()); surf_t.append(t); mean_h.append(prev["C8"])
            if stop and all(clock[s] is not None for s in stop):
                break
        if surf_t[-1] != t:
            surf.append(T[ci].copy()); surf_t.append(t); mean_h.append(prev["C8"])
        return {"clock_s": clock, "where": where, "t_end_s": t, "peak_mean_C": peak_mean - K0,
                "t_peak_mean_s": t_peak_mean, "peak_max_C": peak_max - K0, "t_peak_max_s": t_peak_max,
                "delivered_J": e_src, "event_J": e_ev, "rxn_J": e_rxn * LENGTH_FACTOR, "steps": n_sub,
                "rejected": n_rej, "max_implicit_nodes": max_imp, "t": np.array(surf_t),
                "surface": np.array(surf) - K0, "mean_C": np.array(mean_h) - K0}


def section_at(draw, footprint="half", **kw):
    """The clock section at a draw's roll, built under the draw's constants as `stage19_section.section_at`."""
    p = MD.properties(dict(draw, h_c=V.H_CONTACT["central"]))
    with MD._section_constants(p["k_r"], p["k_z"], p["rho_cp"]):
        return ClockSection(footprint=footprint, **kw)
