"""Stage 18 tests (Brief 37, Part A0), run before the predictions: the one search that returns a test's threshold and
need at a draw (src/stage18_search.py), the estimator of the delivered heat's distribution over tests
(src/stage18_fit.py), and Part D's two cheap models (src/stage18_cheap.py), on cases whose answers are worked out by
hand. Each test says in its docstring which defect it is there to catch; src/stage18_mutations.py makes each of those
defects in a copy of the code and records that the test fails.

Run: python3 src/test_stage18.py   (or with pytest)
"""
import json
import math
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage17_models as MD             # noqa: E402
import stage15_inputs as IN15           # noqa: E402
import stage18_search as SR             # noqa: E402
import stage17_run as RUN17              # noqa: E402
import stage18_run as RUN               # noqa: E402

RES_DIR = os.path.join(os.path.dirname(HERE), "results")
PASSED = []


def ok(name):
    PASSED.append(name)
    print("ok", name, flush=True)


# ------------------------------------------------------------------------------------------------ the search (A0.3)
E_E_PT4 = 124184.3            # the fitted ejected energy of M50_PT_Exp4, J (the tests' table), for the need's width


def _line(E_thr=7060.0, t_thr=300.0, t_8000=100.0):
    """A made-up neighbour: the event at and above E_thr, its time falling in a straight line from t_thr at E_thr to
    t_8000 at 8,000 J, and as 1/E above 8,000 J. Counts its runs."""
    calls = []

    def run_at(E):
        calls.append(E)
        if E < E_thr:
            return {"event": False, "t_s": None, "peak_C": 200.0, "wall_s": 1.0}
        if E <= 8000.0:
            t = t_8000 + (t_thr - t_8000) * (8000.0 - E) / (8000.0 - E_thr)
        else:
            t = t_8000 * 8000.0 / E
        return {"event": True, "t_s": t, "peak_C": 255.68, "wall_s": 1.0}
    run_at.calls = calls
    return run_at


def test_search_class_of_a_run_at_and_beside_the_limit():
    """D190 (1): a run is early if its event comes no later than t_m + 10 s, and late if it comes later or not within
    900 s. With t_m = 272 s: an event at 282.0 s is early, at 282.01 s late, at 100 s early, and no event is late.
    Catches: the limit taken as t_m, or as strictly before t_m + 10 s; a run with no event taken as early."""
    assert SR.klass({"event": True, "t_s": 282.0}, 272.0) == "early"
    assert SR.klass({"event": True, "t_s": 282.01}, 272.0) == "late"
    assert SR.klass({"event": True, "t_s": 100.0}, 272.0) == "early"
    assert SR.klass({"event": True, "t_s": 272.0 + 9.99}, 272.0) == "early"
    assert SR.klass({"event": False, "t_s": None}, 272.0) == "late"
    assert SR.klass({"event": False, "t_s": 100.0}, 272.0) == "late"
    ok("the class of a run at and beside t_m + 10 s")


def test_search_threshold_part_is_a2s_rule_and_a_test_that_did_not_propagate_adds_no_run():
    """The threshold of the one search is A2's rule itself (`stage17_models.search`): on the made-up neighbour with its
    event from 7,060 J, the eight energies 8000, 5333.33, 6666.67, 7333.33, 7000, 7166.67, 7083.33, 7041.67 in that
    order, the bracket (7041.67, 7083.33] and its midpoint 7062.5 J. A test that did not propagate (no measured time)
    has no need and makes no further run. Catches: a search with its own steps for the threshold, a need looked for in
    a test that did not propagate, the threshold's record changed by the need's runs."""
    f = _line()
    ref = MD.search(_line())
    r = SR.search(f, t_m=None, E_e=None)
    want = [8000.0, 16000.0 / 3, 20000.0 / 3, 22000.0 / 3, 7000.0, 21500.0 / 3, 21250.0 / 3, 21125.0 / 3]
    assert [round(e, 6) for e in f.calls] == [round(e, 6) for e in want], f.calls
    assert r["need"] is None and r["n_runs"] == 8 and len(r["runs"]) == 8, r
    t = r["threshold"]
    assert (t["status"], t["lo_J"], t["hi_J"], t["E_J"], t["n_runs"]) == (
        ref["status"], ref["lo_J"], ref["hi_J"], ref["E_J"], 8), t
    assert abs(t["lo_J"] - 7041.666667) < 1e-5 and abs(t["hi_J"] - 7083.333333) < 1e-5 and abs(t["E_J"] - 7062.5) < 1e-9
    ok("the threshold of the one search is A2's rule, and a test that did not propagate adds no run")


def test_search_need_already_closed_by_the_thresholds_runs():
    """Sharing the runs. With t_m = 272 s the limit is 282 s. The threshold's eight runs on the made-up neighbour
    (300 s at 7,060 J falling to 100 s at 8,000 J) give events at 8000 (100 s, early), 7333.33 (241.8 s, early),
    7166.67 (277.3 s, early) and 7083.33 J (295.0 s, late); the need's bracket is (the highest late energy below every
    early one, the lowest early energy] = (7083.33, 7166.67], 83.3 J wide, within 0.00125 E_e = 155.2 J, so no run is
    added. The energy whose event comes at 282 s exactly, 7144.6 J, lies in it. The lower end runs away, so the need
    is not the threshold. Catches: runs of the threshold not shared, a need closed to the threshold's width instead of
    D190's, the bracket's ends taken from the threshold's bracket."""
    f = _line()
    r = SR.search(f, t_m=272.0, E_e=E_E_PT4)
    n = r["need"]
    assert r["n_runs"] == 8 and len(f.calls) == 8 and n["n_added"] == 0, (r["n_runs"], n)
    assert n["status"] == "bracket" and abs(n["lo_J"] - 21250.0 / 3) < 1e-9 and abs(n["hi_J"] - 21500.0 / 3) < 1e-9, n
    assert n["lo_J"] < 7144.6 <= n["hi_J"] and abs(n["E_J"] - 0.5 * (n["lo_J"] + n["hi_J"])) < 1e-9, n
    assert n["at_threshold"] is False and n["lo_runs_away"] is True, n
    assert abs(n["t_hi_s"] - (100.0 + 200.0 * (8000.0 - 21500.0 / 3) / 940.0)) < 1e-9, n
    assert abs(n["t_lo_s"] - (100.0 + 200.0 * (8000.0 - 21250.0 / 3) / 940.0)) < 1e-9, n
    assert abs(n["width_limit_J"] - 0.00125 * E_E_PT4) < 1e-9, n
    ok("a need already closed by the threshold's runs adds none")


def test_search_need_closed_by_halving_between_late_and_early():
    """With t_m = 150 s the limit is 160 s, which the made-up neighbour meets at 7,718 J. After the threshold's runs
    the highest late run below every early one is 7333.33 J (241.8 s) and the lowest early run 8000 J (100 s): 666.7 J
    wide. The bracket's midpoint is run until it is at most 155.2 J wide: 7666.67 (170.9 s, late), 7833.33 (135.5 s,
    early), 7750 (153.2 s, early), ending (7666.67, 7750], 83.3 J wide, three runs added. Catches: the geometric
    midpoint, a step of the threshold's factor where both ends exist, stopping one run early (166.7 J) or going on
    past the width, an end moved the wrong way."""
    f = _line()
    r = SR.search(f, t_m=150.0, E_e=E_E_PT4)
    n = r["need"]
    assert [round(e, 6) for e in f.calls[8:]] == [round(e, 6) for e in (23000.0 / 3, 23500.0 / 3, 7750.0)], f.calls[8:]
    assert n["status"] == "bracket" and n["n_added"] == 3 and r["n_runs"] == 11, n
    assert abs(n["lo_J"] - 23000.0 / 3) < 1e-9 and abs(n["hi_J"] - 7750.0) < 1e-9, n
    assert n["lo_J"] < 7718.0 <= n["hi_J"] and n["at_threshold"] is False and n["lo_runs_away"] is True, n
    assert r["threshold"]["n_runs"] == 8 and abs(r["threshold"]["E_J"] - 7062.5) < 1e-9, r["threshold"]
    ok("a need closed by halving between the highest late and the lowest early run")


def test_search_need_at_the_threshold():
    """Where no energy reproduces the time, the need is the threshold's bracket (the brief; step 16, D191 (3)). With
    t_m = 300 s every run that runs away on the made-up neighbour is early (its latest event comes at 300 s, the limit
    is 310 s), so the lowest early run is the threshold's upper end, 7083.33 J, the highest late run below it the
    threshold's lower end, 7041.67 J, which does not run away: the need's bracket is the threshold's, and no run is
    added although E_e is set so small that D190's width (0.00125 x 8,000 = 10 J) is narrower than the bracket.
    Catches: a need at the threshold narrowed past A2's width (which would move the threshold's own bracket), the flag
    not set, the lower end said to run away."""
    f = _line()
    r = SR.search(f, t_m=300.0, E_e=8000.0)
    n, t = r["need"], r["threshold"]
    assert n["status"] == "bracket" and n["at_threshold"] is True and n["lo_runs_away"] is False, n
    assert n["n_added"] == 0 and r["n_runs"] == 8 and len(f.calls) == 8, (n, r["n_runs"])
    assert (n["lo_J"], n["hi_J"], n["E_J"]) == (t["lo_J"], t["hi_J"], t["E_J"]), (n, t)
    ok("a need at the threshold is the threshold's bracket, with no run added")


def test_search_need_with_no_early_run_steps_up_by_the_factor():
    """A neighbour that runs away from 9,000 J at 900 s (9,000/E)^2. With t_m = 147 s the limit, 157 s, is met at
    9,000 sqrt(900/157) = 21,548.5 J. The threshold's eight runs (8000, 12000, 10000, 9000, 8500, 8750, 8875, 8937.5)
    hold no early run (12,000 J runs away at 506 s), so the energy is multiplied by A2's factor from the highest run:
    18,000 (225 s, late), 27,000 (100 s, early); then the midpoint is run until the bracket is at most 0.00125 E_e =
    159.0 J wide (E_e = 127,198.7 J): 9,000 J halved six times is 140.6 J, so eight runs are added in all. Catches:
    the step up taken from the threshold instead of the highest run, a late run taken for the upper end, the count of
    halvings."""
    calls = []

    def f(E):
        calls.append(E)
        if E < 9000.0:
            return {"event": False, "t_s": None, "peak_C": 200.0, "wall_s": 1.0}
        return {"event": True, "t_s": 900.0 * (9000.0 / E) ** 2, "peak_C": 255.68, "wall_s": 1.0}

    r = SR.search(f, t_m=147.0, E_e=127198.7)
    n = r["need"]
    assert [round(e, 6) for e in calls[:8]] == [8000.0, 12000.0, 10000.0, 9000.0, 8500.0, 8750.0, 8875.0, 8937.5], calls
    assert calls[8:10] == [18000.0, 27000.0] and calls[10] == 22500.0, calls[8:]
    assert n["status"] == "bracket" and n["n_added"] == 8 and r["n_runs"] == 16, n
    assert n["lo_J"] < 21548.5 <= n["hi_J"] and abs((n["hi_J"] - n["lo_J"]) - 9000.0 / 64) < 1e-9, n
    assert n["at_threshold"] is False and n["lo_runs_away"] is True, n
    ok("a need with no early run among the threshold's steps up by A2's factor, then halves")


