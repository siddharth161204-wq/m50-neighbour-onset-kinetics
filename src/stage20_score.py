"""Stage 20's scoring by the pass rules of predictions_stage20.md (written after its push, before any run was read). It
reads the parts' files (partB, partC, partD, histories) and the runs' records and writes results/stage20_scorecard.json:
for each prediction its mark, the numbers its rule asks for, and its verdict: held, failed, or not scored with the
reason. Usage: python3 src/stage20_score.py
"""
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_run as RUN                  # noqa: E402
import stage20_run3d as R3                 # noqa: E402

RES = os.path.join(HERE, "..", "results")
INF = math.inf
E_MED, E_AVAIL = 76741.25, 225837.78


def load(n):
    return json.load(open(os.path.join(RES, "stage20_%s.json" % n)))


def marks():
    out = {}
    for line in open(os.path.join(HERE, "..", "predictions_stage20.md"), encoding="utf-8"):
        m = re.match(r"\*\*(P\d+[a-z]?)\..*?\*\* Mark: (.*?)\. Central:", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def main():
    H, B, C, D = load("histories"), load("partB"), load("partC"), load("partD")
    card, M = {}, marks()
    conf = [k for k, v in B["clocks"].items() if v["peak_confirmed"]]
    limit = {k: v["t_peak_s"] for k, v in B["clocks"].items()}

    def put(p, held, **found):
        card[p] = {"mark": M[p], "verdict": "not scored" if held is None else "held" if held else "failed", "found": found}
    late = lambda x: INF if x is None else x
    num = lambda x: None if x is None or math.isinf(x) else float(x)
    # P1a, P1b: the earliest C8 over the neighbours, the draws and both ends
    n = B["draws"]
    for p, node, lo, hi in (("P1a", "facing", 9.0, 14.0), ("P1b", "right", 5.0, 9.0)):
        e = {}
        for k, v in B["clocks"].items():
            for end in ("late", "early"):
                c = v["node"][node][end]["draws"]["C8"]
                if c and c["min"] is not None:
                    e[(k, end)] = c["min"]
        if not e:
            put(p, None, reason="no joint draw was run")
            continue
        key = min(e, key=e.get)
        put(p, lo < e[key] < hi if p == "P1a" else lo <= e[key] <= hi, earliest_s=e[key], neighbour=key[0], end=key[1], draws=n)
    nom = lambda k, node, end, ck: late((B["clocks"][k]["node"][node][end]["nominal"][ck] or {}).get("median"))
    med18 = lambda node, end, ck, ks=None: float(np.median([nom(k, node, end, ck) for k in (ks or B["clocks"])]))
    x = med18("facing", "late", "C8")
    put("P1c", 22 <= x <= 42, median_s=num(x), range_s=[num(f(nom(k, "facing", "late", "C8") for k in B["clocks"])) for f in (min, max)])
    t = {k: nom(k, "right", "early", "C8") for k in conf}
    hit = [k for k in conf if t[k] <= limit[k] + 1]
    near = min(conf, key=lambda k: t[k] - limit[k])
    put("P1d", not hit, within_the_limit=hit, nearest=near, C8_s=num(t[near]), peak_s=limit[near])
    d = {k: nom(k, "facing", "late", "C4") - v["t_132_s"] for k, v in B["clocks"].items()}
    put("P2a", max(d.values()) <= 0.6 and all(nom(k, "facing", "late", "C4") <= limit[k] for k in conf), lag_s=[min(d.values()), max(d.values())],
        by_the_peak=sum(nom(k, "facing", "late", "C4") <= limit[k] for k in conf))
    ba = RUN.recorded("Ba")
    c1 = {s: float(np.median([late(ba["Ba|%d|nominal|facing|%d|False" % (T, s)]["out"]["clock_s"]["C1"]) for T in (4, 5, 6)])) for s in (2, 3)}
    cnt = {end: sum(nom(k, "facing", end, "C1") > limit[k] for k in conf) for end in ("late", "early")}
    put("P2b", 5.2 <= c1[2] <= 6.6 and 8.2 <= c1[3] <= 10.2 and cnt["early"] <= 3, C1_under_q2_s=num(c1[2]), C1_under_q3_s=num(c1[3]),
        later_than_the_peak={"q(t_m)": cnt["late"], "q(t_m - 1)": cnt["early"]}, of=len(conf),
        later_of_all_eighteen={e: sum(nom(k, "facing", e, "C1") > limit[k] for k in B["clocks"]) for e in ("late", "early")})
    x = med18("facing", "early_event", "C8")
    c = sum(nom(k, "facing", "early_event", "C8") <= limit[k] + 1 for k in conf)
    put("P2c", 7.0 <= x <= 8.6 and 4 <= c <= 6, median_s=num(x), within_a_second_of_the_peak=c, of=len(conf))
    nb = {k: h for k, h in H.items() if h["cell"] != 1}
    two = [k for k, h in nb.items() if h["peak"]["confirmed"] and h["verdict"] == "two events"]
    ts = [H[k]["second"]["t_s"] for k in two]
    v = [h["verdict"] for h in nb.values() if h["peak"]["confirmed"]]
    put("P3", 4 <= len(two) <= 10 and np.median(ts) > 12, two_events=two, at_s=ts, one_event=v.count("one event"),
        not_determinable_of_confirmed=v.count("not determinable"), unconfirmed_peaks=len(nb) - len(v),
        all_eighteen_by_the_curve={w: sum(h["verdict"] == w for h in nb.values()) for w in ("two events", "one event", "not determinable")})
    F = {k: B["followed"].get("%s|facing|half|nominal" % k) for k in B["clocks"]}
    E = {k: F[k]["E_least_J"] for k in conf if F[k] and F[k]["E_least_J"] is not None}
    det = [k for k in E if F[k]["determinable"]]
    if all(F[k] for k in conf):
        m = float(np.median(list(E.values()))) if E else None
        put("P4a", m is not None and 3000 <= m <= 7000, median_least_J=m, range_J=[min(E.values()), max(E.values())] if E else None,
            six_over_median_ejected=6 * m / E_MED if m else None, six_over_E_avail=6 * m / E_AVAIL if m else None)
        put("P4b", len(E) >= 9 and len(det) >= 7, follows=len(E), within_a_factor_of_two=len(det), of=len(conf),
            follows_of_eighteen=sum(bool(f and f["E_least_J"] is not None) for f in F.values()))
    else:
        put("P4a", None, reason="followed readings missing"); put("P4b", None, reason="followed readings missing")
    J, P, Q = {}, {}, {}
    for ck in ("C4", "C1", "C8"):
        a = {k: B["needs"][k]["clock"][ck]["nominal_at_peak"] for k in conf}
        js = [late(x["J"]["median"]) for x in a.values()]
        J[ck], Q[ck] = float(np.median(js)), float(np.median([late(x["q_kW_m2"]["median"]) for x in a.values()]))
        P[ck] = float(np.median([6 * j / limit[k] for k, j in zip(a, js)]))
        got = sum(B["needs"][k]["clock"][ck]["nominal_at_peak"]["J"]["median"] is not None for k in B["needs"])
        lo, hi = {"C4": (1150, 1320), "C1": (2000, 2600), "C8": (9000, 14000)}[ck]
        put({"C4": "P5a", "C1": "P5b", "C8": "P5c"}[ck], lo <= J[ck] <= hi, median_J=num(J[ck]), median_kW_m2=num(Q[ck]),
            below_the_ceiling_of_eighteen=got)
    put("P6", 9000 <= P["C8"] <= 14000 and 1900 <= P["C1"] <= 2700, power_W={k: num(v) for k, v in P.items()},
        ejected_median_W={"%g s" % s: E_MED / s for s in (1.131, 4.0, 21.3865, 110.0)})
    c = {s: C["central"]["%g|0.5" % s] for s in (1.131, 4.0, 6.0, 21.3865, 110.0)}
    r = C["fixed"]["tau_21.3865"]["share_six"]
    put("P7a", 0.20 <= c[21.3865]["share_six"] <= 0.42 and 0.05 <= c[1.131]["share_six"] <= 0.18 and 0.08 <= r["2.5"] <= 0.25 and
        0.45 <= r["97.5"] <= 0.75, central={"%g s" % s: v["share_six"] for s, v in c.items()}, middle_95_at_21_39_s=[r["2.5"], r["97.5"]])
    x = C["fixed"]["tau_110"]["E_six_J"]["97.5"]
    put("P7b", 17000 <= x <= 27000, six_97_5_J=x, six_thresholds_J=6 * 4986.111111111111)
    e6 = C["fixed"]["tau_6"]["E_six_J"]["95"]
    put("P7c", c[6.0]["E_six_J"] < 6 * J["C4"] < e6 < 6 * J["C1"], central_J=c[6.0]["E_six_J"], point_95_J=e6, six_C4_J=num(6 * J["C4"]),
        six_C1_J=num(6 * J["C1"]))
    q = {s: v["flux_mean_W_m2"] / 1e3 for s, v in c.items()}
    put("P8", 95.6 < q[1.131] < 200.7 and q[4.0] < 95.6, central_kW_m2={"%g s" % s: v for s, v in q.items()})
    for p, name, want in (("P9a", "all_twelve", "tau_s"), ("P9b", "beta_0.5_tau_4", "fluid")):
        s = C["variance"][name]
        o = sorted(zip(s["total"], s["first_order"], s["names"]), reverse=True)
        put(p, o[0][2] == want, largest=[{"input": a[2], "total": a[0], "first_order": a[1]} for a in o[:4]])
    R = D["ratios"]
    g = {p: R["sixth_over_half|%s|C8" % p]["median"] for p in RUN.PULSES}
    ok = None if any(v is None for v in g.values()) else all(0.90 <= v <= 1.10 for v in g.values())
    put("P10a", ok, median=g, nominal={p: R["sixth_over_half|%s|C8" % p]["nominal"] for p in RUN.PULSES}, draws=D["searches"]["draws"])
    g = {p: R["sixth_over_half|%s|C1" % p]["median"] for p in RUN.PULSES}
    ok = None if any(v is None for v in g.values()) else all(abs(g[p] - w) <= 0.07 for p, w in (("p1", 0.36), ("p5", 0.42), ("p21", 0.53)))
    put("P10c", ok, median=g, nominal={p: R["sixth_over_half|%s|C1" % p]["nominal"] for p in RUN.PULSES}, draws=D["searches"]["draws"])
    for p, ck, lo, hi in (("P10b", "C8", 0.87, 1.07), ("P10d", "C1", 0.45, 0.60)):
        g = {x: D["three_d"]["%s|%s" % (x, ck)]["over_half"]["half_low"] for x in RUN.PULSES}
        put(p, None if any(v is None for v in g.values()) else all(lo <= v <= hi for v in g.values()), ratio=g)
    a, b = (R["%s|half|C8" % x]["median"] for x in ("p1_over_p5", "p1_over_p21"))
    put("P11a", None if a is None or b is None else 0.93 <= a <= 1.03 and 0.86 <= b <= 0.98, over_5_s=a, over_21_39_s=b)
    cap = lambda T, p: D["nominal"]["%d|cap|half|%s|C1" % (T, p)]["E_J"]
    a, b = (float(np.median([cap(T, "p1") / cap(T, p) for T in (4, 5, 6)])) for p in ("p5", "p21"))
    put("P11b", abs(a / 0.577 - 1) <= 0.15 and abs(b / 0.304 - 1) <= 0.15, over_5_s=a, over_21_39_s=b)
    a, b = (R["%s|half|C1" % x]["median"] for x in ("p1_over_p5", "p1_over_p21"))
    put("P11c", None if b is None else b > 0.35, over_5_s=a, over_21_39_s=b)
    s = D["searches"]
    whole = s["section"] == 1726 and s["three_d"] == len(R3.jobs())
    put("P12a", (len(s["section_without_result"]) <= 10 and len(s["three_d_without_result"]) <= 2) if whole or s["draws"] >= 10 else None,
        section=len(s["section_without_result"]), of_section=s["section"], three_d=len(s["three_d_without_result"]), of_three_d=s["three_d"])
    f = [x for k, x in B["followed"].items() if x["draw"] == "nominal"]
    put("P12b", sum(x["E_least_J"] is None for x in f) <= 20 if len(f) == 72 else None, without=sum(x["E_least_J"] is None for x in f), of=len(f))
    tot = {}
    for v in card.values():
        m = v["mark"].split(" (")[0].split(" for ")[0].split(",")[0]
        tot.setdefault(m, {"held": 0, "failed": 0, "not scored": 0})[v["verdict"]] += 1
    out = {"predictions": card, "totals_by_mark": tot,
           "totals": {w: sum(v["verdict"] == w for v in card.values()) for w in ("held", "failed", "not scored")}}
    assert set(card) == set(M), set(M) ^ set(card)
    with open(os.path.join(RES, "stage20_scorecard.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
        fh.write("\n")
    print(out["totals"], tot)
    for k, v in card.items():
        print(k, v["verdict"], json.dumps(v["found"], default=float)[:230])


if __name__ == "__main__":
    main()
