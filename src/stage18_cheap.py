"""Stage 18, Part D: the two cheap models of the neighbour (Brief 37, Part A0 item 7; DECISIONS.md D213).

Both are reductions of the archive's reactive cross-section (`stage15_section.ReactiveSection`, D173), built only
from its inputs and its rate law. No parameter is fitted in either.

E1, the slab. The cross-section reduced to one coordinate, the depth x below the heated face.
  The rule for its thickness and its areas, from the cell's dimensions alone: the slab's two faces are the two
  halves of the cell's lateral surface, the facing half (the archive's delivery region, pi R L) and the far half
  (pi R L), and its thickness is the cell's volume over that area, pi R^2 L / (pi R L) = R. So the slab has the
  cell's volume, its heated face has the area the heat is delivered to, and its far face the area that only
  convects and radiates. Per unit length of the half section, as the cross-section is written, each face is
  R pi / 2 wide.
  Its cells are the cross-section's own radial cells counted from the heated face (x = R - rho), the finest under
  the heated face. The roll conducts with its conductivity across the layers, k_r, and has its volumetric heat
  capacity; the conductivity along the layers and the can's in-plane conductance have no direction in one coordinate
  and do not enter. The can is a surface layer on each face, with the cross-section's capacity per unit area. Each
  face carries the sum, over its half of the circumference, of the cross-section's own boundary terms: the contact
  and air wedge to the trigger (all within the facing half), the convection, the radiation to the surroundings, the
  radiation received from the trigger, and the delivery (all on the facing half). The trigger's history is the
  cross-section's. Every cell of the roll carries the three-dimensional model's reacting mass per unit volume.
  The class overrides only the three methods that lay out the cells (`capacity`, `_edges`, `can_index`); the matrix
  (`stage13_section.Section.factor`) and the run (`ReactiveSection.run`: the three-dimensional model's reaction
  step, the level rule, the base steps, C8 on the heat-capacity-weighted mean) are the archive's functions
  themselves. A run of E1 is `stage17_models.run_section` handed the slab, at the cross-section's own base steps.

E1c, the coarse cross-section. `ReactiveSection` itself at a draw's roll and contact, on the mesh
  `stage13_section.grid(refine)` with refine below 1 and with both base steps (0.01 s to 30 s, then 0.1 s) multiplied
  by one factor. The mesh and the factor come from the ladder below, read by `read_ladder`'s rule at the nominal
  draw; `run_coarse` is `stage17_models.run_section` with the two base steps multiplied and nothing else changed.

The ladder (two legs, each read by the same rule). Leg 1, the mesh at the archive's base steps: refine 1, 1/2, 1/4,
  1/8, 1/16, 1/32 (the coarsest for which the archive's grid can be laid). Leg 2, the steps on leg 1's mesh: factors
  1, 2, 5, 10, 20, 50. On each leg the rungs are taken in order from the first, which is the rung already held, and
  the leg's result is the last rung before the first whose threshold by A2's rule at the nominal draw (the midpoint
  of its bracket) leaves 5 % of EX (the midpoint of the cross-section's bracket at the nominal draw, Part A0 item 3)
  in either of M50_PT_Exp4 and M50_ST_Exp3, or whose search does not end in a bracket. A rung that comes back
  within 5 % after one that left is not taken.

Freezing. `freeze` writes results/stage18_cheap_frozen.json: E1c's mesh and factor, this file's sha256 and those of
the archive's modules it runs. `runner` refuses a draw other than the nominal until that record exists and names
this file's hash, so that neither model can be run at a draw before it is frozen or after its code has changed.

Usage:
  python3 src/stage18_cheap.py ladder        # both legs and E1's thresholds at the nominal draw, then freeze
  python3 src/stage18_cheap.py time          # one timed threshold of E1 and of the frozen E1c in each test
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)
import stage13_inputs as IN13              # noqa: E402  (unchanged)
import stage15_inputs as IN15              # noqa: E402  (unchanged)
import stage15_reduced as XS               # noqa: E402  (unchanged)
import stage15_section as S15              # noqa: E402  (unchanged)
import stage17_models as MD                # noqa: E402  (unchanged)

LP = V.LP
RES = os.path.join(os.path.dirname(HERE), "results")
FROZEN = os.path.join(RES, "stage18_cheap_frozen.json")
LADDER = os.path.join(RES, "stage18_cheap_ladder.json")
TIMES = os.path.join(RES, "stage18_cheap_costs.json")
A0_NOMINAL = os.path.join(RES, "stage18_a0_nominal.json")
MODELS = ("E1", "E1c")
MESH = (1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125)       # leg 1: the mesh's refine
STEPS = (1, 2, 5, 10, 20, 50)                          # leg 2: the factor on both base steps
TOL = 0.05                                             # the brief's 5 % of EX
ARCHIVE = ("stage13_section.py", "stage15_section.py", "stage15_reduced.py", "stage17_models.py")


# ------------------------------------------------------------------------------------------------ E1, the slab
class Slab(S15.ReactiveSection):
    def __init__(self, sec, k_r, rho_cp):
        """The slab of the cross-section `sec`, built at the roll's k_r and rho_cp that `sec` was built at."""
        self.impl, self.region, self.h_c = "sparse", sec.region, sec.h_c
        self.k_r, self.rho_cp = float(k_r), float(rho_cp)
        self.thickness = IN13.V_CELL / IN13.A_HALF                 # R
        self.width = IN13.A_HALF / S15.LENGTH_FACTOR               # R pi / 2: one face, per unit length of the half
        x = (IN13.R - sec.rho)[::-1].copy()                        # the cells' faces by depth below the heated face
        x[0], x[-1] = 0.0, self.thickness
        self.x = x
        self.xc = 0.5 * (x[:-1] + x[1:])
        self.nr, self.nt = len(x) - 1, 2
        self.n_roll = self.nr
        self.n = self.nr + 2                                       # the roll's cells, the heated face, the far face
        front = sec.tc < math.pi / 2
        for name in ("g_contact", "h_conv", "w_rad", "g_rad", "q_share", "cap_can"):
            a = getattr(sec, name)
            setattr(self, name, np.array([a[front].sum(), a[~front].sum()]))
        self.cap_roll = self.rho_cp * np.diff(x) * self.width
        self.g_x = self.k_r * self.width / np.diff(self.xc)        # between neighbouring cells of the roll
        self.g_face = self.k_r * self.width / np.array([self.xc[0], self.thickness - self.xc[-1]])
        self._facts = {}
        self.C_all = self.capacity()
        self.C_roll = self.C_all[:self.n_roll].copy()
        self.m_roll = (LP.M_CELL / IN13.V_CELL) * self.C_roll / self.rho_cp
        self.ci = self.can_index()
        self.far = int(self.ci[-1])
        self.C_total = float(self.C_all.sum())

    def capacity(self):
        return np.concatenate([self.cap_roll, self.cap_can])

    def _edges(self):
        nr = self.nr
        i = np.arange(nr - 1)
        a = np.concatenate([i, [0, nr - 1]])
        b = np.concatenate([i + 1, [nr, nr + 1]])
        return a, b, np.concatenate([self.g_x, self.g_face])

    def can_index(self):
        return np.array([self.nr, self.nr + 1])


