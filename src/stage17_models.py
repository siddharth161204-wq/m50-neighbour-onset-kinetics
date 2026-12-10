"""Stage 17: the archive's three models at one draw of the uncertain inputs, and the search for a threshold.

Nothing in any model is new or edited. Each run calls the archive's own code with the inputs a draw changes, in the way
the archive itself changed them:

  the draw     K, a kinetic draw by D22's rule, three 1-based column indices (anode-electrolyte, separator, cathode)
               into the three particle files, or "mean" for the posterior mean; R, the roll's conductivity across the
               layers k_r and along them k_z (W/(m K)) and its specific heat c_roll (J/(kg K)), each uniform in its
               published range (D27 (a) to (c)); C, the contact conductance between the cans h_c (W/(m2 K)), uniform in
               its logarithm over 200 to 3,700 (D36). The nominal draw is the archive's central configuration: the
               posterior mean, 1.3 and 25 W/(m K), the cell's 61.75 J/K and 2,000 W/(m2 K).
  the trigger  `v12_model.stage5_t1` at the draw's contact, with the test's fitted trigger and the central properties
               (D112 (2): the trigger's history is computed first, at the central properties). The contact changes it
               as the archive's low, central and high contacts change it.
  the kinetics `stage3_draws.draw_kinetics` on the draw's three columns (D22), or `bcrnn.Kinetics()` for the mean.
  the roll     the cell's heat capacity is the can's 4.5 J/K plus 0.056 kg times the drawn specific heat, the roll's
               mass and volume fixed (D27 (c), D111 (2)). The lumped twin runs and the resolved cell is built under
               Stage 11's `heat_capacity` (D112 (2)); the cross-section is built with `stage13_inputs`' K_R, K_Z and
               RHO_CP set to the draw's values for its construction and restored after, since it reads them there and
               nowhere else.
  E2           the lumped twin (`stage15_model.run_lumped15`, Stage 15's twin) reaches 255.68 C (C2) within 900 s.
  EX           the reactive cross-section (`stage15_section.ReactiveSection`, D173) reaches C8 within 900 s, with Part
               A's base steps (`stage15_reduced`: 0.01 s, then 0.1 s from 30 s).
  E3           the resolved neighbour (`stage15_model.run_resolved15`, Stage 15's configuration, D175) reaches C8
               within 900 s.
The delivery is the archive's 21.39 s triangular pulse from t = 0 through the facing half, at an energy rounded to the
microjoule as A2's searches made it.

The search is A2's rule (D174 (3), `stage15_reduced.estar`, its constants read from that module): from 8,000 J,
multiply or divide by 1.5 until a run with the event lies above a run without, then halve the bracket until it is no
wider than 1 % of its midpoint, which is the threshold. Divided below 1 J, a run with no delivery decides between a
threshold of zero and the bracket (0, the last energy]; multiplied past 1e6 J, there is no bracket ("above"). A run
that raises ends the search as "failed", with its energy and its error recorded (the brief: record the draw and the
failure; repair numerics only, registered before the draw is run again).
"""
import os as _os
for _k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    _os.environ.setdefault(_k, "1")

import contextlib
import hashlib
import json
import math
import os
import platform
import socket
import sys
import time
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                    # noqa: E402  (unchanged)
import stage3_draws as S3                # noqa: E402  (unchanged)
import stage9_model as M9                # noqa: E402  (unchanged)
import stage11_inputs as IN11            # noqa: E402  (unchanged)
import stage11_run as R11                # noqa: E402  (unchanged)
import stage13_inputs as IN13            # noqa: E402  (unchanged)
import stage15_inputs as IN15            # noqa: E402  (unchanged)
import stage15_model as M15              # noqa: E402  (unchanged)
import stage15_reduced as XS             # noqa: E402  (unchanged)
import stage15_run as R15                # noqa: E402  (unchanged)
import stage15_section as S15            # noqa: E402  (unchanged)

LP = V.LP
heat_capacity = R11.heat_capacity       # Stage 11's: LP.C_CELL set for the duration and restored after

TESTS = ("M50_PT_Exp4", "M50_ST_Exp3")    # the primary test (strong trigger) and the secondary (weak)
SEED = 20261207                          # this stage's seed: Stage 3's generator for K, and a second stream for R and C
SEED_NEW = SEED + 1                      # Part B item 2's new draws: Stage 3's generator with a seed of their own
N_MAX = 1000                             # the design is generated for the largest n, so that a smaller n is a prefix
N_PART_C = 150                           # Part C's draws taken at random from A and B

