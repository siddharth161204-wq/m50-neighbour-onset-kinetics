"""Stage 20 (Brief 46), Part A0 item 5 and Part A (D254): the rule by which the eighteen neighbours' and the three
triggers' histories of Fig. 4 are read, fixed before any is read again.

From both digitisations (`inputs/read2024/fig4_histories.csv`, readings A and B at whole seconds from -9 to 176 s).
Each second of a cell is
  agreed    both readings are there and differ by at most two pixels (5.32 K), or by at most what the curve moves in two
            pixels of time (0.63 s times its larger one-second change there); the value is their mean;
  single    one reading alone; the value is that reading;
  hidden    neither reading, or two that disagree by more: the curve cannot be followed there.
A second is crossed where another curve of the panel lies within two pixels of the value.
The peak: the largest value from 0 to 30 s, the digest's window, and its time. It is confirmed where both
digitisations' largest values there lie within 5 % of the paper's own maximum (Table 2 or 3), since a reading above that maximum belongs to another curve and one far
below it is short of the spike; an unconfirmed peak's time is "not determinable" and is given beside, not used.
Followable: from the peak on, up to the first stretch of more than 10 s that is hidden throughout; t_f is the last
second before that stretch (176 s where there is none).
Events: a maximum counts as an event of its own where, on both sides of the lowest value between it and the other
maximum, the record moves by at least ten pixels (26.6 K) and the rise is carried by at least three visible seconds,
one of them uncrossed. Ten pixels is five times the largest disagreement that "agreed" allows, and a tenth of the
smallest neighbour's rise that Table 3 prints. The verdict after the peak:
  "two events"          a second maximum by that rule after the peak, with its time and height;
  "one event"           none, and t_f is at least 67 s: the time in which the least median flux of Stage 19, 95.6
                        kW/m2, brings a whole cell from 15 C to 255.68 C with no reaction heat at all, 61.75 J/K x
                        240.7 K / (95.6 kW/m2 x 2.3234e-3 m2); a later event stays possible after t_f and is said so;
  "not determinable"    otherwise, with t_f as its reason.
A rise of the same size before the peak is recorded apart ("earlier event").
Above a level (132 C, 255.7 C): from the first crossing up to the last crossing down inside the followable stretch,
interpolated; "at least" where the record is still above at t_f. The cooling: the mean fall over the 10 s and the 30 s
after the peak, where those seconds are visible.
"""
import csv
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
READ = os.path.join(os.path.dirname(HERE), "inputs", "read2024")
PIX_K, PIX_S = 2.66, 0.315
AGREE_K, EVENT_K, GAP_S, NEED_S, WINDOW_S, NEAR = 2 * PIX_K, 10 * PIX_K, 10, 67, 30, 0.05
LEVELS = (132.0, 255.7)


def classify(A, B):
    """A, B: {second: value or None}. Returns the seconds, the values (nan where hidden) and each second's class."""
    ts = sorted(set(A) | set(B))
    val, cls = [], []
    for t in ts:
        a, b = A.get(t), B.get(t)
        if a is None and b is None:
            val.append(np.nan); cls.append("hidden"); continue
        if a is None or b is None:
            val.append(a if b is None else b); cls.append("single"); continue
        step = 0.0
        for D, x in ((A, a), (B, b)):
            for u in (t - 1, t + 1):
                if D.get(u) is not None:
                    step = max(step, abs(D[u] - x))
        if abs(a - b) <= max(AGREE_K, 2 * PIX_S * step):
            val.append(0.5 * (a + b)); cls.append("agreed")
        else:
            val.append(np.nan); cls.append("hidden")
    return np.array(ts), np.array(val, float), cls