def test_search_need_ends_above_not_monotone_and_zero():
    """The need's other ends. (1) A neighbour whose event always comes at 800 s: no run is early at any energy, the
    energy passes A2's ceiling of 1e6 J after eleven added runs (8,000 x 1.5^11 = 691,974 J is the last), and the need
    ends "above" with no bracket. (2) A late run above an early one (events at 7333.33 J late and 7166.67 J early):
    the search ends "not_monotone" with no bracket and no run added (D190 (1)). (3) An event by the time at every
    energy and with no delivery: the threshold is "zero" and so is the need, which no energy brackets. (4) An event
    with no delivery that comes late (700 s), earlier with more: the threshold is "zero" and the need has a bracket
    like any other. Catches: a need with no upper end reported as a value, a contradiction in the runs closed over as
    a bracket, the zero case entered as a bracket at 0 J."""
    calls = []

    def always_late(E):
        calls.append(E)
        return {"event": E >= 5000.0, "t_s": 800.0 if E >= 5000.0 else None, "peak_C": 255.68, "wall_s": 1.0}

    r = SR.search(always_late, t_m=272.0, E_e=E_E_PT4)
    n = r["need"]
    assert n["status"] == "above" and n["lo_J"] is not None and n["hi_J"] is None and n["E_J"] is None, n
    assert n["n_added"] == 11 and abs(calls[-1] - 8000.0 * 1.5 ** 11) < 1e-6, (n, calls[-1])
    assert r["threshold"]["status"] == "bracket", r["threshold"]

    def crooked(E):
        if E < 7060.0:
            return {"event": False, "t_s": None, "peak_C": 200.0, "wall_s": 1.0}
        early = E >= 7900.0 or 7100.0 <= E < 7200.0
        return {"event": True, "t_s": 100.0 if early else 400.0, "peak_C": 255.68, "wall_s": 1.0}

    r = SR.search(crooked, t_m=272.0, E_e=E_E_PT4)
    n = r["need"]
    assert n["status"] == "not_monotone" and n["lo_J"] is None and n["hi_J"] is None and n["n_added"] == 0, n
    assert r["threshold"]["status"] == "bracket" and r["n_runs"] == 8, r["threshold"]

    r = SR.search(lambda E: {"event": True, "t_s": 50.0, "peak_C": 300.0, "wall_s": 1.0}, t_m=272.0, E_e=E_E_PT4)
    assert r["threshold"]["status"] == "zero" and r["need"]["status"] == "zero", r
    assert r["need"]["n_added"] == 0 and r["need"]["lo_J"] is None and r["need"]["hi_J"] is None, r["need"]

    r = SR.search(lambda E: {"event": True, "t_s": 700.0 / (1.0 + E / 1000.0), "peak_C": 300.0, "wall_s": 1.0},
                  t_m=272.0, E_e=E_E_PT4)
    n = r["need"]                                   # 700/(1 + E/1000) = 282 s at E = 1482.3 J
    assert r["threshold"]["status"] == "zero" and n["status"] == "bracket", r
    assert n["lo_J"] < 1482.27 <= n["hi_J"] and n["hi_J"] - n["lo_J"] <= 0.00125 * E_E_PT4, n
    assert n["at_threshold"] is False and n["lo_runs_away"] is True, n
    ok("a need ending above, not monotone and zero")


def test_search_failed_runs_are_recorded_in_either_part():
    """A run that raises ends its part as "failed", recorded and never dropped. In the threshold: the threshold and
    the need are both "failed" and no run is added. In the need (here the first halving, at 7,666.67 J, raises): the
    threshold's bracket stands, the need is "failed" with the energy and the error, and the runs before it are kept.
    Catches: a failure in the need's runs losing the threshold, a failed threshold followed by need runs, the error
    not recorded."""
    def boom(E):
        if E > 9000.0:
            raise FloatingPointError("integration broke")
        return {"event": False, "t_s": None, "peak_C": 100.0, "wall_s": 1.0}

    r = SR.search(boom, t_m=272.0, E_e=E_E_PT4)
    assert r["threshold"]["status"] == "failed" and r["need"]["status"] == "failed", r
    assert r["n_runs"] == 1 and r["need"]["n_added"] == 0 and "integration broke" in r["threshold"]["error"], r

    inner = _line()

    def boom2(E):
        if abs(E - 23000.0 / 3) < 1e-6:
            raise FloatingPointError("integration broke at the need")
        return inner(E)

    r = SR.search(boom2, t_m=150.0, E_e=E_E_PT4)
    n, t = r["need"], r["threshold"]
    assert t["status"] == "bracket" and abs(t["E_J"] - 7062.5) < 1e-9, t
    assert n["status"] == "failed" and abs(n["failed_at_J"] - 23000.0 / 3) < 1e-6, n
    assert "integration broke at the need" in n["error"] and r["n_runs"] == 8 and n["n_added"] == 0, n
    assert n["lo_J"] is None and n["hi_J"] is None and n["E_J"] is None, n
    ok("a failed run is recorded in the threshold and in the need")


def test_search_known_runs_are_read_not_made():
    """Runs already in a record are read, not made: with the threshold's eight runs given as known (energy rounded to
    the microjoule -> outcome), the one search calls the model only for the need's added runs, and marks the runs it
    read. Here t_m = 150 s: three runs are made (7666.67, 7833.33, 7750) and eight read. Catches: a recorded run made
    again, a run read from the record under another energy, the mark left off."""
    f = _line()
    first = SR.search(_line(), t_m=None, E_e=None)
    known = {round(x["E_J"], 6): {"event": x["event"], "t_s": x["t_s"], "peak_C": x["peak_C"], "wall_s": 9.0}
             for x in first["runs"]}
    r = SR.search(SR.with_known(f, known), t_m=150.0, E_e=E_E_PT4)
    assert [round(e, 6) for e in f.calls] == [round(e, 6) for e in (23000.0 / 3, 23500.0 / 3, 7750.0)], f.calls
    assert [x["from_record"] for x in r["runs"]] == [True] * 8 + [False] * 3, r["runs"]
    assert r["need"]["n_added"] == 3 and abs(r["need"]["hi_J"] - 7750.0) < 1e-9, r["need"]
    ok("runs already in a record are read, not made")


# ------------------------------------------------------------------------------------------------ the joint draws
def test_design_joint_draws_from_the_records_and_new_contacts():
    """A joint draw is one K and one R for all sixteen tests and one C for each test (the brief). Joint draw i takes
    K and R from row i of Stage 17's sample A as its records hold it; M50_PT_Exp4 takes that row's own contact and
    M50_ST_Exp3 the contact of row i of sample AC (sample B's), so that both thresholds are in Stage 17's records; the
    other fourteen tests take contacts from a new stream, numpy.random.default_rng([20261212, 1]).random((250, 14)),
    column j for the j-th of those tests in the table's order, uniform in the logarithm between 200 and 3,700
    W/(m2 K). A smaller n is a prefix. By hand for joint draw 0: K = (35, 72, 469), k_r = 1.2692704720646484, the
    contact of M50_PT_Exp4 1163.7231166635438. Catches: K or R differing between tests of one joint draw, the two
    recorded tests given a contact that is not in the records, two tests sharing a contact, a contact outside D36's
    range or uniform in the conductance, a design that changes with n."""
    D = RUN.design(250)
    assert D["n"] == 250 and len(D["draws"]) == 250 and D["seed"] == 20261212, (D["n"], D["seed"])
    thr = RUN17.thresholds("a")
    others = [t for t in IN15.TEST_ORDER if t not in MD.TESTS]
    assert D["new_contact_tests"] == others and len(others) == 14, D["new_contact_tests"]
    U = np.random.default_rng([20261212, 1]).random((250, 14))
    l0, l1 = math.log(200.0), math.log(3700.0)
    for i in (0, 1, 17, 249):
        d = D["draws"][i]
        a = thr[("section", "M50_PT_Exp4", "A", i)]["draw"]
        ac = thr[("section", "M50_ST_Exp3", "AC", i)]["draw"]
        b = thr[("section", "M50_ST_Exp3", "B", i)]["draw"]
        assert list(d["kin"]) == list(a["kin"]) == list(ac["kin"]), (i, d["kin"])
        assert all(d[k] == a[k] == ac[k] for k in ("k_r", "k_z", "c_roll")), (i, d)
        assert d["h_c"]["M50_PT_Exp4"] == a["h_c"] and d["h_c"]["M50_ST_Exp3"] == ac["h_c"] == b["h_c"], (i, d["h_c"])
        assert sorted(d["h_c"]) == sorted(IN15.TEST_ORDER) and len(set(d["h_c"].values())) == 16, (i, d["h_c"])
        for j, t in enumerate(others):
            assert d["h_c"][t] == math.exp(l0 + (l1 - l0) * U[i, j]), (i, t)
            assert 200.0 <= d["h_c"][t] <= 3700.0, (i, t, d["h_c"][t])
        for t in IN15.TEST_ORDER:
            dr = RUN.draw_of(D, i, t)
            assert sorted(dr) == ["c_roll", "h_c", "k_r", "k_z", "kin"] and dr["h_c"] == d["h_c"][t], dr
        assert MD.draw_key(RUN.draw_of(D, i, "M50_PT_Exp4")) == thr[("section", "M50_PT_Exp4", "A", i)]["draw_key"]
        assert MD.draw_key(RUN.draw_of(D, i, "M50_ST_Exp3")) == thr[("section", "M50_ST_Exp3", "AC", i)]["draw_key"]
    d0 = D["draws"][0]
    assert list(d0["kin"]) == [35, 72, 469] and d0["k_r"] == 1.2692704720646484, d0
    assert d0["h_c"]["M50_PT_Exp4"] == 1163.7231166635438, d0["h_c"]
    # uniform in the logarithm: the mean of ln h_c over the 3,500 new contacts is near the middle of the range
    ln = np.log([D["draws"][i]["h_c"][t] for i in range(250) for t in others])
    assert abs(ln.mean() - 0.5 * (l0 + l1)) < 4 * (l1 - l0) / math.sqrt(12 * ln.size), ln.mean()
    assert RUN.design(50)["draws"] == D["draws"][:50]
    try:
        RUN.design(251)
    except ValueError:
        pass
    else:
        raise AssertionError("a design beyond the 250 rows of sample A was made")
    ok("the joint draws: K and R of sample A, two contacts from the records, fourteen new ones")


