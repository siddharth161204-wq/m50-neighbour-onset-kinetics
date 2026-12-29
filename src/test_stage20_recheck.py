"""Checks of Stage 20's independent read (src/stage20_recheck.py) on made-up records alone: what it reads, how it
summarises, that its balance closes, and that it sees a planted fault. Run: python3 src/test_stage20_recheck.py, or
with pytest."""
import json
import math
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage20_recheck as K                # noqa: E402


def test_stat_puts_the_unreached_last_and_the_low_first():
    s = K.stat([3.0, None, 1.0, None, 2.0])
    assert (s["n"], s["none"], s["median"], s["min"], s["max"], s["median_none_last"]) == (5, 2, 2.0, 1.0, 3.0, 3.0)
    assert K.stat([3.0, None, 1.0, None, 2.0], below=2)["median_none_last"] == 1.0
    assert K.stat([None, None, 1.0])["median_none_last"] is None
    assert K.stat([])["n"] == 0 and K.med_last([1.0, None, None]) == math.inf


def test_need_repeats_a_power_law_and_knows_its_ends():
    rows = [[q, 40 * (q / 1e5) ** -1.7 if q > 4e4 else None] for q in 3e4 * 1.25 ** np.arange(12)]
    state, q = K.need(rows, 1, 9.0)
    assert state == "ok" and abs(q / (1e5 * (9.0 / 40) ** (-1 / 1.7)) - 1) < 1e-12
    assert K.need(rows, 1, 1e4) == ("below", None) and K.need(rows, 1, 1e-3) == ("above", None)


def test_history_one_event_two_events_and_hidden():
    secs = list(range(-9, 177))
    v = np.array([15.0 if s < 2 else 15 + 200 * (s - 1) if s <= 5 else max(20.0, 815 - 12 * (s - 5)) for s in secs])
    far = np.full(len(v), np.nan)
    h = K.history(secs, v, [far], 815.0, [815.0, 800.0])
    assert h["t_peak"] == 5 and h["confirmed"] and h["verdict"] == "one event" and h["t_f"] == 176
    assert abs(h["above_132"][0] - (1 + 117 / 200)) < 1e-12 and h["cooling_10"] == 12.0
    w = v.copy()
    w[secs.index(50):secs.index(55)] += [20, 40, 60, 80, 90]
    h = K.history(secs, w, [far], 815.0, [815.0, 700.0])
    assert h["verdict"] == "two events" and h["second"][0] == 53 and not h["confirmed"]
    assert K.history(secs, w, [w + 1.0], 815.0, [815.0])["verdict"] == "one event"          # crossed throughout
    w[secs.index(20):secs.index(31)] = np.nan
    h = K.history(secs, w, [far], 815.0, [815.0])
    assert h["verdict"] == "not determinable" and h["t_f"] == 19


def test_trace_classes():
    A, B = {0: 10.0, 1: 100.0, 2: None, 3: 50.0, 4: None}, {0: 12.0, 1: 140.0, 2: 7.0, 3: 400.0, 4: None}
    v, kind = K.trace(A, B, [0, 1, 2, 3, 4])
    assert kind == ["agreed", "agreed", "single", "hidden", "hidden"] and v[0] == 11.0 and v[2] == 7.0


def test_balance_closes_and_has_its_limits():
    X = K.cube(np.random.default_rng(1).random((400, 12)))
    y = K.outputs(X)
    assert np.all((y["share_six"] > 0) & (y["share_six"] < 1)) and np.allclose(y["E_one_J"] * 6, y["E_six_J"])
    x = K.middle(tau_s=1e7, m_out_g=K.MID[3])
    assert abs(K.outputs(x)["share_six"][0] - (1250 - 135) / (1250 - 15)) < 1e-3
    assert K.outputs(K.middle(tau_s=1e-9, m_out_g=K.MID[3]))["share_six"][0] < 0.02
    more = K.outputs(X, "all", "high")
    assert np.all(more["E_six_J"] >= y["E_six_J"])
    T = K.cool(1000.0, np.array([0.5]), 0.01, 60.0, 0.5, 400.0, 30.0)
    left = 0.5 * (1000 - T) + 30 - 0.01 * (60 * (T - 400) + 0.5 * K.SB * (T ** 4 - 400.0 ** 4))
    assert abs(left[0]) < 1e-9


def test_variance_shares_of_a_known_function():
    U = K.qmc.Sobol(24, scramble=True, seed=3).random(2 ** 12)
    S, T, V = K.variance_shares(U[:, :12], U[:, 12:], [0, 1, 2], lambda X: X[:, 0] + 2 * X[:, 1] + 10)
    assert abs(V - 5 / 12) < 0.01 and np.allclose(S, [0.2, 0.8, 0.0], atol=0.02) and np.allclose(T, [0.2, 0.8, 0], atol=0.02)


def test_book_counts_and_finds():
    b = K.Book()
    b.see("a x", 1.0, 1.0 + 1e-12)
    b.see("a x", 1.0, 1.0 + 1e-6)
    b.see("a x", None, 1.0, same=False)
    b.see("a x", None, 1.0)
    b.stats("b y", {"n": 1, "none": 0, "median": 2.0}, K.stat([2.0, 3.0]))
    b.stats("b y", {"n": 2, "none": 0, "median": 2.0}, K.stat([2.0, 3.0]))
    assert b.compared == 5 and len(b.bad) == 3 and b.only_here == {"a x": 1, "b y": 1}