# A2's rule (stage15_reduced.estar): its constants from that module, the two ends as literals there
E0_J = XS.E0["tri"]                      # 8,000 J
FACTOR = XS.FACTOR                       # 1.5
WIDTH = XS.WIDTH                         # 0.01 of the midpoint
E_MAX_J = 1.0e6                          # estar: "if E > 1.0e6: break"
E_MIN_J = 1.0                            # estar: "if E < 1.0:" then the run with no delivery
MAX_RUNS = 40                            # estar's loop

# the published ranges (D27 (a) to (c)) and the contact's (D36)
RANGES = {"k_r": (0.998, 1.38), "k_z": (24.9, 25.8), "c_roll": (842.0, 1110.0)}
H_C_RANGE = (200.0, 3700.0)
M_ROLL_KG = IN11.M_ROLL_KG               # 0.056 kg, the roll's fixed mass (D27 (c), D111 (2))
NOMINAL = {"kin": "mean", "k_r": None, "k_z": None, "c_roll": None, "h_c": V.H_CONTACT["central"]}
GROUPS = {"K": ("kin",), "R": ("k_r", "k_z", "c_roll"), "C": ("h_c",)}
MODELS = ("lumped", "section", "resolved")


# ------------------------------------------------------------------------------------------------ a draw's inputs
def properties(draw, check=True):
    """The roll's and the contact's values at a draw; None in the draw means the archive's central value."""
    k_r = LP.K_RADIAL if draw.get("k_r") is None else float(draw["k_r"])
    k_z = LP.K_AXIAL if draw.get("k_z") is None else float(draw["k_z"])
    C_cell = LP.C_CELL if draw.get("c_roll") is None else IN13.C_CAN + M_ROLL_KG * float(draw["c_roll"])
    rho_cp = (C_cell - IN13.C_CAN) / IN13.V_CELL
    h_c = float(draw["h_c"])
    if check:
        for k, (lo, hi) in RANGES.items():
            if draw.get(k) is not None and not (lo <= float(draw[k]) <= hi):
                raise ValueError("%s = %r outside %r" % (k, draw[k], (lo, hi)))
        if not (H_C_RANGE[0] <= h_c <= H_C_RANGE[1]):
            raise ValueError("h_c = %r outside %r" % (h_c, H_C_RANGE))
    return {"k_r": k_r, "k_z": k_z, "C_cell": C_cell, "rho_cp": rho_cp, "h_c": h_c}


def draw_key(draw):
    """A short stable name for a draw's values, for the records."""
    d = {k: (list(v) if isinstance(v, tuple) else v) for k, v in draw.items()}
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


_HIST, _KIN = {}, {}
_P = None


def history(test, h_c):
    """The trigger's history at the contact h_c (`v12_model.stage5_t1`), at the central properties."""
    key = (test, float(h_c))
    if key not in _HIST:
        if len(_HIST) > 64:
            _HIST.clear()
        t = IN15.tests()[test]
        _HIST[key] = V.stage5_t1(t["connection"], float(h_c), V.G_TAB["central"], IN15.TAU_TRIGGER,
                                 float(t["E_b_J"]), IN15.T_AMB)
    return _HIST[key]


def kinetics(kin):
    if kin == "mean":
        return V.bcrnn.Kinetics()
    global _P
    key = tuple(int(x) for x in kin)
    if key not in _KIN:
        if _P is None:
            _P = S3.load_particles()
        if len(_KIN) > 16:
            _KIN.clear()
        _KIN[key] = S3.draw_kinetics(_P, *key)
    return _KIN[key]


@contextlib.contextmanager
def _section_constants(k_r, k_z, rho_cp):
    old = (IN13.K_R, IN13.K_Z, IN13.RHO_CP)
    IN13.K_R, IN13.K_Z, IN13.RHO_CP = float(k_r), float(k_z), float(rho_cp)
    try:
        yield
    finally:
        IN13.K_R, IN13.K_Z, IN13.RHO_CP = old


def section(draw, check=True):
    """The reactive cross-section at a draw's roll and contact."""
    p = properties(draw, check)
    with _section_constants(p["k_r"], p["k_z"], p["rho_cp"]):
        return S15.ReactiveSection(p["h_c"])