def test_design_file_round_trip_is_exact():
    """The laptop takes the draws from the design file as written, not from its own generator, because its exp()
    differs in the last bit for some contacts (D207 (2)). Written to JSON and read back, every number of the design
    is the same double. Catches: a design written rounded, or rebuilt on the machine that runs it."""
    D = RUN.design(100)
    tmp = tempfile.mkdtemp(prefix="s18design_")
    path = os.path.join(tmp, "design.json")
    RUN.write_design(D, path)
    E = RUN.read_design(path)
    assert E["draws"] == json.loads(json.dumps(D["draws"])), "the design changed on its way through the file"
    for i in (0, 99):
        for t in IN15.TEST_ORDER:
            a, b = RUN.draw_of(D, i, t), RUN.draw_of(E, i, t)
            assert MD.draw_key(a) == MD.draw_key(b) and a["h_c"] == b["h_c"], (i, t)
    ok("the design file gives back every draw exactly")


def test_known_runs_of_a_stage17_record_replay_its_threshold():
    """Stage 17's record of a search holds its runs as [energy, event, time of C8, peak, wall, read-from-record]. Read
    as known runs, they make A2's rule end with the recorded status, bracket and number of runs without one call of
    the model; checked on the first twenty joint draws' records of both tests (sample A for M50_PT_Exp4, AC for
    M50_ST_Exp3). Catches: the record's columns read in the wrong order, energies not matched after rounding, a
    recorded run made again."""
    thr = RUN17.thresholds("a")

    def never(E):
        raise AssertionError("the model was called at %r J although the run is in the record" % E)

    for test, sample in (("M50_PT_Exp4", "A"), ("M50_ST_Exp3", "AC")):
        for i in range(20):
            rec = thr[("section", test, sample, i)]
            known = RUN.known_runs(rec)
            assert len(known) == rec["n_runs"] and all(set(v) >= {"event", "t_s", "peak_C"} for v in known.values())
            r = SR.search(SR.with_known(never, known), t_m=None, E_e=None)
            t = r["threshold"]
            assert (t["status"], t["lo_J"], t["hi_J"], t["E_J"], t["n_runs"]) == (
                rec["status"], rec["lo_J"], rec["hi_J"], rec["E_J"], rec["n_runs"]), (test, i, t)
            assert all(x["from_record"] for x in r["runs"]), (test, i)
    ok("the runs of a Stage 17 record replay its threshold without a run")


def _stand_in(test, draw, E, sec=None, t_end=900.0):
    """A stand-in for the cross-section's run: the made-up neighbour of the search's tests, its threshold moved by the
    draw's contact."""
    E_thr = 7060.0 + (draw["h_c"] - 2000.0)
    if E < E_thr:
        return {"event": False, "t_s": None, "peak_C": 200.0, "t_end_s": 900.0, "wall_s": 0.5}
    t = 100.0 + 200.0 * (8000.0 - E) / (8000.0 - E_thr) if E <= 8000.0 else 100.0 * 8000.0 / E
    return {"event": True, "t_s": t, "peak_C": 255.68, "t_end_s": t, "wall_s": 0.5}


def test_one_search_at_a_draw_records_every_run_and_resumes():
    """The one search for one test at one draw, on a stand-in for the cross-section: a test that propagated is
    searched with its own measured time and fitted ejected energy from the tests' table (M50_PP_Exp1: 152 s and
    158,634.8 J, so the limit is 162 s and the width 198.3 J), a test that did not gets no need; every run made is one
    line of the run log with the model, the test, the draw's key and the energy rounded to the microjoule; made
    again, the search reads every run from the log and makes none. Catches: the measured time or E_e of another test,
    a run not recorded or recorded twice, a restart that repeats runs, a need for a test that did not propagate."""
    saved = (MD.run_section, MD.section)
    tmp = tempfile.mkdtemp(prefix="s18one_")
    made = []
    try:
        MD.run_section = lambda test, draw, E, sec=None, t_end=900.0: (
            made.append((test, E)), _stand_in(test, draw, E, sec, t_end))[1]
        MD.section = lambda draw: "a section"
        draw = dict(MD.NOMINAL)
        log = MD.RunLog(tmp, 1)
        r = RUN.one("M50_PP_Exp1", draw, log=log, label="t")
        ref = SR.search(lambda E: _stand_in("M50_PP_Exp1", draw, E), t_m=152.0, E_e=IN15.e_e("M50_PP_Exp1"))
        assert abs(IN15.e_e("M50_PP_Exp1") - 158634.8) < 0.1 and r["t_m_s"] == 152.0 and r["propagated"] is True, r
        assert r["need"]["status"] == "bracket" and r["threshold"]["status"] == "bracket", r
        for k in ("lo_J", "hi_J", "E_J", "n_added", "at_threshold"):
            assert r["need"][k] == ref["need"][k], (k, r["need"], ref["need"])
        assert r["n_runs"] == ref["n_runs"] == len(made) and r["n_runs"] > 8, (r["n_runs"], len(made))
        assert r["test"] == "M50_PP_Exp1" and r["draw_key"] == MD.draw_key(draw) and r["model"] == "section", r
        lines = [json.loads(x) for x in open(os.path.join(tmp, "runs_w1.jsonl"))]
        assert len(lines) == r["n_runs"] and {x["model"] for x in lines} == {"section"}, len(lines)
        assert [x["E_run_J"] for x in lines] == [round(x["E_J"], 6) for x in r["runs"]], lines
        assert all(x["test"] == "M50_PP_Exp1" and x["draw_key"] == r["draw_key"] and x["label"] == "t" for x in lines)
        n = len(made)
        r2 = RUN.one("M50_PP_Exp1", draw, log=MD.RunLog(tmp, 2), label="t")
        assert len(made) == n and all(x["from_record"] for x in r2["runs"]), "a recorded run was made again"
        assert r2["need"]["lo_J"] == r["need"]["lo_J"] and r2["threshold"]["E_J"] == r["threshold"]["E_J"], r2
        assert r2["wall_s_of_runs_made"] == 0.0 and abs(r["wall_s_of_runs_made"] - 0.5 * n) < 1e-9, r2
        r3 = RUN.one("M50_PT_Exp1", draw, log=log, label="t")
        assert r3["need"] is None and r3["propagated"] is False and r3["t_m_s"] is None and r3["n_runs"] == 8, r3
    finally:
        MD.run_section, MD.section = saved
    ok("the one search at a draw records every run and resumes from the log")


def test_one_search_with_a_stage17_record_makes_only_the_needs_runs():
    """For the two tests whose thresholds are in Stage 17's records the search reads the threshold's runs from the
    record and makes only the runs the need adds. Stand-in records made by the stand-in model itself: with the
    threshold's eight runs known, M50_PT_Exp4 (272 s, limit 282 s) at a contact of 2,000 makes no run at all (the
    need is closed by the threshold's runs), and at a measured time shortened to 150 s makes three. Catches: the
    record's runs made again, the need's runs skipped because the threshold was read."""
    saved = (MD.run_section, MD.section, RUN.TABLE)
    made = []
    try:
        MD.run_section = lambda test, draw, E, sec=None, t_end=900.0: (
            made.append(E), _stand_in(test, draw, E, sec, t_end))[1]
        MD.section = lambda draw: "a section"
        draw = dict(MD.NOMINAL)
        first = SR.search(lambda E: _stand_in("M50_PT_Exp4", draw, E), t_m=None, E_e=None)
        rec = {"runs": [[x["E_J"], x["event"], x["t_s"], x["peak_C"], 40.0, False] for x in first["runs"]],
               "n_runs": 8}
        r = RUN.one("M50_PT_Exp4", draw, known=RUN.known_runs(rec))
        assert made == [] and r["need"]["status"] == "bracket" and r["need"]["n_added"] == 0, (made, r["need"])
        assert abs(r["need"]["lo_J"] - 21250.0 / 3) < 1e-9 and abs(r["need"]["hi_J"] - 21500.0 / 3) < 1e-9, r["need"]
        RUN.TABLE = {k: dict(v) for k, v in RUN.TABLE.items()}
        RUN.TABLE["M50_PT_Exp4"]["time_s"] = 150.0
        r = RUN.one("M50_PT_Exp4", draw, known=RUN.known_runs(rec))
        assert [round(e, 6) for e in made] == [round(e, 6) for e in (23000.0 / 3, 23500.0 / 3, 7750.0)], made
        assert r["need"]["n_added"] == 3 and r["n_runs"] == 11 and r["wall_s_of_runs_made"] == 1.5, r
    finally:
        MD.run_section, MD.section, RUN.TABLE = saved
    ok("with a Stage 17 record the search makes only the need's runs")


def test_units_in_order_of_joint_draw_and_stop_file():
    """Part A's units are (joint draw, test), all sixteen tests of joint draw 0, then of 1, and so on, in the table's
    order, so that a stop leaves completed joint draws first (the brief: stop at a completed joint draw, all sixteen
    tests of it); worker K of W takes the units at positions K - 1 modulo W; a worker stops before its next search
    once the stop file exists, and a second start makes no search again. On a stand-in model with a design of three
    joint draws. Catches: units ordered test by test, a unit left out or searched twice, a worker that ignores the
    stop file, a restart that repeats searches."""
    assert RUN.units(2) == [(i, t) for i in range(2) for t in IN15.TEST_ORDER]
    assert RUN.mine(RUN.units(2), 2, 3) == RUN.units(2)[1::3]
    saved = (MD.run_section, MD.section, RUN.RUNS, RUN.STOP, RUN.read_design)
    tmp = tempfile.mkdtemp(prefix="s18units_")
    try:
        MD.run_section = _stand_in
        MD.section = lambda draw: "a section"
        RUN.RUNS = tmp
        RUN.STOP = os.path.join(tmp, "STOP")
        D = RUN.design(3)
        RUN.read_design = lambda path=None: D
        open(RUN.STOP, "w").close()
        RUN.work_a(1, 2, n=3)
        assert RUN.searches("parta") == {}, "a worker made a search although the stop file exists"
        os.remove(RUN.STOP)
        RUN.work_a(1, 2, n=3)
        got = RUN.searches("parta")
        assert sorted(got) == sorted(RUN.mine(RUN.units(3), 1, 2)) and len(got) == 24, len(got)
        RUN.work_a(2, 2, n=3)
        RUN.work_a(1, 2, n=3)
        got = RUN.searches("parta")
        lines = RUN17.read_lines(os.path.join(tmp, "parta", "srch_w*.jsonl"))
        assert sorted(got) == sorted(RUN.units(3)) and len(lines) == 48, (len(got), len(lines))
        rec = got[(1, "M50_PP_Exp1")]
        assert rec["i"] == 1 and rec["test"] == "M50_PP_Exp1" and rec["draw"] == RUN.draw_of(D, 1, "M50_PP_Exp1"), rec
        assert rec["threshold"]["status"] == "bracket" and rec["need"]["status"] == "bracket", rec
        assert isinstance(rec["runs"][0], list) and len(rec["runs"][0]) == 6, rec["runs"][0]
        assert got[(1, "M50_PT_Exp1")]["need"] is None
        # the two recorded tests read Stage 17's runs: their threshold's runs are marked as read
        pt = got[(0, "M50_PT_Exp4")]
        assert all(x[5] for x in pt["runs"][:pt["threshold"]["n_runs"]]), pt["runs"]
    finally:
        MD.run_section, MD.section, RUN.RUNS, RUN.STOP, RUN.read_design = saved
    ok("Part A's units in the order of joint draws, the partition, the stop file and the restart")


