#!/usr/bin/env python3
"""Stage 18, Part B item 4's summary of K (Brief 37): Stage 13's ignition temperature of each joint draw's kinetics.

The brief asks how far the tests' likelihood moves the weighted mean of each input, with Stage 13's ignition
temperature standing for K. That temperature is D132's whole-cell T_ign (`stage13_tign.t_ign`, unchanged) with the
trigger at the neighbour's own temperature, where the link carries nothing and the connection plays no part: the
variant whose mean over Stage 13's 200 draws is the 218.43 C of D140 (1). A joint draw's kinetics are read by their
three indices from the publisher's files (`stage17_models.kinetics`, D22), which the author's laptop holds and the
cloud machine does not, so the laptop's window writes this file before its parts start. No model is run and no
threshold is computed: one call of the archive's rate law on a grid of temperatures for each set of kinetics.

Usage: python3 src/stage18_tign.py [--n N]     writes results/stage18_tign.json for the first N joint draws
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage13_inputs as IN13              # noqa: E402
import stage13_tign as T13                 # noqa: E402  (unchanged)
import stage17_models as MD                # noqa: E402  (unchanged)

OUT = os.path.join(os.path.dirname(HERE), "results", "stage18_tign.json")


def tign_C(kin):
    """Stage 13's ignition temperature of the kinetics kin with the trigger at the neighbour's own temperature, in
    Celsius; None where the reaction heat exceeds the loss throughout or nowhere."""
    T = T13.t_ign(kin, "own")
    return None if T is None else T - IN13.K0


def table(D, n, kinetics=MD.kinetics):
    """One row for each of the first n joint draws of the design D, in their order: the draw's number, its three
    indices and its ignition temperature. Each distinct set of kinetics is made once."""
    rows, seen = [], {}
    for d in D["draws"][:n]:
        key = tuple(int(x) for x in d["kin"])
        if key not in seen:
            seen[key] = tign_C(kinetics(list(key)))
        rows.append({"i": d["i"], "kin": list(key), "T_ign_C": seen[key]})
    return rows


def write(D, n):
    out = {"what": "Stage 18, Part B item 4's summary of K: Stage 13's ignition temperature (D132, the trigger at the "
                   "neighbour's own temperature, D140 (1)'s variant) of each joint draw's kinetics, in Celsius",
           "machine": MD.machine(), "n": int(n), "rows": table(D, n)}
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    return out


if __name__ == "__main__":
    import stage18_run as RUN
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=None)
    a = ap.parse_args()
    D = RUN.read_design()
    o = write(D, len(D["draws"]) if a.n is None else a.n)
    print("%d joint draws' ignition temperatures written to %s" % (len(o["rows"]), OUT))
