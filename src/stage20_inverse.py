"""Stage 20 (Brief 46), Part A0 item 6 (D255): the flux that follows a reading, read as the can.

Given a node's reading at whole seconds as a box in temperature (lower and upper, `boxes`), a non-negative flux on the
footprint, constant over steps of DT_Q = 0.5 s from the penetration to the peak, is sought with which the reactive
cross-section's node lies inside every box. Many histories can do so, so the result is the range of the energy: the
least and the largest sum of the flux over the steps. Each end is found by successive linear programs: the node's
response to each step's flux is taken from the inert, linear section (a constant kernel), the program moves the flux
from the last one so that the linearised history meets the boxes, the nonlinear run (kinetics, radiation, trigger)
is made again, and so on until the run itself lies in the boxes within TOL_K and the energy has settled. A slack in
every box, dear in the program, keeps it solvable; a slack left at the end above SLACK_K means that no non-negative
flux follows the reading, and that is the answer.

Constants fixed before any use: DT_Q 0.5 s; TOL_K 1 K; SLACK_K 2.66 K, the figure's pixel; at most 40 passes; the
energy is "not determinable" where the largest exceeds FACTOR = 2 times the least, and then only the least is used.
"""
import math
import os
import sys

import numpy as np
from scipy.optimize import linprog

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_section as S20              # noqa: E402

K0 = 273.15
DT_Q, TOL_K, SLACK_K, FACTOR, MAX_PASS, E_TOL = 0.5, 1.0, 2.66, 2.0, 40, 0.01
PIX_K, PIX_S = 2.66, 0.315


class Steps:
    """A flux (W/m2) constant over each step, on a footprint of area A, as the section takes a delivery."""

    def __init__(self, q, dt, area):
        self.q, self.dt, self.A, self.t0 = np.asarray(q, float), float(dt), float(area), 0.0
        self.edge = np.concatenate([[0.0], np.cumsum(self.q) * self.dt * self.A])

    def cumulative(self, t):
        n = len(self.q)
        x = min(max(t, 0.0), n * self.dt) / self.dt
        i = min(int(x), n - 1)
        return float(self.edge[i] + (x - i) * self.q[i] * self.dt * self.A)

    def max_power(self, a, b):
        return float(self.q.max() * self.A)


def boxes(t, reading, other=None):
    """The box of each whole second from a history (C): the lowest and highest of the line through the samples within
    a pixel in time (0.315 s) either side, widened by the larger of a pixel (2.66 K) and the readings' difference."""
    t, y = np.asarray(t, float), np.asarray(reading, float)
    lo, hi = [], []
    for i, tk in enumerate(t):
        g = np.concatenate([[tk - PIX_S, tk + PIX_S], t[(t > tk - PIX_S) & (t < tk + PIX_S)]])
        v = np.interp(g, t, y)
        u = max(PIX_K, abs(y[i] - other[i]) if other is not None and np.isfinite(other[i]) else 0.0)
        lo.append(v.min() - u); hi.append(v.max() + u)
    return np.array(lo), np.array(hi)


def kernel(sec, node, n_steps, dt_q, t_obs):
    """K[k, j]: the node's rise at t_obs[k] per W/m2 held over step j, from the inert section without its trigger; the
    radiation is linear at a flux this small."""
    q0 = 1.0
    r = sec.run_clock(None, [Steps(np.full(n_steps, q0), dt_q, sec.area)], n_steps * dt_q, reaction=False, Ta=288.15,
                      stop=())
    s = (r["surface"][:, node] - (288.15 - K0)) / q0
    f = lambda x: np.interp(x, r["t"], s, left=0.0)
    return np.array([[f(tk - j * dt_q) - f(tk - (j + 1) * dt_q) for j in range(n_steps)] for tk in t_obs])