# ------------------------------------------------------------------------------------------------ the fit (A0.2)
import stage18_fit as FIT               # noqa: E402

CHI2_95 = 3.841458820694124             # the 95 % point of chi-square with one degree of freedom
EXACT = [math.exp(8.0), math.exp(9.0), math.exp(10.0), math.exp(11.0)]     # ln D = 8, 9, 10, 11


def _narrow(values, rel=1e-7):
    """Brackets so narrow about each value that the fit is the fit to the values themselves."""
    return [v * (1.0 - rel) for v in values], [v * (1.0 + rel) for v in values]


def test_fit_probability_of_an_observation_by_hand():
    """The probability a log-normal D gives to an observation, by hand: with mu = 0 and sigma = 1 a bracket
    (e^-1, e^1] holds 0.682689492137, an upper bound at e^0.5 holds 0.691462461274 and a lower bound at e^1 holds
    0.158655253931; with mu = 1 and sigma = 2 the bracket (e^-1, e^3] holds the first number again. The
    log-likelihood is the sum of the logarithms. Catches: the energies taken without their logarithm, mu not
    subtracted or sigma not divided by, an upper bound read as a lower one, a product in place of a sum."""
    e = math.e
    lp = FIT.log_prob(0.0, 1.0, [1 / e, 0.0, e], [e, e ** 0.5, math.inf])
    want = [0.682689492137086, 0.691462461274013, 0.158655253931457]
    assert np.allclose(np.exp(lp), want, rtol=0, atol=1e-12), np.exp(lp)
    assert abs(math.exp(FIT.log_prob(1.0, 2.0, [1 / e], [e ** 3])[0]) - want[0]) < 1e-12
    ll = FIT.loglik(0.0, 1.0, [1 / e, 0.0, e], [e, e ** 0.5, math.inf])
    assert abs(ll - sum(math.log(w) for w in want)) < 1e-12, ll
    ok("the probability of a bracket, an upper bound and a lower bound by hand")


def test_fit_probability_keeps_its_digits_in_either_tail():
    """A bracket ten standard deviations out, (e^10, e^10.001] at mu = 0 and sigma = 1, holds
    0.5 (erfc(10/sqrt 2) - erfc(10.001/sqrt 2)), about 7.6e-26, and its mirror image below holds the same; the
    difference of two distribution functions gives exactly 0 above, and so minus infinity. A bracket that far out
    arises in every profile once sigma is small. Catches: the probability as a difference of distribution functions
    in the upper tail."""
    from scipy.special import erfc
    want = 0.5 * (erfc(10.0 / math.sqrt(2.0)) - erfc(10.001 / math.sqrt(2.0)))
    up = FIT.log_prob(0.0, 1.0, [math.exp(10.0)], [math.exp(10.001)])[0]
    dn = FIT.log_prob(0.0, 1.0, [math.exp(-10.001)], [math.exp(-10.0)])[0]
    assert 7e-26 < want < 8e-26 and abs(up - math.log(want)) < 1e-9 and abs(dn - math.log(want)) < 1e-9, (up, dn)
    far = FIT.log_prob(0.0, 1.0, [math.exp(50.0)], [math.exp(50.001)])[0]
    assert np.isfinite(far) and far < -1200.0, far
    ok("a bracket's probability keeps its digits ten standard deviations out, above and below")


def test_fit_maximum_on_exact_values_is_the_mean_and_spread_of_the_logarithms():
    """With brackets so narrow that they are values, ln D = 8, 9, 10, 11, the maximum of the likelihood is at the
    mean 9.5 and the standard deviation with divisor n, sqrt(1.25) = 1.118034, and the log-likelihood there is
    -2 - 2 ln(2 pi) - 4 ln(1.118034) + 4 ln(2e-7) = -67.821834. Catches: the divisor n - 1, a maximum taken over mu
    alone, a likelihood that drops the brackets' widths."""
    lo, hi = _narrow(EXACT)
    f = FIT.mle(lo, hi)
    assert f["status"] == "fit" and f["n"] == 4, f
    assert abs(f["mu"] - 9.5) < 1e-4 and abs(f["sigma"] - math.sqrt(1.25)) < 1e-4, f
    assert abs(f["median_J"] - math.exp(9.5)) < 1e-4 * math.exp(9.5), f
    assert abs(f["loglik"] - (-67.821834)) < 1e-5, f["loglik"]
    ok("the fit to exact values is the mean and the spread of their logarithms")


def _grid_max(lo, hi, mus, sigmas):
    """The largest log-likelihood over a grid, by the plain formula (this file's own code, in the centre of the
    distribution, where the difference of two distribution functions is safe)."""
    from scipy.stats import norm
    M, S = np.meshgrid(mus, sigmas, indexing="ij")
    ll = np.zeros_like(M)
    for a, b in zip(lo, hi):
        za = -np.inf if a <= 0 else (math.log(a) - M) / S
        zb = np.inf if not np.isfinite(b) else (math.log(b) - M) / S
        with np.errstate(divide="ignore"):
            ll += np.log(norm.cdf(zb) - norm.cdf(za))
    k = np.unravel_index(np.argmax(ll), ll.shape)
    return M[k], S[k], ll[k]


def test_fit_zero_spread_where_two_brackets_meet_at_one_energy():
    """Two brackets that share an end and nothing else, (5000, 5050] and (5050, 5100]: no energy lies inside both,
    and the likelihood still rises as the spread falls, to one half for each bracket with the median at 5050, so that
    its supremum, 2 ln(1/2), is at no spread. The search's brackets lie on one grid of energies, so that brackets
    that meet do arise. Catches: a fit that returns the lowest spread it tried as if it were a spread, a median away
    from the shared end."""
    f = FIT.mle([5000.0, 5050.0], [5050.0, 5100.0])
    assert f["status"] == "zero_sigma" and f["sigma"] == 0.0, f
    assert abs(f["loglik"] - 2.0 * math.log(0.5)) < 1e-6 and abs(f["mu"] - math.log(5050.0)) < 1e-6, f
    ok("no spread where two brackets meet at one energy")


CENS_LO = [5000.0, 6000.0, 7000.0, 0.0, 0.0, 6500.0]
CENS_HI = [5100.0, 6100.0, 7150.0, 5500.0, 8000.0, math.inf]


def test_fit_maximum_with_bounds_agrees_with_a_grid():
    """Three brackets, two upper bounds and one lower bound: the fit is the largest value of the likelihood over a
    grid of mu (step 0.0005) and sigma (step 0.0005) worked in this file by the plain formula. Catches: an optimiser
    that stops short of the maximum, the upper bounds or the lower bound left out of the likelihood, a bound entered
    with the wrong sign."""
    mu, sg, ll = _grid_max(CENS_LO, CENS_HI, np.arange(8.4, 9.1, 0.0005), np.arange(0.02, 1.0, 0.0005))
    f = FIT.mle(CENS_LO, CENS_HI)
    assert f["status"] == "fit", f
    assert abs(f["mu"] - mu) < 1e-3 and abs(f["sigma"] - sg) < 1e-3 and f["loglik"] >= ll - 1e-9, (f, mu, sg, ll)
    assert f["loglik"] <= ll + 1e-5, (f["loglik"], ll)
    # each kind of bound moves the fit: without the upper bounds, and without the lower bound, it is another fit
    g = FIT.mle(CENS_LO[:3] + CENS_LO[5:], CENS_HI[:3] + CENS_HI[5:])
    h = FIT.mle(CENS_LO[:5], CENS_HI[:5])
    assert abs(g["mu"] - f["mu"]) > 0.01 and abs(h["mu"] - f["mu"]) > 0.005, (f["mu"], g["mu"], h["mu"])
    ok("the fit with upper and lower bounds is the grid's maximum")


def test_fit_zero_spread_where_one_energy_fits_every_test():
    """Where one energy lies in every bracket and below every upper bound, (5000, 7000], (6000, 8000] and a bound at
    9000, the likelihood reaches 1 with no spread: sigma = 0, log-likelihood 0, the median reported at the middle of
    the common bracket (6000, 7000] in the logarithm, and the interval of sigma one-sided from zero, its upper end
    where the profile has fallen by 1.3528 (half the 90 % point of chi-square, the one-sided 95 % limit). A bound at
    5500 below the common bracket leaves no such energy, and the spread is then above zero. Catches: a spread held
    off zero by a floor, an interval of sigma closed at both ends by the two-sided rule, a bound ignored when the
    common bracket is formed."""
    lo, hi = [5000.0, 6000.0, 0.0], [7000.0, 8000.0, 9000.0]
    f = FIT.mle(lo, hi)
    assert f["status"] == "zero_sigma" and f["sigma"] == 0.0 and f["loglik"] == 0.0, f
    assert abs(f["mu"] - 0.5 * (math.log(6000.0) + math.log(7000.0))) < 1e-12 and f["common_J"] == [6000.0, 7000.0], f
    iv = FIT.interval_sigma(lo, hi, f)
    assert iv["lo"] == 0.0 and iv["one_sided"] == "from_zero" and 0.0 < iv["hi"] < 1.0, iv
    mus = np.arange(8.0, 9.6, 0.0002)
    _, _, at = _grid_max(lo, hi, mus, np.array([iv["hi"]]))
    assert abs(at - (-0.5 * 2.705543454095404)) < 2e-3, at
    g = FIT.mle(lo + [0.0], hi + [5500.0])
    assert g["status"] == "fit" and g["sigma"] > 0.01, g
    ok("no spread where one energy fits every test, with a one-sided interval; a bound below it restores the spread")


def test_fit_profile_intervals_on_exact_values():
    """On the exact values ln D = 8, 9, 10, 11 the profile intervals have closed forms. For mu the likelihood ratio is
    n ln(1 + (mu - m)^2 / s^2), so the 95 % interval is m +- s sqrt(exp(3.8415 / n) - 1) = 9.5 +- 1.4197. For sigma
    it is n (r - 1 - ln r) with r = s^2 / sigma^2, whose two roots at 3.8415 / n this file finds by bisection:
    sigma from 0.636 to 2.74. Catches: an interval cut at another level (1.96^2 / 2 confused with 3.84), a profile
    that holds the other parameter at its fitted value instead of maximising over it (which narrows both), ends
    swapped."""
    lo, hi = _narrow(EXACT)
    f = FIT.mle(lo, hi)
    s, n = math.sqrt(1.25), 4
    hw = s * math.sqrt(math.exp(CHI2_95 / n) - 1.0)
    im = FIT.interval_mu(lo, hi, f)
    assert abs(hw - 1.4197) < 1e-3 and abs(im["lo"] - (9.5 - hw)) < 2e-3 and abs(im["hi"] - (9.5 + hw)) < 2e-3, im
    assert im["one_sided"] is None, im

    def root(a, b):
        g = lambda r: r - 1.0 - math.log(r) - CHI2_95 / n
        for _ in range(200):
            m = 0.5 * (a + b)
            a, b = (m, b) if g(a) * g(m) > 0 else (a, m)
        return 0.5 * (a + b)
    r_lo, r_hi = root(1e-6, 1.0), root(1.0, 50.0)
    isg = FIT.interval_sigma(lo, hi, f)
    assert abs(isg["lo"] - s / math.sqrt(r_hi)) < 2e-3 and abs(isg["hi"] - s / math.sqrt(r_lo)) < 5e-3, isg
    assert 0.63 < isg["lo"] < 0.64 and 2.7 < isg["hi"] < 2.8 and isg["one_sided"] is None, isg
    ok("the profile intervals of mu and sigma on exact values are their closed forms")