def slab(draw, check=True):
    """E1 at a draw's roll and contact."""
    p = MD.properties(draw, check)
    return Slab(MD.section(draw, check), p["k_r"], p["rho_cp"])


# ------------------------------------------------------------------------------------------------ E1c, the coarse section
def coarse_section(draw, refine, check=True):
    """The archive's reactive cross-section at a draw's roll and contact on the mesh of one rung."""
    p = MD.properties(draw, check)
    with MD._section_constants(p["k_r"], p["k_z"], p["rho_cp"]):
        return S15.ReactiveSection(p["h_c"], refine=float(refine))


def run_coarse(test, draw, E, sec, mult, t_end=IN15.T_END):
    """`stage17_models.run_section` with both base steps multiplied by mult: the event is C8 within t_end."""
    p = MD.properties(draw)
    t0 = time.time()
    t1f = MD.history(test, p["h_c"])[0]
    r = sec.run(t1f, [MD._pulse(E)] if E > 0 else [], t_end, dt_early=XS.DT_EARLY * mult, dt_late=XS.DT_LATE * mult,
                t_switch=XS.T_SWITCH, kin=MD.kinetics(draw["kin"]), stop_mean=IN15.T_LEVEL, shift_K=0.0, sei0=None)
    return {"event": r["t_c8_s"] is not None, "t_s": r["t_c8_s"], "peak_C": float(r["peak_mean_C"]),
            "t_end_s": float(r["t_end_s"]), "wall_s": time.time() - t0, "base_steps": int(r["base_steps"])}