def test_replay_sees_a_wrong_bracket():
    out = {"status": "bracket", "lo_J": 100.0, "hi_J": 100.5, "E_J": 100.25,
           "runs": [[100.0, False, None, 1], [100.5, True, 2.0, 1]]}
    b = K.Book()
    K.replay(b, {"x": {"status": "ok", "out": out}}, 0.01)
    assert b.compared == 4 and not b.bad
    K.replay(b, {"x": {"status": "ok", "out": dict(out, lo_J=99.0)}}, 0.01)
    assert {d["what"].split("|")[0] for d in b.bad} == {"brackets lo", "brackets width", "brackets middle"}


def fake(folder):
    """A whole made-up set of records, nominal and ten draws: clocks 1e6 / q x a number for each clock."""
    first = {k: v for k, v in K.paper()[1].items() if k in K.CELLS}
    flux = {}
    for r in K.lines(os.path.join(K.RES, "stage19_runs", "F", "*.jsonl")):
        flux[(r["test"], r["draw"]["i"])] = r["out"]["flux"]

    def clock(q, ev=False):
        return dict(zip(K.CLK, [x * 1e5 / q for x in (4.0, 4.1, 8.0, 8.2, 20.0 if ev else 60.0)]))

    def bracket(E, w=0.004):
        lo, hi = E * (1 - w), E * (1 + w)
        return {"status": "bracket", "lo_J": lo, "hi_J": hi, "E_J": 0.5 * (lo + hi),
                "runs": [[lo, False, None, 0], [hi, True, 1, 0]]}
    rows = {p: [] for p in ("Ba", "Bb", "Bc", "D", "D3")}
    base = {"C8": 5000.0, "C1": 2000.0, "C4": 900.0}
    for d in ["nominal"] + list(range(10)):
        dr = {"i": d}
        for i in K.ba_ids(first, d):
            _, t, _, node, s, ev = i.split("|")
            q = flux[(int(t), d)][node][s]["q_W_m2"]
            out = {"status_flux": "above the ceiling"} if q is None else {"q_W_m2": q, "clock_s": clock(q, ev == "True")}
            rows["Ba"].append({"id": i, "test": int(t), "draw": dr, "node": node, "sec": int(s), "event": ev == "True",
                               "out": out})
        for t in (4, 5, 6):
            lad = [[q] + list(clock(q).values()) + [500.0] for q in 3e4 * 1.25 ** np.arange(20)]
            rows["Bc"].append({"id": "Bc|%d|%s" % (t, d), "test": t, "draw": dr, "out": {"rows": lad}})
        ids = K.d_ids(d) if d != "nominal" else [
            "D|%d|nominal|%s|%s|%s|%s|%s" % (t, fp, p, ck, tr, ring) for ring in (True, False) for t in (4, 5, 6)
            for tr in ("fit", "cap") for fp in ("half", "sixth") for p in K.PULSE for ck in base
            if ring or (t == 4 and tr == K.SEARCH_TRIGGER[ck])]
        for i in ids:
            _, t, _, fp, p, ck, tr, ring = i.split("|")
            f = {"half": 1.0, "sixth": 1.0 if ck == "C8" else 0.4}[fp] * {"p1": 0.6, "p5": 1.0, "p21": 1.9}[p]
            rows["D"].append({"id": i, "draw": dr, "out": bracket(base[ck] * f)})
    for fp, f in (("half", 1.0), ("sixth", 0.4), ("half_low", 0.5), ("sixth_low", 0.25)):
        for p in K.PULSE:
            for ck in base:
                rows["D3"].append({"id": "|".join((fp, p, ck)),
                                   "out": bracket(base[ck] * (1.0 if ck == "C8" else f), 0.02)})
    for t, c in K.CELLS:
        for node, fp in (("facing", "half"), ("right", "half"), ("facing", "whole"), ("away", "whole")):
            rows["Bb"].append({"id": "Bb|%d|nominal|%s|%s|%d" % (t, node, fp, c), "test": t, "cell": c, "node": node,
                               "footprint": fp, "draw": {"i": "nominal"},
                               "out": {"E_least_J": 4000.0, "E_most_J": 6000.0, "determinable": True}})
    for p, rs in rows.items():
        os.makedirs(os.path.join(folder, p))
        with open(os.path.join(folder, p, "w0.jsonl"), "w") as fh:
            fh.write("".join("\n" + json.dumps(dict(r, status="ok")) + "\n" for r in rs) + '{"id": "cut')


def test_whole_run_on_made_up_records():
    keep = K.RUNS
    with tempfile.TemporaryDirectory() as d:
        K.RUNS = os.path.join(d, "runs")
        try:
            fake(K.RUNS)
            o = K.main(write=False, refdir=d, light=True, n_log2=6)
        finally:
            K.RUNS = keep
    assert not o["disagreements"] and o["missing"]["draws_read"] == 10 and len(o["verdicts"]) == 29
    v = {p: x["verdict"] for p, x in o["verdicts"].items()}
    assert "not scored" not in {x for p, x in v.items() if p != "P12a"}
    assert v["P10b"] == v["P10d"] == v["P4a"] == v["P4b"] == v["P12a"] == v["P12b"] == "held"
    assert v["P11a"] == v["P11c"] == "failed" and abs(o["verdicts"]["P11c"]["found"] - 0.6 / 1.9) < 1e-9
    assert all(x in ("consistent", "inconsistent", "silent") for r in o["synthesis"]["cells"].values() for x in r.values())


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("ok", name)