_MODELS = {}


def resolved_model(draw):
    """The resolved neighbour (`v12_model.Cell2Contact`, the base mesh) at a draw's roll and contact, built under the
    draw's heat capacity as Stage 11 built it, with the delivery's weights over the facing half from its own mesh."""
    p = properties(draw)
    key = (p["k_r"], p["k_z"], p["C_cell"], p["h_c"])
    if key not in _MODELS:
        if len(_MODELS) >= 2:
            _MODELS.pop(next(iter(_MODELS)))
        with heat_capacity(p["C_cell"]):
            m = V.Cell2Contact(p["h_c"], refine=1.0, k_radial=p["k_r"], k_axial=p["k_z"])
        _MODELS[key] = (m, M9.share_surface(m, "half"))
    return _MODELS[key]


def _pulse(E):
    return M15.Triangular(E, IN15.TAU_TRIGGER, 0.0)


# ------------------------------------------------------------------------------------------------ one run of each model
def run_lumped(test, draw, E, t_end=IN15.T_END):
    """The lumped twin at a draw with E J delivered: the event is its crossing of 255.68 C (C2) within t_end."""
    p = properties(draw)
    t1f = history(test, p["h_c"])[0]
    kin = kinetics(draw["kin"])
    g_pos, g_neg = V.tabs(IN15.tests()[test]["connection"], V.G_TAB["central"])
    src = [M15.Source("delivery", _pulse(E))] if E > 0 else []
    t0 = time.time()
    with heat_capacity(p["C_cell"]):
        lr = M15.run_lumped15(t1f, g_pos + g_neg, g_link=V.g_contact(p["h_c"]), f_view=V.F_TOUCH, kin=kin,
                              t_amb=IN15.T_AMB, t_end=t_end, stop_level=V.LEVEL_PROP, sources=src,
                              max_sub=R15.MAX_SUB, sei0=None, shift_K=0.0, accounts_dt=None)
    t_x = lr["cross_s"]["T_onset_low"]
    return {"event": t_x is not None, "t_s": t_x, "peak_C": float(lr["peak"]["T_C"]), "t_end_s": float(lr["t_end_s"]),
            "wall_s": time.time() - t0}


def run_section(test, draw, E, sec=None, t_end=IN15.T_END):
    """The reactive cross-section at a draw with E J delivered: the event is C8, its mean at 255.68 C, within t_end."""
    p = properties(draw)
    t0 = time.time()
    sec = section(draw) if sec is None else sec
    t1f = history(test, p["h_c"])[0]
    r = sec.run(t1f, [_pulse(E)] if E > 0 else [], t_end, dt_early=XS.DT_EARLY, dt_late=XS.DT_LATE,
                t_switch=XS.T_SWITCH, kin=kinetics(draw["kin"]), stop_mean=IN15.T_LEVEL, shift_K=0.0, sei0=None)
    return {"event": r["t_c8_s"] is not None, "t_s": r["t_c8_s"], "peak_C": float(r["peak_mean_C"]),
            "t_end_s": float(r["t_end_s"]), "wall_s": time.time() - t0}


def run_resolved(test, draw, E, t_end=IN15.T_END):
    """The resolved neighbour at a draw with E J delivered: the event is C8 within t_end (Stage 15's run, its lumped
    twin left out)."""
    p = properties(draw)
    t0 = time.time()
    model, share = resolved_model(draw)
    t1f = history(test, p["h_c"])[0]
    g_pos, g_neg = V.tabs(IN15.tests()[test]["connection"], V.G_TAB["central"])
    src = [M15.Source("delivery", _pulse(E), share)] if E > 0 else []
    r = M15.run_resolved15(model, t1f, g_pos, g_neg, kin=kinetics(draw["kin"]), t_amb=IN15.T_AMB, t_end=t_end,
                           stop_level=None, probes=dict(R15.PROBES), keep_series=False, max_facts=6, sources=src,
                           max_sub=R15.MAX_SUB, sei0=None, stop_mean=IN15.T_LEVEL, shift_K=0.0, accounts_dt=None,
                           rxn_mark_J=IN15.HALF_RXN_J)
    sm = r["stop_mean"]
    return {"event": sm is not None, "t_s": sm["t_s"] if sm else None, "peak_C": float(r["peak"]["Tmean_C"]),
            "t_end_s": float(r["t_end_s"]), "energy_residual_rel": float(r["energy_residual_rel"]),
            "wall_s": time.time() - t0}