def follow(sec, node, t_obs, lo, hi, run, K=None, dt_q=DT_Q, sense="min"):
    """One end of the energy's range. run(steps) -> the section's run to the last observation."""
    t_obs = np.asarray(t_obs, float)
    n = int(round(t_obs[-1] / dt_q))
    K = kernel(sec, node, n, dt_q, t_obs) if K is None else K
    q = np.zeros(n)
    trail, E_prev = [], None
    m = len(t_obs)
    c = np.concatenate([(1.0 if sense == "min" else -1.0) * np.ones(n), np.full(m, 1e4)])
    scale = 1e4                                                   # the program's unit of flux, W/m2
    for it in range(MAX_PASS):
        r = run(Steps(q, dt_q, sec.area))
        T = np.interp(t_obs, r["t"], r["surface"][:, node])
        miss = np.maximum(np.maximum(lo - T, T - hi), 0.0)
        E = float(q.sum() * dt_q * sec.area)
        trail.append((E, float(miss.max())))
        done = E_prev is not None and abs(E - E_prev) <= E_TOL * max(E, 1.0)
        if done and miss.max() <= TOL_K:
            return {"status": "follows", "E_J": E, "q_W_m2": q.tolist(), "miss_K": float(miss.max()), "passes": it + 1,
                    "trail": trail, "run": r}
        base = T - K @ q
        A = np.block([[K * scale, -np.eye(m)], [-K * scale, -np.eye(m)]])
        b = np.concatenate([hi - base, base - lo])
        s = linprog(c, A_ub=A, b_ub=b, bounds=[(0, 1e4)] * n + [(0, None)] * m, method="highs")
        if s.status != 0:
            return {"status": "program failed", "message": s.message, "trail": trail}
        slack = float(s.x[n:].max())
        q_new = s.x[:n] * scale
        if done and slack > SLACK_K:
            return {"status": "no flux follows", "slack_K": slack, "E_J": E, "miss_K": float(miss.max()),
                    "passes": it + 1, "trail": trail}
        q = q_new if it < 6 else 0.5 * (q + q_new)
        E_prev = E
    return {"status": "not settled", "E_J": E, "miss_K": float(miss.max()), "trail": trail, "passes": MAX_PASS,
            "slack_K": slack}


def energy_range(sec, node, t_obs, lo, hi, run, dt_q=DT_Q):
    n = int(round(float(t_obs[-1]) / dt_q))
    K = kernel(sec, node, n, dt_q, np.asarray(t_obs, float))
    a = follow(sec, node, t_obs, lo, hi, run, K, dt_q, "min")
    if a["status"] != "follows":
        return {"status": a["status"], "least": a, "most": None, "E_least_J": None, "E_most_J": None}
    b = follow(sec, node, t_obs, lo, hi, run, K, dt_q, "max")
    ok = b["status"] == "follows"
    out = {"status": "follows" if ok else "least only (%s)" % b["status"], "least": a, "most": b,
           "E_least_J": a["E_J"], "E_most_J": b["E_J"] if ok else None}
    out["determinable"] = bool(ok and b["E_J"] <= FACTOR * a["E_J"])
    return out


# ------------------------------------------------------------------------------------------------ made-up histories
def planted():
    """The made-up fluxes (kW/m2 over 0.5 s steps) and the faults, fixed here before the method was run on them."""
    step = lambda *p: np.concatenate([np.full(n, 1e3 * q) for q, n in p])
    return {
        "constant 150 to 6 s": step((150, 12)),
        "a triangle to 5 s, peak 800": 1e3 * np.array([80, 240, 400, 560, 720, 720, 560, 400, 240, 80.0]),
        "two bursts to 8 s": step((300, 3), (0, 5), (400, 4), (50, 4)),
        "late rise to 6 s": step((20, 6), (900, 4), (300, 2)),
    }


