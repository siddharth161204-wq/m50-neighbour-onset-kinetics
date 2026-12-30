#!/usr/bin/env python3
"""Post hoc: the synthesis' line L2 for the two readings of the can, repeated at each of the 100 joint draws, where the
rule (D259 (1)) is registered at the nominal draw alone. For each draw, in how many of the fourteen confirmed neighbours
C8 comes no later than a second after the peak under q(t_m - 1), at the facing node or the node at 90 degrees, whichever
is sooner, without the event (R1) and with it (R2). It scores nothing. Writes results/stage20_l2_draws.json.
Run: python3 src/stage20_l2_draws.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_partB as B                  # noqa: E402
import stage20_run as RUN                  # noqa: E402

if __name__ == "__main__":
    H = B.load("stage20_histories.json")
    at = {(r["test"], str(r["draw"]["i"]), r["node"], r["sec"], r["event"]): (r["out"].get("clock_s") or {}).get("C8")
          for r in RUN.recorded("Ba").values()}
    out = {"post_hoc": True, "limit_after_the_peak_s": 1.0}
    for label, ev in (("R1", False), ("R2", True)):
        n, who, soon = [], {}, []
        for i in range(100):
            k = 0
            for test, cell, tm in B.neighbours():
                pk = H["%d-%d" % (test, cell)]["peak"]
                if not pk["confirmed"]:
                    continue
                t = [at.get((test, str(i), node, tm - 1, ev)) for node in ("facing", "right")]
                t = min([x for x in t if x is not None], default=None)
                if t is not None and t <= pk["t_s"] + 1:
                    k += 1
                    who["%d-%d" % (test, cell)] = who.get("%d-%d" % (test, cell), 0) + 1
                if t is not None:
                    soon.append(t)
            n.append(k)
        verdict = ["consistent" if k >= 7 else "inconsistent" if k == 0 else "silent" for k in n]
        out[label] = {"neighbours_in_time_by_draw": n, "least": min(n), "most": max(n), "neighbours": who, "soonest_s": min(soon),
                      "draws": {v: verdict.count(v) for v in ("consistent", "silent", "inconsistent")}}
    with open(os.path.join(B.RES, "stage20_l2_draws.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print({k: {x: v[x] for x in ("least", "most", "neighbours", "draws", "soonest_s")} for k, v in out.items() if k in ("R1", "R2")})