def _rec(propagated, thr, need=None):
    return {"propagated": propagated, "threshold": thr, "need": need}


def test_fit_what_each_search_says_of_d():
    """What a test's search says of the delivered heat at a draw (the brief's rule and the predictions' rules for the
    other ends). A test that did not propagate: D below its threshold, the bracket's midpoint; a threshold of zero
    (it runs away with no delivery) makes the draw impossible; a threshold above the ceiling says nothing. A test
    that propagated: D in its need's bracket; a need of zero (it runs away by the measured time with no delivery)
    says nothing; a need above the ceiling, D above the last late run; a need that is not monotone or not finished,
    D at or above the threshold; a failed search leaves the test out. A test that says nothing changes no fit.
    Catches: the threshold's upper end in place of its midpoint, a zero threshold of a test that did not propagate
    entered as a bound, the need's bracket of a propagated test replaced by its threshold, a failed search entered."""
    B = {"status": "bracket", "lo_J": 5950.0, "hi_J": 6050.0, "E_J": 6000.0}
    N = {"status": "bracket", "lo_J": 7000.0, "hi_J": 7100.0, "E_J": 7050.0, "at_threshold": False}
    o = FIT.observation
    assert o(_rec(False, B)) == {"kind": "upper", "lo": 0.0, "hi": 6000.0}, o(_rec(False, B))
    assert o(_rec(False, {"status": "zero", "E_J": 0.0}))["kind"] == "impossible"
    assert o(_rec(False, {"status": "above"})) == {"kind": "none", "lo": 0.0, "hi": math.inf}
    assert o(_rec(False, {"status": "failed"}))["kind"] == "left_out"
    assert o(_rec(True, B, N)) == {"kind": "interval", "lo": 7000.0, "hi": 7100.0}
    assert o(_rec(True, {"status": "zero", "E_J": 0.0}, {"status": "zero"})) == {"kind": "none", "lo": 0.0,
                                                                                  "hi": math.inf}
    assert o(_rec(True, B, {"status": "above", "lo_J": 9.0e5})) == {"kind": "lower", "lo": 9.0e5, "hi": math.inf}
    for st in ("not_monotone", "unfinished"):
        assert o(_rec(True, B, {"status": st})) == {"kind": "lower", "lo": 6000.0, "hi": math.inf}, st
    assert o(_rec(True, B, {"status": "failed"}))["kind"] == "left_out"
    assert o(_rec(True, {"status": "failed"}, {"status": "failed"}))["kind"] == "left_out"
    recs = {"a": _rec(True, B, N), "b": _rec(False, B), "c": _rec(False, {"status": "above"}),
            "d": _rec(True, B, {"status": "failed"}), "e": _rec(False, {"status": "zero", "E_J": 0.0})}
    ob = FIT.observations(recs, ["a", "b", "c", "d"])
    assert ob["tests"] == ["a", "b", "c"] and ob["lo"] == [7000.0, 0.0, 0.0] and ob["hi"][:2] == [7100.0, 6000.0], ob
    assert ob["left_out"] == ["d"] and ob["impossible"] == [] and ob["says_nothing"] == ["c"], ob
    assert FIT.observations(recs, ["a", "b", "e"])["impossible"] == ["e"]
    f = FIT.mle(CENS_LO, CENS_HI)
    g = FIT.mle(CENS_LO + [0.0], CENS_HI + [math.inf])
    assert abs(f["mu"] - g["mu"]) < 1e-9 and abs(f["sigma"] - g["sigma"]) < 1e-9 and g["n"] == 6, (f, g)
    ok("what each end of a search says of the delivered heat, and a test that says nothing changes no fit")


def test_fit_nonparametric_estimate_by_hand():
    """The estimate that assumes no family, worked by hand. (1) Brackets (1, 2] and (3, 4] with upper bounds at 2.5
    and 5: the mass can lie only in the two brackets, p and 1 - p, and the likelihood p * (1 - p) * p * 1 is largest
    at p = 2/3. (2) With a third bound at 0.5 the mass a in (0, 0.5] and in (1, 2] and 1 - 2a in (3, 4] has the
    likelihood a * a * (1 - 2a) * 2a, largest at a = 3/8. The median is in the cell where the mass passes one half:
    (1, 2] in both. Catches: a bound's mass spread over the brackets above it, cells that are not the innermost ones,
    an iteration stopped before it has converged, a median read from the wrong cell."""
    r = FIT.npmle([1.0, 3.0, 0.0, 0.0], [2.0, 4.0, 2.5, 5.0])
    assert r["cells"] == [[1.0, 2.0], [3.0, 4.0]], r["cells"]
    assert np.allclose(r["mass"], [2.0 / 3.0, 1.0 / 3.0], atol=1e-7), r["mass"]
    assert abs(r["loglik"] - (2.0 * math.log(2.0 / 3.0) + math.log(1.0 / 3.0))) < 1e-9, r["loglik"]
    q = FIT.np_quantile(r, 0.5)
    assert (q["lo"], q["hi"]) == (1.0, 2.0) and abs(q["value"] - math.sqrt(2.0)) < 1e-12, q
    r = FIT.npmle([1.0, 3.0, 0.0, 0.0, 0.0], [2.0, 4.0, 2.5, 5.0, 0.5])
    assert r["cells"] == [[0.0, 0.5], [1.0, 2.0], [3.0, 4.0]], r["cells"]
    assert np.allclose(r["mass"], [0.375, 0.375, 0.25], atol=1e-7), r["mass"]
    assert abs(r["loglik"] - math.log(2.0 * 0.375 ** 3 * 0.25)) < 1e-9, r["loglik"]
    q = FIT.np_quantile(r, 0.5)
    assert (q["lo"], q["hi"]) == (1.0, 2.0), q
    q = FIT.np_quantile(r, 0.2)
    assert (q["lo"], q["hi"]) == (0.0, 0.5) and q["value"] == 0.5 and q["bound"] == "upper", q
    ok("the nonparametric estimate and its median on two cases worked by hand")


def test_fit_nonparametric_interval_of_the_median_is_the_sign_tests():
    """On exact values the nonparametric likelihood ratio at a median m with k of the n values at or below it is the
    binomial one, k ln(n / 2k) + (n - k) ln(n / (2 (n - k))), so the 95 % set is the m with k from 2 to 7 of nine
    values (from the second smallest to the eighth) and with k from 5 to 11 of sixteen (the fifth smallest to the
    twelfth), the sign test's intervals. The constrained likelihood at the second of nine is 2 ln 2.25 + 7 ln(9/14)
    below the maximum. Catches: the constraint placed on the mass above m, a cut at another level, an interval closed
    at the last value inside the set instead of the next value above it, the constrained maximum not maximised."""
    x9 = [1000.0 * 1.1 ** k for k in range(9)]
    lo, hi = _narrow(x9, 1e-6)
    full = FIT.npmle(lo, hi)
    assert np.allclose(full["mass"], [1.0 / 9.0] * 9, atol=1e-9) and abs(full["loglik"] - 9 * math.log(1 / 9)) < 1e-9
    c = FIT.np_loglik_at(lo, hi, hi[1], 0.5)
    assert abs((c - full["loglik"]) - (2 * math.log(2.25) + 7 * math.log(9.0 / 14.0))) < 1e-7, c - full["loglik"]
    iv = FIT.np_median_interval(lo, hi)
    assert iv["lo"] == hi[1] and iv["hi"] == hi[7], (iv, hi)
    x16 = [1000.0 * 1.05 ** k for k in range(16)]
    lo, hi = _narrow(x16, 1e-6)
    iv = FIT.np_median_interval(lo, hi)
    assert iv["lo"] == hi[4] and iv["hi"] == hi[11], (iv, hi)
    ok("the nonparametric interval of the median on exact values is the sign test's")


# --- the cost of the runs and the limit (A0.4, A0.5; the brief's "what can go wrong" 6)
def _host_lines(path, host):
    lines = [json.loads(x) for x in open(path)]
    for x in lines:
        x["machine"]["host"] = host
    with open(path, "w") as f:
        for x in lines:
            f.write(json.dumps(x) + "\n")
    return lines


def test_cost_is_summed_from_the_run_log_by_machine():
    """A search's cost is the wall time of every run recorded for it, read from the run logs, whichever call made
    the run: a search stopped and started again reads its earlier runs, and the call that ends it has made only the
    last ones. The hours are counted as D203 (5) counts them: this machine's as they are, the laptop's divided by
    1.40. On the stand-in (0.5 s a run): the search of M50_PP_Exp1 made by one worker and read again by a second
    costs 0.5 s times its runs although the second call made none; two runs of 14 s put in as the laptop's count as
    20 s; a run on a machine with no ratio is refused. Catches: the cost taken from the call that ended the search,
    the laptop's hours counted undivided or this machine's divided, an unknown machine counted silently."""
    saved = (MD.run_section, MD.section, RUN.RUNS)
    tmp = tempfile.mkdtemp(prefix="s18cost_")
    try:
        MD.run_section = _stand_in
        MD.section = lambda draw: "a section"
        RUN.RUNS = tmp
        d = os.path.join(tmp, "parta")
        draw = dict(MD.NOMINAL)
        r = RUN.one("M50_PP_Exp1", draw, log=MD.RunLog(d, 1), label="partA_0")
        r2 = RUN.one("M50_PP_Exp1", draw, log=MD.RunLog(d, 2), label="partA_0")
        assert r2["wall_s_of_runs_made"] == 0.0 and r["n_runs"] == r2["n_runs"] > 8, r2
        lines = _host_lines(os.path.join(d, "runs_w1.jsonl"), "vm")
        c = RUN.run_costs("parta")
        one = c["by_search"][("partA_0", "M50_PP_Exp1")]
        assert one["n_runs"] == r["n_runs"] and abs(one["wall_s"] - 0.5 * r["n_runs"]) < 1e-9, one
        assert abs(one["counted_s"] - one["wall_s"]) < 1e-12, one
        assert set(c["measured_h"]) == {"vm"} and abs(c["measured_h"]["vm"] - one["wall_s"] / 3600.0) < 1e-12, c
        assert abs(c["counted_h"] - one["wall_s"] / 3600.0) < 1e-12 and c["n_runs"] == r["n_runs"], c
        with open(os.path.join(d, "runs_w3.jsonl"), "w") as f:
            for k in range(2):
                x = json.loads(json.dumps(lines[0]))
                x.update(label="partA_1", E_run_J=9000.0 + k)
                x["machine"]["host"] = "LAPTOP-L491N5O5"
                x["out"]["wall_s"] = 14.0
                f.write(json.dumps(x) + "\n")
        c = RUN.run_costs("parta")
        lap = c["by_search"][("partA_1", "M50_PP_Exp1")]
        assert lap["n_runs"] == 2 and abs(lap["wall_s"] - 28.0) < 1e-9 and abs(lap["counted_s"] - 20.0) < 1e-9, lap
        assert abs(c["measured_h"]["LAPTOP-L491N5O5"] - 28.0 / 3600.0) < 1e-12, c["measured_h"]
        assert abs(c["counted_h"] - (one["wall_s"] + 20.0) / 3600.0) < 1e-12, c["counted_h"]
        _host_lines(os.path.join(d, "runs_w3.jsonl"), "elsewhere")
        try:
            RUN.run_costs("parta")
        except ValueError as e:
            assert "elsewhere" in str(e), e
        else:
            raise AssertionError("a run on a machine with no ratio was counted")
    finally:
        MD.run_section, MD.section, RUN.RUNS = saved
    ok("a search's cost is summed from the run log, the laptop's hours divided by 1.40")