# ------------------------------------------------------------------------------------------------ A2's search
def search(run_at, E0=E0_J):
    """A2's rule (`stage15_reduced.estar`) over a function run_at(E) -> {"event", "t_s", "peak_C"}; E is the search's
    energy, unrounded, and run_at makes the run at that energy as it sees fit (here, rounded to the microjoule)."""
    E = float(E0)
    lo = hi = None
    runs = []

    def one(e):
        r = run_at(e)
        runs.append({"E_J": e, "event": bool(r["event"]), "t_s": r.get("t_s"), "peak_C": r.get("peak_C"),
                     "wall_s": r.get("wall_s"), "from_record": bool(r.get("from_record", False))})
        return r

    try:
        for _ in range(MAX_RUNS):
            r = one(E)
            if r["event"]:
                hi = E if hi is None else min(hi, E)
            else:
                lo = E if lo is None else max(lo, E)
            if lo is not None and hi is not None:
                if hi - lo <= WIDTH * 0.5 * (lo + hi):
                    break
                E = 0.5 * (lo + hi)
            elif hi is None:
                E = E * FACTOR
                if E > E_MAX_J:
                    break
            else:
                E = E / FACTOR
                if E < E_MIN_J:
                    lo = 0.0
                    E = 0.0
                    r0 = one(0.0)
                    if r0["event"]:
                        hi, lo = 0.0, 0.0
                    break
    except Exception as e:                                  # a run that breaks: recorded, never dropped
        return {"status": "failed", "failed_at_J": E, "error": "%r\n%s" % (e, traceback.format_exc()),
                "lo_J": lo, "hi_J": hi, "E_J": None, "runs": runs, "n_runs": len(runs)}
    if hi is None:
        status = "above"
    elif hi == 0.0 and lo == 0.0:
        status = "zero"
    else:
        status = "bracket"
    E_star = None if (lo is None or hi is None) else 0.5 * (lo + hi)
    return {"status": status, "lo_J": lo, "hi_J": hi, "E_J": E_star, "runs": runs, "n_runs": len(runs)}


# ------------------------------------------------------------------------------------------------ the draws
def _draw(ae, sep, cat, U, i):
    """Draw i: its three kinetic columns, and four uniforms mapped to k_r, k_z and c_roll uniform in D27's ranges and
    h_c uniform in its logarithm over D36's range."""
    d = {"kin": (int(ae[i]), int(sep[i]), int(cat[i]))}
    for j, k in enumerate(("k_r", "k_z", "c_roll")):
        lo, hi = RANGES[k]
        d[k] = float(lo + (hi - lo) * U[i, j])
    lh0, lh1 = math.log(H_C_RANGE[0]), math.log(H_C_RANGE[1])
    d["h_c"] = float(math.exp(lh0 + (lh1 - lh0) * U[i, 3]))
    return d


def new_draws(n, seed_k=SEED_NEW, seed=SEED):
    """Part B item 2's population of new draws (brief: new draws from the same generator with a new seed, recorded):
    the kinetic columns by Stage 3's generator with seed_k, and the roll and the contact from a third stream of this
    stage's seed, mapped as Part A's are."""
    ae, sep, cat = S3.draw_indices(n, seed_k)
    U = np.random.default_rng([seed, 2]).random((n, 4))
    return [_draw(ae, sep, cat, U, i) for i in range(n)]


def pool_draw(D, j):
    """Position j of Part A's pool, the 2n draws of A and B: A's draws first, then B's."""
    n = len(D["A"])
    return D["A"][j] if j < n else D["B"][j - n]


def part_c_random(n, seed=SEED, k=N_PART_C):
    """Part C's draws taken at random from A and B: k pool positions without replacement, by a fourth stream."""
    return [int(x) for x in np.random.default_rng([seed, 3]).choice(2 * n, k, replace=False)]