def read_ladder(rungs, ex, tol=TOL):
    """One leg read by the rule: the last rung before the first whose threshold leaves tol of EX in either test or
    is missing. rungs: [{"rung": ..., "threshold_J": {test: midpoint or None}}] in the ladder's order; ex: {test: EX}."""
    out, chosen, first_out = [], None, None
    for k, r in enumerate(rungs):
        ratio = {t: (None if r["threshold_J"].get(t) is None else r["threshold_J"][t] / ex[t]) for t in ex}
        within = all(v is not None and abs(v - 1.0) <= tol + 1e-12 for v in ratio.values())
        out.append(dict(r, ratio=ratio, within=within))
        if first_out is None:
            if within:
                chosen = k
            else:
                first_out = k
    if chosen is None:
        raise ValueError("the first rung is not within the tolerance of EX, and it is the rung already held")
    return {"chosen": chosen, "first_out": first_out, "tol": tol, "rungs": out}


# ------------------------------------------------------------------------------------------------ frozen, and a run
def _sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def code_sha256():
    return _sha(os.path.abspath(__file__))


def is_nominal(draw):
    return all(draw.get(k) == v for k, v in MD.NOMINAL.items())


def frozen(path=None):
    path = path or FROZEN
    if not os.path.exists(path):
        raise RuntimeError("the cheap models are not frozen: %s does not exist" % os.path.basename(path))
    fz = json.load(open(path))
    if fz.get("code_sha256") != code_sha256():
        raise RuntimeError("the cheap models' code has changed since they were frozen")
    return fz


def runner(model, test, draw, frozen_path=None):
    """run_at(E) for one cheap model in one test at one draw, as A2's rule takes it. A draw other than the nominal
    is refused until the models are frozen under this file's hash."""
    if model not in MODELS:
        raise ValueError("no cheap model %r" % (model,))
    built = [None]
    if model == "E1":
        if not is_nominal(draw):
            frozen(frozen_path)

        def run_at(E):
            if built[0] is None:
                built[0] = slab(draw)
            return MD.run_section(test, draw, E, built[0])
    else:
        rung = frozen(frozen_path)["E1c"]

        def run_at(E):
            if built[0] is None:
                built[0] = coarse_section(draw, rung["refine"])
            return run_coarse(test, draw, E, built[0], rung["mult"])
    return run_at


# ------------------------------------------------------------------------------------------------ the nominal draw
def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _threshold(run_at):
    """A2's rule over run_at, each run made at the energy rounded to the microjoule as every search of this study."""
    s = MD.search(lambda E: run_at(round(float(E), 6)))
    return {"status": s["status"], "lo_J": s["lo_J"], "hi_J": s["hi_J"], "E_J": s["E_J"] if s["status"] == "bracket"
            else None, "n_runs": s["n_runs"], "wall_s": float(sum(r["wall_s"] or 0.0 for r in s["runs"])),
            "runs": [[r["E_J"], r["event"], r["t_s"], r["peak_C"], r["wall_s"]] for r in s["runs"]],
            "error": s.get("error")}


def ex_nominal():
    """EX at the nominal draw in the two tests: the midpoints of Part A0 item 3's brackets, from its record."""
    rec = json.load(open(A0_NOMINAL))["tests"]
    out = {}
    for t in MD.TESTS:
        lo, hi = rec[t]["threshold"]["stage18_J"]
        out[t] = 0.5 * (lo + hi)
    return out


def _rung(refine, mult):
    draw = dict(MD.NOMINAL)
    thr = {}
    for t in MD.TESTS:
        sec = coarse_section(draw, refine)
        thr[t] = _threshold(lambda E, t=t, sec=sec: run_coarse(t, draw, E, sec, mult))
        thr[t]["cells"] = int(sec.n)
    return {"refine": refine, "mult": mult, "threshold_J": {t: thr[t]["E_J"] for t in MD.TESTS}, "searches": thr,
            "finished_utc": _now()}


