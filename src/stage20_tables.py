"""Stage 20's tables (Brief 46), gathered from the parts' files, for the README, the note and the state document: the
eighteen neighbours beside the model's clocks, what each criterion asks, the balance, the thresholds, and the counts of
the records. Writes results/stage20_tables.json and results/stage20_tables.md. Usage: python3 src/stage20_tables.py
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
load = lambda n: json.load(open(os.path.join(RES, "stage20_%s.json" % n)))
f1 = lambda x: "none" if x is None else "%.1f" % x


def main():
    H, B, C, D = load("histories"), load("partB"), load("partC"), load("partD")
    conf = [k for k, v in B["clocks"].items() if v["peak_confirmed"]]
    T, md = {}, []
    g = lambda k, node, end, s, ck, w: (B["clocks"][k]["node"][node][end][s].get(ck) or {}).get(w)
    md += ["| Test-cell | To 132 C (s) | Peak (s) | Events | C4 at q(t_m) | C1 at q(t_m) | C8 at q(t_m), q(t_m - 1) | C8 with the event | "
           "C8 at 90 degrees, q(t_m - 1) |", "|" + "---|" * 9]
    rows = {}
    for k, v in B["clocks"].items():
        r = {"t132": v["t_132_s"], "peak": v["t_peak_s"], "confirmed": v["peak_confirmed"],
             "events": H[k]["verdict"] if v["peak_confirmed"] else "not determinable"}
        for name, a in (("C4", ("facing", "late", "nominal", "C4")), ("C1", ("facing", "late", "nominal", "C1")),
                        ("C8_late", ("facing", "late", "nominal", "C8")), ("C8_early", ("facing", "early", "nominal", "C8")),
                        ("C8e", ("facing", "early_event", "nominal", "C8")), ("C8_90", ("right", "early", "nominal", "C8"))):
            r[name] = g(k, *a, "median")
        rows[k] = r
        md.append("| %s | %d | %d%s | %s | %s | %s | %s, %s | %s | %s |" % (
            k, r["t132"], r["peak"], "" if r["confirmed"] else " (not confirmed)", r["events"], f1(r["C4"]), f1(r["C1"]), f1(r["C8_late"]),
            f1(r["C8_early"]), f1(r["C8e"]), f1(r["C8_90"])))
    T["neighbours"] = rows
    x = lambda n, ks=rows: [rows[k][n] for k in ks]
    T["medians_nominal"] = {n: float(np.median([np.inf if a is None else a for a in x(n)])) for n in
                            ("C4", "C1", "C8_late", "C8_early", "C8e", "C8_90")}
    T["draws"] = {}
    for node in ("facing", "right"):
        for end in ("late", "early", "late_event", "early_event"):
            for ck in ("C4", "C1", "C8"):
                a = [B["clocks"][k]["node"][node][end]["draws"][ck] for k in rows]
                if all(a):
                    T["draws"]["%s|%s|%s" % (node, end, ck)] = {
                        "earliest_s": min(y["min"] for y in a if y["min"] is not None), "medians_s": [min(y["median_none_last"] for y in a),
                                                                                                     max(y["median_none_last"] for y in a)],
                        "by_the_peak_runs_confirmed": sum(B["clocks"][k]["node"][node][end]["draws"][ck]["by_peak"] for k in conf),
                        "runs_confirmed": sum(B["clocks"][k]["node"][node][end]["draws"][ck]["n"] for k in conf)}
    md += ["", "| Criterion | Need by the peak, one neighbour (kJ) | Six (kJ) | Over the median ejected | Power (kW) |", "|" + "---|" * 5]
    T["needs"] = {}
    for ck in ("C4", "C1", "C8"):
        for s in ("nominal", "draws"):
            r = B["ring"].get("%s_%s" % (ck, s))
            if r:
                T["needs"]["%s_%s" % (ck, s)] = {"one_kJ": r["six_J"] / 6e3, "six_kJ": r["six_J"] / 1e3, "share": r["over_ejected"]["median"],
                                                 "power_kW": r["power_median_W"] / 1e3, "power_range_kW": [p / 1e3 for p in r["power_range_W"]]}
                md.append("| %s, %s | %.2f | %.1f | %.2f | %.2f |" % (ck, s, r["six_J"] / 6e3, r["six_J"] / 1e3, r["over_ejected"]["median"],
                                                                     r["power_median_W"] / 1e3))
    r = B["ring"].get("followed_least_nominal")
    if r:
        T["followed"] = {"one_kJ": r["six_J"] / 6e3, "six_kJ": r["six_J"] / 1e3, "share": r["over_ejected"]["median"], "neighbours": r["neighbours"],
                         "range_kJ": [a / 1e3 for a in r["range_J"]]}
        md.append("| the least the readings imply, nominal (all eighteen) | %.2f | %.1f | %.2f | |" % (r["six_J"] / 6e3, r["six_J"] / 1e3,
                                                                                              r["over_ejected"]["median"]))
    md += ["", "| Release (s) | Share of the breach's heat on six facing halves, central (middle 95 %) | Mean flux, central (kW/m2) | "
           "Energy to six, central (95 % point) (kJ) |", "|" + "---|" * 4]
    T["balance"] = {}
    for t in ("1.131", "2", "4", "6", "9", "21.3865", "110"):
        c, f = C["central"][t + "|0.5"], C["fixed"]["tau_" + t]
        T["balance"][t] = {"share": c["share_six"], "middle_95": [f["share_six"]["2.5"], f["share_six"]["97.5"]],
                           "flux_kW_m2": c["flux_mean_W_m2"] / 1e3, "six_kJ": c["E_six_J"] / 1e3, "point_95_kJ": f["E_six_J"]["95"] / 1e3}
        r = T["balance"][t]
        md.append("| %s | %.2f (%.2f to %.2f) | %.0f | %.1f (%.1f) |" % (t, r["share"], *r["middle_95"], r["flux_kW_m2"], r["six_kJ"], r["point_95_kJ"]))
    md += ["", "| Threshold, test 4 (kJ) | 1.131 s | 5 s | 21.39 s |", "|" + "---|" * 4]
    for ck in ("C8", "C1", "C4"):
        for fp in ("half", "sixth"):
            a = [D["nominal"]["4|%s|%s|%s|%s" % ("cap" if ck == "C4" else "fit", fp, p, ck)]["E_J"] for p in ("p1", "p5", "p21")]
            md.append("| %s, %s, nominal | %s |" % (ck, {"half": "facing half", "sixth": "a sixth round"}[fp],
                                                  " | ".join("none" if y is None else "%.2f" % (y / 1e3) for y in a)))
        a = [D["three_d"]["%s|%s" % (p, ck)]["over_half"]["half_low"] for p in ("p1", "p5", "p21")]
        md.append("| %s, lower half of the height over the whole, three-dimensional cell | %s |" % (
            ck, " | ".join("none" if y is None else "%.2f" % y for y in a)))
    # Part F: the delivered heat by case, this stage's lines (Stage 19's own rows are in results/stage19_tables.md)
    ej = 76741.25
    at = lambda e: [B["clocks"][k]["node"]["facing"][e]["nominal"]["J_at_peak"]["median"] for k in rows]
    fol = [B["followed"]["%s|facing|half|nominal" % k]["E_least_J"] for k in rows]
    need = lambda ck: [B["needs"][k]["clock"][ck]["nominal_at_peak"]["J"]["median"] for k in conf]
    six = lambda p: D["nominal"]["4|fit|sixth|%s|C8" % p]["E_J"]
    cases = [
        ("Ruptured trigger, flux from the time at the facing node, held to the peak", at("late") + at("early"), "the can read, or an upper bound if the tip read the gas"),
        ("The same, the least of all fluxes that follow the reading to its peak", fol, "a lower bound if the can was read"),
        ("Needed by the measured peak for C4", need("C4"), "a need, not a delivery"),
        ("Needed by the measured peak for C1", need("C1"), "a need, not a delivery"),
        ("Needed by the measured peak for C8, no event", need("C8"), "a need, not a delivery"),
        ("Threshold of C8 in 900 s, a sixth of the circumference, test 4, 1.131 to 21.39 s pulses", [six(p) for p in ("p1", "p5", "p21")], "lower bounds"),
        ("One neighbour's even share from the balance, half the ejected mass through the breach, 4 to 110 s", [C["central"][t + "|0.5"]["E_one_J"] for t in ("4", "21.3865", "110")], "an estimate, central inputs"),
    ]
    T["cases"] = {n: {"least_J": min(a), "median_J": float(np.median(a)), "largest_J": max(a), "share": [min(a) / ej, max(a) / ej], "reads_as": r}
                  for n, a, r in cases}
    md += ["", "| Case (nominal draw; Stage 19's own rows are in stage19_tables.md) | Heat to one neighbour, least to largest (median) (J) | "
           "Share of the median ejected energy | Reads as |", "|" + "---|" * 4]
    for n, c in T["cases"].items():
        md.append("| %s | %s to %s (%s) | %.3f to %.3f | %s |" % (n, *["{:,.0f}".format(c[q]) for q in ("least_J", "largest_J", "median_J")],
                                                              *c["share"], c["reads_as"]))
    # Part C: what would narrow each input
    v = C["variance"]["all_twelve"]
    meas = {"beta": ("share of the ejected mass through the breach", "catch the ejecta of the breach and of the vent apart, or weigh the parts of the can and film the jets"),
            "tau_s": ("duration of the release (s)", "film the breach from its opening to its end, with the cell's mass recorded beside it"),
            "T_in_C": ("gas temperature at the breach (C)", "a two-colour or absorption reading at the breach, not a sheathed thermocouple"),
            "m_gas_g": ("gas mass (g)", "collect the gas of this cell in a closed vessel"),
            "m_out_g": ("ejected mass (g)", "weigh the cell before and after, in the module's geometry"),
            "cp_gas": ("specific heat of the gas (J/(kg K))", "the composition of this cell's gas"),
            "T_sol_C": ("temperature of the solids (C)", "a thermal camera on the ejected particles"),
            "relation": ("convection relation, duct to bundle", "a heated mock-up of the ring with a steady hot jet"),
            "fluid": ("transport properties, air to hydrogen", "the composition of this cell's gas"),
            "eps_gas": ("emissivity of the loaded gas", "a spectrometer across the ring"),
            "T_s_C": ("temperature of the facing surface (C)", "tips bonded to the can on the facing side"),
            "ends": ("ends of the ring, closed or open", "record where the sheets touch the cells")}
    import stage20_balance as BAL
    md += ["", "| Input of the balance | Range now | Total share of the variance | Measurement that would narrow it |", "|" + "---|" * 4]
    T["narrow"] = {}
    for i in sorted(range(len(v["names"])), key=lambda j: -v["total"][j]):
        n = v["names"][i]
        lo, _, hi, how = BAL.RANGES[n]
        T["narrow"][n] = {"low": lo, "high": hi, "total_share": v["total"][i], "first_order": v["first_order"][i], "measurement": meas[n][1]}
        md.append("| %s | %s | %.3f | %s |" % (meas[n][0], "either" if how == "two" else "%g to %g" % (lo, hi), v["total"][i], meas[n][1]))
    T["counts"] = B["counts"] | {"searches": {k: v if isinstance(v, int) else len(v) for k, v in D["searches"].items()}}
    v = [H[k]["verdict"] for k in conf]
    T["events"] = {"confirmed": len(conf), "two": v.count("two events"), "one": v.count("one event")}
    with open(os.path.join(RES, "stage20_tables.json"), "w") as fh:
        json.dump(T, fh, indent=1)
        fh.write("\n")
    with open(os.path.join(RES, "stage20_tables.md"), "w") as fh:
        fh.write("# Stage 20's tables, written by src/stage20_tables.py from the parts' files\n\n" + "\n".join(md) + "\n")


if __name__ == "__main__":
    main()
