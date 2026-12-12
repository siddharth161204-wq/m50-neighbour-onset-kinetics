"""Stage 18, the one search (Brief 37, Part A0 item 3; DECISIONS.md D211).

One search per test and draw returns the threshold's bracket and, where the test propagated, the need's bracket,
sharing their runs:

  EX, the threshold: the least delivered energy at which the reactive cross-section runs away (C8 within 900 s), by
      A2's rule, which is `stage17_models.search`, unchanged and called as it stands (D199 (2)).
  NX, the need: the delivered energy at which the cross-section runs away at the test's measured time t_m, as a
      bracket by step 16's rule of early and late runs (D190 (1)): a run is early if its C8 comes no later than
      t_m + 10 s, and late if it comes later or not within 900 s; the bracket is (the highest late energy below every
      early one, the lowest early energy]. Every run of the threshold's search counts. Where the lowest early run is
      the threshold's upper end, no energy reproduces the time and the need is the threshold's bracket, as in step 16
      (D191 (3)): no run is added. Otherwise the next run is the bracket's midpoint, until the bracket is at most
      0.00125 E_e wide (D190 (1)); with no early run, the highest energy run so far times A2's factor of 1.5, up to
      A2's ceiling of 1e6 J. A search ends not monotone where a late run lies above an early one (D190 (1)).

The search's ends: for the threshold, A2's own (bracket, zero, above, failed); for the need, bracket, zero (the
neighbour runs away by the time with no delivery at all, so that no energy brackets the need), above (no early run up
to the ceiling), not_monotone, failed (a run raised: recorded with its energy and error, never dropped) and
unfinished (the limit of added runs, A2's 40, reached).

`search` is the rule over any function run_at(E); `one` makes it for one test at one draw on the archive's
cross-section, each run recorded as it ends (Stage 17's run log), so that a search stopped part way resumes from its
last recorded run; `with_known` reads runs already in a record instead of making them.
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_models as MD                # noqa: E402
import stage15_inputs as IN15              # noqa: E402

LATE_S = 10.0             # D190 (1): a run is early if its C8 comes no later than t_m + LATE_S
WIDTH_NEED = 0.00125      # D190 (1): the need's bracket is closed once at most this share of E_e wide
MODEL = "section"         # the neighbour is the reactive cross-section (D173)


def klass(run, t_m):
    """'early' if the run's event comes no later than t_m + 10 s, 'late' if it comes later or not at all (D190 (1))."""
    if run["event"] and run["t_s"] is not None and run["t_s"] <= t_m + LATE_S:
        return "early"
    return "late"


def _ends(runs, t_m):
    """(the highest late run below every early one, the lowest early run, monotone) over the runs made; either end is
    None where there is none, and monotone is False where a late run lies above an early one."""
    early = [r for r in runs if klass(r, t_m) == "early"]
    late = [r for r in runs if klass(r, t_m) == "late"]
    hi = min(early, key=lambda r: r["E_J"]) if early else None
    below = [r for r in late if hi is None or r["E_J"] < hi["E_J"]]
    lo = max(below, key=lambda r: r["E_J"]) if below else None
    monotone = hi is None or all(r["E_J"] < hi["E_J"] for r in late)
    return lo, hi, monotone


def _need(one, runs, thr, t_m, E_e):
    """The need's part of the search: the bracket by D190 (1) over the runs made, runs added through one(E) until it
    is closed."""
    out = {"status": None, "lo_J": None, "hi_J": None, "E_J": None, "at_threshold": False, "lo_runs_away": None,
           "t_lo_s": None, "t_hi_s": None, "n_added": 0, "t_m_s": float(t_m), "width_limit_J": WIDTH_NEED * E_e}
    if thr["status"] == "failed":
        out["status"] = "failed"
        return out
    n0 = len(runs)
    try:
        while True:
            lo, hi, monotone = _ends(runs, t_m)
            out["n_added"] = len(runs) - n0
            if not monotone:
                out["status"] = "not_monotone"
                return out
            if hi is not None and lo is None:
                out["status"] = "zero"                   # early with no delivery at all: no energy brackets the need
                return out
            if hi is not None:
                at_thr = thr["status"] == "bracket" and hi["E_J"] == thr["hi_J"]
                if at_thr or hi["E_J"] - lo["E_J"] <= WIDTH_NEED * E_e:
                    out.update(status="bracket", lo_J=lo["E_J"], hi_J=hi["E_J"], E_J=0.5 * (lo["E_J"] + hi["E_J"]),
                               at_threshold=bool(at_thr), lo_runs_away=bool(lo["event"]), t_lo_s=lo["t_s"],
                               t_hi_s=hi["t_s"])
                    return out
                E = 0.5 * (lo["E_J"] + hi["E_J"])
            else:
                E = max(r["E_J"] for r in runs) * MD.FACTOR
                if E > MD.E_MAX_J:
                    out.update(status="above", lo_J=lo["E_J"], t_lo_s=lo["t_s"], lo_runs_away=bool(lo["event"]))
                    return out
            if len(runs) - n0 >= MD.MAX_RUNS:
                out["status"] = "unfinished"
                return out
            one(E)
    except Exception as e:                                  # a run that breaks: recorded, never dropped
        out.update(status="failed", failed_at_J=E, error="%r\n%s" % (e, traceback.format_exc()),
                   n_added=len(runs) - n0)
        return out


def search(run_at, t_m=None, E_e=None, E0=MD.E0_J):
    """The one search over a function run_at(E) -> {"event", "t_s", "peak_C"}: the threshold by A2's rule and, where a
    measured time t_m is given (the test propagated), the need by D190 (1)'s rule, on the same runs. Returns
    {"threshold": {...}, "need": {...} or None, "runs": [...], "n_runs"}; the runs are in the order made."""
    thr = MD.search(run_at, E0)
    runs = list(thr["runs"])
    out = {"threshold": {k: thr[k] for k in thr if k != "runs"}, "need": None, "runs": runs}
    if t_m is not None:
        def one(E):
            r = run_at(E)
            runs.append({"E_J": E, "event": bool(r["event"]), "t_s": r.get("t_s"), "peak_C": r.get("peak_C"),
                         "wall_s": r.get("wall_s"), "from_record": bool(r.get("from_record", False))})
            return r
        out["need"] = _need(one, runs, thr, float(t_m), float(E_e))
    out["n_runs"] = len(runs)
    return out


def with_known(run_at, known):
    """run_at with the runs already in a record read instead of made: `known` maps a run's energy, rounded to the
    microjoule as the runs are made, to its recorded outcome."""
    def f(E):
        e = round(float(E), 6)
        if e in known:
            return dict(known[e], from_record=True)
        return run_at(E)
    return f