def test_count_keeps_the_joint_draws_complete_when_the_limit_was_passed():
    """The brief: if the cost passes the limit, stop at a completed joint draw, all sixteen tests of it. The count is
    applied to the records as Stage 17's was (D203 (5)): the runs in the order they ended, each at its counted hours;
    the joint draws kept are the first m of the design, all sixteen tests of each ended no later than the run that
    took the count past the limit, or every complete one from the start if it was never passed. Made-up records of
    three joint draws of two tests, one hour a run: with a limit of 3.5 h the fourth run passes it, joint draw 0
    ended before and is kept, joint draw 1 ended with that run and is kept, joint draw 2 is not; with joint draw 0
    one search short nothing is kept although joint draw 1 is complete; under a limit never passed all three are
    kept. Catches: a joint draw kept with a test missing, a later complete joint draw kept past an incomplete one,
    the limit applied to measured instead of counted hours."""
    tests = ["T1", "T2"]

    def run(i, t, hour, host="vm", wall=3600.0):
        return {"label": "partA_%d" % i, "test": t, "machine": {"host": host}, "out": {"wall_s": wall},
                "finished_utc": "2026-12-13T%02d:00:00Z" % hour}
    runs = [run(i, t, 1 + 2 * i + k) for i in range(3) for k, t in enumerate(tests)]
    srch = {(i, t): {"finished_utc": "2026-12-13T%02d:00:00Z" % (1 + 2 * i + k)}
            for i in range(3) for k, t in enumerate(tests)}
    c = RUN.count(runs, srch, 3, tests=tests, limit_h=3.5)
    assert c["passed_at"] == "2026-12-13T04:00:00Z" and c["kept_n"] == 2 and abs(c["counted_h"] - 6.0) < 1e-12, c
    assert c["complete"] == [0, 1, 2], c
    short = {k: v for k, v in srch.items() if k != (0, "T2")}
    c = RUN.count(runs, short, 3, tests=tests, limit_h=3.5)
    assert c["kept_n"] == 0 and c["complete"] == [1, 2], c
    c = RUN.count(runs, srch, 3, tests=tests, limit_h=200.0)
    assert c["passed_at"] is None and c["kept_n"] == 3, c
    lap = [run(i, t, 1 + 2 * i + k, host="LAPTOP-L491N5O5") for i in range(3) for k, t in enumerate(tests)]
    c = RUN.count(lap, srch, 3, tests=tests, limit_h=3.5)
    assert abs(c["counted_h"] - 6.0 / 1.4) < 1e-12 and c["passed_at"] == "2026-12-13T05:00:00Z" and c["kept_n"] == 2, c
    assert abs(c["measured_h"]["LAPTOP-L491N5O5"] - 6.0) < 1e-12, c
    ok("the count keeps the joint draws complete when the limit was passed")


def test_part_a_worker_stops_past_the_limit():
    """A worker of Part A starts no search once the counted hours of Part A's recorded runs have passed the limit,
    and started again it makes none. On the stand-in (0.5 s a run) with a limit of 20 s: the worker ends with fewer
    than the 48 searches of three joint draws, with the count past the limit, and a second start adds no search.
    Catches: a worker that runs on past the limit, a limit read in seconds, a restart that goes on."""
    saved = (MD.run_section, MD.section, RUN.RUNS, RUN.STOP, RUN.read_design, RUN.LIMIT_H, RUN.HOSTS)
    tmp = tempfile.mkdtemp(prefix="s18limit_")
    try:
        MD.run_section = _stand_in
        MD.section = lambda draw: "a section"
        RUN.RUNS = tmp
        RUN.STOP = os.path.join(tmp, "STOP")
        RUN.HOSTS = dict(RUN.HOSTS, **{MD.machine()["host"]: 1.0})
        D = RUN.design(3)
        RUN.read_design = lambda path=None: D
        RUN.LIMIT_H = 20.0 / 3600.0
        RUN.work_a(1, 1, n=3)
        got = RUN.searches("parta")
        c = RUN.run_costs("parta")
        assert 0 < len(got) < 48 and c["counted_h"] > RUN.LIMIT_H, (len(got), c["counted_h"])
        assert c["counted_h"] - RUN.LIMIT_H < 30 * 0.5 / 3600.0, "more than one search was started past the limit"
        RUN.work_a(1, 1, n=3)
        assert len(RUN.searches("parta")) == len(got), "a worker started again past the limit made a search"
        RUN.LIMIT_H = 200.0
        RUN.work_a(1, 1, n=3)
        assert len(RUN.searches("parta")) == 48, len(RUN.searches("parta"))
    finally:
        MD.run_section, MD.section, RUN.RUNS, RUN.STOP, RUN.read_design, RUN.LIMIT_H, RUN.HOSTS = saved
    ok("a worker of Part A starts no search past the limit")


# --- Part A0's records, the comparison with the archive and the size (A0.1, A0.3, A0.5)
import stage18_a0 as A0                  # noqa: E402


def test_a0_runs_of_two_searches_fall_in_order():
    """Two searches of one model at one draw agree when their runs, put together, fall in order: with rising energy
    a run with the event never lies below one without, and C8 never comes later; a run made by both gives the same
    result. Catches: a comparison that only looks at the two reported energies (it passes a search whose runs
    contradict the other's), an order checked on events alone, a repeated energy taken as agreeing whatever it gave."""
    ok_runs = [(5000.0, False, None), (6000.0, True, 300.0), (7000.0, True, 200.0)]
    assert A0.in_order(ok_runs) and A0.in_order(list(reversed(ok_runs)))
    assert not A0.in_order([(5000.0, True, 300.0), (6000.0, False, None)])
    assert not A0.in_order([(6000.0, True, 200.0), (7000.0, True, 250.0)])
    assert A0.in_order(ok_runs + [(6000.0, True, 300.0004)])
    assert not A0.in_order(ok_runs + [(6000.0, True, 301.0)])
    assert not A0.in_order(ok_runs + [(6000.0, False, None)])
    ok("the runs of two searches are compared by their order")


def test_a0_need_against_the_archives_runs():
    """Step 16's rule and the archive's rule for the cross-section's need (Stage 9's, D174 (5)) report different
    things: the first the lowest energy whose C8 comes no later than t_m + 10 s, as a bracket; the second an energy
    whose C8 falls within 10 s of t_m on either side, or the upper end of its last bracket. They agree when no run
    of the archive contradicts the bracket: none that is late by step 16's rule at or above its upper end, none that
    is early at or below its lower end, and all runs in order. With t_m = 250 s and a bracket (7,000, 7,100] J whose
    ends ran away at 300 and 258 s: an archive reporting 7,150 J at 240 s after a run at 7,050 J at 262 s agrees and
    its reported energy lies 50 J above the bracket; an archive with an early run at 6,900 J does not. Catches: the
    archive's energy required to lie inside the bracket (it need not), an early run below the bracket passed."""
    runs = [(8000.0, True, 100.0), (6000.0, False, None), (7000.0, True, 300.0), (7100.0, True, 258.0)]
    need = {"status": "bracket", "lo_J": 7000.0, "hi_J": 7100.0}
    a = A0.compare_need(need, runs, [(7050.0, True, 262.0), (7150.0, True, 240.0)], 7150.0, 250.0)
    assert a["agrees"] and a["in_order"] and abs(a["reported_minus_hi_J"] - 50.0) < 1e-9, a
    assert a["archive_lowest_early_J"] == 7150.0 and a["archive_highest_late_J"] == 7050.0, a
    b = A0.compare_need(need, runs, [(6900.0, True, 255.0), (7150.0, True, 240.0)], 7150.0, 250.0)
    assert not b["agrees"] and b["archive_lowest_early_J"] == 6900.0, b
    c = A0.compare_need(need, runs, [(7120.0, True, 290.0)], 7120.0, 250.0)
    assert not c["agrees"], c
    ok("a need by step 16's rule is checked against every run of the archive's search")


def test_a0_size_is_the_largest_within_the_limit():
    """The brief's rule for n: the largest of 200, 100 and 50 joint draws whose cost, at the nominal draw's cost of
    one joint draw, lies within 200 core-hours. At 1.62 core-hours a joint draw it is 100 (162 within, 324 not); at
    exactly 1 core-hour 200; at 2.5, 50; at 4.5 none of the three. Catches: the smallest size taken, a limit that
    excludes its own value, a size returned when none fits."""
    assert A0.size_n(1.62) == 100 and A0.size_n(1.0) == 200 and A0.size_n(0.3) == 200
    assert A0.size_n(2.5) == 50 and A0.size_n(4.0) == 50 and A0.size_n(4.5) is None
    assert A0.size_n(2.000001) == 50 and A0.size_n(2.0) == 100
    ok("the size is the largest of 200, 100 and 50 within the limit")


# --------------------------------------------------------------------------- the fit across draws and leave-one-out
def test_fit_probability_that_d_reaches_an_energy():
    """P(D >= E) under a fitted log-normal: with mu = 0 and sigma = 1, E = e^0.5 gives 1 - Phi(0.5) = 0.308537539;
    an energy of zero is always reached and one with no upper end never; with no spread D is its median, so the
    probability is 1 at or below it and 0 above. Catches: Phi in place of 1 - Phi, the energy without its logarithm,
    a division by a spread of zero."""
    assert abs(FIT.p_exceed(0.0, 1.0, math.exp(0.5)) - 0.308537538725987) < 1e-12
    assert FIT.p_exceed(0.0, 1.0, 0.0) == 1.0 and FIT.p_exceed(0.0, 1.0, math.inf) == 0.0
    assert FIT.p_exceed(2.0, 0.0, math.exp(2.0)) == 1.0 and FIT.p_exceed(2.0, 0.0, math.exp(2.0) * 1.001) == 0.0
    assert FIT.p_exceed(2.0, 0.0, 1.0) == 1.0
    ok("the probability that the delivered heat reaches an energy, with and without a spread")