def selftest(which=None):
    """Item 6's proof. Each planted flux is run through the model (test 5's trigger and ambient, the central
    configuration, the nominal draw), read at whole seconds, rounded to the figure's pixel, and followed. Pass: the
    planted energy lies within the range found, widened by 5 %. Faults, each of which must be caught: a history cooled
    by a negative flux, and one whose samples from 3 s on are all put back to the starting temperature, must give "no
    flux follows"; a delivery computed with half the footprint's area must put the planted energy outside the range.

    The second fault was first a single sample raised by 250 K, and that check failed (results/stage20_checks/
    failed_x4_5.json, kept): a short burst follows such a sample, the run itself passing within TOL_K of every box, so
    it was no fault of the kind the check needs. The one that stands was chosen by argument before it was run: with no
    negative flux a layer heated to 2 s keeps at least (sqrt(2.5) - sqrt(2)) / sqrt(0.5) = 0.24 of its rise at 4 s, tens
    of kelvin here, and the box at 4 s allows 2.66 K. A single wrong sample is therefore not caught by this method."""
    import stage17_models as MD
    import stage19_inputs as IN
    import stage19_run as RUN
    sec = S20.section_at(IN.NOMINAL, "half", h_conv=IN.CENTRAL["h"], eps=IN.CENTRAL["eps"], g_fr4=0.0, ring=True,
                         ring_kernel=RUN.ring_W())
    f1 = RUN.history(5, IN.CENTRAL, "fit")[0]
    Ta, kin, node = RUN.t_amb(5, IN.CENTRAL), MD.kinetics("mean"), sec.tc_nodes["facing"]

    def made(q):
        t_end = len(q) * DT_Q
        r = sec.run_clock(f1, [Steps(q, DT_Q, sec.area)], t_end, kin=kin, Ta=Ta, stop=())
        t = np.arange(0.0, t_end + 0.5)
        return t, np.round(np.interp(t, r["t"], r["surface"][:, node]) / PIX_K) * PIX_K

    def go(t, y, area_fault=1.0):
        lo, hi = boxes(t, y)
        run = lambda s: sec.run_clock(f1, [s], float(t[-1]), kin=kin, Ta=Ta, stop=())
        out = energy_range(sec, node, t[1:], lo[1:], hi[1:], run)
        for k in ("E_least_J", "E_most_J"):
            if out[k] is not None:
                out[k] *= area_fault
        for e in ("least", "most"):
            if out[e]:
                out[e].pop("run", None)
        return out

    P, rows = planted(), {}
    names = list(P) + ["fault: negative flux", "fault: back to the start at once", "fault: half the area"]
    for name in names if which is None else [names[which]]:
        base = P["constant 150 to 6 s"]
        q = P.get(name, base).copy()
        if name == "fault: negative flux":
            q[6:10] = -200e3
        t, y = made(q)
        if name == "fault: back to the start at once":
            y[3:] = y[0]
        E = float(np.sum(q) * DT_Q * sec.area)
        o = go(t, y, 0.5 if name == "fault: half the area" else 1.0)
        inside = (o["E_least_J"] is not None and o["E_most_J"] is not None and
                  0.95 * o["E_least_J"] <= E <= 1.05 * o["E_most_J"])
        if name in P:
            ok = inside
        elif name == "fault: half the area":
            ok = o["E_least_J"] is not None and not inside
        else:
            ok = o["status"] in ("no flux follows",)
        rows[name] = {"planted_J": E, "status": o["status"], "E_least_J": o["E_least_J"], "E_most_J": o["E_most_J"],
                      "passes": [o[e]["passes"] if o[e] and "passes" in o[e] else None for e in ("least", "most")],
                      "ratio": (o["E_most_J"] / o["E_least_J"] if o["E_most_J"] else None), "ok": bool(ok),
                      "slack_K": (o["least"] or {}).get("slack_K")}
    return {"pass": all(r["ok"] for r in rows.values()), "rows": rows}


if __name__ == "__main__":
    import json
    print(json.dumps(selftest(int(sys.argv[1]) if len(sys.argv) > 1 else None), indent=1))