# ------------------------------------------------------------------------------------------------ Part A's design
def design(n, seed=SEED, n_max=N_MAX):
    """The five samples of n draws (A, B, and A with K, then R, then C taken from B), generated for n_max so that a
    smaller n is a prefix. K: Stage 3's generator (`stage3_draws.draw_indices`) with this stage's seed, 2 n_max joint
    draws, the first n_max to A and the rest to B. R and C: a second stream from the same seed
    (numpy.random.default_rng([seed, 1])), four uniforms per draw: k_r, k_z, c_roll in D27's ranges, and h_c uniform
    in its logarithm over D36's range."""
    if n > n_max:
        raise ValueError("n > n_max")
    ae, sep, cat = S3.draw_indices(2 * n_max, seed)
    U = np.random.default_rng([seed, 1]).random((2 * n_max, 4))
    A = [_draw(ae, sep, cat, U, i) for i in range(n)]
    B = [_draw(ae, sep, cat, U, n_max + i) for i in range(n)]
    out = {"A": A, "B": B, "seed": seed, "n": n, "n_max": n_max}
    for g, keys in GROUPS.items():
        out["A" + g] = [dict(a, **{k: b[k] for k in keys}) for a, b in zip(A, B)]
    return out


# ------------------------------------------------------------------------------------------------ records and searches
def machine():
    cpu = ""
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {"host": socket.gethostname(), "cpu": cpu, "cores": os.cpu_count(), "python": platform.python_version()}


class RunLog:
    """Every run of every model, one JSON line each, appended by one worker to its own file and read back by all, so
    that a search stopped part way resumes from its last recorded run."""

    def __init__(self, directory, worker):
        self.dir = directory
        os.makedirs(directory, exist_ok=True)
        self.path = os.path.join(directory, "runs_w%s.jsonl" % worker)
        self.worker = str(worker)
        self.done = {}
        self.reload()

    def reload(self):
        for fn in sorted(os.listdir(self.dir)):
            if fn.startswith("runs_w") and fn.endswith(".jsonl"):
                for line in open(os.path.join(self.dir, fn)):
                    line = line.strip()
                    if line:
                        try:
                            r = json.loads(line)
                        except ValueError:
                            continue                      # a line cut short by a stopped worker
                        self.done[(r["model"], r["test"], r["draw_key"], r["E_run_J"])] = r

    def get(self, model, test, dk, E):
        return self.done.get((model, test, dk, E))

    def add(self, rec):
        self.done[(rec["model"], rec["test"], rec["draw_key"], rec["E_run_J"])] = rec
        with open(self.path, "a") as fh:
            fh.write(json.dumps(rec, default=float) + "\n")
            fh.flush()
            os.fsync(fh.fileno())


RUNNERS = {"lumped": run_lumped, "section": run_section, "resolved": run_resolved}


