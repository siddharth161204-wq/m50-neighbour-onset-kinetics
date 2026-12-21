"""Stage 19 (Brief 40), Part A0 item 11: a hand estimate, made before the predictions and before any run of the
model in the module, of how far the brackets of item 5 alone can move a neighbour's passive maximum (DECISIONS D239).

This is not the registered model. It is one lumped neighbour (the archive's heat capacity, 61.75 J/K) driven by the
trigger's history as Fig. 4 prints it (reading A of `inputs/read2024/fig4_histories.csv`, cell 1, gaps filled
linearly; after the plotted window, which ends at 176 s, an exponential decay towards the test's ambient fitted to
its last 60 s), with the paths of D235 in lumped form: the air of the gap (G_air, the section's own integral), the
radiation from the trigger at the pair's view factor, the FR4 case's conductance, and losses by room convection over
the ends and the lateral share beyond 105 degrees and room radiation over A_cell - eps 3 F A_lat (the trigger and two
ring neighbours at the neighbour's own temperature filling the rest). For each test it gives the maximum rise over
the bracket corners of D235 (ambient, convection, emissivity, FR4), and the angle's effect by the cos(theta) mode
of an anisotropic cylinder (amplitude q1 R / sqrt(k_r k_theta), q1 the first Fourier coefficient of the gain on the
facing half at the time of the maximum). Explicit Euler at 0.1 s to 1,800 s. Writes results/stage19_a0_estimate.json.
"""
import csv
import itertools
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)
import stage19_geometry as G               # noqa: E402
import stage19_inputs as IN                # noqa: E402

LP = V.LP
ROOT = os.path.dirname(HERE)
K0 = 273.15


def trigger_reading(test):
    d = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "inputs", "read2024", "fig4_histories.csv"))):
        if int(r["test"]) == test and int(r["cell"]) == 1 and r["reading_A_C"]:
            d[int(r["t_s"])] = float(r["reading_A_C"])
    t = np.array(sorted(k for k in d if k >= 0), float)
    T = np.array([d[int(k)] for k in t])
    return t, T


def driver(test, t_amb_C):
    t, T = trigger_reading(test)
    last = t >= t[-1] - 60.0
    y = np.log(np.maximum(T[last] - t_amb_C, 1e-6))
    b, a = np.polyfit(t[last], y, 1)                       # ln(T - Ta) = a + b t, b < 0

    def f(tt):
        if tt <= t[-1]:
            return float(np.interp(tt, t, T)) + K0
        return t_amb_C + math.exp(a + b * tt) + K0
    return f, {"t_end_reading_s": float(t[-1]), "T_end_reading_C": float(T[-1]), "decay_per_s": float(b)}


def neighbour(f1, t_amb_C, h, eps, g_fr4, t_end=1800.0, dt=0.1):
    Ta = t_amb_C + K0
    s = G.pitch()
    F = G.f_pair(s)
    g_air = G.LZ * 2.0 * G.air_integral(0.0, G.SECTOR, G.GAP_M)
    a_conv = (LP.A_CELL - LP.A_LAT) + (math.pi - math.radians(105.0)) / math.pi * LP.A_LAT
    a_rad = LP.A_CELL - eps * 3 * F * LP.A_LAT
    sig = LP.SIGMA
    T = Ta
    Tmax, tmax, n = T, 0.0, int(round(t_end / dt))
    gain_at = []
    for i in range(n):
        t = i * dt
        T1 = f1(t)
        g_lat = g_air * (T1 - T) + eps ** 2 * sig * F * LP.A_LAT * (T1 ** 4 - T ** 4)
        q = g_lat + g_fr4 * (T1 - T) - h * a_conv * (T - Ta) - eps * sig * a_rad * (T ** 4 - Ta ** 4)
        T += q / LP.C_CELL * dt
        gain_at.append(g_lat)
        if T > Tmax:
            Tmax, tmax = T, t + dt
    k = min(int(round(tmax / dt)), len(gain_at) - 1)
    return Tmax - K0, tmax, gain_at[k]


def angle_amplitude(gain_lat_W):
    """The cos(theta) mode's surface amplitude (K) of a gain spread over the facing half as the trigger's local view
    factor spreads it: q1 = (1/pi) int q(theta) cos(theta) dtheta over the circumference, amplitude q1 R / sqrt(k_r
    k_theta)."""
    s = G.pitch()
    th = np.linspace(-math.pi, math.pi, 4001)
    f = G.f_local(np.abs(th), s)
    q = gain_lat_W * f / (np.trapezoid(f, th) * R_ * G.LZ)           # W/m2, integrating to the gain
    q1 = np.trapezoid(q * np.cos(th), th) / math.pi
    return q1 * R_ / math.sqrt(LP.K_RADIAL * LP.K_AXIAL), q1


R_ = G.R


def main():
    out = {"note": "hand estimate (module docstring); not the registered model", "tests": {}}
    for test in (1, 2, 3):
        amb = IN.ambient(test)
        rows = []
        for a_C, h, eps, fr4 in itertools.product(amb["levels_C"], IN.H_CONV_BRACKET, IN.EPS_BRACKET,
                                                   (0.0, IN.G_FR4_W_PER_K)):
            f1, info = driver(test, a_C)
            Tm, tm, gain = neighbour(f1, a_C, h, eps, fr4)
            amp, q1 = angle_amplitude(gain)
            rows.append({"ambient_C": a_C, "h": h, "eps": eps, "g_fr4": fr4, "max_C": Tm, "t_max_s": tm,
                         "rise_K": Tm - a_C, "lateral_gain_W": gain, "q1_W_m2": q1, "angle_amplitude_K": amp})
        base = [r for r in rows if r["ambient_C"] == amb["central_C"] and r["h"] == IN.H_CONV_BRACKET[-1]
                and r["eps"] == IN.EPS_BRACKET[0] and r["g_fr4"] == 0.0][0]
        mx = [r["max_C"] for r in rows]
        amps = [r["angle_amplitude_K"] for r in rows]
        one = {}
        for name, key, vals in (("ambient", "ambient_C", amb["levels_C"]), ("convection", "h", IN.H_CONV_BRACKET),
                                ("emissivity", "eps", IN.EPS_BRACKET), ("fr4", "g_fr4", (0.0, IN.G_FR4_W_PER_K))):
            sel = [r for r in rows if all(r[k] == base[k] for k in ("ambient_C", "h", "eps", "g_fr4") if k != key)]
            one[name] = max(r["max_C"] for r in sel) - min(r["max_C"] for r in sel)
        one["angle"] = 2.0 * max(amps)
        out["tests"][test] = {"base": base, "range_over_corners_K": max(mx) - min(mx), "min_C": min(mx),
                              "max_C": max(mx), "one_at_a_time_K": one, "driver": info,
                              "largest_angle_amplitude_K": max(amps),
                              "span_with_angle_K": max(mx) - min(mx) + 2.0 * max(amps), "rows": rows}
    with open(os.path.join(ROOT, "results", "stage19_a0_estimate.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for t, d in out["tests"].items():
        print(t, round(d["base"]["max_C"], 2), round(d["base"]["t_max_s"]), "corners", round(d["min_C"], 2),
              round(d["max_C"], 2), {k: round(v, 2) for k, v in d["one_at_a_time_K"].items()},
              "span with angle", round(d["span_with_angle_K"], 2))


if __name__ == "__main__":
    main()