def analyse(t, v, others, table_max, own=None, half_from=None):
    """One cell's record. others: the panel's other cells' (t, v), for the crossings. own: each digitisation's own
    largest value in the first 30 s, both of which must lie near the table's for the peak to be confirmed. half_from:
    for a trigger, its reading before the penetration, from which half its rise to the peak is a third level (D256 (1))."""
    t, v = np.asarray(t), np.asarray(v, float)
    seen = np.isfinite(v)
    crossed = np.zeros(len(t), bool)
    for to, vo in others:
        d = dict(zip(np.asarray(to).tolist(), np.asarray(vo, float).tolist()))
        for i, tk in enumerate(t.tolist()):
            x = d.get(tk, np.nan)
            if seen[i] and np.isfinite(x) and abs(x - v[i]) <= AGREE_K:
                crossed[i] = True
    w = seen & (t >= 0) & (t <= WINDOW_S)
    if not w.any():
        return {"peak": None, "verdict": "not determinable", "reason": "no reading in the first 30 s"}
    ip = int(np.nonzero(w)[0][np.argmax(v[w])])
    out = {"peak": {"t_s": int(t[ip]), "T_C": float(v[ip]), "table_max_C": table_max,
                    "confirmed": bool(all(abs(x - table_max) <= NEAR * table_max for x in (own or [v[ip]])))}}
    tf, run = int(t[-1]), 0
    for i in range(ip + 1, len(t)):
        run = 0 if seen[i] else run + 1
        if run > GAP_S:
            tf = int(t[i] - run)
            break
    else:
        tf = int(t[-1] - run) if run else int(t[-1])
    out["t_f_s"] = tf
    stretch = [i for i in range(ip, len(t)) if t[i] <= tf and seen[i]]

    def second(idx):
        """The largest qualifying rise from a low after the start: (time, height, fall, rise) or None."""
        best = None
        lo = idx[0]
        for k, i in enumerate(idx[1:], 1):
            if v[i] < v[lo]:
                lo = i
            fall, rise = v[idx[0]:i + 1][np.isfinite(v[idx[0]:i + 1])].max() - v[lo], v[i] - v[lo]
            if fall >= EVENT_K and rise >= EVENT_K:
                part = [j for j in idx if lo < j <= i]
                if len(part) >= 3 and any(not crossed[j] for j in part):
                    if best is None or v[i] > best[1]:
                        best = (int(t[i]), float(v[i]), float(fall), float(rise), int(t[lo]))
        return best

    ev = second(stretch) if len(stretch) > 3 else None
    before = [i for i in range(ip + 1) if seen[i] and t[i] >= 0]
    rev = None
    for i in before:                                       # an earlier maximum, by the same sizes, before the peak
        later = [v[j] for j in before if j > i]
        if later and v[i] - min(later) >= EVENT_K and v[ip] - min(later) >= EVENT_K:
            if rev is None or v[i] > rev[1]:
                rev = (int(t[i]), float(v[i]))
    out["earlier_event"] = {"t_s": rev[0], "T_C": rev[1]} if rev else None
    if ev:
        out["verdict"] = "two events"
        out["second"] = {"t_s": ev[0], "T_C": ev[1], "fall_K": ev[2], "rise_K": ev[3], "low_at_s": ev[4]}
    elif tf >= NEED_S:
        out["verdict"] = "one event"
    else:
        out["verdict"] = "not determinable"
        out["reason"] = "the curve cannot be followed past %d s" % tf
    names = {L: "above_%g" % L for L in LEVELS}
    if half_from is not None:
        names[0.5 * (half_from + float(v[ip]))] = "above_half_rise"
    for L, name in names.items():
        idx = [i for i in range(len(t)) if seen[i] and 0 <= t[i] <= tf]
        up = next((k for k, i in enumerate(idx) if v[i] >= L), None)
        if up is None:
            out[name] = {"up_s": None, "s": 0.0}
            continue
        at = lambda a, b: float(t[a] + (t[b] - t[a]) * (L - v[a]) / (v[b] - v[a]))
        t_up = float(t[idx[up]]) if up == 0 else at(idx[up - 1], idx[up])
        dn = max(k for k, i in enumerate(idx) if v[i] >= L)
        still = dn == len(idx) - 1
        t_dn = float(t[idx[dn]]) if still else at(idx[dn], idx[dn + 1])
        out[name] = {"level_C": L, "up_s": t_up, "down_s": None if still else t_dn, "s": t_dn - t_up, "at_least": still}
    for h in (10, 30):
        j = np.nonzero(t == t[ip] + h)[0]
        ok = len(j) and seen[j[0]] and t[ip] + h <= tf
        out["cooling_%ds_K_per_s" % h] = float((v[ip] - v[j[0]]) / h) if ok else None
    c = [i for i in range(len(t)) if 0 <= t[i] <= 176]
    out["visible_seconds"] = int(sum(seen[i] for i in c))
    out["crossed_seconds"] = int(sum(crossed[i] for i in c))
    return out


def load():
    R = defaultdict(lambda: ({}, {}))
    for r in csv.DictReader(open(os.path.join(READ, "fig4_histories.csv"))):
        a, b = r["reading_A_C"], r["reading_B_C"]
        A, B = R[(int(r["test"]), int(r["cell"]))]
        A[int(r["t_s"])] = float(a) if a else None
        B[int(r["t_s"])] = float(b) if b else None
    return R


def main():
    """Part A: run only after the predictions' push."""
    tab = {(int(r["test"]), int(r["cell"])): float(r["max_C"])
           for r in csv.DictReader(open(os.path.join(READ, "read2024_tests.csv")))}
    R = load()
    amb = json.load(open(os.path.join(READ, "fig4_digest.json")))["ambient"]
    out = {}
    for test in (4, 5, 6):
        cells = {c: classify(*R[(test, c)]) for c in range(1, 8)}
        for c in range(1, 8):
            others = [(cells[o][0], cells[o][1]) for o in cells if o != c]
            own = [max(x for u, x in D.items() if x is not None and 0 <= u <= WINDOW_S) for D in R[(test, c)]]
            # half a trigger's rise from the test's ambient (Fig. 4's digest): no trigger has a reading before 0 s that
            # both digitisations hold, which a first version took and got nothing from (D261)
            rec = analyse(cells[c][0], cells[c][1], others, tab[(test, c)], own, amb[str(test)]["median_C"] if c == 1 else None)
            out["%d-%d" % (test, c)] = dict(rec, test=test, cell=c,
                                            classes={k: cells[c][2].count(k) for k in ("agreed", "single", "hidden")})
    p = os.path.join(os.path.dirname(HERE), "results", "stage20_histories.json")
    with open(p, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["read"]:
        main()
    else:
        raise SystemExit("Part A reads the histories only after the predictions are pushed: python3 src/stage20_histories.py read")
