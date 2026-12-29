"""Stage 20 (Brief 46), Part A0 item 1: the numbers of the brief's statements, read again from the committed records.
Writes results/stage20_brief_claims.json. It reads no history: the peaks' times are the digest's own."""
import csv
import glob
import json
import os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
J = lambda *p: json.load(open(os.path.join(*p)))


def recs(part):
    out = {}
    for p in glob.glob(os.path.join(RES, "stage19_runs", part, "w*.jsonl")):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                out[r["id"]] = r
    return list(out.values())


def main():
    out = {}
    out["passive_first_132_s"] = min(r["out"]["nodes"]["facing"]["t_132_s"] for r in recs("B1")
                                     if r["out"]["nodes"]["facing"]["t_132_s"] is not None)
    med = lambda v: st.median(v)
    th = {}
    for part in ("Tfit", "Tcap"):
        for pulse in ("tri21", "tri5"):
            for test in (4, 5, 6):
                th["%s_%s_%d" % (part, pulse, test)] = med([0.5 * (r["out"]["lo_J"] + r["out"]["hi_J"]) for r in recs(part)
                                                            if r["pulse"] == pulse and r["test"] == test
                                                            and r["draw"]["i"] != "nominal"])
    out["threshold_medians_J"] = th
    out["ring_share_of_median_ejected"] = [6 * min(v for k, v in th.items() if "tri21" in k) / 76741.25,
                                           6 * max(v for k, v in th.items() if "tri21" in k) / 76741.25]
    tab = {(int(r["test"]), int(r["cell"])): r for r in csv.DictReader(open(os.path.join(ROOT, "inputs", "read2024",
                                                                                        "read2024_tests.csv")))}
    F = [r for r in recs("F") if r["draw"]["i"] != "nominal"]
    q, heat, away2, awaynever = {}, {}, {}, 0
    for (test, cell), r in tab.items():
        if test < 4 or cell == 1:
            continue
        tm = int(r["time_s"])
        mids, aw = [], 0
        for f in F:
            if f["test"] != test:
                continue
            a = f["out"]["flux"]["facing"]
            mids.append((a[str(tm)]["q_W_m2"] * a[str(tm - 1)]["q_W_m2"]) ** 0.5)      # Stage 19's midpoint
            b = f["out"]["flux"]["away"]
            aw += b[str(tm)]["status"] == "above"
        q["%d-%d" % (test, cell)] = {"t_s": tm, "median_mid_kW_m2": med(mids) / 1e3, "away_above_at_t_m_draws": aw,
                                     "draws": len(mids), "heat_by_t_J": med(mids) * 2.3233805549255993e-3 * tm}
    out["flux_from_time"] = q
    out["flux_from_time_range_kW_m2"] = [min(v["median_mid_kW_m2"] for v in q.values()),
                                         max(v["median_mid_kW_m2"] for v in q.values())]
    out["heat_by_t_range_J"] = [min(v["heat_by_t_J"] for v in q.values()), max(v["heat_by_t_J"] for v in q.values())]
    out["neighbours_whose_away_node_no_flux_brings_to_132_by_t_m"] = {
        "in_every_draw": sum(v["away_above_at_t_m_draws"] == v["draws"] for v in q.values()),
        "in_most_draws": sum(v["away_above_at_t_m_draws"] > v["draws"] / 2 for v in q.values())}
    d = J(ROOT, "inputs", "read2024", "fig4_digest.json")
    pk = []
    for t in "456":
        for c, v in d["neighbours_4_6"][t].items():
            pk.append({"cell": "%s-%s" % (t, c), "t_A": v["A"]["peak_t_s"], "t_B": v["B"]["peak_t_s"],
                       "T_A": v["A"]["peak_C"], "T_B": v["B"]["peak_C"], "table3_C": v["table3_C"],
                       "confirmed": all(abs(v[k]["peak_C"] / v["table3_C"] - 1) <= 0.05 for k in "AB"),
                       "first132_A": v["A"]["first_at_or_above_132_s"], "table4_s": v["table4_s"]})
    out["digest_peaks"] = pk
    out["peaks_unconfirmed"] = [p["cell"] for p in pk if not p["confirmed"]]
    ok = [p["t_A"] for p in pk if p["confirmed"]]
    out["peak_time_all_18"] = [min(p["t_A"] for p in pk), med([p["t_A"] for p in pk]), max(p["t_A"] for p in pk)]
    out["peak_time_confirmed"] = [min(ok), med(ok), max(ok), len(ok)]
    out["trigger_peak_s"] = [d["trigger"][t]["A"]["t_s"] for t in "456"]
    side = {}
    for t in (4, 5, 6):
        ts = {c: int(tab[(t, c)]["time_s"]) for c in range(2, 8)}
        first = sorted(c for c in ts if ts[c] == min(ts.values()))
        ring = [2, 3, 4, 5, 6, 7]
        runs = any([ring[(i + k) % 6] for k in range(len(first))] and
                   sorted(ring[(i + k) % 6] for k in range(len(first))) == first for i in range(6))
        side[t] = {"first": first, "side_by_side": bool(runs)}
    out["first_neighbours"] = side
    near = {}
    for name in ("s15_B1_PT_Exp4_s+1", "s15_B1_ST_Exp3_s+1"):
        p = os.path.join(RES, "stage15_runs", name + ".json")
        if os.path.exists(p):
            r = json.load(open(p))
            near[name] = [r["E_delivered_J"], r["resolved"]["t_C8_s"]]
    for r in csv.DictReader(open(os.path.join(RES, "stage16_runs.csv"))):
        if r["test"] == "M50_PT_Exp4" and r["shape"] == "tri" and r["C8"] == "True":
            near[r["id"]] = [float(r["E_J"]), float(r["t_C8_s"])]
    out["C8_time_near_threshold"] = near
    c8 = {}
    for part in ("Tfit", "Tcap"):
        for pulse in ("tri21", "tri5"):
            v = [x[2] for r in recs(part) if r["pulse"] == pulse and r["draw"]["i"] != "nominal"
                 for x in r["out"]["runs"] if x[1] and abs(x[0] - r["out"]["hi_J"]) < 1e-3]
            c8["%s_%s" % (part, pulse)] = [min(v), med(v), max(v)]
    out["stage19_C8_time_at_bracket_top_s"] = c8
    with open(os.path.join(RES, "stage20_brief_claims.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    return out


if __name__ == "__main__":
    o = main()
    print(json.dumps({k: v for k, v in o.items() if k not in ("flux_from_time", "digest_peaks")}, indent=0))