def test_fit_leave_one_out_fits_the_others_only():
    """Leave-one-out for one test at one draw: the fit is made on the other tests and the probability is that D
    reaches the left-out test's threshold. Others at ln D = 8, 9, 10 exactly give mu = 9 and sigma = sqrt(2/3); a
    left-out test with threshold e^9.5 then has 1 - Phi(0.5 / 0.816497) = 0.270146, whatever the left-out test's own
    observation says, here a bracket far above that would pull the fit up if it entered. Catches: the fit made on all
    the tests, the left-out test's need used in place of its threshold."""
    lo, hi = _narrow([math.exp(8.0), math.exp(9.0), math.exp(10.0), math.exp(13.0)])
    out = FIT.loo_probability(lo, hi, 3, math.exp(9.5))
    assert out["status"] == "fit" and abs(out["mu"] - 9.0) < 1e-4, out
    assert abs(out["sigma"] - math.sqrt(2.0 / 3.0)) < 1e-4 and abs(out["p"] - 0.270146) < 2e-4, out
    allin = FIT.mle(lo, hi)
    assert FIT.p_exceed(allin["mu"], allin["sigma"], math.exp(9.5)) > 0.6          # what the defect would give
    ok("leave-one-out fits the other tests and asks whether D reaches the left-out threshold")


def test_fit_leave_one_out_where_the_others_have_no_spread_or_no_fit():
    """Where one energy fits all the others, D is that energy for the left-out test too, and the probability is 1 or
    0 as the threshold lies below or above it; where the others include a test the draw contradicts (an upper bound
    at zero, written as an observation with no room) there is no fit and no probability. Catches: a spread of zero
    passed to a division, a contradicted draw fitted by dropping the test in silence."""
    lo = [5000.0, 5050.0, 0.0, 0.0]
    hi = [5100.0, 5150.0, 9000.0, 20000.0]
    a = FIT.loo_probability(lo, hi, 3, 4000.0)
    b = FIT.loo_probability(lo, hi, 3, 6000.0)
    assert a["status"] == "zero_sigma" and a["p"] == 1.0 and b["p"] == 0.0, (a, b)
    c = FIT.loo_probability(lo, hi, 3, 4000.0, impossible=[False, True, False, False])
    assert c["status"] == "impossible" and c["p"] is None, c
    d = FIT.loo_probability(lo, hi, 3, 4000.0, impossible=[False, False, False, True])
    assert d["status"] == "zero_sigma" and d["p"] == 1.0, d                      # only the left-out test contradicted
    ok("leave-one-out with no spread among the others, and with a contradicted draw")


def test_fit_scores_and_the_one_probability_comparator():
    """The comparator is one probability for the test left out, (k + 0.5) / (n + 1) from the other fifteen: with nine
    of sixteen propagated it is 8.5/16 for a test that propagated and 9.5/16 for one that did not, its mean log
    score is (9 * -0.632523 + 7 * -0.900787) / 16 = -0.749888 and its Brier score (9 * 0.46875^2 + 7 * 0.59375^2) / 16
    = 0.277832. A probability of exactly 0 for a test that propagated scores minus infinity, unclipped. Catches: k
    counted with the test left in (9.5/17), the log score of the wrong outcome, a clipped score."""
    y = [True] * 9 + [False] * 7
    comp = FIT.comparator(y)
    assert all(abs(c - 8.5 / 16) < 1e-15 for c in comp[:9]) and all(abs(c - 9.5 / 16) < 1e-15 for c in comp[9:])
    sc = FIT.scores(comp, y)
    assert abs(sc["log"] - (-0.749888)) < 1e-6 and abs(sc["brier"] - 0.277832) < 1e-6, sc
    bad = FIT.scores([0.0] + [0.5] * 15, y)
    assert bad["log"] == -math.inf and abs(bad["brier"] - (1.0 + 15 * 0.25) / 16) < 1e-12, bad
    ok("the comparator's probability and the two scores by hand")


def test_fit_confidence_curves_agree_with_the_profile_intervals():
    """The confidence curve of a parameter at a draw is Phi of the signed root of the profile likelihood ratio. On
    exact values ln D = 8, 9, 10 the curve of mu at 9.5 is Phi(sqrt(3 ln(1 + 0.25 / (2/3)))) = Phi(0.977430) =
    0.835820, it is one half at the estimate, and at the ends of the 95 % profile intervals of mu and of sigma the
    curves read 0.025 and 0.975. Catches: the root without its sign, the profile ratio not doubled, a curve of sigma
    that disagrees with the interval the fit reports."""
    lo, hi = _narrow([math.exp(8.0), math.exp(9.0), math.exp(10.0)])
    f = FIT.mle(lo, hi)
    assert abs(FIT.confidence_mu(lo, hi, 9.5, f) - 0.835820) < 2e-4
    assert abs(FIT.confidence_mu(lo, hi, f["mu"], f) - 0.5) < 1e-3
    assert abs(FIT.confidence_mu(lo, hi, 8.5, f) - (1 - 0.835820)) < 2e-4
    im, isg = FIT.interval_mu(lo, hi, f), FIT.interval_sigma(lo, hi, f)
    assert abs(FIT.confidence_mu(lo, hi, im["lo"], f) - 0.025) < 1e-3, im
    assert abs(FIT.confidence_mu(lo, hi, im["hi"], f) - 0.975) < 1e-3, im
    assert abs(FIT.confidence_sigma(lo, hi, isg["lo"], f) - 0.025) < 1e-3, isg
    assert abs(FIT.confidence_sigma(lo, hi, isg["hi"], f) - 0.975) < 1e-3, isg
    ok("the confidence curves of mu and sigma read 2.5 % and 97.5 % at the profile intervals' ends")


def test_fit_confidence_of_sigma_where_the_fit_has_no_spread():
    """Where one energy fits every test the estimate of sigma is zero, at the end of its range: the curve of sigma
    starts at one half just above zero and reaches 0.95 where the profile has fallen by half the 90 % point of
    chi-square, which is the one-sided upper limit the fit reports; a fit with a spread holds nothing at zero. Catches: a curve
    that starts at zero and so puts the upper limit at the two-sided level."""
    lo, hi = [5000.0, 5050.0, 0.0], [5100.0, 5150.0, 9000.0]
    f = FIT.mle(lo, hi)
    isg = FIT.interval_sigma(lo, hi, f)
    assert f["status"] == "zero_sigma" and isg["one_sided"] == "from_zero", (f, isg)
    assert abs(FIT.confidence_sigma(lo, hi, 1e-4, f) - 0.5) < 1e-3
    assert abs(FIT.confidence_sigma(lo, hi, isg["hi"], f) - 0.95) < 1e-3, isg
    assert FIT.confidence_sigma(lo, hi, 0.0, f) == 0.5
    assert FIT.confidence_sigma([5000.0, 9000.0], [5100.0, 9100.0], 0.0) == 0.0          # a fit with a spread
    ok("with no spread fitted, the curve of sigma is one half at zero and 0.95 at the one-sided limit")


def test_fit_mixture_over_draws_by_hand():
    """The two uncertainties combined: the quantiles of the equal-weight mixture over draws of each draw's
    confidence curve. For two draws with curves Phi(x) and Phi(x - 10) the 2.5 % point solves Phi(x) = 0.05, x =
    -1.644854, and the 97.5 % point is 11.644854; with one draw it is that draw's own interval. Catches: the mean of
    the draws' interval ends (-1.96 + 8.04) / 2, the quantile of the pooled estimates alone."""
    from scipy.stats import norm
    c = [lambda x: float(norm.cdf(x)), lambda x: float(norm.cdf(x - 10.0))]
    lo = FIT.mixture_quantile(c, 0.025, -50.0, 50.0)
    hi = FIT.mixture_quantile(c, 0.975, -50.0, 50.0)
    assert abs(lo + 1.644854) < 1e-4 and abs(hi - 11.644854) < 1e-4, (lo, hi)
    one = FIT.mixture_quantile(c[:1], 0.975, -50.0, 50.0)
    assert abs(one - 1.959964) < 1e-4, one
    ok("the combined interval is the mixture's quantiles, by hand for two draws")


# ------------------------------------------------------------------------------------------------ the gate
import stage18_gate as GATE              # noqa: E402


def test_gate_truth_puts_nine_propagations_in_expectation():
    """The gate's median at a spread solves sum_i P(D >= EX_i) = 9 over the sixteen archived thresholds. By hand for
    two thresholds e^8 and e^9 and one propagation: mu = 8.5 at any spread, by symmetry. For the sixteen at a spread
    of 0.01 the median lies between the ninth and the tenth threshold in order, 6,229.17 and 6,354.17 J, and at each
    of the gate's three spreads the sum is nine. Catches: the count of tests that do not propagate solved for, the
    thresholds without their logarithms."""
    assert abs(GATE.mu_for(0.3, [math.exp(8.0), math.exp(9.0)], 1) - 8.5) < 1e-9
    tests = GATE.archive_tests()
    EX = [t["EX_J"] for t in tests]
    assert len(tests) == 16 and sum(t["propagated"] for t in tests) == 9
    assert abs(sorted(EX)[8] - 6229.1667) < 1e-3 and abs(sorted(EX)[9] - 6354.1667) < 1e-3, sorted(EX)
    assert 6229.17 < math.exp(GATE.mu_for(0.01, EX, 9)) < 6354.17
    for sg in GATE.SIGMAS:
        mu = GATE.mu_for(sg, EX, 9)
        assert abs(sum(FIT.p_exceed(mu, sg, e) for e in EX) - 9.0) < 1e-9, sg
    ok("the gate's median puts nine propagations in expectation")


def test_gate_set_holds_each_tests_heat():
    """A synthetic set: every test draws its own D; a test whose D reaches its threshold propagates and its bracket,
    found by the search's own rule, holds D and is no wider than the search leaves it; a test whose D falls short
    gives the upper bound at its threshold and nothing else. Catches: a bracket that does not hold the truth, an
    upper bound for a test that propagated, the bound at the drawn D (which would give the truth away)."""
    tests = GATE.archive_tests()
    mu = GATE.mu_for(0.25, [t["EX_J"] for t in tests], 9)
    kinds = set()
    for seed in range(5):
        s = GATE.synthetic_set(np.random.default_rng(seed), mu, 0.25, tests)
        assert len(s["D"]) == 16 and s["n_brackets"] == sum(s["propagated"])
        for t, D, prop, lo, hi in zip(tests, s["D"], s["propagated"], s["lo"], s["hi"]):
            assert prop == (D >= t["EX_J"])
            if prop:
                wide = max(SR.WIDTH_NEED * t["E_e_J"], 0.0101 * t["EX_J"])
                assert lo < D <= hi and hi - lo <= wide + 1e-9, (t["test"], D, lo, hi)
            else:
                assert lo == 0.0 and hi == t["EX_J"] and D < hi, (t["test"], D, lo, hi)
            kinds.add(prop)
    assert kinds == {True, False}
    ok("a synthetic set's brackets hold each test's drawn heat and its bounds stand at the thresholds")