def threshold(model, test, draw, log=None, label=None):
    """One threshold by A2's rule for one model, test and draw, each run read from the log where it was made before."""
    dk = draw_key(draw)
    sec = [None]
    host = machine()

    def run_at(E):
        e = round(float(E), 6)
        if log is not None:
            rec = log.get(model, test, dk, e)
            if rec is not None:
                return dict(rec["out"], from_record=True)
        if model == "section":
            if sec[0] is None:
                sec[0] = section(draw)
            out = run_section(test, draw, e, sec[0])
        else:
            out = RUNNERS[model](test, draw, e)
        if log is not None:
            log.add({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label, "E_search_J": E,
                     "E_run_J": e, "out": out, "worker": log.worker, "machine": host,
                     "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        return out

    t0 = time.time()
    res = search(run_at)
    res.update({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label,
                "wall_s_this_call": time.time() - t0,
                "wall_s_of_runs": float(sum(r["wall_s"] or 0.0 for r in res["runs"]))})
    return res


# ------------------------------------------------------------------------------------------------ runs made ahead (D210)
class _Asks(BaseException):
    """Stops A2's rule at the first energy whose outcome is not known. A BaseException, so that the search's handler of
    a run that raises does not take it for a failed run."""

    def __init__(self, E):
        self.E = E


class _Failed:
    """A run that raised: its exception, raised again wherever the rule asks for that run."""

    def __init__(self, exc):
        self.exc = exc


def _asks_next(known, supposed=None):
    """The run A2's rule asks for next, as (E as the search has it, E rounded as the run is made), given the outputs of
    the runs made (rounded energy -> output, or _Failed) and, for others, an outcome supposed (rounded energy -> event);
    None once the search ends. The rule is `search` itself, so every energy is the one it would ask for."""
    supposed = supposed or {}

    def run_at(E):
        e = round(float(E), 6)
        if e in known:
            if isinstance(known[e], _Failed):
                raise known[e].exc
            return known[e]
        if e in supposed:
            return {"event": supposed[e], "t_s": None, "peak_C": None}
        raise _Asks(E)

    try:
        search(run_at)
    except _Asks as a:
        return a.E, round(float(a.E), 6)
    return None


_AHEAD_SEC = {}


def _ahead_run(model, test, draw, e):
    """One run for `threshold_ahead`, in a worker of its pool: the run `threshold` makes, the cross-section built once
    for a draw in each worker. Returns the output and the time the run ended."""
    if model == "section":
        dk = draw_key(draw)
        if dk not in _AHEAD_SEC:
            _AHEAD_SEC.clear()
            _AHEAD_SEC[dk] = section(draw)
        out = run_section(test, draw, e, _AHEAD_SEC[dk])
    else:
        out = RUNNERS[model](test, draw, e)
    return out, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _record_unused(path, base, e, fut):
    """A run made ahead and never asked for, recorded apart from the run log when it ends."""
    if fut.cancelled():
        return                                               # cancelled before it began: no run was made
    rec = dict(base, E_run_J=e, asked=False)
    try:
        out, fin = fut.result()
        rec.update(out=out, finished_utc=fin)
    except BaseException as exc:                            # it raised
        rec.update(error=repr(exc), finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    with open(path, "a") as fh:
        fh.write(json.dumps(rec, default=float) + "\n")
        fh.flush()


def threshold_ahead(model, test, draw, log, label, pool, unused_path):
    """The search `threshold` makes, with runs made ahead of their turn (D210). While the run A2's rule asks for is
    made, the runs it could ask for next, under either outcome of that run, are made in other workers of `pool`. The
    rule decides every energy from the outputs of the runs before it, and a run's output depends on its model, test,
    draw and energy alone, so the search and every run it asks for are `threshold`'s: each run asked for is recorded in
    the log as `threshold` records it, with "ahead" true where it was begun before it was asked for, a run in the log
    before the call is read and marked as read, and a run made ahead and never asked for is recorded in `unused_path`
    alone, apart from the log and the search."""
    dk = draw_key(draw)
    host = machine()
    known, read, running = {}, set(), {}           # rounded energy -> output; read from the log; -> (future, asked)
    t0 = time.time()

    def begin(e, asked):
        if e not in known and e not in running and log.get(model, test, dk, e) is None:
            running[e] = (pool.submit(_ahead_run, model, test, draw, e), asked)

    while True:
        nxt = _asks_next(known)
        if nxt is None:
            break
        E1, e1 = nxt
        rec = log.get(model, test, dk, e1)
        if rec is not None:
            known[e1] = dict(rec["out"])
            read.add(e1)
            continue
        begin(e1, True)
        wanted = {e1}
        for event in (True, False):
            n2 = _asks_next(known, {e1: event})
            if n2 is not None:
                begin(n2[1], False)
                wanted.add(n2[1])
        for e in [e for e in running if e not in wanted]:     # made ahead on a path the search has left
            if running[e][0].cancel():                         # and not yet begun: never made
                del running[e]
        fut, asked = running.pop(e1)
        try:
            out, fin = fut.result()
        except Exception as exc:                             # the run raised: the search ends there as failed
            known[e1] = _Failed(exc)
            continue
        known[e1] = out
        log.add({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label, "E_search_J": E1,
                 "E_run_J": e1, "out": out, "worker": log.worker, "machine": host, "finished_utc": fin,
                 "ahead": not asked})

    def run_at(E):
        e = round(float(E), 6)
        if isinstance(known[e], _Failed):
            raise known[e].exc
        return dict(known[e], from_record=True) if e in read else known[e]

    res = search(run_at)
    base = {"model": model, "test": test, "draw_key": dk, "label": label, "machine": host}
    for e, (fut, _asked) in running.items():
        fut.add_done_callback(lambda f, e=e: _record_unused(unused_path, base, e, f))
    res.update({"model": model, "test": test, "draw_key": dk, "draw": draw, "label": label,
                "wall_s_this_call": time.time() - t0,
                "wall_s_of_runs": float(sum(r["wall_s"] or 0.0 for r in res["runs"]))})
    return res