def ladder(log=print):
    """Both legs at the nominal draw, E1's thresholds at the nominal draw, and the frozen record. Every rung of a
    leg is run, also those past the first that leaves, so that the record shows what the rule passed over."""
    if os.path.exists(LADDER) or os.path.exists(FROZEN):
        raise SystemExit("the ladder has its record already; it is read once and never overwritten")
    ex = ex_nominal()
    out = {"what": "Stage 18, Part A0.7: E1c's ladder at the nominal draw, read by read_ladder's rule",
           "started_utc": _now(), "EX_J": ex, "tol": TOL, "mesh": list(MESH), "steps": list(STEPS),
           "machine": MD.machine(), "code_sha256": code_sha256()}
    MD.run_section(MD.TESTS[0], dict(MD.NOMINAL), 0.0, t_end=2.0)          # the compiled kernels, before any run
    first = {"refine": MESH[0], "mult": STEPS[0], "threshold_J": dict(ex), "searches": None,
             "from": "Part A0 item 3's record: the first rung is EX itself"}
    leg1 = [first]
    for refine in MESH[1:]:
        leg1.append(_rung(refine, STEPS[0]))
        log(_now(), "leg 1 rung refine %g done" % refine)
    read1 = read_ladder([dict(r, rung=r["refine"]) for r in leg1], ex)
    refine = MESH[read1["chosen"]]
    leg2 = [dict(leg1[read1["chosen"]], **{"from": "leg 1's result: the first rung of leg 2 is the rung already held"})]
    for mult in STEPS[1:]:
        leg2.append(_rung(refine, mult))
        log(_now(), "leg 2 rung factor %g done" % mult)
    read2 = read_ladder([dict(r, rung=r["mult"]) for r in leg2], ex)
    mult = STEPS[read2["chosen"]]
    e1 = {}
    for t in MD.TESTS:
        e1[t] = _threshold(runner("E1", t, dict(MD.NOMINAL)))
        log(_now(), "E1 at the nominal draw in %s done" % t)
    out.update({"leg1": read1, "leg2": read2, "E1c": {"refine": refine, "mult": mult},
                "E1c_threshold_J": dict(leg2[read2["chosen"]]["threshold_J"]),
                "E1_nominal": e1, "E1_cells": int(slab(dict(MD.NOMINAL)).n), "finished_utc": _now()})
    json.dump(out, open(LADDER, "w"), indent=1, sort_keys=True, default=float)
    fz = {"what": "Stage 18, Part D: the two cheap models, frozen before any of their thresholds at a draw",
          "E1": {"rule": "the slab of stage18_cheap.Slab at the cross-section's base steps"},
          "E1c": {"refine": refine, "mult": mult}, "code_sha256": code_sha256(),
          "archive_sha256": {f: _sha(os.path.join(HERE, f)) for f in ARCHIVE}, "frozen_utc": _now()}
    json.dump(fz, open(FROZEN, "w"), indent=1, sort_keys=True)
    return out


def times(log=print):
    """One timed threshold of E1 and of the frozen E1c in each test at the nominal draw, on a machine doing nothing
    else: the costs that stand beside Stage 17's of E2, EX and E3 (D199)."""
    if os.path.exists(TIMES):
        raise SystemExit("the costs have their record already")
    draw = dict(MD.NOMINAL)
    MD.run_section(MD.TESTS[0], draw, 0.0, t_end=2.0)
    out = {"what": "Stage 18, Part A0.7: the time of one threshold of each cheap model at the nominal draw",
           "started_utc": _now(), "machine": MD.machine(), "load_average_at_start": list(os.getloadavg()),
           "code_sha256": code_sha256(), "models": {}}
    for model in MODELS:
        out["models"][model] = {}
        for t in MD.TESTS:
            s = _threshold(runner(model, t, draw))
            out["models"][model][t] = {k: s[k] for k in ("status", "lo_J", "hi_J", "E_J", "n_runs", "wall_s")}
            log(_now(), model, t, "%d runs, %.1f s" % (s["n_runs"], s["wall_s"]))
    out["finished_utc"] = _now()
    out["load_average_at_end"] = list(os.getloadavg())
    json.dump(out, open(TIMES, "w"), indent=1, sort_keys=True, default=float)
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "ladder":
        o = ladder()
        print("E1c: refine %g, factor %g" % (o["E1c"]["refine"], o["E1c"]["mult"]))
    elif cmd == "time":
        times()
    else:
        raise SystemExit(__doc__)