def test_gate_heat_inside_the_thresholds_bracket_gives_that_bracket():
    """A drawn D just above a threshold lies inside the threshold's own bracket: the run at the bracket's upper end
    is then early, no energy below it is, and the need is the threshold's bracket, as in step 16. For M50_ST_Exp3 the
    archive's bracket is (10,250, 10,312.5]. Catches: a need searched below the threshold's upper end."""
    t = [x for x in GATE.archive_tests() if x["test"] == "M50_ST_Exp3"][0]
    lo, hi = GATE.observe(t, t["EX_J"] * 1.001)
    assert (lo, hi) == (10250.0, 10312.5), (lo, hi)
    lo2, hi2 = GATE.observe(t, 12000.0)
    assert lo2 < 12000.0 <= hi2 and lo2 >= 10312.5 and hi2 - lo2 <= SR.WIDTH_NEED * t["E_e_J"] + 1e-9, (lo2, hi2)
    ok("a heat inside the threshold's bracket is observed as that bracket")


def _gate_rec(mu_hat, mu_int, sg_hat, sg_int, np_med, np_int, status="fit", two=True):
    return {"status": status, "mu": mu_hat, "sigma": sg_hat, "mu_lo": mu_int[0], "mu_hi": mu_int[1],
            "sigma_lo": sg_int[0], "sigma_hi": sg_int[1], "two_sided": two, "np_ln_median": np_med,
            "np_lo": math.exp(np_int[0]), "np_hi": math.exp(np_int[1]), "np_spread": 0.2, "ratio_median": 1.5,
            "np_ratio_median": 2.0}


def test_gate_summary_by_hand():
    """The gate's statistics over sets, by hand for four sets with truth mu = 9 and sigma = 0.2: estimates 8.9, 9.1,
    9.0, 9.2 have bias 0.05 and standard deviation 0.129099 (divisor n - 1); intervals (8.8, 9.0), (9.05, 9.3),
    (8.7, 9.4), (8.95, 9.5) hold the truth three times of four, an end counting as inside. The spread and the
    nonparametric median go the same way. Catches: bias as the mean of absolute errors, divisor n, a coverage that
    counts the estimate inside its own interval."""
    recs = [_gate_rec(8.9, (8.8, 9.0), 0.18, (0.1, 0.3), 8.8, (8.0, 8.9)),
            _gate_rec(9.1, (9.05, 9.3), 0.22, (0.21, 0.4), 9.0, (8.9, 9.4)),
            _gate_rec(9.0, (8.7, 9.4), 0.20, (0.1, 0.3), 9.2, (8.9, 9.4)),
            _gate_rec(9.2, (8.95, 9.5), 0.16, (0.1, 0.19), 9.4, (9.1, 9.6), two=False)]
    s = GATE.summary(recs, 9.0, 0.2)
    assert s["n"] == 4 and abs(s["share_fit_two_sided"] - 0.75) < 1e-12, s
    assert abs(s["bias_mu"] - 0.05) < 1e-12 and abs(s["sd_mu"] - 0.129099) < 1e-6 and s["cover_mu"] == 0.75, s
    assert abs(s["bias_sigma"] - (-0.01)) < 1e-12 and abs(s["sd_sigma"] - 0.0258199) < 1e-6, s
    assert s["cover_sigma"] == 0.5 and abs(s["mean_sigma_over_truth"] - 0.95) < 1e-12, s
    assert abs(s["np_bias"] - 0.1) < 1e-12 and abs(s["np_sd"] - 0.258199) < 1e-6 and s["np_cover"] == 0.5, s
    ok("the gate's bias, spread and coverage over sets, by hand")


def test_gate_verdict_is_the_registered_rule():
    """The registered rule at one spread: at least 99 % of sets fitted with two-sided intervals; the coverage of the
    95 % intervals of mu and of sigma each from 0.90 to 0.99; the bias of mu-hat at most a quarter and of sigma-hat
    at most a half of the estimate's own standard deviation; the nonparametric median's interval covering at least
    0.85 with a bias of at most one standard deviation. A summary on the limits passes, and each limit passed by a
    little fails on its own line. Catches: a limit compared the wrong way round, a line left out of the verdict."""
    on = {"share_fit_two_sided": 0.99, "cover_mu": 0.90, "cover_sigma": 0.99, "bias_mu": -0.025, "sd_mu": 0.1,
          "bias_sigma": 0.05, "sd_sigma": 0.1, "np_cover": 0.85, "np_bias": -0.3, "np_sd": 0.3}
    v = GATE.verdict(on)
    assert v["passes"] and all(v["lines"].values()) and len(v["lines"]) == 7, v
    for key, val, line in (("share_fit_two_sided", 0.989, "fitted"), ("cover_mu", 0.899, "cover_mu"),
                           ("cover_mu", 0.991, "cover_mu"), ("cover_sigma", 0.995, "cover_sigma"),
                           ("bias_mu", 0.026, "bias_mu"), ("bias_sigma", -0.051, "bias_sigma"),
                           ("np_cover", 0.849, "np_cover"), ("np_bias", 0.31, "np_bias")):
        w = GATE.verdict(dict(on, **{key: val}))
        assert not w["passes"] and not w["lines"][line] and sum(not x for x in w["lines"].values()) == 1, (key, w)
    ok("the gate's verdict is the registered rule, line by line")


def test_gate_spread_is_told_from_zero_where_no_energy_fits_every_test():
    """A spread is told from zero in a set when no one energy lies in every bracket and under every bound, because
    the likelihood at no spread is then zero. Catches: brackets compared by their midpoints, the bounds left out."""
    assert not GATE.told_from_zero([5000.0, 5050.0, 0.0], [5100.0, 5150.0, 9000.0])
    assert GATE.told_from_zero([5000.0, 5110.0, 0.0], [5100.0, 5150.0, 9000.0])
    assert GATE.told_from_zero([5000.0, 5050.0, 0.0], [5100.0, 5150.0, 5040.0])
    ok("a spread is told from zero where no energy fits every test")


def test_gate_one_sets_record_carries_the_fits_own_numbers():
    """The record of one set holds what the fit returns for it, and its row in the gate's table keeps the estimate
    apart from the truth it was drawn with. Nine narrow brackets at ln D = 8.0, 8.1, ..., 8.8 and seven bounds far
    above them: mu-hat is 8.4 and sigma-hat sqrt(0.2/3) = 0.258199 by hand, both intervals are two-sided, and the
    nonparametric median is the fifth value. Catches: the truth written over the estimate in a row, an interval's
    ends swapped, the bounds counted as brackets."""
    vals = [math.exp(8.0 + 0.1 * k) for k in range(9)]
    lo, hi = _narrow(vals, rel=1e-6)
    lo, hi = list(lo) + [0.0] * 7, list(hi) + [1.0e5] * 7
    r = GATE.fit_set((lo, hi))
    assert r["status"] == "fit" and r["two_sided"] and r["n_brackets"] == 9 and r["told_from_zero"], r
    assert abs(r["mu"] - 8.4) < 1e-4 and abs(r["sigma"] - math.sqrt(0.2 / 3.0)) < 1e-4, r
    assert r["mu_lo"] < 8.4 < r["mu_hi"] and r["sigma_lo"] < r["sigma"] < r["sigma_hi"], r
    assert abs(r["ratio_median"] - math.exp(r["mu_hi"] - r["mu_lo"])) < 1e-12
    assert abs(r["np_ln_median"] - 8.4) < 1e-5 and r["np_lo"] < math.exp(8.4) < r["np_hi"], r
    row = GATE.row_of(r, "registered", 0.25, 8.77, 3)
    assert row["mu"] == 8.77 and row["sigma"] == 0.25 and row["set"] == 3 and row["arm"] == "registered", row
    assert row["mu_hat"] == r["mu"] and row["sigma_hat"] == r["sigma"] and row["mu_lo"] == r["mu_lo"], row
    ok("one set's record carries the fit's numbers, and its row keeps estimate and truth apart")


def test_fit_nonparametric_estimate_refuses_an_observation_with_its_ends_crossed():
    """An observation whose lower end is not below its upper end is no statement of D, and both estimates refuse it
    in the same words. Catches: the nonparametric estimate returning no cells, with a division by zero on the way,
    where the log-normal's fit raises."""
    for f in (FIT.npmle, FIT.mle, FIT.np_median_interval):
        try:
            f([100.0, 300.0], [200.0, 250.0])
        except ValueError as e:
            assert "lo < hi" in str(e), e
        else:
            raise AssertionError("%s took a crossed observation" % f.__name__)
    ok("both estimates refuse an observation with its ends crossed")


def test_gate_a_set_whose_fit_raises_is_recorded_and_counts_against_the_gate():
    """A set on which an estimator raises is kept, with the error's own words, and counts against the gate: it has no
    estimate and no interval, so it lowers the share fitted and the coverages. A bracket with its ends crossed makes
    the log-normal's fit raise. The nonparametric estimate is then made to raise alone, and the log-normal's record
    of that set must stand. Catches: one bad set ending a whole attempt with nothing written, an error dropped from
    the count of sets, an error in one estimate erasing the other's record."""
    r = GATE.fit_set(([100.0, 300.0], [200.0, 250.0]))
    assert r["status"] == "error" and "lo < hi" in r["error"] and r["mu"] is None and r["two_sided"] is False, r
    assert r["np_ln_median"] is None and r["np_lo"] is None and "lo < hi" in r["np_error"], r
    good = _gate_rec(9.0, (8.7, 9.4), 0.20, (0.1, 0.3), 9.0, (8.9, 9.4))
    s = GATE.summary([good, r], 9.0, 0.2)
    assert s["n"] == 2 and s["n_errors"] == 1 and s["share_fit_two_sided"] == 0.5, s
    assert s["cover_mu"] == 0.5 and s["cover_sigma"] == 0.5 and s["np_cover"] == 0.5, s
    keep = FIT.npmle

    def broken(lo, hi):
        raise RuntimeError("no convergence")
    FIT.npmle = broken
    try:
        lo, hi = _narrow([math.exp(8.0 + 0.1 * k) for k in range(9)], rel=1e-6)
        r2 = GATE.fit_set((list(lo), list(hi)))
    finally:
        FIT.npmle = keep
    assert r2["status"] == "fit" and abs(r2["mu"] - 8.4) < 1e-4 and r2["np_ln_median"] is None, r2
    assert "no convergence" in r2["np_error"], r2
    s = GATE.summary([good, r2], 9.0, 0.2)
    assert s["n_errors"] == 0 and s["np_n_errors"] == 1 and s["np_cover"] == 0.5, s
    assert s["n_with_an_estimate"] == 2 and s["share_fit_two_sided"] == 1.0, s
    ok("a set whose fit raises is recorded with its error and counts against the gate")


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    for t in TESTS:
        t()
    print("%d tests passed" % len(PASSED))
