"""Stage 20 (Brief 46), Part A0 item 12 (D258): what can be told, by a hand estimate made before the predictions. It is
not the registered balance (stage20_balance): one mixed volume, all six facing halves on it, no gaps in series, no
ends, one value of h from either a laminar duct or a cylinder alone in the gap's flow, over the corners of the inputs.
It also gives the arithmetic of the clocks that needs no run. Writes results/stage20_a0_estimate.json."""
import itertools
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
A = 2.3233805549255993e-3
SIG = 5.670374419e-8


def one(beta, tau, Tin, m, cp, eps, high, Ts, ms):
    md = beta * m / tau
    k, mu, Pr = 0.0677, 4.32e-5, 0.73
    G = md / (6 * 0.003 * 0.0701)
    Re = G * 0.0211 / mu
    h = (0.3 + 0.62 * Re ** 0.5 * Pr ** (1 / 3) / (1 + (0.4 / Pr) ** (2 / 3)) ** 0.25 * (1 + (Re / 282000) ** 0.625) ** 0.8
         ) * k / 0.0211 if high else 7.541 * k / 0.006
    Ti, T_s = Tin + 273.15, Ts + 273.15
    lo, hi = T_s, Ti
    for _ in range(60):
        T = 0.5 * (lo + hi)
        if md * cp * (Ti - T) > 6 * A * (h * (T - T_s) + eps * SIG * (T ** 4 - T_s ** 4)):
            lo = T
        else:
            hi = T
    Q = md * cp * (Ti - T)
    H = md * cp * (Tin - 15) + beta * ms * 1022.3 * (650 - 15) / tau
    return Q / H, Q / (6 * A), Q * tau / 6


def main():
    out = {"note": "a hand estimate, not the registered model"}
    rows = {}
    for tau in (1.131, 4.0, 21.3865, 110.0):
        for beta in (0.25, 0.5, 1.0):
            v = [one(beta, tau, *c) for c in itertools.product((1000.0, 1500.0), (12.13e-3, 22.81e-3), (1100.0, 1500.0),
                                                               (0.0, 1.0), (False, True), (15.0, 255.68), (0.0107, 0.0367))]
            c = one(beta, tau, 1250.0, 17.47e-3, 1300.0, 0.5, True, 135.0, 0.0237)
            rows["tau %g s, beta %g" % (tau, beta)] = {
                "share_six": [min(x[0] for x in v), c[0], max(x[0] for x in v)],
                "flux_kW_m2": [min(x[1] for x in v) / 1e3, c[1] / 1e3, max(x[1] for x in v) / 1e3],
                "J_to_one_neighbour": [min(x[2] for x in v), c[2], max(x[2] for x in v)]}
    out["balance"] = rows
    C, dT = 61.75, 255.68 - 15.0
    out["inert_time_to_C8_s"] = {str(q): C * dT / (q * 1e3 * A) for q in (95.6, 200.7)}
    out["inert_energy_to_C8_J"] = C * dT
    out["inert_flux_to_C8_by_s_kW_m2"] = {str(t): C * dT / (t * A) / 1e3 for t in (3, 4, 6, 9)}
    e = math.sqrt(1.3 * 2.336e6)
    out["skin_time_to_level_s"] = {"%g kW/m2 to %g C" % (q, T): (math.pi / 4) * ((T - 15.0) * e / (q * 1e3)) ** 2
                                   for q in (95.6, 200.7) for T in (138.5, 255.68)}
    out["stored_energy_event_s_after_C4"] = {"to add the whole %.0f J" % (C * dT): 21.3865 * math.sqrt(C * dT / (2 * 65520.0))}
    d = json.load(open(os.path.join(RES, "stage20_brief_claims.json")))
    out["flux_from_time_range_kW_m2"] = d["flux_from_time_range_kW_m2"]
    with open(os.path.join(RES, "stage20_a0_estimate.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    return out


if __name__ == "__main__":
    o = main()
    for k, v in o["balance"].items():
        print(k, {a: [round(x, 3) for x in b] for a, b in v.items()})
    print({k: v for k, v in o.items() if k != "balance"})
