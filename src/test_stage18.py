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
import time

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
    has no need and makes no further run. Where the test propagated and the need adds runs, the threshold's record is
    still what A2's rule alone returns. Catches: a search with its own steps for the threshold, a need looked for in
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
    # the same neighbour with a measured time of 150 s: the need adds three runs (7666.67, 7833.33, 7750), and the
    # threshold's record is still A2's rule's own, key for key, its eight runs counted as eight
    g = _line()
    r2 = SR.search(g, t_m=150.0, E_e=E_E_PT4)
    assert r2["n_runs"] == 11 and r2["need"]["n_added"] == 3 and len(g.calls) == 11, r2
    assert r2["threshold"] == {k: ref[k] for k in ref if k != "runs"}, (r2["threshold"], ref)
    assert r2["threshold"]["n_runs"] == 8 and [x["E_J"] for x in r2["runs"][:8]] == [x["E_J"] for x in ref["runs"]]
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
    tried = []

    def boom(E):
        tried.append(E)
        if E > 9000.0:
            raise FloatingPointError("integration broke")
        return {"event": False, "t_s": None, "peak_C": 100.0, "wall_s": 1.0}

    r = SR.search(boom, t_m=272.0, E_e=E_E_PT4)
    assert r["threshold"]["status"] == "failed" and r["need"]["status"] == "failed", r
    assert r["n_runs"] == 1 and r["need"]["n_added"] == 0 and "integration broke" in r["threshold"]["error"], r
    # the model was asked twice, at 8,000 J and at the 12,000 J that broke, and the need asked nothing after that
    assert tried == [8000.0, 12000.0] and "failed_at_J" not in r["need"] and "error" not in r["need"], (tried, r)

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
    # a file whose one contact is the next double above the generator's: what is read is the file's number
    t = D["new_contact_tests"][0]
    F = json.loads(json.dumps(D))
    F["draws"][3]["h_c"][t] = float(np.nextafter(D["draws"][3]["h_c"][t], np.inf))
    path2 = os.path.join(tmp, "design_other.json")
    RUN.write_design(F, path2)
    G = RUN.read_design(path2)
    assert G["draws"][3]["h_c"][t] == F["draws"][3]["h_c"][t] != D["draws"][3]["h_c"][t], "the file was not read"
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
    sigma from 0.636 to 2.74. A second case, with upper bounds, has sigma's interval worked here by the plain formula
    over a grid. Catches: an interval cut at another level (1.96^2 / 2 confused with 3.84), a profile that holds the
    other parameter at its fitted value instead of maximising over it (which narrows both), ends swapped."""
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
    # on exact values the mu that maximises is the mean at every sigma, so that holding mu at its fitted value
    # leaves sigma's interval as it is. With bounds it does not: three brackets above four upper bounds, where the
    # maximising mu falls as sigma grows. The ends are found here by the plain formula over a grid of mu (step
    # 0.0002) and bisection in sigma: 0.1318 and 0.8911, against 0.1458 and 0.7570 with mu held at its fitted value.
    from scipy.stats import norm
    lo = [6000.0, 7000.0, 8000.0, 0.0, 0.0, 0.0, 0.0]
    hi = [6100.0, 7100.0, 8100.0, 5000.0, 5500.0, 6000.0, 6500.0]
    f = FIT.mle(lo, hi)
    mus = np.arange(7.5, 10.5, 0.0002)

    def fall(sg):
        v = np.zeros_like(mus)
        for a, b in zip(lo, hi):
            za = -np.inf if a <= 0 else (math.log(a) - mus) / sg
            with np.errstate(divide="ignore"):
                v += np.log(norm.cdf((math.log(b) - mus) / sg) - norm.cdf(za))
        return 2.0 * (f["loglik"] - float(v.max())) - CHI2_95

    def end(a, b):
        fa = fall(a)
        for _ in range(40):
            m = 0.5 * (a + b)
            fm = fall(m)
            a, b, fa = (m, b, fm) if fa * fm > 0 else (a, m, fa)
        return 0.5 * (a + b)
    want_lo, want_hi = end(0.02, f["sigma"]), end(f["sigma"], 4.0)
    isg = FIT.interval_sigma(lo, hi, f)
    assert abs(want_lo - 0.1318) < 1e-3 and abs(want_hi - 0.8911) < 1e-3, (want_lo, want_hi)
    assert abs(isg["lo"] - want_lo) < 2e-3 and abs(isg["hi"] - want_hi) < 2e-3 and isg["one_sided"] is None, isg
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
    # on exact values equal masses on each side are the constrained maximum, which is where the iteration starts.
    # With bounds over two cells it is not: brackets (1, 2], (3, 4] and (5, 6] with bounds at 4.5 and 2.5, and half
    # the mass at or below 4.5. The masses p in (1, 2] and 1/2 - p in (3, 4] have the likelihood
    # p * (1/2 - p) * (1/2) * p * (1/2), largest at p = 1/3: ln(1/216). One pass from equal masses gives
    # p = 0.3125 and falls 0.0113 short.
    c = FIT.np_loglik_at([1.0, 3.0, 0.0, 0.0, 5.0], [2.0, 4.0, 4.5, 2.5, 6.0], 4.5, 0.5)
    assert abs(c - math.log(1.0 / 216.0)) < 1e-7, c - math.log(1.0 / 216.0)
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
    archive's energy required to lie inside the bracket (it need not), an early run below the bracket passed, an
    end of the bracket counted as inside it, runs out of order passed."""
    runs = [(8000.0, True, 100.0), (6000.0, False, None), (7000.0, True, 300.0), (7100.0, True, 258.0)]
    need = {"status": "bracket", "lo_J": 7000.0, "hi_J": 7100.0}
    a = A0.compare_need(need, runs, [(7050.0, True, 262.0), (7150.0, True, 240.0)], 7150.0, 250.0)
    assert a["agrees"] and a["in_order"] and abs(a["reported_minus_hi_J"] - 50.0) < 1e-9, a
    assert a["archive_lowest_early_J"] == 7150.0 and a["archive_highest_late_J"] == 7050.0, a
    b = A0.compare_need(need, runs, [(6900.0, True, 255.0), (7150.0, True, 240.0)], 7150.0, 250.0)
    assert not b["agrees"] and b["archive_lowest_early_J"] == 6900.0, b
    c = A0.compare_need(need, runs, [(7120.0, True, 290.0)], 7120.0, 250.0)
    assert not c["agrees"], c
    # each condition alone, with a search whose own runs are not at the bracket's ends: an early run of the archive
    # exactly at the lower end, a late one exactly at the upper end, and two early runs out of order (the event
    # later at the higher energy) each end the agreement, and nothing else about them does
    far = [(8000.0, True, 100.0), (6000.0, False, None)]
    d = A0.compare_need(need, far, [(7000.0, True, 255.0)], 7000.0, 250.0)
    assert d["in_order"] and not d["agrees"], d
    e = A0.compare_need(need, far, [(7100.0, True, 290.0)], 7100.0, 250.0)
    assert e["in_order"] and not e["agrees"], e
    g = A0.compare_need(need, far, [(7150.0, True, 240.0), (7300.0, True, 245.0)], 7150.0, 250.0)
    assert not g["in_order"] and not g["agrees"] and g["archive_highest_late_J"] is None, g
    h = A0.compare_need(need, far, [(7150.0, True, 245.0), (7300.0, True, 240.0)], 7150.0, 250.0)
    assert h["in_order"] and h["agrees"], h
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


def test_gate_scans_median_lies_between_the_ninth_and_tenth_thresholds():
    """The scan for the smallest spread told from zero puts the median midway, in the logarithm, between the ninth
    and the tenth threshold in rising order, so that nine tests propagate as the spread goes to zero. For thresholds
    of 1,000 to 16,000 J in steps of 1,000 J, given out of order, it is ln sqrt(9,000 x 10,000). With the archive's
    sixteen it lies between 6,229.2 and 6,354.2 J. Catches: the eighth and ninth taken, the thresholds not sorted,
    the midpoint taken in the energy."""
    ex = [1000.0 * k for k in (5, 16, 1, 9, 12, 3, 10, 7, 2, 14, 6, 11, 4, 15, 8, 13)]
    assert abs(GATE.mu_scan(ex) - 0.5 * (math.log(9000.0) + math.log(10000.0))) < 1e-12, GATE.mu_scan(ex)
    arch = [t["EX_J"] for t in GATE.archive_tests()]
    m = math.exp(GATE.mu_scan(arch))
    assert 6229.2 < m < 6354.2 and abs(m - math.sqrt(6229.166666666666 * 6354.166666666666)) < 1e-6, m
    ok("the scan's median lies midway between the ninth and the tenth threshold")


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
    # the test's own width limit of the need (64.6 J) is wider than this bracket (62.5 J), so that a need narrowed
    # below the threshold's upper end would not show; with an ejected energy of 40,000 J the limit is 50 J, narrower
    # than the bracket, and the need is still the threshold's bracket and not its upper half
    assert SR.WIDTH_NEED * t["E_e_J"] > 62.5, t["E_e_J"]
    lo3, hi3 = GATE.observe(dict(t, E_e_J=40000.0), t["EX_J"] * 1.001)
    assert (lo3, hi3) == (10250.0, 10312.5), (lo3, hi3)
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
    little fails on its own line, a bias on either side of zero and a coverage on either side of its range. Catches:
    a limit compared the wrong way round, a line left out of the verdict, a bias taken with its sign."""
    on = {"share_fit_two_sided": 0.99, "cover_mu": 0.90, "cover_sigma": 0.99, "bias_mu": -0.025, "sd_mu": 0.1,
          "bias_sigma": 0.05, "sd_sigma": 0.1, "np_cover": 0.85, "np_bias": -0.3, "np_sd": 0.3}
    v = GATE.verdict(on)
    assert v["passes"] and all(v["lines"].values()) and len(v["lines"]) == 7, v
    for key, val, line in (("share_fit_two_sided", 0.989, "fitted"), ("cover_mu", 0.899, "cover_mu"),
                           ("cover_mu", 0.991, "cover_mu"), ("cover_sigma", 0.995, "cover_sigma"),
                           ("bias_mu", 0.026, "bias_mu"), ("bias_sigma", -0.051, "bias_sigma"),
                           ("np_cover", 0.849, "np_cover"), ("np_bias", 0.31, "np_bias"),
                           ("cover_sigma", 0.899, "cover_sigma"), ("bias_mu", -0.026, "bias_mu"),
                           ("bias_sigma", 0.051, "bias_sigma"), ("np_bias", -0.31, "np_bias")):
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



# attempt 1's numbers at sigma 0.25 (results/stage18_gate_attempt1.json): the sets with nine brackets, and as drawn
_REG_025 = {"share_fit_two_sided": 1.0, "cover_mu": 0.999, "cover_sigma": 0.955, "bias_mu": 0.0056, "sd_mu": 0.0431,
            "bias_sigma": -0.0137, "sd_sigma": 0.0535, "np_cover": 0.989, "np_bias": -0.0012, "np_sd": 0.0722}
_UNC_025 = dict(_REG_025, cover_mu=0.930, cover_sigma=0.942, sd_mu=0.0761)


def test_gate_second_attempts_rule_holds_mus_ceiling_on_the_sets_as_drawn():
    """D217's rule for a second attempt at one spread: the seven lines on the sets with nine brackets, the coverage
    of mu's interval there held from below only (at least 0.90), and an eighth line, the coverage of mu's interval on
    the sets as drawn, from 0.90 to 0.99. Attempt 1's numbers at sigma 0.25 (0.999 on the sets with nine brackets,
    0.930 as drawn) fail the first rule on one line and pass the second; each limit passed by a little fails on its
    own line; the new line reads mu's coverage on the sets as drawn and nothing else of them. Catches: the ceiling
    kept on the sets with nine brackets, the floor dropped with it, the new line read on the sets with nine brackets,
    either limit of the new line left out, the new line left out of the verdict."""
    reg, unc = _REG_025, _UNC_025
    v1 = GATE.verdict(reg)
    assert not v1["passes"] and [k for k, x in sorted(v1["lines"].items()) if not x] == ["cover_mu"], v1
    v = GATE.verdict2(reg, unc)
    assert v["passes"] and len(v["lines"]) == 8 and all(v["lines"].values()), v
    assert set(v["lines"]) == set(v1["lines"]) | {"cover_mu_as_drawn"}, v
    assert GATE.verdict2(dict(reg, cover_mu=1.0), unc)["passes"]
    assert GATE.verdict2(dict(reg, cover_mu=0.90), dict(unc, cover_mu=0.99))["passes"]
    assert GATE.verdict2(reg, dict(unc, cover_mu=0.90))["passes"]
    for r, u, line in ((dict(reg, cover_mu=0.899), unc, "cover_mu"),
                       (reg, dict(unc, cover_mu=0.899), "cover_mu_as_drawn"),
                       (reg, dict(unc, cover_mu=0.991), "cover_mu_as_drawn"),
                       (dict(reg, cover_sigma=0.991), unc, "cover_sigma"),
                       (dict(reg, cover_sigma=0.899), unc, "cover_sigma"),
                       (dict(reg, share_fit_two_sided=0.989), unc, "fitted"),
                       (dict(reg, bias_mu=-0.011), unc, "bias_mu"),
                       (dict(reg, bias_sigma=0.027), unc, "bias_sigma"),
                       (dict(reg, np_cover=0.849), unc, "np_cover"),
                       (dict(reg, np_bias=0.073), unc, "np_bias")):
        w = GATE.verdict2(r, u)
        assert not w["passes"] and not w["lines"][line] and sum(not x for x in w["lines"].values()) == 1, (line, w)
    assert GATE.verdict2(reg, dict(unc, cover_sigma=0.5, bias_mu=1.0, bias_sigma=1.0, np_cover=0.0, np_bias=9.0,
                                   share_fit_two_sided=0.0))["passes"]
    ok("a second attempt's rule holds mu's ceiling on the sets as drawn and its floor on both")


def test_gate_each_attempt_has_its_rule_and_its_own_sets():
    """Attempt 1 is scored by D212's rule on the streams SEED + (k, arm), and its record stays reproducible: the
    first set with nine brackets at sigma 0.1 from that stream gives the fit of the first row of
    results/stage18_gate_sets_attempt1.csv. A later attempt is scored by D217's rule and draws its own sets, from
    SEED + (attempt, k, arm), so that the repaired rule is not scored on the sets it was written after. Catches: a
    later attempt on attempt 1's sets, attempt 1's streams changed, attempt 2 scored by the first rule, attempt 1
    scored by the second."""
    assert GATE.seed_of(1, 2, 0) == (20261212, 18, 2, 0) and GATE.seed_of(1, 105, 1) == (20261212, 18, 105, 1)
    assert GATE.seed_of(2, 2, 0) == (20261212, 18, 2, 2, 0) and GATE.seed_of(3, 0, 1) == (20261212, 18, 3, 0, 1)
    seeds = [GATE.seed_of(a, k, arm) for a in (1, 2, 3) for k in (0, 1, 2, 100, 105) for arm in (0, 1)]
    assert len(set(seeds)) == len(seeds), seeds
    block = {"registered": _REG_025, "unconditional": _UNC_025}
    assert GATE.verdict_of(1, block) == GATE.verdict(_REG_025) and not GATE.verdict_of(1, block)["passes"]
    assert GATE.verdict_of(2, block) == GATE.verdict2(_REG_025, _UNC_025) and GATE.verdict_of(2, block)["passes"]
    assert GATE.verdict_of(3, block) == GATE.verdict_of(2, block)
    import csv
    row = next(r for r in csv.DictReader(open(os.path.join(RES_DIR, "stage18_gate_sets_attempt1.csv")))
               if r["arm"] == "registered" and r["sigma"] == "0.1" and r["set"] == "0")
    tests = GATE.archive_tests()
    mu = GATE.mu_for(0.1, [t["EX_J"] for t in tests], 9)
    assert abs(mu - float(row["mu"])) < 1e-12, (mu, row["mu"])
    sets, drawn, counts = GATE.draw_sets(GATE.seed_of(1, 0, 0), mu, 0.1, tests, 1, True)
    rec = GATE.fit_set((sets[0]["lo"], sets[0]["hi"]))
    assert rec["n_brackets"] == 9 and abs(rec["mu"] - float(row["mu_hat"])) < 1e-6, (rec, row)
    assert abs(rec["sigma"] - float(row["sigma_hat"])) < 1e-6 and abs(rec["mu_lo"] - float(row["mu_lo"])) < 1e-6, rec
    other, _, _ = GATE.draw_sets(GATE.seed_of(2, 0, 0), mu, 0.1, tests, 1, True)
    assert other[0]["D"] != sets[0]["D"], "attempt 2 drew attempt 1's first set"
    ok("each attempt of the gate has its rule and its own sets, and attempt 1's first set is its record's")


import stage18_gate_reading as GR        # noqa: E402


def test_gate_reading_by_number_of_propagations_by_hand():
    """The reading of an attempt's sets (D217): for an arm at one spread, how often mu's interval holds the truth,
    on which side it misses, the standard deviation of the estimate, the median half-width of the interval, and the
    same split by the set's number of brackets, with the share of the estimate's variance that lies within sets of
    one number. By hand for six sets with the truth at 9: numbers of brackets 8, 8, 9, 9, 9, 10; estimates 8.8, 8.9,
    9.0, 9.1, 8.95, 9.2; half-widths 0.15 throughout but the last, 0.1. The interval holds 9 in the second to fifth;
    the first lies below the truth and the last above. Variance (divisor n) 0.0170139;
    within numbers (0.0025 * 2 + 0.0038889 * 3 + 0) / 6 = 0.0027778; share 0.163265. Catches: the standard deviation
    taken with divisor n, a miss on the wrong side, the half-width taken as the width, the variance within taken with divisor
    n - 1, a number's coverage read from all the sets, the mean error taken without the truth."""
    rows = [{"n_brackets": nb, "mu_hat": m, "mu_lo": m - h, "mu_hi": m + h}
            for nb, m, h in ((8, 8.8, 0.15), (8, 8.9, 0.15), (9, 9.0, 0.15), (9, 9.1, 0.15), (9, 8.95, 0.15),
                             (10, 9.2, 0.1))]
    a = GR.arm_reading(rows, 9.0)
    assert a["n"] == 6 and abs(a["cover_mu"] - 4 / 6) < 1e-12, a
    assert a["missed_with_the_interval_below_the_truth"] == 1 and a["missed_with_the_interval_above_the_truth"] == 1
    assert abs(a["sd_mu_hat"] - math.sqrt(0.0170139 * 6 / 5)) < 1e-6 and abs(a["median_half_width"] - 0.15) < 1e-12, a
    assert abs(a["sd_over_half_width_by_1p96"] - a["sd_mu_hat"] / (0.15 / 1.959964)) < 1e-9, a
    assert abs(a["share_of_variance_within_one_number_of_brackets"] - 0.163265) < 1e-6, a
    b = a["by_number_of_brackets"]
    assert sorted(b) == ["10", "8", "9"] and b["8"]["n"] == 2 and b["9"]["n"] == 3 and b["10"]["n"] == 1, b
    assert b["8"]["cover_mu"] == 0.5 and b["9"]["cover_mu"] == 1.0 and b["10"]["cover_mu"] == 0.0, b
    assert abs(b["8"]["mean_error"] - (-0.15)) < 1e-12 and abs(b["9"]["mean_error"] - 0.0166667) < 1e-6, b
    assert abs(b["9"]["sd_mu_hat"] - 0.0763763) < 1e-6 and b["10"]["sd_mu_hat"] is None, b
    assert abs(a["correlation_of_mu_hat_with_the_number_of_brackets"] - 0.914207) < 1e-6, a
    # sets all of one number: the whole variance lies within it, and there is no correlation to give
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        one = GR.arm_reading([dict(r, n_brackets=9) for r in rows], 9.0)
    assert one["correlation_of_mu_hat_with_the_number_of_brackets"] is None, one
    assert abs(one["share_of_variance_within_one_number_of_brackets"] - 1.0) < 1e-12 and one["cover_mu"] == a["cover_mu"]
    ok("the reading of an attempt's sets by their number of propagations, by hand")


def test_gate_reading_reads_the_gates_table_and_sets_the_two_arms_side_by_side():
    """The reading takes the gate's rows of an attempt's table and leaves the scan's, an empty cell being no value,
    and sets the arm held to nine beside the sets as drawn at each spread. By hand with the truth at 9: held to
    nine, two sets (9.0 in 8.9 to 9.1; 9.1 in 8.95 to 9.25), both holding the truth; as drawn, a set with nine
    brackets that misses (9.3 in 9.1 to 9.5), a set with seven that holds it (8.9 in 8.7 to 9.1) and a set with nine
    and no estimate, a miss: 1.0 held to nine, 1/3 as drawn, 0 of 2 among the sets as drawn with nine; half-widths
    0.125 against 0.2; standard deviations 0.0707107 against 0.2828427; the two estimates as drawn differ in their
    number of brackets, which so carries all of their variance. Catches: the scan's rows read as sets, the two arms
    exchanged, the sets as drawn with nine taken from the arm held to nine, an empty cell read as zero, a set with
    no estimate dropped from the coverage."""
    cols = ["part", "arm", "sigma", "mu", "set", "n_brackets", "mu_hat", "mu_lo", "mu_hi"]
    table = [("scan", "registered", "0.01", "8.7", 0, 9, "", "", ""),
             ("gate", "registered", "0.25", "9.0", 0, 9, 9.0, 8.9, 9.1),
             ("gate", "registered", "0.25", "9.0", 1, 9, 9.1, 8.95, 9.25),
             ("gate", "unconditional", "0.25", "9.0", 0, 9, 9.3, 9.1, 9.5),
             ("gate", "unconditional", "0.25", "9.0", 1, 7, 8.9, 8.7, 9.1),
             ("gate", "unconditional", "0.25", "9.0", 2, 9, "", "", "")]
    tmp = tempfile.mkdtemp(prefix="s18read_")
    path = os.path.join(tmp, "sets.csv")
    with open(path, "w") as f:
        f.write(",".join(cols) + "\n")
        for row in table:
            f.write(",".join(str(x) for x in row) + "\n")
    sets = GR.read_sets(path)
    assert sorted(sets) == ["0.25"] and sets["0.25"]["mu"] == 9.0, sets
    assert len(sets["0.25"]["registered"]) == 2 and len(sets["0.25"]["unconditional"]) == 3, sets
    assert sets["0.25"]["unconditional"][2] == {"n_brackets": 9, "mu_hat": None, "mu_lo": None, "mu_hi": None}, sets
    b = GR.spread_reading(sets["0.25"])
    assert b["cover_mu_held_to_nine"] == 1.0 and abs(b["cover_mu_as_drawn"] - 1 / 3) < 1e-12, b
    assert b["cover_mu_as_drawn_among_sets_with_nine"] == 0.0 and b["n_as_drawn_with_nine"] == 2, b
    assert abs(b["half_width_held_to_nine_over_as_drawn"] - 0.625) < 1e-9, b
    assert abs(b["sd_mu_hat_held_to_nine_over_as_drawn"] - 0.25) < 1e-9, b
    assert abs(b["share_of_variance_the_number_of_brackets_carries"] - 1.0) < 1e-12, b
    assert b["unconditional"]["n"] == 3 and b["unconditional"]["n_with_an_estimate"] == 2 and b["mu"] == 9.0, b
    ok("the reading takes the gate's rows and sets the two arms side by side")



# ------------------------------------------------------------------------------- Part D's two cheap models (A0.7)
import stage13_inputs as IN13            # noqa: E402
import stage13_section as S13            # noqa: E402
import stage15_model as M15              # noqa: E402
import stage15_section as S15            # noqa: E402
import stage18_cheap as CH               # noqa: E402

DRAW_OFF = {"kin": "mean", "k_r": 1.1, "k_z": 25.2, "c_roll": 900.0, "h_c": 800.0}     # a roll and a contact off centre


def _halves(sec):
    front = sec.tc < math.pi / 2
    return front, ~front


def test_cheap_slab_has_the_cells_volume_between_the_two_halves_of_its_side():
    """The slab's rule: its two faces are the two halves of the cell's lateral surface (each pi R L, the archive's
    delivery region) and its thickness is the cell's volume over that area, which is R. Per unit length of the half
    section each face is R pi / 2 wide. Its cells are the cross-section's own radial cells counted from the heated
    face, so the finest lie under it. At the nominal draw and at one off centre, the slab's heat capacity, its
    roll's and its reacting mass are the cross-section's. Catches: a slab as thick as the diameter with the facing
    half's area (twice the cell), a slab with half the facing area (twice the flux), the mesh laid with its coarse
    end at the heated face, the reacting mass left at the central specific heat's volume."""
    for draw in (dict(MD.NOMINAL), DRAW_OFF):
        sec = MD.section(draw)
        sl = CH.slab(draw)
        assert abs(sl.thickness - IN13.V_CELL / IN13.A_HALF) < 1e-15 and abs(sl.thickness - IN13.R) < 1e-15
        assert abs(sl.width - IN13.A_HALF / (2 * IN13.LZ)) < 1e-15 and abs(sl.width - IN13.R * math.pi / 2) < 1e-15
        assert sl.n_roll == sec.nr and sl.n == sec.nr + 2, (sl.n_roll, sl.n, sec.nr)
        dx = np.diff(sl.x)
        assert sl.x[0] == 0.0 and abs(sl.x[-1] - IN13.R) < 1e-15 and np.all(dx > 0)
        assert np.allclose(dx, np.diff(sec.rho)[::-1], rtol=0, atol=1e-15) and dx[0] < dx[-1] / 5, (dx[0], dx[-1])
        assert abs(sl.C_total / sec.C_total - 1) < 1e-12, (sl.C_total, sec.C_total)
        assert abs(sl.C_roll.sum() / sec.C_roll.sum() - 1) < 1e-12
        assert abs(sl.m_roll.sum() / sec.m_roll.sum() - 1) < 1e-12
        C = sl.capacity()
        assert np.array_equal(C, sl.C_all) and len(C) == sl.n
        assert abs(C[sl.ci[0]] - IN13.C_S * sl.width) < 1e-12 and abs(C[sl.ci[1]] - IN13.C_S * sl.width) < 1e-12
    ok("the slab has the cell's volume between the two halves of its side, on the cross-section's own radial cells")


def test_cheap_slab_faces_carry_the_cross_sections_boundary_terms_half_by_half():
    """Each face of the slab carries the sum of the cross-section's own boundary terms over its half of the
    circumference: the contact (all of it on the heated face), the convection (the facing half's outside the
    45 degree sector, and the whole far half's), the radiation to the surroundings, the radiation received from the
    trigger, and the delivery (all of it on the heated face: 1 / (2 L) per unit length of the half section). The
    far face is the last can node. Catches: the delivery or the contact spread over both faces, a face's convection
    taken over the whole circumference, the far face's node taken as the heated one."""
    for draw in (dict(MD.NOMINAL), DRAW_OFF):
        sec = MD.section(draw)
        sl = CH.slab(draw)
        f, b = _halves(sec)
        for name in ("g_contact", "h_conv", "w_rad", "g_rad", "q_share"):
            a, s = getattr(sec, name), getattr(sl, name)
            assert s.shape == (2,), (name, s.shape)
            assert abs(s[0] - a[f].sum()) <= 1e-12 * abs(a.sum()) and abs(s[1] - a[b].sum()) <= 1e-12 * abs(a.sum()), name
        assert sl.g_contact[1] == 0.0 and sl.g_contact[0] > 0.0 and sl.q_share[1] == 0.0
        assert abs(sl.q_share[0] * S15.LENGTH_FACTOR - 1.0) < 1e-12, sl.q_share
        assert sl.h_conv[1] > sl.h_conv[0] > 0.0 and abs(sl.h_conv[1] / sl.h_conv[0] - 2.0) < 1e-9, sl.h_conv
        assert list(sl.ci) == [sl.n_roll, sl.n_roll + 1] and sl.far == sl.n_roll + 1
        assert list(sl.can_index()) == list(sl.ci)
    ok("each face of the slab carries the cross-section's boundary terms over its half of the circumference")


def test_cheap_slab_conducts_across_the_layers_only():
    """The slab conducts with the roll's conductivity across the layers and nothing else: its conductances form one
    chain from the heated face's can node through the roll's cells to the far face's, whose resistance in series is
    thickness / (k_r width) = 2 / (pi k_r) per unit length of the half section. The conductivity along the layers
    and the can's in-plane conductance have no direction in one coordinate and do not enter. Catches: k_z or the
    can's conductance entering the chain, a half-cell missing at a face, a link missing or doubled."""
    for draw in (dict(MD.NOMINAL), DRAW_OFF):
        k_r = MD.properties(draw)["k_r"]
        sl = CH.slab(draw)
        a, b, g = sl._edges()
        assert len(g) == sl.n_roll + 1 and np.all(g > 0), len(g)
        links = sorted((min(i, j), max(i, j)) for i, j in zip(a, b))
        want = sorted([(i, i + 1) for i in range(sl.n_roll - 1)] + [(0, sl.n_roll), (sl.n_roll - 1, sl.n_roll + 1)])
        assert links == want, links[:5]
        assert abs(np.sum(1.0 / g) * math.pi * k_r / 2.0 - 1.0) < 1e-12, np.sum(1.0 / g)
    other = dict(DRAW_OFF, k_z=24.9)
    assert np.array_equal(CH.slab(other)._edges()[2], CH.slab(DRAW_OFF)._edges()[2])
    twice = CH.Slab(MD.section(DRAW_OFF), 2 * 1.1, MD.properties(DRAW_OFF)["rho_cp"])
    assert np.allclose(twice._edges()[2], 2 * CH.slab(DRAW_OFF)._edges()[2], rtol=1e-12)
    ok("the slab conducts across the layers only, as one chain of resistance 2 / (pi k_r)")


def test_cheap_slab_runs_by_the_cross_sections_own_step():
    """The slab is a reactive cross-section in every method but the three that lay out its cells: its run (the
    reaction step, the level rule, the time steps, the explicit radiation, C8 on the mean) and its matrix are the
    archive's functions themselves, not copies. Catches: a slab with a reaction step or a time step of its own."""
    assert issubclass(CH.Slab, S15.ReactiveSection)
    assert CH.Slab.run is S15.ReactiveSection.run and CH.Slab.factor is S13.Section.factor
    mine = {k for k, v in vars(CH.Slab).items() if callable(v)}
    assert mine == {"__init__", "capacity", "_edges", "can_index"}, mine
    ok("the slab runs by the cross-section's own run and matrix")


def test_cheap_slab_keeps_the_delivered_energy_and_carries_it_to_the_far_face():
    """With its faces closed (no contact, convection or radiation) and the reaction off, the slab keeps what is
    delivered: 6,000 J by the 21.39 s pulse raise its mean by 6,000 / (2 L C_total) to one part in 1e9. Five seconds
    in, the far face has not felt the heated one (a Fourier number of 0.025 over the thickness); by 900 s the slab is
    uniform to a hundredth of a kelvin. Catches: the delivery scaled by the wrong area or length, a broken chain (a
    far face that never warms), a chain with too little resistance (a far face that warms at once)."""
    sl = CH.slab(dict(MD.NOMINAL))
    for name in ("g_contact", "h_conv", "w_rad", "g_rad"):
        setattr(sl, name, np.zeros(2))
    E = 6000.0
    pulse = M15.Triangular(E, IN15.TAU_TRIGGER, 0.0)
    r5 = sl.run(None, [pulse], 5.0, dt_early=0.01, dt_late=0.1, t_switch=30.0, reaction=False)
    rise_mean_5 = r5["mean_end_C"] + 273.15 - IN13.T_AMB
    assert abs(rise_mean_5 * sl.C_total * S15.LENGTH_FACTOR / pulse.cumulative(5.0) - 1.0) < 1e-9, rise_mean_5
    assert r5["peak_far_C"] + 273.15 - IN13.T_AMB < 1e-3 * rise_mean_5, (r5["peak_far_C"], rise_mean_5)
    r = sl.run(None, [pulse], 900.0, dt_early=0.01, dt_late=0.1, t_switch=30.0, reaction=False)
    rise = r["mean_end_C"] + 273.15 - IN13.T_AMB
    assert abs(rise * sl.C_total * S15.LENGTH_FACTOR / E - 1.0) < 1e-9, rise
    assert abs(r["delivered_J"] - E) < 1e-9 * E
    T = r["T_final"]
    assert T.max() - T.min() < 0.01 and abs(T[sl.far] - IN13.T_AMB - rise) < 0.01, (T.max() - T.min())
    ok("the closed slab keeps the delivered energy and carries it to the far face in the time its thickness asks")


def test_cheap_coarse_section_is_the_cross_section_on_a_coarser_mesh():
    """E1c is the archive's reactive cross-section itself, built at the draw's roll and contact on the mesh of a
    rung: at rung 1 it is Stage 17's own section, array for array; at a coarser rung it has fewer cells and the same
    heat capacity and delivery. Catches: a coarse section built at the central roll, a class of its own."""
    for draw in (dict(MD.NOMINAL), DRAW_OFF):
        base = MD.section(draw)
        one = CH.coarse_section(draw, 1.0)
        assert type(one) is S15.ReactiveSection and one.n == base.n
        for name in ("C_all", "g_contact", "h_conv", "w_rad", "g_rad", "q_share", "g_r", "g_t", "m_roll"):
            assert np.array_equal(getattr(one, name), getattr(base, name)), name
        prev = base.n
        for refine in (0.5, 0.25):
            c = CH.coarse_section(draw, refine)
            assert type(c) is S15.ReactiveSection and c.n < 0.5 * prev, (refine, c.n, prev)
            assert abs(c.C_total / base.C_total - 1) < 1e-12 and abs(c.q_share.sum() / base.q_share.sum() - 1) < 1e-12
            assert abs(c.m_roll.sum() / base.m_roll.sum() - 1) < 1e-12
            prev = c.n
    assert IN13.K_R == CH.LP.K_RADIAL and IN13.RHO_CP == (CH.LP.C_CELL - IN13.C_CAN) / IN13.V_CELL
    ok("the coarse section is the archive's cross-section on a coarser mesh, at the draw's roll and contact")


def test_cheap_coarse_run_at_the_base_steps_is_stage17s_run():
    """E1c's run is Stage 17's run of the cross-section with both base steps multiplied by the rung's factor and
    nothing else changed: at factor 1 and rung 1 it returns what `stage17_models.run_section` returns, to the last
    digit; at factor 2 it makes half the base steps over the same time. Catches: another switch time, the kinetics
    or the trigger's history of another draw, a factor applied to one step only."""
    test, E = "M50_PT_Exp4", 7000.0
    draw = dict(MD.NOMINAL)
    sec = CH.coarse_section(draw, 1.0)
    want = MD.run_section(test, draw, E, t_end=4.0)
    got = CH.run_coarse(test, draw, E, sec, 1, t_end=4.0)
    for k in ("event", "t_s", "peak_C", "t_end_s"):
        assert got[k] == want[k], (k, got[k], want[k])
    assert got["base_steps"] == 400, got["base_steps"]
    two = CH.run_coarse(test, draw, E, sec, 2, t_end=4.0)
    assert two["base_steps"] == 200 and two["t_end_s"] == 4.0 and abs(two["peak_C"] - got["peak_C"]) < 0.5, two
    late = CH.run_coarse(test, draw, 0.0, CH.coarse_section(draw, 0.25), 5, t_end=40.0)
    assert late["base_steps"] == 600 + 20, late["base_steps"]          # 30 s of 0.05 s, then 10 s of 0.5 s
    ok("the coarse run at factor 1 is Stage 17's run, and a factor multiplies both base steps")


def test_cheap_ladder_takes_the_last_rung_before_the_first_that_leaves_five_per_cent():
    """The ladder's rule: the rungs are taken in order from the archive's own, and the model is the last rung before
    the first whose threshold at the nominal draw leaves 5 % of EX in either test, or does not end in a bracket. A
    rung that comes back within 5 % after one that left is not taken. Exactly 5 % stays. Catches: the coarsest
    passing rung taken across a failing one, one test's threshold checked alone, a rung with no bracket passed."""
    ex = {"M50_PT_Exp4": 7000.0, "M50_ST_Exp3": 10000.0}

    def rungs(*pairs):
        return [{"rung": k, "threshold_J": {"M50_PT_Exp4": a, "M50_ST_Exp3": b}} for k, (a, b) in enumerate(pairs)]
    allin = rungs((7000.0, 10000.0), (7100.0, 9900.0), (7300.0, 10400.0))
    assert CH.read_ladder(allin, ex)["chosen"] == 2
    third = rungs((7000.0, 10000.0), (7100.0, 9900.0), (7400.0, 10000.0), (7000.0, 10000.0))
    got = CH.read_ladder(third, ex)
    assert got["chosen"] == 1 and got["first_out"] == 2, got
    assert [r["within"] for r in got["rungs"]] == [True, True, False, True], got
    one_test = rungs((7000.0, 10000.0), (7000.0, 10600.0))
    assert CH.read_ladder(one_test, ex)["chosen"] == 0
    none = rungs((7000.0, 10000.0), (None, 10000.0), (7000.0, 10000.0))
    assert CH.read_ladder(none, ex)["chosen"] == 0
    edge = rungs((7000.0, 10000.0), (7350.0, 9500.0))
    assert CH.read_ladder(edge, ex)["chosen"] == 1 and abs(CH.read_ladder(edge, ex)["rungs"][1]["ratio"]["M50_PT_Exp4"] - 1.05) < 1e-12
    low = rungs((7000.0, 10000.0), (6649.0, 10000.0))
    assert CH.read_ladder(low, ex)["chosen"] == 0
    try:
        CH.read_ladder(rungs((7400.0, 10000.0)), ex)
    except ValueError as e:
        assert "first rung" in str(e), e
    else:
        raise AssertionError("a ladder whose first rung is out was read")
    ok("the ladder takes the last rung before the first that leaves 5 % of EX in either test")


def test_cheap_runner_refuses_a_draw_before_the_models_are_frozen():
    """A threshold of a cheap model at a draw other than the nominal is refused until the frozen record exists and
    names this code by its hash; the nominal draw is always allowed. Catches: a cheap model run at a draw before it
    is frozen, or after its code has changed."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "frozen.json")
        for model in ("E1", "E1c"):
            try:
                CH.runner(model, "M50_PT_Exp4", DRAW_OFF, frozen_path=path)
            except RuntimeError as e:
                assert "frozen" in str(e), e
            else:
                raise AssertionError("%s ran at a draw with no frozen record" % model)
        assert callable(CH.runner("E1", "M50_PT_Exp4", dict(MD.NOMINAL), frozen_path=path))
        json.dump({"E1c": {"refine": 0.25, "mult": 5}, "code_sha256": "0" * 64}, open(path, "w"))
        try:
            CH.runner("E1", "M50_PT_Exp4", DRAW_OFF, frozen_path=path)
        except RuntimeError as e:
            assert "changed" in str(e), e
        else:
            raise AssertionError("a cheap model ran at a draw under another code's frozen record")
        json.dump({"E1c": {"refine": 0.25, "mult": 5}, "code_sha256": CH.code_sha256()}, open(path, "w"))
        assert callable(CH.runner("E1", "M50_PT_Exp4", DRAW_OFF, frozen_path=path))
        assert callable(CH.runner("E1c", "M50_PT_Exp4", DRAW_OFF, frozen_path=path))
        assert CH.is_nominal(dict(MD.NOMINAL)) and not CH.is_nominal(DRAW_OFF)
        assert not CH.is_nominal(dict(MD.NOMINAL, h_c=2000.0001))
    ok("a cheap model is refused at a draw until it is frozen under this code's hash")


def test_cheap_runner_runs_each_model_as_it_is_defined():
    """E1's run at a draw is Stage 17's run of the cross-section handed the slab built at that draw; E1c's is the
    coarse run on the frozen rung's mesh with the frozen factor. Both return a run as A2's rule reads it. Catches:
    E1 run on the full section, E1c run at another rung than the frozen one."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "frozen.json")
        json.dump({"E1c": {"refine": 0.25, "mult": 5}, "code_sha256": CH.code_sha256()}, open(path, "w"))
        seen = {}
        keep_a, keep_b = MD.run_section, CH.run_coarse

        def fake_section(test, draw, E, sec=None, t_end=IN15.T_END):
            seen["E1"] = (test, draw, E, sec)
            return {"event": False, "t_s": None, "peak_C": 100.0, "t_end_s": t_end, "wall_s": 0.0}

        def fake_coarse(test, draw, E, sec, mult, t_end=IN15.T_END):
            seen["E1c"] = (test, draw, E, sec, mult)
            return {"event": True, "t_s": 50.0, "peak_C": 255.68, "t_end_s": 50.0, "wall_s": 0.0, "base_steps": 1}
        MD.run_section, CH.run_coarse = fake_section, fake_coarse
        try:
            out = CH.runner("E1", "M50_ST_Exp3", DRAW_OFF, frozen_path=path)(6500.0)
            out_c = CH.runner("E1c", "M50_ST_Exp3", DRAW_OFF, frozen_path=path)(6500.0)
        finally:
            MD.run_section, CH.run_coarse = keep_a, keep_b
        assert out["event"] is False and out_c["event"] is True
        t, dr, E, sec = seen["E1"]
        assert t == "M50_ST_Exp3" and dr == DRAW_OFF and E == 6500.0 and type(sec) is CH.Slab
        assert abs(sec.C_total / MD.section(DRAW_OFF).C_total - 1) < 1e-12 and sec.h_c == 800.0
        t, dr, E, sec, mult = seen["E1c"]
        assert type(sec) is S15.ReactiveSection and mult == 5 and sec.n == CH.coarse_section(DRAW_OFF, 0.25).n
        try:
            CH.runner("E2", "M50_ST_Exp3", DRAW_OFF, frozen_path=path)
        except ValueError as e:
            assert "E2" in str(e)
        else:
            raise AssertionError("an unknown model was given a runner")
    ok("each cheap model's run is the one its definition names")


# ------------------------------------------------------------------------------------------------ Part D's worker
import stage18_partd as PD               # noqa: E402


def _cheap_stand_ins(made):
    """Stand-ins for the two cheap models' runs: the made-up neighbour of the search's tests, its threshold moved by
    the draw's contact, the coarse cross-section's 300 J above the slab's, so that a run of one read as the other's
    shows. Each call is noted in `made` with what the model was given."""
    def slab_run(test, draw, E, sec=None, t_end=900.0):
        made.append(("E1", test, E, type(sec).__name__, None))
        return _stand_in(test, draw, E)

    def coarse_run(test, draw, E, sec, mult, t_end=900.0):
        made.append(("E1c", test, E, int(sec.n), mult))
        return _stand_in(test, dict(draw, h_c=draw["h_c"] + 300.0), E)
    return slab_run, coarse_run


def test_partd_units_are_stage17s_part_a_and_each_draw_is_its_records():
    """Part D's units are the draws of Stage 17's five samples in both tests, 2,500 of them, in Stage 17's own order
    of completion (in each test A and B draw by draw, which are the pool, then AK, AR, AC), each to be searched with
    both cheap models; a unit's draw is the draw of Stage 17's record of EX at that unit, so that each cheap threshold
    stands beside an EX at the very same draw, and a record whose draw does not give its own key is refused. Catches:
    a sample or a test left out, the pool not first, the draw taken from the lumped twin's record of another row or
    generated anew (two of Stage 17's 250 contacts do not regenerate here), a damaged record used."""
    u = PD.units()
    assert u == RUN17.units("A") and len(u) == 2500 and len(set(u)) == 2500
    assert u[:4] == [("M50_PT_Exp4", "A", 0), ("M50_PT_Exp4", "B", 0), ("M50_PT_Exp4", "A", 1), ("M50_PT_Exp4", "B", 1)]
    assert {x[1] for x in u[:500]} == {"A", "B"} and [x[1] for x in u[500:1250:250]] == ["AK", "AR", "AC"]
    assert PD.units(2)[10:] == [("M50_ST_Exp3", "A", 0), ("M50_ST_Exp3", "B", 0), ("M50_ST_Exp3", "A", 1),
                                ("M50_ST_Exp3", "B", 1), ("M50_ST_Exp3", "AK", 0), ("M50_ST_Exp3", "AK", 1),
                                ("M50_ST_Exp3", "AR", 0), ("M50_ST_Exp3", "AR", 1), ("M50_ST_Exp3", "AC", 0),
                                ("M50_ST_Exp3", "AC", 1)]
    assert PD.MODELS == ("E1", "E1c")
    thr = RUN17.thresholds("a")
    for test, s, i in (("M50_PT_Exp4", "AC", 7), ("M50_ST_Exp3", "AK", 249), ("M50_ST_Exp3", "B", 0)):
        d = PD.draw_for(thr, test, s, i)
        rec = thr[("section", test, s, i)]
        assert d == rec["draw"] and MD.draw_key(d) == rec["draw_key"], (test, s, i)
    a, ac = PD.draw_for(thr, "M50_PT_Exp4", "A", 7), PD.draw_for(thr, "M50_PT_Exp4", "AC", 7)
    assert ac["kin"] == a["kin"] and ac["k_r"] == a["k_r"] and ac["h_c"] != a["h_c"]
    assert ac["h_c"] == PD.draw_for(thr, "M50_PT_Exp4", "B", 7)["h_c"]
    bad = dict(thr)
    bad[("section", "M50_PT_Exp4", "A", 3)] = dict(thr[("section", "M50_PT_Exp4", "A", 3)],
                                                  draw=dict(a))
    try:
        PD.draw_for(bad, "M50_PT_Exp4", "A", 3)
    except RuntimeError as e:
        assert "M50_PT_Exp4" in str(e) and "A" in str(e) and "3" in str(e), e
    else:
        raise AssertionError("a record whose draw does not give its key was used")
    try:
        PD.draw_for({}, "M50_PT_Exp4", "A", 3)
    except RuntimeError as e:
        assert "no record" in str(e), e
    else:
        raise AssertionError("a unit with no record of EX was given a draw")
    ok("Part D's units are Stage 17's Part A, and each draw is its record's")


def test_partd_one_search_is_a2s_rule_on_the_frozen_model_under_its_own_name():
    """One threshold of a cheap model at a draw is A2's rule (from 8,000 J, steps of 1.5, closed to 1 % of the
    midpoint) over the frozen model's run, the slab through the cross-section's own run on a `Slab`, the coarse
    cross-section through `run_coarse` at the frozen rung (77 unknowns, steps 50 times longer); every run is one line
    of the run log under the model's own name, at the energy rounded to the microjoule; made again, the search reads
    every run and makes none; and a run of one model is never read as the other's at the same energy. On stand-ins
    for the two runs. Catches: a search by another rule or first energy, a run not recorded or recorded under the
    cross-section's name (so that EX's runs or the other model's answer for it), the coarse cross-section run at
    another rung, a restart that repeats runs."""
    saved = (MD.run_section, CH.run_coarse)
    tmp = tempfile.mkdtemp(prefix="s18pd_")
    made = []
    try:
        MD.run_section, CH.run_coarse = _cheap_stand_ins(made)
        draw = dict(DRAW_OFF)
        log = MD.RunLog(tmp, 1)
        r = PD.one("E1", "M50_ST_Exp3", draw, log=log, label="t")
        ref = MD.search(lambda E: _stand_in("M50_ST_Exp3", draw, E))
        assert ref["status"] == "bracket" and ref["n_runs"] == 8, ref
        for k in ("status", "lo_J", "hi_J", "E_J", "n_runs"):
            assert r[k] == ref[k], (k, r[k], ref[k])
        assert [x["E_J"] for x in r["runs"]] == [x["E_J"] for x in ref["runs"]]
        assert r["model"] == "E1" and r["test"] == "M50_ST_Exp3" and r["draw"] == draw and r["label"] == "t", r
        assert r["draw_key"] == MD.draw_key(draw) and abs(r["wall_s_of_runs_made"] - 0.5 * 8) < 1e-9, r
        assert len(made) == 8 and all(m[0] == "E1" and m[1] == "M50_ST_Exp3" and m[3] == "Slab" for m in made), made
        assert [m[2] for m in made] == [round(x["E_J"], 6) for x in ref["runs"]], made
        lines = [json.loads(x) for x in open(os.path.join(tmp, "runs_w1.jsonl"))]
        assert len(lines) == 8 and {x["model"] for x in lines} == {"E1"}, lines
        assert [x["E_run_J"] for x in lines] == [round(x["E_J"], 6) for x in ref["runs"]], lines
        assert all(x["test"] == "M50_ST_Exp3" and x["draw_key"] == r["draw_key"] and x["label"] == "t"
                   and x["draw"] == draw and x["machine"] == MD.machine() for x in lines), lines
        # the other model at the same draw: its own runs, under its own name, on the frozen rung
        rc = PD.one("E1c", "M50_ST_Exp3", draw, log=log, label="t")
        refc = MD.search(lambda E: _stand_in("M50_ST_Exp3", dict(draw, h_c=draw["h_c"] + 300.0), E))
        assert rc["E_J"] == refc["E_J"] and rc["E_J"] != r["E_J"] and rc["model"] == "E1c", (rc["E_J"], r["E_J"])
        cm = [m for m in made if m[0] == "E1c"]
        fz = CH.frozen()["E1c"]
        assert len(cm) == refc["n_runs"] and len(made) == 8 + refc["n_runs"], (len(cm), len(made))
        assert all(m[3] == CH.coarse_section(draw, fz["refine"]).n == 77 and m[4] == fz["mult"] == 50 for m in cm), cm
        lines = [json.loads(x) for x in open(os.path.join(tmp, "runs_w1.jsonl"))]
        assert [x["model"] for x in lines] == ["E1"] * 8 + ["E1c"] * refc["n_runs"], [x["model"] for x in lines]
        # made again by another worker: every run read, none made
        n = len(made)
        r2 = PD.one("E1", "M50_ST_Exp3", draw, log=MD.RunLog(tmp, 2), label="t")
        assert len(made) == n and all(x["from_record"] for x in r2["runs"]), "a recorded run was made again"
        assert r2["E_J"] == r["E_J"] and r2["wall_s_of_runs_made"] == 0.0, r2
        # without a log nothing is written and the search is the same
        r3 = PD.one("E1", "M50_ST_Exp3", draw)
        assert r3["E_J"] == r["E_J"] and len(made) == n + 8 and not any(x["from_record"] for x in r3["runs"])
        try:
            PD.one("section", "M50_ST_Exp3", draw)
        except ValueError as e:
            assert "section" in str(e)
        else:
            raise AssertionError("a model that is not one of Part D's cheap models was searched")
    finally:
        MD.run_section, CH.run_coarse = saved
    ok("one cheap threshold is A2's rule on the frozen model, recorded under the model's own name")


def test_partd_worker_partition_stop_file_restart_and_records():
    """A worker K of W takes the units at positions K - 1 modulo W and searches both cheap models at each; it stops
    before its next search once the stop file exists; started again it makes no search again; each search is one
    line with the model, the test, the sample, the row, Stage 17's draw and the bracket; a search that fails is
    recorded as failed with the energy and the error and is not made again; and a worker's first act is one short
    run of each model at the nominal draw, recorded as warm-up and kept out of the run log. On stand-ins, with two
    draws of each sample. Catches: a unit or a model left out or searched twice, a worker that ignores the stop file,
    a restart that repeats searches, a failed search dropped or repeated, the warm-up counted among a search's runs."""
    saved = (MD.run_section, CH.run_coarse, PD.RUNS, PD.STOP)
    tmp = tempfile.mkdtemp(prefix="s18pdw_")
    made = []
    thr = RUN17.thresholds("a")
    try:
        slab_run, coarse_run = _cheap_stand_ins(made)

        def coarse_or_fail(test, draw, E, sec, mult, t_end=900.0):
            if test == "M50_ST_Exp3" and draw == thr[("section", "M50_ST_Exp3", "AR", 1)]["draw"] and t_end == 900.0:
                raise FloatingPointError("the step broke")
            return coarse_run(test, draw, E, sec, mult, t_end)
        MD.run_section, CH.run_coarse = slab_run, coarse_or_fail
        PD.RUNS, PD.STOP = tmp, os.path.join(tmp, "STOP")
        open(PD.STOP, "w").close()
        PD.work(1, 2, n=2)
        assert PD.searches() == {}, "a worker made a search although the stop file exists"
        os.remove(PD.STOP)
        PD.work(1, 2, n=2)
        got = PD.searches()
        want1 = [(m, t, s, i) for t, s, i in RUN17.mine(PD.units(2), 1, 2) for m in PD.MODELS]
        assert sorted(got) == sorted(want1) and len(got) == 20, len(got)
        n1 = len(made)
        PD.work(2, 2, n=2)
        PD.work(1, 2, n=2)
        got = PD.searches()
        lines = RUN17.read_lines(os.path.join(tmp, "srch_w*.jsonl"))
        assert sorted(got) == sorted((m, t, s, i) for t, s, i in PD.units(2) for m in PD.MODELS)
        assert len(got) == 40 and len(lines) == 40, (len(got), len(lines))
        rec = got[("E1", "M50_PT_Exp4", "AK", 1)]
        assert rec["draw"] == thr[("section", "M50_PT_Exp4", "AK", 1)]["draw"] and rec["status"] == "bracket", rec
        assert rec["draw_key"] == thr[("section", "M50_PT_Exp4", "AK", 1)]["draw_key"] and rec["worker"] in (1, 2)
        assert rec["lo_J"] < 7060.0 + rec["draw"]["h_c"] - 2000.0 <= rec["hi_J"] and rec["n_runs"] == len(rec["runs"])
        assert isinstance(rec["runs"][0], list) and len(rec["runs"][0]) == 6 and rec["machine"] == MD.machine(), rec
        assert rec["label"] == "partD_AK_1" and "finished_utc" in rec, rec
        c = got[("E1c", "M50_PT_Exp4", "AK", 1)]
        assert abs((c["lo_J"] + c["hi_J"]) / 2 - (rec["lo_J"] + rec["hi_J"]) / 2 - 300.0) < 0.02 * c["E_J"], (c, rec)
        f = got[("E1c", "M50_ST_Exp3", "AR", 1)]
        assert f["status"] == "failed" and f["failed_at_J"] == 8000.0 and "the step broke" in f["error"], f
        assert got[("E1", "M50_ST_Exp3", "AR", 1)]["status"] == "bracket"
        # the restart of worker 1 made nothing again, the failed search included
        n_all = len(made)
        PD.work(1, 2, n=2)
        PD.work(2, 2, n=2)
        assert len(made) == n_all + 4 and len(RUN17.read_lines(os.path.join(tmp, "srch_w*.jsonl"))) == 40, len(made)
        # the warm-up: one short run of each model at the nominal draw at every start, none of them in the run log
        warm = [m for m in made if m[2] == 0.0]
        assert len(warm) == 2 * 6 and {m[0] for m in warm} == {"E1", "E1c"}, warm
        runs = RUN17.read_lines(os.path.join(tmp, "runs_w*.jsonl"))
        assert all(x["E_run_J"] > 0.0 for x in runs) and len(runs) == sum(r["n_runs"] for r in got.values()), len(runs)
        assert f["n_runs"] == 0 and f["runs"] == [], f
        assert sorted(json.load(open(os.path.join(tmp, "warm_up_w%d.json" % k)))["worker"] for k in (1, 2)) == [1, 2]
        assert n1 > 0
    finally:
        MD.run_section, CH.run_coarse, PD.RUNS, PD.STOP = saved
    ok("Part D's worker: the partition, the stop file, the restart, the failed search and the warm-up")


# ------------------------------------------------------------------------------------------------ the laptop's launcher
import stage18_laptop as LP              # noqa: E402

PT18, ST18 = MD.TESTS


def _as_made(rec):
    """A search as the code returns it, from its record: the runs as dictionaries."""
    out = json.loads(json.dumps(rec))
    out["runs"] = [{"E_J": x[0], "event": x[1], "t_s": x[2], "peak_C": x[3], "wall_s": x[4], "from_record": False}
                   for x in rec["runs"]]
    return out


def test_laptop_check_compares_a_search_with_its_record():
    """The laptop's check passes a search that repeats its record: the same status, bracket, energies and outcomes,
    each time of C8 within 0.01 s and each peak within 0.01 K (D45 (1)), and for the one search also the need's
    status, ends and whether it is the threshold's; it fails one that differs in any of these or by more than either
    tolerance, or that has a run more or fewer. On PT-Exp4's record at the nominal draw. Catches: a tolerance not
    applied, the energies, the outcomes or the bracket not compared, the need not compared, the runs' count not
    compared."""
    ref = RUN.searches("a0")[("nominal", PT18)]

    def res(run=None, thr=None, need=None, drop=False):
        r = json.loads(json.dumps(ref))
        if run is not None:
            r["runs"][run[0]][run[1]] = run[2]
        r["threshold"].update(thr or {})
        if need == "none":
            r["need"] = None
        else:
            r["need"].update(need or {})
        if drop:
            r["runs"] = r["runs"][:-1]
        return r
    c = LP.compare_search(res(), ref)
    assert c["passed"] and c["t_C8_largest_difference_s"] == 0.0 and c["peak_largest_difference_K"] == 0.0, c
    c = LP.compare_search(res(run=(0, 2, ref["runs"][0][2] + 0.006)), ref)
    assert c["passed"] and abs(c["t_C8_largest_difference_s"] - 0.006) < 1e-9, c
    c = LP.compare_search(res(run=(1, 3, ref["runs"][1][3] - 0.009)), ref)
    assert c["passed"] and abs(c["peak_largest_difference_K"] - 0.009) < 1e-9, c
    assert not LP.compare_search(res(run=(0, 2, ref["runs"][0][2] + 0.02)), ref)["passed"]
    assert not LP.compare_search(res(run=(1, 3, ref["runs"][1][3] + 0.02)), ref)["passed"]
    assert not LP.compare_search(res(run=(2, 0, ref["runs"][2][0] + 0.5)), ref)["passed"]
    assert not LP.compare_search(res(run=(1, 1, not ref["runs"][1][1])), ref)["passed"]
    assert not LP.compare_search(res(thr={"hi_J": ref["threshold"]["hi_J"] + 1.0}), ref)["passed"]
    assert not LP.compare_search(res(thr={"lo_J": ref["threshold"]["lo_J"] - 1.0}), ref)["passed"]
    assert not LP.compare_search(res(thr={"status": "failed"}), ref)["passed"]
    assert not LP.compare_search(res(need={"lo_J": ref["need"]["lo_J"] - 1.0}), ref)["passed"]
    assert not LP.compare_search(res(need={"hi_J": ref["need"]["hi_J"] + 1.0}), ref)["passed"]
    assert not LP.compare_search(res(need={"status": "not_monotone"}), ref)["passed"]
    assert not LP.compare_search(res(need={"at_threshold": True}), ref)["passed"]
    assert not LP.compare_search(res(need="none"), ref)["passed"]
    assert not LP.compare_search(res(drop=True), ref)["passed"]
    # a threshold alone (a cheap model's): the same comparison without a need
    lad = json.load(open(LP.LADDER))["E1_nominal"][ST18]
    assert LP.compare(lad, lad)["passed"]
    worse = json.loads(json.dumps(lad))
    worse["runs"][3][3] += 0.011
    assert not LP.compare(worse, lad)["passed"] and LP.compare(worse, lad)["same_status_bracket_energies_outcomes"]
    # two runs that must be one: equal to the last digit, or not the same
    a = {"event": False, "t_s": None, "peak_C": 61.234567890123, "t_end_s": 5.0, "wall_s": 1.0}
    assert LP.same_run(a, dict(a, wall_s=2.0))
    assert not LP.same_run(a, dict(a, peak_C=np.nextafter(a["peak_C"], 100.0)))
    assert not LP.same_run(a, dict(a, event=True)) and not LP.same_run(a, dict(a, t_end_s=4.99))
    b = dict(a, event=True, t_s=3.2)
    assert LP.same_run(b, dict(b)) and not LP.same_run(b, dict(b, t_s=np.nextafter(3.2, 4.0)))
    ok("the laptop check's comparison of a search with its record")


def _check_stand_ins(change=None):
    """Stand-ins for every run of the laptop's check, each repeating its record; `change` names one case to spoil.
    Returns the stand-ins and a list the calls are noted in."""
    a0 = RUN.searches("a0")[("nominal", PT18)]
    lad = json.load(open(LP.LADDER))
    calls = []

    def ex_one(test, draw, log=None, label=None, known=None):
        calls.append(("EX", test, draw))
        r = _as_made(a0)
        if change == "EX":
            r["need"]["hi_J"] += 1.0
        return r

    def cheap_one(model, test, draw, log=None, label=None):
        calls.append((model, test, draw))
        rec = lad["E1_nominal"][test] if model == "E1" else lad["leg2"]["rungs"][lad["leg2"]["chosen"]]["searches"][test]
        r = dict(_as_made(dict(rec, runs=[x + [False] for x in rec["runs"]])), wall_s_this_call=1.0)
        if change == (model, test):
            r["runs"][0]["peak_C"] += 0.02
        return r

    def full_run(test, draw, E, sec=None, t_end=900.0):
        calls.append(("full", test, draw, E, t_end))
        return {"event": False, "t_s": None, "peak_C": 61.5, "t_end_s": t_end, "wall_s": 1.0}

    def coarse_run(test, draw, E, sec, mult, t_end=900.0):
        calls.append(("coarse", test, draw, E, t_end, int(sec.n), mult))
        return {"event": False, "t_s": None, "peak_C": 61.5 + (1e-9 if change == "same" else 0.0), "t_end_s": t_end,
                "wall_s": 2.0}
    return (ex_one, cheap_one, full_run, coarse_run), calls


def test_laptop_check_passes_only_when_every_case_does():
    """Before any run on the laptop: PT-Exp4's one search at the nominal draw must repeat Part A0's record, each
    cheap model's threshold at the nominal draw in both tests must repeat the ladder's record, and the coarse
    cross-section's run at refinement 1 and factor 1 must equal the cross-section's own run to the last digit at an
    off-centre draw of the design, whose kinetics are read by their index from the publisher's files (D216 (5)).
    The check passes only when all six cases do, writes its record, and once passed is not made again. On stand-ins
    for the runs. Catches: a case left out, the check passed when one case fails, the identity made at the nominal
    draw (where the files are never read) or compared within a tolerance, a passed check made again."""
    saved = (LP.RUN.one, LP.PD.one, MD.run_section, CH.run_coarse, LP.CHECK)
    tmp = tempfile.mkdtemp(prefix="s18chk_")
    try:
        LP.CHECK = os.path.join(tmp, "check.json")
        for change in ("EX", ("E1", PT18), ("E1", ST18), ("E1c", PT18), ("E1c", ST18), "same"):
            (LP.RUN.one, LP.PD.one, MD.run_section, CH.run_coarse), calls = _check_stand_ins(change)
            assert LP.check() is False, change
            out = json.load(open(LP.CHECK))
            failed = [k for k, c in out["cases"].items() if not c["passed"]]
            assert out["passed"] is False and len(failed) == 1 and len(out["cases"]) == 6, (change, failed)
        (LP.RUN.one, LP.PD.one, MD.run_section, CH.run_coarse), calls = _check_stand_ins()
        assert LP.check() is True
        out = json.load(open(LP.CHECK))
        assert out["passed"] is True and sorted(out["cases"]) == sorted(
            ["EX_M50_PT_Exp4", "E1_M50_PT_Exp4", "E1_M50_ST_Exp3", "E1c_M50_PT_Exp4", "E1c_M50_ST_Exp3",
             "coarse_run_is_the_sections_run"]), out["cases"].keys()
        assert out["machine"] == MD.machine() and out["tolerances"] == {"t_C8_s": 0.01, "peak_K": 0.01}, out
        searched = [c for c in calls if c[0] in ("EX", "E1", "E1c")]
        assert all(c[2] == MD.NOMINAL for c in searched) and len(searched) == 5, searched
        full = [c for c in calls if c[0] == "full"]
        coarse = [c for c in calls if c[0] == "coarse"]
        D = RUN.read_design()
        off = RUN.draw_of(D, 0, PT18)
        assert len(full) == 1 and len(coarse) == 1 and full[0][1:4] == (PT18, off, 8000.0) and full[0][4] == 5.0, full
        assert coarse[0][1:5] == (PT18, off, 8000.0, 5.0) and coarse[0][5] == MD.section(off).n == 3108, coarse
        assert coarse[0][6] == 1 and isinstance(off["kin"], list) and off != MD.NOMINAL, (coarse, off)
        n = len(calls)
        assert LP.check() is True and len(calls) == n, "a check that had passed was made again"
    finally:
        LP.RUN.one, LP.PD.one, MD.run_section, CH.run_coarse, LP.CHECK = saved
    ok("the laptop's check passes only when all six cases do")


def _part_a_records(d, n, tests, hours_each=0.0, host="LAPTOP-L491N5O5"):
    """Stand-in records of Part A in folder d/parta: a search line for each (joint draw, test), and one run line of
    hours_each hours for each."""
    os.makedirs(os.path.join(d, "parta"), exist_ok=True)
    with open(os.path.join(d, "parta", "srch_w1.jsonl"), "a") as fh, \
            open(os.path.join(d, "parta", "runs_w1.jsonl"), "a") as fr:
        for i in range(n):
            for t in tests:
                fh.write(json.dumps({"i": i, "test": t, "threshold": {"status": "bracket"}, "need": None,
                                     "finished_utc": "2026-12-12T20:00:00Z"}) + "\n")
                fr.write(json.dumps({"model": "section", "test": t, "draw_key": "k%d" % i, "E_run_J": 8000.0,
                                     "label": "partA_%d" % i, "out": {"wall_s": hours_each * 3600.0},
                                     "machine": {"host": host}, "finished_utc": "2026-12-12T20:00:00Z"}) + "\n")


def test_laptop_phases_end_and_the_workers_are_split():
    """Part A has ended on the laptop when every test of each of the n joint draws is recorded, or when its runs have
    passed the 200 core-hours of the rule, counted as D203 (5) counts them, after which its workers start no search;
    Part D is complete when both cheap models are recorded at all 2,500 units. The phases still due run side by
    side, Part D on two of the workers and Part A on the rest, and a phase that is alone has them all. The workers
    are those asked for, never more than the brief's 20, and no more than the free memory allows at 0.4 GB each with
    2 GB left free; at least one. Each worker's command is its part's own, Part A's with the number of joint draws.
    Catches: Part A taken as ended at part of its searches or not ended at the limit, Part D complete at one model,
    more than 20 workers, the memory not consulted, Part D given Part A's cores, a command without the number of
    joint draws."""
    saved = (RUN.RUNS, LP.PD.RUNS, LP.L5.mem_gb)
    tmp = tempfile.mkdtemp(prefix="s18ph_")
    try:
        RUN.RUNS, LP.PD.RUNS = tmp, os.path.join(tmp, "partd")
        assert LP.n_joint_draws() == 100
        assert LP.a_ended(2) is False and LP.d_complete() is False and LP.due(2) == ["A", "D"]
        _part_a_records(tmp, 2, IN15.TEST_ORDER[:15])
        assert LP.a_ended(2) is False, "Part A taken as ended with a test of each joint draw missing"
        _part_a_records(tmp, 2, IN15.TEST_ORDER[15:])
        assert LP.a_ended(2) is True and LP.a_ended(3) is False and LP.due(2) == ["D"] and LP.due(3) == ["A", "D"]
        _part_a_records(tmp, 1, ["M50_PT_Exp1"], hours_each=250.0)       # 250 laptop hours count as 178.6
        assert LP.a_ended(3) is False, "the laptop's hours counted as they were measured"
        _part_a_records(tmp, 1, ["M50_PT_Exp1"], hours_each=31.0)        # 281 laptop hours count as 200.7
        assert LP.a_ended(3) is True, "Part A not ended although its runs have passed the limit"
        os.makedirs(LP.PD.RUNS)
        with open(os.path.join(LP.PD.RUNS, "srch_w1.jsonl"), "w") as fh:
            for t, s, i in LP.PD.units():
                fh.write(json.dumps({"model": "E1", "test": t, "sample": s, "i": i, "status": "bracket"}) + "\n")
        assert LP.d_complete() is False, "Part D taken as complete with one model"
        with open(os.path.join(LP.PD.RUNS, "srch_w2.jsonl"), "w") as fh:
            for t, s, i in LP.PD.units()[:-1]:
                fh.write(json.dumps({"model": "E1c", "test": t, "sample": s, "i": i, "status": "failed"}) + "\n")
        assert LP.d_complete() is False and LP.due(2) == ["D"]
        with open(os.path.join(LP.PD.RUNS, "srch_w2.jsonl"), "a") as fh:
            t, s, i = LP.PD.units()[-1]
            fh.write(json.dumps({"model": "E1c", "test": t, "sample": s, "i": i, "status": "bracket"}) + "\n")
        assert LP.d_complete() is True and LP.due(2) == [] and LP.due(3) == []
        # the split
        assert LP.split(["A", "D"], 20) == {"A": 18, "D": 2} and LP.split(["A"], 20) == {"A": 20}
        assert LP.split(["D"], 20) == {"D": 20} and LP.split(["A", "D"], 3) == {"A": 1, "D": 2}
        assert LP.split(["A", "D"], 2) == {"A": 1, "D": 1} and LP.split(["A", "D"], 1) == {"A": 1}
        assert LP.split([], 20) == {}
        # the workers
        LP.L5.mem_gb = lambda: (31.6, 19.2)
        assert [LP.workers(w) for w in (20, 24, 12, 0)] == [20, 20, 12, 1]
        LP.L5.mem_gb = lambda: (31.6, 6.6)
        assert LP.workers(20) == 11
        LP.L5.mem_gb = lambda: (31.6, 2.1)
        assert LP.workers(20) == 1
        # the commands
        assert LP.commands("A", 2, 100) == [
            ("A_w01", ["stage18_run.py", "work", "--worker", "1", "--of", "2", "--n", "100"]),
            ("A_w02", ["stage18_run.py", "work", "--worker", "2", "--of", "2", "--n", "100"])]
        assert LP.commands("D", 1, 100) == [("D_w01", ["stage18_partd.py", "work", "--worker", "1", "--of", "1"])]
    finally:
        RUN.RUNS, LP.PD.RUNS, LP.L5.mem_gb = saved
    ok("the laptop's phases: when each has ended, the split of the workers and their commands")


def _laptop18_loop(ends, stop_before_round=None, want=20):
    """Runs the laptop's loop with every process stood in for. ends: {phase: the round of launches after which it
    has ended} (absent: never). Returns the launches, one {phase: workers} for each round, and the loop's record."""
    names = ("launch", "monitor", "make_zip", "due", "workers")
    saved = {k: getattr(LP, k) for k in names}
    saved_stop = RUN.STOP
    tmp = tempfile.mkdtemp(prefix="s18loop_")
    st = {"launches": [], "zips": 0}

    def due(n=None):
        if stop_before_round is not None and len(st["launches"]) == stop_before_round - 1:
            open(RUN.STOP, "w").close()
        return [p for p in ("A", "D") if len(st["launches"]) < ends.get(p, 10 ** 9)]

    def launch(counts, n_draws):
        st["launches"].append(dict(counts))
        return [7]
    try:
        RUN.STOP = os.path.join(tmp, "stage18_STOP")
        LP.launch, LP.due, LP.workers = launch, due, lambda w: w
        LP.monitor = lambda pids, limits=None: None
        LP.make_zip = lambda: st.__setitem__("zips", st["zips"] + 1)
        out = LP.run_phases(want, 100)
    finally:
        for k, v in saved.items():
            setattr(LP, k, v)
        RUN.STOP = saved_stop
    return st, out


def test_laptop_loop_runs_the_two_parts_side_by_side_at_most_twice_each():
    """The laptop's loop: Part A and Part D are started together, Part D on two workers and Part A on the rest, so
    that neither waits for the other; when the round's processes have ended, a part not yet ended is started once
    more, alone with every worker or beside the other; a part not ended after two starts is not started a third
    time, the window says so, and the other part is not held up by it; the stop file ends the loop before the next
    round; the records are zipped after every round. Catches: Part A started only after Part D, a part started a
    third time, a part that cannot end stopping the other, a round started after the stop file appears."""
    st, out = _laptop18_loop({"A": 1, "D": 1})
    assert st["launches"] == [{"A": 18, "D": 2}] and out["complete"] and out["notes"] == [] and st["zips"] == 1, st
    assert out["phase_starts"] == {"A": 1, "D": 1}, out
    st, out = _laptop18_loop({"A": 1, "D": 2})
    assert st["launches"] == [{"A": 18, "D": 2}, {"D": 20}] and out["complete"], st
    st, out = _laptop18_loop({"A": 2, "D": 1})
    assert st["launches"] == [{"A": 18, "D": 2}, {"A": 20}] and out["complete"] and st["zips"] == 2, st
    st, out = _laptop18_loop({"A": 2})
    assert st["launches"] == [{"A": 18, "D": 2}, {"A": 18, "D": 2}] and not out["complete"], st
    assert len(out["notes"]) == 1 and "Part D" in out["notes"][0] and "Tell Claude" in out["notes"][0], out
    st, out = _laptop18_loop({"D": 1})
    assert st["launches"] == [{"A": 18, "D": 2}, {"A": 20}] and not out["complete"] and len(out["notes"]) == 1, st
    st, out = _laptop18_loop({"D": 3}, want=1)        # one worker: Part A alone, twice; then Part D is not held up
    assert st["launches"] == [{"A": 1}, {"A": 1}, {"D": 1}] and not out["complete"], st
    assert len(out["notes"]) == 1 and "Part A" in out["notes"][0] and out["phase_starts"] == {"A": 2, "D": 1}, out
    st, out = _laptop18_loop({"A": 3, "D": 3}, stop_before_round=2)
    assert st["launches"] == [{"A": 18, "D": 2}] and not out["complete"], st
    assert any("stage18_STOP" in x for x in out["notes"]), out
    st, out = _laptop18_loop({"A": 1, "D": 1}, stop_before_round=1)
    assert st["launches"] == [] and st["zips"] == 0, st
    ok("the laptop's loop: the two parts side by side, each started at most twice")


def test_laptop_one_window_and_what_it_needs():
    """A second window of the launcher, while the first one's process lives, starts nothing; once that process has
    ended a new window goes on; and a window that lacks a file the runs need (the publisher's kinetics files, the
    two-cell solver, Stage 17's records, the design, the frozen record) names it and starts nothing. Catches: two
    windows each starting the workers, so that every search is made twice; runs started without the kinetics
    files, each failing at its first draw."""
    import subprocess
    saved = (LP.LOCK, LP.check, LP.NEEDS, RUN.STOP)
    tmp = tempfile.mkdtemp(prefix="s18win_")
    calls = []
    try:
        LP.LOCK = os.path.join(tmp, "stage18_laptop_workers.json")
        RUN.STOP = os.path.join(tmp, "stage18_STOP")
        LP.NEEDS = []
        LP.check = lambda: calls.append("check") or False
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        json.dump({"phases": {"A": 0}, "started_utc": now, "workers": 0, "pids": [],
                   "launcher": {"pid": os.getppid(), "started_utc": now}}, open(LP.LOCK, "w"))
        assert LP.main() == 0 and calls == [], calls
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        json.dump({"phases": {"A": 0}, "started_utc": now, "workers": 0, "pids": [],
                   "launcher": {"pid": p.pid, "started_utc": now}}, open(LP.LOCK, "w"))
        assert LP.main() == 1 and calls == ["check"], calls
        assert json.load(open(LP.LOCK))["launcher"]["pid"] == os.getpid()
        LP.NEEDS = [os.path.join(tmp, "not_there.csv")]
        assert LP.main() == 1 and calls == ["check"], "the check was made although a needed file is missing"
    finally:
        LP.LOCK, LP.check, LP.NEEDS, RUN.STOP = saved
    need = [os.path.relpath(f, LP.REPO).replace(os.sep, "/") for f in LP.NEEDS]
    for f in ("inputs/kinetics/supplementary/An_Ele.csv", "inputs/kinetics/supplementary/NCM811.csv",
              "inputs/kinetics/supplementary/Separator.csv", "external/m50-two-cell-pilot/src/lumped_two_cell.py",
              "results/stage18_design.json", "results/stage18_cheap_frozen.json", "results/stage18_cheap_ladder.json",
              "results/stage18_a0_costs.json", "results/stage17_runs/parta/thr_w1.jsonl",
              "results/stage18_runs/a0/srch_w1.jsonl"):
        assert f in need, f
    ok("one window of the launcher at a time, and none without the files the runs need")


def test_laptop_zip_holds_this_computers_records_only():
    """The zip the window makes holds the records made on this computer for Stage 18: Part A's and Part D's search
    and run lines and warm-ups, the logs, the lock, the check and the joint draws' ignition temperatures; and not
    Part A0's records, which were made on the cloud machine and are in the repository. Catches: a part's records
    left out of the zip, the kinetics' summary left out of it, the repository's own records sent back as the
    laptop's."""
    import zipfile
    saved = (RUN.RUNS, LP.PD.RUNS, LP.LOGS, LP.LOCK, LP.CHECK, LP.ZIP, LP.REPO, LP.TG.OUT)
    tmp = tempfile.mkdtemp(prefix="s18zip_")
    try:
        LP.REPO = tmp
        RUN.RUNS = os.path.join(tmp, "results", "stage18_runs")
        LP.PD.RUNS = os.path.join(RUN.RUNS, "partd")
        LP.LOGS = os.path.join(tmp, "results", "stage18_logs")
        LP.LOCK = os.path.join(tmp, "results", "stage18_laptop_workers.json")
        LP.CHECK = os.path.join(tmp, "results", "stage18_laptop_check.json")
        LP.ZIP = os.path.join(tmp, "out.zip")
        LP.TG.OUT = os.path.join(tmp, "results", "stage18_tign.json")
        files = ["results/stage18_runs/parta/srch_w01.jsonl", "results/stage18_runs/parta/runs_w01.jsonl",
                 "results/stage18_runs/partd/srch_w2.jsonl", "results/stage18_runs/partd/runs_w2.jsonl",
                 "results/stage18_runs/partd/warm_up_w2.json", "results/stage18_logs/laptop_x_A_w01.log",
                 "results/stage18_laptop_workers.json", "results/stage18_laptop_check.json",
                 "results/stage18_tign.json"]
        for f in files + ["results/stage18_runs/a0/srch_w1.jsonl", "results/stage18_design.json"]:
            os.makedirs(os.path.dirname(os.path.join(tmp, f)), exist_ok=True)
            open(os.path.join(tmp, f), "w").write("x\n")
        LP.make_zip()
        names = sorted(n.replace("\\", "/") for n in zipfile.ZipFile(LP.ZIP).namelist())
        assert names == sorted(files), names
    finally:
        RUN.RUNS, LP.PD.RUNS, LP.LOGS, LP.LOCK, LP.CHECK, LP.ZIP, LP.REPO, LP.TG.OUT = saved
    ok("the laptop's zip holds this computer's records of Stage 18 and nothing else")


# ------------------------------------------------------------------------------------------------ Part C
import stage18_partc as PC               # noqa: E402

_PC_A = [6000.0, 7000.0, 8000.0, 6500.0]
_PC_B = [7500.0, 6800.0, 7200.0, 9000.0]
_PC_AK = [6100.0, 7100.0, 7900.0, 6400.0]
_PC_AR = [7400.0, 6900.0, 7000.0, 8800.0]
_PC_AC = [6000.0, 7000.0, 8000.0, 6500.0]
_PC_MU, _PC_SIGMA = math.log(7000.0), 0.25


def _pc_g(e, mu=_PC_MU, sigma=_PC_SIGMA):
    """P(D >= e) for a log-normal D, by the plain formula."""
    if e <= 0.0:
        return 1.0
    if e == float("inf"):
        return 0.0
    return 0.5 * math.erfc((math.log(e) - mu) / (sigma * math.sqrt(2.0)))


def test_partc_margin_shares_are_stage17s_over_the_margins_variance():
    """Part C item 2: the margin ln D - ln EX has the variance sigma^2 + V, V the variance of ln EX over the pool of A
    and B; the delivered heat owns sigma^2 of it, first-order and total alike, and each group of the model's inputs
    owns Stage 17's estimate for ln EX, taken over the margin's variance. Worked here by the plain formulas on four
    rows. A row whose threshold is 0 J or was never found has no logarithm: it is left out of all five samples and
    counted.
    Catches: the shares of ln EX left over their own variance; the spread taken for its square; the shares taken on EX
    in joules; a row without a logarithm entering, or left out and not counted."""
    A, B, AK, AR, AC = _PC_A, _PC_B, _PC_AK, _PC_AR, _PC_AC
    sigma = 0.3
    la, lb = [math.log(x) for x in A], [math.log(x) for x in B]
    lab = [[math.log(x) for x in S] for S in (AK, AR, AC)]
    pool = la + lb
    m = sum(pool) / 8.0
    V = sum((x - m) ** 2 for x in pool) / 7.0
    c = (sum(pool) + sum(sum(S) for S in lab)) / 20.0
    VM = sigma ** 2 + V
    first = [sum((lb[i] - c) * (S[i] - la[i]) for i in range(4)) / 4.0 / VM for S in lab]
    total = [sum((la[i] - S[i]) ** 2 for i in range(4)) / 4.0 / (2.0 * VM) for S in lab]
    out = PC.margin_shares(A, B, [AK, AR, AC], sigma)
    assert abs(out["variance_of_ln_EX"] - V) < 1e-14 and abs(out["variance_of_the_margin"] - VM) < 1e-14
    assert abs(out["D"] - sigma ** 2 / VM) < 1e-14
    assert max(abs(a - b) for a, b in zip(out["first_order"], first)) < 1e-14, (out["first_order"], first)
    assert max(abs(a - b) for a, b in zip(out["total"], total)) < 1e-14, (out["total"], total)
    assert out["total"][2] == 0.0 and out["draws_used"] == 4 and out["draws_left_out"] == 0
    assert abs(out["D"] - 0.850980) < 5e-7 and abs(out["first_order"][1] - 0.192992) < 5e-7, out
    # no spread: Stage 17's shares of ln EX as they are, and nothing for the delivered heat
    z = PC.margin_shares(A, B, [AK, AR, AC], 0.0)
    assert z["D"] == 0.0 and abs(z["first_order"][1] - first[1] * VM / V) < 1e-13
    # a threshold of 0 J and one never found: both rows are left out of all five samples, and counted
    A2, B2 = A + [0.0, 7000.0], B + [7000.0, 7100.0]
    AB2 = [AK + [6900.0, 7000.0], AR + [7000.0, float("inf")], AC + [7000.0, 7000.0]]
    out2 = PC.margin_shares(A2, B2, AB2, sigma)
    assert out2["draws_used"] == 4 and out2["draws_left_out"] == 2
    assert abs(out2["D"] - out["D"]) < 1e-14 and out2["first_order"] == out["first_order"]
    ok("the margin's shares: Stage 17's for ln EX over sigma^2 + V, sigma^2 for the delivered heat")


def test_partc_outcome_shares_by_hand():
    """Part C item 3: the outcome is 1 where D >= EX. With D integrated out, g = P(D >= EX) at a draw of the model's
    inputs, P its mean over the pool and P (1 - P) the outcome's variance. A group's first-order share is Stage 17's
    estimator on g over the outcome's variance; its total share is half the mean of |g(A) - g(A with the group from
    B)|, the chance that the outcome changes when the group alone is drawn again; the delivered heat's first-order
    share is the variance of the pool's distribution function at D, (mean over pairs of min(g_i, g_j) - P^2), and its
    total share the mean of g (1 - g), each over P (1 - P). A threshold of 0 J has g = 1 and one above every energy
    g = 0, and both rows enter. Worked here on four rows by the plain formulas.
    Catches: a share taken over the variance of g; a group's total share from squared differences; the delivered
    heat's first-order share from products in place of minima, or its total share as 1 less its first-order one; P
    over A alone; a row at 0 J or above every energy left out."""
    A, B, AK, AR, AC = _PC_A, _PC_B, _PC_AK, _PC_AR, _PC_AC
    gA, gB = [_pc_g(e) for e in A], [_pc_g(e) for e in B]
    gAB = [[_pc_g(e) for e in S] for S in (AK, AR, AC)]
    pool = gA + gB
    P = sum(pool) / 8.0
    VY = P * (1.0 - P)
    c = (sum(pool) + sum(sum(S) for S in gAB)) / 20.0
    first = [sum((gB[i] - c) * (S[i] - gA[i]) for i in range(4)) / 4.0 / VY for S in gAB]
    total = [sum(abs(gA[i] - S[i]) for i in range(4)) / 4.0 / (2.0 * VY) for S in gAB]
    d_first = (sum(min(a, b) for a in pool for b in pool) / 64.0 - P * P) / VY
    d_total = sum(g * (1.0 - g) for g in pool) / 8.0 / VY
    out = PC.outcome_shares(A, B, [AK, AR, AC], _PC_MU, _PC_SIGMA)
    assert abs(out["P"] - P) < 1e-14 and abs(out["variance_of_the_outcome"] - VY) < 1e-14
    assert max(abs(a - b) for a, b in zip(out["first_order"], first)) < 1e-13, (out["first_order"], first)
    assert max(abs(a - b) for a, b in zip(out["total"], total)) < 1e-13, (out["total"], total)
    assert abs(out["D_first_order"] - d_first) < 1e-13 and abs(out["D_total"] - d_total) < 1e-13, out
    assert out["total"][2] == 0.0 and out["draws_used"] == 4 and out["draws_left_out"] == 0
    assert abs(P - 0.461799) < 5e-7 and abs(d_first - 0.614868) < 5e-7 and abs(d_total - 0.884278) < 5e-7, \
        (P, d_first, d_total)
    assert abs(total[1] - 0.493920) < 5e-7 and abs(first[1] - 0.166442) < 5e-7, (total, first)
    # four values of g set by hand: 0.2, 0.4, 0.6, 0.8
    q = [0.2, 0.4, 0.6, 0.8]
    e = [math.exp(_PC_MU - _PC_SIGMA * x) for x in (-0.8416212335729143, -0.2533471031357997, 0.2533471031357997,
                                                    0.8416212335729143)]
    o = PC.outcome_shares(e[:2], e[2:], [e[:2], e[:2], e[:2]], _PC_MU, _PC_SIGMA)
    assert abs(o["P"] - 0.5) < 1e-12 and abs(o["D_first_order"] - 0.5) < 1e-11 and abs(o["D_total"] - 0.8) < 1e-11, o
    assert q == [round(_pc_g(x), 12) for x in e]
    # a threshold of 0 J (g = 1) and one above every energy (g = 0) enter; a failed search does not, and is counted
    o2 = PC.outcome_shares([0.0, 7000.0, float("nan")], [float("inf"), 7000.0, 7000.0],
                           [[0.0, 7000.0, 7000.0]] * 3, _PC_MU, _PC_SIGMA)
    assert o2["draws_used"] == 2 and o2["draws_left_out"] == 1 and abs(o2["P"] - 0.5) < 1e-14, o2
    assert abs(o2["D_total"] - 0.5) < 1e-14 and abs(o2["D_first_order"] - 0.25) < 1e-14, o2
    ok("the outcome's shares by hand: groups by Stage 17's estimator and by the chance of a change, D by minima")


def test_partc_no_spread_and_one_threshold_are_the_two_ends():
    """Two ends that need no arithmetic. With every threshold the same, the outcome is the delivered heat's alone:
    its first-order and total shares are 1 and every group's are 0. With no spread in the delivered heat, the outcome
    is the model's inputs' alone: the delivered heat's shares are 0, and a group's total share is half the fraction of
    rows whose outcome changes when the group is drawn again.
    Catches: the delivered heat's shares not reaching 1 or 0 at the ends; the total share scaled wrongly; a
    delivered heat with no spread taken to leave nothing when it is known."""
    e = [7300.0] * 4
    o = PC.outcome_shares(e, e, [e, e, e], _PC_MU, _PC_SIGMA)
    assert abs(o["D_first_order"] - 1.0) < 1e-12 and abs(o["D_total"] - 1.0) < 1e-12, o
    assert o["first_order"] == [0.0, 0.0, 0.0] and o["total"] == [0.0, 0.0, 0.0]
    A, B = [6000.0, 8000.0, 6500.0, 7500.0], [7200.0, 6800.0, 6900.0, 7100.0]
    AK = [7100.0, 8000.0, 6500.0, 6900.0]          # rows 0 and 3 change sides of 7,000 J
    o = PC.outcome_shares(A, B, [AK, A, A], _PC_MU, 0.0)
    assert o["P"] == 0.5 and o["D_first_order"] == 0.0 and o["D_total"] == 0.0, o
    assert abs(o["total"][0] - (2.0 / 4.0) / (2.0 * 0.25)) < 1e-14 and o["total"][1:] == [0.0, 0.0], o
    # with no spread there is nothing to know: all of the outcome's variance is left, whatever the reach
    assert PC.left_when_known(A + B, _PC_MU, 0.0, 1000.0) == 1.0
    ok("the outcome's shares at the two ends: one threshold, and no spread")


def _pc_left_by_hand(e, mu, sigma, half, factor, n=401, nj=21):
    """The share of the outcome's variance left when D is known to within `half`, by plain sums over a grid of ln D:
    for each true D, the readings it can give, even within reach; for each reading, the mean q of the pool's
    distribution function over the D that could have given it; then the mean of q (1 - q) over the readings, over
    P (1 - P)."""
    xs = [mu - 8.0 * sigma + 16.0 * sigma * k / (n - 1) for k in range(n)]
    ds = [math.exp(x) for x in xs]
    w = [math.exp(-0.5 * ((x - mu) / sigma) ** 2) for x in xs]
    F = [sum(1.0 for t in e if t <= d) / len(e) for d in ds]
    P = sum(a * b for a, b in zip(w, F)) / sum(w)
    reach = math.log(half) if factor else half
    pos = xs if factor else ds
    num = den = 0.0
    for k in range(n):
        for j in range(nj):
            m = pos[k] + (-1.0 + 2.0 * j / (nj - 1)) * reach
            a = b = 0.0
            for i in range(n):                       # the D that this reading allows
                if abs(pos[i] - m) <= reach * (1.0 + 1e-9):
                    a += w[i]
                    b += w[i] * F[i]
            q = b / a
            wt = w[k] * (0.5 if j in (0, nj - 1) else 1.0)
            num += wt * q * (1.0 - q)
            den += wt
    return (num / den) / (P * (1.0 - P))


def test_partc_what_knowing_the_delivered_heat_leaves():
    """Part C item 4: D known to within h means a reading m with D even about it, |D - m| <= h in joules or
    |ln D - ln m| <= ln f for a factor f; what D could have been is its distribution cut to that reach. The share
    left is the mean over the readings of q (1 - q), q the chance of propagation given the reading, over P (1 - P).
    Held here to plain sums over a grid, to the two ends (D known exactly leaves 1 less its first-order share;
    D known to nothing leaves everything) and to its order (the wider the reach, the more is left). A threshold of
    0 J and one above every energy enter, and with them the share left still meets the two ends.
    Catches: the reach taken as a whole width; a factor's reach taken in joules; the share left over the variance
    of g; the reading's weight left out; the thresholds inside a reading's reach counted as below it; a threshold of
    0 J or above every energy left out."""
    e = _PC_A + _PC_B
    mu, sigma = _PC_MU, _PC_SIGMA
    o = PC.outcome_shares(_PC_A, _PC_B, [_PC_AK, _PC_AR, _PC_AC], mu, sigma)
    for half, factor in ((1000.0, False), (1.5, True)):
        got = PC.left_when_known(e, mu, sigma, half, factor=factor)
        want = _pc_left_by_hand(e, mu, sigma, half, factor)
        assert abs(got - want) < 5e-3, (half, factor, got, want)
    one = PC.left_when_known(e, mu, sigma, 1000.0)
    two = PC.left_when_known(e, mu, sigma, 2000.0)
    fac = PC.left_when_known(e, mu, sigma, 1.5, factor=True)
    # the plain sums on a grid of 801 points and 41 readings, worked once beside the code: 0.4717, 0.6155, 0.7158
    assert abs(one - 0.4717) < 0.004 and abs(two - 0.6155) < 0.004 and abs(fac - 0.7158) < 0.004, (one, two, fac)
    known = 1.0 - o["D_first_order"]
    assert known - 1e-3 < PC.left_when_known(e, mu, sigma, 0.5) < one < two < 1.0
    assert abs(PC.left_when_known(e, mu, sigma, 0.5) - known) < 1e-3
    assert abs(PC.left_when_known(e, mu, sigma, 1.0 + 1e-9, factor=True) - known) < 1e-3
    assert abs(PC.left_when_known(e, mu, sigma, 1.0e7) - 1.0) < 2e-4
    assert abs(PC.left_when_known(e, mu, sigma, 1.0e60, factor=True) - 1.0) < 2e-3
    # a threshold of 0 J and one above every energy: the two ends are still met, and a failed search is not counted
    e2 = e + [0.0, float("inf")]
    o2 = PC.outcome_shares(e2[:5], e2[5:], [e2[:5]] * 3, mu, sigma)
    assert abs(PC.left_when_known(e2, mu, sigma, 1.0e-3) - (1.0 - o2["D_first_order"])) < 1e-3
    assert abs(PC.left_when_known(e2, mu, sigma, 1.0e9) - 1.0) < 1e-4
    assert abs(PC.left_when_known(e2 + [float("nan")], mu, sigma, 1000.0) - PC.left_when_known(e2, mu, sigma, 1000.0)) \
        < 1e-14
    want2 = _pc_left_by_hand(e2, mu, sigma, 1000.0, False)
    assert abs(PC.left_when_known(e2, mu, sigma, 1000.0) - want2) < 5e-3, want2
    ok("what knowing the delivered heat leaves of the outcome's variance: plain sums, the two ends and the order")


def test_partc_pair_puts_the_four_items_together():
    """Part C for one test at one (mu, sigma): the probability, the outcome's shares, the margin's shares and what is
    left at the three registered reaches (1 kJ, 2 kJ, a factor of 1.5), each from its own function on Stage 17's five
    samples. The pool of item 4 is A and B, without a row whose search failed in any of the five samples.
    Catches: the groups' samples taken in another order than K, R, C; item 4's pool taken from A alone, or with the
    rows of a failed search; a reach of 2 kJ read as 1 kJ, or the factor read in joules."""
    S = {"A": _PC_A + [7000.0], "B": _PC_B + [7300.0], "AK": _PC_AK + [float("nan")], "AR": _PC_AR + [7000.0],
         "AC": _PC_AC + [7000.0]}
    p = PC.pair(S, _PC_MU, _PC_SIGMA)
    o = PC.outcome_shares(_PC_A, _PC_B, [_PC_AK, _PC_AR, _PC_AC], _PC_MU, _PC_SIGMA)
    m = PC.margin_shares(_PC_A, _PC_B, [_PC_AK, _PC_AR, _PC_AC], _PC_SIGMA)
    assert p["P"] == o["P"] and p["mu"] == _PC_MU and p["sigma"] == _PC_SIGMA
    assert p["outcome"]["first_order"] == o["first_order"] and p["outcome"]["total"] == o["total"]
    assert p["outcome"]["draws_left_out"] == 1 and p["margin"]["draws_left_out"] == 1
    assert p["margin"]["first_order"] == m["first_order"] and p["margin"]["D"] == m["D"]
    assert o["total"][0] != o["total"][1] and o["total"][2] == 0.0          # K, R and C are told apart
    pool = _PC_A + _PC_B
    assert list(p["left"]) == ["within_1_kJ", "within_2_kJ", "within_a_factor_of_1.5"]
    assert p["left"]["within_1_kJ"] == PC.left_when_known(pool, _PC_MU, _PC_SIGMA, 1000.0)
    assert p["left"]["within_2_kJ"] == PC.left_when_known(pool, _PC_MU, _PC_SIGMA, 2000.0)
    assert p["left"]["within_a_factor_of_1.5"] == PC.left_when_known(pool, _PC_MU, _PC_SIGMA, 1.5, factor=True)
    assert len({round(v, 6) for v in p["left"].values()}) == 3
    ok("Part C for one test: the four items together, on the pool of A and B")


# ------------------------------------------------------------------------------------------------ the predictions' basis
def test_basis_need_is_the_threshold_read_from_the_recorded_runs():
    """What Stage 17's records already fix for the predictions: over the first n rows of the sample that Stage 18
    takes, the need is the threshold where the lowest run that runs away, the threshold bracket's upper end, already
    comes no later than the measured time plus 10 s (D190 (1)), read from the recorded runs by the search's own rule.
    Four stand-in records, no file read.
    Catches: any early run counted as a need at the threshold; a row beyond the joint draws read; a search without a
    bracket not counted apart; the 10 s allowed twice."""
    import stage18_predictions_basis as BASIS
    t_m = 300.0
    rec = lambda hi_t, status="bracket": {
        "status": status, "E_J": 7050.0, "lo_J": 7000.0, "hi_J": 7100.0,
        "runs": [[8000.0, True, 200.0, 900.0, 1.0, False], [7000.0, False, None, 180.0, 1.0, False],
                 [7100.0, True, hi_t, 900.0, 1.0, False]]}
    a = {(SR.MODEL, RUN.PT, "A", 0): rec(305.0),                # the threshold's run is early: the need is the threshold
         (SR.MODEL, RUN.PT, "A", 1): rec(315.0),                # it is late, and a higher run is early: it is not
         (SR.MODEL, RUN.PT, "A", 2): rec(305.0, "zero"),        # no bracket
         (SR.MODEL, RUN.PT, "A", 3): rec(305.0)}                # beyond the three rows asked for
    saved = BASIS.RUN17.thresholds
    BASIS.RUN17.thresholds = lambda part: a
    try:
        out = BASIS.at_joint_draws(RUN.PT, 3, {RUN.PT: {"t_m_s": t_m}})
    finally:
        BASIS.RUN17.thresholds = saved
    assert out["sample"] == "A" and out["rows"] == 3 and out["with_a_bracket"] == 2, out
    assert out["need_is_the_threshold"] == 1 and out["other_statuses"] == {"zero": 1}, out
    assert out["median_J"] == 7050.0 and out["measured_time_s"] == t_m
    ok("the predictions' basis: the need is the threshold where the threshold's own run is early")


def test_basis_standin_ranks_with_the_threshold_as_assumed():
    """The predictions' stand-in for a cheap threshold, before any cheap model is run at a draw: ln X = ln EX + s z,
    with z one standard normal draw a threshold from the given stream and s the scatter at which Spearman's rank
    correlation of X with EX is the assumed one, found with z held. It is an assumed relation and no model.
    Catches: a scatter that is not solved for; the noise drawn again at each trial, so that the result is not the
    stream's; the noise added in joules; a rank correlation of one that does not return EX itself."""
    import stage18_predictions_basis as BASIS
    from scipy.stats import spearmanr
    EX = np.exp(np.random.default_rng(5).normal(8.8, 0.15, 500))
    X, s = BASIS.standin_cheap(EX, 0.90, np.random.default_rng([1, 2]))
    assert X.shape == EX.shape and np.all(X > 0)
    assert abs(spearmanr(X, EX)[0] - 0.90) <= 0.002, spearmanr(X, EX)[0]
    z = np.random.default_rng([1, 2]).standard_normal(500)
    assert np.allclose(np.log(X) - np.log(EX), s * z, rtol=0, atol=1e-12)
    X2, s2 = BASIS.standin_cheap(EX, 0.97, np.random.default_rng([1, 2]))
    assert abs(spearmanr(X2, EX)[0] - 0.97) <= 0.002 and 0.0 < s2 < s, (s2, s)
    X1, s1 = BASIS.standin_cheap(EX, 1.0, np.random.default_rng([1, 2]))
    assert s1 == 0.0 and np.array_equal(X1, EX)
    ok("the predictions' basis: the stand-in ranks with the threshold as assumed, by one draw of noise in the logarithm")


def test_basis_standin_gain_is_stage17s_item1_at_150_for_the_5_per_cent_quantile():
    """The stand-in's gain is Stage 17's Part B item 1, unchanged, with the stand-in as the low-fidelity value and
    EX as the high: the optimal way's gain over random choice at N = 150 for the 5 % quantile. A made-up item1
    records what it is handed and returns one row a way and level.
    Catches: EX handed as the low-fidelity value and the stand-in as the high; another way's row read (the tail
    way's); another level's (1 %); another size."""
    import stage18_predictions_basis as BASIS
    EX = np.exp(np.random.default_rng(6).normal(8.8, 0.15, 200))
    seen = {}

    def item1(X, Y, n_reps, sizes):
        seen.update(X=np.array(X), Y=np.array(Y), n_reps=n_reps, sizes=tuple(sizes))
        rows = {}
        for N in sizes:
            for w, way in enumerate(("random", "uniform", "optimal", "tail")):
                for j, p in enumerate((0.01, 0.05, 0.5)):
                    rows[(way, N, p)] = {"rmse_q": 100.0 + 10 * w + j, "gain_q": 1.0 + 0.1 * w + 0.01 * j}
        return {"rows": rows, "fit_k": 1, "fit_monotone": True}

    out = BASIS.standin_gain(EX, 0.95, np.random.default_rng([3, 4]), n_reps=7, item1=item1)
    X, s = BASIS.standin_cheap(EX, 0.95, np.random.default_rng([3, 4]))
    assert np.array_equal(seen["X"], X) and np.array_equal(seen["Y"], EX)
    assert seen["n_reps"] == 7 and seen["sizes"] == (150,)
    assert out["gain_optimal_150_q05"] == 1.0 + 0.1 * 2 + 0.01 * 1                 # the optimal way, the 5 % level
    assert out["rmse_random_J"] == 101.0 and out["rmse_optimal_J"] == 121.0
    assert out["assumed_rank_correlation"] == 0.95 and out["scatter_ln"] == s and out["n_reps"] == 7
    ok("the predictions' basis: the stand-in's gain is Stage 17's item 1 at N = 150 for the 5 % quantile")


def test_basis_standin_spread_is_the_gain_at_separate_draws_of_the_noise():
    """The stand-in's gain differs from one draw of the noise to the next, so it is made at several, each from its own
    stream, and reported as the gains in the streams' order with their median, least and greatest and the number
    above one. A made-up item1 returns a given gain at each call and records the low-fidelity values it is handed.
    Catches: one stream used for every draw of the noise; the median replaced by the mean; the count taken at or
    above one; the gains sorted."""
    import stage18_predictions_basis as BASIS
    EX = np.exp(np.random.default_rng(7).normal(8.8, 0.15, 200))
    given = iter([1.2, 0.6, 1.0, 0.9, 2.5])
    seen = []

    def item1(X, Y, n_reps, sizes):
        seen.append(np.array(X))
        g = next(given)
        rows = {(way, 150, 0.05): {"rmse_q": 100.0 / (g if way == "optimal" else 1.0), "gain_q": g}
                for way in ("random", "optimal")}
        return {"rows": rows, "fit_k": 0, "fit_monotone": True}

    out = BASIS.standin_spread(EX, 0.9, [np.random.default_rng([9, m]) for m in range(5)], n_reps=3, item1=item1)
    assert out["gains"] == [1.2, 0.6, 1.0, 0.9, 2.5]
    assert out["median"] == 1.0 and out["least"] == 0.6 and out["greatest"] == 2.5 and out["above_one"] == 2
    assert out["assumed_rank_correlation"] == 0.9 and out["n_reps"] == 3 and out["draws_of_the_noise"] == 5
    assert len(seen) == 5
    for m in range(5):
        X, _s = BASIS.standin_cheap(EX, 0.9, np.random.default_rng([9, m]))
        assert np.array_equal(seen[m], X), m
    ok("the predictions' basis: the stand-in's gain over separate draws of the noise, with its median and its range")


# ------------------------------------------------------------------------------------------------ the kinetics' summary (Part B item 4)
def test_tign_of_the_mean_kinetics_is_stage13s():
    """A joint draw's kinetics are summarised by Stage 13's ignition temperature with the trigger at the neighbour's
    own temperature, in Celsius (D132; D140 (1)'s 218.43 C over the 200 draws). At the posterior mean it is the value
    Stage 13 recorded. Catches: the trigger taken at room temperature (230.38 C), kelvin left as kelvin."""
    import csv
    import stage18_tign as TG
    rows = list(csv.DictReader(open(os.path.join(HERE, "..", "results", "stage13_tign.csv"))))
    ref = [float(r["T_ign_C"]) for r in rows
           if r["kinetics"] == "mean" and r["connection"] == "parallel" and r["trigger"] == "own"]
    assert len(ref) == 1 and abs(ref[0] - 218.48365462527232) < 1e-12
    assert abs(TG.tign_C(MD.kinetics("mean")) - ref[0]) < 1e-9, TG.tign_C(MD.kinetics("mean"))
    ok("the kinetics' summary at the posterior mean is Stage 13's ignition temperature")


def test_tign_table_takes_each_joint_draws_kinetics_in_order_and_once():
    """The table has one row for each of the first n joint draws, in their order, with the draw's own three indices,
    and makes each distinct set of kinetics once. Catches: a draw beyond n taken, another draw's kinetics given to a
    row, the same kinetics made again for every row."""
    import stage18_tign as TG
    D = {"draws": [{"i": 0, "kin": [5, 6, 7]}, {"i": 1, "kin": [8, 9, 10]}, {"i": 2, "kin": [5, 6, 7]},
                   {"i": 3, "kin": [11, 12, 13]}]}
    calls = []

    class _Kin:
        def __init__(self, key):
            self.key = key
    saved = TG.tign_C
    TG.tign_C = lambda kin: 200.0 + kin.key[0]
    try:
        rows = TG.table(D, 3, kinetics=lambda kin: (calls.append(tuple(kin)), _Kin(tuple(kin)))[1])
    finally:
        TG.tign_C = saved
    assert rows == [{"i": 0, "kin": [5, 6, 7], "T_ign_C": 205.0}, {"i": 1, "kin": [8, 9, 10], "T_ign_C": 208.0},
                    {"i": 2, "kin": [5, 6, 7], "T_ign_C": 205.0}], rows
    assert calls == [(5, 6, 7), (8, 9, 10)], calls
    ok("the kinetics' summary has a row for each joint draw, in order, each set of kinetics made once")


def test_tign_file_is_written_once_and_a_failure_does_not_stop_the_runs():
    """The window writes the summary before the parts start, once: a file already there is left as it is, and a
    failure is shown and recorded in the file's place without stopping the runs. Catches: the summary made again at
    every start, a failure of the summary taken for a failure of the check."""
    import stage18_tign as TG
    tmp = tempfile.mkdtemp(prefix="s18tign_")
    saved = (TG.OUT, TG.table, LP.RUN.read_design)
    made = []
    try:
        TG.OUT = os.path.join(tmp, "stage18_tign.json")
        LP.RUN.read_design = lambda path=None: {"draws": []}
        TG.table = lambda D, n, kinetics=None: (made.append(n), [{"i": 0, "kin": [1, 2, 3], "T_ign_C": 218.0}])[1]
        assert LP.kinetics_summary(7) is True and made == [7]
        out = json.load(open(TG.OUT))
        assert out["n"] == 7 and out["rows"] == [{"i": 0, "kin": [1, 2, 3], "T_ign_C": 218.0}], out
        assert LP.kinetics_summary(7) is True and made == [7]            # not made again
        os.remove(TG.OUT)

        def broken(D, n, kinetics=None):
            raise RuntimeError("no kinetics")
        TG.table = broken
        assert LP.kinetics_summary(7) is False and not os.path.exists(TG.OUT)
        assert "no kinetics" in open(TG.OUT + ".failed.txt").read()
    finally:
        TG.OUT, TG.table, LP.RUN.read_design = saved
    ok("the kinetics' summary is written once, and its failure does not stop the runs")


# ------------------------------------------------------------------------------------------------ V4, the independent read (the gate's part)
def test_recheck_imports_nothing_of_the_stage():
    """V4 is code separate from the code that made the numbers (the brief): `src/stage18_recheck.py` imports only the
    standard library, no module of this stage or of the archive, and neither numpy nor scipy.
    Catches: an import of any other module, at the top or inside a function."""
    import ast
    tree = ast.parse(open(os.path.join(HERE, "stage18_recheck.py")).read())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    assert names <= {"argparse", "csv", "json", "math", "os", "statistics", "sys"}, names
    ok("V4 imports nothing of the stage")


def _gate_rows(arm, mu_hat, sigma_hat, mu_iv, sigma_iv, np_med, np_iv):
    return [{"part": "gate", "arm": arm, "sigma": "0.5", "mu": "2.0", "set": str(i), "n_brackets": "9",
             "status": "fit", "two_sided": "True", "mu_hat": repr(mu_hat[i]), "sigma_hat": repr(sigma_hat[i]),
             "mu_lo": repr(mu_iv[i][0]), "mu_hi": repr(mu_iv[i][1]), "sigma_lo": repr(sigma_iv[i][0]),
             "sigma_hi": repr(sigma_iv[i][1]), "np_ln_median": repr(np_med[i]), "np_lo": repr(np_iv[i][0]),
             "np_hi": repr(np_iv[i][1])} for i in range(len(mu_hat))]


def test_recheck_gate_lines_by_hand():
    """The gate's lines read again from a table of sets, on four made-up sets an arm with a true mu of 2 and sigma of
    0.5. Held to nine: the fitted mu 1.94, 2.14, 1.74 and 1.94 (bias -0.06, standard deviation 0.1633, so the bias is
    above a quarter and below a half of it); the fitted sigma 0.44, 0.64, 0.24 and 0.44 (the same, below a half);
    mu's and sigma's intervals hold the truth in all four; the nonparametric median 2.0, 2.4, 1.6, 2.0 with three of
    its four intervals, given in joules, holding exp(2). As drawn: three of four intervals of mu hold the truth.
    By D217 (5): fitted, mu's coverage on the sets with nine (no upper limit), the bias of sigma and the
    nonparametric bias pass; sigma's coverage (1.0, above 0.99), the bias of mu, the nonparametric coverage (0.75)
    and mu's coverage as drawn (0.75) fail. By D212 (8), attempt 1's rule, mu's coverage of 1.0 fails and there is no
    line for the sets as drawn. With the sets held to nine handed in as the sets as drawn, mu's coverage as drawn is
    1.0 and fails by its upper limit.
    Catches: the upper limit kept on the sets with nine; no upper limit on the sets as drawn; the sets as drawn read
    from the sets held to nine; the bias of mu allowed a half; the bias taken with its sign; the standard deviation
    with n in place of n - 1; the nonparametric interval compared in joules."""
    import stage18_recheck as RC
    e2 = math.exp(2.0)
    reg = _gate_rows("registered", [1.94, 2.14, 1.74, 1.94], [0.44, 0.64, 0.24, 0.44],
                     [(1.5, 2.5)] * 4, [(0.2, 0.9)] * 4, [2.0, 2.4, 1.6, 2.0],
                     [(e2 - 1, e2 + 1), (e2 - 0.5, e2 + 3), (e2 - 3, e2 + 0.5), (e2 + 0.1, e2 + 1)])
    unc = _gate_rows("unconditional", [2.0] * 4, [0.5] * 4, [(1.5, 2.5), (1.5, 2.5), (1.5, 2.5), (2.1, 2.5)],
                     [(0.2, 0.9)] * 4, [2.0] * 4, [(e2 - 1, e2 + 1)] * 4)
    out = RC.gate_lines(reg, unc, "D217 (5)")
    assert abs(out["bias_mu"] + 0.06) < 1e-12 and abs(out["sd_mu"] - math.sqrt(0.08 / 3)) < 1e-12, out
    assert abs(out["bias_sigma"] + 0.06) < 1e-12 and abs(out["sd_sigma"] - math.sqrt(0.08 / 3)) < 1e-12
    assert out["fitted"] == 1.0 and out["cover_mu"] == 1.0 and out["cover_sigma"] == 1.0
    assert out["cover_mu_as_drawn"] == 0.75 and out["np_cover"] == 0.75
    assert abs(out["np_bias"]) < 1e-12 and abs(out["np_sd"] - math.sqrt(0.32 / 3)) < 1e-12
    assert out["lines"] == {"fitted": True, "cover_mu": True, "cover_mu_as_drawn": False, "cover_sigma": False,
                            "bias_mu": False, "bias_sigma": True, "np_cover": False, "np_bias": True}, out["lines"]
    assert out["passes"] is False
    first = RC.gate_lines(reg, unc, "D212 (8)")
    assert first["lines"] == {"fitted": True, "cover_mu": False, "cover_sigma": False, "bias_mu": False,
                              "bias_sigma": True, "np_cover": False, "np_bias": True}, first["lines"]
    same = RC.gate_lines(reg, [dict(r, arm="unconditional") for r in reg], "D217 (5)")
    assert same["cover_mu_as_drawn"] == 1.0 and same["lines"]["cover_mu_as_drawn"] is False
    assert same["lines"]["cover_mu"] is True
    ok("V4: the gate's lines by hand on made-up sets, by each attempt's rule")


def test_recheck_gate_reads_the_two_attempts_as_recorded():
    """The independent read of the gate's two attempts from their tables of sets: attempt 1, by D212 (8), fails mu's
    coverage at spreads of 0.25 and 0.5 and passes every other line; attempt 2, by D217 (5), passes all eight lines
    at all three spreads; and every number read again is the record's.
    Catches: an attempt read by the other's rule; the record's own verdict copied in place of the lines read again."""
    import stage18_recheck as RC
    res = os.path.join(HERE, "..", "results")
    one = RC.gate(1, res)
    assert one["rule"] == "D212 (8)" and one["passes"] is False and one["agrees_with_the_record"] is True
    failed = sorted((s, k) for s, v in one["spreads"].items() for k, okk in v["lines"].items() if not okk)
    assert failed == [("0.25", "cover_mu"), ("0.5", "cover_mu")], failed
    two = RC.gate(2, res)
    assert two["rule"] == "D217 (5)" and two["passes"] is True and two["agrees_with_the_record"] is True
    assert all(len(v["lines"]) == 8 and all(v["lines"].values()) for v in two["spreads"].values())
    assert two["largest_difference_from_the_record"] < 1e-12
    tmp = tempfile.mkdtemp(prefix="s18rc_")
    import shutil
    for f in ("stage18_gate_attempt2.json", "stage18_gate_sets_attempt2.csv"):
        shutil.copy(os.path.join(res, f), tmp)
    rec = json.load(open(os.path.join(tmp, "stage18_gate_attempt2.json")))
    rec["passes"] = False                                             # a record that says the gate failed
    rec["spreads"]["0.1"]["verdict"]["lines"]["cover_sigma"] = False
    json.dump(rec, open(os.path.join(tmp, "stage18_gate_attempt2.json"), "w"))
    other = RC.gate(2, tmp)
    assert other["passes"] is True and other["agrees_with_the_record"] is False
    ok("V4: the gate's two attempts read again from their tables of sets, each by its own rule")


# ------------------------------------------------------------------------------------------------ Part B over the joint draws
import stage18_partb as PB               # noqa: E402

_PB1, _PB2, _PB3 = "M50_PP_Exp1", "M50_PP_Exp2", "M50_PP_Exp3"


def _pb_thr(E, status="bracket"):
    """A threshold's record: a bracket 1 % wide about E, or one of the other ends of A2's search."""
    if status == "zero":
        return {"status": "zero", "lo_J": 0.0, "hi_J": 0.0, "E_J": 0.0}
    if status == "above":
        return {"status": "above", "lo_J": E, "hi_J": None, "E_J": None}
    if status == "failed":
        return {"status": "failed", "lo_J": None, "hi_J": None, "E_J": None}
    return {"status": "bracket", "lo_J": 0.995 * E, "hi_J": 1.005 * E, "E_J": E}


def _pb_need(lo, hi, at_threshold=False):
    return {"status": "bracket", "lo_J": lo, "hi_J": hi, "E_J": 0.5 * (lo + hi), "at_threshold": at_threshold}


def _pb_rec(thr, need=None):
    return {"propagated": need is not None, "threshold": thr, "need": need}


def _pb_three(thr1=4800.0, thr3=6000.0):
    """Three tests whose statements one energy fits: two that propagated, with needs in (5000, 5100] and
    (4900, 5050], and one that did not, with its threshold at thr3."""
    return {_PB1: _pb_rec(_pb_thr(thr1), _pb_need(5000.0, 5100.0)),
            _PB2: _pb_rec(_pb_thr(4890.0), _pb_need(4900.0, 5050.0)),
            _PB3: _pb_rec(_pb_thr(thr3))}


def test_partb_statements_under_each_registered_change():
    """Part B item 5, the statements each registered sensitivity changes, on five tests by hand. Registered: the
    table of the method note. (a) the two tests classed as not propagated whose neighbour read 808 and 626 C are left
    out; (b) the same two say that D lies at or above their threshold's midpoint; (c) the two weak triggers are left
    out; (d) a propagated test whose need is its threshold says that D lies at or above the threshold's midpoint;
    (e) and (f) multiply a test's energies by a factor of its own. Under (b) a threshold of zero says nothing and
    contradicts nothing, one above the ceiling says that D lies above the last energy run, and a failed search still
    leaves the test out.
    Catches: (a) or (c) leaving the wrong two tests out; (b) entered as an upper bound or at the bracket's end; (b)
    still contradicted by a threshold of zero; (d) applied to a need that is not its threshold or to the bracket's
    end; a factor applied to another test or to one end only."""
    PT1, PT2, PT4, ST3, SP4 = "M50_PT_Exp1", "M50_PT_Exp2", "M50_PT_Exp4", "M50_ST_Exp3", "M50_SP_Exp4"
    order = [PT1, PT2, PT4, ST3, SP4]
    recs = {PT1: _pb_rec(_pb_thr(10000.0)), PT2: _pb_rec(_pb_thr(6000.0)),
            PT4: _pb_rec(_pb_thr(7000.0), _pb_need(7100.0, 7200.0)),
            ST3: _pb_rec(_pb_thr(10000.0), _pb_need(9950.0, 10050.0, at_threshold=True)),
            SP4: _pb_rec(_pb_thr(7000.0))}
    inf = math.inf
    s = PB.statements(recs, order)
    assert s == FIT.observations(recs, order), s
    assert (s["tests"], s["lo"], s["hi"]) == (order, [0.0, 0.0, 7100.0, 9950.0, 0.0],
                                              [10000.0, 6000.0, 7200.0, 10050.0, 7000.0]), s
    a = PB.statements(recs, order, change="a")
    assert (a["tests"], a["lo"], a["hi"]) == ([PT1, PT4, ST3], [0.0, 7100.0, 9950.0], [10000.0, 7200.0, 10050.0]), a
    b = PB.statements(recs, order, change="b")
    assert (b["tests"], b["lo"], b["hi"]) == (order, [0.0, 6000.0, 7100.0, 9950.0, 7000.0],
                                              [10000.0, inf, 7200.0, 10050.0, inf]), b
    assert b["kind"] == ["upper", "lower", "interval", "interval", "lower"], b
    c = PB.statements(recs, order, change="c")
    assert (c["tests"], c["lo"], c["hi"]) == ([PT2, PT4, SP4], [0.0, 7100.0, 0.0], [6000.0, 7200.0, 7000.0]), c
    d = PB.statements(recs, order, change="d")
    assert (d["tests"], d["lo"], d["hi"]) == (order, [0.0, 0.0, 7100.0, 10000.0, 0.0],
                                              [10000.0, 6000.0, 7200.0, inf, 7000.0]), d
    assert d["kind"] == ["upper", "upper", "interval", "lower", "upper"], d
    f = PB.statements(recs, order, scale={PT4: 2.0, PT1: 0.5})
    assert (f["lo"], f["hi"]) == ([0.0, 0.0, 14200.0, 9950.0, 0.0], [5000.0, 6000.0, 14400.0, 10050.0, 7000.0]), f
    # the other ends of a search in the two tests of (a) and (b)
    z = dict(recs, **{PT2: _pb_rec(_pb_thr(0.0, "zero"))})
    assert PB.statements(z, order)["impossible"] == [PT2]
    assert PB.statements(z, order, change="a")["impossible"] == []
    bz = PB.statements(z, order, change="b")
    assert bz["impossible"] == [] and bz["says_nothing"] == [PT2] and bz["tests"] == order, bz
    ab = dict(recs, **{SP4: _pb_rec(_pb_thr(759375.0, "above"))})
    assert PB.statements(ab, order)["says_nothing"] == [SP4]
    bb = PB.statements(ab, order, change="b")
    assert bb["says_nothing"] == [] and (bb["lo"][4], bb["hi"][4], bb["kind"][4]) == (759375.0, inf, "lower"), bb
    fl = dict(recs, **{PT2: _pb_rec(_pb_thr(0.0, "failed"))})
    assert PB.statements(fl, order, change="b")["left_out"] == [PT2]
    try:
        PB.statements(recs, order, change="x")
    except ValueError:
        pass
    else:
        raise AssertionError("a change that is not registered was accepted")
    ok("Part B: the statements under each registered change")


def test_partb_fit_at_a_draw_by_hand():
    """Part B at one joint draw. Three tests that one energy fits: the fit has no spread and its median is the
    middle, in the logarithm, of the energies every statement allows, (5000, 5050]; the nonparametric median is the
    same cell's middle. A test that did not propagate with a threshold of zero contradicts the draw: no estimate,
    the test named, the weight zero. A failed search leaves its test out and the draw keeps the others. Two needs
    at e^8 and e^9: mu = 8.5 and sigma = 0.5, and the weight of item 4 is the likelihood with each bracket as a
    density, -ln(2 pi sigma^2) - 1 whatever the brackets' width, while an upper bound enters as its probability.
    Catches: a contradicted draw fitted without its test; a failed test entered or the whole draw dropped; the
    brackets' widths left in the weight, or a width taken out for a one-sided statement."""
    order = [_PB1, _PB2, _PB3]
    recs = _pb_three()
    f = PB.fit(PB.statements(recs, order))
    assert f["status"] == "zero_sigma" and f["sigma"] == 0.0, f
    assert abs(f["mu"] - 0.5 * (math.log(5000.0) + math.log(5050.0))) < 1e-12
    assert abs(f["median_J"] - math.sqrt(5000.0 * 5050.0)) < 1e-9
    assert abs(f["log_weight"] + math.log(math.log(5100.0 / 5000.0)) + math.log(math.log(5050.0 / 4900.0))) < 1e-12
    assert f["interval_sigma"]["lo"] == 0.0 and f["interval_sigma"]["one_sided"] == "from_zero", f
    assert abs(f["np"]["median_J"] - math.sqrt(5000.0 * 5050.0)) < 1e-9 and f["np"]["bound"] is None, f["np"]
    assert f["left_out"] == [] and f["contradicted_by"] == [] and f["n_statements"] == 3
    c = PB.fit(PB.statements(dict(recs, **{_PB3: _pb_rec(_pb_thr(0.0, "zero"))}), order))
    assert c["status"] == "contradicted" and c["contradicted_by"] == [_PB3], c
    assert c["mu"] is None and c["median_J"] is None and c["log_weight"] is None
    lo_ = PB.fit(PB.statements(dict(recs, **{_PB2: _pb_rec(_pb_thr(0.0, "failed"))}), order))
    assert lo_["left_out"] == [_PB2] and lo_["status"] == "zero_sigma" and lo_["n_statements"] == 2, lo_
    assert abs(lo_["median_J"] - math.sqrt(5000.0 * 5100.0)) < 1e-9
    # a test whose threshold lies above the ceiling says nothing: it stays among the tests and is no statement
    ab = PB.fit(PB.statements(dict(recs, **{_PB3: _pb_rec(_pb_thr(759375.0, "above"))}), order))
    assert ab["says_nothing"] == [_PB3] and ab["n_statements"] == 2 and ab["left_out"] == [], ab
    assert ab["status"] == "zero_sigma" and abs(ab["median_J"] - math.sqrt(5000.0 * 5050.0)) < 1e-9
    for rel in (1e-7, 1e-5):
        lo, hi = _narrow([math.exp(8.0), math.exp(9.0)], rel)
        r = {_PB1: _pb_rec(_pb_thr(2000.0), _pb_need(lo[0], hi[0])),
             _PB2: _pb_rec(_pb_thr(2000.0), _pb_need(lo[1], hi[1]))}
        g = PB.fit(PB.statements(r, [_PB1, _PB2]))
        assert g["status"] == "fit" and abs(g["mu"] - 8.5) < 1e-5 and abs(g["sigma"] - 0.5) < 1e-5, g
        assert abs(g["log_weight"] - (-math.log(2.0 * math.pi * 0.25) - 1.0)) < 1e-4, g["log_weight"]
        # a bracket's width in ln energy is ln((1 + rel)/(1 - rel)) = 2 atanh(rel); about a width of 2e-7 the
        # difference of two logarithms holds it to some 3e-9 of itself, so the widths are checked to 1e-7
        assert abs(g["loglik"] - g["log_weight"] - 2.0 * math.log(2.0 * math.atanh(rel))) < 1e-7
        assert g["interval_mu"]["lo"] < 8.5 < g["interval_mu"]["hi"] and g["interval_sigma"]["hi"] > 0.5
    # an upper bound enters the weight as its probability: only the two brackets' widths are taken out
    r3 = dict(r, **{_PB3: _pb_rec(_pb_thr(math.exp(8.6)))})
    s3 = PB.statements(r3, order)
    g3 = PB.fit(s3)
    top = FIT.mle(s3["lo"], s3["hi"])
    assert abs(g3["log_weight"] - top["loglik"] + 2.0 * math.log(2.0 * math.atanh(rel))) < 1e-7
    assert g3["log_weight"] < g["log_weight"] - 0.1          # the bound at e^8.6 costs the draw some likelihood
    short = PB.fit(s3, full=False)
    assert "interval_mu" not in short and "np" not in short and abs(short["mu"] - g3["mu"]) < 1e-12
    ok("Part B: the fit at one joint draw, its contradictions, its left-out tests and its weight")


def _pb_draw(status, median=None, sigma=None, mu_iv=None, sg_iv=None, np_med=None, lw=None, i=0, by=None):
    """One joint draw's fit as `at_draw` records it, with made-up numbers."""
    f = {"status": status, "mu": None if median is None else math.log(median), "sigma": sigma, "median_J": median,
         "loglik": lw, "log_weight": lw, "left_out": [], "contradicted_by": by or [], "says_nothing": []}
    if mu_iv is not None:
        f["interval_mu"] = {"lo": math.log(mu_iv[0]), "hi": math.log(mu_iv[1]), "one_sided": None}
        f["interval_sigma"] = {"lo": sg_iv[0], "hi": sg_iv[1], "one_sided": None}
        f["np"] = {"median_J": np_med, "bound": None}
    return {"i": i, "fit": f}


def _pb_five():
    return [_pb_draw("fit", 5000.0, 0.20, (4000.0, 6500.0), (0.10, 0.5), 5100.0, i=0),
            _pb_draw("contradicted", i=1, by=["M50_ST_Exp1"]),
            _pb_draw("fit", 5200.0, 0.25, (4100.0, 6600.0), (0.12, 0.6), 5300.0, i=2),
            _pb_draw("fit", 5400.0, 0.30, (4200.0, 6700.0), (0.15, 0.7), 5350.0, i=3),
            _pb_draw("one_sided_data", i=4),
            _pb_draw("zero_sigma", 5600.0, 0.0, (4300.0, 6800.0), (0.0, 0.3), 5700.0, i=5),
            _pb_draw("fit", 6000.0, 0.40, (4400.0, 7500.0), (0.20, 5.0), 5900.0, i=6)]


def test_partb_item1_medians_and_the_two_intervals_by_hand():
    """Part B item 1 on seven joint draws with made-up fits, by hand. Five have an estimate (one of them without
    spread), one is contradicted and one has no maximum. M is the median of the five medians, 5400 J, 7.0366 % of
    76,741.25 J; S is the median of the five spreads with the fit without spread entering at zero, 0.25. The sixteen
    tests' interval is the median of the lower ends and that of the upper ends: 4200 to 6700 J and 0.12 to 0.6. The
    inputs' is the 2.5 and 97.5 percentiles of the point estimates: 5020 to 5960 J and 0.02 to 0.39. The
    nonparametric median over the draws is 5350 J, 0.99074 of M. The contradicted draw is counted and named.
    Catches: a draw without an estimate entering a median; the mean in place of the median; the percentiles of the
    ends in place of their medians; the share taken of the wrong energy; the fit without spread left out of S."""
    out = PB.item1(_pb_five())
    assert out["draws"] == 7 and out["with_an_estimate"] == 5 and out["without_spread"] == 1, out
    assert out["contradicted"] == [{"i": 1, "tests": ["M50_ST_Exp1"]}] and out["without_a_maximum"] == [4], out
    assert out["median_J"] == 5400.0 and abs(out["median_share"] - 5400.0 / 76741.25) < 1e-15
    assert abs(out["median_share"] - 0.070366) < 5e-7 and out["sigma"] == 0.25, out
    t, n = out["tests_interval"], out["inputs_interval"]
    assert max(abs(a - b) for a, b in zip(t["median_J"], (4200.0, 6700.0))) < 1e-9, t
    assert max(abs(a - b) for a, b in zip(t["sigma"], (0.12, 0.6))) < 1e-12, t
    assert max(abs(a - b) for a, b in zip(n["median_J"], (5020.0, 5960.0))) < 1e-9, n
    assert max(abs(a - b) for a, b in zip(n["sigma"], (0.02, 0.39))) < 1e-12, n
    assert out["np_median_J"] == 5350.0 and abs(out["np_median_over_M"] - 0.990741) < 5e-7
    assert abs(out["ratio_of_ends"]["tests"] - 6700.0 / 4200.0) < 1e-12
    assert abs(out["ratio_of_ends"]["inputs"] - 5960.0 / 5020.0) < 1e-12
    assert abs(out["width_of_sigma"]["tests"] - 0.48) < 1e-12 and abs(out["width_of_sigma"]["inputs"] - 0.37) < 1e-12
    assert abs(out["mu_star"] - math.log(5400.0)) < 1e-15 and out["sigma_star"] == 0.25
    none = PB.item1([_pb_draw("contradicted", i=0, by=["M50_ST_Exp1"])])
    assert none["with_an_estimate"] == 0 and none["median_J"] is None and none["sigma"] is None
    ok("Part B item 1: the medians, the tests' interval and the inputs', by hand")


def _pb_real(values, i=0, rel=1e-7):
    """A joint draw whose statements are narrow brackets about the given energies, fitted."""
    lo, hi = _narrow(values, rel)
    s = {"tests": ["t%d" % k for k in range(len(lo))], "lo": lo, "hi": hi, "kind": ["interval"] * len(lo),
         "says_nothing": [], "left_out": [], "impossible": []}
    return {"i": i, "fit": PB.fit(s), "statements": s}


def test_partb_combined_interval_is_the_mixtures():
    """The rule that combines the two intervals (the predictions, Part B item 1): the 2.5 % and 97.5 % points of the
    equal-weight mixture of the draws' confidence curves. With one draw they are that draw's own profile interval.
    With two draws whose estimates lie far apart (ln D = 2, 3, 4, 5 and 8, 9, 10, 11) the lower point is where the
    lower draw's curve reads 0.05 less what the other's reads, the two curves' mean being 0.025 there, and the upper
    point likewise; it lies inside the lower draw's own interval, and the same holds for sigma with unequal spreads.
    A contradicted draw has no curve and no part.
    Catches: the curves' mean replaced by one draw's curve or by the mean of the intervals' ends; a contradicted
    draw counted in the mean; the level taken at 0.05."""
    one = _pb_real(EXACT)
    s = one["statements"]
    c = PB.combined([one])
    iv_mu, iv_sg = one["fit"]["interval_mu"], one["fit"]["interval_sigma"]
    assert abs(c["mu"][0] - iv_mu["lo"]) < 1e-6 and abs(c["mu"][1] - iv_mu["hi"]) < 1e-6, (c, iv_mu)
    assert abs(c["sigma"][0] - iv_sg["lo"]) < 1e-6 and abs(c["sigma"][1] - iv_sg["hi"]) < 1e-6, (c, iv_sg)
    assert abs(c["median_J"][0] - math.exp(iv_mu["lo"])) < 1e-3
    low = _pb_real([math.exp(2.0), math.exp(3.0), math.exp(4.0), math.exp(5.0)], i=1)
    wide = _pb_real([math.exp(8.0), math.exp(9.5), math.exp(10.5), math.exp(12.0)], i=2)
    two = PB.combined([low, one])
    for x, level in zip(two["mu"], (0.025, 0.975)):
        mean = 0.5 * sum(FIT.confidence_mu(d["statements"]["lo"], d["statements"]["hi"], x, d["fit"])
                         for d in (low, one))
        assert abs(mean - level) < 1e-6, (x, mean)
    assert low["fit"]["interval_mu"]["lo"] < two["mu"][0] < 3.5 and 9.5 < two["mu"][1] < iv_mu["hi"], two
    assert abs(FIT.confidence_mu(low["statements"]["lo"], low["statements"]["hi"], two["mu"][0], low["fit"])
               - 0.05) < 1e-3
    tw = PB.combined([one, wide])
    for x, level in zip(tw["sigma"], (0.025, 0.975)):
        mean = 0.5 * sum(FIT.confidence_sigma(d["statements"]["lo"], d["statements"]["hi"], x, d["fit"])
                         for d in (one, wide))
        assert abs(mean - level) < 1e-6, (x, mean)
    assert tw["sigma"][0] > iv_sg["lo"] and tw["sigma"][1] > iv_sg["hi"], (tw, iv_sg)
    bad = {"i": 3, "fit": {"status": "contradicted", "contradicted_by": ["x"]}, "statements": s}
    assert PB.combined([low, bad, one]) == two
    assert PB.combined([bad]) == {"mu": None, "median_J": None, "sigma": None, "draws": 0}
    ok("Part B item 1: the combined interval is the mixture's 2.5 and 97.5 % points")


def _pb_conditional(lo, hi, x, sigma):
    """The confidence curve of mu at one sigma, by the plain formula: the fall of the log-likelihood at that sigma
    from its largest value over mu, found here on a grid refined four times."""
    a, b = FIT.MU_LO, FIT.MU_HI
    for _ in range(5):
        grid = np.linspace(a, b, 401)
        v = [FIT.loglik(m, sigma, lo, hi) for m in grid]
        k = int(np.argmax(v))
        a, b = grid[max(k - 1, 0)], grid[min(k + 1, 400)]
    top, at = max(v), grid[k]
    r = math.sqrt(2.0 * max(top - FIT.loglik(x, sigma, lo, hi), 0.0))
    return 0.5 * (1.0 + math.erf((r if x >= at else -r) / math.sqrt(2.0)))


def test_partb_replicates_follow_each_draws_confidence_curves():
    """The replicates of Part B item 2: from the stream [20261212, 2], n draws with an estimate picked at random,
    then n uniforms u, then n uniforms v; a replicate's sigma is the u-th quantile of its draw's confidence curve of
    sigma, and its mu the v-th quantile of that draw's confidence curve of mu at that sigma. Checked by reading the
    curves back at the replicate: they give u and v. A draw whose fit has no spread holds half its curve at zero, so
    a u up to one half gives no spread and a median inside the energies that every statement allows. A contradicted
    draw is never picked. The same stream gives the same replicates.
    Catches: mu drawn from the profile over sigma and not at the replicate's sigma; u used for both; a contradicted
    draw picked; the stream's order changed; the zero-spread half not held at zero."""
    # brackets 2 % wide, as a search's are: about brackets of 2e-7 the likelihood's rounding (some 5e-9, from the
    # difference of two nearly equal probabilities) makes the curve step by 4e-5 at the estimate, and a u that close
    # to one half cannot be read back
    a = _pb_real(EXACT, i=0, rel=1e-2)
    bad = {"i": 1, "fit": {"status": "contradicted", "contradicted_by": ["x"]}, "statements": a["statements"]}
    b = _pb_real([math.exp(8.2), math.exp(8.4), math.exp(9.3)], i=2, rel=1e-2)
    three = _pb_three()
    order = [_PB1, _PB2, _PB3]
    s0 = PB.statements(three, order)
    z = {"i": 3, "fit": PB.fit(s0), "statements": s0}
    D = [a, bad, b, z]
    n = 40                                                   # the stream's first 40 hold all three cases
    R = PB.replicates(D, n=n)
    assert R == PB.replicates(D, n=n)
    rng = np.random.default_rng([20261212, 2])
    pick = rng.integers(0, 3, size=n)
    u, v = rng.random(n), rng.random(n)
    est = [a, b, z]
    assert R["draw"] == [est[k]["i"] for k in pick] and 1 not in R["draw"], R["draw"]
    assert max(abs(x - y) for x, y in zip(R["u"], u)) == 0.0 and max(abs(x - y) for x, y in zip(R["v"], v)) == 0.0
    seen = set()
    for k in range(n):
        d = est[pick[k]]
        lo, hi = d["statements"]["lo"], d["statements"]["hi"]
        sg, mu = R["sigma"][k], R["mu"][k]
        if d is z and u[k] <= 0.5:
            assert sg == 0.0 and math.log(5000.0) - 1e-3 < mu < math.log(5050.0) + 1e-3, (sg, mu)
            seen.add("zero")
            continue
        assert 0.0 < sg <= FIT.SIGMA_MAX
        if sg < FIT.SIGMA_MAX:
            assert abs(FIT.confidence_sigma(lo, hi, sg, d["fit"]) - u[k]) < 1e-6, (k, sg, u[k])
        else:                                                # the curve does not reach u inside the range
            assert FIT.confidence_sigma(lo, hi, sg, d["fit"]) < u[k]
        assert abs(_pb_conditional(lo, hi, mu, sg) - v[k]) < 1e-5, (k, mu, v[k])
        seen.add("spread" if d is z else "fit")
    assert seen == {"zero", "spread", "fit"}, seen
    other = PB.replicates(D, n=n, stream=(20261212, 9))
    assert other["draw"] != R["draw"] or other["u"] != R["u"]
    ok("Part B item 2: each replicate lies on its draw's confidence curves at the stream's u and v")


def test_partb_curve_and_its_bands_by_hand():
    """Part B item 2 by hand. The curve is P(D >= E) at the central values; with a median of 5000 J and a spread of
    0.5 it is 0.5 at 5000 J and Phi(-1) at 5000 e^0.5 J. The band is the 2.5 and 97.5 percentiles over the
    replicates energy by energy: three replicates without spread at 5000, 6000 and 7000 J give (0.05, 1) at 5500 J
    and (0, 0.95) at 6500 J. The inputs' band is the same over the joint draws' own fits. The nonparametric curve
    at a draw is the mass of the cells whose value (the middle in the logarithm; the upper end of a cell from zero,
    the lower end of a cell without an upper end) lies at or above E, and the curve reported is its median over the
    draws.
    Catches: P(D <= E); the band's percentiles taken over the energies; the central curve taken as the replicates'
    median; a nonparametric cell counted by its lower end."""
    E = [5000.0, 5000.0 * math.exp(0.5), 5500.0, 6500.0]
    c = PB.curve(math.log(5000.0), 0.5, E)
    assert abs(c[0] - 0.5) < 1e-12 and abs(c[1] - 0.158655253931) < 1e-10, c
    reps = {"mu": [math.log(5000.0), math.log(6000.0), math.log(7000.0)], "sigma": [0.0, 0.0, 0.0]}
    lo, hi = PB.band(reps["mu"], reps["sigma"], E)
    assert abs(lo[2] - 0.05) < 1e-12 and hi[2] == 1.0 and lo[3] == 0.0 and abs(hi[3] - 0.95) < 1e-12, (lo, hi)
    assert lo[0] == 1.0 and hi[0] == 1.0
    est = {"cells": [[0.0, 3000.0], [4000.0, 5000.0], [6000.0, 7000.0], [8000.0, math.inf]],
           "mass": [0.125, 0.25, 0.5, 0.125]}
    got = PB.np_curve(est, [2999.0, 3000.0, 3001.0, 4472.0, 4473.0, 6480.0, 6481.0, 8000.0, 8001.0])
    assert got == [1.0, 1.0, 0.875, 0.875, 0.625, 0.625, 0.125, 0.125, 0.0], got
    # the central values (5200 J), the replicates (5000, 6000, 7000 J) and the draws' own fits (5000, 5200, 7000 J)
    # all differ, so that none of the three curves can stand in for another
    D = []
    for k, (m, sg) in enumerate(((5000.0, 0.0), (5200.0, 0.0), (7000.0, 0.0))):
        d = _pb_draw("zero_sigma", m, sg, (m, m), (0.0, 0.1), m, i=k)
        d["fit"]["np"].update(cells=[[m - 100.0, m + 100.0]], mass=[1.0])
        D.append(d)
    D.append(_pb_draw("contradicted", i=3, by=["x"]))
    out = PB.item2(D, reps, math.log(5200.0), 0.0, energies=E)
    assert out["energies_J"] == E and out["curve"] == [1.0, 0.0, 0.0, 0.0], out["curve"]
    assert abs(out["band"][0][2] - 0.05) < 1e-12 and out["band"][1][2] == 1.0 and out["band"][0][3] == 0.0
    assert abs(out["band"][1][3] - 0.95) < 1e-12 and out["band"][0][0] == 1.0, out["band"]
    assert out["inputs_band"][0] == [1.0, 0.0, 0.0, 0.0], out["inputs_band"]
    assert out["inputs_band"][1][:2] == [1.0, 0.0] and abs(out["inputs_band"][1][2] - 0.95) < 1e-12
    assert abs(out["inputs_band"][1][3] - 0.95) < 1e-12 and out["np_curve"] == [1.0, 0.0, 0.0, 0.0], out
    assert out["replicates"] == 3 and out["draws"] == 3
    ok("Part B item 2: the curve, its band, the inputs' band and the nonparametric curve, by hand")


def test_partb_leave_one_out_at_a_draw_and_over_the_draws():
    """Part B item 3. At a draw with three tests: leaving out the first, the other two allow (4900, 5050] and their
    fit without spread has the median 4974.4 J, so the first test's probability is 1 with its threshold at 4800 J
    and 0 with it at 5200 J; the third test, which did not propagate, has its threshold at 6000 J above the others'
    median of 5024.9 J and the probability 0. A left-out test's threshold of zero gives 1 and one above the ceiling
    0; a failed search gives none. Where another test contradicts the draw there is no probability, but the
    contradicted test itself, left out, has one. Over two draws the first test's probability is the mean, 0.5; the
    scores are (ln 0.5)/3 and 0.25/3 against the comparator's -1.059351 and 0.398148 for two propagated among
    three. The in-sample count is the sum over the tests of P(D >= EX) at the draw's own fit, averaged over the
    draws with an estimate: (2 + 1)/2.
    Catches: the test left out kept in its own fit; the need in place of the threshold as EX; a draw contradicted
    by another test averaged in; the scores taken on the in-sample probabilities; the count averaged over all
    draws."""
    order = [_PB1, _PB2, _PB3]
    A, B = _pb_three(), _pb_three(thr1=5200.0)
    la = PB.loo(A, order)
    assert [la[t]["p"] for t in order] == [1.0, 1.0, 0.0], la
    assert abs(la[_PB1]["median_J"] - math.sqrt(4900.0 * 5050.0)) < 1e-9 and la[_PB1]["EX_J"] == 4800.0
    assert abs(la[_PB3]["median_J"] - math.sqrt(5000.0 * 5050.0)) < 1e-9 and la[_PB3]["EX_J"] == 6000.0
    lb = PB.loo(B, order)
    assert [lb[t]["p"] for t in order] == [0.0, 1.0, 0.0], lb
    z = PB.loo(dict(A, **{_PB3: _pb_rec(_pb_thr(0.0, "zero"))}), order)
    assert z[_PB1]["p"] is None and z[_PB1]["status"] == "impossible" and z[_PB2]["p"] is None, z
    assert z[_PB3]["p"] == 1.0 and z[_PB3]["EX_J"] == 0.0, z
    ab = PB.loo(dict(A, **{_PB3: _pb_rec(_pb_thr(759375.0, "above"))}), order)
    assert ab[_PB3]["p"] == 0.0 and ab[_PB1]["p"] == 1.0, ab
    fl = PB.loo(dict(A, **{_PB3: _pb_rec(_pb_thr(0.0, "failed"))}), order)
    assert fl[_PB3]["p"] is None and fl[_PB3]["status"] == "no_threshold" and fl[_PB1]["p"] == 1.0, fl
    ia, ib = PB.in_sample(A, order, PB.fit(PB.statements(A, order))), PB.in_sample(B, order, PB.fit(PB.statements(B, order)))
    assert ia == {"expected": 2.0, "tests": 3} and ib == {"expected": 1.0, "tests": 3}, (ia, ib)
    bad = dict(A, **{_PB3: _pb_rec(_pb_thr(0.0, "zero"))})
    D = [PB.at_draw(r, order, i=k) for k, r in enumerate((A, B, bad))]
    assert D[2]["fit"]["status"] == "contradicted" and D[2]["in_sample"] is None
    out = PB.item3(D, order, [True, True, False])
    assert out["p"][:2] == [0.5, 1.0] and abs(out["p"][2] - 1.0 / 3.0) < 1e-15 and out["draws_used"] == [2, 2, 3], out
    two = PB.item3(D[:2], order, [True, True, False])
    assert two["p"] == [0.5, 1.0, 0.0] and two["draws_used"] == [2, 2, 2], two
    assert abs(two["loo"]["log"] - math.log(0.5) / 3.0) < 1e-15 and abs(two["loo"]["brier"] - 0.25 / 3.0) < 1e-15
    assert abs(two["comparator"]["log"] + 1.059351) < 5e-7 and abs(two["comparator"]["brier"] - 0.398148) < 5e-7
    assert abs(two["difference_log"] - (math.log(0.5) / 3.0 + 1.0593512)) < 1e-6
    assert two["in_sample_expected"] == 1.5 and two["observed"] == 2 and out["in_sample_expected"] == 1.5
    only_b = PB.item3(D[1:2], order, [True, True, False])    # the first test propagated and is given no chance
    assert only_b["p"] == [0.0, 1.0, 0.0] and only_b["loo"]["log"] == -math.inf
    assert abs(only_b["loo"]["brier"] - 1.0 / 3.0) < 1e-15
    ok("Part B item 3: leave-one-out at a draw and over the draws, the scores and the in-sample count")


def test_partb_weights_by_hand():
    """Part B item 4 by hand. Four completed draws with weights 1, 1, 2 and, contradicted, 0: the effective number
    is 16/6 and its fraction of the four 2/3. An input 1, 2, 3, 4 has the unweighted mean 2.5 and standard deviation
    1.290994 and the weighted mean 2.25: a move of -0.193649. The raw likelihood's weights stand beside. A draw with
    a test left out is left out of the weighted analysis and counted; the fraction stays over the completed draws.
    The largest move among the tests' own contacts is reported with its test.
    Catches: the contradicted draw given a weight; the fraction taken over the draws that enter; the move left in
    the input's units; the raw likelihood used as the registered weight; a draw with a test left out weighted."""
    D = [_pb_draw("fit", 5000.0, 0.2, lw=0.0, i=0), _pb_draw("fit", 5100.0, 0.2, lw=0.0, i=1),
         _pb_draw("fit", 5200.0, 0.2, lw=math.log(2.0), i=2), _pb_draw("contradicted", i=3, by=["x"])]
    for d, raw in zip(D, (math.log(3.0), 0.0, 0.0, None)):
        d["fit"]["loglik"] = raw
    x = [1.0, 2.0, 3.0, 4.0]
    lnh = {"M50_PT_Exp1": [0.0, 0.0, 1.0, 5.0], "M50_PT_Exp2": [4.0, 3.0, 2.0, 1.0]}
    out = PB.item4(D, {"k_r": x}, lnh)
    assert out["completed"] == 4 and out["entered"] == 4 and out["contradicted"] == 1 and out["left_out"] == []
    assert abs(out["ess"] - 16.0 / 6.0) < 1e-12 and abs(out["ess_fraction"] - 2.0 / 3.0) < 1e-12, out
    assert abs(out["moves"]["k_r"] + 0.25 / 1.2909944487) < 1e-9, out["moves"]
    assert abs(out["raw"]["ess"] - 25.0 / 11.0) < 1e-12 and abs(out["raw"]["moves"]["k_r"] + 0.9 / 1.2909944487) < 1e-9
    # contacts: PT1's weighted mean 0.5 against 1.5 (sd 2.380476): -0.420084; PT2's 2.75 against 2.5: +0.193649
    assert out["largest_contact_move"]["test"] == "M50_PT_Exp1"
    assert abs(out["largest_contact_move"]["move"] + 1.0 / 2.3804761428) < 1e-9, out["largest_contact_move"]
    D[1]["fit"]["left_out"] = ["M50_PP_Exp1"]
    two = PB.item4(D, {"k_r": x}, lnh)
    assert two["entered"] == 3 and two["left_out"] == [1] and two["completed"] == 4, two
    assert abs(two["ess"] - 9.0 / 5.0) < 1e-12 and abs(two["ess_fraction"] - 0.45) < 1e-12
    assert abs(two["moves"]["k_r"] - ((1.0 + 6.0) / 3.0 - 2.5) / 1.2909944487) < 1e-9
    ok("Part B item 4: the weights, the effective number and the moves, by hand")


def test_partb_sensitivities_over_the_draws_by_hand():
    """Part B item 5 over the draws, by hand. A sensitivity's median is taken as M is, over the draws at which its
    own fit has an estimate, and its move is M_s / M - 1. With M = 5400 J and S = 0.25: (a) medians 5100, 5500,
    5700 give 5500 J and +1.8519 %; (c) also gives the fall of the spread, 1 - 0.20/0.25; (e) gives the spread over
    S and the median share, the fitted median over the median ejected energy; (g) the ratio of the parallel median to
    the series one. (h): where mu is exactly 8 + 0.1 ln h_1 - 0.3 ln h_2 over twenty draws the slopes are recovered,
    their sum is -0.2 and the median moves by exp(0.6256 x -0.2) - 1, 0.6256 being the mean of ln h_c under a
    density uniform over 200 to 3,700 W/(m2 K) less that under one uniform in the logarithm; with fewer draws than
    slopes it is not computed. The exact weights, the product of the contacts, stand beside with their effective
    number.
    Catches: the sensitivity's median taken over the registered fit's draws or as a mean; the move as a difference
    in joules; the slopes' sum replaced by their mean; the shift taken with the wrong sign; a draw without an
    estimate under the sensitivity entering."""
    D = []
    rows = [(5100.0, 0.20, 5000.0, 0.50, 6000.0, 5000.0), (5500.0, 0.10, 5600.0, 0.55, 6600.0, 5500.0),
            (5700.0, 0.30, 5700.0, 0.60, 6300.0, 6300.0)]
    for k, (ma, sc, me, se, mp, ms) in enumerate(rows):
        d = _pb_draw("fit", 5400.0, 0.25, i=k)
        d["sens"] = {"a": {"status": "fit", "median_J": ma, "sigma": 0.3},
                     "c": {"status": "fit", "median_J": 5300.0, "sigma": sc},
                     "e": {"status": "fit", "median_J": me, "sigma": se},
                     "g_parallel": {"status": "fit", "median_J": mp, "sigma": 0.2},
                     "g_series": {"status": "fit", "median_J": ms, "sigma": 0.2}}
        D.append(d)
    D.append(dict(_pb_draw("fit", 5400.0, 0.25, i=3),
                  sens={"a": {"status": "contradicted", "median_J": None, "sigma": None},
                        "c": {"status": "fit", "median_J": 5300.0, "sigma": 0.20},
                        "e": {"status": "one_sided_data", "median_J": None, "sigma": None},
                        "g_parallel": {"status": "fit", "median_J": 6300.0, "sigma": 0.2},
                        "g_series": {"status": "one_sided_data", "median_J": None, "sigma": None}}))
    out = PB.item5(D, 5400.0, 0.25, ejected_median_J=140000.0)
    assert out["a"]["median_J"] == 5500.0 and out["a"]["draws"] == 3 and abs(out["a"]["move"] - 100.0 / 5400.0) < 1e-12
    assert out["c"]["draws"] == 4 and out["c"]["sigma"] == 0.20 and abs(out["c"]["fall_of_sigma"] - 0.2) < 1e-12
    assert abs(out["c"]["move"] + 100.0 / 5400.0) < 1e-12
    assert out["e"]["median_J"] == 5600.0 and abs(out["e"]["median_share"] - 0.04) < 1e-15
    assert abs(out["e"]["sigma_over_S"] - 2.2) < 1e-12 and abs(out["e"]["move"] - 200.0 / 5400.0) < 1e-12
    assert out["g"]["parallel_J"] == 6300.0 and out["g"]["series_J"] == 5500.0, out["g"]
    assert abs(out["g"]["parallel_over_series"] - 6300.0 / 5500.0) < 1e-12 and out["g"]["draws"] == [4, 3]
    assert "b" not in out or out["b"]["draws"] == 0
    # a registered spread of zero has no fall and no ratio to give: both are left unsaid, never divided by zero
    z = PB.item5(D, 5400.0, 0.0, ejected_median_J=140000.0)
    assert z["c"]["fall_of_sigma"] is None and z["e"]["sigma_over_S"] is None and z["e"]["median_J"] == 5600.0
    shift = (3700.0 * math.log(3700.0) - 200.0 * math.log(200.0)) / 3500.0 - 1.0 \
        - 0.5 * (math.log(200.0) + math.log(3700.0))
    assert abs(shift - 0.6256) < 5e-5 and abs(PB.CONTACT_SHIFT - shift) < 1e-12
    rng = np.random.default_rng(5)
    lnh = rng.uniform(math.log(200.0), math.log(3700.0), size=(20, 2))
    H = []
    for k in range(20):
        mu = 8.0 + 0.1 * lnh[k, 0] - 0.3 * lnh[k, 1]
        H.append(_pb_draw("fit", math.exp(mu), 0.25, i=k))
    H.insert(7, _pb_draw("contradicted", i=99, by=["x"]))
    L = np.insert(lnh, 7, [5.0, 5.0], axis=0)
    h = PB.sensitivity_h(H, L, ["t1", "t2"])
    assert max(abs(a - b) for a, b in zip(h["slopes"], (0.1, -0.3))) < 1e-9 and h["draws"] == 20, h
    assert abs(h["sum_of_slopes"] + 0.2) < 1e-9 and abs(h["move"] - (math.exp(-0.2 * shift) - 1.0)) < 1e-9
    w = np.exp(lnh.sum(axis=1))
    assert abs(h["exact"]["ess"] - w.sum() ** 2 / (w ** 2).sum()) < 1e-9
    med = sorted((math.exp(8.0 + 0.1 * a - 0.3 * b), x) for (a, b), x in zip(lnh, w))
    cum, want = 0.0, None
    for m, x in med:
        cum += x
        if cum >= 0.5 * w.sum():
            want = m
            break
    plain = float(np.median([m for m, _ in med]))
    assert abs(h["exact"]["median_J"] - want) < 1e-9 and abs(h["exact"]["move"] - (want / plain - 1.0)) < 1e-12
    few = PB.sensitivity_h(H[:3], L[:3], ["t1", "t2"])
    assert few["move"] is None and few["draws"] == 3 and "fewer" in few["not_computed"], few
    ok("Part B item 5: each sensitivity's median and move over the draws, and the contact's first-order reading")


def test_partb_sensitivity_i_at_the_nominal_draw_by_hand():
    """Part B item 5 (i), at the nominal draw only: the needs under constant power over 240 s fitted alone, against
    the same tests' needs under the pulse fitted alone. With two needs at e^8 and e^9 under the pulse and at e^8.5
    and e^10.5 under 240 s the medians are e^8.5 and e^9.5 and the spreads 0.5 and 1: the median is e - 1 higher
    and the spread twice as large. A test that did not propagate enters neither fit.
    Catches: the thresholds of the tests that did not propagate entered; the pulse's needs fitted with them; the
    ratio taken the other way."""
    lo8, hi8 = _narrow([math.exp(8.0), math.exp(9.0)])
    lo2, hi2 = _narrow([math.exp(8.5), math.exp(10.5)])
    table = {_PB1: {"propagated": True, "xs_240": {"need": {"by_step16s_rule_from_the_archives_runs":
                                                            {"lo_J": lo2[0], "hi_J": hi2[0]}}}},
             _PB2: {"propagated": True, "xs_240": {"need": {"by_step16s_rule_from_the_archives_runs":
                                                            {"lo_J": lo2[1], "hi_J": hi2[1]}}}},
             _PB3: {"propagated": False, "xs_240": None}}
    nominal = {_PB1: _pb_rec(_pb_thr(2000.0), _pb_need(lo8[0], hi8[0])),
               _PB2: _pb_rec(_pb_thr(2000.0), _pb_need(lo8[1], hi8[1])),
               _PB3: _pb_rec(_pb_thr(3000.0))}
    out = PB.sensitivity_i(table, nominal, [_PB1, _PB2, _PB3])
    assert out["tests"] == [_PB1, _PB2] and out["pulse"]["status"] == "fit" and out["over_240_s"]["status"] == "fit"
    assert abs(out["pulse"]["mu"] - 8.5) < 1e-5 and abs(out["over_240_s"]["mu"] - 9.5) < 1e-5, out
    assert abs(out["median_higher_by"] - (math.e - 1.0)) < 1e-4 and abs(out["spread_ratio"] - 2.0) < 1e-4, out
    ok("Part B item 5 (i): the needs under 240 s against the same needs under the pulse, at the nominal draw")


def test_partb_in_sample_count_leaves_out_a_draw_with_a_failed_search():
    """The in-sample count stands against the propagations observed among all the tests, so a draw at which a
    search failed, whose sum runs over fewer tests, is left out of the count's average and named, though the draw
    keeps its estimate and its other tests' leave-one-out probabilities. Three draws whose sums are 2, 1 and, over
    the two tests left at the third, 2: the count is 1.5 over two draws, not 5/3 over three.
    Catches: a sum over fewer tests averaged in with the sums over all of them."""
    order = [_PB1, _PB2, _PB3]
    A, B = _pb_three(), _pb_three(thr1=5200.0)
    F = dict(A, **{_PB3: _pb_rec(_pb_thr(0.0, "failed"))})
    D = [PB.at_draw(r, order, i=k) for k, r in enumerate((A, B, F))]
    assert D[2]["fit"]["status"] == "zero_sigma" and D[2]["in_sample"] == {"expected": 2.0, "tests": 2}, D[2]
    out = PB.item3(D, order, [True, True, False])
    assert out["in_sample_expected"] == 1.5 and out["in_sample_draws"] == 2, out
    assert out["in_sample_left_out"] == [2] and out["draws_used"] == [3, 3, 2], out
    ok("Part B item 3: a draw with a failed search is left out of the in-sample count and named")


def test_partb_at_a_draw_the_fit_under_each_sensitivity_by_hand():
    """What Part B keeps of one joint draw: the registered fit and its statements, each test's threshold, and the
    fit made again under each sensitivity, without its intervals. Five tests that one energy fits, so that every
    fit has no spread and its median is the middle, in the logarithm, of the energies its statements allow:
    registered (5010, 5020]; (a) without M50_PT_Exp2's bound at 5020, (5010, 5030]; (b) with that test at or above
    5020, (5020, 5030]; (c) without the two weak triggers, (5000, 5020]; a factor of 1.002 on M50_PT_Exp2 alone,
    (5010, 5030]; the four parallel tests alone (5000, 5020] and the one series test alone its own bracket,
    (5010, 5090]. With M50_PP_Exp1's need ending at 5015 and being its threshold, registered (5010, 5015] and (d),
    which keeps only that the heat reached that threshold, (5010, 5020].
    Catches: a sensitivity fitted on the registered statements; a scale or a group filed under another's name; a
    group fitted with the tests outside it; the registered fit made under a change."""
    PT1, PT2, PT4, ST3 = "M50_PT_Exp1", "M50_PT_Exp2", "M50_PT_Exp4", "M50_ST_Exp3"
    order = [PT1, PT2, PT4, _PB1, ST3]
    recs = {PT1: _pb_rec(_pb_thr(5040.0)), PT2: _pb_rec(_pb_thr(5020.0)),
            PT4: _pb_rec(_pb_thr(4800.0), _pb_need(5000.0, 5100.0)),
            _PB1: _pb_rec(_pb_thr(4960.0), _pb_need(4900.0, 5030.0, at_threshold=True)),
            ST3: _pb_rec(_pb_thr(4990.0), _pb_need(5010.0, 5090.0))}
    mid = lambda a, b: math.sqrt(a * b)
    d = PB.at_draw(recs, order, i=7, scales={"e": {PT2: 1.002}}, groups={"g_parallel": [PT1, PT2, PT4, _PB1],
                                                                        "g_series": [ST3]})
    assert d["i"] == 7 and d["fit"]["status"] == "zero_sigma" and abs(d["fit"]["median_J"] - mid(5010, 5020)) < 1e-9
    assert d["statements"]["tests"] == order and d["statements"]["hi"] == [5040.0, 5020.0, 5100.0, 5030.0, 5090.0]
    assert d["EX_J"] == {PT1: 5040.0, PT2: 5020.0, PT4: 4800.0, _PB1: 4960.0, ST3: 4990.0}, d["EX_J"]
    want = {"a": mid(5010, 5030), "b": mid(5020, 5030), "c": mid(5000, 5020), "d": mid(5010, 5020),
            "e": mid(5010, 5030), "g_parallel": mid(5000, 5020), "g_series": mid(5010, 5090)}
    assert sorted(d["sens"]) == sorted(want), sorted(d["sens"])
    for name, m in want.items():
        f = d["sens"][name]
        assert f["status"] == "zero_sigma" and abs(f["median_J"] - m) < 1e-9, (name, f["median_J"], m)
        assert "interval_mu" not in f and "np" not in f, name
    assert d["sens"]["g_series"]["n_statements"] == 1 and d["sens"]["a"]["n_statements"] == 4
    r2 = dict(recs, **{_PB1: _pb_rec(_pb_thr(4960.0), _pb_need(4900.0, 5015.0, at_threshold=True))})
    d2 = PB.at_draw(r2, order)
    assert abs(d2["fit"]["median_J"] - mid(5010, 5015)) < 1e-9 and d2["i"] is None
    assert abs(d2["sens"]["d"]["median_J"] - mid(5010, 5020)) < 1e-9, d2["sens"]["d"]
    assert sorted(d2["sens"]) == ["a", "b", "c", "d"]
    ok("Part B: at one joint draw, the fit under each sensitivity by hand")


# ------------------------------------------------------------------------------------------------ Part A's summaries
import stage18_parta as PA               # noqa: E402

_PA_A, _PA_B = "M50_PP_Exp1", "M50_PT_Exp1"


def _pa_need(status, E=None, at_threshold=False):
    if status == "bracket":
        return {"status": "bracket", "lo_J": 0.99 * E, "hi_J": 1.01 * E, "E_J": E, "at_threshold": at_threshold}
    return {"status": status, "lo_J": None, "hi_J": None, "E_J": None, "at_threshold": False}


def test_parta_percentile_by_the_linear_rule_carries_an_infinite_value():
    """Part A item 1 gives each test's threshold over the joint draws by its median and its 2.5 and 97.5
    percentiles, a threshold above the ceiling entering as infinite (the predictions, Part A item 1; D223 (1)). The
    percentile is the linear rule's: the value at position (n - 1) q / 100 of the sorted values, the two neighbours
    joined by a line. Where the upper neighbour is infinite and the position lies above the lower one, the percentile
    is infinite; where the position falls on a finite value it is that value. By hand: of 0, 10, 20, 30, 40 the 2.5
    percentile lies at position 0.1, 1.0, and the 97.5 at 3.9, 39.0; of 1, 2, infinite the median is 2, the 25th
    percentile 1.5 and the 97.5 infinite; of 1, 2, 3, infinite the median is 2.5. Over finite values it is numpy's.
    Catches: a percentile that is not a number beside an infinite value; the nearest rank taken; the position counted
    from one; an infinite value dropped."""
    assert PA.percentile([3.0, 1.0, 2.0, 5.0, 4.0], 50.0) == 3.0
    assert PA.percentile([1.0, 2.0, 3.0, 4.0], 50.0) == 2.5
    assert abs(PA.percentile([40.0, 10.0, 20.0, 30.0, 0.0], 2.5) - 1.0) < 1e-12
    assert abs(PA.percentile([0.0, 10.0, 20.0, 30.0, 40.0], 97.5) - 39.0) < 1e-12
    assert PA.percentile([2.0, math.inf, 1.0], 50.0) == 2.0
    assert PA.percentile([2.0, math.inf, 1.0], 25.0) == 1.5
    assert PA.percentile([2.0, math.inf, 1.0], 97.5) == math.inf
    assert PA.percentile([math.inf, 1.0, math.inf], 50.0) == math.inf
    assert PA.percentile([1.0, 2.0, 3.0, math.inf], 50.0) == 2.5
    assert PA.percentile([1.0, 2.0, 3.0, math.inf], 75.0) == math.inf
    assert PA.percentile([1.0, math.inf, math.inf], 75.0) == math.inf
    assert PA.percentile([7.0], 2.5) == 7.0 and PA.percentile([7.0], 97.5) == 7.0
    assert PA.percentile([], 50.0) is None
    v = [math.exp(0.37 * k % 2.9) for k in range(23)]
    for q in (2.5, 25.0, 50.0, 61.0, 97.5):
        assert abs(PA.percentile(v, q) - float(np.percentile(v, q))) < 1e-12, q
    ok("Part A: the percentile is the linear rule's and carries an infinite value")


def test_parta_item1_each_tests_threshold_and_need_over_the_draws_by_hand():
    """Part A item 1 on eight joint draws of two tests, by hand (the predictions, Part A item 1). The test that
    propagated has thresholds 4000, 5000, zero, above, failed, 6000, 4400 and 4600 J: seven enter, zero as 0 J and
    above as infinite, and the failed one is left out and counted. Sorted, 0, 4000, 4400, 4600, 5000, 6000, infinite:
    the median is 4600 J, the 2.5 percentile lies at position 0.15, 600 J, and the 97.5 at position 5.85, between
    6000 J and infinite, so it is infinite. Its need ended with a bracket at three draws, 5200 J of its own and 5000
    and 4600 J at the threshold: the median is 5000 J, the percentiles 4620 and 5190 J, and the need is the threshold
    in 2 of 3. The five other endings are counted beside: zero, above, failed, not monotone, unfinished. The test
    that did not propagate has thresholds 5000 to 5700 J in steps of 100: the median 5350 J, the percentiles 5017.5
    and 5682.5 J, and no need.
    Catches: a threshold of zero or above left out of the percentiles; a failed search entering; the fraction taken
    over all the draws and not over those with a need's bracket; a need's bracket at the threshold not counted as a
    bracket; an ending other than a bracket dropped without a count; a missing search passed over in silence."""
    thr = [("bracket", 4000.0), ("bracket", 5000.0), ("zero", None), ("above", 9.9e5), ("failed", None),
           ("bracket", 6000.0), ("bracket", 4400.0), ("bracket", 4600.0)]
    need = [("bracket", 5200.0, False), ("bracket", 5000.0, True), ("zero", None, False), ("above", None, False),
            ("failed", None, False), ("not_monotone", None, False), ("unfinished", None, False),
            ("bracket", 4600.0, True)]
    S = {}
    for i in range(8):
        S[(i, _PA_A)] = _pb_rec(_pb_thr(thr[i][1], thr[i][0]), _pa_need(*need[i]))
        S[(i, _PA_B)] = _pb_rec(_pb_thr(5000.0 + 100.0 * i))
    order = [_PA_A, _PA_B]
    D = PA.draws(S, order, 8)
    assert len(D) == 8 and D[3][_PA_B]["threshold"]["E_J"] == 5300.0 and sorted(D[0]) == sorted(order)
    out = PA.item1(D, order)
    assert out["draws"] == 8 and list(out["tests"]) == order
    a, b = out["tests"][_PA_A], out["tests"][_PA_B]
    t = a["threshold"]
    assert a["propagated"] is True and (t["n"], t["failed"], t["zero"], t["above"]) == (7, 1, 1, 1), t
    assert t["median_J"] == 4600.0 and abs(t["lo_J"] - 600.0) < 1e-9 and t["hi_J"] == math.inf, t
    n = a["need"]
    assert n["n"] == 3 and n["median_J"] == 5000.0 and abs(n["lo_J"] - 4620.0) < 1e-9, n
    assert abs(n["hi_J"] - 5190.0) < 1e-9 and n["at_threshold"] == 2 and abs(n["fraction"] - 2.0 / 3.0) < 1e-15, n
    assert n["other"] == {"zero": 1, "above": 1, "failed": 1, "not_monotone": 1, "unfinished": 1}, n["other"]
    t = b["threshold"]
    assert b["propagated"] is False and b["need"] is None and (t["n"], t["failed"], t["zero"], t["above"]) == (8, 0, 0, 0)
    assert t["median_J"] == 5350.0 and abs(t["lo_J"] - 5017.5) < 1e-9 and abs(t["hi_J"] - 5682.5) < 1e-9, t
    # a propagated test whose need never ended with a bracket has a count of none and no fraction
    S2 = {(i, _PA_A): _pb_rec(_pb_thr(4000.0), _pa_need("not_monotone")) for i in range(2)}
    n2 = PA.item1(PA.draws(S2, [_PA_A], 2), [_PA_A])["tests"][_PA_A]["need"]
    assert n2["n"] == 0 and n2["fraction"] is None and n2["median_J"] is None and n2["other"]["not_monotone"] == 2
    try:
        PA.draws(S, order, 9)
        raise AssertionError("a joint draw without its searches was passed over")
    except KeyError:
        pass
    # a record the summaries cannot read is an error, never a silent count: a test that propagated at one draw and
    # not at another, and an ending of a search that the search does not have
    for bad in ({0: _pb_rec(_pb_thr(4000.0), _pa_need("bracket", 4100.0)), 1: _pb_rec(_pb_thr(4000.0))},
                {0: _pb_rec(dict(_pb_thr(4000.0), status="lost"))},
                {0: _pb_rec(_pb_thr(4000.0), _pa_need("lost"))}):
        try:
            PA.item1([{_PA_A: r} for _, r in sorted(bad.items())], [_PA_A])
            raise AssertionError("a record that cannot be read was summarised")
        except ValueError:
            pass
    ok("Part A item 1: each test's threshold and need over the draws, by hand")


def _pa_archive(prop, d3_need=None, d3_thr=None, E_e=1.0e5, connection="parallel"):
    return {"propagated": prop, "E_e_J": E_e, "connection": connection,
            "d3_need": None if d3_need is None else {"E_J": d3_need},
            "d3_threshold": None if d3_thr is None else {"E_J": d3_thr}}


def test_parta_item2_three_dimensional_ratio_by_hand():
    """Part A item 2 on five made-up tests, by hand (the predictions, Part A item 2; D221 (1)). The ratio is the
    archive's three-dimensional value over the cross-section's at the nominal draw: for the need where the test
    propagated and the archive holds a three-dimensional need, 5500 over 5000 J, 1.1, though the archive also holds
    that test's three-dimensional threshold; for the threshold where the archive holds only a three-dimensional
    threshold, 6300 over 6000 J in a test that propagated and 7000 over 7000 J in one that did not; and none where
    the archive holds neither.
    Catches: the threshold's ratio taken where the need's is registered; the cross-section's value over the
    three-dimensional one; a test without a three-dimensional value given a ratio; the need's ratio taken against the
    threshold's midpoint."""
    T = ["t1", "t2", "t3", "t4", "t5"]
    arch = {"t1": _pa_archive(True, d3_need=5500.0, d3_thr=4200.0), "t2": _pa_archive(True, d3_thr=6300.0),
            "t3": _pa_archive(False, d3_thr=7000.0), "t4": _pa_archive(False), "t5": _pa_archive(True)}
    nom = {"t1": _pb_rec(_pb_thr(4000.0), _pb_need(4950.0, 5050.0)),
           "t2": _pb_rec(_pb_thr(6000.0), _pb_need(5970.0, 6030.0, at_threshold=True)),
           "t3": _pb_rec(_pb_thr(7000.0)), "t4": _pb_rec(_pb_thr(8000.0)),
           "t5": _pb_rec(_pb_thr(3000.0), _pb_need(3500.0, 3600.0))}
    out = PA.item2(arch, nom, T)
    r = out["tests"]
    assert list(r) == T
    assert r["t1"]["of"] == "need" and abs(r["t1"]["ratio"] - 1.1) < 1e-15 and r["t1"]["d3_J"] == 5500.0
    assert r["t1"]["xs_J"] == 5000.0
    assert r["t2"]["of"] == "threshold" and abs(r["t2"]["ratio"] - 1.05) < 1e-15 and r["t2"]["xs_J"] == 6000.0
    assert r["t3"]["of"] == "threshold" and r["t3"]["ratio"] == 1.0
    assert r["t4"] == {"of": None, "ratio": None, "d3_J": None, "xs_J": None} and r["t5"]["ratio"] is None
    assert out["with_a_ratio"] == ["t1", "t2", "t3"] and out["without"] == ["t4", "t5"]
    ok("Part A item 2: the three-dimensional ratio by hand")


def test_parta_item2_on_the_archive_gives_the_predictions_ten_ratios():
    """Part A item 2 on the archive's records and Part A0's searches at the nominal draw: the ten ratios the
    predictions state, to their three decimals, and no ratio for the six other tests, none of which propagated.
    Catches: a ratio that is not the one registered; a ratio given to a test whose three-dimensional value the
    archive does not hold."""
    arch = json.load(open(os.path.join(RES_DIR, "stage18_records.json")))["tests"]
    S = RUN.searches("a0")
    nom = {t: S[("nominal", t)] for t in IN15.TEST_ORDER}
    out = PA.item2(arch, nom, IN15.TEST_ORDER)
    want = {"M50_PP_Exp1": ("need", 0.939), "M50_PP_Exp4": ("need", 0.971), "M50_PP_Exp2": ("need", 0.992),
            "M50_PT_Exp4": ("need", 0.997), "M50_SP_Exp3": ("need", 1.004), "M50_SP_Exp1": ("need", 1.023),
            "M50_SP_Exp2": ("need", 1.026), "M50_ST_Exp4": ("need", 1.065), "M50_ST_Exp3": ("threshold", 1.024),
            "M50_PT_Exp1": ("threshold", 1.000)}
    for t in IN15.TEST_ORDER:
        r = out["tests"][t]
        if t in want:
            assert r["of"] == want[t][0] and round(r["ratio"], 3) == want[t][1], (t, r)
        else:
            assert r["ratio"] is None and not arch[t]["propagated"], (t, r)
    assert len(out["with_a_ratio"]) == 10 and len(out["without"]) == 6
    ok("Part A item 2: the archive gives the predictions' ten ratios")


def test_partb_scales_and_groups_of_the_sensitivities_by_hand():
    """What sensitivities (e), (f) and (g) of Part B item 5 take from the records, on five made-up tests by hand
    (the predictions, Part B item 5; D221 (8)). (e): a test's energies are divided by its own fitted ejected energy
    and carried back to joules by the median of the tests' ejected energies, so the factor is that median over the
    test's own: with 100, 200, 400, 800 and 1600 J the median is 400 J and the factors 4, 2, 1, 0.5 and 0.25. (f):
    the test's ratio of Part A item 2, and 1 where it has none: 1.1, 1, 0.9, 0.8, 1. Beside it, a test without a
    ratio takes the geometric mean of its connection's ratios: 1.1 for the parallel one and the root of 0.72 for the
    series one. (g): the parallel tests and the series tests, each in the tests' order.
    Catches: the factor of (e) inverted; the mean of the ejected energies in place of their median; a test without a
    ratio taking the other connection's mean, or the arithmetic mean; the ratio inverted; a group holding the other
    connection's tests."""
    T = ["t1", "t2", "t3", "t4", "t5"]
    arch = {"t1": _pa_archive(True, E_e=100.0), "t2": _pa_archive(False, E_e=200.0),
            "t3": _pa_archive(True, E_e=400.0, connection="series"),
            "t4": _pa_archive(True, E_e=800.0, connection="series"),
            "t5": _pa_archive(False, E_e=1600.0, connection="series")}
    ratios = {"tests": {"t1": {"ratio": 1.1}, "t2": {"ratio": None}, "t3": {"ratio": 0.9}, "t4": {"ratio": 0.8},
                        "t5": {"ratio": None}}}
    sc = PB.scales(arch, ratios, T)
    assert sc["ejected_median_J"] == 400.0
    assert sc["e"] == {"t1": 4.0, "t2": 2.0, "t3": 1.0, "t4": 0.5, "t5": 0.25}, sc["e"]
    assert sc["f"] == {"t1": 1.1, "t2": 1.0, "t3": 0.9, "t4": 0.8, "t5": 1.0}, sc["f"]
    fc = sc["f_connection"]
    assert fc["t1"] == 1.1 and fc["t3"] == 0.9 and fc["t4"] == 0.8
    assert abs(fc["t2"] - 1.1) < 1e-15 and abs(fc["t5"] - math.sqrt(0.72)) < 1e-15, fc
    assert PB.groups(arch, T) == {"g_parallel": ["t1", "t2"], "g_series": ["t3", "t4", "t5"]}
    # a connection none of whose tests has a ratio has no mean to give, and none is made up
    try:
        PB.scales(arch, {"tests": {"t1": {"ratio": 1.1}, "t2": {"ratio": None}, "t3": {"ratio": None},
                                   "t4": {"ratio": None}, "t5": {"ratio": None}}}, T)
        raise AssertionError("a connection without a ratio was given a mean")
    except ValueError:
        pass
    # the sixteen tests of the archive: the median of their fitted ejected energies is the predictions' 140,284.4 J,
    # and the six tests without a ratio take the geometric mean of their connection's five
    real = json.load(open(os.path.join(RES_DIR, "stage18_records.json")))["tests"]
    S = RUN.searches("a0")
    r = PA.item2(real, {t: S[("nominal", t)] for t in IN15.TEST_ORDER}, IN15.TEST_ORDER)
    sc = PB.scales(real, r, IN15.TEST_ORDER)
    g = PB.groups(real, IN15.TEST_ORDER)
    assert abs(sc["ejected_median_J"] - 140284.4) < 0.05, sc["ejected_median_J"]
    assert len(g["g_parallel"]) == 8 and len(g["g_series"]) == 8
    assert all(t[4:6] in ("PT", "PP") for t in g["g_parallel"]) and all(t[4:6] in ("ST", "SP") for t in g["g_series"])
    for name, without in (("g_parallel", ["M50_PT_Exp2", "M50_PT_Exp3", "M50_PP_Exp3"]),
                          ("g_series", ["M50_ST_Exp1", "M50_ST_Exp2", "M50_SP_Exp4"])):
        have = [r["tests"][t]["ratio"] for t in g[name] if r["tests"][t]["ratio"] is not None]
        gm = math.exp(sum(math.log(x) for x in have) / 5.0)
        assert len(have) == 5 and 0.97 < gm < 1.03
        for t in without:
            assert sc["f"][t] == 1.0 and abs(sc["f_connection"][t] - gm) < 1e-14, (t, sc["f_connection"][t], gm)
    assert abs(sc["e"]["M50_ST_Exp3"] - sc["ejected_median_J"] / 51675.63972430825) < 1e-12
    ok("Part B item 5: the scales and groups of the sensitivities by hand")


def _pb_nominal_set():
    """Five tests that one energy fits, with an archive that gives two of them a three-dimensional ratio."""
    PT1, PT2, PT4, ST3 = "M50_PT_Exp1", "M50_PT_Exp2", "M50_PT_Exp4", "M50_ST_Exp3"
    order = [PT1, PT2, PT4, _PB1, ST3]
    recs = {PT1: _pb_rec(_pb_thr(5040.0)), PT2: _pb_rec(_pb_thr(5020.0)),
            PT4: _pb_rec(_pb_thr(4800.0), _pb_need(5000.0, 5100.0)),
            _PB1: _pb_rec(_pb_thr(4960.0), _pb_need(4900.0, 5030.0)),
            ST3: _pb_rec(_pb_thr(4990.0), _pb_need(5010.0, 5090.0))}
    arch = {PT1: _pa_archive(False, d3_thr=1.001 * 5040.0), PT2: _pa_archive(False, E_e=1.0e5 / 1.002),
            PT4: _pa_archive(True), _PB1: _pa_archive(True),
            ST3: _pa_archive(True, d3_thr=0.999 * 4990.0, connection="series")}
    for t in order:
        arch[t]["xs_240"] = None
    for t, e in ((PT4, 5200.0), (ST3, 5300.0)):
        arch[t]["xs_240"] = {"need": {"by_step16s_rule_from_the_archives_runs": {"lo_J": e - 10.0, "hi_J": e + 10.0}}}
    return order, recs, arch


def test_partb_one_draw_with_the_scales_and_groups_of_the_archive_by_hand():
    """One joint draw fitted under every registered sensitivity, the factors of (e) and (f) and the groups of (g)
    taken from the archive's table (the predictions, Part B item 5). Five tests that one energy fits, so every fit
    has no spread and its median is the middle, in the logarithm, of what its statements allow; registered (5010,
    5020]. (e): M50_PT_Exp2's ejected energy is the median's over 1.002, so its bound alone moves, to 5030.04, past
    the end of M50_PP_Exp1's need: (5010, 5030]. (f): M50_PT_Exp1's threshold has the ratio 1.001 and M50_ST_Exp3's 0.999, the others none and so
    1: M50_ST_Exp3's need begins at 5004.99, (5004.99, 5020]. Beside it, the three parallel tests without a ratio
    take their connection's mean, 1.001: M50_PT_Exp4's need begins at 5005 and M50_PT_Exp2's bound rises to 5025.02,
    (5005, 5025.02]. (g): the four parallel tests (5000, 5020] and the one series test (5010, 5090].
    Catches: a factor of one sensitivity used under another's name; the groups left out; the factors of (e) applied
    in (f)."""
    order, recs, arch = _pb_nominal_set()
    ratios = PA.item2(arch, recs, order)
    assert [ratios["tests"][t]["ratio"] for t in order[1:4]] == [None, None, None]
    d = PB.one(recs, order, arch, ratios, i=3)
    mid = lambda a, b: math.sqrt(a * b)
    want = {"a": mid(5010, 5030), "b": mid(5020, 5030), "c": mid(5000, 5020), "d": mid(5010, 5020),
            "e": mid(5010, 5030), "f": mid(0.999 * 5010, 5020), "f_connection": mid(5005, 1.001 * 5020),
            "g_parallel": mid(5000, 5020), "g_series": mid(5010, 5090)}
    assert d["i"] == 3 and abs(d["fit"]["median_J"] - mid(5010, 5020)) < 1e-9 and sorted(d["sens"]) == sorted(want)
    for name, m in want.items():
        assert abs(d["sens"][name]["median_J"] - m) < 1e-9, (name, d["sens"][name]["median_J"], m)
    ok("Part B: one joint draw under the archive's scales and groups, by hand")


def test_partb_nominal_draw_is_one_draw_under_every_item_by_hand():
    """The fit at the nominal draw, the first outcome after the predictions' push (D221 (14)): Part B's items made
    on that one draw, each by the function that makes it over the joint draws, and sensitivity (i). On the five
    tests of the last test, by hand: the median is the middle of (5010, 5020] with no spread; under (a) it moves by
    the root of 5030/5020 less one; the leave-one-out outcomes are the archive's, two that did not propagate and
    three that did; (i) fits the two tests the archive holds a need under 240 s for, 5200 and 5300 J against their
    pulse needs (5000, 5100] and (5010, 5090], whose common part is (5010, 5090]; and the ratios are Part A item 2's.
    Catches: the items made on another draw's records; the move taken against another median; the outcomes not the
    archive's; sensitivity (i) left out."""
    order, recs, arch = _pb_nominal_set()
    out = PB.nominal(arch, recs, order)
    mid = lambda a, b: math.sqrt(a * b)
    M = mid(5010, 5020)
    assert out["draw"]["i"] == "nominal" and abs(out["item1"]["median_J"] - M) < 1e-9 and out["item1"]["sigma"] == 0.0
    assert out["item1"]["draws"] == 1 and out["item1"]["with_an_estimate"] == 1
    assert abs(out["item5"]["a"]["move"] - (math.sqrt(5030.0 / 5020.0) - 1.0)) < 1e-9, out["item5"]["a"]
    assert abs(out["item5"]["f"]["move"] - (math.sqrt(0.999) - 1.0)) < 1e-9, out["item5"]["f"]
    assert abs(out["item5"]["e"]["median_share"] - mid(5010, 5030) / 1.0e5) < 1e-12
    assert out["item3"]["outcomes"] == [False, False, True, True, True] and out["item3"]["draws"] == 1
    assert out["ratios"]["with_a_ratio"] == ["M50_PT_Exp1", "M50_ST_Exp3"]
    assert out["i"]["tests"] == ["M50_PT_Exp4", "M50_ST_Exp3"]
    assert abs(out["i"]["pulse"]["median_J"] - mid(5010, 5090)) < 1e-9 and out["i"]["over_240_s"]["status"] == "fit"
    assert abs(out["i"]["over_240_s"]["mu"] - 0.5 * (math.log(5200.0) + math.log(5300.0))) < 1e-5, out["i"]
    assert abs(out["ejected_median_J"] - 1.0e5) < 1e-9
    ok("Part B: the nominal draw is one draw under every item, by hand")


def test_partb_nominal_file_holds_the_nominal_draw_and_reads_back():
    """The nominal draw's record as a file: `nominal_file` writes what `nominal` gives, with a line saying what it
    is, and the file read back by the standard reader gives the same numbers, the infinite ends of the statements
    included (five made-up tests, written to a scratch folder and never to the results).
    Catches: the file not written; a number changed between the fit and the file; the record of another draw."""
    order, recs, arch = _pb_nominal_set()
    want = PB.nominal(arch, recs, order)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "nominal.json")
        got = PB.nominal_file(path, archive=arch, searches={("nominal", t): recs[t] for t in order}, order=order)
        back = json.load(open(path))
    assert got["nominal"]["item1"]["median_J"] == want["item1"]["median_J"]
    assert back["nominal"]["item1"] == want["item1"] and back["nominal"]["item5"] == want["item5"]
    assert back["nominal"]["draw"]["statements"]["hi"] == want["draw"]["statements"]["hi"]
    assert back["nominal"]["draw"]["statements"]["lo"][0] == 0.0 and back["nominal"]["draw"]["i"] == "nominal"
    assert "nominal draw" in back["what"] and back["tests"] == order
    ok("Part B: the nominal draw's file holds the nominal draw and reads back")


# ------------------------------------------------------------------------------------------------ the merge
def _mg_zip(path, members, links=()):
    """A zip at path holding members ({name: bytes}), the names in `links` marked as symbolic links."""
    import zipfile
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            info = zipfile.ZipInfo(name)
            info.external_attr = ((0o120777 if name in links else 0o100644) << 16)
            z.writestr(info, data)
    return path


_MG_GOOD = {"results/stage18_runs/parta/srch_w1.jsonl": b'{"i": 0}\n',
            "results/stage18_runs/parta/runs_w12.jsonl": b'{"E_run_J": 8000.0}\n{"E_run_J": 9000.0}\n',
            "results/stage18_runs/partd/srch_w3.jsonl": b'{"i": 1}\n',
            "results/stage18_runs/partd/runs_w3.jsonl": b'{"E_run_J": 7000.0}\n',
            "results/stage18_runs/partd/warm_up_w3.json": b'{"worker": 3}',
            "results/stage18_logs/laptop_20261212T140000Z_A_w01.log": b"a log\n",
            "results/stage18_laptop_workers.json": b"{}", "results/stage18_laptop_check.json": b'{"passed": true}',
            "results/stage18_tign.json": b'{"rows": []}'}


def _mg_tree(root):
    out = {}
    for d, _, files in os.walk(root):
        for f in files:
            out[os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/")] = open(os.path.join(d, f), "rb").read()
    return out


def test_merge_brings_the_laptops_files_in_and_compares_each_with_its_source():
    """The laptop's zip is brought in as Stage 17's was (D207 (1)): every name checked, the files extracted into a
    new, empty directory, copied into the repository where none is already there, and each compared afterwards with
    what the zip holds. On a made-up zip of the nine kinds of file the window sends: every file is in the repository
    byte for byte and in the extraction directory, the record names each with its size and SHA-256 and the zip with
    its own, and nothing else is written. Catches: a file left out of the copy, a file copied but not compared, the
    record's hash taken from somewhere other than the bytes."""
    import hashlib
    import stage18_merge as MG
    tmp = tempfile.mkdtemp(prefix="s18merge_")
    z = _mg_zip(os.path.join(tmp, "laptop.zip"), _MG_GOOD)
    repo, into = os.path.join(tmp, "repo"), os.path.join(tmp, "extracted")
    os.makedirs(os.path.join(repo, "results"))
    open(os.path.join(repo, "results", "stage18_design.json"), "w").write("the design\n")
    rec = MG.merge(z, repo, into)
    got = _mg_tree(repo)
    assert {k: v for k, v in got.items() if k != "results/stage18_design.json"} == _MG_GOOD, sorted(got)
    assert got["results/stage18_design.json"] == b"the design\n"
    assert _mg_tree(into) == _MG_GOOD
    assert [f["name"] for f in rec["files"]] == sorted(_MG_GOOD), rec["files"]
    for f in rec["files"]:
        data = _MG_GOOD[f["name"]]
        assert f["bytes"] == len(data) and f["sha256"] == hashlib.sha256(data).hexdigest(), f
    assert rec["zip"]["sha256"] == hashlib.sha256(open(z, "rb").read()).hexdigest()
    assert rec["zip"]["bytes"] == os.path.getsize(z) and rec["zip"]["name"] == "laptop.zip", rec["zip"]
    # a copy that does not read back as the zip's bytes is an error, not a merge
    saved = MG._write
    try:
        MG._write = lambda path, data: saved(path, data[:-1] if path.endswith("stage18_tign.json") and
                                             os.sep + "repo2" + os.sep in path else data)
        try:
            MG.merge(z, os.path.join(tmp, "repo2"), os.path.join(tmp, "extracted2"))
        except RuntimeError as e:
            assert "stage18_tign.json" in str(e), e
        else:
            raise AssertionError("a copy that differs from its source was accepted")
    finally:
        MG._write = saved
    ok("the merge brings the laptop's files in and compares each with its source")


def test_merge_refuses_a_name_that_is_not_one_of_the_laptops_files():
    """Every name in the zip is checked before anything is written: none absolute, none leading out of its
    directory, no link, none twice, and none but the files the window sends (Part A's and Part D's searches and
    runs, Part D's warm-ups, the logs, the lock, the check and the ignition temperatures). One bad name refuses the
    whole zip and leaves the repository and the extraction directory untouched. Catches: a path that climbs out, an
    absolute path, a link, a file of the repository's own (the design, the code, Part A0's records, the predictions)
    replaced or added through the zip, a name checked only after another file was written."""
    import stage18_merge as MG
    bad = ["/etc/passwd", "../outside.jsonl", "results/../../outside.jsonl", "C:/Users/x/results/stage18_tign.json",
           "results\\stage18_runs\\parta\\srch_w1.jsonl", "results/stage18_design.json",
           "results/stage18_runs/a0/srch_w1.jsonl", "src/stage18_fit.py", "predictions_stage18.md",
           "results/stage18_runs/parta/srch_w1.jsonl.exe", "results/stage18_runs/parta/sub/srch_w1.jsonl",
           "results/stage18_runs/partd/", "manuscript/registry.csv", "results/stage18_scorecard.json",
           "results/stage18_runs/parta/thr_w1.jsonl", "results/stage18_logs/notes.txt"]
    for name in bad:
        tmp = tempfile.mkdtemp(prefix="s18merge_")
        z = _mg_zip(os.path.join(tmp, "laptop.zip"), dict(_MG_GOOD, **{name: b"x\n"}))
        repo, into = os.path.join(tmp, "repo"), os.path.join(tmp, "extracted")
        try:
            MG.merge(z, repo, into)
        except ValueError as e:
            assert repr(name) in str(e), (name, e)
        else:
            raise AssertionError("a zip holding %r was merged" % name)
        assert not os.path.exists(repo) and not os.path.exists(into), name
    tmp = tempfile.mkdtemp(prefix="s18merge_")
    link = "results/stage18_laptop_check.json"
    z = _mg_zip(os.path.join(tmp, "laptop.zip"), _MG_GOOD, links=(link,))
    try:
        MG.merge(z, os.path.join(tmp, "repo"), os.path.join(tmp, "extracted"))
    except ValueError as e:
        assert link in str(e) and "link" in str(e), e
    else:
        raise AssertionError("a zip holding a link was merged")
    assert not os.path.exists(os.path.join(tmp, "repo"))
    # the same name twice (a zip may hold it so; the second would replace the first)
    import zipfile
    z = os.path.join(tmp, "twice.zip")
    with zipfile.ZipFile(z, "w") as zf:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            zf.writestr("results/stage18_tign.json", b"one")
            zf.writestr("results/stage18_tign.json", b"two")
    try:
        MG.merge(z, os.path.join(tmp, "repo"), os.path.join(tmp, "extracted"))
    except ValueError as e:
        assert "twice" in str(e), e
    else:
        raise AssertionError("a zip holding a name twice was merged")
    assert MG.problems([]) == ["the zip holds no file"]
    # a zip whose files would unpack to more than the limit is refused before anything is written
    saved = MG.MAX_BYTES
    try:
        MG.MAX_BYTES = sum(len(v) for v in _MG_GOOD.values()) - 1
        z = _mg_zip(os.path.join(tmp, "large.zip"), _MG_GOOD)
        try:
            MG.merge(z, os.path.join(tmp, "repo"), os.path.join(tmp, "extracted"))
        except ValueError as e:
            assert "more than" in str(e), e
        else:
            raise AssertionError("a zip larger than the limit was merged")
        assert not os.path.exists(os.path.join(tmp, "repo"))
    finally:
        MG.MAX_BYTES = saved
    ok("the merge refuses a zip with a name that is not one of the laptop's files")


def test_merge_replaces_nothing_and_extracts_only_into_an_empty_directory():
    """No file of the zip may be in the repository already, and the extraction directory must be new or empty: where
    either fails nothing is written at all. Catches: a record already in the repository replaced by the zip's, the
    files before the one already there copied in before the refusal, an extraction on top of an earlier one."""
    import stage18_merge as MG
    tmp = tempfile.mkdtemp(prefix="s18merge_")
    z = _mg_zip(os.path.join(tmp, "laptop.zip"), _MG_GOOD)
    repo, into = os.path.join(tmp, "repo"), os.path.join(tmp, "extracted")
    there = os.path.join(repo, "results", "stage18_tign.json")
    os.makedirs(os.path.dirname(there))
    open(there, "w").write("already here\n")
    try:
        MG.merge(z, repo, into)
    except FileExistsError as e:
        assert "stage18_tign.json" in str(e), e
    else:
        raise AssertionError("a file already in the repository was replaced")
    assert _mg_tree(repo) == {"results/stage18_tign.json": b"already here\n"} and not os.path.exists(into)
    os.remove(there)
    os.makedirs(into)
    open(os.path.join(into, "left_over.txt"), "w").write("x")
    try:
        MG.merge(z, repo, into)
    except FileExistsError as e:
        assert "empty" in str(e), e
    else:
        raise AssertionError("the zip was extracted into a directory that held a file")
    assert _mg_tree(repo) == {} and _mg_tree(into) == {"left_over.txt": b"x"}
    os.remove(os.path.join(into, "left_over.txt"))
    rec = MG.merge(z, repo, into)                      # an empty directory that exists is taken
    assert len(rec["files"]) == len(_MG_GOOD) and _mg_tree(repo) == _MG_GOOD
    ok("the merge replaces nothing and extracts only into an empty directory")


# ------------------------------------------------------------------------------------------------ the analysis
def _an_design(n, tests):
    """A made-up design of n joint draws: K, R and each test's own contact."""
    return {"draws": [{"i": i, "kin": [3 + i, 40 + i, 400 + i], "k_r": 1.0 + 0.1 * i, "k_z": 25.0 + i,
                       "c_roll": 900.0 + 7.0 * i, "h_c": {t: 700.0 + 50.0 * i + 13.0 * k for k, t in enumerate(tests)}}
                      for i in range(n)]}


def _an_search(design, i, t, rec, hour=1):
    return dict(rec, i=i, test=t, draw=RUN.draw_of(design, i, t), finished_utc="2026-12-13T%02d:00:00Z" % hour)


def _an_run(i, t, hour, host="vm", wall=3600.0):
    return {"label": "partA_%d" % i, "test": t, "machine": {"host": host}, "out": {"wall_s": wall},
            "finished_utc": "2026-12-13T%02d:00:00Z" % hour}


def test_analysis_joint_draws_are_those_the_count_keeps_each_at_the_designs_draw():
    """The joint draws that enter Stage 18's statistics are those the count keeps (`stage18_run.count`: from the
    design's first onward, complete with all their tests no later than the run that took the cost past the limit),
    and each of their records must be at the design's draw, compared by value as Stage 17's were (D207 (2)): the
    same kinetic columns, every other value within a relative 1e-12. Made-up records of three joint draws of two
    tests, one hour a run: under a limit never passed all three are kept; under 3.5 hours two are kept and the two
    searches of the third are counted beside them, not dropped silently; a record whose conductivity differs from
    the design's by one part in 1e9, or whose kinetic column differs, is refused by name; one that differs in the
    last bit is taken. Catches: a joint draw kept past the limit, records read without their draws being compared,
    the draws compared by the hash of their values, a search beyond the kept draws passed over without a count."""
    import stage18_analysis as AN
    tests = [_PB1, _PB2]
    des = _an_design(3, tests)
    S = {(i, t): _an_search(des, i, t, _pb_rec(_pb_thr(5000.0 + i)), hour=1 + 2 * i + k)
         for i in range(3) for k, t in enumerate(tests)}
    runs = [_an_run(i, t, 1 + 2 * i + k) for i in range(3) for k, t in enumerate(tests)]
    J = AN.joint_draws(S, runs, des, 3, tests, limit_h=200.0)
    assert J["kept_n"] == 3 and J["asked_n"] == 3 and J["searches_beyond_the_kept"] == 0, J["count"]
    assert [d[_PB2]["threshold"]["E_J"] for d in J["D"]] == [5000.0, 5001.0, 5002.0]
    assert J["count"]["passed_at"] is None and abs(J["count"]["counted_h"] - 6.0) < 1e-12
    J = AN.joint_draws(S, runs, des, 3, tests, limit_h=3.5)
    assert J["kept_n"] == 2 and len(J["D"]) == 2 and J["searches_beyond_the_kept"] == 2, J["count"]
    assert J["searches_recorded"] == 6
    off = dict(S)
    off[(1, _PB2)] = dict(S[(1, _PB2)], draw=dict(S[(1, _PB2)]["draw"], k_r=1.1 * (1.0 + 1e-9)))
    try:
        AN.joint_draws(off, runs, des, 3, tests, limit_h=200.0)
    except RuntimeError as e:
        assert "joint draw 1" in str(e) and _PB2 in str(e), e
    else:
        raise AssertionError("a record that is not at the design's draw was taken")
    off[(1, _PB2)] = dict(S[(1, _PB2)], draw=dict(S[(1, _PB2)]["draw"], kin=[4, 41, 402]))
    try:
        AN.joint_draws(off, runs, des, 3, tests, limit_h=200.0)
    except RuntimeError as e:
        assert "joint draw 1" in str(e), e
    else:
        raise AssertionError("a record at other kinetics was taken")
    bit = dict(S)
    bit[(1, _PB2)] = dict(S[(1, _PB2)], draw=dict(S[(1, _PB2)]["draw"], k_r=float(np.nextafter(1.1, 2.0))))
    assert AN.joint_draws(bit, runs, des, 3, tests, limit_h=200.0)["kept_n"] == 3
    # a record beyond the kept draws is not compared: it enters nothing
    far = dict(S)
    far[(2, _PB1)] = dict(S[(2, _PB1)], draw=dict(S[(2, _PB1)]["draw"], k_z=99.0))
    assert AN.joint_draws(far, runs, des, 3, tests, limit_h=3.5)["kept_n"] == 2
    ok("the analysis takes the joint draws the count keeps, each at the design's draw")


def test_analysis_counts_of_p10_over_part_as_searches_by_hand():
    """P10's counts over Part A: the searches of the kept joint draws that failed (the threshold's part or the
    need's, a search counted once), those that ended without a threshold's bracket (zero, above or failed) over all
    of them, and, over the propagated tests' searches, those that ended without a need's bracket (not monotone,
    unfinished, zero, above or failed). Four made-up joint draws of three tests, two of which propagated: one
    threshold at zero and one failed among twelve; of the eight searches of the propagated tests one need is not
    monotone, one failed after a bracketed threshold, and one failed with its threshold: three without a need's
    bracket, two failed searches in all. Catches: a failed need not counted as a failed search, a failed search
    counted twice, the needs' fraction taken over all the searches, a threshold at zero counted as bracketed."""
    import stage18_analysis as AN
    order = [_PB1, _PB2, _PB3]
    D = [_pb_three() for _ in range(4)]
    D[0][_PB3] = _pb_rec(_pb_thr(0.0, "zero"))
    D[1][_PB1] = {"propagated": True, "threshold": _pb_thr(0.0, "failed"), "need": {"status": "failed"}}
    D[2][_PB2] = {"propagated": True, "threshold": _pb_thr(4890.0), "need": {"status": "not_monotone"}}
    D[3][_PB2] = {"propagated": True, "threshold": _pb_thr(4890.0), "need": {"status": "failed"}}
    c = AN.p10_part_a(D, order)
    assert c["searches"] == 12 and c["failed"] == 2 and c["without_a_thresholds_bracket"] == 2, c
    assert c["searches_of_propagated_tests"] == 8 and c["without_a_needs_bracket"] == 3, c
    assert abs(c["fraction_without_a_thresholds_bracket"] - 2 / 12) < 1e-15
    assert abs(c["fraction_without_a_needs_bracket"] - 3 / 8) < 1e-15
    assert c["endings"]["threshold"] == {"bracket": 10, "zero": 1, "failed": 1}, c["endings"]
    assert c["endings"]["need"] == {"bracket": 5, "failed": 2, "not_monotone": 1}, c["endings"]
    ok("the analysis counts P10's searches of Part A by hand")


def test_analysis_inputs_of_the_joint_draws_are_the_designs_and_the_laptops_table():
    """What Part B item 4 weighs, over the joint draws that enter and in their order: k_r, k_z and c_roll of the
    design, the ignition temperature of each draw's kinetics from the laptop's table, and each test's own contact in
    the logarithm. The table's rows must be the design's draws, one each in order with the same three kinetic
    indices; a draw whose kinetics have no ignition temperature keeps a gap (None). Without the table the ignition
    temperature is absent and said to be. Catches: the table's rows taken out of order, at other kinetics or under
    another draw's number, the contact not in the logarithm or another test's, more draws taken than entered."""
    import stage18_analysis as AN
    tests = [_PB1, _PB2]
    des = _an_design(4, tests)
    tign = {"rows": [{"i": i, "kin": [3 + i, 40 + i, 400 + i], "T_ign_C": [210.0, None, 221.5, 230.0][i]}
                     for i in range(4)]}
    out = AN.inputs_of(des, 3, tign, tests)
    assert out["inputs"]["k_r"] == [1.0, 1.1, 1.2] and out["inputs"]["k_z"] == [25.0, 26.0, 27.0], out["inputs"]
    assert out["inputs"]["c_roll"] == [900.0, 907.0, 914.0] and out["inputs"]["T_ign_C"] == [210.0, None, 221.5]
    assert out["lnh"][_PB1] == [math.log(700.0), math.log(750.0), math.log(800.0)], out["lnh"]
    assert out["lnh"][_PB2] == [math.log(713.0), math.log(763.0), math.log(813.0)] and list(out["lnh"]) == tests
    assert out["ignition_temperature"] == "the laptop's table" and out["draws"] == 3
    for bad in ([dict(tign["rows"][0], kin=[3, 40, 401])] + tign["rows"][1:],
                [dict(tign["rows"][0], i=1)] + tign["rows"][1:],
                [tign["rows"][1], tign["rows"][0]] + tign["rows"][2:], tign["rows"][:2]):
        try:
            AN.inputs_of(des, 3, {"rows": bad}, tests)
        except RuntimeError as e:
            assert "ignition" in str(e), e
        else:
            raise AssertionError("a table that is not the design's draws was taken")
    none = AN.inputs_of(des, 3, None, tests)
    assert sorted(none["inputs"]) == ["c_roll", "k_r", "k_z"] and "not" in none["ignition_temperature"], none
    ok("the analysis takes item 4's inputs from the design and the laptop's table")


def test_analysis_item4_moves_an_input_with_a_gap_over_the_draws_that_have_it():
    """Part B item 4 as the file holds it: `stage18_partb.item4` on the inputs with a value at every draw, and, for
    an input with a gap, the same function over the draws that have it, the gaps counted. By hand, with the weights
    1, 1, 2 and, contradicted, 0 of the weights' own test: k_r 1, 2, 3, 4 moves by -0.193649 as there; an ignition
    temperature 10, none, 30, 40 has, over its three draws, the unweighted mean 26.667 and standard deviation
    15.275 and the weighted mean (10 + 60)/3 = 23.333: a move of -0.218218; under the raw likelihood's weights 3,
    1, 1, 0 its weighted mean is (30 + 30)/4 = 15: a move of -0.763763; the effective number and the contacts are
    those of all four draws. Catches: a gap entered as zero, the gap's draw dropped from the other inputs too, the
    gaps not counted, the raw weights' move of the input with a gap taken from the registered weights."""
    import stage18_analysis as AN
    D = [_pb_draw("fit", 5000.0, 0.2, lw=0.0, i=0), _pb_draw("fit", 5100.0, 0.2, lw=0.0, i=1),
         _pb_draw("fit", 5200.0, 0.2, lw=math.log(2.0), i=2), _pb_draw("contradicted", i=3, by=["x"])]
    for d, raw in zip(D, (math.log(3.0), 0.0, 0.0, None)):
        d["fit"]["loglik"] = raw
    inp = {"inputs": {"k_r": [1.0, 2.0, 3.0, 4.0], "T_ign_C": [10.0, None, 30.0, 40.0]},
           "lnh": {"M50_PT_Exp1": [0.0, 0.0, 1.0, 5.0], "M50_PT_Exp2": [4.0, 3.0, 2.0, 1.0]}}
    out = AN.item4(D, inp)
    assert abs(out["ess_fraction"] - 2.0 / 3.0) < 1e-12 and out["completed"] == 4, out
    assert abs(out["moves"]["k_r"] + 0.25 / 1.2909944487) < 1e-9, out["moves"]
    sd = float(np.std([10.0, 30.0, 40.0], ddof=1))
    assert abs(out["moves"]["T_ign_C"] - (70.0 / 3.0 - 80.0 / 3.0) / sd) < 1e-12, out["moves"]
    assert abs(out["moves"]["T_ign_C"] + 0.218218) < 5e-7
    assert out["without_a_value"] == {"k_r": 0, "T_ign_C": 1}, out["without_a_value"]
    assert abs(out["raw"]["moves"]["T_ign_C"] - (15.0 - 80.0 / 3.0) / sd) < 1e-9, out["raw"]["moves"]
    assert abs(out["raw"]["moves"]["T_ign_C"] + 0.763763) < 5e-7 and abs(out["raw"]["ess"] - 25.0 / 11.0) < 1e-12
    assert abs(out["raw"]["moves"]["k_r"] + 0.9 / 1.2909944487) < 1e-9, out["raw"]["moves"]
    assert out["largest_contact_move"]["test"] == "M50_PT_Exp1"
    whole = AN.item4(D, {"inputs": {"k_r": [1.0, 2.0, 3.0, 4.0]}, "lnh": inp["lnh"]})
    assert whole["moves"] == {"k_r": out["moves"]["k_r"]} and whole["without_a_value"] == {"k_r": 0}
    ok("the analysis moves an input with a gap over the draws that have it")


def _an_set(n):
    """n made-up joint draws of the nominal set's five tests, the fits differing from draw to draw, with the
    nominal draw's records, the archive and a design."""
    PT1, PT2, PT4, ST3 = "M50_PT_Exp1", "M50_PT_Exp2", "M50_PT_Exp4", "M50_ST_Exp3"
    order, nominal, arch = _pb_nominal_set()
    D = []
    for i in range(n):
        f, g = 1.0 + 0.02 * i, 250.0 * (i % 2)
        D.append({PT1: _pb_rec(_pb_thr(5040.0 * f + 300.0 * (i % 3))), PT2: _pb_rec(_pb_thr(5020.0 * f)),
                  PT4: _pb_rec(_pb_thr(4800.0 * f), _pb_need(5000.0 * f, 5100.0 * f)),
                  _PB1: _pb_rec(_pb_thr(4960.0), _pb_need(4900.0 + g, 5030.0 + g)),
                  ST3: _pb_rec(_pb_thr(4990.0 * f), _pb_need(5010.0 * f, 5090.0 * f))})
    des = _an_design(n, order)
    for i, d in enumerate(des["draws"]):       # each test's contact its own: no column a combination of the others
        d["h_c"] = {t: 400.0 + 137.0 * (((3 + k) * i + 5 * k) % 11) + 29.0 * k for k, t in enumerate(order)}
        d.update(k_r=1.0 + 0.1 * ((3 * i) % 8), k_z=25.0 + ((5 * i + 1) % 8), c_roll=900.0 + 7.0 * ((7 * i + 2) % 8))
    return order, D, nominal, arch, des


def test_analysis_part_b_is_each_items_function_on_the_joint_draws_in_order():
    """Part B's file is put together from the functions that make each item, on the joint draws in the design's
    order: each draw's record by `stage18_partb.one` with the three-dimensional ratios of the nominal draw (Part
    A0's searches, not a joint draw's); item 1 and the combined interval over them; the replicates from the
    registered stream; the curve at item 1's central values; leave-one-out against the archive's outcomes; the
    weights against the design's inputs and contacts, each draw's own; the sensitivities against item 1's median
    and spread, (h) on the contacts with a row a draw and a column a test, and (i) at the nominal draw. Over a
    pool of workers the draws' records are those of one process, in the same order. Eight made-up joint draws of
    five tests. Catches: the ratios taken from a joint draw, the draws out of order or one draw's record under
    another's number, the contacts given to (h) with rows and columns exchanged or to the weights shifted by a
    draw, the sensitivities' moves taken against another median, the outcomes not the archive's, the replicates
    from another stream or another number of them."""
    import stage18_analysis as AN
    order, D, nominal, arch, des = _an_set(8)
    tign = {"rows": [{"i": i, "kin": des["draws"][i]["kin"], "T_ign_C": 200.0 + 3.0 * i * i} for i in range(8)]}
    out = AN.part_b(D, order, arch, nominal, des, tign, n_replicates=12, workers=4)
    ratios = PA.item2(arch, nominal, order)
    assert out["ratios"] == ratios and ratios != PA.item2(arch, D[3], order)
    want = out["draws"]
    assert [d["i"] for d in want] == list(range(8))
    assert want[5] == PB.one(D[5], order, arch, ratios, i=5), "joint draw 5's record is not its own"
    assert AN.per_draw(D[2:3], order, arch, ratios, workers=1) == [dict(want[2], i=0)], "one process, another record"
    assert len({d["fit"]["mu"] for d in want}) > 4, "the made-up draws' fits do not differ"
    i1 = PB.item1(want)
    assert out["item1"] == i1 and out["n"] == 8 and out["tests"] == order and i1["with_an_estimate"] == 8
    assert out["combined"] == PB.combined(want)
    reps = PB.replicates(want, 12)
    assert out["replicates"] == reps and reps["stream"] == [20261212, 2] and reps["n"] == 12
    assert out["item2"] == PB.item2(want, reps, i1["mu_star"], i1["sigma_star"])
    assert out["item2"]["curve"] == PB.curve(math.log(i1["median_J"]), i1["sigma"], PB.ENERGIES_J)
    assert out["item3"] == PB.item3(want, order, [arch[t]["propagated"] for t in order])
    assert out["item3"]["outcomes"] == [False, False, True, True, True]
    inputs = {"T_ign_C": [200.0 + 3.0 * i * i for i in range(8)], "k_r": [1.0 + 0.1 * ((3 * i) % 8) for i in range(8)],
              "k_z": [25.0 + ((5 * i + 1) % 8) for i in range(8)],
              "c_roll": [900.0 + 7.0 * ((7 * i + 2) % 8) for i in range(8)]}
    lnh = {t: [math.log(400.0 + 137.0 * (((3 + k) * i + 5 * k) % 11) + 29.0 * k) for i in range(8)]
           for k, t in enumerate(order)}
    i4 = PB.item4(want, inputs, lnh)
    assert out["item4"]["moves"] == i4["moves"] and out["item4"]["contact_moves"] == i4["contact_moves"]
    assert out["item4"]["ess_fraction"] == i4["ess_fraction"] and out["item4"]["raw"] == i4["raw"]
    assert len({round(v, 9) for v in i4["moves"].values()}) == 4, i4["moves"]
    assert len({round(v, 9) for v in i4["contact_moves"].values()}) == 5, i4["contact_moves"]
    assert out["item4"]["ignition_temperature"] == "the laptop's table"
    assert out["item4"]["without_a_value"] == {"T_ign_C": 0, "k_r": 0, "k_z": 0, "c_roll": 0}
    med = PB.scales(arch, ratios, order)["ejected_median_J"]
    i5 = PB.item5(want, i1["median_J"], i1["sigma"], med)
    for k in i5:
        assert out["item5"][k] == i5[k], k
    L = [[math.log(400.0 + 137.0 * (((3 + k) * i + 5 * k) % 11) + 29.0 * k) for k in range(5)] for i in range(8)]
    h = PB.sensitivity_h(want, L, order)
    assert out["item5"]["h"] == h and h["move"] is not None and h["draws"] == 8, h
    assert out["item5"]["i"] == PB.sensitivity_i(arch, nominal, order)
    assert out["item5"]["i"]["tests"] == ["M50_PT_Exp4", "M50_ST_Exp3"] and out["ejected_median_J"] == med
    ok("the analysis puts Part B together from each item's function on the joint draws in order")


def test_analysis_part_a_file_is_the_kept_draws_two_items_and_the_counts():
    """Part A's file from the laptop's lines: the searches keyed by joint draw and test, a line that repeats an
    earlier one's ends counted and one that says otherwise refused; the joint draws the count keeps; item 1 over
    them by `stage18_parta.item1`, item 2 from the nominal draw's searches (Part A0's, not a joint draw's) by
    `stage18_parta.item2`, and P10's counts. Three made-up joint draws of two tests with one line twice. Catches:
    a repeated line counted as another search, a line that contradicts an earlier one taken silently, item 2 taken
    from a joint draw, item 1 over the draws asked for in place of those kept."""
    import stage18_analysis as AN
    tests = [_PB1, _PB2]
    des = _an_design(3, tests)
    recs = {(i, t): _pb_rec(_pb_thr(5000.0 + 40.0 * i + 7.0 * k), _pb_need(5100.0 + 50.0 * i, 5200.0 + 50.0 * i))
            if t == _PB1 else _pb_rec(_pb_thr(5000.0 + 40.0 * i + 7.0 * k))
            for i in range(3) for k, t in enumerate(tests)}
    lines = [_an_search(des, i, t, recs[(i, t)], hour=1 + 2 * i + k) for i in range(3) for k, t in enumerate(tests)]
    runs = [_an_run(i, t, 1 + 2 * i + k) for i in range(3) for k, t in enumerate(tests)]
    arch = {_PB1: _pa_archive(True, d3_need=1.02 * 5150.0), _PB2: _pa_archive(False)}
    nominal = {_PB1: _pb_rec(_pb_thr(4800.0), _pb_need(5100.0, 5200.0)), _PB2: _pb_rec(_pb_thr(5020.0))}
    out, D = AN.part_a(lines + [dict(lines[2])], runs, des, 3, arch, nominal, tests, limit_h=3.5)
    assert out["asked_n"] == 3 and out["kept_n"] == 2 and len(D) == 2, out["count"]
    assert out["searches_recorded"] == 6 and out["repeated_lines"] == 1 and out["searches_beyond_the_kept"] == 2
    assert out["item1"] == PA.item1(D, tests) and out["item1"]["tests"][_PB1]["need"]["n"] == 2, out["item1"]
    assert out["item2"] == PA.item2(arch, nominal, tests) != PA.item2(arch, D[1], tests)
    assert abs(out["item2"]["tests"][_PB1]["ratio"] - 1.02) < 1e-12, out["item2"]
    assert out["p10"] == AN.p10_part_a(D, tests) and out["p10"]["searches"] == 4 and out["tests"] == tests
    other = dict(lines[2], threshold=_pb_thr(5999.0))
    try:
        AN.part_a(lines + [other], runs, des, 3, arch, nominal, tests, limit_h=3.5)
    except RuntimeError as e:
        assert "two lines" in str(e) and _PB1 in str(e), e
    else:
        raise AssertionError("a line that contradicts an earlier one was taken")
    ok("the analysis makes Part A's file from the kept draws, the two items and the counts")


def _an_samples(seed, n=40):
    """Made-up thresholds of one test at Stage 17's five samples, n rows, about 7 kJ."""
    rng = np.random.default_rng(seed)
    k, r, c = (rng.normal(0.0, 0.08, 2 * n).reshape(2, n) for _ in range(3))
    f = lambda a, b, d: 7000.0 * np.exp(a + 1.4 * b + 0.6 * d + 0.5 * a * b)
    return {"A": f(k[0], r[0], c[0]), "B": f(k[1], r[1], c[1]), "AK": f(k[1], r[0], c[0]),
            "AR": f(k[0], r[1], c[0]), "AC": f(k[0], r[0], c[1])}


def test_analysis_part_c_intervals_are_the_replicates_with_one_bootstrap_of_the_rows_each():
    """Part C: each pair's items at the central values by `stage18_partc.pair`, and each statistic's interval the
    2.5 and 97.5 percentiles over Part B's replicates, each replicate with its own (mu_b, sigma_b) and one
    bootstrap of the rows from the stream [20261212, 3]: the same rows in all five samples and in both pairs, the
    replicates in order. Two made-up pairs of 40 rows and five replicates, the recipe followed by hand. A sixth
    replicate whose delivered heat lies above every threshold, so that the outcome has no variance to share, is
    left out of those statistics' percentiles and counted, and enters the others'. Catches: the rows drawn apart
    for each sample or each pair, another stream, the rows not resampled, the replicates' values not used, other
    percentiles, the central values taken from a replicate, a replicate at which a statistic is not a number
    entered in its percentiles or not counted."""
    import stage18_analysis as AN
    S = {"M50_PT_Exp4": _an_samples(1), "M50_ST_Exp3": _an_samples(2)}
    S["M50_ST_Exp3"] = {k: 1.4 * v for k, v in S["M50_ST_Exp3"].items()}
    reps = {"mu": [8.60, 8.66, 8.70, 8.55, 8.63], "sigma": [0.22, 0.30, 0.26, 0.35, 0.18]}
    out = AN.part_c(S, 8.64, 0.26, reps)
    rng = np.random.default_rng([20261212, 3])
    rows = [rng.integers(0, 40, size=40) for _ in range(5)]
    for t in S:
        c = PC.pair(S[t], 8.64, 0.26)
        assert out[t]["central"] == c and out[t]["replicates"] == 5 and out[t]["rows"] == 40
        st = out[t]["statistics"]
        assert st["P"]["value"] == c["P"] and st["margin.D"]["value"] == c["margin"]["D"]
        assert st["margin.first_order.R"]["value"] == c["margin"]["first_order"][1]
        assert st["margin.total.C"]["value"] == c["margin"]["total"][2]
        assert st["outcome.first_order.K"]["value"] == c["outcome"]["first_order"][0]
        assert st["outcome.total.R"]["value"] == c["outcome"]["total"][1]
        assert st["outcome.D_first_order"]["value"] == c["outcome"]["D_first_order"]
        assert st["outcome.D_total"]["value"] == c["outcome"]["D_total"]
        assert st["left.within_1_kJ"]["value"] == c["left"]["within_1_kJ"]
        assert len(st) == 1 + 1 + 6 + 2 + 6 + 3, sorted(st)
        b = [PC.pair({k: np.asarray(v)[rows[j]] for k, v in S[t].items()}, reps["mu"][j], reps["sigma"][j])
             for j in range(5)]
        for name, get in (("P", lambda x: x["P"]), ("margin.D", lambda x: x["margin"]["D"]),
                          ("margin.total.K", lambda x: x["margin"]["total"][0]),
                          ("outcome.first_order.C", lambda x: x["outcome"]["first_order"][2]),
                          ("left.within_a_factor_of_1.5", lambda x: x["left"]["within_a_factor_of_1.5"])):
            lo, hi = np.percentile([get(x) for x in b], [2.5, 97.5])
            assert st[name]["interval"] == [float(lo), float(hi)], (t, name, st[name], lo, hi)
            assert st[name]["not_a_number"] == 0 and lo < hi
    assert out["M50_PT_Exp4"]["statistics"]["P"]["interval"] != out["M50_ST_Exp3"]["statistics"]["P"]["interval"]
    six = AN.part_c(S, 8.64, 0.26, {"mu": reps["mu"] + [14.0], "sigma": reps["sigma"] + [0.2]})
    for t in S:
        st, st6 = out[t]["statistics"], six[t]["statistics"]
        assert six[t]["replicates"] == 6 and six[t]["central"] == out[t]["central"]
        for name in ("P", "margin.D", "margin.total.K"):
            assert st6[name]["not_a_number"] == 0 and st6[name]["interval"] != st[name]["interval"], (t, name)
        assert st6["P"]["interval"][1] > st["P"]["interval"][1], (t, st6["P"], st["P"])
        for name in ("outcome.first_order.C", "outcome.D_total", "left.within_a_factor_of_1.5"):
            assert st6[name]["not_a_number"] == 1 and st6[name]["interval"] == st[name]["interval"], (t, name, st6[name])
    ok("the analysis takes Part C's intervals over the replicates, one bootstrap of the rows each")


def test_analysis_dependence_of_the_fitted_median_on_the_threshold_by_hand():
    """Beside Part C's independence: over the joint draws with an estimate, Spearman's rank correlation of mu_j
    with ln EX of a test at the same draw, and the standard deviation of mu_j - ln EX beside that of ln EX. Five
    made-up draws with an estimate, mu 8.0, 8.2, 8.1, 8.4, 8.3 against thresholds exp(9.0), exp(9.3), exp(9.1),
    exp(9.2), exp(9.4): ranks 1 3 2 5 4 against 1 4 2 3 5, sum of squared differences 6, rho = 1 - 36/120 = 0.7;
    a sixth draw, contradicted, enters nothing. A threshold above every energy is ranked highest and one of zero
    lowest, and both are left out of the standard deviations and counted; a failed one is left out of both, each
    test's own and no other's. Over fewer than three draws, or where one side does not vary, no rank correlation is
    given. Catches: a draw without an estimate entered, Pearson's correlation in place of the ranks, the standard
    deviation of ln EX with the divisor n, a threshold above entered as a number, one test's failed searches left
    out of another's, a rank correlation given over two draws or where a side is constant."""
    import stage18_analysis as AN
    mu = [8.0, 8.2, 8.1, 8.4, 8.3]
    ex = [math.exp(x) for x in (9.0, 9.3, 9.1, 9.2, 9.4)]
    D = [dict(_pb_draw("fit", math.exp(m), 0.2, i=i), EX_J={"T": e, "U": 2.0 * e}) for i, (m, e) in enumerate(zip(mu, ex))]
    D.append(dict(_pb_draw("contradicted", i=5, by=["x"]), EX_J={"T": math.exp(12.0), "U": 1.0}))
    out = AN.dependence(D, ["T"])
    assert list(out) == ["T"] and out["T"]["draws"] == 5 and abs(out["T"]["rank_correlation"] - 0.7) < 1e-12, out
    d = [m - math.log(e) for m, e in zip(mu, ex)]
    assert abs(out["T"]["sd_of_mu_less_ln_EX"] - float(np.std(d, ddof=1))) < 1e-12
    assert abs(out["T"]["sd_of_ln_EX"] - float(np.std([9.0, 9.3, 9.1, 9.2, 9.4], ddof=1))) < 1e-12
    assert abs(out["T"]["sd_of_ln_EX"] - 0.158113883) < 1e-8 and out["T"]["without_a_bracket"] == 0
    D[1]["EX_J"]["T"] = math.inf
    D[4]["EX_J"]["T"] = None
    D.append(dict(_pb_draw("fit", math.exp(7.9), 0.2, i=6), EX_J={"T": 0.0}))
    out = AN.dependence(D, ["T"])["T"]         # five ranked: mu 8.0 8.2 8.1 8.4 7.9 against 9.0 inf 9.1 9.2 zero
    # ranks of mu: 2 4 3 5 1; of EX: 2 5 3 4 1; d^2 = 0 1 0 1 0; rho = 1 - 12/120 = 0.9
    assert out["draws"] == 5 and abs(out["rank_correlation"] - 0.9) < 1e-12, out
    assert out["without_a_bracket"] == 2 and out["failed"] == 1 and out["draws_in_the_standard_deviations"] == 3
    assert abs(out["sd_of_ln_EX"] - float(np.std([9.0, 9.1, 9.2], ddof=1))) < 1e-12
    both = AN.dependence(D, ["T", "U"])        # U's threshold is twice T's first five; the last draw has none of U
    assert both["T"] == out and both["U"]["draws"] == 5 and both["U"]["failed"] == 1, both["U"]
    assert abs(both["U"]["rank_correlation"] - 0.7) < 1e-12 and both["U"]["without_a_bracket"] == 0, both["U"]
    two = AN.dependence(D[:2], ["T", "U"])
    assert two["T"]["draws"] == 2 and two["T"]["rank_correlation"] is None, two["T"]
    assert two["U"]["draws"] == 2 and two["U"]["rank_correlation"] is None and two["U"]["sd_of_ln_EX"] is not None
    flat = [dict(d, EX_J={"T": 8000.0}) for d in D[:4]]
    flat = AN.dependence(flat, ["T"])["T"]
    assert flat["draws"] == 4 and flat["rank_correlation"] is None and flat["sd_of_ln_EX"] == 0.0, flat
    ok("the analysis reads how the fitted median goes with the threshold at the same draw, by hand")


# ------------------------------------------------------------------------------------------------ the analysis of Part D
import stage17_analysis as SA17            # noqa: E402
import stage17_parta as PA17               # noqa: E402
import stage17_partb as PB17               # noqa: E402
import stage17_shares as SH17              # noqa: E402

_AD_TESTS = ("M50_PT_Exp4", "M50_ST_Exp3")
_AD_SAMPLES = ("A", "B", "AK", "AR", "AC")
_AD_HOSTS = {"vm": 1.0, "LAPTOP-L491N5O5": 1.40}


def _ad_part17(n=3):
    """A made-up Part A of Stage 17, n rows a sample in its two tests: each unit's draw, its EX and its E2."""
    out = {}
    for a, t in enumerate(_AD_TESTS):
        S = {}
        for b, s in enumerate(_AD_SAMPLES):
            S[s] = {"draws": [{"kin": [a, b, i], "k_r": 1.0 + 0.1 * i + 0.01 * b, "h_c": 500.0 + 10.0 * i + b + 100.0 * a}
                              for i in range(n)],
                    "EX": np.array([6000.0 + 1000.0 * a + 100.0 * b + 10.0 * i for i in range(n)]),
                    "EX_status": ["bracket"] * n,
                    "E2": np.array([4000.0 + 10.0 * i for i in range(n)]), "E2_status": ["bracket"] * n,
                    "complete": True}
        out[t] = {"test": t, "n": n, "samples": S}
    return out


def _ad_line(P, model, t, s, i, status="bracket", E=5000.0):
    e = E if status == "bracket" else (0.0 if status == "zero" else None)
    return {"model": model, "test": t, "sample": s, "i": i, "draw": dict(P[t]["samples"][s]["draws"][i]),
            "draw_key": "%s-%s-%d" % (t, s, i), "status": status, "E_J": e,
            "lo_J": None if e is None else e - 10.0, "hi_J": None if e is None else e + 10.0, "n_runs": 2}


def _ad_all(P, endings=None):
    """Every unit's line of both models, each ending a bracket but those named in endings {(model, test, sample, row):
    status}."""
    endings = endings or {}
    return [_ad_line(P, m, t, s, i, endings.get((m, t, s, i), "bracket"), 5000.0 + 7.0 * i)
            for m in ("E1", "E1c") for t in _AD_TESTS for s in _AD_SAMPLES for i in range(P[t]["n"])]


def test_analysis_cheap_thresholds_are_part_ds_records_each_at_stage_17s_draw():
    """Part D's thresholds as arrays by model, test and sample in Stage 17's order: each record at its own row, a
    unit not yet searched not a number with no status, an ending without a value not a number; each record's draw
    must be the draw of Stage 17's unit, compared by value. A line that repeats an earlier one is counted; one that
    says otherwise, a record at another draw and a record of what is not one of Part D's units are errors.
    Catches: a record put at another row, a record whose draw is not Stage 17's taken, an ending without a value
    entered as a number, a second line that says otherwise passed over, a model that is not one of the two taken,
    the searches expected counted for one model."""
    import stage18_analysis as AN
    P = _ad_part17(3)
    T, U = _AD_TESTS
    L = [_ad_line(P, "E1", T, "A", 0, E=5100.0), _ad_line(P, "E1", T, "A", 2, E=5300.0),
         _ad_line(P, "E1c", U, "AR", 1, "above"), _ad_line(P, "E1c", U, "AK", 0, "zero"),
         _ad_line(P, "E1", U, "B", 1, "failed")]
    L.append(dict(L[0]))                                  # the same line twice
    C = AN.cheap_thresholds(L, P)
    V = C["values"]
    assert sorted(V) == ["E1", "E1c"] and sorted(V["E1"]) == sorted(_AD_TESTS) and list(V["E1"][T]) == list(_AD_SAMPLES)
    a = V["E1"][T]["A"]
    assert a["status"] == ["bracket", None, "bracket"] and a["E"][0] == 5100.0 and math.isnan(a["E"][1]), a
    assert a["E"][2] == 5300.0 and V["E1c"][T]["A"]["status"] == [None] * 3
    r = V["E1c"][U]["AR"]
    assert r["status"] == [None, "above", None] and math.isnan(r["E"][1])
    assert V["E1c"][U]["AK"]["status"][0] == "zero" and V["E1"][U]["B"]["status"][1] == "failed"
    assert math.isnan(V["E1"][U]["B"]["E"][1])
    assert C["recorded"] == 5 and C["repeated_lines"] == 1 and C["expected"] == 60 and C["complete"] is False, C
    full = AN.cheap_thresholds(_ad_all(P), P)
    assert full["recorded"] == 60 and full["complete"] is True and full["values"]["E1c"][U]["AC"]["E"][2] == 5014.0
    bad = _ad_line(P, "E1", T, "B", 1)
    bad["draw"]["k_r"] *= 1.001
    for lines, word in (([bad], "draw"), ([L[0], dict(L[0], E_J=5200.0)], "different"),
                        ([dict(L[0], model="E2")], "unit"), ([dict(L[0], test="M50_PP_Exp1")], "unit"),
                        ([dict(L[0], sample="AB")], "unit"), ([dict(L[0], i=3)], "unit")):
        try:
            AN.cheap_thresholds(lines, P)
        except RuntimeError as e:
            assert word in str(e), e
        else:
            raise AssertionError("taken: %s" % word)
    ok("the analysis reads Part D's thresholds at Stage 17's draws and refuses a record that is not one of them")


def test_analysis_counts_of_p10_over_part_ds_searches_by_hand():
    """P10's count over Part D: the searches that failed, and those that ended without a bracket (a zero, an above
    and a failed one alike) as a fraction of the searches expected, which is given only where every one is
    recorded. Forty made-up searches with one failed, two at zero and one above: 1 failed, 4 without a bracket,
    0.1; with one bracket's line missing the fraction over the expected is not given, and 4/39 of the recorded is.
    Catches: a failed search not counted among those without a bracket, the fraction given of an incomplete
    part, a zero counted as a bracket."""
    import stage18_analysis as AN
    P = _ad_part17(2)
    T, U = _AD_TESTS
    E = {("E1", T, "A", 0): "failed", ("E1", U, "AK", 1): "zero", ("E1c", T, "B", 0): "zero", ("E1c", U, "AC", 1): "above"}
    L = _ad_all(P, E)
    out = AN.p10_part_d(AN.cheap_thresholds(L, P))
    assert out["searches_expected"] == 40 and out["searches"] == 40 and out["complete"] is True, out
    assert out["failed"] == 1 and out["without_a_bracket"] == 4 and abs(out["fraction_without_a_bracket"] - 0.1) < 1e-15
    assert out["endings"]["E1"][T] == {"failed": 1, "bracket": 9} and out["endings"]["E1c"][U] == {"bracket": 9, "above": 1}
    assert out["endings"]["E1"][U] == {"bracket": 9, "zero": 1}
    less = [r for r in L if not (r["model"] == "E1" and r["test"] == T and r["sample"] == "B" and r["i"] == 1)]
    out = AN.p10_part_d(AN.cheap_thresholds(less, P))
    assert out["searches"] == 39 and out["complete"] is False and out["fraction_without_a_bracket"] is None
    assert out["without_a_bracket"] == 4 and abs(out["fraction_of_the_recorded_without_a_bracket"] - 4 / 39) < 1e-15
    ok("the analysis counts Part D's failed searches and those without a bracket, by hand")


def _ad_run(model, t, key, wall, host="LAPTOP-L491N5O5"):
    return {"model": model, "test": t, "draw_key": key, "out": {"wall_s": wall}, "machine": {"host": host}}


def test_analysis_cost_of_one_threshold_is_its_runs_seconds_over_the_pool_on_the_vms_count():
    """Part D item 1: a search's time is the sum of its runs' wall times in the run logs, each divided by its
    machine's ratio (the laptop's 1.40, D203 (5)); the cost of one threshold is the mean over the pool's searches,
    A's and B's, whatever their ending, and EX's is the same mean from Stage 17's logs. By hand: a cheap model's
    two pool searches of 7 + 14 and 2.8 laptop seconds are 15 and 2 s, mean 8.5 s; EX's two of 280 laptop seconds
    with 100 on this machine, and of 140 laptop seconds, are 300 and 100 s, mean 200 s; the share is 0.0425.
    Catches: the laptop's seconds counted whole, a search outside the pool entered, a run of another model or test
    summed in, a search without a run in the logs passed over, a machine without a ratio counted as this one."""
    import stage18_analysis as AN
    T, U = _AD_TESTS
    runs18 = [_ad_run("E1", T, "k0", 7.0), _ad_run("E1", T, "k0", 14.0), _ad_run("E1", T, "k1", 2.8),
              _ad_run("E1", T, "k9", 140.0), _ad_run("E1c", T, "k0", 70.0), _ad_run("E1", U, "k0", 700.0)]
    sec = AN.search_seconds(runs18, _AD_HOSTS)
    assert abs(sec[("E1", T, "k0")]["s"] - 15.0) < 1e-12 and sec[("E1", T, "k0")]["runs"] == 2, sec
    assert abs(sec[("E1", T, "k1")]["s"] - 2.0) < 1e-12 and abs(sec[("E1c", T, "k0")]["s"] - 50.0) < 1e-12
    S = {("E1", T, "A", 0): {"draw_key": "k0", "n_runs": 2}, ("E1", T, "B", 0): {"draw_key": "k1", "n_runs": 1},
         ("E1", T, "AK", 0): {"draw_key": "k9", "n_runs": 1}, ("E1c", T, "A", 0): {"draw_key": "k0", "n_runs": 3},
         ("E1", U, "A", 0): {"draw_key": "k0", "n_runs": 1}}
    c = AN.pool_cost(S, sec, "E1", T)
    assert c["searches"] == 2 and abs(c["mean_s"] - 8.5) < 1e-12, c
    assert c["searches_whose_runs_are_not_as_many_as_recorded"] == 0 and len(c) == 3
    c = AN.pool_cost(S, sec, "E1c", T)
    assert c["searches"] == 1 and abs(c["mean_s"] - 50.0) < 1e-12 and c["searches_whose_runs_are_not_as_many_as_recorded"] == 1
    runs17 = [_ad_run("section", T, "x0", 280.0), _ad_run("section", T, "x0", 100.0, "vm"),
              _ad_run("section", T, "x1", 140.0), _ad_run("lumped", T, "x1", 1400.0)]
    thr17 = {("section", T, "A", 0): {"draw_key": "x0", "n_runs": 2}, ("section", T, "B", 0): {"draw_key": "x1", "n_runs": 1},
             ("section", T, "AC", 0): {"draw_key": "x7", "n_runs": 1}, ("lumped", T, "A", 0): {"draw_key": "x1", "n_runs": 1}}
    sec17 = AN.search_seconds(runs17, _AD_HOSTS)
    out = AN.item1_d(S, sec, thr17, sec17, ["E1"], [T], {"E1": {T: 9.67}, "EX": {T: 327.97}})
    row = out["E1"][T]
    assert abs(row["cheap"]["mean_s"] - 8.5) < 1e-12 and abs(row["EX"]["mean_s"] - 200.0) < 1e-12, row
    assert row["EX"]["searches"] == 2 and abs(row["share_of_EX"] - 0.0425) < 1e-15
    assert row["nominal"] == {"cheap_s": 9.67, "EX_s": 327.97, "share_of_EX": 9.67 / 327.97}
    try:
        AN.search_seconds([_ad_run("E1", T, "k0", 7.0, "another")], _AD_HOSTS)
    except RuntimeError as e:
        assert "another" in str(e)
    else:
        raise AssertionError("a machine without a ratio was counted")
    try:
        AN.pool_cost({("E1", T, "A", 0): {"draw_key": "k5", "n_runs": 1}}, sec, "E1", T)
    except RuntimeError as e:
        assert "no run" in str(e)
    else:
        raise AssertionError("a search without a run in the logs was passed over")
    ok("the analysis costs one threshold as its runs' seconds on this machine's count, over the pool, by hand")


def test_analysis_item2_of_part_d_is_stage_17s_ranks_and_shares_on_the_cheap_threshold():
    """Part D item 2 for one model in one test: Spearman's rank correlation of the cheap threshold with EX over the
    pool (A's rows then B's) and with E3 over the random draws that have one, an above ranked highest and a failed
    search left out; and the shares of K, R and C by Stage 17's estimator on the samples A, B, AK, AR, AC, with
    intervals from the stream [20261212, 4]. By hand: cheap 1 3 2 | 5 4 above against EX 10 30 20 | 40 50 60 has
    ranks differing by one in two places, rho = 1 - 12/210; against E3 70, 100, 50 at the random pool positions 0,
    2 and 5 (position 3's E3 failed, and the value recorded there is not ranked; position 1's E3 was searched
    outside the random set and is not ranked either) rho = 1 - 36/24 = -0.5 over three draws, where B's rows before
    A's would give 1. A threshold that only R moves gives K and C no share at all. Catches: B's rows before A's, a
    failed E3 ranked, an E3 searched outside the random set ranked, the samples of K and R exchanged, another
    stream for the intervals, a zero left out of the shares unsaid."""
    import stage18_analysis as AN
    st = lambda *a: list(a)
    cheap = {"A": {"E": np.array([1.0, 3.0, 2.0]), "status": st("bracket", "bracket", "bracket")},
             "B": {"E": np.array([5.0, 4.0, np.nan]), "status": st("bracket", "bracket", "above")}}
    ex = {"A": {"EX": np.array([10.0, 30.0, 20.0]), "EX_status": ["bracket"] * 3},
          "B": {"EX": np.array([40.0, 50.0, 60.0]), "EX_status": ["bracket"] * 3}}
    E3 = np.array([70.0, 1.0, 100.0, 60.0, 2.0, 50.0])
    s3 = ["bracket", "bracket", "bracket", "failed", None, "bracket"]
    r = AN.ranks_d(cheap, ex, E3, s3, [0, 2, 3, 5])
    assert abs(r["with_EX"]["rho"] - (1.0 - 12.0 / 210.0)) < 1e-12 and r["with_EX"]["draws"] == 6, r
    assert abs(r["with_E3"]["rho"] + 0.5) < 1e-12 and r["with_E3"]["draws"] == 3, r
    assert AN.ranks_d(cheap, ex, None, None, None)["with_E3"] is None
    rng = np.random.default_rng(11)
    n = 40
    yA, yB = rng.normal(5000.0, 400.0, n), rng.normal(5000.0, 400.0, n)
    S = {"A": yA, "B": yB, "AK": yA + rng.normal(0.0, 30.0, n), "AR": 0.8 * yB + 0.2 * yA, "AC": yA + rng.normal(0.0, 60.0, n)}
    cheap = {s: {"E": v.copy(), "status": ["bracket"] * n} for s, v in S.items()}
    cheap["AK"]["status"][3] = "above"
    cheap["AK"]["E"][3] = np.nan
    cheap["B"]["status"][7] = "failed"
    cheap["B"]["E"][7] = np.nan
    out = AN.shares_d(cheap, n_boot=40)
    keep = np.ones(n, dtype=bool)
    keep[[3, 7]] = False
    ref = SH17.shares_from_outputs(yA[keep], yB[keep], [S["AK"][keep], S["AR"][keep], S["AC"][keep]], n_boot=40,
                                   seed=[20261212, 4])
    for k in ("first_order", "total", "first_order_interval", "total_interval", "variance"):
        assert np.allclose(out["shares"][k], ref[k], rtol=0, atol=1e-12), k
    assert out["shares"]["draws_used"] == n - 2 and out["shares"]["draws_left_out"] == 2
    assert out["endings"] == {"bracket": 5 * n - 2, "above": 1, "failed": 1} and out["zeros"] == 0
    assert out["shares_without_the_zeros"] is None
    assert int(np.argmax(out["shares"]["first_order"])) == 1 and out["largest_first_order"] == "R"
    only_r = {"A": yA, "B": yB, "AK": yA, "AR": yB, "AC": yA}
    o = AN.shares_d({s: {"E": v.copy(), "status": ["bracket"] * n} for s, v in only_r.items()}, n_boot=0)
    assert o["shares"]["first_order"][0] == 0.0 and o["shares"]["first_order"][2] == 0.0
    assert o["shares"]["first_order"][1] > 0.5 and o["largest_first_order"] == "R"
    cheap["A"]["status"][5] = "zero"                      # a zero enters as 0 J in Stage 17's code
    cheap["A"]["E"][5] = np.nan
    out = AN.shares_d(cheap, n_boot=0)
    a0 = yA.copy()
    a0[5] = 0.0
    ref0 = SH17.shares_from_outputs(a0[keep], yB[keep], [S["AK"][keep], S["AR"][keep], S["AC"][keep]])
    keep[5] = False
    ref1 = SH17.shares_from_outputs(yA[keep], yB[keep], [S["AK"][keep], S["AR"][keep], S["AC"][keep]])
    assert out["zeros"] == 1 and np.allclose(out["shares"]["first_order"], ref0["first_order"], rtol=0, atol=1e-12)
    assert np.allclose(out["shares_without_the_zeros"]["first_order"], ref1["first_order"], rtol=0, atol=1e-12)
    assert out["shares_without_the_zeros"]["draws_used"] == n - 3 and out["shares"]["draws_used"] == n - 2
    ok("the analysis ranks a cheap threshold with EX and E3 and shares its variance by Stage 17's estimator")


def test_analysis_item3_of_part_d_is_stage_17s_item_1_with_the_cheap_threshold_low_and_ex_high():
    """Part D item 3: Stage 17's Part B item 1 with the cheap threshold as the low-fidelity value and EX as the high
    one, over the pool's draws at which both ended in a value (a zero as 0 J), the others counted; the gain is the
    random way's root mean square error of the 5 % quantile over the optimal way's at N = 150. Catches: EX given
    as the low-fidelity value, a draw whose cheap search ended above entered, a zero left out, the gain of another
    quantile or way reported."""
    import stage18_analysis as AN
    rng = np.random.default_rng(3)
    M = 400
    EX = rng.lognormal(math.log(7000.0), 0.25, M)
    cheap = 0.8 * EX + rng.normal(0.0, 150.0, M)
    sc, sx = ["bracket"] * M, ["bracket"] * M
    sc[4], sc[9], sx[11] = "above", "zero", "failed"
    c2, e2 = cheap.copy(), EX.copy()
    c2[4], c2[9], e2[11] = np.nan, np.nan, np.nan
    out = AN.item3_d(c2, sc, e2, sx, n_reps=3, sizes=(150,))
    keep = [j for j in range(M) if j not in (4, 11)]
    X = cheap.copy()
    X[9] = 0.0
    ref = PB17.item1(X[keep], EX[keep], n_reps=3, sizes=(150,))
    assert out["M"] == M - 2 and out["left_out"] == 2 and out["n_reps"] == 3 and out["sizes"] == [150], out["M"]
    assert out["gain_q_optimal_150_0.05"] == ref["rows"][("optimal", 150, 0.05)]["gain_q"]
    assert out["rows"]["optimal|150|0.05"] == ref["rows"][("optimal", 150, 0.05)]
    assert out["rows"]["random|150|0.05"]["rmse_q"] == ref["rows"][("random", 150, 0.05)]["rmse_q"]
    swapped = PB17.item1(EX[keep], X[keep], n_reps=3, sizes=(150,))
    assert swapped["rows"][("optimal", 150, 0.05)]["gain_q"] != out["gain_q_optimal_150_0.05"]
    assert out["gain_q_optimal_150_0.05"] != ref["rows"][("optimal", 150, 0.5)]["gain_q"]
    assert out["gain_q_optimal_150_0.05"] != ref["rows"][("tail", 150, 0.05)]["gain_q"]
    ok("the analysis repeats Stage 17's item 1 with a cheap threshold as the low-fidelity value")


def test_analysis_fits_of_part_d_are_stage_17s_with_the_cheap_threshold_in_place_of_ex():
    """Part D item 4's fits: the rank correlation of the cheap threshold with E3 and the spread of E3 left about
    the paper's piecewise linear fit on the cheap threshold, over the random draws whose three searches ended in a
    value, by Stage 17's own function with the cheap threshold where EX stood. Where E3 is twice the cheap
    threshold exactly the correlation is 1 and nothing is left. Catches: EX left in its place, the draws outside
    the random set entered, the count of the draws left out lost."""
    import stage18_analysis as AN
    rng = np.random.default_rng(8)
    M = 80
    cheap = rng.normal(5500.0, 500.0, M)
    EXv = cheap * 1.2 + rng.normal(0.0, 200.0, M)
    E2 = rng.normal(4000.0, 300.0, M)
    E3 = np.full(M, np.nan)
    s3 = [None] * M
    pos = list(range(0, M, 2))
    for j in pos:
        E3[j], s3[j] = 1.1 * cheap[j] + rng.normal(0.0, 80.0), "bracket"
    s3[6], E3[6] = "failed", np.nan
    E3[1], s3[1] = 3.0 * cheap[1], "bracket"              # searched, but not among the random draws
    sc, s2 = ["bracket"] * M, ["bracket"] * M
    sc[10], cheap[10] = "above", np.nan
    out = AN.fits_d(E3, s3, cheap, sc, E2, s2, pos)
    ref = SA17.part_c_statistics(E3, s3, cheap, sc, E2, s2, pos, [])["random"]
    assert out["rank_correlation_with_E3"] == ref["spearman_E3_EX"] and out["residual_sd_J"] == ref["residual_sd_on_EX"]
    assert out["fit_draws"] == len(pos) - 2 and out["fit_left_out"] == 2 and out["fit"] == ref["fit_on_EX"], out
    assert out["rank_correlation_with_E3"]["draws"] == len(pos) - 1
    other = SA17.part_c_statistics(E3, s3, EXv, ["bracket"] * M, E2, s2, pos, [])["random"]
    assert other["residual_sd_on_EX"] != out["residual_sd_J"]
    E3b = np.where(np.isnan(E3), np.nan, 2.0 * np.nan_to_num(cheap))
    E3b[10] = 1.0e6                                       # the draw whose cheap search ended above: highest in both
    o = AN.fits_d(E3b, s3, cheap, sc, E2, s2, pos)
    assert abs(o["rank_correlation_with_E3"]["rho"] - 1.0) < 1e-12 and o["residual_sd_J"] < 1e-6
    ok("the analysis fits E3 on a cheap threshold with Stage 17's own function")


import stage17_partc_costs as C17X         # noqa: E402
import stage17_mf as MF17                  # noqa: E402


def test_analysis_nominal_costs_are_d215s_to_the_hundredth_of_a_second():
    """The costs of one threshold at a draw as D215 (4) states them, formed from the files: a cheap model's search
    at the nominal draw plus Stage 17's history at the nominal contact, one kinetic draw and the cross-section's
    build, to the hundredth of a second; EX's and E3's are Stage 17's. These are the costs the predictions' counts
    were formed with. Catches: the search's time alone, the costs unrounded, another test's history added."""
    import stage18_analysis as AN
    c = AN.nominal_costs()
    T, U = _AD_TESTS
    assert c["E1"] == {T: 9.67, U: 9.06} and c["E1c"] == {T: 7.68, U: 7.99}, c
    assert c["EX"] == {T: 327.97, U: 347.79} and c["E3"] == {T: 4071.98, U: 4642.24}, c
    ok("the analysis takes D215's costs of one threshold from the files, to the hundredth of a second")


def test_analysis_counts_of_the_plans_with_a_cheap_model_are_the_predictions():
    """What each plan with a cheap model buys, by Stage 17's own counting with the cheap threshold's cost in the
    place of the low-fidelity model's: "all", the cheap threshold at all 50,000 draws and E3 with the rest; "half",
    half the budget each. The predictions fix them: with half, 44 runs of E3 at 100 core-hours and 88 at 200 beside
    18,614 and 37,228 thresholds of E1 or 23,437 and 46,875 of E1c; with all, not computable at 100, and 58 runs of
    E3 for E1 and 82 for E1c at 200; nothing with a cheap model computable at 50; brute force 44, 88 and 176 runs.
    Catches: the two plans exchanged, E3's cost taken for the cheap one's, the draws paid for not all 50,000."""
    import stage18_analysis as AN
    n = {(b, m): AN.counts_d(b, cost, 4071.98, 50000, 50000) for b in (50, 100, 200)
         for m, cost in (("E1", 9.67), ("E1c", 7.68))}
    assert [n[(b, "E1")]["brute"]["E3"] for b in (50, 100, 200)] == [44, 88, 176]
    for m in ("E1", "E1c"):
        assert not n[(50, m)]["all"]["computable"] and not n[(50, m)]["half"]["computable"], m
        assert not n[(100, m)]["all"]["computable"] and n[(100, m)]["half"]["computable"], m
        assert n[(200, m)]["all"]["computable"] and n[(200, m)]["half"]["computable"], m
        assert n[(100, m)]["half"]["E3"] == 44 and n[(200, m)]["half"]["E3"] == 88
        assert n[(200, m)]["all"]["cheap"] == 50000 and sorted(n[(200, m)]["all"]) == sorted(n[(200, m)]["half"])
    assert n[(100, "E1")]["half"]["cheap"] == 18614 and n[(200, "E1")]["half"]["cheap"] == 37228
    assert n[(100, "E1c")]["half"]["cheap"] == 23437 and n[(200, "E1c")]["half"]["cheap"] == 46875
    assert n[(200, "E1")]["all"]["E3"] == 58 and n[(200, "E1c")]["all"]["E3"] == 82
    assert n[(200, "E1c")]["all"]["N"] == [67] and n[(200, "E1c")]["all"]["r"] == [11]
    assert n[(100, "E1c")]["half"]["N"] == [23437, 29] and n[(100, "E1c")]["half"]["r"] == [None, 5]
    ok("the analysis counts what each plan with a cheap model buys as the predictions fixed it")


def test_analysis_relation_of_a_cheap_threshold_is_the_papers_fit_on_ex_over_the_pool():
    """m_c and its spread: the paper's piecewise linear fit of the cheap threshold on EX over the pool's draws at
    which both ended in a value (a zero as 0 J), the residual standard deviation with the divisor n - 1, the
    others counted. A cheap threshold of 0.8 EX + 100 exactly is carried to 5,700 J at 7,000 J with no spread.
    Catches: EX fitted on the cheap threshold, a draw whose cheap search ended above entered, a zero left out or
    entered as it is recorded, the divisor n."""
    import stage18_analysis as AN
    rng = np.random.default_rng(4)
    M = 120
    EX = rng.lognormal(math.log(7000.0), 0.2, M)
    sx, sc = ["bracket"] * M, ["bracket"] * M
    cheap = 0.8 * EX + 100.0
    cheap[5], sc[5] = np.nan, "above"
    R = AN.cheap_relation(EX, sx, cheap, sc)
    assert R["draws"] == M - 1 and R["left_out"] == 1 and R["s"] < 1e-6, R
    assert abs(float(C17X.relation(R, 7000.0)[0]) - 5700.0) < 1e-6
    noisy = 0.8 * EX + 100.0 + rng.normal(0.0, 150.0, M)
    noisy[5] = np.nan
    noisy[8], sc[8] = np.nan, "zero"                      # a search that ended at zero enters as 0 J
    R = AN.cheap_relation(EX, sx, noisy, sc)
    keep = [j for j in range(M) if j != 5]
    noisy[8] = 0.0
    f = MF17.fit_plr(EX[keep], noisy[keep])
    res = noisy[keep] - MF17.plr_eval(f, EX[keep])
    assert R["draws"] == M - 1 and R["left_out"] == 1, R
    assert abs(R["s"] - float(np.std(res, ddof=1))) < 1e-9 and abs(R["s"] - float(np.std(res))) > 1e-3
    assert np.allclose(R["knots"], f["knots"]) and np.allclose(R["values"], f["values"]) and R["k"] == f["k"]
    ok("the analysis fits a cheap threshold on EX over the pool as the paper fits its mean function")


def _ad_plan_inputs(M=3000):
    rng = np.random.default_rng(1)
    X = rng.lognormal(math.log(4500.0), 0.3, M)
    d, rel = C17X._load_rel()
    relc = {"E1": {"knots": [3000.0, 12000.0], "values": [2400.0, 9600.0], "s": 400.0},
            "E1c": {"knots": [3000.0, 12000.0], "values": [3100.0, 12100.0], "s": 150.0}}
    return X, rel, relc


def test_analysis_one_repetition_of_a_plan_is_stage_17s_functions_on_the_registered_stream():
    """One repetition of a plan of Part D item 4: from the stream [20261212, 5, budget, repetition, plan] (brute 0,
    E1 all 1, E1 half 2, E1c all 3, E1c half 4) the truth first, as Stage 17 draws it; then, for a plan with a
    cheap model, the cheap value c* = m_c(EX*) + e_c at every draw; then the plan by Stage 17's function: "all"
    by `plan_lumped` on c* with its tabulated density, "half" by `plan_section` with c* in EX's place. Brute force
    draws no cheap value. Catches: another stream, the cheap value drawn before the truth, the cheap value formed
    on E2 and not on EX*, its noise left out, the other model's relation, the two plans exchanged."""
    import stage18_analysis as AN
    X, rel, relc = _ad_plan_inputs()
    assert AN.PLANS_D == ("brute", "E1|all", "E1|half", "E1c|all", "E1c|half")
    c_all, c_half, c_brute = {"N": [25], "r": [4]}, {"N": [400, 25], "r": [None, 4]}, {"N": [30], "r": [None]}

    def by_hand(plan, budget, k):
        rng = np.random.default_rng([20261212, 5, budget, k, AN.PLANS_D.index(plan)])
        t = C17X.truth(X, rel, rng)
        if plan == "brute":
            return C17X.plan_brute(t, 30, rng)[0], t["target"]
        m = relc[plan.split("|")[0]]
        cs = C17X.relation(m, t["EX"]) + rng.normal(0.0, m["s"], X.size)
        if plan.endswith("all"):
            return C17X.plan_lumped(cs, C17X.tabulated_kde(cs), t, 25, 4, rng)[0], t["target"]
        return C17X.plan_section({"EX": cs, "E3": t["E3"]}, 400, 25, 4, rng)[0], t["target"]

    seen = []
    for plan, c in (("brute", c_brute), ("E1|all", c_all), ("E1c|all", c_all), ("E1|half", c_half), ("E1c|half", c_half)):
        out = AN.one_d(plan, X, rel, relc, c, 200, 7)
        q, target = by_hand(plan, 200, 7)
        assert out["estimate_J"] == q and out["target_J"] == target, (plan, out, q, target)
        assert set(out) == {"estimate_J", "target_J", "converged"}
        seen.append((out["estimate_J"], out["target_J"]))
    assert len(set(seen)) == 5 and len(set(t for _, t in seen)) == 5      # each plan its own stream and truth
    again = AN.one_d("E1c|half", X, rel, relc, c_half, 200, 7)
    assert (again["estimate_J"], again["target_J"]) == seen[4]
    other = AN.one_d("E1c|half", X, rel, relc, c_half, 100, 7)
    assert other["target_J"] != seen[4][1]
    import stage17_partc_costs as C17          # given Stage 17's stream, its brute force is Stage 17's repetition
    here = AN.one_d("brute", X, rel, relc, c_brute, 200, 7, stream=(C17.SEED, C17.STREAM))
    there = C17.one("brute", X, None, rel, c_brute, 200, 7)
    assert (here["estimate_J"], here["target_J"]) == (there["estimate_J"], there["target_J"]), (here, there)
    assert here["target_J"] != seen[0][1]
    ok("the analysis makes one repetition of each plan from its registered stream with Stage 17's functions")


def test_analysis_rows_of_the_plans_and_brute_forces_agreement_with_stage_17_by_hand():
    """The plans' rows: each computable plan's error over its repetitions as Stage 17 summarises it, and its ratio
    to brute force's error at the same budget in the same harness; a plan with a repetition missing gets no error.
    Brute force must repeat Stage 17's error within the repetitions' spread: the two root mean square errors
    differ by at most 2.4 times the root of the sum of their squared standard errors, each sd(d^2) / (2 rmse
    sqrt(n)); three budgets are compared, and at 2.4 a harness that is right fails one of the three by chance
    about one time in twenty, where at 2 it would about one time in eight.
    By hand: differences 1, -1, 2, -2 give rmse sqrt(2.5) and a standard error sqrt(3) / (4 sqrt(2.5)) = 0.27386.
    Catches: the ratio to another budget's brute force, a missing repetition passed over, the standard error
    without the root of n, two standard errors allowed where 2.4 are, a repetition that says nothing of
    convergence counted as not converged."""
    import stage18_analysis as AN
    rep = lambda b, plan, k, d: ((b, plan, k), {"estimate_J": 5000.0 + d, "target_J": 5000.0, "converged": True})
    done = dict([rep(100, "brute", k, d) for k, d in enumerate((1.0, -1.0, 2.0, -2.0))]
                + [rep(200, "brute", k, d) for k, d in enumerate((10.0, -10.0, 10.0, -10.0))]
                + [rep(100, "E1c|half", k, d) for k, d in enumerate((3.0, -3.0, 3.0, -3.0))]
                + [rep(200, "E1c|half", k, d) for k, d in enumerate((5.0, -5.0, 5.0))])
    counts = {b: {"brute": {"computable": True, "E3": 88}, "E1c|half": {"computable": True, "E3": 44},
                  "E1c|all": {"computable": False, "E3": 0}} for b in (100, 200)}
    done[(100, "E1c|half", 2)]["converged"] = False        # one repetition's weights did not converge
    for k in range(4):
        done[(200, "brute", k)]["converged"] = None        # brute force has nothing to converge
    rows = AN.plan_rows(done, counts, budgets=(100, 200), plans=("brute", "E1c|all", "E1c|half"), n_reps=4)
    assert rows["100|E1c|half"]["not_converged"] == 1 and rows["200|brute"]["not_converged"] == 0, rows
    assert abs(rows["200|brute"]["over_brute"] - 1.0) < 1e-15, rows["200|brute"]
    assert abs(rows["100|brute"]["rmse_J"] - math.sqrt(2.5)) < 1e-12 and rows["100|brute"]["n_used"] == 4
    assert abs(rows["100|E1c|half"]["over_brute"] - 3.0 / math.sqrt(2.5)) < 1e-12 and rows["100|E1c|half"]["E3"] == 44
    assert "rmse_J" not in rows["100|E1c|all"] and rows["100|E1c|all"]["computable"] is False
    assert rows["200|E1c|half"]["repetitions_missing"] == 1 and "rmse_J" not in rows["200|E1c|half"]
    assert abs(rows["200|brute"]["rmse_J"] - 10.0) < 1e-12 and abs(rows["100|brute"]["over_brute"] - 1.0) < 1e-15
    e = AN.rmse_and_its_error([5001.0, 4999.0, 5002.0, 4998.0], [5000.0] * 4)
    assert abs(e["rmse_J"] - math.sqrt(2.5)) < 1e-12 and abs(e["se_J"] - 0.2738612788) < 1e-9 and e["n"] == 4, e
    d17 = dict([rep(100, "brute", k, d) for k, d in enumerate((1.5, -1.5, 2.5, -2.5))]
               + [rep(200, "brute", k, d) for k, d in enumerate((13.0, -13.0, 13.0, -13.0))])
    A = AN.brute_agreement(done, d17, budgets=(100, 200), n_reps=4)
    r17 = math.sqrt((2 * 1.5 ** 2 + 2 * 2.5 ** 2) / 4)
    se17 = float(np.std([2.25, 2.25, 6.25, 6.25], ddof=1)) / (2 * r17 * 2)
    a = A["100"]
    assert abs(a["stage17_rmse_J"] - r17) < 1e-12 and abs(a["allowed_J"] - 2.4 * math.sqrt(0.2738612788 ** 2 + se17 ** 2)) < 1e-9
    assert abs(a["difference_J"] - (math.sqrt(2.5) - r17)) < 1e-12 and a["agrees"] is True, a
    assert A["200"]["agrees"] is False and A["200"]["allowed_J"] == 0.0 and A["agrees"] is False
    assert AN.ALLOWED_SE == 2.4 and A["allowed_standard_errors"] == 2.4
    ok("the analysis rows the plans' errors against brute force's and checks brute force against Stage 17's")


def test_analysis_harness_given_stage_17s_stream_repeats_its_recorded_brute_force_to_the_last_digit():
    """Beside the comparison of errors, which two streams leave to chance, an exact one: this harness's own
    repetition of brute force (`one_d`), on the population, the relations and the counts this harness loads, given
    Stage 17's stream in place of its own, must give each recorded repetition of Stage 17's brute force to the
    last digit, estimate and target. On a made-up population and relation: the records made by Stage 17's
    function are repeated; a record whose estimate differs in its last digit, another population, or another
    count of runs is told; and the check is of this harness's function, so that function altered is told too.
    Catches: a tolerance in place of equality, the target left uncompared, a repetition missing from the records
    passed over, Stage 17's function checked in place of this harness's."""
    import stage18_analysis as AN
    import stage17_partc_costs as C17
    rng = np.random.default_rng(3)
    X = np.exp(rng.normal(8.0, 0.3, 400))
    line = lambda a, b: {"knots": np.array([0.0, 1e6]), "values": np.array([a, a + b * 1e6])}
    rel = {"m_X": line(100.0, 0.9), "s_X": 150.0, "m_3": line(-200.0, 1.1), "s_3": 120.0}
    counts = {b: {"brute": {"N": [n], "r": [None], "computable": True}} for b, n in ((50, 12), (100, 25))}
    done = {(b, "brute", k): C17.one("brute", X, None, rel, counts[b]["brute"], b, k) for b in (50, 100) for k in range(3)}
    e = AN.brute_exact(X, rel, counts, done, budgets=(50, 100), n_reps=3)
    assert e == {"repetitions": 6, "same": 6, "first_difference": None, "agrees": True}, e
    other = dict(done)
    other[(100, "brute", 1)] = dict(done[(100, "brute", 1)], estimate_J=float(np.nextafter(done[(100, "brute", 1)]["estimate_J"], 1e9)))
    e = AN.brute_exact(X, rel, counts, other, budgets=(50, 100), n_reps=3)
    assert e["same"] == 5 and e["agrees"] is False and e["first_difference"]["budget_h"] == 100 and e["first_difference"]["k"] == 1, e
    other = dict(done)
    other[(50, "brute", 2)] = dict(done[(50, "brute", 2)], target_J=done[(50, "brute", 2)]["target_J"] + 1e-9)
    assert AN.brute_exact(X, rel, counts, other, budgets=(50, 100), n_reps=3)["same"] == 5
    assert AN.brute_exact(X * 1.0001, rel, counts, done, budgets=(50, 100), n_reps=3)["same"] == 0
    real = AN.one_d
    AN.one_d = lambda *a, **k: dict(real(*a, **k), estimate_J=0.0)
    try:                                       # the repetition this harness makes is the one that is checked
        assert AN.brute_exact(X, rel, counts, done, budgets=(50, 100), n_reps=3)["same"] == 0
    finally:
        AN.one_d = real
    fewer = {b: {"brute": dict(counts[b]["brute"], N=[counts[b]["brute"]["N"][0] - 1])} for b in counts}
    assert AN.brute_exact(X, rel, fewer, done, budgets=(50, 100), n_reps=3)["agrees"] is False
    short = {k: v for k, v in done.items() if k != (50, "brute", 0)}
    try:
        AN.brute_exact(X, rel, counts, short, budgets=(50, 100), n_reps=3)
    except RuntimeError as err:
        assert "not recorded" in str(err), err
    else:
        raise AssertionError("a repetition of Stage 17's brute force that is not recorded was passed over")
    ok("the harness, given Stage 17's stream, repeats Stage 17's recorded brute force to the last digit")


def test_analysis_plans_worker_records_each_repetition_once_and_resumes():
    """The plans' worker computes the repetitions of its share (position modulo the number of workers) that are not
    yet recorded, writes each as a line as it ends, and a second start computes nothing again; the recorded
    repetitions are read back by (budget, plan, repetition). Catches: a recorded repetition computed again, two
    workers taking the same repetition, a plan that is not computable started."""
    import stage18_analysis as AN
    X, rel, relc = _ad_plan_inputs(800)
    counts = {100: {"brute": {"computable": True, "N": [20], "r": [None]},
                    "E1|half": {"computable": True, "N": [200, 20], "r": [None, 3]},
                    "E1|all": {"computable": False, "N": [-15], "r": [0]}}}
    units = AN.plan_units(counts, budgets=(100,), plans=("brute", "E1|all", "E1|half"), n_reps=2)
    assert units == [(100, "brute", 0), (100, "brute", 1), (100, "E1|half", 0), (100, "E1|half", 1)], units
    import shutil
    d = tempfile.mkdtemp()
    try:
        made1 = AN.plans_work(d, units, X, rel, relc, counts, 1, 2)
        made2 = AN.plans_work(d, units, X, rel, relc, counts, 2, 2)
        assert made1 == [(100, "brute", 0), (100, "E1|half", 0)] and made2 == [(100, "brute", 1), (100, "E1|half", 1)]
        assert AN.plans_work(d, units, X, rel, relc, counts, 1, 2) == []
        done = AN.plans_recorded(d)
        assert sorted(done) == sorted(units)
        ref = AN.one_d("E1|half", X, rel, relc, counts[100]["E1|half"], 100, 1)
        got = done[(100, "E1|half", 1)]
        assert got["estimate_J"] == ref["estimate_J"] and got["target_J"] == ref["target_J"] and got["worker"] == 2
        assert sorted(os.listdir(d)) == ["w1.jsonl", "w2.jsonl"]
    finally:
        shutil.rmtree(d)
    ok("the analysis's plans worker records each repetition once and resumes from its records")


def _ad_same(a, b):
    """Whether two results say the same once written as the results' files write them."""
    J = SA17._jsonable
    return json.dumps(J(a), sort_keys=True) == json.dumps(J(b), sort_keys=True)


def _ad_part_d_inputs(n=60, seed=5, drop=(), endings=None):
    """Made-up records for the whole of Part D: Stage 17's Part A with n rows a sample, both models' search lines
    (but those in drop; each a bracket but those in endings) with two runs each, EX's records and runs, and E3 at
    every third pool position of M50_PT_Exp4."""
    endings = endings or {}
    rng = np.random.default_rng(seed)
    T, U = _AD_TESTS
    P = {}
    for a, t in enumerate(_AD_TESTS):
        S = {}
        for b, s in enumerate(_AD_SAMPLES):
            S[s] = {"draws": [{"kin": [a, b, i], "k_r": float(rng.uniform(0.5, 1.5)), "h_c": float(rng.uniform(100.0, 1000.0))}
                              for i in range(n)],
                    "EX": rng.lognormal(math.log(7000.0 + 2500.0 * a), 0.2, n), "EX_status": ["bracket"] * n,
                    "E2": rng.lognormal(math.log(4500.0), 0.2, n), "E2_status": ["bracket"] * n, "complete": True}
        P[t] = {"test": t, "n": n, "samples": S}
    L, runs18, thr17, runs17 = [], [], {}, []
    for t in _AD_TESTS:
        for s in _AD_SAMPLES:
            for i in range(n):
                ex = float(P[t]["samples"][s]["EX"][i])
                for m, f, sd, wall in (("E1", 0.8, 300.0, 12.0), ("E1c", 0.95, 80.0, 10.0)):
                    if (m, t, s, i) in drop:
                        continue
                    ln = _ad_line(P, m, t, s, i, endings.get((m, t, s, i), "bracket"), f * ex + float(rng.normal(0.0, sd)))
                    L.append(ln)
                    runs18 += [_ad_run(m, t, ln["draw_key"], wall + 0.01 * i), _ad_run(m, t, ln["draw_key"], wall)]
                key = "x-%s-%s-%d" % (t, s, i)
                thr17[("section", t, s, i)] = {"draw_key": key, "n_runs": 1}
                runs17.append(_ad_run("section", t, key, 400.0 + i + (50.0 if t == U else 0.0)))
    pool_ex = np.r_[P[T]["samples"]["A"]["EX"], P[T]["samples"]["B"]["EX"]]
    E3, s3 = np.full(2 * n, np.nan), [None] * (2 * n)
    pos = list(range(0, 2 * n, 3))
    for j in pos:
        E3[j], s3[j] = 1.1 * pool_ex[j] + float(rng.normal(0.0, 60.0)), "bracket"
    nominal = {"E1": {T: 9.67, U: 9.06}, "E1c": {T: 7.68, U: 7.99}, "EX": {T: 327.97, U: 347.79},
               "E3": {T: 4071.98, U: 4642.24}}
    return {"P": P, "L": L, "runs18": runs18, "thr17": thr17, "runs17": runs17, "E3": E3, "s3": s3, "pos": pos,
            "nominal": nominal}


def test_analysis_counts_of_every_plan_at_every_budget_are_from_the_strong_triggers_costs():
    """What each of the five plans buys at each of the three budgets, by `counts_d` at the costs of M50_PT_Exp4,
    the test whose E3 the plans are for: brute force and, for each cheap model, "all" and "half". With D215's
    costs and Stage 17's 50,000 draws they are the predictions' counts, and the repetitions to make are 200 of each
    of the nine plans that can be computed. Catches: the weak trigger's costs taken, E1's cost given to E1c, the
    plans' two ways exchanged, a plan that cannot be computed given repetitions."""
    import stage18_analysis as AN
    T, U = _AD_TESTS
    c = AN.plan_counts(AN.nominal_costs(), 50000)
    assert sorted(c) == [50, 100, 200] and list(c[50]) == list(AN.PLANS_D), c[50]
    assert [c[b]["brute"]["E3"] for b in (50, 100, 200)] == [44, 88, 176]
    assert [p for p in AN.PLANS_D if c[50][p]["computable"]] == ["brute"]
    assert [p for p in AN.PLANS_D if c[100][p]["computable"]] == ["brute", "E1|half", "E1c|half"]
    assert all(c[200][p]["computable"] for p in AN.PLANS_D)
    assert c[100]["E1|half"]["cheap"] == 18614 and c[100]["E1c|half"]["cheap"] == 23437
    assert c[200]["E1|all"]["E3"] == 58 and c[200]["E1c|all"]["E3"] == 82 and c[200]["E1|half"]["E3"] == 88
    assert c[200]["E1|all"]["cheap"] == 50000 and c[200]["E1c|half"]["cheap"] == 46875
    units = AN.plan_units(c)
    assert len(units) == 9 * 200 and units[0] == (50, "brute", 0) and units[-1] == (200, "E1c|half", 199)
    other = {"E1": {T: 7.68, U: 9.67}, "E1c": {T: 9.67, U: 7.68}, "E3": {T: 4071.98, U: 4071.98}}
    assert AN.plan_counts(other, 50000)[100]["E1|half"]["cheap"] == 23437
    weak = dict(AN.nominal_costs())
    weak["E3"] = {T: weak["E3"][U], U: weak["E3"][T]}
    assert AN.plan_counts(weak, 50000)[200]["brute"]["E3"] == 155
    ok("the analysis counts every plan at every budget at the strong trigger's costs, as the predictions fixed them")


def test_analysis_part_d_is_each_items_function_on_the_right_model_test_and_pool():
    """Part D's file from the records: the searches' count; item 1 for both models in both tests; item 2's ranks,
    with E3 in M50_PT_Exp4 alone, and its shares from the five samples, the stream of the shares' intervals begun
    again for each model and test; item 3 over the pool, A's rows then B's; item 4's fits and relations in
    M50_PT_Exp4 with the pool's E2 and EX, and every plan's counts. What a missing search leaves without its
    inputs is not computed and says why: the shares need all five samples of the model in the test, the rest its
    pool. Catches: one model's thresholds given to the other, the weak trigger's thresholds in item 4, E3 ranked
    in the weak trigger's test, the pool taken as A alone or B first, the shares computed with a sample missing,
    an item computed over a pool with a search missing."""
    import stage18_analysis as AN
    T, U = _AD_TESTS
    I = _ad_part_d_inputs()
    P, n = I["P"], 60
    hosts = _AD_HOSTS
    C = AN.cheap_thresholds(I["L"], P)
    sec18, sec17 = AN.search_seconds(I["runs18"], hosts), AN.search_seconds(I["runs17"], hosts)
    kw = dict(n_reps=2, sizes=(40,), n_boot=10)
    out = AN.part_d(C, sec18, P, I["thr17"], sec17, I["E3"], I["s3"], I["pos"], I["nominal"], 50000, **kw)
    assert out["complete"] is True and out["models"] == ["E1", "E1c"] and out["tests"] == [T, U], out["tests"]
    assert _ad_same(out["searches"], AN.p10_part_d(C)) and out["repeated_lines"] == 0
    assert _ad_same(out["item1"], AN.item1_d(C["records"], sec18, I["thr17"], sec17, ["E1", "E1c"], [T, U], I["nominal"]))
    V = C["values"]
    pool = lambda d, k: np.r_[d["A"][k], d["B"][k]]
    for m in ("E1", "E1c"):
        for t in (T, U):
            ex = P[t]["samples"]
            pt = t == T
            ranks = AN.ranks_d(V[m][t], ex, I["E3"] if pt else None, I["s3"] if pt else None, I["pos"] if pt else None)
            assert _ad_same(out["item2"][m][t]["ranks"], ranks), (m, t)
            assert (out["item2"][m][t]["ranks"]["with_E3"] is None) == (not pt)
            assert _ad_same(out["item2"][m][t]["shares"], AN.shares_d(V[m][t], n_boot=10)), (m, t)
            st = ["bracket"] * (2 * n)
            i3 = AN.item3_d(pool(V[m][t], "E"), st, pool(ex, "EX"), st, n_reps=2, sizes=(40,))
            assert _ad_same(out["item3"][m][t], i3), (m, t)
            assert out["item3"][m][t]["M"] == 2 * n
        st = ["bracket"] * (2 * n)
        ex = P[T]["samples"]
        fits = AN.fits_d(I["E3"], I["s3"], pool(V[m][T], "E"), st, pool(ex, "E2"), st, I["pos"])
        assert _ad_same(out["item4"]["fits"][m], fits), m
        assert _ad_same(out["item4"]["relations"][m], AN.cheap_relation(pool(ex, "EX"), st, pool(V[m][T], "E"), st)), m
    assert out["item4"]["test"] == T and out["item4"]["population"] == 50000
    assert _ad_same(out["item4"]["counts"], AN.plan_counts(I["nominal"], 50000))
    assert out["item4"]["costs_s"] == {"E1": 9.67, "E1c": 7.68, "E3": 4071.98}
    assert not _ad_same(out["item2"]["E1"][T]["ranks"], out["item2"]["E1c"][T]["ranks"])
    assert not _ad_same(out["item3"]["E1"][T]["rows"], out["item3"]["E1"][U]["rows"])
    assert out["item4"]["relations"]["E1"]["s"] > 2.0 * out["item4"]["relations"]["E1c"]["s"]
    assert out["not_computed"] == {}
    assert out["pool_endings"] == {m: {t: {"bracket": 2 * n} for t in (T, U)} for m in ("E1", "E1c")}
    # a zero in a pool enters as 0 J as Stage 17 took it, is counted, and the shares without it stand beside
    I1 = _ad_part_d_inputs(endings={("E1", T, "A", 4): "zero", ("E1", T, "AR", 2): "above"})
    o1 = AN.part_d(AN.cheap_thresholds(I1["L"], I1["P"]), sec18, I1["P"], I1["thr17"], sec17, I1["E3"], I1["s3"],
                   I1["pos"], I1["nominal"], 50000, **kw)
    assert o1["pool_endings"]["E1"][T] == {"bracket": 2 * n - 1, "zero": 1} and o1["pool_endings"]["E1c"][T] == {"bracket": 2 * n}
    assert o1["item3"]["E1"][T]["M"] == 2 * n and o1["item4"]["relations"]["E1"]["draws"] == 2 * n
    assert o1["item2"]["E1"][T]["shares"]["zeros"] == 1 and o1["item2"]["E1"][T]["shares"]["shares_without_the_zeros"] is not None
    assert o1["item2"]["E1"][T]["shares"]["endings"] == {"bracket": 5 * n - 2, "zero": 1, "above": 1}
    assert o1["complete"] is True and o1["not_computed"] == {}
    # a sample of one model in one test with a search missing: its shares are not computed, the rest is
    I2 = _ad_part_d_inputs(drop={("E1c", U, "AK", 7)})
    C2 = AN.cheap_thresholds(I2["L"], I2["P"])
    o2 = AN.part_d(C2, AN.search_seconds(I2["runs18"], hosts), I2["P"], I2["thr17"], sec17, I2["E3"], I2["s3"],
                   I2["pos"], I2["nominal"], 50000, **kw)
    assert o2["complete"] is False and o2["item2"]["E1c"][U]["shares"] is None
    assert o2["item2"]["E1c"][U]["ranks"] is not None and o2["item3"]["E1c"][U] is not None
    assert o2["item2"]["E1"][U]["shares"] is not None and o2["item2"]["E1c"][T]["shares"] is not None
    assert list(o2["not_computed"]) == ["E1c|%s|shares" % U] and "five samples" in o2["not_computed"]["E1c|%s|shares" % U]
    # a pool search missing: nothing over that pool is computed, and item 1 is over the searches recorded
    I3 = _ad_part_d_inputs(drop={("E1", T, "B", 3)})
    C3 = AN.cheap_thresholds(I3["L"], I3["P"])
    o3 = AN.part_d(C3, AN.search_seconds(I3["runs18"], hosts), I3["P"], I3["thr17"], sec17, I3["E3"], I3["s3"],
                   I3["pos"], I3["nominal"], 50000, **kw)
    assert o3["item2"]["E1"][T] == {"ranks": None, "shares": None} and o3["item3"]["E1"][T] is None
    assert o3["item4"]["fits"]["E1"] is None and o3["item4"]["relations"]["E1"] is None
    assert o3["item4"]["fits"]["E1c"] is not None and o3["item3"]["E1"][U] is not None
    assert o3["item1"]["E1"][T]["cheap"]["searches"] == 2 * n - 1
    assert sorted(o3["not_computed"]) == sorted(["E1|%s|shares" % T, "E1|%s|pool" % T]), o3["not_computed"]
    assert "pool" in o3["not_computed"]["E1|%s|pool" % T]
    ok("the analysis assembles Part D from each item's function on the right model, test and pool")


import copy as _copy


_SC_FIVE = ("M50_PP_Exp1", "M50_PP_Exp2", "M50_SP_Exp1", "M50_SP_Exp2", "M50_SP_Exp3")


def _sc_files():
    """Made-up results' files in which every prediction holds, each statistic at a value chosen by hand."""
    T, U = _AD_TESTS
    need = {t: {"fraction": 0.01} for t in _SC_FIVE}
    need.update({"M50_PP_Exp4": {"fraction": 0.08}, "M50_ST_Exp4": {"fraction": 0.15}, T: {"fraction": 0.14},
                 U: {"fraction": 0.99}})
    A = {"asked_n": 100, "kept_n": 98,
         "item1": {"draws": 100, "tests": {t: {"propagated": True, "need": v} for t, v in need.items()}},
         "p10": {"searches": 1600, "failed": 0, "without_a_thresholds_bracket": 16,
                 "fraction_without_a_thresholds_bracket": 0.01, "searches_of_propagated_tests": 900,
                 "without_a_needs_bracket": 45, "fraction_without_a_needs_bracket": 0.05}}
    B = {"n": 100,
         "item1": {"median_J": 5500.0, "sigma": 0.28, "with_an_estimate": 97, "contradicted": [],
                   "ratio_of_ends": {"tests": 1.4, "inputs": 1.7}, "width_of_sigma": {"tests": 0.27, "inputs": 0.10},
                   "np_median_over_M": 1.05},
         "item3": {"difference_log": -0.2, "loo": {"log": -0.95, "brier": 0.29},
                   "comparator": {"log": -0.7499, "brier": 0.2778}, "in_sample_expected": 6.7, "observed": 9},
         "item4": {"ess_fraction": 0.55, "moves": {"T_ign_C": 0.3, "k_r": -0.2, "k_z": 0.1, "c_roll": 0.0}},
         "item5": {"a": {"move": 0.03}, "b": {"move": 0.08}, "c": {"move": -0.03, "fall_of_sigma": 0.25},
                   "d": {"move": 0.01}, "e": {"move": 0.05, "sigma_over_S": 2.0, "median_share": 0.041},
                   "f": {"move": 0.005}, "f_connection": {"move": 0.007}, "g": {"parallel_over_series": 1.15},
                   "h": {"move": -0.04}, "i": {"median_higher_by": 0.1204, "spread_ratio": 1.989}}}
    st = lambda d, p, left: {"margin.D": {"value": d, "interval": [d - 0.1, d + 0.1]}, "P": {"value": p},
                             "left.within_1_kJ": {"value": left}}
    C = {"pairs": {T: {"statistics": st(0.77, 0.24, 0.54)}, U: {"statistics": st(0.80, 0.05, 0.60)}},
         "dependence": {T: {"rank_correlation": 0.8}, U: {"rank_correlation": 0.7}}}
    rows = {"50|brute": {"computable": True, "rmse_J": 300.0, "over_brute": 1.0}}
    for p in ("E1|all", "E1|half", "E1c|all", "E1c|half"):
        rows["50|" + p] = {"computable": False}
    rows.update({"100|brute": {"computable": True, "rmse_J": 225.0, "over_brute": 1.0, "repetitions_missing": 0},
                 "100|E1|all": {"computable": False}, "100|E1c|all": {"computable": False},
                 "100|E1|half": {"computable": True, "rmse_J": 292.5, "over_brute": 1.3, "repetitions_missing": 0},
                 "100|E1c|half": {"computable": True, "rmse_J": 247.5, "over_brute": 1.1, "repetitions_missing": 0},
                 "200|brute": {"computable": True, "rmse_J": 155.0, "over_brute": 1.0, "repetitions_missing": 0},
                 "200|E1|all": {"computable": True, "rmse_J": 217.0, "over_brute": 1.4, "repetitions_missing": 0},
                 "200|E1|half": {"computable": True, "rmse_J": 186.0, "over_brute": 1.2, "repetitions_missing": 0},
                 "200|E1c|all": {"computable": True, "rmse_J": 155.0, "over_brute": 1.0, "repetitions_missing": 0},
                 "200|E1c|half": {"computable": True, "rmse_J": 162.75, "over_brute": 1.05, "repetitions_missing": 0}})
    both = lambda f: {m: {t: f(m, t) for t in (T, U)} for m in ("E1", "E1c")}
    D = {"complete": True, "models": ["E1", "E1c"], "tests": [T, U],
         "searches": {"searches_expected": 5000, "searches": 5000, "complete": True, "failed": 0,
                      "without_a_bracket": 50, "fraction_without_a_bracket": 0.01},
         "not_computed": {},
         "item1": both(lambda m, t: {"share_of_EX": 0.03, "cheap": {"searches": 500},
                                     "nominal": {"share_of_EX": 0.028}}),
         "item2": both(lambda m, t: {"ranks": {"with_EX": {"rho": 0.90 if m == "E1c" else 0.80, "draws": 500}},
                                     "shares": {"largest_first_order": "R", "zeros": 0,
                                                "shares_without_the_zeros": None}}),
         "item3": both(lambda m, t: {"gain_q_optimal_150_0.05": 0.7}),
         "plans": {"rows": rows, "brute": {"agrees": True}, "brute_exact": {"agrees": True}}}
    return A, B, C, D


def _sc(A, B, C, D):
    import stage18_analysis as AN
    return AN.scorecard(A, B, C, D)


def test_scorecard_scores_the_fit_by_the_predictions_ranges_their_ends_included():
    """P1, P1b, P1c, P3, P4 and P11 by their registered rules from Part B's file: the median between 4.6 and 6.6 kJ
    and the spread between 0.18 and 0.45; the inputs' interval of the median the wider by the ratio of its ends and
    the tests' interval of the spread the wider by its width (D223); the nonparametric median within 0.85 to 1.20
    of M; the leave-one-out log score at most 0.1 above the comparator's; the effective number of draws between
    0.20 and 0.90 of n with each of the four inputs moved by at most half its standard deviation; the in-sample
    count between 5.5 and 8.5. A range's own ends are in it. A statistic that is not there leaves its prediction
    not scored, with the reason, unless a part that is there already fails a rule that asks all. Catches: an end left out of its range, the two intervals of P1b exchanged, P3's
    difference taken the other way, a move's sign deciding P4, a missing statistic scored as a failure or as a
    pass, the joint draws asked for, kept and with an estimate reported one for another, one statistic reported
    under another's name, the missing table of ignition temperatures not said, what stands beside a verdict left out."""
    A, B, C, D = _sc_files()
    s = _sc(A, B, C, D)
    for k in ("P1", "P1b", "P1c", "P3", "P4", "P11"):
        assert s[k]["holds"] is True and "not_scored" not in s[k], (k, s[k])
    assert s["P1"]["statistics"] == {"median_J": 5500.0, "sigma": 0.28} and s["P1"]["parts"] == {"median": True, "sigma": True}
    assert s["P1b"]["statistics"] == {"ratio_of_ends": {"tests": 1.4, "inputs": 1.7},
                                      "width_of_sigma": {"tests": 0.27, "inputs": 0.10}}
    assert s["P1c"]["statistics"] == {"np_median_over_M": 1.05, "np_median_J": None}
    assert s["P3"]["statistics"] == {"difference_log": -0.2, "loo_log": -0.95, "comparator_log": -0.7499,
                                     "loo_brier": 0.29, "comparator_brier": 0.2778}
    assert s["P4"]["statistics"] == {"ess_fraction": 0.55, "moves": {"T_ign_C": 0.3, "k_r": -0.2, "k_z": 0.1,
                                                                    "c_roll": 0.0}}
    assert s["P11"]["statistics"] == {"in_sample_expected": 6.7, "observed": 9}
    assert all("beside" not in s[k] for k in ("P1", "P1b", "P1c", "P3", "P4", "P11"))
    assert s["joint_draws"] == {"asked": 100, "kept": 98, "with_an_estimate": 97}

    def after(path, value, key):
        b = _copy.deepcopy(B)
        d = b
        for p in path[:-1]:
            d = d[p]
        d[path[-1]] = value
        return _sc(A, b, C, D)[key]

    assert after(("item1", "median_J"), 6600.0, "P1")["holds"] is True
    assert after(("item1", "median_J"), 4600.0, "P1")["holds"] is True
    assert after(("item1", "median_J"), 6600.5, "P1")["holds"] is False
    assert after(("item1", "median_J"), 4599.5, "P1")["parts"] == {"median": False, "sigma": True}
    assert after(("item1", "sigma"), 0.45, "P1")["holds"] is True and after(("item1", "sigma"), 0.18, "P1")["holds"] is True
    assert after(("item1", "sigma"), 0.451, "P1")["holds"] is False and after(("item1", "sigma"), 0.179, "P1")["holds"] is False
    e = after(("item1", "sigma"), None, "P1")
    assert e["holds"] is None and "sigma" in e["not_scored"], e
    b = _copy.deepcopy(B)
    b["item1"].update(sigma=None, median_J=7000.0)      # the median out of its range decides P1 without the spread
    e = _sc(A, b, C, D)["P1"]
    assert e["holds"] is False and e["parts"] == {"median": False, "sigma": None} and "not_scored" not in e, e
    assert after(("item1", "ratio_of_ends"), {"tests": 1.7, "inputs": 1.4}, "P1b")["parts"] == {"median": False, "sigma": True}
    assert after(("item1", "ratio_of_ends"), {"tests": 1.5, "inputs": 1.5}, "P1b")["holds"] is False
    assert after(("item1", "width_of_sigma"), {"tests": 0.10, "inputs": 0.27}, "P1b")["parts"] == {"median": True, "sigma": False}
    assert after(("item1", "np_median_over_M"), 0.85, "P1c")["holds"] is True
    assert after(("item1", "np_median_over_M"), 1.20, "P1c")["holds"] is True
    assert after(("item1", "np_median_over_M"), 1.21, "P1c")["holds"] is False
    assert after(("item1", "np_median_over_M"), 0.84, "P1c")["holds"] is False
    assert after(("item3", "difference_log"), 0.1, "P3")["holds"] is True
    assert after(("item3", "difference_log"), 0.1001, "P3")["holds"] is False
    assert after(("item3", "difference_log"), None, "P3")["holds"] is None
    assert s["P3"]["statistics"]["loo_log"] == -0.95 and s["P3"]["statistics"]["comparator_log"] == -0.7499
    assert after(("item4", "ess_fraction"), 0.20, "P4")["holds"] is True and after(("item4", "ess_fraction"), 0.90, "P4")["holds"] is True
    assert after(("item4", "ess_fraction"), 0.19, "P4")["holds"] is False and after(("item4", "ess_fraction"), 0.91, "P4")["holds"] is False
    assert after(("item4", "moves", "k_r"), -0.5, "P4")["holds"] is True
    assert after(("item4", "moves", "k_r"), -0.51, "P4")["parts"]["k_r"] is False
    assert after(("item4", "moves", "c_roll"), 0.51, "P4")["holds"] is False
    e = after(("item4", "moves", "T_ign_C"), None, "P4")
    assert e["holds"] is None and "T_ign_C" in e["not_scored"] and e["parts"]["k_r"] is True, e
    assert sorted(s["P4"]["parts"]) == ["T_ign_C", "c_roll", "ess_fraction", "k_r", "k_z"]
    no_table = "not computed: the laptop's table of ignition temperatures is not among its files"
    b = _copy.deepcopy(B)                      # without the laptop's table the move of T_ign says so
    b["item4"]["moves"]["T_ign_C"] = None
    b["item4"]["ignition_temperature"] = no_table
    e = _sc(A, b, C, D)["P4"]
    assert e["holds"] is None and e["not_scored"] == "the move of T_ign_C is " + no_table, e
    gaps = {"T_ign_C": 2, "k_r": 0, "k_z": 0, "c_roll": 0}
    assert after(("item4", "without_a_value"), gaps, "P4")["beside"] == {"without_a_value": gaps}
    assert "beside" not in after(("item4", "without_a_value"), dict(gaps, T_ign_C=0), "P4")
    one = {"sigma": {"tests": "upper"}}        # what the predictions report beside P1b and P1c, unscored
    e = after(("item1", "one_sided"), one, "P1b")
    assert e["holds"] is True and e["beside"] == {"one_sided": one}, e
    e = after(("item1", "np_median_is_a_bound"), "lower", "P1c")
    assert e["holds"] is True and e["beside"] == {"np_median_is_a_bound": "lower"}, e
    assert after(("item3", "in_sample_expected"), 5.5, "P11")["holds"] is True
    assert after(("item3", "in_sample_expected"), 8.5, "P11")["holds"] is True
    assert after(("item3", "in_sample_expected"), 5.49, "P11")["holds"] is False
    assert after(("item3", "in_sample_expected"), 8.51, "P11")["holds"] is False
    assert after(("item3", "in_sample_expected"), float("nan"), "P11")["holds"] is None
    assert after(("item3", "observed"), 8, "P11")["statistics"] == {"in_sample_expected": 6.7, "observed": 8}
    ok("the scorecard scores the fit's predictions by their ranges, the ends included, and leaves a missing one unscored")


def test_scorecard_scores_how_often_the_need_is_the_threshold_test_by_test():
    """P2 from Part A item 1's fractions: at most 5 % in M50_PP_Exp1, M50_PP_Exp2, M50_SP_Exp1, M50_SP_Exp2 and
    M50_SP_Exp3, at most 25 % in M50_PP_Exp4 and 3 to 40 % in M50_ST_Exp4; all seven must be in their ranges, and
    Stage 17's two tests are reported beside and not scored. Catches: M50_ST_Exp4 without its lower end, the five
    given M50_PP_Exp4's range, one of Stage 17's two tests scored, a test without a fraction passed."""
    A, B, C, D = _sc_files()
    T, U = _AD_TESTS
    s = _sc(A, B, C, D)["P2"]
    assert s["holds"] is True and sorted(s["parts"]) == sorted(_SC_FIVE + ("M50_PP_Exp4", "M50_ST_Exp4")), s
    assert s["beside"] == {T: 0.14, U: 0.99}

    def after(t, f):
        a = _copy.deepcopy(A)
        a["item1"]["tests"][t]["need"]["fraction"] = f
        return _sc(a, B, C, D)["P2"]

    for t in _SC_FIVE:                         # each of the five by its own end
        assert after(t, 0.05)["holds"] is True and after(t, 0.06)["holds"] is False, t
    assert after("M50_PP_Exp4", 0.25)["holds"] is True and after("M50_PP_Exp4", 0.26)["holds"] is False
    assert after("M50_ST_Exp4", 0.03)["holds"] is True and after("M50_ST_Exp4", 0.40)["holds"] is True
    assert after("M50_ST_Exp4", 0.02)["holds"] is False and after("M50_ST_Exp4", 0.41)["holds"] is False
    assert after(U, 0.0)["holds"] is True and after(T, 1.0)["holds"] is True
    e = after("M50_PP_Exp1", None)
    assert e["holds"] is None and "M50_PP_Exp1" in e["not_scored"]
    ok("the scorecard scores the seven fractions of P2 each in its own range and leaves Stage 17's two unscored")


def test_scorecard_scores_each_sensitivity_by_its_own_range():
    """P5, one by one, from Part B item 5: (a) the median rises by 0 to 10 %; (b) by 3 to 18 %; (c) moves by -10 to
    +2 % and the spread falls by more than 15 %; (d) -2 to +5 %; (e) the spread at least 1.5 times S and the
    median share times 140.28 kJ within 20 % of M; (f) within 3 % either way; (g) the parallel median 0.95 to
    1.45 times the series one; (h) -12 to 0 %; (i) the median 5 to 25 % higher and the spread at least 1.4 times.
    Catches: a fall of exactly 15 % passed, (e)'s spread compared the other way, (f) passed on its sign, (h)
    passed above zero, (i) scored on the median alone, a sensitivity's own reason for not being computed left
    out."""
    A, B, C, D = _sc_files()
    s = _sc(A, B, C, D)
    for x in "abcdefghi":
        assert s["P5" + x]["holds"] is True, (x, s["P5" + x])
    assert s["P5f"]["beside"] == {"move_with_the_connections_mean_ratio": 0.007}

    def after(name, key, value):
        b = _copy.deepcopy(B)
        b["item5"][name][key] = value
        return _sc(A, b, C, D)["P5" + name]["holds"]

    cases = {("a", "move"): [(0.0, True), (0.10, True), (-0.001, False), (0.101, False)],
             ("b", "move"): [(0.03, True), (0.18, True), (0.029, False), (0.181, False)],
             ("c", "move"): [(-0.10, True), (0.02, True), (-0.101, False), (0.021, False)],
             ("c", "fall_of_sigma"): [(0.151, True), (0.15, False), (-0.3, False), (None, None)],
             ("d", "move"): [(-0.02, True), (0.05, True), (-0.021, False), (0.051, False)],
             ("e", "move"): [(0.20, True), (-0.20, True), (0.201, False), (-0.201, False)],
             ("e", "sigma_over_S"): [(1.5, True), (1.49, False), (None, None)],
             ("f", "move"): [(0.03, True), (-0.03, True), (0.031, False), (-0.031, False)],
             ("g", "parallel_over_series"): [(0.95, True), (1.45, True), (0.94, False), (1.46, False), (None, None)],
             ("h", "move"): [(-0.12, True), (0.0, True), (-0.121, False), (0.001, False)],
             ("i", "median_higher_by"): [(0.05, True), (0.25, True), (0.049, False), (0.251, False)],
             ("i", "spread_ratio"): [(1.4, True), (1.39, False), (None, None)]}
    for (name, key), rows in cases.items():
        for value, holds in rows:
            assert after(name, key, value) is holds, (name, key, value)
    b = _copy.deepcopy(B)                      # a sensitivity that says why it is not computed
    b["item5"]["g"] = {"not_computed": "the archive names no connection"}
    e = _sc(A, b, C, D)
    assert e["P5g"]["holds"] is None and e["P5g"]["not_scored"] == "(g) is not computed: the archive names no connection"
    assert e["P5h"]["holds"] is True and e["P5f"]["holds"] is True
    assert s["P5c"]["statistics"] == {"move": -0.03, "fall_of_sigma": 0.25}
    assert s["P5e"]["statistics"] == {"sigma_over_S": 2.0, "move": 0.05, "median_share": 0.041}
    assert s["P5i"]["statistics"] == {"median_higher_by": 0.1204, "spread_ratio": 1.989}
    ok("the scorecard scores the nine sensitivities one by one, each by its own range")


def test_scorecard_scores_whose_uncertainty_propagation_is_from_part_cs_central_values():
    """P6, P6b, P6c and P7 from Part C's file at the central values: the delivered heat's share of the margin's
    variance above one half in both pairs; the probability of propagation 0.08 to 0.50 for the pair like
    M50_PT_Exp4 and 0.005 to 0.20 for the pair like M50_ST_Exp3; the rank correlation of mu_j with ln EX at least
    0.5 in both tests; the share left within 1 kJ 0.35 to 0.75 and 0.35 to 0.85. Catches: a share of exactly one
    half passed, the two pairs' ranges exchanged, one pair deciding for both, the interval's end scored in place
    of the value."""
    A, B, C, D = _sc_files()
    T, U = _AD_TESTS
    s = _sc(A, B, C, D)
    for k in ("P6", "P6b", "P6c", "P7"):
        assert s[k]["holds"] is True and sorted(s[k]["parts"]) == sorted([T, U]), (k, s[k])
    assert s["P6"]["statistics"][T] == 0.77 and s["P6"]["beside"]["intervals"][U] == [0.80 - 0.1, 0.80 + 0.1]

    def after(t, name, value, key):
        c = _copy.deepcopy(C)
        if name == "rank":
            c["dependence"][t]["rank_correlation"] = value
        else:
            c["pairs"][t]["statistics"][name]["value"] = value
        return _sc(A, B, c, D)[key]["holds"]

    assert after(T, "margin.D", 0.5, "P6") is False and after(U, "margin.D", 0.5, "P6") is False
    assert after(T, "margin.D", 0.501, "P6") is True and after(U, "margin.D", None, "P6") is None
    assert after(T, "P", 0.08, "P6b") is True and after(T, "P", 0.50, "P6b") is True
    assert after(T, "P", 0.079, "P6b") is False and after(T, "P", 0.51, "P6b") is False
    assert after(U, "P", 0.005, "P6b") is True and after(U, "P", 0.20, "P6b") is True
    assert after(U, "P", 0.004, "P6b") is False and after(U, "P", 0.21, "P6b") is False
    assert after(T, "rank", 0.5, "P6c") is True and after(T, "rank", 0.49, "P6c") is False
    assert after(U, "rank", 0.49, "P6c") is False and after(U, "rank", None, "P6c") is None
    assert after(T, "left.within_1_kJ", 0.35, "P7") is True and after(T, "left.within_1_kJ", 0.75, "P7") is True
    assert after(T, "left.within_1_kJ", 0.76, "P7") is False and after(T, "left.within_1_kJ", 0.34, "P7") is False
    assert after(U, "left.within_1_kJ", 0.85, "P7") is True and after(U, "left.within_1_kJ", 0.86, "P7") is False
    assert after(U, "left.within_1_kJ", 0.34, "P7") is False
    ok("the scorecard scores Part C's four predictions at the central values, pair by pair")


def test_scorecard_scores_the_cheap_models_four_statements_apart():
    """P8 from Part D's items 1 to 3, the four statements apart: (a) each model's threshold costs less than a
    twentieth of EX's in both tests; (b) the rank correlation with EX is at least 0.90 for E1c and 0.80 for E1 in
    both tests; (c) R has the largest first-order share of each cheap threshold in both tests; (d) at least
    three of the four gains are below 1. A statement is scored where its statistics are computed: where a test's
    samples beyond the pool are not all searched the shares are not there and (c) alone is not scored; where its
    pool is not, (b), (c) and (d) are not, and (a) is scored on the searches recorded. Where a zero occurs the
    shares' reading without the zeros stands beside (c), with the verdict it would give. Catches: a twentieth
    itself passed, E1's bar given to E1c, one model or one test deciding, (d) asking all four or passing on two,
    a gain of exactly 1 counted as below, a statistic that is not there scored, a statement that can be scored
    left unscored because another cannot."""
    A, B, C, D = _sc_files()
    T, U = _AD_TESTS
    s = _sc(A, B, C, D)
    for x in "abcd":
        assert s["P8" + x]["holds"] is True and len(s["P8" + x]["parts"]) == 4, (x, s["P8" + x])
    assert s["P8d"]["statistics"] == {"E1|" + T: 0.7, "E1|" + U: 0.7, "E1c|" + T: 0.7, "E1c|" + U: 0.7}
    assert s["P8d"]["beside"] == {"gains_below_one": 4}
    four = lambda v: {"E1|" + T: v, "E1|" + U: v, "E1c|" + T: v, "E1c|" + U: v}
    assert s["P8a"]["statistics"] == four(0.03)
    assert s["P8a"]["beside"] == {"nominal_share_of_EX": four(0.028), "searches": four(500)}

    def after(change, key):
        d = _copy.deepcopy(D)
        change(d)
        return _sc(A, B, C, d)[key]

    def put(item, m, t, *path):
        def change(d):
            x = d[item][m][t]
            for p in path[:-2]:
                x = x[p]
            x[path[-2]] = path[-1]
        return change

    assert after(put("item1", "E1", U, "share_of_EX", 0.05), "P8a")["holds"] is False
    assert after(put("item1", "E1c", T, "share_of_EX", 0.0499), "P8a")["holds"] is True
    assert after(put("item2", "E1c", U, "ranks", "with_EX", "rho", 0.89), "P8b")["holds"] is False
    assert after(put("item2", "E1", T, "ranks", "with_EX", "rho", 0.79), "P8b")["holds"] is False
    assert after(put("item2", "E1", T, "ranks", "with_EX", "rho", 0.89), "P8b")["holds"] is True
    assert after(put("item2", "E1c", T, "shares", "largest_first_order", "K"), "P8c")["parts"] == {
        "E1|" + T: True, "E1|" + U: True, "E1c|" + T: False, "E1c|" + U: True}
    assert after(put("item2", "E1", U, "shares", "largest_first_order", "C"), "P8c")["holds"] is False
    e = after(put("item2", "E1", T, "shares", "shares_without_the_zeros", {"first_order": [0.5, 0.3, 0.1]}), "P8c")
    assert e["holds"] is True and e["beside"]["without_the_zeros"] == {"E1|" + T: "K"}, e
    assert e["beside"]["holds_without_the_zeros"] is False
    assert "beside" not in s["P8c"]
    assert after(put("item3", "E1", T, "gain_q_optimal_150_0.05", 1.3), "P8d")["holds"] is True
    assert after(put("item3", "E1", T, "gain_q_optimal_150_0.05", 1.0), "P8d")["beside"] == {"gains_below_one": 3}

    def two(d):
        d["item3"]["E1"][T]["gain_q_optimal_150_0.05"] = 1.3
        d["item3"]["E1c"][U]["gain_q_optimal_150_0.05"] = 1.0
    e = after(two, "P8d")
    assert e["holds"] is False and e["beside"] == {"gains_below_one": 2} and e["parts"]["E1c|" + U] is False, e

    def beyond_the_pool(d):                    # the weak trigger's samples AK, AR and AC not all searched
        d["complete"] = False
        d["searches"].update(searches=4400, complete=False, fraction_without_a_bracket=None)
        for m in ("E1", "E1c"):
            d["item2"][m][U]["shares"] = None
            d["not_computed"]["%s|%s|shares" % (m, U)] = "the shares need all five samples"
    for x in "abd":
        assert after(beyond_the_pool, "P8" + x)["holds"] is True, x
    e = after(beyond_the_pool, "P8c")
    assert e["holds"] is None and "the shares need all five samples" in e["not_scored"], e
    assert e["parts"] == {"E1|" + T: True, "E1|" + U: None, "E1c|" + T: True, "E1c|" + U: None}

    def in_the_pool(d):                        # the weak trigger's pool not all searched
        beyond_the_pool(d)
        for m in ("E1", "E1c"):
            d["item2"][m][U]["ranks"] = None
            d["item3"][m][U] = None
            d["item1"][m][U]["cheap"]["searches"] = 120
            d["not_computed"]["%s|%s|pool" % (m, U)] = "a search of the pool is not recorded"
    e = after(in_the_pool, "P8a")              # a cost over a part of the pool is not the pool's: beside, unscored
    assert e["holds"] is None and "a search of the pool is not recorded" in e["not_scored"], e
    assert e["parts"] == {"E1|" + T: True, "E1|" + U: None, "E1c|" + T: True, "E1c|" + U: None}, e
    assert e["statistics"]["E1|" + U] == 0.03 and e["beside"]["searches"]["E1|" + U] == 120, e

    def a_part_of_the_pool_costs_more(d):      # what a part of the pool gives decides nothing, whichever way
        in_the_pool(d)
        d["item1"]["E1"][U]["share_of_EX"] = 0.2
    assert after(a_part_of_the_pool_costs_more, "P8a")["holds"] is None

    def the_whole_pool_costs_more(d):          # the strong trigger's pool is whole, and its cost decides
        in_the_pool(d)
        d["item1"]["E1"][T]["share_of_EX"] = 0.06
    assert after(the_whole_pool_costs_more, "P8a")["holds"] is False
    for x in "bd":
        e = after(in_the_pool, "P8" + x)
        assert e["holds"] is None and "a search of the pool is not recorded" in e["not_scored"], (x, e)
        assert e["parts"]["E1|" + T] is True and e["parts"]["E1c|" + U] is None

    def one_fails(d):                          # what is there already decides the statement
        in_the_pool(d)
        d["item2"]["E1"][T]["ranks"]["with_EX"]["rho"] = 0.5
        d["item2"]["E1c"][T]["shares"]["largest_first_order"] = "K"
        d["item3"]["E1"][T]["gain_q_optimal_150_0.05"] = 1.2
    assert after(one_fails, "P8b")["holds"] is False and after(one_fails, "P8c")["holds"] is False
    e = after(one_fails, "P8d")                # one above 1, one below and two not there: three may yet be below
    assert e["holds"] is None and e["beside"] == {"gains_below_one": 1}, e

    def two_fail(d):
        one_fails(d)
        d["item3"]["E1c"][T]["gain_q_optimal_150_0.05"] = 1.0
    assert after(two_fail, "P8d")["holds"] is False        # two at or above 1: three of the four cannot be below
    e = after(lambda d: d["item3"]["E1"].update({T: None}), "P8d")
    assert e["holds"] is True and e["beside"] == {"gains_below_one": 3}    # three below 1 decide it without the fourth
    ok("the scorecard scores the cheap models' four statements apart, and none where Part D is not complete")


def test_scorecard_scores_the_plans_against_brute_force_in_the_same_harness():
    """P9 from the plans' rows, each plan's error over brute force's at the same budget in this harness: (i) at
    50 core-hours no plan with a cheap model can be computed; (ii) at 100 none has an error below 0.90 of brute
    force's; (iii) at 200 the better plan with E1c lies between 0.80 and 1.10; (iv) both plans with E1, where
    they can be computed, are above brute force at 100 and at 200; all four must be true. Whether E1c's better
    plan at 200 falls below brute force is reported beside and not scored. Where this harness, given Stage 17's
    stream, does not repeat Stage 17's recorded brute force to the last digit, where either check of the harness
    is not made, or where a repetition is missing, P9 is not scored. Where the harness is Stage 17's to the last
    digit and brute force's errors on the two streams still differ by more than is allowed, the difference is
    the streams': P9 is scored, and the failure of the predictions' sentence is said beside it. Catches: (ii) failing a plan that only
    ties at 0.90, (iii) taking E1c's worse plan or E1's, (iv) passing a tie, the harness's failed check passed
    over, a plan with repetitions missing scored, the harness's inputs differing from Stage 17's passed over, a
    check that was not made taken as passed, (iii)'s upper end left out, a plan whose repetitions are not all there
    leaving undecided what another plan already fails, the harness's two checks reported one for the other."""
    A, B, C, D = _sc_files()
    s = _sc(A, B, C, D)["P9"]
    assert s["holds"] is True and s["parts"] == {"i": True, "ii": True, "iii": True, "iv": True}, s
    assert s["beside"] == {"E1c_better_plan_at_200_over_brute": 1.0, "E1c_better_plan_at_200": "E1c|all",
                           "below_brute_force": False}
    assert s["statistics"]["over_brute"]["200|E1c|half"] == 1.05 and s["statistics"]["rmse_J"]["100|brute"] == 225.0
    assert s["statistics"]["computable"]["50|E1|all"] is False and s["statistics"]["computable"]["200|E1|all"] is True
    assert s["statistics"]["brute_force_repeats_stage_17"] == {"to_the_last_digit_on_its_stream": True,
                                                               "within_the_repetitions_spread": True}

    def after(change):
        d = _copy.deepcopy(D)
        change(d["plans"])
        return _sc(A, B, C, d)["P9"]

    def row(key, **kw):
        return lambda p: p["rows"][key].update(kw)

    assert after(row("50|E1c|half", computable=True))["parts"]["i"] is False
    assert after(row("100|E1c|half", over_brute=0.90))["holds"] is True
    e = after(row("100|E1c|half", over_brute=0.89))
    assert e["holds"] is False and e["parts"] == {"i": True, "ii": False, "iii": True, "iv": True}, e
    assert after(row("100|E1|half", over_brute=0.95))["parts"] == {"i": True, "ii": True, "iii": True, "iv": False}
    assert after(row("100|E1|half", over_brute=1.0))["parts"]["iv"] is False
    assert after(row("200|E1|all", over_brute=0.99))["parts"]["iv"] is False
    e = after(row("200|E1c|half", over_brute=0.80))
    assert e["holds"] is True and e["beside"] == {"E1c_better_plan_at_200_over_brute": 0.80,
                                                  "E1c_better_plan_at_200": "E1c|half", "below_brute_force": True}
    assert after(row("200|E1c|half", over_brute=0.79))["parts"]["iii"] is False
    assert after(row("200|E1c|all", over_brute=1.10))["parts"]["iii"] is True          # the better one is 1.05
    both = lambda p: (p["rows"]["200|E1c|all"].update(over_brute=1.12), p["rows"]["200|E1c|half"].update(over_brute=1.11))
    assert after(both)["parts"]["iii"] is False
    assert after(row("200|E1|half", over_brute=0.5))["parts"]["iii"] is True           # E1's plan is not E1c's
    ends = lambda p: (p["rows"]["200|E1c|all"].update(over_brute=1.10), p["rows"]["200|E1c|half"].update(over_brute=1.15))
    assert after(ends)["parts"]["iii"] is True                                          # the range's upper end is in it
    e = after(lambda p: p["brute"].update(agrees=False))            # the harness is Stage 17's to the last digit:
    assert e["holds"] is True and "not_scored" not in e, e           # the streams' difference is scored, and said
    assert "strike" in e["beside"]["brute_force"] and "within the repetitions' spread" in e["beside"]["brute_force"], e
    assert e["beside"]["below_brute_force"] is False
    assert e["statistics"]["brute_force_repeats_stage_17"] == {"to_the_last_digit_on_its_stream": True,
                                                               "within_the_repetitions_spread": False}
    assert "brute_force" not in _sc(A, B, C, D)["P9"]["beside"]
    e = after(lambda p: p.pop("brute"))                             # the comparison of errors not made
    assert e["holds"] is None and "not made" in e["not_scored"], e
    e = after(lambda p: (p["brute"].update(agrees=False), p["brute_exact"].update(agrees=False)))
    assert e["holds"] is None and "to the last digit" in e["not_scored"], e
    e = after(lambda p: p["brute_exact"].update(agrees=False))      # the harness's inputs are not Stage 17's
    assert e["holds"] is None and "to the last digit" in e["not_scored"] and "gate" in e["not_scored"], e
    assert e["parts"] == {"i": True, "ii": None, "iii": None, "iv": None}
    e = after(lambda p: p.pop("brute_exact"))                       # the check not made is not a check passed
    assert e["holds"] is None and "not made" in e["not_scored"], e

    def missing(p):
        p["rows"]["200|E1c|all"].pop("over_brute")
        p["rows"]["200|E1c|all"]["repetitions_missing"] = 4
    e = after(missing)
    assert e["holds"] is None and e["parts"]["iii"] is None and "iii" in e["not_scored"], e

    def missing_and_below(p):                  # the better plan is at or below the one error that is there
        missing(p)
        p["rows"]["200|E1c|half"]["over_brute"] = 0.79
    e = after(missing_and_below)
    assert e["holds"] is False and e["parts"]["iii"] is False and "not_scored" not in e, e

    def missing_and_failing(p):                # a plan that already fails decides (ii) without the one not there
        p["rows"]["100|E1c|half"].pop("over_brute")
        p["rows"]["100|E1c|half"]["repetitions_missing"] = 4
        p["rows"]["100|E1|half"]["over_brute"] = 0.85
    e = after(missing_and_failing)
    assert e["holds"] is False and e["parts"]["ii"] is False and e["parts"]["iv"] is False, e
    d = _copy.deepcopy(D)
    d["plans"] = None
    e = _sc(A, B, C, d)["P9"]
    assert e["holds"] is None and "plans" in e["not_scored"], e
    d = _copy.deepcopy(D)                      # the plans need the strong trigger's pool alone: where they are made
    d["complete"] = False                      # P9 is scored though Part D is not complete
    d["searches"].update(searches=3100, complete=False, fraction_without_a_bracket=None)
    assert _sc(A, B, C, d)["P9"]["holds"] is True
    e = after(lambda p: (p["brute_exact"].update(agrees=False), p["rows"]["50|E1|half"].update(computable=True)))
    assert e["holds"] is False and e["parts"] == {"i": False, "ii": None, "iii": None, "iv": None}, e
    ok("the scorecard scores the plans against brute force in the same harness, and not where the harness is not Stage 17's")


def test_scorecard_counts_the_searches_that_ended_without_what_they_were_made_for():
    """P10's five counts: no search fails, in Part A or in Part D; at most 1 % of Part A's searches end without a
    threshold's bracket; at most 5 % of the propagated tests' searches without a need's bracket; at most two
    joint draws contradict a test; at most 1 % of Part D's 5,000 searches end without a bracket. All five must
    be as stated; where Part D is not complete its fraction is not there and P10 is not scored. Catches: Part D's
    failed searches left out of the first count, a third contradicted draw passed, a fraction's end left out,
    P10 scored without Part D, the first count passed where Part D's searches are not all recorded, contradicted
    draws that are not listed counted as none, the two parts' failed searches reported one for the other."""
    A, B, C, D = _sc_files()
    s = _sc(A, B, C, D)["P10"]
    assert s["holds"] is True and sorted(s["parts"]) == ["contradicted_draws", "no_search_fails", "part_a_needs",
                                                         "part_a_thresholds", "part_d"], s
    assert s["statistics"]["failed"] == {"part_a": 0, "part_d": 0} and s["statistics"]["contradicted_draws"] == 0

    def after(a=None, b=None, d=None):
        a2, b2, d2 = _copy.deepcopy(A), _copy.deepcopy(B), _copy.deepcopy(D)
        a2["p10"].update(a or {})
        b2["item1"].update(b or {})
        d2["searches"].update(d or {})
        return _sc(a2, b2, C, d2)["P10"]

    assert after(a={"failed": 1})["parts"]["no_search_fails"] is False
    assert after(d={"failed": 1})["parts"]["no_search_fails"] is False
    assert after(a={"failed": 1})["statistics"]["failed"] == {"part_a": 1, "part_d": 0}
    assert after(d={"failed": 2})["statistics"]["failed"] == {"part_a": 0, "part_d": 2}
    assert after(a={"fraction_without_a_thresholds_bracket": 0.0101})["parts"]["part_a_thresholds"] is False
    assert after(a={"fraction_without_a_needs_bracket": 0.0501})["parts"]["part_a_needs"] is False
    two = [{"i": 3, "tests": ["x"]}, {"i": 9, "tests": ["y"]}]
    assert after(b={"contradicted": two})["holds"] is True
    assert after(b={"contradicted": two + [{"i": 11, "tests": ["x"]}]})["parts"]["contradicted_draws"] is False
    assert after(d={"fraction_without_a_bracket": 0.0101})["parts"]["part_d"] is False
    e = after(d={"fraction_without_a_bracket": None, "complete": False, "searches": 4000})
    assert e["holds"] is None and e["parts"]["part_d"] is None and "part_d" in e["not_scored"], e
    assert e["parts"]["no_search_fails"] is None and "no_search_fails" in e["not_scored"], e
    e = after(d={"failed": 1, "fraction_without_a_bracket": None, "complete": False, "searches": 4000})
    assert e["holds"] is False and e["parts"]["no_search_fails"] is False, e       # a failed search decides it
    e = after(b={"contradicted": None})        # draws that are not listed are not counted as none
    assert e["holds"] is None and e["parts"]["contradicted_draws"] is None, e
    ok("the scorecard counts P10's five kinds of ending and leaves it unscored without the whole of Part D")


def test_scorecard_says_which_file_is_not_made_and_scores_what_the_others_allow():
    """A prediction whose part's file is not made is not scored and says which file; the others are scored as
    ever. Catches: a missing file read as a failure, a missing file stopping the whole scorecard, the reason
    naming another part, one of P10's counts giving another file's reason or none."""
    A, B, C, D = _sc_files()
    s = _sc(A, None, None, None)
    assert s["P2"]["holds"] is True
    for k in ("P1", "P1b", "P1c", "P3", "P4", "P5a", "P5i", "P11"):
        assert s[k]["holds"] is None and s[k]["not_scored"] == "Part B's file is not made", (k, s[k])
    for k in ("P6", "P6b", "P6c", "P7"):
        assert s[k]["holds"] is None and s[k]["not_scored"] == "Part C's file is not made", (k, s[k])
    for k in ("P8a", "P8b", "P8c", "P8d", "P9"):
        assert s[k]["holds"] is None and s[k]["not_scored"] == "Part D's file is not made", (k, s[k])
    assert s["P10"]["holds"] is None and s["P10"]["parts"]["part_a_thresholds"] is True
    assert set(s["P10"]["not_scored"].split("; ")) == {"Part B's file is not made", "Part D's file is not made"}
    s = _sc(None, B, C, D)
    assert s["P2"]["holds"] is None and s["P2"]["not_scored"] == "Part A's file is not made" and s["P1"]["holds"] is True
    assert s["P10"]["holds"] is None and s["P10"]["not_scored"] == "Part A's file is not made", s["P10"]
    assert s["joint_draws"] == {"asked": None, "kept": None, "with_an_estimate": 97}
    keys = ["P1", "P1b", "P1c", "P2", "P3", "P4"] + ["P5" + x for x in "abcdefghi"] + [
        "P6", "P6b", "P6c", "P7", "P8a", "P8b", "P8c", "P8d", "P9", "P10", "P11"]
    assert [k for k in s if k.startswith("P")] == keys
    assert len(keys) == 26
    assert s["counts"] == {"scored": 24, "hold": 24, "do_not_hold": 0, "not_scored": 2}, s["counts"]
    a = _copy.deepcopy(A)
    a["p10"]["failed"] = 1                     # a failed search decides P10 whatever else is not there
    s = _sc(a, None, None, None)
    assert s["P10"]["holds"] is False and s["P10"]["parts"]["no_search_fails"] is False
    assert s["counts"] == {"scored": 2, "hold": 1, "do_not_hold": 1, "not_scored": 24}, s["counts"]
    ok("the scorecard leaves unscored, with the file's name, what a file not yet made would decide")



# ------------------------------------------------------------------------------------------------ the files' writers
def test_analysis_samples_of_part_c_are_stage_17s_five_of_ex_as_the_pair_takes_them():
    """Catches: E2 handed to Part C where EX belongs; a zero entered as not a number or an above as a number; a
    failed search entered as a value; a sample left out or one test's samples given to the other; a search of
    Stage 17 that is not recorded passed over in silence."""
    import stage18_analysis as AN
    P = _ad_part17(n=4)
    T, U = _AD_TESTS
    P[T]["samples"]["AK"]["EX_status"][1] = "zero"
    P[T]["samples"]["AK"]["EX"][1] = 123.0
    P[T]["samples"]["AR"]["EX_status"][2] = "above"
    P[T]["samples"]["AR"]["EX"][2] = float("nan")
    P[U]["samples"]["B"]["EX_status"][0] = "failed"
    S = AN.samples_c(P)
    assert list(S) == [T, U] and all(list(S[t]) == list(_AD_SAMPLES) for t in S)
    for t in (T, U):
        for s in _AD_SAMPLES:
            want = np.array(P[t]["samples"][s]["EX"], dtype=float)
            if (t, s) == (T, "AK"):
                want[1] = 0.0
            if (t, s) == (T, "AR"):
                want[2] = np.inf
            if (t, s) == (U, "B"):
                want[0] = np.nan
            assert np.array_equal(S[t][s], want, equal_nan=True), (t, s)
    assert not np.array_equal(S[T]["A"], P[T]["samples"]["A"]["E2"])
    P[U]["samples"]["AC"]["EX_status"][3] = None
    try:
        AN.samples_c(P)
        raise AssertionError("a search of Stage 17 that is not recorded was passed over")
    except RuntimeError as e:
        assert "AC" in str(e) and U in str(e)
    ok("the samples of Part C are Stage 17's five of EX: a zero 0 J, an above infinite, a failed search not a number")


def test_registry_rows_are_the_predictions_own_words_with_the_scorecards_verdicts():
    """Catches: a statement or an expectation that is not the predictions' own words; a row's verdict taken from
    another prediction's entry; a prediction not scored given a verdict, or a failed one called held; a failed
    prediction called foreseen; the columns not the registry's; a row left out or out of order; a source that names
    another line."""
    import csv as _csv
    import stage18_analysis as AN
    lines = open(os.path.join(os.path.dirname(HERE), "predictions_stage18.md")).read().split("\n")
    card = _sc(*_sc_files())
    rows = AN.registry_rows(card, lines)
    header = next(_csv.reader(open(os.path.join(os.path.dirname(HERE), "results", "stage17_registry_rows.csv"))))
    assert list(AN.REGISTRY_COLUMNS) == header
    assert all(list(r) == header for r in rows)
    labels = [r["prediction"] for r in rows]
    assert labels == (["P1", "P1b", "P1c", "P2", "P3", "P4"] + ["P5(%s)" % x for x in "abcdefghi"]
                      + ["P6", "P6b", "P6c", "P7"] + ["P8(%s)" % x for x in "abcd"] + ["P9", "P10", "P11"])
    assert len(rows) == 26 == sum(1 for k in card if k.startswith("P"))
    assert all(r["stage"] == "18" and r["verdict"] == "held" and r["foreseen"] == "" and r["foreseen_basis"] == ""
               and r["in_table_s2"] == "no" and r["expectation_in_table_s2"] == ""
               and r["not_listed_because"] == "Stage 18 was made after the manuscript, and neither document reports it"
               for r in rows)
    by = {r["prediction"]: r for r in rows}
    for r in rows:                                   # every statement is the words of the line its source names
        name, n = r["source"].split(":")
        assert name == "predictions_stage18.md"
        line = lines[int(n) - 1]
        assert line.startswith(r["prediction"].split("(")[0].rstrip("bc") + ". "), r["prediction"]
    assert by["P1"]["source"] == "predictions_stage18.md:54" and by["P11"]["source"] == "predictions_stage18.md:74"
    assert by["P5(c)"]["source"] == "predictions_stage18.md:62"
    assert by["P5(c)"]["statement"] == ("The median under the registered sensitivities. (c) The two weak triggers left "
                                        "out: it moves by -10 to +2 % (expected -3 %), and the spread falls by more "
                                        "than 15 % (expected to about 0.20).")
    assert by["P5(c)"]["expectation"] == "expected -3 %; expected to about 0.20"
    assert by["P1c"]["statement"] == ("the nonparametric median over the joint draws lies within a factor of 0.85 to "
                                      "1.20 of M.")
    assert by["P1c"]["expectation"] == "none recorded"
    assert by["P3"]["statement"] == ("Leave-one-out does not beat one probability for every test by more than 0.1 in "
                                     "the mean log score.")
    assert by["P8(d)"]["statement"].startswith("Each cheap model of Part D. (d) The gain of the optimal proposal")
    assert by["P8(b)"]["expectation"] == "correlations near 0.97 (E1c) and 0.90 (E1)"
    assert by["P10"]["expectation"] == "none of any kind"
    # the verdicts are each prediction's own
    card2 = _copy.deepcopy(card)
    card2["P5c"]["holds"] = False
    card2["P9"]["holds"] = None
    card2["P8b"]["holds"] = False
    by2 = {r["prediction"]: r for r in AN.registry_rows(card2, lines)}
    assert (by2["P5(c)"]["verdict"], by2["P5(c)"]["foreseen"]) == ("failed", "no")
    assert (by2["P8(b)"]["verdict"], by2["P8(b)"]["foreseen"]) == ("failed", "no")
    assert (by2["P9"]["verdict"], by2["P9"]["foreseen"]) == ("not scored", "")
    assert all(r["verdict"] == "held" and r["foreseen"] == "" for p, r in by2.items()
               if p not in ("P5(c)", "P8(b)", "P9"))
    # words that are not the file's are refused
    other = list(lines)
    other[61] = other[61].replace("it moves by -10 to +2 %", "it moves by -12 to +2 %")
    try:
        AN.registry_rows(card, other)
        raise AssertionError("a statement that is not the predictions' own words was written")
    except RuntimeError as e:
        assert "P5(c)" in str(e)
    other = list(lines)
    other[53] = other[53].replace("M about 5.5 kJ", "M about 5.6 kJ")
    try:
        AN.registry_rows(card, other)
        raise AssertionError("an expectation that is not the predictions' own words was written")
    except RuntimeError as e:
        assert str(e).startswith("P1: ") and "M about 5.5 kJ" in str(e), e
    del card2["P7"]
    try:
        AN.registry_rows(card2, lines)
        raise AssertionError("a prediction without an entry in the scorecard was given a row")
    except RuntimeError as e:
        assert "P7" in str(e)
    ok("the registry's rows are the predictions' own words, line by line, with the scorecard's verdicts")


# ------------------------------------------------------------------------------------------------ the parts' files
def _reh_listing(d):
    """Every file under a directory with its size and the time it was last changed."""
    out = {}
    for root, _, names in os.walk(d):
        for n in names:
            p = os.path.join(root, n)
            st = os.stat(p)
            out[os.path.relpath(p, d)] = (st.st_size, st.st_mtime_ns)
    return out


def _reh_scaled(rec, f):
    """A search's record with the energies of its threshold and of its need multiplied by f."""
    out = _copy.deepcopy(rec)
    for part in ("threshold", "need"):
        if out[part] is not None:
            for k in ("lo_J", "hi_J", "E_J"):
                if out[part].get(k) is not None:
                    out[part][k] = out[part][k] * f
    return out


def _reh_lines(path, lines):
    with open(path, "w") as fh:
        for r in lines:
            fh.write(json.dumps(SA17._jsonable(r)) + "\n")


def _reh_part_a(res, F, whole=4, more=5):
    """Made-up laptop records of Part A under res: the sixteen searches of `whole` joint draws and `more` of the
    next, each the nominal draw's record of its test at the design's draw with its energies raised by 4 % a joint
    draw and a little more from test to test; one run a search, 5.5 h on the laptop, each ending a minute after
    the one before; and a table of ignition temperatures for the hundred joint draws asked for. Returns the search
    lines, the run lines and the table."""
    import stage18_analysis as AN
    d = os.path.join(res, "stage18_runs", "parta")
    os.makedirs(d)
    lines, runs = [], []
    for u in range(16 * whole + more):
        i, k = divmod(u, 16)
        t = AN.ORDER[k]
        when = "2026-12-13T%02d:%02d:00Z" % divmod(u, 60)
        rec = _reh_scaled(F["nominal"][t], 1.0 + 0.04 * i + 0.003 * ((k * (i + 1)) % 5))
        rec.update(i=i, draw=RUN.draw_of(F["design"], i, t), finished_utc=when, runs=[])
        lines.append(rec)
        runs.append({"label": "partA_%d" % i, "test": t, "machine": {"host": "LAPTOP-L491N5O5"},
                     "out": {"wall_s": 5.5 * 3600.0}, "finished_utc": when})
    for w in (1, 2):
        _reh_lines(os.path.join(d, "srch_w%d.jsonl" % w), lines[w - 1::2])
        _reh_lines(os.path.join(d, "runs_w%d.jsonl" % w), runs[w - 1::2])
    tign = {"rows": [{"i": i, "kin": list(x["kin"]), "T_ign_C": 180.0 + 0.5 * ((7 * i) % 13)}
                     for i, x in enumerate(F["design"]["draws"][:100])]}
    with open(os.path.join(res, "stage18_tign.json"), "w") as fh:
        json.dump(tign, fh)
    return lines, runs, tign


def _reh_refused(call, said):
    try:
        call()
    except RuntimeError as e:
        assert said in str(e), e
    else:
        raise AssertionError("not refused: " + said)


def test_files_rehearsal_of_parts_a_to_c_and_the_scorecard_on_made_up_laptop_records():
    """The commands that write Part A's, Part B's and Part C's files, the scorecard and the registry's rows, run in
    their order on made-up laptop records in a directory of their own: the sixty-four searches of four joint draws
    and five of a fifth, the laptop's hours passing the limit of 200 inside the fourth. What does not come from
    the laptop (the design, the hundred joint draws asked for, the archive's table, Part A0's searches at the
    nominal draw, Stage 17's records) is the repository's. Each file is what its part's function gives on what the
    directory holds: Part A's keeps three joint draws; Part B's is over those three, with the laptop's table of
    ignition temperatures and the nominal draw's ratios; Part C's takes its central values and its replicates
    from Part B's file and is refused without it; the scorecard scores what the three files allow and says that
    Part D's is not made; the registry's rows carry the scorecard's verdicts. Nothing in the repository's results
    is written or changed. Catches: the limit not applied to the laptop's runs, a file read from or written to
    the repository's results, the joint draws asked for not the registered hundred, a joint draw's searches taken
    for the nominal draw's, the table of ignition temperatures not read, Part B made over joint draws that were
    not kept, Part C made from other central values than those of Part B's file, one part's file passed to the
    scorecard as another's, the registry's rows written from another scorecard than the file's, Part C made
    from a Part B's file that holds no estimate."""
    import csv as _csv
    import shutil
    import stage18_analysis as AN
    before = _reh_listing(RES_DIR)
    res, empty = tempfile.mkdtemp(), tempfile.mkdtemp()
    load = lambda name: json.load(open(os.path.join(res, name)))
    try:
        F = AN.fixed()
        assert F["n"] == 100 and len(F["design"]["draws"]) == 250 and list(F["nominal"]) == AN.ORDER
        assert all(F["nominal"][t]["i"] == "nominal" and F["nominal"][t]["test"] == t for t in AN.ORDER)
        assert sorted(F["archive"]) == sorted(AN.ORDER)
        lines, runs, tign = _reh_part_a(res, F)
        # Part A: three joint draws are kept, the fourth ending after the run that passed the limit
        a = AN.file_a(res)
        A = load("stage18_partA.json")
        direct, D = AN.part_a(lines, runs, F["design"], 100, F["archive"], F["nominal"])
        assert _ad_same(A, direct) and _ad_same(A, a)
        assert (A["asked_n"], A["kept_n"], A["searches_recorded"], A["searches_beyond_the_kept"]) == (100, 3, 69, 21)
        assert A["count"]["limit_h"] == 200.0 and A["count"]["passed_at"] == "2026-12-13T00:50:00Z", A["count"]
        assert A["count"]["complete"] == [0, 1, 2, 3] and A["item1"]["draws"] == 3 and len(D) == 3
        # Part B: over the kept draws, with the laptop's table and the nominal draw's ratios
        b = AN.file_b(res, workers=3, n_replicates=40)
        B = load("stage18_partB.json")
        assert _ad_same(B, b) and B["n"] == 3 and B["tests"] == AN.ORDER and [d["i"] for d in B["draws"]] == [0, 1, 2]
        assert all(B["draws"][i]["EX_J"][t] == PB.threshold_J(D[i][t]) for i in range(3) for t in AN.ORDER)
        assert _ad_same(B["ratios"], PA.item2(F["archive"], F["nominal"], AN.ORDER))
        assert _ad_same(B["item5"]["i"], PB.sensitivity_i(F["archive"], F["nominal"], AN.ORDER))
        assert _ad_same(B["item1"], PB.item1(B["draws"])) and B["item1"]["with_an_estimate"] == 3
        i4 = AN.item4(B["draws"], AN.inputs_of(F["design"], 3, tign))
        i4["ignition_temperature"] = "the laptop's table"
        assert _ad_same(B["item4"], i4) and isinstance(B["item4"]["moves"]["T_ign_C"], float), B["item4"]
        assert len(B["replicates"]["mu"]) == 40 == len(B["replicates"]["sigma"])
        # Part C: from Part B's file and Stage 17's five samples of each of its two tests
        c = AN.file_c(res)
        C = load("stage18_partC.json")
        mu, sg = B["item1"]["mu_star"], B["item1"]["sigma_star"]
        part17 = {t: SA17.load_part_a(t) for t in _AD_TESTS}
        assert _ad_same(C, c) and (C["mu_star"], C["sigma_star"]) == (mu, sg)
        assert _ad_same(C["pairs"], AN.part_c(AN.samples_c(part17), mu, sg, B["replicates"]))
        assert _ad_same(C["dependence"], AN.dependence(B["draws"], list(_AD_TESTS)))
        assert all(C["pairs"][t]["replicates"] == 40 and C["pairs"][t]["rows"] == 250 for t in _AD_TESTS)
        # the scorecard, and the registry's rows from it
        s = AN.file_scorecard(res)
        S = load("stage18_scorecard.json")
        assert _ad_same(S, s) and _ad_same(S, AN.scorecard(A, B, C, None))
        assert S["joint_draws"] == {"asked": 100, "kept": 3, "with_an_estimate": 3}
        assert S["P8a"]["not_scored"] == "Part D's file is not made" == S["P9"]["not_scored"]
        assert all(S[k]["holds"] is not None for k in ("P1", "P2", "P3", "P6", "P6c", "P7", "P11")), S["counts"]
        rows = list(_csv.DictReader(open(os.path.join(res, "stage18_registry_rows.csv"), newline="")))
        assert len(rows) == 26 and list(rows[0]) == list(AN.REGISTRY_COLUMNS)
        assert rows == AN.registry_rows(S, open(AN.PREDICTIONS).read().split("\n"))
        assert sorted(os.listdir(res)) == ["stage18_partA.json", "stage18_partB.json", "stage18_partC.json",
                                           "stage18_registry_rows.csv", "stage18_runs", "stage18_scorecard.json",
                                           "stage18_tign.json"]
        # where the laptop has sent nothing: Part A's file says so, and Parts B and C are refused
        a0 = AN.file_a(empty)
        assert a0["kept_n"] == 0 and a0["searches_recorded"] == 0 and a0["item1"] is None
        assert os.listdir(empty) == ["stage18_partA.json"]
        _reh_refused(lambda: AN.file_b(empty), "no joint draw")
        _reh_refused(lambda: AN.file_c(empty), "Part B's file is not made")
        assert os.listdir(empty) == ["stage18_partA.json"]
        with open(os.path.join(empty, "stage18_partB.json"), "w") as fh:      # a Part B's file without an estimate
            json.dump(dict(B, replicates=None), fh)
        _reh_refused(lambda: AN.file_c(empty), "has an estimate")
        assert sorted(os.listdir(empty)) == ["stage18_partA.json", "stage18_partB.json"]
        assert _reh_listing(RES_DIR) == before
    finally:
        shutil.rmtree(res)
        shutil.rmtree(empty)
    ok("the files of Parts A to C, the scorecard and the registry's rows are made in order from the laptop's records")


def _reh_part_d(res, part17, thr17):
    """Made-up laptop records of Part D under res: a search of each cheap model at each of Stage 17's 2,500 units,
    every one a bracket, E1 at 0.8 of the unit's EX and E1c at 0.95 of it with noise (of 6,000 J where EX has no
    bracket), each with one run on the laptop, of 12 s for E1 and 10 s for E1c, under the key of Stage 17's search
    of the same draw. Returns the search lines and the run lines."""
    d = os.path.join(res, "stage18_runs", "partd")
    os.makedirs(d)
    rng = np.random.default_rng(11)
    L, R = [], []
    for m, f, sd, wall in (("E1", 0.8, 300.0, 12.0), ("E1c", 0.95, 80.0, 10.0)):
        for t in _AD_TESTS:
            for s in _AD_SAMPLES:
                S = part17[t]["samples"][s]
                for i in range(part17[t]["n"]):
                    ex = float(S["EX"][i]) if S["EX_status"][i] == "bracket" else 6000.0
                    E = f * ex + float(rng.normal(0.0, sd))
                    key = thr17[("section", t, s, i)]["draw_key"]
                    L.append({"model": m, "test": t, "sample": s, "i": i, "draw": S["draws"][i], "draw_key": key,
                              "status": "bracket", "E_J": E, "lo_J": E - 10.0, "hi_J": E + 10.0, "n_runs": 1})
                    R.append(_ad_run(m, t, key, wall))
    for w in (1, 2):
        _reh_lines(os.path.join(d, "srch_w%d.jsonl" % w), L[w - 1::2])
        _reh_lines(os.path.join(d, "runs_w%d.jsonl" % w), R[w - 1::2])
    return L, R


def test_files_rehearsal_of_part_d_its_plans_and_the_scorecard_on_made_up_laptop_records():
    """The commands that write Part D's file, run the plans, write the plans' file and the scorecard, in their
    order on made-up laptop records in a directory of their own: a search of each cheap model at each of Stage
    17's 2,500 units. Part D's file is `part_d` on the directory's lines with Stage 17's own records, run logs,
    E3 and population beside them. The plans' worker records brute force without Part D's file and a plan with a
    cheap model only with it, by the relation that file holds; the plans' file gives each plan's row from what is
    recorded, the comparison of brute force's errors with Stage 17's once its six hundred repetitions are there,
    and the exact check; the scorecard reads the plans beside Part D's file. (The cheap plans' repetitions are made
    up here, a real one taking half a minute: of one, what the worker hands to it is read.) Nothing in the repository's results is written
    or changed. Catches: Part D's lines or run logs read from the repository's results, EX's cost taken from the
    cheap models' logs, the plans' population not Stage 17's, a plan with a cheap model run by another relation
    than the file's, the plans' counts not those of Part D's file, brute force compared before all its repetitions
    are there, the plans left out of the scorecard, a plan with a cheap model run without its relation."""
    import shutil
    import stage18_analysis as AN
    before = _reh_listing(RES_DIR)
    res, empty = tempfile.mkdtemp(), tempfile.mkdtemp()
    load = lambda name: json.load(open(os.path.join(res, name)))
    T = _AD_TESTS[0]
    try:
        part17 = {t: SA17.load_part_a(t) for t in _AD_TESTS}
        thr17 = RUN17.thresholds("a")
        L, R = _reh_part_d(res, part17, thr17)
        small = dict(n_reps=4, sizes=(150,), n_boot=20)
        d = AN.file_d(res, **small)
        D = load("stage18_partD.json")
        c3 = SA17.part_c_inputs(2 * part17[T]["n"])
        X = PB17.alg2_population()[0]
        sec17 = AN.search_seconds(RUN17.read_lines(os.path.join(RUN17.RUNS, "parta", "runs_w*.jsonl")), RUN.HOSTS)
        direct = AN.part_d(AN.cheap_thresholds(L, part17), AN.search_seconds(R, RUN.HOSTS), part17, thr17, sec17,
                           c3["E3"], c3["E3_status"], RUN17.units("C150"), AN.nominal_costs(), X.size, **small)
        assert _ad_same(D, direct) and _ad_same(D, d)
        assert D["complete"] is True and D["searches"]["searches"] == 5000 == D["searches"]["searches_expected"]
        assert D["item4"]["population"] == 50000 == X.size and D["not_computed"] == {}
        assert abs(D["item1"]["E1"][T]["cheap"]["mean_s"] - 12.0 / 1.40) < 1e-9, D["item1"]["E1"][T]
        # the plans: brute force needs no relation, a plan with a cheap model takes its own from Part D's file
        pd = os.path.join(res, "stage18_runs", "partd_plans")
        made = AN.plans_run(res, only="brute")
        assert len(made) == 600 and {p for _, p, _ in made} == {"brute"} and os.listdir(pd) == ["w1.jsonl"]
        assert AN.plans_run(res, only="brute") == []
        counts = AN.plan_counts(AN.nominal_costs(), X.size)
        rel = C17X._load_rel()[1]
        # a plan with a cheap model: what the worker hands its repetition is recorded in the repetition's place,
        # which takes half a minute on this population (the worker's own test makes real ones on a small one)
        real, seen = AN.one_d, []

        def handed(plan, *a, **k):
            if plan == "brute":
                return real(plan, *a, **k)
            seen.append((plan,) + a + (k,))
            return {"estimate_J": 5100.0, "target_J": 5000.0, "converged": True}
        AN.one_d = handed
        try:
            assert AN.plans_run(res, worker=2, of=400, only="E1c|half") == [(100, "E1c|half", 1)]
        finally:
            AN.one_d = real
        (plan, X1, rel1, relc1, c1, b1, k1, kw1), = seen
        assert (plan, b1, k1, kw1) == ("E1c|half", 100, 1, {}) and np.array_equal(X1, X)
        assert _ad_same(rel1, rel) and _ad_same(relc1, D["item4"]["relations"])
        assert relc1["E1c"]["draws"] == 500 and _ad_same(c1, counts[100]["E1c|half"])
        rec = AN.plans_recorded(pd)[(100, "E1c|half", 1)]
        assert (rec["estimate_J"], rec["target_J"], rec["worker"]) == (5100.0, 5000.0, 2)
        # the plans' file: the rows of what is recorded, brute force against Stage 17's, the exact check
        p = AN.file_plans(res)
        P = load("stage18_partD_plans.json")
        done, done17 = AN.plans_recorded(pd), C17X._recorded()
        assert _ad_same(P, p) and P["repetitions_recorded"] == 601 and P["population"] == 50000
        assert _ad_same(P["counts"], counts) and _ad_same(P["counts"], D["item4"]["counts"])
        assert _ad_same(P["rows"], AN.plan_rows(done, counts))
        assert P["rows"]["100|E1c|half"]["repetitions_missing"] == 199 and "rmse_J" in P["rows"]["200|brute"]
        assert _ad_same(P["brute"], AN.brute_agreement(done, done17)) and P["brute"]["allowed_standard_errors"] == 2.4
        assert _ad_same(P["brute_exact"], AN.brute_exact(X, rel, counts, done17)) and P["brute_exact"]["repetitions"] == 600
        # every repetition of every plan that can be computed, those of the cheap plans made up
        rng = np.random.default_rng(5)
        units = AN.plan_units(counts)
        _reh_lines(os.path.join(pd, "w9.jsonl"),
                   [{"budget_h": b, "plan": plan, "k": k, "estimate_J": 5000.0 + float(rng.normal(0.0, 250.0)),
                     "target_J": 5000.0, "converged": True} for b, plan, k in units if plan != "brute"])
        AN.file_plans(res)
        P = load("stage18_partD_plans.json")
        assert P["repetitions_recorded"] == len(units) and len(units) == 200 * sum(
            1 for r in P["rows"].values() if r["computable"])
        assert all("over_brute" in r for r in P["rows"].values() if r["computable"]), P["rows"]
        s = AN.file_scorecard(res)
        S = load("stage18_scorecard.json")
        assert _ad_same(S, s) and _ad_same(S, AN.scorecard(None, None, None, dict(D, plans=P)))
        assert S["P9"]["statistics"]["over_brute"] == {k: r["over_brute"] for k, r in P["rows"].items()
                                                         if "over_brute" in r} != {}
        assert S["P1"]["not_scored"] == "Part B's file is not made" and S["P8b"]["holds"] is not None
        assert S["part_d_complete"] is True
        # where there is no Part D's file: brute force's plans' file is made, a plan with a cheap model is refused
        _reh_refused(lambda: AN.plans_run(empty, only="E1c|half"), "Part D's file")
        assert AN.file_plans(empty)["brute"] is None and os.listdir(empty) == ["stage18_partD_plans.json"]
        os.makedirs(os.path.join(empty, "stage18_runs", "partd_plans"))      # one repetition of brute force is not all
        _reh_lines(os.path.join(empty, "stage18_runs", "partd_plans", "w1.jsonl"), [AN.plans_recorded(pd)[(50, "brute", 0)]])
        p1 = AN.file_plans(empty)
        assert p1["brute"] is None and p1["repetitions_recorded"] == 1, p1["repetitions_recorded"]
        # a Part D's file whose counts are not those this harness makes is refused
        with open(os.path.join(empty, "stage18_partD.json"), "w") as fh:
            json.dump(dict(D, item4=dict(D["item4"], counts=SA17._jsonable(AN.plan_counts(AN.nominal_costs(), 40000)))), fh)
        _reh_refused(lambda: AN.file_plans(empty), "counts")
        _reh_refused(lambda: AN.plans_run(empty, only="brute"), "counts")
        with open(os.path.join(empty, "stage18_partD.json"), "w") as fh:      # a file without a model's relation
            json.dump(dict(D, item4=dict(D["item4"], relations=dict(D["item4"]["relations"], E1c=None))), fh)
        _reh_refused(lambda: AN.plans_run(empty, worker=2, of=400, only="E1c|half"), "no relation of E1c")
        assert _reh_listing(RES_DIR) == before
    finally:
        shutil.rmtree(res)
        shutil.rmtree(empty)
    ok("the files of Part D, its plans and the scorecard are made in order from the laptop's records")


# ------------------------------------------------------------------------------------- V4: the independent read of Parts A to D
# src/stage18_recheck.py `parts`: every registered number and verdict made again from the run records by code separate
# from the code that made them (the brief; D228). Its tests were written before its code, in scratch, and are moved
# here with their names prefixed; the helpers of each of the seven groups carry the group's number.
import contextlib                          # noqa: E402
import copy                                # noqa: E402
import csv                                 # noqa: E402
import shutil                              # noqa: E402
import stage18_recheck as RK               # noqa: E402

# --- V4's independent read, its tests 1 of 7 (written before the code they test, in scratch; moved here unchanged but for names)

RK1_INF = math.inf
RK1_CHI2_95 = 3.841458820694124
RK1_CHI2_90 = 2.705543454095404


def _rk1_thr(status, lo=None, hi=None):
    E = None if lo is None else 0.5 * (lo + hi)
    return {"status": status, "lo_J": lo, "hi_J": hi, "E_J": E}


def _rk1_need(status, lo=None, hi=None, at_threshold=False):
    return {"status": status, "lo_J": lo, "hi_J": hi, "E_J": None if lo is None or hi is None else 0.5 * (lo + hi),
            "at_threshold": at_threshold}


def test_recheck_statement_is_the_method_notes_table_row_by_row():
    """Method note, section 2. Each row of the table by hand."""
    t = _rk1_thr("bracket", 6000.0, 6050.0)
    # did not propagate
    assert RK.statement(False, t, None) == ("upper", 0.0, 6025.0)
    assert RK.statement(False, _rk1_thr("zero"), None) == ("impossible", None, None)
    assert RK.statement(False, _rk1_thr("above"), None) == ("none", None, None)
    assert RK.statement(False, _rk1_thr("failed"), None) == ("left_out", None, None)
    # propagated
    assert RK.statement(True, t, _rk1_need("bracket", 7000.0, 7100.0)) == ("interval", 7000.0, 7100.0)
    assert RK.statement(True, t, _rk1_need("bracket", 6000.0, 6050.0, True)) == ("interval", 6000.0, 6050.0)
    assert RK.statement(True, _rk1_thr("zero"), _rk1_need("zero")) == ("none", None, None)
    assert RK.statement(True, t, _rk1_need("above", 950000.0, None)) == ("lower", 950000.0, RK1_INF)
    assert RK.statement(True, t, _rk1_need("not_monotone")) == ("lower", 6025.0, RK1_INF)
    assert RK.statement(True, t, _rk1_need("unfinished")) == ("lower", 6025.0, RK1_INF)
    assert RK.statement(True, _rk1_thr("zero"), _rk1_need("not_monotone")) == ("none", None, None)
    assert RK.statement(True, _rk1_thr("failed"), None) == ("left_out", None, None)
    assert RK.statement(True, t, _rk1_need("failed")) == ("left_out", None, None)
    for bad in (lambda: RK.statement(True, _rk1_thr("odd"), None), lambda: RK.statement(True, t, _rk1_need("odd")),
                lambda: RK.statement(True, t, None)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("an ending the rule does not know was passed over")


def test_recheck_ln_cdf_and_ln_prob_keep_their_digits():
    """ln Phi against values known to sixteen digits, far into the tail by the asymptotic series, and the logarithm
    of a statement's probability on each kind of statement against sums worked by hand."""
    assert abs(RK.ln_cdf(0.0) - math.log(0.5)) < 1e-15
    assert abs(RK.ln_cdf(-1.0) - math.log(0.15865525393145707)) < 1e-14
    assert abs(RK.ln_cdf(1.0) - math.log(0.8413447460685429)) < 1e-15
    assert abs(RK.ln_cdf(-10.0) - (-53.23128515051247)) < 1e-11
    assert abs(RK.ln_cdf(-40.0) - (-804.6084420137538)) < 1e-9
    assert abs(RK.ln_cdf(-1.0e5) - (-0.5e10 - math.log(1.0e5) - 0.5 * math.log(2 * math.pi))) < 1e-3
    assert RK.ln_cdf(-RK1_INF) == -RK1_INF and RK.ln_cdf(RK1_INF) == 0.0
    # continuity where the series takes over
    for z in (-29.999999, -30.0, -30.000001, -37.5, -38.5):
        a, b = RK.ln_cdf(z), RK.ln_cdf(z - 1e-7)
        d = (a - b) / 1e-7                      # d ln Phi / dz is about -z
        assert abs(d / (-z) - 1.0) < 2e-3, (z, d)
    mu, s = 9.0, 0.5
    # upper bound, lower bound, bracket about the middle, bracket in each tail
    assert abs(RK.ln_prob(0.0, math.exp(9.5), mu, s) - math.log(0.8413447460685429)) < 1e-14
    assert abs(RK.ln_prob(math.exp(9.5), RK1_INF, mu, s) - math.log(0.15865525393145707)) < 1e-13
    assert abs(RK.ln_prob(math.exp(8.5), math.exp(9.5), mu, s) - math.log(0.6826894921370859)) < 1e-14
    p = 0.9772498680518208 - 0.8413447460685429          # Phi(2) - Phi(1)
    assert abs(RK.ln_prob(math.exp(9.5), math.exp(10.0), mu, s) - math.log(p)) < 1e-13
    assert abs(RK.ln_prob(math.exp(8.0), math.exp(8.5), mu, s) - math.log(p)) < 1e-13
    # a bracket twenty spreads out on either side: Phi(-20) - Phi(-21) by the tails' logarithms
    l20, l21 = RK.ln_cdf(-20.0), RK.ln_cdf(-21.0)
    want = l20 + math.log1p(-math.exp(l21 - l20))
    assert abs(RK.ln_prob(math.exp(9.0 - 10.5), math.exp(9.0 - 10.0), mu, s) - want) < 1e-10
    assert abs(RK.ln_prob(math.exp(9.0 + 10.0), math.exp(9.0 + 10.5), mu, s) - want) < 1e-10
    # a narrow bracket is its width times the density, to first order
    w = 1e-6
    got = RK.ln_prob(math.exp(9.25 - w / 2), math.exp(9.25 + w / 2), mu, s)
    dens = math.exp(-0.5 * 0.25) / math.sqrt(2 * math.pi) * (w / s)
    assert abs(got - math.log(dens)) < 1e-8, (got, math.log(dens))
    assert RK.ln_prob(0.0, RK1_INF, mu, s) == 0.0
    # a bracket far in the upper tail, beyond the last digit erfc keeps, is the mirror of the same in the lower tail
    assert abs(RK.ln_prob(math.exp(9.0 + 20.0), math.exp(9.0 + 20.25), mu, s)
               - RK.ln_prob(math.exp(9.0 - 20.25), math.exp(9.0 - 20.0), mu, s)) < 1e-9
    # a bracket narrower than the difference of two tails can resolve: its width times the density at its middle
    h = 2.0 ** -40
    assert abs(RK._terms(0.5 - h, 0.5 + h)[0] - (-0.125 - 0.5 * math.log(2 * math.pi) + math.log(2 * h))) < 1e-12


def _rk1_narrow(values, rel=1e-7):
    return [(v * (1 - rel), v * (1 + rel)) for v in values]


RK1_EXACT = [math.exp(8.0), math.exp(9.0), math.exp(10.0), math.exp(11.0)]
RK1_CENS = [(5000.0, 5100.0), (6000.0, 6100.0), (7000.0, 7150.0), (0.0, 5500.0), (0.0, 8000.0), (6500.0, RK1_INF)]


def test_recheck_fit_on_exact_values_and_against_a_grid():
    """Method note, section 4. On values known exactly the maximum is the mean and the root mean square spread of
    the logarithms. With bounds it is the largest value of the likelihood on a fine grid, which this test walks."""
    F = RK.fit(_rk1_narrow(RK1_EXACT))
    assert F["status"] == "fit"
    assert abs(F["mu"] - 9.5) < 1e-6 and abs(F["sigma"] - math.sqrt(1.25)) < 1e-6, F
    F = RK.fit(RK1_CENS)
    assert F["status"] == "fit"
    best = (-RK1_INF, None, None)
    for i in range(-60, 61):
        for j in range(-60, 61):
            m, s = F["mu"] + i * 1e-3, F["sigma"] * math.exp(j * 2e-3)
            ll = RK.loglik(RK1_CENS, m, s)
            if ll > best[0]:
                best = (ll, i, j)
    assert best[1] == 0 and best[2] == 0, best
    assert abs(best[0] - F["loglik"]) < 1e-12
    assert 8.6 < F["mu"] < 8.85 and 0.05 < F["sigma"] < 0.4, F
    # at the maximum both derivatives are zero to the root-finding's tolerance, not merely to the grid's
    _, d_mu, d_sigma = RK._sums(RK1_CENS, F["mu"], F["sigma"])
    assert abs(d_mu) < 1e-9 and abs(d_sigma) < 1e-9, (d_mu, d_sigma)


def test_recheck_fit_without_spread_one_sided_and_no_information():
    """Method note, section 4: where one energy lies in every bracket and under every bound the estimate is no
    spread, the median at the middle in the logarithm of the energies that fit every test. D223 (4): statements all
    one-sided the same way, or none that informs, have no maximum."""
    F = RK.fit([(5000.0, 6000.0), (0.0, 7000.0), (5500.0, RK1_INF)])
    assert F["status"] == "zero_sigma" and F["sigma"] == 0.0 and F["loglik"] == 0.0
    assert abs(F["mu"] - 0.5 * (math.log(5500.0) + math.log(6000.0))) < 1e-14
    assert RK.fit([(0.0, 7000.0), (0.0, 5000.0)])["status"] == "one_sided_data"
    assert RK.fit([(7000.0, RK1_INF)])["status"] == "one_sided_data"
    assert RK.fit([])["status"] == "no_information"
    # one bound from above and one from below that leave no energy between them: a fit with a spread
    F = RK.fit([(0.0, 5000.0), (6000.0, RK1_INF)])
    assert F["status"] == "fit" and F["sigma"] > 0.0
    # two brackets that meet at one energy: no energy lies in both, and the likelihood does not rise from the lowest
    # spread, so the estimate is no spread at the energy where they meet
    F = RK.fit([(5000.0, 6000.0), (6000.0, 7000.0)])
    assert F["status"] == "zero_sigma" and F["sigma"] == 0.0 and abs(F["mu"] - math.log(6000.0)) < 1e-4, F
    assert abs(F["loglik"] - 2 * math.log(0.5)) < 1e-6, F


def test_recheck_fit_spread_at_the_upper_end_of_the_range():
    """Method note, section 4, and D223 (4): the spread is sought up to 5, and a fit that stands there is an
    estimate at that bound."""
    F = RK.fit([(0.0, 2.0), (500000.0, RK1_INF), (0.0, 3.0), (400000.0, RK1_INF)])
    assert F["status"] == "fit" and F["sigma"] == 5.0 and F["sigma_at_upper_end"] is True, F
    assert RK.fit(RK1_CENS)["sigma_at_upper_end"] is False


def _rk1_sigma_end(n, s, level, lo, hi):
    f = lambda x: n * (math.log(x * x / (s * s)) + s * s / (x * x) - 1.0) - level
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if (f(lo) > 0) == (f(mid) > 0):
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def test_recheck_profile_intervals_on_exact_values_are_the_closed_forms():
    """Method note, section 4. On n exact values with mean m and root mean square spread s the profile gives, for
    mu, m -+ s sqrt(exp(3.841/n) - 1), and for sigma the two roots of n (ln(x^2/s^2) + s^2/x^2 - 1) = 3.841."""
    S = _rk1_narrow(RK1_EXACT)
    F = RK.fit(S)
    n, m, s = 4, 9.5, math.sqrt(1.25)
    half = s * math.sqrt(math.exp(RK1_CHI2_95 / n) - 1.0)
    im = RK.interval_mu(S, F)
    assert im["one_sided"] is None and abs(im["lo"] - (m - half)) < 1e-5 and abs(im["hi"] - (m + half)) < 1e-5, im
    isg = RK.interval_sigma(S, F)
    assert isg["one_sided"] is None
    assert abs(isg["lo"] - _rk1_sigma_end(n, s, RK1_CHI2_95, 0.1, s)) < 1e-5, isg
    assert abs(isg["hi"] - _rk1_sigma_end(n, s, RK1_CHI2_95, s, 4.9)) < 1e-5, isg
    # the confidence curves read one half at the estimate and 0.025 and 0.975 at the interval's ends
    assert abs(RK.conf_mu(S, F, F["mu"]) - 0.5) < 1e-4
    assert abs(RK.conf_mu(S, F, im["lo"]) - 0.025) < 1e-7 and abs(RK.conf_mu(S, F, im["hi"]) - 0.975) < 1e-7
    assert abs(RK.conf_sigma(S, F, isg["lo"]) - 0.025) < 1e-7 and abs(RK.conf_sigma(S, F, isg["hi"]) - 0.975) < 1e-7
    # and the lowest x at which one curve reaches a level is that end: with one draw the combined interval is the
    # profile interval (method note, section 6)
    q = RK.mixture_quantile([lambda x: RK.conf_mu(S, F, x)], 0.025, RK.MU_LO, RK.MU_HI)
    assert abs(q - im["lo"]) < 1e-7
    q = RK.mixture_quantile([lambda x: RK.conf_sigma(S, F, x)], 0.975, 0.0, RK.SIGMA_MAX)
    assert abs(q - isg["hi"]) < 1e-7


def test_recheck_profile_intervals_one_sided():
    """Method note, section 4. With the estimate at no spread the interval of sigma runs from zero to the one-sided
    95 % level, half of 2.706 below the maximum; and where the profile has not fallen far enough at an end of the
    range the interval runs to that end and its other end is taken at the one-sided level."""
    S = [(5000.0, 6000.0), (0.0, 7000.0), (5500.0, RK1_INF)]
    F = RK.fit(S)
    isg = RK.interval_sigma(S, F)
    assert isg["lo"] == 0.0 and isg["one_sided"] == "from_zero", isg
    mu_at, ll = RK.profile_at_sigma(S, isg["hi"])
    assert abs(ll - (0.0 - 0.5 * RK1_CHI2_90)) < 1e-9, (ll, isg)
    assert abs(RK.conf_sigma(S, F, 0.0) - 0.5) < 1e-12 and abs(RK.conf_sigma(S, F, isg["hi"]) - 0.95) < 1e-7
    # the median's interval about a fit without spread: the profile is at its maximum over the energies that fit
    # every test and falls on either side
    im = RK.interval_mu(S, F)
    assert im["one_sided"] is None and im["lo"] < math.log(5500.0) and im["hi"] > math.log(6000.0), im
    for end in (im["lo"], im["hi"]):
        assert abs(RK.profile_at_mu(S, end)[1] - (0.0 - 0.5 * RK1_CHI2_95)) < 1e-8
    # a spread at the range's upper end: the interval runs to 5 and its lower end is at the one-sided level
    S = [(0.0, 2.0), (500000.0, RK1_INF), (0.0, 3.0), (400000.0, RK1_INF)]
    F = RK.fit(S)
    isg = RK.interval_sigma(S, F)
    assert isg["hi"] == 5.0 and isg["one_sided"] == "to_upper_end", isg
    assert abs(RK.profile_at_sigma(S, isg["lo"])[1] - (F["loglik"] - 0.5 * RK1_CHI2_90)) < 1e-8
    # a spread above zero whose profile has not fallen far enough at the lowest spread evaluated: the interval runs
    # from zero and its upper end is at the one-sided level
    S = [(5000.0, 6000.0), (6000.01, 7000.0)]
    F = RK.fit(S)
    isg = RK.interval_sigma(S, F)
    assert F["status"] == "fit" and F["sigma"] > 0.01, F
    assert isg["lo"] == 0.0 and isg["one_sided"] == "from_zero", isg
    assert abs(RK.profile_at_sigma(S, isg["hi"])[1] - (F["loglik"] - 0.5 * RK1_CHI2_90)) < 1e-9


def test_recheck_mixture_of_two_draws_by_hand():
    """Method note, section 6: the combined interval's end is the lowest x at which the mean of the draws' curves
    reaches the level. Two draws with exact values, whose curves are known in closed form: the mean of the two is
    solved here by bisection on the closed forms."""
    Sa, Sb = _rk1_narrow(RK1_EXACT), _rk1_narrow([math.exp(8.4), math.exp(9.1), math.exp(10.2), math.exp(11.5)])
    Fa, Fb = RK.fit(Sa), RK.fit(Sb)

    def closed(x, vals):
        n = len(vals)
        m = sum(math.log(v) for v in vals) / n
        s2 = sum((math.log(v) - m) ** 2 for v in vals) / n
        r = math.sqrt(n * math.log(1.0 + (x - m) ** 2 / s2))
        return 0.5 * math.erfc(-math.copysign(r, x - m) / math.sqrt(2.0))

    vb = [math.exp(8.4), math.exp(9.1), math.exp(10.2), math.exp(11.5)]
    for level in (0.025, 0.975):
        lo, hi = 0.0, 20.0
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if 0.5 * (closed(mid, RK1_EXACT) + closed(mid, vb)) >= level:
                hi = mid
            else:
                lo = mid
        q = RK.mixture_quantile([lambda x: RK.conf_mu(Sa, Fa, x), lambda x: RK.conf_mu(Sb, Fb, x)], level,
                                RK.MU_LO, RK.MU_HI)
        assert abs(q - hi) < 2e-5, (level, q, hi)
    # a level the curves do not reach inside the range gives the range's end, and one already reached at the lower
    # end gives that end
    assert RK.mixture_quantile([lambda x: 0.3], 0.5, 0.0, 5.0) == 5.0
    assert RK.mixture_quantile([lambda x: 0.6], 0.5, 0.0, 5.0) == 0.0


def test_recheck_npmle_by_hand():
    """Method note, section 5. (1,2] twice and (3,4]: two cells with masses 2/3 and 1/3, the median in the first.
    (1,2], (1.5,3], (2.5,4]: the cells (1.5,2] and (2.5,3] with half each, the mass passing one half in the first.
    A cell that starts at zero gives its upper end, flagged; one with no upper end its lower end, flagged."""
    cells, mass = RK.npmle([(1.0, 2.0), (1.0, 2.0), (3.0, 4.0)])
    assert cells == [(1.0, 2.0), (3.0, 4.0)] and abs(mass[0] - 2 / 3) < 1e-9 and abs(mass[1] - 1 / 3) < 1e-9
    assert RK.np_median(cells, mass) == (math.sqrt(2.0), None, (1.0, 2.0))
    cells, mass = RK.npmle([(1.0, 2.0), (1.5, 3.0), (2.5, 4.0)])
    assert cells == [(1.5, 2.0), (2.5, 3.0)] and abs(mass[0] - 0.5) < 1e-9
    v, bound, cell = RK.np_median(cells, mass)
    assert abs(v - math.sqrt(3.0)) < 1e-12 and bound is None and cell == (1.5, 2.0)
    cells, mass = RK.npmle([(0.0, 2.0), (0.0, 2.0), (3.0, 4.0)])
    assert RK.np_median(cells, mass) == (2.0, "upper", (0.0, 2.0))
    cells, mass = RK.npmle([(5.0, RK1_INF), (5.0, RK1_INF), (0.0, 3.0)])
    assert cells == [(0.0, 3.0), (5.0, RK1_INF)] and RK.np_median(cells, mass) == (5.0, "lower", (5.0, RK1_INF))
    # a case where the iteration has work to do: (1,3], (2,4], (2,4], (0,2.5], (3.5,5]
    cells, mass = RK.npmle([(1.0, 3.0), (2.0, 4.0), (2.0, 4.0), (0.0, 2.5), (3.5, 5.0)])
    assert cells == [(2.0, 2.5), (3.5, 4.0)]
    # likelihood pA * (pA+pB)^2 * pA * pB with pA + pB = 1: pA^2 pB, largest at pA = 2/3
    assert abs(mass[0] - 2 / 3) < 1e-8 and abs(mass[1] - 1 / 3) < 1e-8, mass


# ------------------------------------------------------------------------------------------------ piece 4: replay


def _rk1_made_up(kind):
    """Made-up neighbours, each a function of the delivered energy alone."""
    def f(E):
        if kind == "line":                       # event from 7,060 J, its time falling from 300 s there to 100 s
            if E < 7060.0:
                return {"event": False, "t_s": None, "peak_C": 200.0, "wall_s": 1.0}
            t = 100.0 + 200.0 * (8000.0 - E) / 940.0 if E <= 8000.0 else 100.0 * 8000.0 / E
            return {"event": True, "t_s": t, "peak_C": 255.0, "wall_s": 1.0}
        if kind == "flat":                       # event from 7,060 J, always at 100 s
            return {"event": E >= 7060.0, "t_s": 100.0 if E >= 7060.0 else None, "peak_C": 255.0, "wall_s": 1.0}
        if kind == "always":                     # runs away at any energy, sooner with more of it
            return {"event": True, "t_s": 500.0 - E / 40.0 if E <= 8000.0 else 300.0 * 8000.0 / E, "peak_C": 255.0,
                    "wall_s": 1.0}
        if kind == "never":
            return {"event": False, "t_s": None, "peak_C": 150.0, "wall_s": 1.0}
        if kind == "back":                       # early between 5,000 and 7,000 J, late above: not monotone
            if E < 5000.0:
                return {"event": False, "t_s": None, "peak_C": 200.0, "wall_s": 1.0}
            return {"event": True, "t_s": 100.0 if E < 7000.0 else 500.0, "peak_C": 255.0, "wall_s": 1.0}
        raise ValueError(kind)
    return f


def _rk1_compact(res):
    return [[r["E_J"], r["event"], r["t_s"], r["peak_C"], r["wall_s"], r["from_record"]] for r in res["runs"]]


RK1_CASES = [("line", None, None, "bracket", None), ("line", 200.0, 140000.0, "bracket", "bracket"),
         ("line", 400.0, 140000.0, "bracket", "bracket"), ("line", 50.0, 140000.0, "bracket", "bracket"),
         ("flat", 50.0, 140000.0, "bracket", "above"), ("line", 200.0, 1.0e-9, "bracket", "unfinished"),
         ("always", 400.0, 100000.0, "zero", "bracket"), ("always", 600.0, 100000.0, "zero", "zero"),
         ("always", None, None, "zero", None), ("never", 200.0, 100000.0, "above", "above"),
         ("never", None, None, "above", None), ("back", 200.0, 100000.0, "bracket", "not_monotone")]


def test_recheck_replay_gives_each_search_its_ending_and_its_brackets():
    """A2's rule and D190 (1)'s rule, applied afresh to the runs a search recorded, give the threshold's and the
    need's endings and brackets that the search itself reported: every ending of either, on made-up neighbours."""
    seen = set()
    for kind, t_m, E_e, thr_end, need_end in RK1_CASES:
        res = SR.search(_rk1_made_up(kind), t_m=t_m, E_e=E_e)
        assert res["threshold"]["status"] == thr_end and (res["need"] or {}).get("status") == need_end, (kind, t_m)
        got = RK.replay(_rk1_compact(res), t_m, E_e)
        assert got["faults"] == [], (kind, t_m, got["faults"])
        assert got["threshold"]["status"] == thr_end
        for k in ("lo_J", "hi_J"):
            want = res["threshold"][k] if thr_end in ("bracket", "zero") else None
            assert got["threshold"][k] == want, (kind, t_m, k, got["threshold"], res["threshold"])
        if t_m is None:
            assert got["need"] is None
            continue
        assert got["need"]["status"] == need_end, (kind, t_m, got["need"])
        seen.add(need_end)
        if need_end == "bracket":
            for k in ("lo_J", "hi_J", "at_threshold"):
                assert got["need"][k] == res["need"][k], (kind, t_m, k)
        if need_end == "above":
            assert got["need"]["lo_J"] == res["need"]["lo_J"] and got["need"]["hi_J"] is None
    assert seen == {"bracket", "zero", "above", "unfinished", "not_monotone"}
    # the three brackets of the need are of three kinds: found above the threshold, the threshold's own, and one
    # whose lower end is a run that runs away late
    a = RK.replay(_rk1_compact(SR.search(_rk1_made_up("line"), t_m=200.0, E_e=140000.0)), 200.0, 140000.0)
    assert a["need"]["at_threshold"] is False and a["need"]["lo_J"] > a["threshold"]["hi_J"]
    assert a["need"]["hi_J"] - a["need"]["lo_J"] <= 0.00125 * 140000.0
    b = RK.replay(_rk1_compact(SR.search(_rk1_made_up("line"), t_m=400.0, E_e=140000.0)), 400.0, 140000.0)
    assert b["need"]["at_threshold"] is True
    assert (b["need"]["lo_J"], b["need"]["hi_J"]) == (b["threshold"]["lo_J"], b["threshold"]["hi_J"])
    # the threshold's own bracket closes the need though it is wider than the need's width (D190 (1))
    c = RK.replay(_rk1_compact(SR.search(_rk1_made_up("line"), t_m=400.0, E_e=10000.0)), 400.0, 10000.0)
    assert c["threshold"]["hi_J"] - c["threshold"]["lo_J"] > 0.00125 * 10000.0 and c["faults"] == []
    assert c["need"]["at_threshold"] is True
    assert (c["need"]["lo_J"], c["need"]["hi_J"]) == (c["threshold"]["lo_J"], c["threshold"]["hi_J"])


def test_recheck_replay_early_is_at_or_before_the_measured_time_plus_ten_seconds():
    """D190 (1), by hand. Runs at 8,000 J (event at 100 s), 5,333.3 J (no event), 6,666.7 J (event at 282.0 s),
    6,000 J (no event), ... with t_m = 272 s: 282.0 s is early, so the lowest early run is 6,666.7 J; with the same
    run at 282.01 s it is late and the lowest early run is 8,000 J."""
    def runs(t):
        return [[8000.0, True, 100.0, 255.0, 1.0, False], [8000.0 / 1.5, False, None, 200.0, 1.0, False],
                [0.5 * (8000.0 / 1.5 + 8000.0), True, t, 255.0, 1.0, False]]
    lo = 8000.0 / 1.5
    mid = 0.5 * (lo + 8000.0)
    got = RK.replay(runs(282.0), 272.0, 140000.0)          # the threshold's rule wants a run at (lo + mid)/2 next
    assert got["threshold"]["status"] == "failed" and got["need"]["status"] == "failed"
    assert RK.early([mid, True, 282.0], 272.0) is True and RK.early([mid, True, 282.01], 272.0) is False
    assert RK.early([mid, False, None], 272.0) is False and RK.early([mid, True, None], 272.0) is False
    assert RK.need_ends(runs(282.0), 272.0) == (lo, mid, True)
    assert RK.need_ends(runs(282.01), 272.0) == (mid, 8000.0, True)
    assert RK.need_ends(runs(282.0)[:2], 272.0) == (lo, 8000.0, True)
    assert RK.need_ends([[8000.0, False, None]], 272.0) == (8000.0, None, True)
    assert RK.need_ends([[8000.0, True, 5.0]], 272.0) == (None, 8000.0, True)
    late_above = runs(282.0) + [[9000.0, True, 400.0, 255.0, 1.0, False]]
    assert RK.need_ends(late_above, 272.0) == (lo, mid, False)


def test_recheck_replay_names_a_record_that_does_not_follow_the_rule():
    """A record whose runs stop before the rule ends is a failed search; one with a run the rule did not ask for, or a
    run at another energy than the rule's next, is named and its search is failed."""
    res = SR.search(_rk1_made_up("line"), t_m=200.0, E_e=140000.0)
    runs = _rk1_compact(res)
    n_thr = res["threshold"]["n_runs"]
    assert RK.replay(runs, 200.0, 140000.0)["faults"] == []
    cut = RK.replay(runs[:n_thr - 1], 200.0, 140000.0)                   # the threshold's last run is missing
    assert cut["threshold"]["status"] == "failed" and cut["need"]["status"] == "failed" and cut["faults"] == []
    cut = RK.replay(runs[:-1], 200.0, 140000.0)                          # the need's last run is missing
    assert cut["threshold"]["status"] == "bracket" and cut["need"]["status"] == "failed" and cut["faults"] == []
    more = RK.replay(runs + [[9000.0, True, 80.0, 255.0, 1.0, False]], 200.0, 140000.0)
    assert more["faults"] and "not asked for" in more["faults"][0]
    moved = [list(r) for r in runs]
    moved[2][0] *= 1.0001
    got = RK.replay(moved, 200.0, 140000.0)
    assert got["faults"] and "energy" in got["faults"][0] and got["threshold"]["status"] == "failed"
    moved = [list(r) for r in runs]
    moved[-1][0] += 1.0
    got = RK.replay(moved, 200.0, 140000.0)
    assert got["faults"] and got["threshold"]["status"] == "bracket" and got["need"]["status"] == "failed"
    # a test that did not propagate has no runs beyond the threshold's
    got = RK.replay(runs, None, None)
    assert got["need"] is None and got["faults"] and "not asked for" in got["faults"][0]


def _rk1_run(t, wall_s, host="LAPTOP-L491N5O5"):
    return {"finished_utc": t, "out": {"wall_s": wall_s}, "machine": {"host": host}}


def test_recheck_kept_counts_the_hours_and_stops_at_a_completed_joint_draw():
    """D203 (5) as Stage 18 applies it (the runs' section of the predictions; D223 (2)): the runs in the order they
    ended, the laptop's hours divided by 1.40; no joint draw counts whose searches ended after the run that took the
    count past the limit; the joint draws kept are the first ones complete in time. By hand: six runs of 1.4 h on the
    laptop count 1 h each; with a limit of 3.5 h the fourth passes it."""
    T = ["T1", "T2"]
    runs = [_rk1_run("2026-12-12T10:0%d:00Z" % k, 1.4 * 3600.0) for k in range(6)]
    srch = {(0, "T1"): "2026-12-12T10:00:00Z", (0, "T2"): "2026-12-12T10:01:00Z",
            (1, "T1"): "2026-12-12T10:02:00Z", (1, "T2"): "2026-12-12T10:03:00Z",
            (2, "T1"): "2026-12-12T10:04:00Z", (2, "T2"): "2026-12-12T10:05:00Z"}
    got = RK.kept(runs, srch, 3, T, 3.5)
    assert got["passed_at"] == "2026-12-12T10:03:00Z" and got["kept_n"] == 2 and abs(got["counted_h"] - 6.0) < 1e-12
    assert RK.kept(runs, srch, 3, T, 2.5)["kept_n"] == 1            # the third run passes; draw 1 ended after it
    assert RK.kept(runs, srch, 3, T, 6.0)["kept_n"] == 3            # six hours do not pass a limit of six
    assert RK.kept(runs, srch, 3, T, 6.0)["passed_at"] is None
    assert RK.kept(runs, srch, 2, T, 100.0)["kept_n"] == 2          # no more than were asked for
    # this machine's hours count as they are
    vm = [_rk1_run("2026-12-12T10:0%d:00Z" % k, 1.4 * 3600.0, "vm") for k in range(6)]
    assert abs(RK.kept(vm, srch, 3, T, 100.0)["counted_h"] - 8.4) < 1e-12
    # a joint draw with a search missing ends the count there, whatever follows it
    gap = {k: v for k, v in srch.items() if k != (1, "T2")}
    assert RK.kept(runs, gap, 3, T, 100.0)["kept_n"] == 1
    # the runs are taken in the order they ended, not the order they are listed in
    assert RK.kept(runs[::-1], srch, 3, T, 3.5)["passed_at"] == "2026-12-12T10:03:00Z"
    try:
        RK.kept([_rk1_run("2026-12-12T10:00:00Z", 10.0, "elsewhere")], srch, 3, T, 3.5)
    except ValueError:
        pass
    else:
        raise AssertionError("a run on a machine with no ratio was counted")


# --- V4's independent read, its tests 2 of 7 (written before the code they test, in scratch; moved here unchanged but for names)

RK2_INF = math.inf


def RK2_T(status, lo=None, hi=None, late=None):
    return {"status": status, "lo_J": lo, "hi_J": hi, "late_J": late}


def RK2_N(status, lo=None, hi=None, at=False):
    return {"status": status, "lo_J": lo, "hi_J": hi, "at_threshold": at}


def RK2_E(prop, thr, need=None):
    return {"propagated": prop, "threshold": thr, "need": need}


def _rk2_close(a, b, tol=1e-12):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def test_recheck_percentile_is_the_linear_rule_and_knows_an_infinite_value():
    """D223 (1): position (n - 1) q / 100 of the sorted values, the neighbours joined by a line; between a finite and
    an infinite value the percentile is infinite; on a value it is that value."""
    assert RK.percentile([4.0, 1.0, 3.0, 2.0], 50) == 2.5
    assert _rk2_close(RK.percentile([1.0, 2.0, 3.0, 4.0], 2.5), 1.075)
    assert _rk2_close(RK.percentile([1.0, 2.0, 3.0, 4.0], 97.5), 3.925)
    assert RK.percentile([1.0, 2.0, RK2_INF], 50) == 2.0
    assert RK.percentile([1.0, 2.0, RK2_INF], 75) == RK2_INF
    assert RK.percentile([1.0, 2.0, RK2_INF], 25) == 1.5
    assert RK.percentile([RK2_INF, RK2_INF, 1.0], 50) == RK2_INF
    assert RK.percentile([1.0, 2.0, 3.0, RK2_INF, RK2_INF], 50) == 3.0
    assert RK.percentile([1.0, 2.0, 3.0, RK2_INF, RK2_INF], 62.5) == RK2_INF
    assert RK.percentile([7.0], 97.5) == 7.0
    assert RK.percentile([], 50) is None


def _rk2_five():
    P = {}
    xs = [RK2_T("bracket", 100.0, 102.0), RK2_T("bracket", 200.0, 202.0), RK2_T("zero", 0.0, 0.0), RK2_T("above", late=759375.0),
          RK2_T("failed")]
    ns = [RK2_N("bracket", 400.0, 404.0), RK2_N("bracket", 300.0, 303.0, True), RK2_N("not_monotone"), RK2_N("above", 900000.0),
          RK2_N("unfinished")]
    for i in range(5):
        P[(i, "X")] = RK2_E(False, xs[i])
        P[(i, "Y")] = RK2_E(True, RK2_T("bracket", 300.0, 303.0), ns[i])
    return P


def test_recheck_part_a_item_1_by_hand():
    """Predictions, Part A item 1; D223 (2)."""
    out = RK.item1_a(_rk2_five(), ["X", "Y"], 5)
    x = out["tests"]["X"]["threshold"]
    assert (x["n"], x["failed"], x["zero"], x["above"]) == (4, 1, 1, 1)
    assert x["median_J"] == 151.0                       # 0, 101, 201, inf: position 1.5
    assert _rk2_close(x["lo_J"], 7.575)                      # position 0.075 between 0 and 101
    assert x["hi_J"] == RK2_INF                             # position 2.925 between 201 and inf
    assert out["tests"]["X"]["need"] is None and out["tests"]["X"]["propagated"] is False
    y = out["tests"]["Y"]
    assert y["threshold"]["median_J"] == 301.5 and y["threshold"]["n"] == 5
    n = y["need"]
    assert (n["n"], n["at_threshold"], n["fraction"]) == (2, 1, 0.5)
    assert n["median_J"] == 351.75                      # 301.5 and 402
    assert n["other"] == {"zero": 0, "above": 1, "failed": 0, "not_monotone": 1, "unfinished": 1}
    assert out["draws"] == 5
    # only the first n joint draws enter
    assert RK.item1_a(_rk2_five(), ["X", "Y"], 2)["tests"]["X"]["threshold"]["median_J"] == 151.0
    assert RK.item1_a(_rk2_five(), ["X", "Y"], 2)["tests"]["Y"]["need"]["fraction"] == 0.5
    # no draw with a need's bracket: the fraction is left unsaid, not zero
    P = {(0, "Y"): RK2_E(True, RK2_T("bracket", 300.0, 303.0), RK2_N("not_monotone"))}
    n = RK.item1_a(P, ["Y"], 1)["tests"]["Y"]["need"]
    assert n["fraction"] is None and n["n"] == 0 and n["median_J"] is None
    # each kind of ending counted as itself: two zeros and one above
    P = {(i, "Z"): RK2_E(False, t) for i, t in enumerate([RK2_T("zero", 0.0, 0.0), RK2_T("zero", 0.0, 0.0),
                                                          RK2_T("above", late=759375.0)])}
    z = RK.item1_a(P, ["Z"], 3)["tests"]["Z"]["threshold"]
    assert (z["zero"], z["above"], z["failed"], z["n"]) == (2, 1, 0, 3)


def test_recheck_part_a_counts_for_p10_by_hand():
    """D225 (4) (ii) and (iii): searches without a threshold's bracket; propagated tests' without a need's."""
    c = RK.counts_a(_rk2_five(), ["X", "Y"], 5)
    assert c["searches"] == 10 and c["without_a_thresholds_bracket"] == 3 and c["failed"] == 1
    assert c["fraction_without_a_thresholds_bracket"] == 0.3
    assert c["searches_of_propagated_tests"] == 5 and c["without_a_needs_bracket"] == 3
    assert c["fraction_without_a_needs_bracket"] == 0.6
    P = _rk2_five()
    P[(0, "Y")] = RK2_E(True, RK2_T("failed"), RK2_N("failed"))     # a search that failed in both parts is one failed search
    c = RK.counts_a(P, ["X", "Y"], 5)
    assert c["failed"] == 2 and c["without_a_thresholds_bracket"] == 4 and c["without_a_needs_bracket"] == 4
    # a need that failed after a threshold's bracket is a failed search; a need of zero is not a need's bracket
    P = _rk2_five()
    P[(2, "Y")] = RK2_E(True, RK2_T("bracket", 300.0, 303.0), RK2_N("failed"))
    P[(3, "Y")] = RK2_E(True, RK2_T("bracket", 300.0, 303.0), RK2_N("zero"))
    c = RK.counts_a(P, ["X", "Y"], 5)
    assert c["failed"] == 2 and c["without_a_thresholds_bracket"] == 3 and c["without_a_needs_bracket"] == 3


def test_recheck_part_a_item_2_ratio_rule():
    """D223 (3): the need's ratio where the test propagated and the archive holds a three-dimensional need; else the
    threshold's; else none."""
    arch = {"A": {"propagated": True, "d3_need": {"E_J": 110.0}, "d3_threshold": {"E_J": 95.0}},
            "B": {"propagated": True, "d3_need": None, "d3_threshold": {"E_J": 50.0}},
            "C": {"propagated": False, "d3_need": {"E_J": 1.0}, "d3_threshold": {"E_J": 75.0}},
            "D": {"propagated": False, "d3_need": None, "d3_threshold": None}}
    nom = {"A": RK2_E(True, RK2_T("bracket", 90.0, 92.0), RK2_N("bracket", 99.0, 101.0)),
           "B": RK2_E(True, RK2_T("bracket", 49.0, 51.0), RK2_N("bracket", 60.0, 62.0)),
           "C": RK2_E(False, RK2_T("bracket", 59.0, 61.0)), "D": RK2_E(False, RK2_T("bracket", 1.0, 2.0))}
    r = RK.item2_a(arch, nom, ["A", "B", "C", "D"])
    assert r["tests"]["A"]["of"] == "need" and _rk2_close(r["tests"]["A"]["ratio"], 1.1)
    assert r["tests"]["B"]["of"] == "threshold" and r["tests"]["B"]["ratio"] == 1.0
    assert r["tests"]["C"]["of"] == "threshold" and r["tests"]["C"]["ratio"] == 1.25
    assert r["tests"]["D"]["of"] is None and r["tests"]["D"]["ratio"] is None
    assert r["with_a_ratio"] == ["A", "B", "C"] and r["without"] == ["D"]


RK2_TS = ["M50_PT_Exp1", "M50_PT_Exp2", "M50_ST_Exp3", "M50_SP_Exp4", "M50_PP_Exp1"]


def _rk2_draw():
    return {"M50_PT_Exp1": RK2_E(False, RK2_T("bracket", 10000.0, 10100.0)),
            "M50_PT_Exp2": RK2_E(False, RK2_T("bracket", 6000.0, 6060.0)),
            "M50_ST_Exp3": RK2_E(True, RK2_T("bracket", 9000.0, 9090.0), RK2_N("bracket", 9000.0, 9090.0, True)),
            "M50_SP_Exp4": RK2_E(False, RK2_T("above", late=759375.0)),
            "M50_PP_Exp1": RK2_E(True, RK2_T("bracket", 4000.0, 4040.0), RK2_N("bracket", 5000.0, 5100.0))}


def test_recheck_statements_under_each_registered_change():
    """Method note, section 2; predictions, Part B item 5 (a) to (d); D223 (9)."""
    s = RK.statements_at(_rk2_draw(), RK2_TS)
    assert s["tests"] == RK2_TS and s["kind"] == ["upper", "upper", "interval", "none", "interval"]
    assert s["S"] == [(0.0, 10050.0), (0.0, 6030.0), (9000.0, 9090.0), (0.0, RK2_INF), (5000.0, 5100.0)]
    assert s["nothing"] == ["M50_SP_Exp4"] and s["left_out"] == [] and s["impossible"] == []
    a = RK.statements_at(_rk2_draw(), RK2_TS, change="a")
    assert a["tests"] == ["M50_PT_Exp1", "M50_ST_Exp3", "M50_PP_Exp1"]
    b = RK.statements_at(_rk2_draw(), RK2_TS, change="b")
    assert b["S"][1] == (6030.0, RK2_INF) and b["kind"][1] == "lower"
    assert b["S"][3] == (759375.0, RK2_INF) and b["kind"][3] == "lower" and b["nothing"] == []
    c = RK.statements_at(_rk2_draw(), RK2_TS, change="c")
    assert c["tests"] == ["M50_PT_Exp2", "M50_SP_Exp4", "M50_PP_Exp1"]
    d = RK.statements_at(_rk2_draw(), RK2_TS, change="d")
    assert d["S"][2] == (9045.0, RK2_INF) and d["kind"][2] == "lower" and d["S"][4] == (5000.0, 5100.0)
    e = RK.statements_at(_rk2_draw(), RK2_TS, scale={"M50_PP_Exp1": 2.0, "M50_PT_Exp1": 0.5})
    assert e["S"][4] == (10000.0, 10200.0) and e["S"][0] == (0.0, 5025.0) and e["S"][1] == (0.0, 6030.0)
    # a threshold of zero: a contradiction of a test that did not propagate; nothing under (b)
    D = _rk2_draw()
    D["M50_PT_Exp2"] = RK2_E(False, RK2_T("zero", 0.0, 0.0))
    assert RK.statements_at(D, RK2_TS)["impossible"] == ["M50_PT_Exp2"]
    assert "M50_PT_Exp2" not in RK.statements_at(D, RK2_TS)["tests"]
    bz = RK.statements_at(D, RK2_TS, change="b")
    assert bz["impossible"] == [] and bz["kind"][1] == "none" and "M50_PT_Exp2" in bz["nothing"]
    # a failed search is left out, under (b) too
    D["M50_PT_Exp2"] = RK2_E(False, RK2_T("failed"))
    assert RK.statements_at(D, RK2_TS)["left_out"] == ["M50_PT_Exp2"]
    assert RK.statements_at(D, RK2_TS, change="b")["left_out"] == ["M50_PT_Exp2"]
    try:
        RK.statements_at(_rk2_draw(), RK2_TS, change="z")
    except ValueError:
        pass
    else:
        raise AssertionError("an unregistered change was taken")


def test_recheck_p_exceed_at_its_ends():
    """Predictions, Part B item 3: 1 at a threshold of zero, 0 at one above; method note, section 7, for a fit
    without spread."""
    mu = math.log(6000.0)
    assert RK.p_exceed(mu, 0.25, 6000.0) == 0.5
    assert _rk2_close(RK.p_exceed(mu, 0.25, 6000.0 * math.exp(0.25)), 0.15865525393145707)
    assert _rk2_close(RK.p_exceed(mu, 0.25, 6000.0 * math.exp(-0.5)), 0.9772498680518208)
    assert RK.p_exceed(mu, 0.25, 0.0) == 1.0 and RK.p_exceed(mu, 0.25, RK2_INF) == 0.0
    assert RK.p_exceed(mu, 0.0, 5999.0) == 1.0 and RK.p_exceed(mu, 0.0, 6001.0) == 0.0
    assert RK.p_exceed(mu, 0.0, math.exp(mu)) == 1.0                 # at or above: D at its median counts


def test_recheck_estimate_at_a_draw_its_weight_and_a_contradiction():
    """Predictions, Part B item 4: each bracket's probability divided by its width in the logarithm; D223 (4), (8)."""
    D = {"a": RK2_E(True, RK2_T("bracket", 4000.0, 4040.0), RK2_N("bracket", 5000.0, 5100.0)),
         "b": RK2_E(True, RK2_T("bracket", 4000.0, 4040.0), RK2_N("bracket", 6000.0, 6100.0)),
         "c": RK2_E(False, RK2_T("bracket", 5450.0, 5550.0)),
         "d": RK2_E(True, RK2_T("bracket", 6450.0, 6550.0), RK2_N("not_monotone"))}
    st = RK.statements_at(D, list("abcd"))
    assert st["kind"] == ["interval", "interval", "upper", "lower"] and st["S"][3] == (6500.0, RK2_INF)
    est = RK.estimate(st)
    F = RK.fit(st["S"])
    assert est["status"] == "fit" and est["mu"] == F["mu"] and est["sigma"] == F["sigma"]
    w = F["loglik"] - math.log(math.log(5100.0 / 5000.0)) - math.log(math.log(6100.0 / 6000.0))
    assert _rk2_close(est["log_weight"], w)
    assert est["interval_mu"]["lo"] < est["mu"] < est["interval_mu"]["hi"]
    assert est["interval_sigma"]["lo"] < est["sigma"] < est["interval_sigma"]["hi"]
    assert 5000.0 <= est["np_median_J"] <= 6100.0
    D["c"] = RK2_E(False, RK2_T("zero", 0.0, 0.0))
    con = RK.estimate(RK.statements_at(D, list("abcd")))
    assert con["status"] == "contradicted" and con["mu"] is None and con["log_weight"] is None
    assert con["contradicted_by"] == ["c"]


def test_recheck_leave_one_out_and_the_in_sample_count_at_a_draw():
    """Predictions, Part B item 3; D223 (7)."""
    D = {"a": RK2_E(True, RK2_T("bracket", 4000.0, 4040.0), RK2_N("bracket", 5000.0, 5100.0)),
         "b": RK2_E(True, RK2_T("bracket", 4000.0, 4040.0), RK2_N("bracket", 6000.0, 6100.0)),
         "c": RK2_E(False, RK2_T("bracket", 5450.0, 5550.0)),
         "d": RK2_E(True, RK2_T("bracket", 6450.0, 6550.0), RK2_N("bracket", 7000.0, 7150.0)),
         "e": RK2_E(False, RK2_T("bracket", 7950.0, 8050.0))}
    ts = list("abcde")
    L = RK.loo_at(D, ts)
    for k, t in enumerate(ts):
        S = [s for j, s in enumerate(RK.statements_at(D, ts)["S"]) if j != k]
        F = RK.fit(S)
        ex = 0.5 * (D[t]["threshold"]["lo_J"] + D[t]["threshold"]["hi_J"])
        assert _rk2_close(L[t], RK.p_exceed(F["mu"], F["sigma"], ex)), t
    assert 0.0 < L["e"] < L["c"] < 1.0                   # a higher threshold is exceeded less often
    F = RK.estimate(RK.statements_at(D, ts))
    exp, n = RK.in_sample_at(D, ts, F)
    assert n == 5 and _rk2_close(exp, sum(RK.p_exceed(F["mu"], F["sigma"], x) for x in (4020.0, 4020.0, 5500.0, 6500.0,
                                                                                  8000.0)))
    # the left-out test's own search failed: no probability for it; it is left out of the others' fits
    D2 = dict(D)
    D2["e"] = RK2_E(False, RK2_T("failed"))
    L2 = RK.loo_at(D2, ts)
    assert L2["e"] is None and L2["a"] is not None
    assert RK.in_sample_at(D2, ts, RK.estimate(RK.statements_at(D2, ts)))[1] == 4
    # another test contradicted: no probability, but the contradicted test has its own, 1 at a threshold of zero
    D3 = dict(D)
    D3["c"] = RK2_E(False, RK2_T("zero", 0.0, 0.0))
    L3 = RK.loo_at(D3, ts)
    assert L3["a"] is None and L3["e"] is None and L3["c"] == 1.0
    assert RK.in_sample_at(D3, ts, RK.estimate(RK.statements_at(D3, ts))) is None
    # a threshold above every energy: probability 0
    D4 = dict(D)
    D4["e"] = RK2_E(False, RK2_T("above", late=759375.0))
    assert RK.loo_at(D4, ts)["e"] == 0.0


def _rk2_est(med, sg, mlo, mhi, slo, shi, npm, status="fit"):
    return {"status": status, "mu": math.log(med), "sigma": sg, "median_J": med,
            "interval_mu": {"lo": math.log(mlo), "hi": math.log(mhi)}, "interval_sigma": {"lo": slo, "hi": shi},
            "np_median_J": npm, "left_out": [], "contradicted_by": []}


def test_recheck_part_b_item_1_by_hand():
    """Predictions, Part B item 1; D223 (5)."""
    Es = [_rk2_est(5000.0, 0.20, 4000.0, 6000.0, 0.10, 0.40, 5100.0),
          _rk2_est(6000.0, 0.30, 5000.0, 7500.0, 0.20, 0.55, 6200.0),
          _rk2_est(7000.0, 0.25, 6000.0, 8000.0, 0.15, 0.45, 6900.0),
          {"status": "contradicted", "left_out": [], "contradicted_by": ["x"]},
          {"status": "no_information", "left_out": ["y"], "contradicted_by": []}]
    o = RK.item1_b(Es)
    assert o["draws"] == 5 and o["with_an_estimate"] == 3
    assert o["contradicted"] == [3] and o["without_a_maximum"] == [4]
    assert o["median_J"] == 6000.0 and o["sigma"] == 0.25 and _rk2_close(o["median_share"], 6000.0 / 76741.25)
    assert [round(x, 9) for x in o["tests_interval"]["median_J"]] == [5000.0, 7500.0]
    assert o["tests_interval"]["sigma"] == [0.15, 0.45]
    assert [round(x, 9) for x in o["inputs_interval"]["median_J"]] == [5050.0, 6950.0]
    assert [round(x, 12) for x in o["inputs_interval"]["sigma"]] == [0.2025, 0.2975]
    assert _rk2_close(o["ratio_of_ends"]["tests"], 1.5) and _rk2_close(o["ratio_of_ends"]["inputs"], 6950.0 / 5050.0)
    assert _rk2_close(o["width_of_sigma"]["tests"], 0.30) and _rk2_close(o["width_of_sigma"]["inputs"], 0.095)
    assert o["np_median_J"] == 6200.0 and _rk2_close(o["np_median_over_M"], 6200.0 / 6000.0)
    # with an even number of estimates the tests' interval's ends are the medians of the ends in joules
    two = RK.item1_b(Es[:2])
    assert [round(x, 9) for x in two["tests_interval"]["median_J"]] == [4500.0, 6750.0]
    none = RK.item1_b([{"status": "contradicted", "left_out": [], "contradicted_by": ["x"]}])
    assert none["median_J"] is None and none["with_an_estimate"] == 0


def test_recheck_scores_and_the_comparator_by_hand():
    """Predictions, Part B item 3: (k + 0.5) / (n + 1) from the other fifteen; the mean log score and the Brier
    score, not clipped."""
    y = [True] * 9 + [False] * 7
    cp = RK.comparator(y)
    assert cp[0] == 8.5 / 16 and cp[15] == 9.5 / 16
    s = RK.scores(cp, y)
    assert _rk2_close(s["log"], (9 * math.log(8.5 / 16) + 7 * math.log(6.5 / 16)) / 16)
    assert round(s["log"], 4) == -0.7499 and round(s["brier"], 4) == 0.2778
    assert _rk2_close(s["brier"], (9 * (7.5 / 16) ** 2 + 7 * (9.5 / 16) ** 2) / 16)
    s2 = RK.scores([0.8, 0.3, 1.0], [True, False, False])
    assert s2["log"] == -RK2_INF and _rk2_close(s2["brier"], (0.04 + 0.09 + 1.0) / 3)
    s3 = RK.scores([0.8, 0.3, 0.0], [True, False, False])
    assert _rk2_close(s3["log"], (math.log(0.8) + math.log(0.7) + 0.0) / 3)


def test_recheck_weights_effective_number_and_moves_by_hand():
    """Predictions, Part B item 4; D223 (8)."""
    lw = [0.0, math.log(2.0), None, 0.0]                 # the third draw is contradicted: weight zero
    enter = [0, 1, 2, 4]                                 # the fourth completed draw has a test left out
    x = [1.0, 2.0, 5.0, 6.0, 3.0]
    o = RK.weighted(lw, enter, 5, {"x": x}, {"t": [0.0, 1.0, 0.0, 0.0, 0.0]})
    assert _rk2_close(o["ess"], 16.0 / 6.0) and _rk2_close(o["ess_fraction"], 16.0 / 6.0 / 5.0)
    mean = sum(x) / 5.0
    sd = math.sqrt(sum((v - mean) ** 2 for v in x) / 4.0)
    assert _rk2_close(o["moves"]["x"], ((1.0 + 2 * 2.0 + 3.0) / 4.0 - mean) / sd)
    sdt = math.sqrt((0.8 ** 2 + 4 * 0.2 ** 2) / 4.0)
    assert _rk2_close(o["contact_moves"]["t"], (0.5 - 0.2) / sdt)
    assert o["largest_contact_move"] == {"test": "t", "move": o["contact_moves"]["t"]}
    # the largest contact move is the largest in absolute value
    # t moves by 0.3 / sqrt(0.2) = 0.6708; u, at -1 on the three weighted draws and 1 on the other two, has the
    # weighted mean -1, the mean -0.2 and the variance (3 x 0.64 + 2 x 1.44) / 4 = 1.2: a move of -0.7303
    o2 = RK.weighted(lw, enter, 5, {}, {"t": [0.0, 1.0, 0.0, 0.0, 0.0], "u": [-1.0, -1.0, 1.0, 1.0, -1.0]})
    assert _rk2_close(o2["contact_moves"]["t"], 0.3 / math.sqrt(0.2))
    assert _rk2_close(o2["contact_moves"]["u"], -0.8 / math.sqrt(1.2))
    assert o2["largest_contact_move"] == {"test": "u", "move": o2["contact_moves"]["u"]}
    # an input with a gap is moved over the draws that have its value
    o3 = RK.weighted(lw, enter, 5, {"x": [1.0, 2.0, 5.0, None, 3.0]}, {})
    m3 = (1.0 + 2.0 + 5.0 + 3.0) / 4.0
    sd3 = math.sqrt(sum((v - m3) ** 2 for v in (1.0, 2.0, 5.0, 3.0)) / 3.0)
    assert _rk2_close(o3["moves"]["x"], ((1.0 + 2 * 2.0 + 3.0) / 4.0 - m3) / sd3)


def test_recheck_least_squares_recovers_exact_slopes_and_the_contact_shift():
    """Predictions, Part B item 5 (h); D223 (9): ordinary least squares with an intercept; the shift 0.6256."""
    assert round(RK.CONTACT_SHIFT, 4) == 0.6256
    X = [[0.0, 1.0], [1.0, 0.0], [2.0, 2.0], [3.0, 1.0], [1.0, 4.0], [5.0, 2.0]]
    mu = [8.0 + 0.5 * a - 0.2 * b for a, b in X]
    o = RK.sensitivity_h(mu, X)
    assert _rk2_close(o["slopes"][0], 0.5, 1e-9) and _rk2_close(o["slopes"][1], -0.2, 1e-9)
    assert _rk2_close(o["move"], math.exp(RK.CONTACT_SHIFT * 0.3) - 1.0, 1e-9)
    assert RK.sensitivity_h(mu[:3], X[:3])["move"] is None        # three draws, three coefficients: not computed
    assert RK.sensitivity_h(mu[:4], X[:4])["move"] is not None
    # noise: the residuals are orthogonal to each regressor and sum to zero
    mu2 = [m + e for m, e in zip(mu, (0.01, -0.02, 0.015, 0.0, -0.01, 0.005))]
    o2 = RK.sensitivity_h(mu2, X)
    res = [m - o2["intercept"] - o2["slopes"][0] * a - o2["slopes"][1] * b for m, (a, b) in zip(mu2, X)]
    assert abs(sum(res)) < 1e-10 and abs(sum(r * a for r, (a, b) in zip(res, X))) < 1e-10
    assert abs(sum(r * b for r, (a, b) in zip(res, X))) < 1e-10


def test_recheck_spearman_with_ties_and_infinite_values():
    """D225 (6), (9): ties share their mean rank; a zero ranks lowest and an above highest."""
    assert _rk2_close(RK.spearman([1.0, 2.0, 2.0, 4.0], [10.0, 30.0, 20.0, 40.0]), 4.5 / math.sqrt(22.5))
    assert _rk2_close(RK.spearman([0.0, 5.0, RK2_INF, 7.0], [1.0, 2.0, 4.0, 3.0]), 1.0)
    assert _rk2_close(RK.spearman([1.0, 2.0, 3.0], [3.0, 2.0, 1.0]), -1.0)
    assert RK.spearman([1.0, 2.0], [1.0, 2.0]) is None and RK.spearman([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]) is None


# --- V4's independent read, its tests 3 of 7 (written before the code they test, in scratch; moved here unchanged but for names)

RK3_INF = math.inf
RK3_REPO_RES = RES_DIR
RK3_PROP = ("M50_PT_Exp4", "M50_PP_Exp1", "M50_PP_Exp2", "M50_PP_Exp4", "M50_ST_Exp3", "M50_ST_Exp4", "M50_SP_Exp1",
        "M50_SP_Exp2", "M50_SP_Exp3")


def RK3_T(status, lo=None, hi=None, late=None):
    return {"status": status, "lo_J": lo, "hi_J": hi, "late_J": late}


def RK3_N(status, lo=None, hi=None, at=False):
    return {"status": status, "lo_J": lo, "hi_J": hi, "at_threshold": at}


def RK3_E(prop, thr, need=None):
    return {"propagated": prop, "threshold": thr, "need": need}


def _rk3_close(a, b, tol=1e-12):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def _rk3_raises(kind, f, *a, **k):
    try:
        f(*a, **k)
    except kind:
        return True
    return False


def _rk3_draw(k=1.0, at=(), step=450.0):
    """Sixteen made-up searches: thresholds 4000 J and up in the tests' order, each 1 % wide; a propagated test's need
    a fifth above its threshold, or the threshold itself for the tests named in `at`."""
    Pi = {}
    for j, t in enumerate(RK.TESTS16):
        lo = k * (4000.0 + step * j)
        thr = RK3_T("bracket", lo, lo * 1.01, lo)
        if t in RK3_PROP:
            nlo = lo if t in at else 1.2 * lo
            Pi[t] = RK3_E(True, thr, RK3_N("bracket", nlo, nlo * 1.01, t in at))
        else:
            Pi[t] = RK3_E(False, thr)
    return Pi


def test_recheck_connection_and_scales_by_hand():
    """Predictions, item 5 (e), (f), (g); D223 (9)."""
    assert RK.connection_of("M50_PT_Exp1") == "parallel" and RK.connection_of("M50_PP_Exp3") == "parallel"
    assert RK.connection_of("M50_ST_Exp2") == "series" and RK.connection_of("M50_SP_Exp4") == "series"
    assert _rk3_raises(ValueError, RK.connection_of, "M50_XT_Exp1")
    tests = ["M50_PT_Exp1", "M50_PP_Exp1", "M50_PP_Exp2", "M50_ST_Exp1", "M50_SP_Exp1", "M50_SP_Exp2"]
    ejected = dict(zip(tests, (100.0, 200.0, 400.0, 800.0, 1600.0, 3200.0)))        # median (400 + 800) / 2 = 600
    ratios = dict(zip(tests, (0.9, 1.6, None, None, 1.1, None)))
    sc = RK.scales_of(ejected, ratios, tests)
    assert sc["ejected_median_J"] == 600.0
    assert all(_rk3_close(sc["e"][t], 600.0 / ejected[t]) for t in tests)
    assert [sc["f"][t] for t in tests] == [0.9, 1.6, 1.0, 1.0, 1.1, 1.0]
    want = [0.9, 1.6, math.sqrt(0.9 * 1.6), 1.1, 1.1, 1.1]                           # the connection's geometric mean
    assert all(_rk3_close(sc["f_connection"][t], w) for t, w in zip(tests, want))
    # a connection none of whose tests has a ratio has no mean to give: an error, not a silent 1
    assert _rk3_raises(ValueError, RK.scales_of, ejected, dict(zip(tests, (0.9, None, None, None, None, None))), tests)


def test_recheck_sensitivities_at_a_draw_use_the_registered_statements():
    """Item 5 (a) to (g) at one joint draw: each is the fit of the statements under its own change."""
    tests = list(RK.TESTS16)
    Pi = _rk3_draw(at=("M50_ST_Exp4",))
    ejected = {t: 100000.0 + 5000.0 * j for j, t in enumerate(tests)}
    ratios = {t: (1.0 + 0.01 * j if j % 2 else None) for j, t in enumerate(tests)}
    sc = RK.scales_of(ejected, ratios, tests)
    s = RK.sensitivities_at(Pi, tests, sc)
    assert sorted(s) == ["a", "b", "c", "d", "e", "f", "f_connection", "g_parallel", "g_series"]
    for name in "abcd":
        want = RK.estimate(RK.statements_at(Pi, tests, change=name), full=False)
        assert s[name]["status"] == want["status"] and s[name]["mu"] == want["mu"], name
    assert len({s[n]["mu"] for n in "abcd"}) == 4                    # the four changes are four different fits
    for name in ("e", "f", "f_connection"):
        want = RK.estimate(RK.statements_at(Pi, tests, scale=sc[name]), full=False)
        assert s[name]["mu"] == want["mu"] and s[name]["sigma"] == want["sigma"], name
    par = [t for t in tests if t[4] == "P"]
    ser = [t for t in tests if t[4] == "S"]
    assert len(par) == 8 and len(ser) == 8
    assert s["g_parallel"]["mu"] == RK.estimate(RK.statements_at(Pi, par), full=False)["mu"]
    assert s["g_series"]["mu"] == RK.estimate(RK.statements_at(Pi, ser), full=False)["mu"]
    assert s["g_parallel"]["mu"] != s["g_series"]["mu"]
    # energies all multiplied by one factor: the median moves by that factor and the spread stays
    base = RK.estimate(RK.statements_at(Pi, tests), full=False)
    two = RK.sensitivities_at(Pi, tests, {"e": {t: 2.0 for t in tests}, "f": {}, "f_connection": {}})
    assert _rk3_close(two["e"]["mu"], base["mu"] + math.log(2.0), 1e-7) and _rk3_close(two["e"]["sigma"], base["sigma"], 1e-6)
    assert _rk3_close(two["f"]["mu"], base["mu"], 1e-12)


def _rk3_est(median=None, sigma=None, status="fit"):
    return {"status": status, "median_J": median, "sigma": sigma, "mu": None if median is None else math.log(median)}


def test_recheck_item_5_over_the_draws_by_hand():
    """Item 5: each sensitivity's median over the draws at which its own fit has an estimate; the move M_s / M - 1."""
    names = ("a", "b", "c", "d", "e", "f", "f_connection", "g_parallel", "g_series")
    rows = [(900.0, 0.1), (1100.0, 0.3), (1300.0, 0.2)]
    sens = [{n: _rk3_est(m, s) for n in names} for m, s in rows] + [{n: _rk3_est(status="contradicted") for n in names}]
    for k, sg in enumerate((0.10, 0.15, 0.20)):
        sens[k]["c"] = _rk3_est(1000.0 + 50.0 * k, sg)                                   # median 1050, spread 0.15
        sens[k]["e"] = _rk3_est(1400.0, 0.5)
    sens[0]["g_parallel"], sens[1]["g_parallel"] = _rk3_est(1200.0, 0.2), _rk3_est(1400.0, 0.4)
    sens[2]["g_parallel"] = _rk3_est(status="one_sided_data")
    sens[0]["g_series"] = _rk3_est(1000.0, 0.3)
    sens[1]["g_series"] = sens[2]["g_series"] = _rk3_est(status="no_information")
    for k in range(3):
        sens[k]["d"] = _rk3_est(status="one_sided_data")
    sens[2]["b"] = _rk3_est(1300.0, 0.0, status="zero_sigma")          # an estimate without spread counts
    o = RK.item5_b(sens, 1000.0, 0.2, 140000.0)
    assert o["b"]["draws"] == 3 and o["b"]["median_J"] == 1100.0 and _rk3_close(o["b"]["sigma"], 0.1)
    assert o["a"]["draws"] == 3 and o["a"]["median_J"] == 1100.0 and _rk3_close(o["a"]["move"], 0.1)
    assert _rk3_close(o["a"]["sigma"], 0.2)
    assert o["c"]["median_J"] == 1050.0 and _rk3_close(o["c"]["move"], 0.05) and _rk3_close(o["c"]["fall_of_sigma"], 0.25)
    assert _rk3_close(o["e"]["move"], 0.4) and _rk3_close(o["e"]["median_share"], 0.01) and _rk3_close(o["e"]["sigma_over_S"], 2.5)
    assert o["d"] == {"draws": 0, "median_J": None, "sigma": None, "move": None}
    g = o["g"]
    assert g["draws"] == [2, 1] and g["parallel_J"] == 1300.0 and g["series_J"] == 1000.0
    assert _rk3_close(g["parallel_over_series"], 1.3)
    # with no spread at the centre the fall and the ratio of spreads are not said
    z = RK.item5_b(sens, 1000.0, 0.0, 140000.0)
    assert z["c"]["fall_of_sigma"] is None and z["e"]["sigma_over_S"] is None and _rk3_close(z["c"]["move"], 0.05)


def _rk3_arch(prop, pulse_of=None, k=None):
    a = {"propagated": prop, "xs_240": None}
    if k is not None:
        a["xs_240"] = {"need": {"by_step16s_rule_from_the_archives_runs": {"lo_J": k * pulse_of[0],
                                                                           "hi_J": k * pulse_of[1]}}}
    return a


def test_recheck_sensitivity_i_takes_the_needs_alone():
    """Item 5 (i): the propagated tests with a need over 240 s in the archive and a need's bracket in the nominal
    search; their needs under the pulse fitted alone, and under 240 s fitted alone."""
    nominal = {"A": RK3_E(True, RK3_T("bracket", 900.0, 909.0, 900.0), RK3_N("bracket", 1000.0, 1010.0)),
               "B": RK3_E(True, RK3_T("bracket", 1900.0, 1919.0, 1900.0), RK3_N("bracket", 2000.0, 2020.0)),
               "C": RK3_E(True, RK3_T("bracket", 2900.0, 2929.0, 2900.0), RK3_N("bracket", 3000.0, 3030.0)),
               "D": RK3_E(True, RK3_T("bracket", 3900.0, 3939.0, 3900.0), RK3_N("above", 900000.0)),
               "F": RK3_E(False, RK3_T("bracket", 4900.0, 4949.0, 4900.0))}
    archive = {"A": _rk3_arch(True, (1000.0, 1010.0), 2.0), "B": _rk3_arch(True, (2000.0, 2020.0), 2.0),
               "C": _rk3_arch(True), "D": _rk3_arch(True, (4000.0, 4040.0), 2.0), "F": _rk3_arch(False)}
    o = RK.sensitivity_i(archive, nominal, ["A", "B", "C", "D", "F"])
    assert o["tests"] == ["A", "B"]
    want = RK.fit([(1000.0, 1010.0), (2000.0, 2020.0)])
    assert o["pulse"]["mu"] == want["mu"] and o["pulse"]["sigma"] == want["sigma"]
    assert _rk3_close(o["median_higher_by"], 1.0, 1e-6) and _rk3_close(o["spread_ratio"], 1.0, 1e-5)
    # the brackets over 240 s are the archive's, not the pulse's: widen B's alone and the spread grows
    archive["B"] = _rk3_arch(True, (2000.0, 2020.0), 4.0)
    o2 = RK.sensitivity_i(archive, nominal, ["A", "B", "C", "D", "F"])
    assert o2["spread_ratio"] > 1.5 and o2["median_higher_by"] > 1.0
    assert o2["over_240_s"]["mu"] == RK.fit([(2000.0, 2020.0), (8000.0, 8080.0)])["mu"]


def test_recheck_curves_of_item_2_by_hand():
    """Item 2; D223 (6)."""
    assert len(RK.ENERGIES_J) == 77 and RK.ENERGIES_J[0] == 1000.0 and RK.ENERGIES_J[-1] == 20000.0
    assert RK.ENERGIES_J[1] == 1250.0
    c = RK.curve_at(0.0, 1.0, [1.0, math.e, 0.0, RK3_INF])
    assert _rk3_close(c[0], 0.5) and _rk3_close(c[1], 1.0 - 0.8413447460685429, 1e-12) and c[2] == 1.0 and c[3] == 0.0
    # the cells' values: the upper end of a cell that starts at zero, the middle in the logarithm, the lower end of
    # a cell with no upper end: 100, 200 and 400 J with masses 0.2, 0.5 and 0.3
    cells, mass = [(0.0, 100.0), (100.0, 400.0), (400.0, RK3_INF)], [0.2, 0.5, 0.3]
    got = RK.np_curve_at(cells, mass, [50.0, 100.0, 150.0, 200.0, 201.0, 400.0, 401.0])
    assert all(_rk3_close(a, b) for a, b in zip(got, [1.0, 1.0, 0.8, 0.8, 0.3, 0.3, 0.0])), got
    # a band: the 2.5 and 97.5 percentiles, energy by energy
    lo, hi = RK.band_of([[0.5, 0.1], [0.8, 0.2], [0.2, 0.6]])
    assert _rk3_close(lo[0], 0.2 + 0.05 * 0.3) and _rk3_close(hi[0], 0.5 + 0.95 * 0.3)
    assert _rk3_close(lo[1], 0.1 + 0.05 * 0.1) and _rk3_close(hi[1], 0.2 + 0.95 * 0.4)


def test_recheck_combined_interval_of_one_draw_is_its_profile_interval():
    """Item 1's one rule: the 2.5 % and 97.5 % points of the mean of the draws' confidence curves. With one draw the
    points are where twice the profile's fall is 1.96 squared, which is the draw's own 95 % interval."""
    tests = list(RK.TESTS16)
    st1, st2 = RK.statements_at(_rk3_draw(), tests), RK.statements_at(_rk3_draw(1.5), tests)
    e1, e2 = RK.estimate(st1), RK.estimate(st2)
    assert e1["interval_mu"]["one_sided"] is None and e1["interval_sigma"]["one_sided"] is None
    one = RK.combined_b([(st1["S"], e1)])
    assert one["draws"] == 1
    assert _rk3_close(one["mu"][0], e1["interval_mu"]["lo"], 1e-7) and _rk3_close(one["mu"][1], e1["interval_mu"]["hi"], 1e-7)
    assert _rk3_close(one["sigma"][0], e1["interval_sigma"]["lo"], 1e-6)
    assert _rk3_close(one["sigma"][1], e1["interval_sigma"]["hi"], 1e-6)
    assert _rk3_close(one["median_J"][0], math.exp(one["mu"][0])) and _rk3_close(one["median_J"][1], math.exp(one["mu"][1]))
    two = RK.combined_b([(st1["S"], e1), (st2["S"], e2)])
    assert two["draws"] == 2
    assert e1["interval_mu"]["lo"] < two["mu"][0] < e2["interval_mu"]["lo"]
    assert e1["interval_mu"]["hi"] < two["mu"][1] < e2["interval_mu"]["hi"]
    assert RK.combined_b([]) is None


def test_recheck_a_replicate_is_the_quantiles_of_the_draws_curves():
    """Item 2's replicates (D223 (6)): sigma_b the u-th quantile of the draw's curve of sigma, mu_b the v-th quantile
    of its curve of mu at that sigma; a draw without spread holds half of its curve of sigma at zero."""
    tests = list(RK.TESTS16)
    st = RK.statements_at(_rk3_draw(), tests)
    e = RK.estimate(st)
    mu, sg = RK.replicate_at(st["S"], e, 0.5, 0.5)
    assert _rk3_close(sg, e["sigma"], 1e-6) and _rk3_close(mu, e["mu"], 1e-6)
    mu, sg = RK.replicate_at(st["S"], e, 0.975, 0.5)
    assert _rk3_close(sg, e["interval_sigma"]["hi"], 1e-6)
    mu, sg = RK.replicate_at(st["S"], e, 0.5, 0.975)
    top = RK.loglik(st["S"], e["mu"], e["sigma"])
    assert mu > e["mu"] and _rk3_close(2.0 * (top - RK.loglik(st["S"], mu, sg)), 1.959963984540054 ** 2, 1e-5)
    flat = [(1000.0, 1010.0)] * 3
    z = RK.estimate({"tests": ["a", "b", "c"], "S": flat, "kind": ["interval"] * 3, "nothing": [], "left_out": [],
                     "impossible": []})
    assert z["status"] == "zero_sigma"
    mu, sg = RK.replicate_at(flat, z, 0.3, 0.5)
    assert sg == 0.0 and math.log(1000.0) <= mu <= math.log(1010.0)
    assert RK.replicate_at(flat, z, 0.5, 0.5)[1] == 0.0 and RK.replicate_at(flat, z, 0.6, 0.5)[1] > 0.0


def test_recheck_part_b_puts_the_draws_together():
    """The parts over the joint draws: only the first n draws enter; a contradicted draw has no estimate, no part in
    the medians or the mixture, the weight zero, and is named; the leave-one-out probability of a test is its mean
    over the draws that give one; the in-sample count is the mean over the draws with an estimate."""
    tests = list(RK.TESTS16)
    draws = [_rk3_draw(), _rk3_draw(1.1, at=("M50_ST_Exp4",)), _rk3_draw(0.9), _rk3_draw(3.0)]
    draws[2]["M50_PT_Exp1"] = RK3_E(False, RK3_T("zero", 0.0, 0.0, None))              # contradicts: no propagation at 0 J
    P = {(i, t): draws[i][t] for i in range(4) for t in tests}
    ejected = {t: 100000.0 + 5000.0 * j for j, t in enumerate(tests)}
    ratios = {t: (1.0 + 0.01 * j if j % 2 else None) for j, t in enumerate(tests)}
    inputs = {"k_r": [1.0, 2.0, 4.0], "T_ign_C": [150.0, None, 170.0]}
    lnh = {t: [0.1 * j, 0.2, 0.3 + 0.01 * j] for j, t in enumerate(tests)}
    B = RK.part_b(P, tests, 3, ejected, ratios, inputs, lnh)
    assert B["n"] == 3 and len(B["draws"]) == 3
    est = [RK.estimate(RK.statements_at(draws[i], tests)) for i in range(3)]
    assert [d["est"]["status"] for d in B["draws"]] == ["fit", "fit", "contradicted"]
    assert B["draws"][2]["est"]["contradicted_by"] == ["M50_PT_Exp1"]
    i1 = RK.item1_b(est)
    assert B["item1"]["median_J"] == i1["median_J"] and B["item1"]["contradicted"] == [2]
    assert _rk3_close(B["item1"]["median_J"], 0.5 * (est[0]["median_J"] + est[1]["median_J"]))
    c = RK.combined_b([(RK.statements_at(draws[i], tests)["S"], est[i]) for i in range(2)])
    assert B["combined"]["mu"] == c["mu"] and B["combined"]["draws"] == 2
    # leave-one-out: PT_Exp1 has a probability at all three draws (its own zero threshold contradicts no other
    # test: p = 1 there); every other test only at the first two, the third having PT_Exp1 contradicted
    l0, l1, l2 = (RK.loo_at(draws[i], tests) for i in range(3))
    assert l2["M50_PT_Exp1"] == 1.0 and l2["M50_PT_Exp2"] is None
    i3 = B["item3"]
    k = tests.index("M50_PT_Exp1")
    assert i3["draws_used"][k] == 3 and _rk3_close(i3["p"][k], (l0["M50_PT_Exp1"] + l1["M50_PT_Exp1"] + 1.0) / 3.0)
    k = tests.index("M50_SP_Exp2")
    assert i3["draws_used"][k] == 2 and _rk3_close(i3["p"][k], 0.5 * (l0["M50_SP_Exp2"] + l1["M50_SP_Exp2"]))
    y = [t in RK3_PROP for t in tests]
    assert i3["outcomes"] == y and i3["observed"] == 9
    assert _rk3_close(i3["loo"]["log"], RK.scores(i3["p"], y)["log"])
    assert _rk3_close(i3["comparator"]["log"], -0.7498880528786827) and _rk3_close(i3["comparator"]["brier"], 0.27783203125)
    assert _rk3_close(i3["difference_log"], i3["loo"]["log"] - i3["comparator"]["log"])
    ins = [RK.in_sample_at(draws[i], tests, est[i]) for i in range(2)]
    assert _rk3_close(i3["in_sample_expected"], 0.5 * (ins[0][0] + ins[1][0])) and i3["in_sample_draws"] == 2
    # item 4: all three draws enter, the contradicted one with the weight zero
    w = RK.weighted([est[0]["log_weight"], est[1]["log_weight"], None], [0, 1, 2], 3, inputs, lnh)
    assert B["item4"]["entered"] == 3 and B["item4"]["contradicted"] == 1
    assert B["item4"]["ess_fraction"] == w["ess_fraction"] and B["item4"]["moves"] == w["moves"]
    raw = RK.weighted([est[0]["loglik"], est[1]["loglik"], None], [0, 1, 2], 3, inputs, lnh)
    assert B["item4"]["raw"]["ess_fraction"] == raw["ess_fraction"] != w["ess_fraction"]
    # item 5 and (h)
    sc = RK.scales_of(ejected, ratios, tests)
    s5 = RK.item5_b([RK.sensitivities_at(draws[i], tests, sc) for i in range(3)], i1["median_J"], i1["sigma"],
                    sc["ejected_median_J"])
    assert B["item5"]["a"] == s5["a"] and B["item5"]["e"] == s5["e"] and B["item5"]["g"] == s5["g"]
    assert B["item5"]["h"]["draws"] == 2 and B["item5"]["h"]["move"] is None       # two draws, seventeen coefficients
    # item 2: the curve at the central values, and the inputs' band over the two draws' own curves
    i2 = B["item2"]
    assert i2["curve"] == RK.curve_at(math.log(i1["median_J"]), i1["sigma"], RK.ENERGIES_J)
    both = [RK.curve_at(est[i]["mu"], est[i]["sigma"], RK.ENERGIES_J) for i in range(2)]
    assert i2["inputs_band"] == list(RK.band_of(both))
    # the contradicted draw first: the draws with an estimate are still the other two, whatever their places
    order = [draws[2], draws[0], draws[1]]
    B3 = RK.part_b({(i, t): order[i][t] for i in range(3) for t in tests}, tests, 3, ejected, ratios, inputs, lnh)
    assert B3["item1"]["contradicted"] == [0] and B3["combined"]["draws"] == 2
    assert _rk3_close(B3["combined"]["mu"][1], B["combined"]["mu"][1]) and B3["item5"]["h"]["draws"] == 2
    # a test left out by a failed search: the draw keeps its other tests, and is left out of the weights
    draws[1]["M50_PP_Exp3"] = RK3_E(False, RK3_T("failed"))
    P = {(i, t): draws[i][t] for i in range(4) for t in tests}
    B2 = RK.part_b(P, tests, 3, ejected, ratios, inputs, lnh)
    assert B2["draws"][1]["est"]["left_out"] == ["M50_PP_Exp3"] and B2["draws"][1]["est"]["status"] == "fit"
    assert B2["item4"]["entered"] == 2 and B2["item4"]["left_out"] == [1]
    assert B2["item3"]["in_sample_draws"] == 1 and B2["item3"]["in_sample_left_out"] == [1]
    assert B2["item3"]["draws_used"][tests.index("M50_PP_Exp3")] == 1


def test_recheck_the_nominal_draw_gives_the_numbers_pushed_on_12_december():
    """The nominal draw's sixteen recorded searches, replayed and fitted by this code, against the file the analysis
    wrote and pushed (D224): the same statements, and the same numbers to a different route's tolerance."""
    nom, faults = RK.nominal_of(RK3_REPO_RES)
    assert faults == [] and sorted(nom) == sorted(RK.TESTS16)
    ref = json.load(open(os.path.join(RK3_REPO_RES, "stage18_partb_nominal.json")))["nominal"]
    tests = list(RK.TESTS16)
    archive = RK.archive_of(RK3_REPO_RES)
    r = RK.item2_a(archive, nom, tests)
    for t in tests:
        want = ref["ratios"]["tests"][t]
        assert r["tests"][t]["of"] == want["of"], t
        assert want["ratio"] is None or _rk3_close(r["tests"][t]["ratio"], want["ratio"], 1e-12), t
    sc = RK.scales_of({t: archive[t]["E_e_J"] for t in tests}, {t: r["tests"][t]["ratio"] for t in tests}, tests)
    assert _rk3_close(sc["ejected_median_J"], 140284.39482169863, 1e-13)
    st = RK.statements_at(nom, tests)
    assert all(_rk3_close(a, b, 1e-12) for (a, _), b in zip(st["S"], ref["draw"]["statements"]["lo"]))
    assert all(a == b or _rk3_close(a, b, 1e-12) for (_, a), b in
               zip(st["S"], [RK3_INF if h is None else h for h in ref["draw"]["statements"]["hi"]]))
    e = RK.estimate(st)
    f = ref["draw"]["fit"]
    assert _rk3_close(e["mu"], f["mu"], 1e-6) and _rk3_close(e["sigma"], f["sigma"], 1e-5) and _rk3_close(e["loglik"], f["loglik"], 1e-8)
    assert _rk3_close(e["log_weight"], f["log_weight"], 1e-8)
    assert _rk3_close(e["interval_mu"]["lo"], f["interval_mu"]["lo"], 1e-8)
    assert _rk3_close(e["interval_sigma"]["hi"], f["interval_sigma"]["hi"], 1e-8)
    assert _rk3_close(e["np_median_J"], f["np"]["median_J"], 1e-12)
    loo = RK.loo_at(nom, tests)
    for t in tests:
        assert _rk3_close(loo[t], ref["draw"]["loo"][t]["p"], 1e-5), t
    y = [nom[t]["propagated"] for t in tests]
    s = RK.scores([loo[t] for t in tests], y)
    assert _rk3_close(s["log"], -1.120070531154602, 1e-5) and _rk3_close(s["brier"], 0.28050386627662804, 1e-5)
    assert _rk3_close(RK.in_sample_at(nom, tests, e)[0], 6.837162716403613, 1e-5)
    sens = RK.sensitivities_at(nom, tests, sc)
    for name, want in ref["draw"]["sens"].items():
        assert _rk3_close(sens[name]["median_J"], want["median_J"], 1e-5), name
        assert _rk3_close(sens[name]["sigma"], want["sigma"], 1e-4), name
    i = RK.sensitivity_i(archive, nom, tests)
    assert i["tests"] == ref["i"]["tests"]
    assert _rk3_close(i["median_higher_by"], 0.120372299108779, 1e-5) and _rk3_close(i["spread_ratio"], 1.989193773277457, 1e-4)
    one = RK.combined_b([(st["S"], e)])
    assert _rk3_close(one["median_J"][0], 4657.786045908011, 1e-6) and _rk3_close(one["median_J"][1], 6533.688638195173, 1e-6)


# --- V4's independent read, its tests 4 of 7 (written before the code they test, in scratch; moved here unchanged but for names)

RK4_INF = math.inf
RK4_REPO_RES = RES_DIR
RK4_Z80 = 0.8416212335729143            # Phi(Z80) = 0.8


def _rk4_close(a, b, tol=1e-12):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


# f = x1 + 2 x2 on four rows. A: x1 = 0 1 0 1, x2 = 0 0 1 1; B: x1 = 1 0 1 0, x2 = 1 1 0 0.
RK4_FA, RK4_FB = [0.0, 1.0, 2.0, 3.0], [3.0, 2.0, 1.0, 0.0]
RK4_FAB1, RK4_FAB2 = [1.0, 0.0, 3.0, 2.0], [2.0, 3.0, 0.0, 1.0]     # A with x1 from B; A with x2 from B


def test_recheck_stage_17s_estimator_by_hand():
    """D198 (1), D199 (1): first-order = mean of (f(B) - f0)(f(A_B) - f(A)) over the variance, f0 the mean of every
    output of the samples; total = mean of (f(A) - f(A_B))^2 over twice the variance; the variance over the outputs
    of A and B together with the divisor 2n - 1. Here the variance is 10/7 and f0 = 1.5; the products for the first
    input are 1.5, -0.5, -0.5, 1.5 (mean 0.5) and for the second 3, 1, 1, 3 (mean 2)."""
    s = RK.shares_of(RK4_FA, RK4_FB, [RK4_FAB1, RK4_FAB2])
    assert _rk4_close(s["variance"], 10.0 / 7.0) and _rk4_close(s["mean"], 1.5) and s["used"] == 4 and s["left_out"] == 0
    assert _rk4_close(s["first_order"][0], 0.35) and _rk4_close(s["first_order"][1], 1.4)
    assert _rk4_close(s["total"][0], 0.35) and _rk4_close(s["total"][1], 1.4)
    # a row with no number in any one sample is left out of all of them
    for bad in (None, RK4_INF, float("nan")):
        s2 = RK.shares_of(RK4_FA + [9.0], RK4_FB + [9.0], [RK4_FAB1 + [bad], RK4_FAB2 + [9.0]])
        assert s2["used"] == 4 and s2["left_out"] == 1 and _rk4_close(s2["first_order"][1], 1.4)
        assert _rk4_close(s2["variance"], 10.0 / 7.0)
    # centred: a constant added to every output moves nothing
    k = 1.0e6
    s3 = RK.shares_of([v + k for v in RK4_FA], [v + k for v in RK4_FB], [[v + k for v in RK4_FAB1], [v + k for v in RK4_FAB2]])
    assert _rk4_close(s3["first_order"][0], 0.35, 1e-9) and _rk4_close(s3["total"][1], 1.4, 1e-9)
    # where the mixed sample lies away from A and B, f0 is the mean of every output: A = 0 1, B = 1 3, A_B = 2 2 give
    # f0 = 1.5, the variance 4.75 / 3, the products -1 and 1.5, so 0.25 / (4.75 / 3) = 3/19; the total 15/19
    s4 = RK.shares_of([0.0, 1.0], [1.0, 3.0], [[2.0, 2.0]])
    assert _rk4_close(s4["mean"], 1.5) and _rk4_close(s4["first_order"][0], 3.0 / 19.0)
    assert _rk4_close(s4["total"][0], 15.0 / 19.0)


def test_recheck_the_margins_shares_by_hand():
    """Item 2: the variance of the margin is sigma*^2 + V; D's share sigma*^2 / (sigma*^2 + V); the shares of the
    groups are the estimator's on ln EX times V / (sigma*^2 + V). With V = 10/7 and sigma* = 1: D 7/17, the first
    group 0.35 x 10/17, the second 1.4 x 10/17. A row with a threshold of zero or above in any sample is left out."""
    e = lambda f: [math.exp(v) for v in f]
    m = RK.margin_c(e(RK4_FA), e(RK4_FB), [e(RK4_FAB1), e(RK4_FAB2)], 1.0)
    assert _rk4_close(m["variance_of_ln_EX"], 10.0 / 7.0) and _rk4_close(m["share_of_D"], 7.0 / 17.0)
    assert _rk4_close(m["first_order"][0], 0.35 * 10.0 / 17.0) and _rk4_close(m["first_order"][1], 1.4 * 10.0 / 17.0)
    assert _rk4_close(m["total"][0], 0.35 * 10.0 / 17.0) and _rk4_close(m["total"][1], 1.4 * 10.0 / 17.0)
    assert m["rows_used"] == 4 and m["rows_left_out"] == 0
    for bad in (0.0, RK4_INF, None):
        m2 = RK.margin_c(e(RK4_FA) + [bad], e(RK4_FB) + [5.0], [e(RK4_FAB1) + [5.0], e(RK4_FAB2) + [5.0]], 1.0)
        assert m2["rows_used"] == 4 and m2["rows_left_out"] == 1 and _rk4_close(m2["share_of_D"], 7.0 / 17.0)
    # no spread of D: D owns nothing of the margin
    assert RK.margin_c(e(RK4_FA), e(RK4_FB), [e(RK4_FAB1), e(RK4_FAB2)], 0.0)["share_of_D"] == 0.0


def test_recheck_the_outcomes_shares_by_hand():
    """Item 3. With D certain at 100 J the outcome is fixed by the thresholds: g = 1 below 100 J and 0 above.
    gA = 1 0 1 0, gB = 0 1 1 0, g(AB1) = 1 1 0 0, g(AB2) = 0 0 1 0: P = 1/2, the variance 1/4, f0 = 7/16.
    First group: products 0, 0.5625, -0.5625, 0, so 0; total (0 + 1 + 1 + 0) / 4 / (2 x 1/4) = 1.
    Second group: products 0.4375, 0, 0, 0 (mean 0.109375), so 0.4375; total (1 + 0 + 0 + 0) / 4 / (1/2) = 1/2.
    D, being certain, owns nothing."""
    A, B = [50.0, 150.0, 50.0, 150.0], [150.0, 50.0, 50.0, 150.0]
    AB1, AB2 = [50.0, 50.0, 150.0, 150.0], [150.0, 150.0, 50.0, 150.0]
    o = RK.outcome_c(A, B, [AB1, AB2], math.log(100.0), 0.0)
    assert o["P"] == 0.5 and o["rows_used"] == 4 and o["rows_left_out"] == 0
    assert _rk4_close(o["first_order"][0], 0.0) and _rk4_close(o["first_order"][1], 0.4375)
    assert _rk4_close(o["total"][0], 1.0) and _rk4_close(o["total"][1], 0.5)
    assert _rk4_close(o["D_first_order"], 0.0) and _rk4_close(o["D_total"], 0.0)
    # thresholds of zero and above enter through g (1 and 0); a failed row is left out of every sample
    o2 = RK.outcome_c([0.0, 150.0, 50.0, RK4_INF, 60.0], [150.0, 50.0, 0.0, 150.0, None],
                      [AB1 + [60.0], AB2 + [60.0]], math.log(100.0), 0.0)
    assert o2["rows_used"] == 4 and o2["rows_left_out"] == 1 and o2["P"] == 0.5
    assert _rk4_close(o2["first_order"][1], 0.4375) and _rk4_close(o2["total"][0], 1.0)
    # D's own shares with a spread: a pool of two draws with g = 0.2 and 0.5. The mean over the pairs of the
    # smaller g is (0.2 + 0.2 + 0.2 + 0.5) / 4 = 0.275; P = 0.35; the variance 0.2275
    o3 = RK.outcome_c([math.exp(RK4_Z80)], [1.0], [[1.0]], 0.0, 1.0)
    assert _rk4_close(o3["P"], 0.35, 1e-12)
    assert _rk4_close(o3["D_first_order"], (0.275 - 0.35 ** 2) / 0.2275, 1e-10)
    assert _rk4_close(o3["D_total"], (0.2 * 0.8 + 0.25) / 2.0 / 0.2275, 1e-10)
    # the group's total share where g lies between 0 and 1: half of |0.2 - 0.5| over the variance
    assert _rk4_close(o3["total"][0], 0.5 * 0.3 / 0.2275, 1e-10)


def test_recheck_the_quadratures_nodes_by_hand():
    """Gauss-Legendre: two nodes at -/+ 1/sqrt(3) with weights of one; eight nodes take x^14 exactly (2/15) and not
    x^16 (2/17)."""
    x, w = RK._gauss(2)
    assert _rk4_close(sorted(x)[0], -1.0 / math.sqrt(3.0), 1e-15) and _rk4_close(sorted(x)[1], 1.0 / math.sqrt(3.0), 1e-15)
    assert _rk4_close(w[0], 1.0, 1e-15) and _rk4_close(w[1], 1.0, 1e-15)
    x, w = RK._gauss(8)
    assert len(x) == 8 and _rk4_close(sum(w), 2.0, 1e-14)
    assert _rk4_close(sum(b * a ** 14 for a, b in zip(x, w)), 2.0 / 15.0, 1e-13)
    assert abs(sum(b * a ** 16 for a, b in zip(x, w)) - 2.0 / 17.0) > 1e-8


def _rk4_riemann(pool, mu, sigma, reach, factor, n=400000):
    """Item 4 by the plainest sum, for the test alone: readings laid evenly, each weighted by the probability that D
    lies within its reach."""
    F = lambda d: 0.0 if d <= 0.0 else 0.5 * math.erfc(-(math.log(d) - mu) / (sigma * math.sqrt(2.0)))
    g = [1.0 - F(e) for e in pool]
    P = sum(g) / len(g)
    if factor:
        r = math.log(reach)
        lo, hi = mu - 12.0 * sigma - r, mu + 12.0 * sigma + r
        win = lambda x: (math.exp(x - r), math.exp(x + r))
    else:
        r = reach
        lo, hi = -r, math.exp(mu + 12.0 * sigma) + r
        win = lambda x: (max(x - r, 0.0), x + r)
    h = (hi - lo) / n
    num = 0.0
    for k in range(n):
        a_, b_ = win(lo + (k + 0.5) * h)
        Fa, Fb = F(a_), F(b_)
        a = Fb - Fa
        if a <= 0.0:
            continue
        b = sum(max(0.0, Fb - max(Fa, 1.0 - gi)) for gi in g) / len(g)
        num += h * b * (1.0 - b / a)
    return num / (2.0 * r) / (P * (1.0 - P))


def test_recheck_what_knowing_d_leaves_at_its_two_ends_and_against_a_plain_sum():
    """Item 4: "a reach of nothing leaves one less D's first-order share and a reach without end leaves one"."""
    pool = [4000.0, 5000.0, 5200.0, 7000.0, 9000.0, 0.0, RK4_INF]
    mu, sigma = math.log(5600.0), 0.3
    o = RK.outcome_c(pool[:4], pool[4:] + [6000.0], [[6000.0] * 4], mu, sigma)
    whole = pool + [6000.0]
    d_first = RK.outcome_c(whole[:4], whole[4:], [[6000.0] * 4], mu, sigma)["D_first_order"]
    assert _rk4_close(RK.left_c(whole, mu, sigma, 1.0e-3, False), 1.0 - d_first, 1e-6)
    assert _rk4_close(RK.left_c(whole, mu, sigma, 1.0e10, False), 1.0, 1e-5)
    assert _rk4_close(RK.left_c(whole, mu, sigma, 1.0 + 1.0e-9, True), 1.0 - d_first, 1e-6)
    # for a factor the reach is counted in the logarithm, where a factor of 1e8 is 18.4 against a spread of 0.3:
    # what is short of one is the readings at the two ends of D's range, a fixed amount over twice the reach
    f8, f16, f300 = (RK.left_c(whole, mu, sigma, f, True) for f in (1.0e8, 1.0e16, 1.0e300))
    assert 1.0e-3 < 1.0 - f8 < 1.0e-2 and _rk4_close((1.0 - f8) / (1.0 - f16), 2.0, 1e-9) and 0.0 < 1.0 - f300 < 1.0e-4
    # more reach leaves more
    v = [RK.left_c(whole, mu, sigma, r, False) for r in (250.0, 500.0, 1000.0, 2000.0, 4000.0)]
    assert all(a < b for a, b in zip(v, v[1:])) and 1.0 - d_first < v[0] and v[-1] < 1.0
    # against the plain sum, in joules and for a factor
    three = [5000.0, 5600.0, 7000.0]
    assert _rk4_close(RK.left_c(three, mu, sigma, 1000.0, False), _rk4_riemann(three, mu, sigma, 1000.0, False), 2e-6)
    assert _rk4_close(RK.left_c(three, mu, sigma, 1.5, True), _rk4_riemann(three, mu, sigma, 1.5, True), 2e-6)
    # D certain: nothing is learnt by reading it, and the whole variance is left
    assert RK.left_c(three, math.log(5800.0), 0.0, 1000.0, False) == 1.0
    assert o["rows_used"] == 4


def test_recheck_the_dependence_beside_the_shares_by_hand():
    """D225 (6): Spearman's rank correlation of mu_j with the threshold over the joint draws with an estimate whose
    search did not fail, zero lowest and above highest; the standard deviations over those with a bracket, n - 1.
    mu = 1 2 3 4 against ln EX = 1 3 2 5: the ranks differ by 0, 1, 1, 0, so rho = 1 - 6 x 2 / (4 x 15) = 0.8."""
    mu = [1.0, 2.0, 3.0, 4.0]
    ex = [math.exp(v) for v in (1.0, 3.0, 2.0, 5.0)]
    d = RK.dependence_c(mu, ex)
    assert d["draws"] == 4 and _rk4_close(d["rho"], 0.8)
    assert _rk4_close(d["sd_of_ln_EX"], math.sqrt(8.75 / 3.0)) and _rk4_close(d["sd_of_mu_less_ln_EX"], math.sqrt(2.75 / 3.0))
    assert _rk4_close(d["sd_of_mu"], math.sqrt(5.0 / 3.0)) and d["with_a_bracket"] == 4
    # a draw without an estimate (mu None) or with a failed search (threshold None) is out of both; a threshold of
    # zero or above stays in the ranks, at their ends, and out of the standard deviations
    d2 = RK.dependence_c(mu + [9.0, None, 0.5, 5.0], ex + [None, 7.0, 0.0, RK4_INF])
    assert d2["draws"] == 6 and d2["with_a_bracket"] == 4 and _rk4_close(d2["sd_of_ln_EX"], math.sqrt(8.75 / 3.0))
    assert _rk4_close(d2["sd_of_mu"], math.sqrt(5.0 / 3.0))
    # ranks of mu: 0.5 -> 1, 1 -> 2, 2 -> 3, 3 -> 4, 4 -> 5, 5 -> 6; of the thresholds: 0 -> 1, then 2, 4, 3, 5, inf -> 6
    assert _rk4_close(d2["rho"], 1.0 - 6.0 * 2.0 / (6.0 * 35.0))
    assert RK.dependence_c([1.0, 2.0], ex[:2])["rho"] is None


def test_recheck_stage_17s_records_at_the_assumed_values_of_the_predictions_basis():
    """Stage 17's 2,500 recorded thresholds of EX, read by this code, at the nine assumed medians and spreads of the
    basis written before any search: the same P, shares and, by another quadrature, the same shares left."""
    S, faults = RK.stage17_ex(RK4_REPO_RES)
    assert faults == [] and sorted(S) == ["M50_PT_Exp4", "M50_ST_Exp3"]
    assert all(len(S[t][k]) == 250 for t in S for k in ("A", "B", "AK", "AR", "AC"))
    ref = json.load(open(os.path.join(RK4_REPO_RES, "stage18_predictions_basis.json")))["tests"]
    worst = 0.0
    for t in S:
        for want in ref[t]["part_c_at_assumed_values"]:
            got = RK.pair_c(S[t], math.log(want["assumed_median_J"]), want["assumed_sigma"])
            assert _rk4_close(got["P"], want["P"], 1e-12), t
            assert _rk4_close(got["margin"]["share_of_D"], want["margin_share_of_D"], 1e-12)
            for k in range(3):
                assert _rk4_close(got["margin"]["first_order"][k], want["margin_first_order"][k], 1e-10)
                assert _rk4_close(got["margin"]["total"][k], want["margin_total"][k], 1e-10)
                assert _rk4_close(got["outcome"]["first_order"][k], want["outcome_first_order"][k], 1e-10)
                assert _rk4_close(got["outcome"]["total"][k], want["outcome_total"][k], 1e-10)
            assert _rk4_close(got["outcome"]["D_first_order"], want["outcome_D_first_order"], 1e-10)
            assert _rk4_close(got["outcome"]["D_total"], want["outcome_D_total"], 1e-10)
            for k, v in want["left"].items():
                worst = max(worst, abs(got["left"][k] - v))
                assert _rk4_close(got["left"][k], v, 1e-4), (t, k, got["left"][k], v)
    print("     largest difference of a share left from the basis's: %.2e" % worst)


# --- V4's independent read, its tests 5 of 7 (written before the code they test, in scratch; moved here unchanged but for names)

RK5_INF = math.inf
RK5_REPO_RES = RES_DIR
RK5_LAP = "LAPTOP-L491N5O5"


def _rk5_close(a, b, tol=1e-12):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def _rk5_raises(f, *a, **k):
    try:
        f(*a, **k)
    except ValueError:
        return True
    return False


def _rk5_run(model, test, key, wall, host=RK5_LAP):
    return {"model": model, "test": test, "draw_key": key, "out": {"wall_s": wall}, "machine": {"host": host}}


def test_recheck_a_searchs_time_is_its_runs_in_the_logs_by_the_machines_ratio():
    """D225 (8): the sum over the search's runs in the run logs, found by model, test and the draw's key, of each
    run's time over its machine's ratio (1.40 for the laptop, 1 here). Search a: (14 + 7) / 1.4 = 15 s; search b:
    3 s on this machine; the mean 9 s. A run of another model or test at the same key is not the search's."""
    S = [{"model": "E1", "test": "T", "draw_key": "a", "n_runs": 2},
         {"model": "E1", "test": "T", "draw_key": "b", "n_runs": 1}]
    R = [_rk5_run("E1", "T", "a", 14.0), _rk5_run("E1", "T", "a", 7.0), _rk5_run("E1", "T", "b", 3.0, "vm"),
         _rk5_run("E1c", "T", "a", 100.0), _rk5_run("E1", "U", "a", 100.0)]
    c = RK.seconds_of(S, R)
    assert c["searches"] == 2 and _rk5_close(c["mean_s"], 9.0) and c["not_as_many"] == 0
    # a search whose runs in the logs are not as many as it records is counted
    S2 = [dict(S[0]), dict(S[1], n_runs=2)]
    assert RK.seconds_of(S2, R)["not_as_many"] == 1 and _rk5_close(RK.seconds_of(S2, R)["mean_s"], 9.0)
    # a machine without a ratio is an error, and so is a search with no run in the logs
    assert _rk5_raises(RK.seconds_of, S, R[:2] + [_rk5_run("E1", "T", "b", 3.0, "another")])
    assert _rk5_raises(RK.seconds_of, S, R[:2])
    assert RK.seconds_of([], R)["mean_s"] is None


def test_recheck_rank_correlation_over_the_pool_leaves_a_failed_search_out():
    """Zero ranks lowest and above highest; a draw at which either search failed is left out and counted. The four
    pairs left have ranks (2, 1), (3, 3), (4, 2), (1, 4): the squared differences sum to 14 and rho = 1 - 84/60."""
    r = RK.ranks_d([1.0, 2.0, 3.0, None, 5.0, 0.0], [10.0, 30.0, 20.0, 40.0, None, RK5_INF])
    assert r["draws"] == 4 and r["left_out"] == 2 and _rk5_close(r["rho"], -0.4)
    r2 = RK.ranks_d([RK5_INF, 1.0, 2.0], [3.0, 1.0, 2.0])           # above the ceiling of the cheap model is kept, highest
    assert r2["draws"] == 3 and r2["left_out"] == 0 and _rk5_close(r2["rho"], 1.0)


RK5_FA, RK5_FB = [1.0, 2.0, 3.0, 4.0], [4.0, 3.0, 2.0, 1.0]
RK5_FAK, RK5_FAR = [2.0, 1.0, 4.0, 3.0], [3.0, 4.0, 1.0, 2.0]


def test_recheck_shares_of_a_cheap_threshold_and_the_largest_first_order_group():
    """D225 (9): Stage 17's estimator on the five samples; a zero enters as 0 J, an above or a failed search leaves
    its row out; the group scored is the largest first-order share's. On x1 + 2 x2 (plus one) with the third group
    idle the shares are 0.35, 1.4 and 0, so R. Beside it, where a zero occurs, the shares without the zeros' rows."""
    S = {"A": RK5_FA, "B": RK5_FB, "AK": RK5_FAK, "AR": RK5_FAR, "AC": RK5_FA}
    s = RK.shares_d(S)
    assert _rk5_close(s["first_order"][0], 0.35) and _rk5_close(s["first_order"][1], 1.4) and _rk5_close(s["first_order"][2], 0.0)
    assert _rk5_close(s["total"][0], 0.35) and _rk5_close(s["total"][1], 1.4) and _rk5_close(s["total"][2], 0.0)
    assert s["largest_first_order"] == "R" and s["zeros"] == 0 and s["without_the_zeros"] is None
    assert s["used"] == 4 and s["left_out"] == 0
    # a fifth row with a zero in one sample enters as 0 J; a sixth, above in one sample, and a seventh, failed, are out
    S2 = {"A": RK5_FA + [2.5, RK5_INF, 2.5], "B": RK5_FB + [2.5, 2.5, 2.5], "AK": RK5_FAK + [2.5, 2.5, None],
          "AR": RK5_FAR + [0.0, 2.5, 2.5], "AC": RK5_FA + [2.5, 2.5, 2.5]}
    s2 = RK.shares_d(S2)
    want = RK.shares_of(RK5_FA + [2.5], RK5_FB + [2.5], [RK5_FAK + [2.5], RK5_FAR + [0.0], RK5_FA + [2.5]])
    assert s2["used"] == 5 and s2["left_out"] == 2 and s2["zeros"] == 1
    assert all(_rk5_close(a, b) for a, b in zip(s2["first_order"], want["first_order"]))
    assert not _rk5_close(s2["first_order"][1], 1.4, 1e-3)
    w = s2["without_the_zeros"]
    assert w["used"] == 4 and _rk5_close(w["first_order"][0], 0.35) and _rk5_close(w["first_order"][1], 1.4)
    assert w["left_out"] == 3                    # the zero's row is left out too, beside the above and the failed
    assert w["largest_first_order"] == "R"
    assert RK._largest([0.5, 0.5, 0.1]) == "K" and RK._largest([0.1, 0.5, 0.5]) == "R"    # a tie: the first of K, R, C


def test_recheck_the_pools_quantiles_are_its_kth_smallest_ex():
    """Stage 17's rule (predictions of Stage 17, the pool): the p-quantile is the k-th smallest threshold, k =
    ceil(p M), M the draws that enter; here those at which both searches ended in a value, a zero as 0 J (D225 (10))."""
    ex = [float(v) for v in range(20, 0, -1)] + [0.5, RK5_INF, 7.5]
    ch = [1.0] * 19 + [0.0] + [None, 1.0, RK5_INF]
    q = RK.pool_quantiles(ch, ex)
    assert q["M"] == 20 and q["left_out"] == 3 and q["q_J"] == [1.0, 1.0, 10.0]
    q = RK.pool_quantiles([1.0] * 30, [float(v) for v in range(1, 31)])
    assert q["q_J"] == [1.0, 2.0, 15.0]
    q = RK.pool_quantiles([1.0] * 500, [float(v) for v in range(500, 0, -1)])
    assert q["M"] == 500 and q["q_J"] == [5.0, 25.0, 250.0]
    q = RK.pool_quantiles([1.0, 1.0], [0.0, 3.0])
    assert q["q_J"] == [0.0, 0.0, 0.0]


def test_recheck_the_gain_is_the_random_ways_error_over_the_optimal_ways():
    """The error of a way is the root mean square over its repetitions of the estimate's difference from the pool's
    quantile. Random: 5, -5, 7, -1 (root of 25); optimal: 3, -4, 0, 5 (root of 12.5): the gain is the root of two."""
    reps = {"random|150": [{"q": [0.0, 100.0 + d, 0.0]} for d in (5.0, -5.0, 7.0, -1.0)],
            "optimal|150": [{"q": [0.0, 100.0 + d, 0.0]} for d in (3.0, -4.0, 0.0, 5.0)]}
    g = RK.gain_d(reps, [50.0, 100.0, 200.0])
    assert _rk5_close(g["rmse_random_J"], 5.0) and _rk5_close(g["rmse_optimal_J"], math.sqrt(12.5))
    assert _rk5_close(g["gain"], math.sqrt(2.0)) and g["repetitions"] == [4, 4]
    # an estimate that is not a number leaves the gain unsaid by this code
    reps["optimal|150"][0] = {"q": [0.0, None, 0.0]}
    assert RK.gain_d(reps, [50.0, 100.0, 200.0])["gain"] is None
    assert RK.gain_d({"random|150": []}, [50.0, 100.0, 200.0])["gain"] is None


def test_recheck_what_a_budget_buys_as_the_predictions_state_it():
    """D202 (2), D225 (11) and the predictions' P9: brute force buys whole runs of E3 (44, 88, 176); "all" pays the
    50,000 cheap thresholds first (134 and 107 core-hours) and Algorithm 2 gets the rest less its 15 initial values;
    "half" splits the budget. A plan is computed only where r = round(N / 6) is at least 3 and the population holds
    N + 15."""
    c = {b: {m: RK.plan_counts(b, cost) for m, cost in (("E1", 9.67), ("E1c", 7.68))} for b in (50, 100, 200)}
    assert [c[b]["E1"]["brute"]["E3"] for b in (50, 100, 200)] == [44, 88, 176]
    for m in ("E1", "E1c"):
        assert not c[50][m]["all"]["computable"] and not c[50][m]["half"]["computable"]
        assert c[50][m]["half"]["E3"] == 22 and c[50][m]["half"]["r"] == 1 and c[50][m]["half"]["N"] == 7
        assert not c[100][m]["all"]["computable"] and c[100][m]["all"]["E3"] == 0
        assert c[100][m]["half"]["computable"] and c[100][m]["half"]["E3"] == 44 and c[100][m]["half"]["r"] == 5
        assert c[200][m]["half"]["computable"] and c[200][m]["half"]["E3"] == 88 and c[200][m]["half"]["r"] == 12
        assert c[200][m]["all"]["computable"] and c[200][m]["all"]["cheap"] == 50000
    for cost in (9.67, 7.68):                    # at 61 core-hours "half" buys 26 runs of E3: N = 11, r = 2, not computed
        h = RK.plan_counts(61, cost)["half"]
        assert h["E3"] == 26 and h["N"] == 11 and h["r"] == 2 and not h["computable"]
    assert [c[b]["E1"]["half"]["cheap"] for b in (50, 100, 200)] == [9307, 18614, 37228]
    assert [c[b]["E1c"]["half"]["cheap"] for b in (50, 100, 200)] == [11718, 23437, 46875]
    assert c[200]["E1"]["all"]["E3"] == 58 and c[200]["E1"]["all"]["N"] == 43 and c[200]["E1"]["all"]["r"] == 7
    assert c[200]["E1c"]["all"]["E3"] == 82 and c[200]["E1c"]["all"]["N"] == 67 and c[200]["E1c"]["all"]["r"] == 11
    # halves go to the even neighbour: N = 15 gives r = 2 and N = 21 gives r = 4 (D202 (2))
    assert RK._r_of(15) == 2 and RK._r_of(21) == 4 and RK._r_of(16) == 3 and RK._r_of(-15) == 0
    # a population too small for the chosen draws and their initial values cannot be sampled
    assert not RK.plan_counts(200, 7.68, population=80)["all"]["computable"]


def _rk5_line(b, plan, k, d, target=5000.0):
    return {"budget_h": b, "plan": plan, "k": k, "estimate_J": (None if d is None else target + d),
            "target_J": target}


def test_recheck_a_plans_error_from_its_recorded_repetitions():
    """D202 (6), D225 (11): the root mean square of estimate less target over the repetitions whose estimate is a
    number, the others counted; given only where every repetition is recorded. Differences 3, -4, 0, 5: the root of
    12.5; its standard error sd(d^2) / (2 rmse sqrt(n)), the sd with n - 1 (D225 (12)): d^2 = 9, 16, 0, 25 has
    the sd root(337 / 3)."""
    L = [_rk5_line(100, "brute", k, d) for k, d in enumerate((3.0, -4.0, 0.0, 5.0))]
    e = RK.plan_errors(L, reps=4)
    rmse = math.sqrt(12.5)
    assert sorted(e) == [(100, "brute")]
    r = e[(100, "brute")]
    assert r["missing"] == 0 and r["n_used"] == 4 and r["n_not_finite"] == 0 and _rk5_close(r["rmse_J"], rmse)
    assert _rk5_close(r["se_J"], math.sqrt(337.0 / 3.0) / (2.0 * rmse * 2.0)) and r["repeated"] == 0
    # one repetition not recorded: no error is given
    r = RK.plan_errors(L[:3], reps=4)[(100, "brute")]
    assert r["missing"] == 1 and r["rmse_J"] is None
    # an estimate that is not a number is left out of the error and counted
    L2 = L + [_rk5_line(100, "E1|half", k, d) for k, d in enumerate((3.0, None, -4.0, float("nan")))]
    r = RK.plan_errors(L2, reps=4)[(100, "E1|half")]
    assert r["n_used"] == 2 and r["n_not_finite"] == 2 and _rk5_close(r["rmse_J"], math.sqrt(12.5))
    # a line that repeats an earlier one and says the same is passed over and counted; one that says otherwise is
    # an error; a repetition beyond the registered number is an error
    assert RK.plan_errors(L + [dict(L[1])], reps=4)[(100, "brute")]["repeated"] == 1
    assert _rk5_raises(RK.plan_errors, L + [_rk5_line(100, "brute", 1, 9.0)], 4)
    assert _rk5_raises(RK.plan_errors, L + [_rk5_line(100, "brute", 4, 1.0)], 4)


def test_recheck_the_harnesss_statistical_line_by_hand_and_on_the_pushed_record():
    """D225 (12) (a): two root mean square errors agree where they differ by at most 2.4 times the root of the sum
    of their squared standard errors."""
    a = {"rmse_J": 100.0, "se_J": 3.0}
    assert RK.agree_a(a, {"rmse_J": 112.0, "se_J": 4.0}) == {"difference_J": -12.0, "allowed_J": 12.0, "agrees": True}
    assert RK.agree_a(a, {"rmse_J": 112.1, "se_J": 4.0})["agrees"] is False
    assert RK.agree_a(a, {"rmse_J": None, "se_J": None}) is None
    # the brute force of 12 December (D227) beside Stage 17's, from the two sets of recorded repetitions
    mine = RK.plan_errors(RK.lines_of(os.path.join(RK5_REPO_RES, "stage18_runs", "partd_plans"), "w"))
    s17 = RK.plan_errors(RK.lines_of(os.path.join(RK5_REPO_RES, "stage17_runs", "partc_costs"), "w"),
                         plans=("brute", "lumped", "section", "chain"))
    want = json.load(open(os.path.join(RK5_REPO_RES, "stage18_partD_plans.json")))["brute"]
    for b in (50, 100, 200):
        m, s, w = mine[(b, "brute")], s17[(b, "brute")], want[str(b)]
        assert _rk5_close(m["rmse_J"], w["rmse_J"]) and _rk5_close(m["se_J"], w["se_J"])
        assert _rk5_close(s["rmse_J"], w["stage17_rmse_J"]) and _rk5_close(s["se_J"], w["stage17_se_J"])
        g = RK.agree_a(m, s)
        assert _rk5_close(g["difference_J"], w["difference_J"], 1e-9) and _rk5_close(g["allowed_J"], w["allowed_J"])
        assert g["agrees"] is True and w["agrees"] is True


def test_recheck_draws_are_compared_by_value():
    """D207 (2): the same names, the kinetic columns equal, every other value within a relative 1e-12."""
    d = {"kin": [35, 72, 469], "k_r": 1.2692704720646484, "k_z": 25.08549410516221, "c_roll": 893.2423983032379,
         "h_c": 1163.7231166635438}
    assert RK.same_draw(d, dict(d))
    assert RK.same_draw(d, dict(d, h_c=1163.7231166635440))                 # one unit in the last place
    assert not RK.same_draw(d, dict(d, h_c=d["h_c"] * (1.0 + 1.0e-9)))
    assert not RK.same_draw(d, dict(d, kin=[35, 72, 470]))
    assert not RK.same_draw(d, dict(d, kin=[72, 35, 469]))                  # the same columns in another order
    assert not RK.same_draw(d, {k: v for k, v in d.items() if k != "k_z"})
    assert not RK.same_draw(d, dict(d, extra=1.0))


def _rk5_srch(model, test, sample, i, lo, hi, draw, status="bracket", n_runs=8):
    return {"model": model, "test": test, "sample": sample, "i": i, "draw": draw, "draw_key": "k%s%d" % (sample, i),
            "status": status, "lo_J": lo, "hi_J": hi, "E_J": 0.5 * (lo + hi), "n_runs": n_runs}


def test_recheck_part_ds_searches_are_read_by_model_test_sample_and_row():
    """D225 (2): a line that repeats an earlier one and says the same is counted and passed over, one that says
    otherwise is an error; each record must be at the draw of Stage 17's unit, compared by value."""
    dr = lambda j: {"kin": [1, 2, j], "k_r": 1.0, "k_z": 25.0, "c_roll": 900.0, "h_c": 1000.0 + j}
    s17 = {("T", s, i): {"draw": dr(10 * k + i)} for k, s in enumerate(("A", "B")) for i in range(2)}
    recs = [_rk5_srch("E1", "T", "A", 0, 100.0, 102.0, dr(0)), _rk5_srch("E1", "T", "A", 1, 0.0, 0.0, dr(1), "zero"),
            _rk5_srch("E1", "T", "B", 0, 0.0, 0.0, dr(10), "above"), _rk5_srch("E1", "T", "B", 1, 0.0, 0.0, dr(11), "failed")]
    with tempfile.TemporaryDirectory() as tmp:
        folder = os.path.join(tmp, "stage18_runs", "partd")
        os.makedirs(folder)
        def put(lines, name="srch_w1.jsonl"):
            with open(os.path.join(folder, name), "w") as f:
                for r in lines:
                    f.write(json.dumps(r) + "\n")
        put(recs)
        put([dict(recs[0], n_runs=9)], "srch_w2.jsonl")                       # the same again, from another worker
        D = RK.partd_of(tmp, s17)
        assert D["repeated"] == 1 and D["searches"] == 4
        assert D["values"][("E1", "T", "A")] == {0: 101.0, 1: 0.0}
        assert D["values"][("E1", "T", "B")] == {0: RK5_INF, 1: None}
        assert D["endings"][("E1", "T")] == {"bracket": 1, "zero": 1, "above": 1, "failed": 1}
        assert D["records"][("E1", "T", "A", 0)]["n_runs"] == 8
        assert D["faults"] == []
        put([dict(recs[0], model="E1c", E_J=101.5)], "srch_w2.jsonl")        # a bracket whose energy is not its middle
        D2 = RK.partd_of(tmp, s17)
        assert D2["searches"] == 5 and D2["values"][("E1c", "T", "A")] == {0: 101.0}
        assert D2["faults"] == ["E1c T A 0: the recorded energy is not the bracket's midpoint"]
        put([dict(recs[0], lo_J=99.0)], "srch_w2.jsonl")                      # says otherwise
        assert _rk5_raises(RK.partd_of, tmp, s17)
        put([_rk5_srch("E1", "T", "A", 0, 100.0, 102.0, dr(5))], "srch_w2.jsonl")   # not at Stage 17's draw
        os.remove(os.path.join(folder, "srch_w1.jsonl"))
        assert _rk5_raises(RK.partd_of, tmp, s17)
        put([_rk5_srch("E1", "T", "AK", 0, 100.0, 102.0, dr(0))], "srch_w2.jsonl")  # a unit Stage 17 did not have
        assert _rk5_raises(RK.partd_of, tmp, s17)
    assert RK.partd_of(os.path.join(tempfile.gettempdir(), "no_such_folder_of_stage18"), s17)["searches"] == 0


def test_recheck_part_ds_counts_for_p10():
    """D225 (4): Part D's searches that failed, and those that ended without a bracket as a fraction of the 5,000,
    computed only where all are recorded; over fewer, the fraction of the recorded stands beside it."""
    D = {"searches": 4, "endings": {("E1", "T"): {"bracket": 1, "zero": 1, "above": 1, "failed": 1}}}
    c = RK.counts_d(D, expected=4)
    assert c == {"searches_expected": 4, "searches": 4, "failed": 1, "without_a_bracket": 3,
                 "fraction_without_a_bracket": 0.75, "fraction_of_the_recorded_without_a_bracket": 0.75}
    c = RK.counts_d(D, expected=5000)
    assert c["fraction_without_a_bracket"] is None and c["fraction_of_the_recorded_without_a_bracket"] == 0.75
    assert RK.counts_d({"searches": 0, "endings": {}}, expected=5000)["fraction_of_the_recorded_without_a_bracket"] is None
    D2 = {"searches": 6, "endings": {("E1", "T"): {"bracket": 1, "zero": 1, "above": 1, "failed": 1},
                                     ("E1c", "T"): {"bracket": 1, "failed": 1}}}
    c = RK.counts_d(D2, expected=6)                          # the second model's failed search counted too
    assert c["failed"] == 2 and c["without_a_bracket"] == 4 and c["fraction_without_a_bracket"] == 4 / 6


def test_recheck_stage_17s_pool_costs_and_e3_from_its_own_records():
    """Stage 17's records by this code: 2,500 searches of EX in each test at the design's units; the 150 random
    positions of its Part C with 147 thresholds of E3, each at the pool's draw of its position (A's rows, then B's)."""
    S = RK.stage17_records(RK5_REPO_RES)
    assert len(S) == 2500
    R = RK.lines_of(os.path.join(RK5_REPO_RES, "stage17_runs", "parta"), "runs_w")
    for t in RK.PAIR_TESTS:
        pool = [S[(t, s, i)] for s in ("A", "B") for i in range(250)]
        c = RK.seconds_of(pool, R)
        assert c["searches"] == 500 and c["not_as_many"] == 0 and 200.0 < c["mean_s"] < 400.0
    e3, faults = RK.stage17_e3(RK5_REPO_RES, S)
    assert faults == [] and len(e3) == 150 and sum(1 for v in e3.values() if v is not None) == 147
    assert min(e3) >= 0 and max(e3) <= 499
    # made-up records beside: each search's value by its end (0 J at zero, infinite above, none where it failed),
    # lines of another model or chosen otherwise passed over, a record not at its position's draw a fault, and a
    # position recorded twice an error
    dr = lambda j: {"kin": [1, 2, j], "k_r": 1.0, "k_z": 25.0, "c_roll": 900.0, "h_c": 1000.0 + j}
    T = "M50_PT_Exp4"
    s17 = {(T, s, i): {"draw": dr(10 * k + i)} for k, s in enumerate(("A", "B")) for i in range(2)}
    line = lambda p, j, st, lo, hi, E: {"model": "resolved", "test": T, "chosen_by": "C150", "pool": p, "draw": dr(j),
                                        "status": st, "lo_J": lo, "hi_J": hi, "E_J": E}
    lines = [line(0, 0, "bracket", 100.0, 102.0, 101.0), line(1, 1, "zero", 0.0, 0.0, 0.0),
             line(2, 10, "above", None, None, None), line(3, 5, "failed", None, None, None),
             dict(line(2, 10, "bracket", 1.0, 3.0, 2.0), chosen_by="C"), dict(line(3, 11, "bracket", 1.0, 3.0, 2.0), model="EX")]
    with tempfile.TemporaryDirectory() as tmp:
        folder = os.path.join(tmp, "stage17_runs", "partc")
        os.makedirs(folder)
        def put(rows):
            with open(os.path.join(folder, "thr_w1.jsonl"), "w") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
        put(lines)
        e3, faults = RK.stage17_e3(tmp, s17)
        assert e3 == {0: 101.0, 1: 0.0, 2: RK5_INF, 3: None}
        assert faults == ["E3 at the pool's position 3 is not at that position's draw"]
        put(lines + [line(0, 0, "bracket", 100.0, 102.0, 101.0)])
        assert _rk5_raises(RK.stage17_e3, tmp, s17)


# --- V4's independent read, its tests 6 of 7 (written before the code they test, in scratch; moved here unchanged but for names)

RK6_PT, RK6_ST = "M50_PT_Exp4", "M50_ST_Exp3"
RK6_FIVE = ("M50_PP_Exp1", "M50_PP_Exp2", "M50_SP_Exp1", "M50_SP_Exp2", "M50_SP_Exp3")
RK6_PAIRS = ("E1|" + RK6_PT, "E1|" + RK6_ST, "E1c|" + RK6_PT, "E1c|" + RK6_ST)
RK6_NAMES = ("P1", "P1b", "P1c", "P2", "P3", "P4", "P5a", "P5b", "P5c", "P5d", "P5e", "P5f", "P5g", "P5h", "P5i", "P6",
         "P6b", "P6c", "P7", "P8a", "P8b", "P8c", "P8d", "P9", "P10", "P11")


def _rk6_base():
    """Statistics at which every one of the 26 verdicts holds, each well inside its range."""
    fr = {t: 0.01 for t in RK6_FIVE}
    fr.update({"M50_PP_Exp4": 0.08, "M50_ST_Exp4": 0.15})
    comp = {"50|brute": True, "100|brute": True, "200|brute": True}
    for m in ("E1", "E1c"):
        comp.update({"50|%s|all" % m: False, "50|%s|half" % m: False, "100|%s|all" % m: False,
                     "100|%s|half" % m: True, "200|%s|all" % m: True, "200|%s|half" % m: True})
    return {
        "P1": {"median_J": 5600.0, "sigma": 0.28},
        "P1b": {"ratio_of_ends": {"tests": 1.4, "inputs": 1.7}, "width_of_sigma": {"tests": 0.27, "inputs": 0.05}},
        "P1c": {"np_median_over_M": 1.02, "np_median_J": 5712.0},
        "P2": fr,
        "P3": {"difference_log": -0.3, "loo_log": -1.05, "comparator_log": -0.75, "loo_brier": 0.3,
               "comparator_brier": 0.2778},
        "P4": {"ess_fraction": 0.55, "moves": {"T_ign_C": 0.2, "k_r": -0.1, "k_z": 0.05, "c_roll": -0.3}},
        "P5a": {"move": 0.03}, "P5b": {"move": 0.08}, "P5c": {"move": -0.03, "fall_of_sigma": 0.25},
        "P5d": {"move": 0.01},
        "P5e": {"sigma_over_S": 2.0, "move": 0.0, "median_share": 5600.0 / 140280.0},
        "P5f": {"move": 0.005}, "P5g": {"parallel_over_series": 1.15}, "P5h": {"move": -0.04},
        "P5i": {"median_higher_by": 0.13, "spread_ratio": 1.9},
        "P6": {RK6_PT: 0.77, RK6_ST: 0.80}, "P6b": {RK6_PT: 0.24, RK6_ST: 0.05}, "P6c": {RK6_PT: 0.8, RK6_ST: 0.7}, "P7": {RK6_PT: 0.54, RK6_ST: 0.60},
        "P8a": {k: 0.03 for k in RK6_PAIRS},
        "P8b": {"E1|" + RK6_PT: 0.85, "E1|" + RK6_ST: 0.82, "E1c|" + RK6_PT: 0.97, "E1c|" + RK6_ST: 0.95},
        "P8c": {k: "R" for k in RK6_PAIRS},
        "P8d": {k: 0.7 for k in RK6_PAIRS},
        "P9": {"computable": comp,
               "over_brute": {"50|brute": 1.0, "100|brute": 1.0, "200|brute": 1.0, "100|E1|half": 1.2,
                              "100|E1c|half": 1.05, "200|E1|all": 1.3, "200|E1|half": 1.25, "200|E1c|all": 0.95,
                              "200|E1c|half": 1.02},
               "brute_force_repeats_stage_17": {"to_the_last_digit_on_its_stream": True,
                                                "within_the_repetitions_spread": True}},
        "P10": {"failed": {"part_a": 0, "part_d": 0},
                "part_a": {"searches": 1600, "without_a_thresholds_bracket": 0,
                           "fraction_without_a_thresholds_bracket": 0.0, "searches_of_propagated_tests": 900,
                           "without_a_needs_bracket": 0, "fraction_without_a_needs_bracket": 0.0},
                "contradicted_draws": 0,
                "part_d": {"searches_expected": 5000, "searches": 5000, "without_a_bracket": 0,
                           "fraction_without_a_bracket": 0.0, "fraction_of_the_recorded_without_a_bracket": 0.0}},
        "P11": {"in_sample_expected": 6.7, "observed": 9},
    }


def _rk6_put(st, path, value):
    st = copy.deepcopy(st)
    d = st
    for k in path[:-1]:
        d = d[k]
    d[path[-1]] = value
    return st


def _rk6_holds(st, name):
    return RK.verdicts(st)[name]["holds"]


def test_recheck_a_part_is_its_rule_on_a_number_and_not_there_otherwise():
    """D225 (3): a part holds or fails where its statistic is computed, and is not there where it is not a number.
    Catches: a missing statistic read as a failure or as zero, a truth value taken for a number."""
    le = lambda x: x <= 2.0
    assert RK.part_of(2.0, le) is True and RK.part_of(2.5, le) is False and RK.part_of(0, le) is True
    for x in (None, math.nan, math.inf, "2.0", True):
        assert RK.part_of(x, le) is None, x


def test_recheck_a_rule_that_asks_all_its_parts():
    """D225 (3): it fails where a part that is there fails, holds where every part is there and holds, and is not
    scored otherwise. Catches: a part that is not there taken as holding, or as failing."""
    assert RK.all_of([True, True]) is True
    assert RK.all_of([True, None]) is None and RK.all_of([None, None]) is None
    assert RK.all_of([None, False]) is False and RK.all_of([True, False, True]) is False
    assert RK.all_of([]) is None


def test_recheck_a_rule_that_asks_three_of_four():
    """D225 (3) on P8 (d): it holds where three that are there hold, fails where fewer than three can, and is not
    scored otherwise. Catches: the fourth part needed for a verdict three already give, a verdict given while it can
    still go either way."""
    T, F, N = True, False, None
    assert RK.k_of([T, T, T, N], 3) is True and RK.k_of([T, T, T, F], 3) is True
    assert RK.k_of([T, T, F, F], 3) is False and RK.k_of([N, N, F, F], 3) is False
    assert RK.k_of([T, T, N, F], 3) is None and RK.k_of([N, N, N, T], 3) is None


def test_recheck_every_verdict_holds_at_statistics_inside_every_range():
    """The 26 entries, each with its statistics, its parts and its verdict; with every statistic well inside its
    range all 26 hold, the registry's words are 'held' and the tally says so. Catches: a prediction missing or
    named otherwise, a part of P5 (e) read against something other than M."""
    V = RK.verdicts(_rk6_base())
    assert tuple(V) == RK6_NAMES
    assert all(V[k]["holds"] is True for k in RK6_NAMES), [k for k in RK6_NAMES if V[k]["holds"] is not True]
    assert set(V["P1"]["parts"]) == {"median", "sigma"} and set(V["P5e"]["parts"]) == {"spread", "median"}
    assert set(V["P9"]["parts"]) == {"i", "ii", "iii", "iv"}
    assert set(V["P10"]["parts"]) == {"no_search_fails", "part_a_thresholds", "part_a_needs", "contradicted_draws",
                                      "part_d"}
    assert V["P1"]["statistics"] == {"median_J": 5600.0, "sigma": 0.28}
    W = RK.registry_words(V)
    assert [w[0] for w in W] == ["P1", "P1b", "P1c", "P2", "P3", "P4"] + ["P5(%s)" % c for c in "abcdefghi"] + [
        "P6", "P6b", "P6c", "P7", "P8(a)", "P8(b)", "P8(c)", "P8(d)", "P9", "P10", "P11"]
    assert all(w[1] == "held" for w in W)
    assert RK.tally(V) == {"scored": 26, "hold": 26, "do_not_hold": 0, "not_scored": 0}


def test_recheck_p1_and_its_two_companions_at_their_ends():
    """P1: M between 4.6 and 6.6 kJ and S between 0.18 and 0.45, the ends in. P1b: for the median the inputs' ratio
    of ends is the larger and for sigma the tests' width is the larger, neither where the two are equal. P1c: the
    nonparametric median over M within 0.85 to 1.20. Catches: an end left out, P1b's two parts exchanged, a tie
    taken as wider."""
    st = _rk6_base()
    for m, want in ((4600.0, True), (6600.0, True), (4599.99, False), (6600.01, False)):
        assert _rk6_holds(_rk6_put(st, ("P1", "median_J"), m), "P1") is want, m
    for s, want in ((0.18, True), (0.45, True), (0.1799, False), (0.4501, False)):
        assert _rk6_holds(_rk6_put(st, ("P1", "sigma"), s), "P1") is want, s
    v = RK.verdicts(_rk6_put(st, ("P1", "sigma"), None))["P1"]
    assert v["holds"] is None and v["parts"] == {"median": True, "sigma": None}
    assert _rk6_holds(_rk6_put(_rk6_put(st, ("P1", "sigma"), None), ("P1", "median_J"), 7000.0), "P1") is False
    eq = _rk6_put(st, ("P1b", "ratio_of_ends"), {"tests": 1.5, "inputs": 1.5})
    assert RK.verdicts(eq)["P1b"]["parts"] == {"median": False, "sigma": True}
    sw = _rk6_put(st, ("P1b", "ratio_of_ends"), {"tests": 1.7, "inputs": 1.4})
    assert RK.verdicts(sw)["P1b"]["parts"]["median"] is False
    eq = _rk6_put(st, ("P1b", "width_of_sigma"), {"tests": 0.1, "inputs": 0.1})
    assert RK.verdicts(eq)["P1b"]["parts"] == {"median": True, "sigma": False}
    for r, want in ((0.85, True), (1.20, True), (0.849, False), (1.201, False), (None, None)):
        assert _rk6_holds(_rk6_put(st, ("P1c", "np_median_over_M"), r), "P1c") is want, r


def test_recheck_p2_scores_seven_fractions_and_reports_two():
    """P2: at most 5 % in the five, at most 25 % in M50_PP_Exp4, 3 to 40 % in M50_ST_Exp4; Stage 17's two tests are
    beside and not scored. Catches: a test scored against another's range, the two reported tests scored, the lower
    end of M50_ST_Exp4 forgotten."""
    st = _rk6_base()
    st["P2"].update({RK6_PT: 0.9, RK6_ST: 1.0})
    v = RK.verdicts(st)["P2"]
    assert v["holds"] is True and set(v["parts"]) == set(RK6_FIVE) | {"M50_PP_Exp4", "M50_ST_Exp4"}
    assert v["beside"] == {RK6_PT: 0.9, RK6_ST: 1.0} and set(v["statistics"]) == set(v["parts"])
    assert _rk6_holds(_rk6_put(st, ("P2", "M50_SP_Exp2"), 0.05), "P2") is True
    assert _rk6_holds(_rk6_put(st, ("P2", "M50_SP_Exp2"), 0.0501), "P2") is False
    assert _rk6_holds(_rk6_put(st, ("P2", "M50_PP_Exp4"), 0.25), "P2") is True
    assert _rk6_holds(_rk6_put(st, ("P2", "M50_PP_Exp4"), 0.26), "P2") is False
    for f, want in ((0.03, True), (0.40, True), (0.029, False), (0.41, False), (None, None)):
        assert _rk6_holds(_rk6_put(st, ("P2", "M50_ST_Exp4"), f), "P2") is want, f


def test_recheck_p3_p4_and_p11_at_their_ends():
    """P3: the difference of the mean log scores at most 0.1. P4: the effective number 0.20 to 0.90 of n and each of
    the four moves within 0.5 either way. P11: the in-sample count 5.5 to 8.5. Catches: a move's sign not dropped,
    an input left out of P4, P3 read the other way round."""
    st = _rk6_base()
    for d, want in ((0.1, True), (0.1001, False), (-5.0, True), (None, None)):
        assert _rk6_holds(_rk6_put(st, ("P3", "difference_log"), d), "P3") is want, d
    for f, want in ((0.20, True), (0.90, True), (0.199, False), (0.901, False)):
        assert _rk6_holds(_rk6_put(st, ("P4", "ess_fraction"), f), "P4") is want, f
    for name in ("T_ign_C", "k_r", "k_z", "c_roll"):
        for m, want in ((0.5, True), (-0.5, True), (0.51, False), (-0.51, False), (None, None)):
            assert _rk6_holds(_rk6_put(st, ("P4", "moves", name), m), "P4") is want, (name, m)
    gone = _rk6_put(st, ("P4", "moves"), {"k_r": 0.1, "k_z": 0.1, "c_roll": 0.1})
    v = RK.verdicts(gone)["P4"]
    assert v["holds"] is None and v["parts"]["T_ign_C"] is None
    assert _rk6_holds(_rk6_put(gone, ("P4", "ess_fraction"), 0.95), "P4") is False
    for c, want in ((5.5, True), (8.5, True), (5.49, False), (8.51, False)):
        assert _rk6_holds(_rk6_put(st, ("P11", "in_sample_expected"), c), "P11") is want, c


def test_recheck_p5_one_by_one_at_its_ends():
    """P5 (a) 0 to 10 %; (b) 3 to 18 %; (c) -10 to +2 % and the spread falling by more than 15 %; (d) -2 to +5 %;
    (e) the spread at least 1.5 times S and the median share times 140.28 kJ within 20 % of M; (f) within 3 % either
    way; (g) 0.95 to 1.45; (h) -12 to 0 %; (i) the median 5 to 25 % higher and the spread at least 1.4 times.
    Catches: a range's end left out, (c)'s fall allowed at exactly 15 %, (e) read against the scale's own median
    instead of the registered 140.28 kJ, one letter's range used for another."""
    st = _rk6_base()
    ends = {"P5a": (("move",), 0.0, 0.10), "P5b": (("move",), 0.03, 0.18), "P5d": (("move",), -0.02, 0.05),
            "P5f": (("move",), -0.03, 0.03), "P5g": (("parallel_over_series",), 0.95, 1.45),
            "P5h": (("move",), -0.12, 0.0)}
    for name, (path, lo, hi) in ends.items():
        for x, want in ((lo, True), (hi, True), (lo - 1e-6, False), (hi + 1e-6, False), (None, None)):
            assert _rk6_holds(_rk6_put(st, (name,) + path, x), name) is want, (name, x)
    for m, want in ((-0.10, True), (0.02, True), (-0.1001, False), (0.0201, False)):
        assert _rk6_holds(_rk6_put(st, ("P5c", "move"), m), "P5c") is want, m
    for f, want in ((0.15, False), (0.1501, True), (None, None)):
        assert _rk6_holds(_rk6_put(st, ("P5c", "fall_of_sigma"), f), "P5c") is want, f
    assert _rk6_holds(_rk6_put(_rk6_put(st, ("P5c", "fall_of_sigma"), None), ("P5c", "move"), 0.5), "P5c") is False
    for r, want in ((1.5, True), (1.499, False), (None, None)):
        assert _rk6_holds(_rk6_put(st, ("P5e", "sigma_over_S"), r), "P5e") is want, r
    M = st["P1"]["median_J"]
    for share, want in ((1.2 * M / 140280.0 * (1 - 1e-9), True), (0.8 * M / 140280.0 * (1 + 1e-9), True),
                        (1.21 * M / 140280.0, False), (0.79 * M / 140280.0, False), (None, None)):
        assert _rk6_holds(_rk6_put(st, ("P5e", "median_share"), share), "P5e") is want, share
    assert _rk6_holds(_rk6_put(st, ("P1", "median_J"), None), "P5e") is None            # no M to read the share against
    for h, want in ((0.05, True), (0.25, True), (0.049, False), (0.251, False)):
        assert _rk6_holds(_rk6_put(st, ("P5i", "median_higher_by"), h), "P5i") is want, h
    for r, want in ((1.4, True), (1.399, False), (None, None)):
        assert _rk6_holds(_rk6_put(st, ("P5i", "spread_ratio"), r), "P5i") is want, r


def test_recheck_p6_to_p7_in_both_pairs():
    """P6: D's share of the margin's variance exceeds 0.5 in both pairs. P6b: P between 0.08 and 0.50 in the pair
    like M50_PT_Exp4 and between 0.005 and 0.20 in the pair like M50_ST_Exp3. P6c: the rank correlation at least
    0.5 in both tests. P7: 0.35 to 0.75 and 0.35 to 0.85. Catches: one pair's range used for the other, a share of
    exactly one half taken as more than half, one pair enough."""
    st = _rk6_base()
    for t in (RK6_PT, RK6_ST):
        for x, want in ((0.5, False), (0.5001, True), (None, None)):
            assert _rk6_holds(_rk6_put(st, ("P6", t), x), "P6") is want, (t, x)
        for x, want in ((0.5, True), (0.499, False), (None, None)):
            assert _rk6_holds(_rk6_put(st, ("P6c", t), x), "P6c") is want, (t, x)
    for t, lo, hi in ((RK6_PT, 0.08, 0.50), (RK6_ST, 0.005, 0.20)):
        for x, want in ((lo, True), (hi, True), (lo - 1e-6, False), (hi + 1e-6, False)):
            assert _rk6_holds(_rk6_put(st, ("P6b", t), x), "P6b") is want, (t, x)
    for t, lo, hi in ((RK6_PT, 0.35, 0.75), (RK6_ST, 0.35, 0.85)):
        for x, want in ((lo, True), (hi, True), (lo - 1e-6, False), (hi + 1e-6, False)):
            assert _rk6_holds(_rk6_put(st, ("P7", t), x), "P7") is want, (t, x)
    assert _rk6_holds(_rk6_put(st, ("P6b", RK6_ST), 0.30), "P6b") is False and _rk6_holds(_rk6_put(st, ("P7", RK6_PT), 0.80), "P7") is False
    assert _rk6_holds(_rk6_put(_rk6_put(st, ("P6", RK6_PT), None), ("P6", RK6_ST), 0.4), "P6") is False


def test_recheck_p8_each_model_in_each_test():
    """P8 (a): a share of EX's cost below a twentieth, in both tests for both models; (b) at least 0.90 for E1c and
    0.80 for E1; (c) the largest first-order share is R's in all four; (d) at least three of the four gains below 1.
    Catches: a share of exactly a twentieth passed, E1 held to E1c's bar or E1c to E1's, a gain of exactly one
    counted as below, (d) asking all four."""
    st = _rk6_base()
    for k in RK6_PAIRS:
        for x, want in ((0.05, False), (0.0499, True), (None, None)):
            assert _rk6_holds(_rk6_put(st, ("P8a", k), x), "P8a") is want, (k, x)
        lo = 0.80 if k.startswith("E1|") else 0.90
        for x, want in ((lo, True), (lo - 1e-6, False), (None, None)):
            assert _rk6_holds(_rk6_put(st, ("P8b", k), x), "P8b") is want, (k, x)
        for x, want in (("K", False), ("C", False), (None, None)):
            assert _rk6_holds(_rk6_put(st, ("P8c", k), x), "P8c") is want, (k, x)
    assert _rk6_holds(_rk6_put(st, ("P8b", "E1c|" + RK6_PT), 0.85), "P8b") is False
    # D225 (7): a cost over a part of the pool is no cost over the pool; it stands as the statistic, its part not there
    part = _rk6_put(st, ("P8a_pool_whole",), {k: k != RK6_PAIRS[1] for k in RK6_PAIRS})
    v = RK.verdicts(_rk6_put(part, ("P8a", RK6_PAIRS[1]), 0.01))["P8a"]
    assert v["statistics"][RK6_PAIRS[1]] == 0.01 and v["parts"][RK6_PAIRS[1]] is None and v["holds"] is None
    assert RK.verdicts(_rk6_put(_rk6_put(part, ("P8a", RK6_PAIRS[1]), 0.01), ("P8a", RK6_PAIRS[0]), 0.06))["P8a"]["holds"] is False
    one = _rk6_put(st, ("P8d", RK6_PAIRS[0]), 1.0)
    v = RK.verdicts(one)["P8d"]
    assert v["holds"] is True and v["parts"][RK6_PAIRS[0]] is False and v["beside"] == {"gains_below_one": 3}
    two = _rk6_put(one, ("P8d", RK6_PAIRS[1]), 1.3)
    assert _rk6_holds(two, "P8d") is False
    assert _rk6_holds(_rk6_put(one, ("P8d", RK6_PAIRS[1]), None), "P8d") is None
    assert _rk6_holds(_rk6_put(st, ("P8d", RK6_PAIRS[1]), None), "P8d") is True
    assert _rk6_holds(_rk6_put(_rk6_put(one, ("P8d", RK6_PAIRS[1]), None), ("P8d", RK6_PAIRS[2]), None), "P8d") is None   # three still can
    assert _rk6_holds(_rk6_put(_rk6_put(one, ("P8d", RK6_PAIRS[1]), 1.2), ("P8d", RK6_PAIRS[2]), None), "P8d") is False   # two at most


def test_recheck_p9_from_the_plans_counts_and_errors():
    """P9: (i) at 50 core-hours no plan with a cheap model can be computed; (ii) at 100 none has an error below 0.90
    of brute force's; (iii) at 200 the better plan with E1c lies between 0.80 and 1.10 of it; (iv) both plans with
    E1, where they can be computed, have a higher error than brute force at 100 and at 200. Beside: whether E1c's
    better plan at 200 falls below brute force. Catches: (ii) failing at exactly 0.90, (iv) passing a tie, (iii)
    read on the worse plan or on E1's, a plan that cannot be computed asked for its error, (i) read at another
    budget."""
    st = _rk6_base()
    v = RK.verdicts(st)["P9"]
    assert v["holds"] is True and v["parts"] == {"i": True, "ii": True, "iii": True, "iv": True}
    assert v["beside"] == {"E1c_better_plan_at_200_over_brute": 0.95, "E1c_better_plan_at_200": "E1c|all",
                           "below_brute_force": True}
    assert RK.verdicts(_rk6_put(st, ("P9", "computable", "50|E1c|half"), True))["P9"]["parts"]["i"] is False
    assert RK.verdicts(_rk6_put(st, ("P9", "computable", "50|E1c|half"), None))["P9"]["parts"]["i"] is None
    for x, want in ((0.90, True), (0.8999, False)):
        assert RK.verdicts(_rk6_put(st, ("P9", "over_brute", "100|E1c|half"), x))["P9"]["parts"]["ii"] is want, x
    gone = _rk6_put(st, ("P9", "over_brute", "100|E1c|half"), None)
    assert RK.verdicts(gone)["P9"]["parts"]["ii"] is None and _rk6_holds(gone, "P9") is None
    assert RK.verdicts(_rk6_put(gone, ("P9", "over_brute", "100|E1|half"), 0.85))["P9"]["parts"]["ii"] is False
    for x, want in ((0.80, True), (1.10, True), (0.7999, False)):
        s2 = _rk6_put(_rk6_put(st, ("P9", "over_brute", "200|E1c|all"), x), ("P9", "over_brute", "200|E1c|half"), 1.5)
        assert RK.verdicts(s2)["P9"]["parts"]["iii"] is want, x
    worse = _rk6_put(_rk6_put(st, ("P9", "over_brute", "200|E1c|all"), 1.11), ("P9", "over_brute", "200|E1c|half"), 1.2)
    w = RK.verdicts(worse)["P9"]
    assert w["parts"]["iii"] is False and w["beside"]["E1c_better_plan_at_200"] == "E1c|all"
    assert w["beside"]["below_brute_force"] is False
    half = RK.verdicts(_rk6_put(st, ("P9", "over_brute", "200|E1c|half"), 0.9))["P9"]
    assert half["beside"]["E1c_better_plan_at_200"] == "E1c|half" and half["parts"]["iii"] is True
    part = _rk6_put(st, ("P9", "over_brute", "200|E1c|half"), None)
    assert RK.verdicts(part)["P9"]["parts"]["iii"] is None                     # the other may be the better one
    assert RK.verdicts(_rk6_put(part, ("P9", "over_brute", "200|E1c|all"), 0.7))["P9"]["parts"]["iii"] is False
    for key in ("100|E1|half", "200|E1|all", "200|E1|half"):
        for x, want in ((1.0, False), (1.0001, True), (None, None)):
            assert RK.verdicts(_rk6_put(st, ("P9", "over_brute", key), x))["P9"]["parts"]["iv"] is want, (key, x)
    assert RK.verdicts(_rk6_put(st, ("P9", "over_brute", "200|E1c|half"), 0.5))["P9"]["parts"]["iv"] is True
    off = _rk6_put(_rk6_put(st, ("P9", "computable", "200|E1|all"), False), ("P9", "over_brute", "200|E1|all"), None)
    assert RK.verdicts(off)["P9"]["parts"]["iv"] is True                       # only where it can be computed


def test_recheck_p9_waits_on_the_harnesss_two_lines():
    """D225 (12): (ii) to (iv) are not scored where the harness does not repeat Stage 17's brute force to the last
    digit, or where either line has not been run; with the exact line holding and the statistical one failing they
    are scored. With no plans' file nothing of P9 is there. Catches: the errors of a harness that is not Stage 17's
    read, the statistical line's failure taken for the exact one's."""
    st = _rk6_base()
    R = "brute_force_repeats_stage_17"
    for exact, agrees, scored in ((False, True, False), (None, True, False), (True, None, False), (True, False, True),
                                  (True, True, True)):
        s2 = _rk6_put(st, ("P9", R), {"to_the_last_digit_on_its_stream": exact, "within_the_repetitions_spread": agrees})
        v = RK.verdicts(s2)["P9"]
        assert v["parts"]["i"] is True
        assert all((v["parts"][k] is not None) == scored for k in ("ii", "iii", "iv")), (exact, agrees, v["parts"])
        assert v["holds"] is (True if scored else None)
    v = RK.verdicts(_rk6_put(st, ("P9",), None))["P9"]
    assert v["holds"] is None and v["parts"] == {"i": None, "ii": None, "iii": None, "iv": None}
    assert v["statistics"] == {}


def test_recheck_p10_five_counts():
    """P10 (D225 (4)): no search fails; at most 1 % of Part A's searches without a threshold's bracket; at most 5 %
    of the propagated tests' searches without a need's bracket; at most two contradicted joint draws; at most 1 % of
    Part D's 5,000 searches without a bracket, given only where all are recorded. A failed search among those
    recorded decides the first count whatever is not yet recorded; with none failed it is there only where Part A
    is read and all of Part D is recorded. Catches: a failed search of Part D not counted, the first count given as
    holding while searches are still to come, three contradicted draws passed, Part D's fraction of the recorded
    scored in place of the fraction of the 5,000."""
    st = _rk6_base()
    assert RK.verdicts(_rk6_put(st, ("P10", "failed", "part_d"), 1))["P10"]["parts"]["no_search_fails"] is False
    assert RK.verdicts(_rk6_put(st, ("P10", "failed", "part_a"), 2))["P10"]["parts"]["no_search_fails"] is False
    for x, want in ((0.01, True), (0.0101, False), (None, None)):
        s2 = _rk6_put(st, ("P10", "part_a", "fraction_without_a_thresholds_bracket"), x)
        assert RK.verdicts(s2)["P10"]["parts"]["part_a_thresholds"] is want, x
        s2 = _rk6_put(st, ("P10", "part_d", "fraction_without_a_bracket"), x)
        assert RK.verdicts(s2)["P10"]["parts"]["part_d"] is want, x
    for x, want in ((0.05, True), (0.0501, False), (None, None)):
        s2 = _rk6_put(st, ("P10", "part_a", "fraction_without_a_needs_bracket"), x)
        assert RK.verdicts(s2)["P10"]["parts"]["part_a_needs"] is want, x
    for x, want in ((2, True), (3, False), (None, None)):
        assert RK.verdicts(_rk6_put(st, ("P10", "contradicted_draws"), x))["P10"]["parts"]["contradicted_draws"] is want
    short = _rk6_put(_rk6_put(st, ("P10", "part_d", "searches"), 4000), ("P10", "part_d", "fraction_without_a_bracket"), None)
    short = _rk6_put(short, ("P10", "part_d", "fraction_of_the_recorded_without_a_bracket"), 0.5)
    v = RK.verdicts(short)["P10"]
    assert v["parts"]["no_search_fails"] is None and v["parts"]["part_d"] is None and v["holds"] is None
    assert RK.verdicts(_rk6_put(short, ("P10", "failed", "part_d"), 1))["P10"]["holds"] is False
    none_a = _rk6_put(_rk6_put(st, ("P10", "part_a"), None), ("P10", "failed", "part_a"), None)
    v = RK.verdicts(none_a)["P10"]
    assert v["parts"]["no_search_fails"] is None and v["parts"]["part_a_thresholds"] is None
    assert v["parts"]["part_a_needs"] is None and v["parts"]["part_d"] is True
    assert RK.verdicts(_rk6_put(none_a, ("P10", "failed", "part_d"), 3))["P10"]["parts"]["no_search_fails"] is False


def test_recheck_the_registrys_words_and_the_tally():
    """D225 (13): 'held', 'failed', 'not scored' for the 26 rows in the registry's order. Catches: a verdict that
    is not scored written as failed, a row out of its order."""
    st = _rk6_put(_rk6_put(_rk6_base(), ("P1", "sigma"), 0.9), ("P5h", "move"), None)
    st = _rk6_put(st, ("P9",), None)
    V = RK.verdicts(st)
    W = dict(RK.registry_words(V))
    assert W["P1"] == "failed" and W["P5(h)"] == "not scored" and W["P9"] == "not scored" and W["P11"] == "held"
    assert W["P8(a)"] == "held" and W["P8(d)"] == "held" and "P8a" not in W and "P1b" in W
    assert RK.tally(V) == {"scored": 24, "hold": 23, "do_not_hold": 1, "not_scored": 2}


# --- V4's independent read, its tests 7 of 7: end to end on a made-up stand-in (src/stage18_standin.py: made-up laptop
# records through the stage's own search rule, and the analysis's files from them, built once under the temporary
# directory). Nothing here is an outcome of Stage 18: no model is run, and the repository's results are only read.
import stage18_standin as SI               # noqa: E402

RK7_FILES = ("stage18_partA.json", "stage18_partB.json", "stage18_partC.json", "stage18_partD.json",
             "stage18_partD_plans.json", "stage18_scorecard.json", "stage18_registry_rows.csv", "stage18_tign.json")
_RK7 = {}


def _rk7_stand():
    if "stand" not in _RK7:
        _RK7["stand"] = SI.cached()
    return _RK7["stand"]


def _rk7_mine():
    if "mine" not in _RK7:
        _RK7["mine"] = RK.read_parts(_rk7_stand(), fix=RES_DIR)
    return _RK7["mine"]


def _rk7_base():
    if "base" not in _RK7:
        _RK7["base"] = RK.compare_parts(_rk7_mine(), _rk7_stand())
    return _RK7["base"]


@contextlib.contextmanager
def _rk7_variant(copy_runs=(), without=()):
    """A copy of the stand-in in a new temporary directory: the files copied, the run records linked, or copied where
    they are to be changed; removed afterwards."""
    stand = _rk7_stand()
    var = tempfile.mkdtemp(prefix="stage18_rk_variant_")
    try:
        for name in RK7_FILES:
            if name not in without:
                shutil.copy(os.path.join(stand, name), os.path.join(var, name))
        os.makedirs(os.path.join(var, "stage18_runs"))
        for part in ("parta", "partd", "partd_plans"):
            if part in without:
                continue
            src, dst = os.path.join(stand, "stage18_runs", part), os.path.join(var, "stage18_runs", part)
            if part in copy_runs:
                shutil.copytree(src, dst)
            else:
                os.symlink(src, dst)
        yield var
    finally:
        shutil.rmtree(var, ignore_errors=True)


def _rk7_edit_json(var, name, path, change):
    full = os.path.join(var, name)
    obj = json.load(open(full))
    at = obj
    for k in path[:-1]:
        at = at[k]
    at[path[-1]] = change(at[path[-1]])
    json.dump(obj, open(full, "w"))


def _rk7_edit_lines(path, pick, change):
    rows = [json.loads(x) for x in open(path) if x.strip()]
    hit = [r for r in rows if pick(r)]
    assert len(hit) == 1, len(hit)
    change(hit[0])
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def test_recheck_the_replicates_made_again_are_the_recorded_ones():
    """The file names a replicate's draw by the joint draw's own number (the stand-in's draw 5, contradicted, has no
    estimate, so a position among the draws with an estimate would differ after it)."""
    mine = _rk7_mine()
    rec = json.load(open(os.path.join(_rk7_stand(), "stage18_partB.json")))["replicates"]
    again = mine["B"]["replicates_again"]
    assert len(again) == len(rec["mu"]) > 0                  # every replicate is made again
    assert any(i > 5 for i in rec["draw"][:len(again)])
    for b, (m, s) in enumerate(again):
        assert abs(m - rec["mu"][b]) <= RK.CONF_TOL * max(1.0, abs(m)), b
        assert abs(s - rec["sigma"][b]) <= RK.CONF_TOL * max(1.0, abs(s)), b


def test_recheck_the_separate_code_agrees_with_the_analysis_on_the_stand_in():
    mine, base = _rk7_mine(), _rk7_base()
    assert mine["faults"] == []
    assert base["disagreements"] == []
    n = base["compared"]
    assert n["partA"] >= 150 and n["partB"] >= 1000 and n["partC"] >= 30 and n["partD"] >= 100 and n["plans"] >= 40
    assert n["registry"] == 26
    for name in RK.VERDICTS:
        assert n["scorecard/" + name] >= 2, name
    assert n["scorecard"] >= 6                              # the joint draws, Part D's completeness and the tally
    assert base["n_compared"] == sum(n.values()) >= 1500


def test_recheck_its_verdicts_are_the_ones_the_stand_in_was_built_to_give():
    mine = _rk7_mine()
    card = json.load(open(os.path.join(_rk7_stand(), "stage18_scorecard.json")))
    for name in RK.VERDICTS:
        assert mine["verdicts"][name]["holds"] is card[name]["holds"], name
        assert mine["verdicts"][name]["parts"] == card[name]["parts"], name
    assert mine["joint_draws"] == {"asked": 100, "kept": 22, "with_an_estimate": 21}
    assert mine["part_d_complete"] is True
    assert RK.tally(mine["verdicts"]) == card["counts"]


RK7_CHANGES = [
    ("stage18_scorecard.json", ["P1", "statistics", "median_J"], lambda v: v * 1.001),
    ("stage18_scorecard.json", ["P3", "holds"], lambda v: not v),
    ("stage18_scorecard.json", ["P8c", "statistics", "E1|M50_PT_Exp4"], lambda v: "K" if v == "R" else "R"),
    ("stage18_scorecard.json", ["P10", "parts", "part_d"], lambda v: not v),
    ("stage18_scorecard.json", ["P9", "beside", "E1c_better_plan_at_200"], lambda v: "E1c|all" if v == "E1c|half"
     else "E1c|half"),
    ("stage18_scorecard.json", ["counts", "hold"], lambda v: v + 1),
    ("stage18_scorecard.json", ["joint_draws", "kept"], lambda v: v + 1),
    ("stage18_partA.json", ["item1", "tests", "M50_ST_Exp4", "need", "fraction"], lambda v: v + 0.01),
    ("stage18_partA.json", ["kept_n"], lambda v: v - 1),
    ("stage18_partA.json", ["count", "counted_h"], lambda v: v * 1.001),
    ("stage18_partA.json", ["count", "runs"], lambda v: v + 1),
    ("stage18_partA.json", ["p10", "without_a_needs_bracket"], lambda v: v + 1),
    ("stage18_partA.json", ["item2", "tests", "M50_PT_Exp4", "ratio"], lambda v: v * 1.0001),
    ("stage18_partB.json", ["item1", "sigma"], lambda v: v * 1.001),
    ("stage18_partB.json", ["draws", 3, "fit", "mu"], lambda v: v + 0.001),
    ("stage18_partB.json", ["draws", 6, "loo", "M50_PT_Exp1", "p"], lambda v: v + 0.001),
    ("stage18_partB.json", ["item3", "difference_log"], lambda v: v + 0.001),
    ("stage18_partB.json", ["item4", "moves", "k_z"], lambda v: v + 0.001),
    ("stage18_partB.json", ["item5", "h", "move"], lambda v: v + 0.001),
    ("stage18_partB.json", ["item2", "band", 1, 30], lambda v: v + 0.001),
    ("stage18_partB.json", ["replicates", "sigma", 5], lambda v: v + 0.01),
    ("stage18_partC.json", ["pairs", "M50_PT_Exp4", "central", "P"], lambda v: v + 0.001),
    ("stage18_partC.json", ["pairs", "M50_ST_Exp3", "central", "left", "within_2_kJ"], lambda v: v + 0.001),
    ("stage18_partC.json", ["dependence", "M50_ST_Exp3", "rank_correlation"], lambda v: v + 0.001),
    ("stage18_partD.json", ["item2", "E1", "M50_PT_Exp4", "shares", "shares", "first_order", 1],
     lambda v: v + 0.001),
    ("stage18_partD.json", ["item1", "E1c", "M50_ST_Exp3", "cheap", "mean_s"], lambda v: v * 1.001),
    ("stage18_partD.json", ["item3", "E1", "M50_ST_Exp3", "gain_q_optimal_150_0.05"], lambda v: v * 1.001),
    ("stage18_partD.json", ["item4", "counts", "100", "E1c|half", "E3"], lambda v: v + 1),
    ("stage18_partD_plans.json", ["rows", "200|E1c|all", "rmse_J"], lambda v: v * 1.001),
    ("stage18_partD_plans.json", ["brute", "100", "allowed_J"], lambda v: v * 1.001),
]
RK7_GROUP = {"stage18_scorecard.json": "scorecard", "stage18_partA.json": "partA", "stage18_partB.json": "partB",
             "stage18_partC.json": "partC", "stage18_partD.json": "partD", "stage18_partD_plans.json": "plans"}


def test_recheck_a_changed_number_of_a_file_is_named():
    """Each of 30 numbers, verdicts and words of the analysis's files changed in turn, one at a time: the comparison
    names that one place and no other."""
    mine = _rk7_mine()
    for name, path, change in RK7_CHANGES:
        with _rk7_variant() as var:
            _rk7_edit_json(var, name, path, change)
            out = RK.compare_parts(mine, var)
            assert [d["where"] for d in out["disagreements"]] == ["/".join([RK7_GROUP[name]] + [str(k) for k in path])], \
                (name, path, [d["where"] for d in out["disagreements"]][:5])


def test_recheck_a_changed_word_of_the_registry_is_named():
    with _rk7_variant() as var:
        full = os.path.join(var, "stage18_registry_rows.csv")
        rows = list(csv.reader(open(full)))
        k = [i for i, r in enumerate(rows) if r[1] == "P5(a)"]
        assert len(k) == 1
        col = rows[0].index("verdict")
        rows[k[0]][col] = "failed" if rows[k[0]][col] == "held" else "held"
        csv.writer(open(full, "w", newline="")).writerows(rows)
        out = RK.compare_parts(_rk7_mine(), var)
        assert [d["where"] for d in out["disagreements"]] == ["registry/P5(a)"]


def test_recheck_a_missing_row_of_the_registry_is_named():
    with _rk7_variant() as var:
        full = os.path.join(var, "stage18_registry_rows.csv")
        rows = [r for r in csv.reader(open(full)) if r[1] != "P11"]
        csv.writer(open(full, "w", newline="")).writerows(rows)
        out = RK.compare_parts(_rk7_mine(), var)
        assert [d["where"] for d in out["disagreements"]] == ["registry/P11"]


def test_recheck_a_search_of_part_a_whose_record_is_not_its_runs_is_a_fault():
    with _rk7_variant(copy_runs=("parta",)) as var:
        def change(r):
            r["threshold"]["lo_J"] *= 0.9
        _rk7_edit_lines(os.path.join(var, "stage18_runs", "parta", "srch_w1.jsonl"),
                        lambda r: r["i"] == 2 and r["test"] == "M50_PP_Exp1", change)
        A = RK.read_a(var, fix=RES_DIR)
        assert len(A["faults"]) == 1 and "joint draw 2" in A["faults"][0] and "M50_PP_Exp1" in A["faults"][0]
        assert A["kept_n"] == 22


def test_recheck_a_search_of_part_a_at_another_draw_is_a_fault():
    with _rk7_variant(copy_runs=("parta",)) as var:
        def change(r):
            r["draw"]["k_r"] *= 1.01
        _rk7_edit_lines(os.path.join(var, "stage18_runs", "parta", "srch_w1.jsonl"),
                        lambda r: r["i"] == 4 and r["test"] == "M50_SP_Exp4", change)
        A = RK.read_a(var, fix=RES_DIR)
        assert len(A["faults"]) == 1 and "joint draw 4" in A["faults"][0] and "M50_SP_Exp4" in A["faults"][0]
        assert "design" in A["faults"][0]


def test_recheck_a_recorded_test_that_is_not_stage_17s_record_is_a_fault():
    """Part A takes M50_PT_Exp4's threshold from Stage 17's record of the same row; runs that give another bracket
    than Stage 17 recorded are named even though the record agrees with its own runs."""
    with _rk7_variant(copy_runs=("parta",)) as var:
        full = os.path.join(var, "stage18_runs", "parta", "srch_w1.jsonl")
        rows = [json.loads(x) for x in open(full) if x.strip()]
        other = [r for r in rows if r["i"] == 1 and r["test"] == "M50_PT_Exp4"][0]
        hit = [r for r in rows if r["i"] == 0 and r["test"] == "M50_PT_Exp4"][0]
        assert other["threshold"]["lo_J"] != hit["threshold"]["lo_J"]
        for k in ("threshold", "need", "runs", "n_runs"):
            hit[k] = other[k]
        with open(full, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        A = RK.read_a(var, fix=RES_DIR)
        assert any("joint draw 0" in f and "M50_PT_Exp4" in f and "Stage 17" in f for f in A["faults"])


def test_recheck_a_search_of_part_d_whose_record_is_not_its_runs_is_a_fault():
    with _rk7_variant(copy_runs=("partd",)) as var:
        def change(r):
            for k in ("lo_J", "hi_J", "E_J"):
                r[k] *= 1.05
        _rk7_edit_lines(os.path.join(var, "stage18_runs", "partd", "srch_w1.jsonl"),
                        lambda r: (r["model"] == "E1c" and r["test"] == "M50_ST_Exp3" and r["sample"] == "AR"
                                   and r["i"] == 9), change)
        D = RK.read_d(var, fix=RES_DIR)
        assert len(D["faults"]) == 1
        assert all(w in D["faults"][0] for w in ("E1c", "M50_ST_Exp3", "AR", "9"))
        key = ("E1c", "M50_ST_Exp3", "AR")
        assert D["values"][key][9] == _rk7_mine()["D"]["values"][key][9]    # the value is the replay's, not the record's


def test_recheck_without_the_plans_p9_is_not_scored_by_either_code():
    import stage18_analysis as AN
    with _rk7_variant(without=("partd_plans", "stage18_partD_plans.json")) as var:
        AN.file_scorecard(var)
        S = dict(_rk7_mine())
        S["plans"] = RK.read_plans(var, fix=RES_DIR)
        S = RK.judged(S)
        assert S["verdicts"]["P9"]["holds"] is None
        assert S["verdicts"]["P9"]["parts"] == {"i": None, "ii": None, "iii": None, "iv": None}
        out = RK.compare_parts(S, var)
        assert out["disagreements"] == []
        assert json.load(open(os.path.join(var, "stage18_scorecard.json")))["P9"]["holds"] is None


def test_recheck_with_part_d_in_part_both_codes_score_the_same():
    """Part D stopped early: one model's fifth sample in one test is not there and one search of another pool is
    missing. What cannot be computed is not scored, by both codes alike."""
    import stage18_analysis as AN
    with _rk7_variant(copy_runs=("partd",)) as var:
        full = os.path.join(var, "stage18_runs", "partd", "srch_w1.jsonl")
        rows = [json.loads(x) for x in open(full) if x.strip()]
        keep = [r for r in rows
                if not (r["model"] == "E1c" and r["test"] == "M50_ST_Exp3" and r["sample"] == "AC")
                and not (r["model"] == "E1" and r["test"] == "M50_ST_Exp3" and r["sample"] == "B" and r["i"] == 3)]
        assert len(keep) == len(rows) - 251
        with open(full, "w") as fh:
            for r in keep:
                fh.write(json.dumps(r) + "\n")
        AN.file_d(var, n_reps=4, sizes=(150,), n_boot=20)
        AN.file_plans(var)
        AN.file_scorecard(var)
        S = dict(_rk7_mine())
        S["D"] = RK.read_d(var, fix=RES_DIR)
        S["plans"] = RK.read_plans(var, fix=RES_DIR)
        S = RK.judged(S)
        assert S["part_d_complete"] is False
        v = S["verdicts"]
        assert v["P8a"]["parts"]["E1|M50_ST_Exp3"] is None and v["P8c"]["parts"]["E1c|M50_ST_Exp3"] is None
        assert v["P8c"]["parts"]["E1|M50_ST_Exp3"] is None              # a row of its sample B is missing too
        assert v["P8a"]["parts"]["E1c|M50_ST_Exp3"] is not None         # its pool, samples A and B, is whole
        assert v["P10"]["parts"]["part_d"] is None
        out = RK.compare_parts(S, var)
        assert out["disagreements"] == []


def test_recheck_without_the_table_of_ignition_temperatures_both_codes_score_the_same():
    import stage18_analysis as AN
    with _rk7_variant(without=("stage18_tign.json",)) as var:
        AN.file_b(var, workers=3, n_replicates=40)
        AN.file_c(var)
        AN.file_scorecard(var)
        S = dict(_rk7_mine())
        S["B"] = RK.read_b(S["A"], var, fix=RES_DIR)
        S["C"] = RK.read_c(S["A"], S["B"], fix=RES_DIR)
        S = RK.judged(S)
        assert S["verdicts"]["P4"]["parts"]["T_ign_C"] is None
        out = RK.compare_parts(S, var)
        assert out["disagreements"] == []


def test_recheck_the_command_writes_its_file_and_says_whether_the_two_agree():
    mine = _rk7_mine()
    read = RK.read_parts
    with _rk7_variant() as var:
        RK.read_parts = lambda res, fix=None: mine                   # the reading is the one made above
        try:
            assert RK.main(["parts", "--res", var, "--fix", RES_DIR]) == 0
            out = json.load(open(os.path.join(var, "stage18_recheck.json")))
            assert out["agrees"] is True and out["disagreements"] == [] and out["faults"] == []
            assert out["n_compared"] >= 1500 and len(out["verdicts"]) == 26
            assert out["taken_from_files"] and out["not_read_again"]
            _rk7_edit_json(var, "stage18_scorecard.json", ["P1", "holds"], lambda v: not v)
            assert RK.main(["parts", "--res", var, "--fix", RES_DIR]) == 1
            out = json.load(open(os.path.join(var, "stage18_recheck.json")))
            assert out["agrees"] is False and [d["where"] for d in out["disagreements"]] == ["scorecard/P1/holds"]
        finally:
            RK.read_parts = read


# ------------------------------------------------------------------------------------------------ the figure (D229)
import stage18_figure as FG               # noqa: E402

FIG_INF = float("inf")
FIG_PT, FIG_ST = "M50_PT_Exp4", "M50_ST_Exp3"


def _fig_b():
    tests = ["T1", "T2", "T3"]
    draws = [
        {"i": 0, "statements": {"tests": ["T1", "T2", "T3"], "lo": [0.0, 4000.0, 6000.0],
                                "hi": [9000.0, 5000.0, FIG_INF], "kind": ["upper", "interval", "lower"]}},
        {"i": 1, "statements": {"tests": ["T1", "T2", "T3"], "lo": [0.0, 0.0, 25000.0],
                                "hi": [30000.0, FIG_INF, FIG_INF], "kind": ["upper", "none", "lower"]}},
    ]
    return {"tests": tests, "draws": draws,
            "item2": {"energies_J": [1000.0, 2000.0, 20000.0], "curve": [1.0, 0.8, 0.0],
                      "band": [[0.9, 0.6, 0.0], [1.0, 0.9, 0.1]], "inputs_band": [[0.95, 0.7, 0.0], [1.0, 0.85, 0.05]],
                      "np_curve": [1.0, 0.75, 0.0], "replicates": 2000, "draws": 2},
            "item3": {"tests": tests, "outcomes": [False, True, True], "p": [0.2, 0.7, 0.9],
                      "comparator_p": [9.5 / 16, 8.5 / 16, 8.5 / 16], "loo": {"log": -0.5, "brier": 0.2, "n": 3},
                      "comparator": {"log": -0.75, "brier": 0.28, "n": 3}}}


def test_figure_rows_a_cut_at_the_edge_and_counted():
    """Each joint draw's statement of each test, cut at the panel's right edge: an upper bound from 0 to the
    threshold, a bracket as it is, a lower bound to the edge; a statement of kind "none" (the test says nothing of D)
    drawn and counted as nothing. Defects: a statement past the edge drawn past it or not marked as cut; a draw where
    the test says nothing counted or drawn as saying something; the tests out of Part B's order."""
    R = FG.rows_a(_fig_b(), 20000.0)
    assert [r["test"] for r in R] == ["T1", "T2", "T3"]
    t1, t2, t3 = R
    assert t1["segments"] == [(0.0, 9000.0, "upper", False), (0.0, 20000.0, "upper", True)]
    assert t2["segments"] == [(4000.0, 5000.0, "interval", False)]
    assert t3["segments"] == [(6000.0, 20000.0, "lower", True), (20000.0, 20000.0, "lower", True)]
    assert (t1["n_saying"], t2["n_saying"], t3["n_saying"]) == (2, 1, 2)
    assert all(r["n_draws"] == 2 for r in R)
    assert [r["propagated"] for r in R] == [False, True, True]


def test_figure_curve_a_in_kilojoules_with_its_bands():
    """The curve P(D >= E) at the central values with its band and the inputs' band, energies in kJ. Defects: the
    energies left in J; the band's ends swapped; the inputs' band taken for the band."""
    c = FG.curve_a(_fig_b())
    assert c["E_kJ"] == [1.0, 2.0, 20.0]
    assert c["curve"] == [1.0, 0.8, 0.0]
    assert c["band"] == ([0.9, 0.6, 0.0], [1.0, 0.9, 0.1])
    assert c["inputs_band"] == ([0.95, 0.7, 0.0], [1.0, 0.85, 0.05])
    assert c["np_curve"] == [1.0, 0.75, 0.0]
    assert FG.curve_a({"tests": []}) is None


def test_figure_points_b_and_scores_as_the_file_gives_them():
    """Leave-one-out probabilities beside the comparator's, test by test, and the two scores. Defects: the
    comparator's probability taken for the model's; an outcome read from another test; a score of minus infinity
    printed as a number."""
    P = FG.points_b(_fig_b())
    assert P["points"] == [("T1", 0.2, False, 9.5 / 16), ("T2", 0.7, True, 8.5 / 16), ("T3", 0.9, True, 8.5 / 16)]
    assert P["text"] == ("leave-one-out: log score -0.500, Brier 0.200\none probability for every test: log score "
                         "-0.750, Brier 0.280")
    b = _fig_b()
    b["item3"]["loo"]["log"] = -FIG_INF
    assert FG.points_b(b)["text"].startswith("leave-one-out: log score minus infinity, Brier 0.200")
    assert FG.points_b({"tests": []}) is None


def _fig_c():
    def st(base):
        s = {"P": {"value": base, "interval": [base / 2, base * 2]},
             "margin.D": {"value": 0.8, "interval": [0.6, 0.95]}}
        for k, (f, t) in {"K": (0.03, 0.04), "R": (0.13, 0.12), "C": (0.04, 0.035)}.items():
            s["margin.first_order." + k] = {"value": f, "interval": [f / 3, f * 2]}
            s["margin.total." + k] = {"value": t, "interval": [t / 3, t * 2]}
        return s
    return {"pairs": {FIG_PT: {"statistics": st(0.19)}, FIG_ST: {"statistics": st(0.04)}}}


def test_figure_bars_c_of_the_margin():
    """The shares of the margin's variance at the central values: D first, then K, R and C, each first-order with its
    interval and, for K, R and C, the total. Defects: the outcome's shares drawn for the margin's; the total share
    drawn for the first-order; the groups out of order; a pair read from the other."""
    B = FG.bars_c(_fig_c())
    assert [b["pair"] for b in B] == [FIG_PT, FIG_ST]
    assert [g[0] for g in B[0]["groups"]] == ["D", "K", "R", "C"]
    assert B[0]["groups"][0] == ("D", 0.8, (0.6, 0.95), None)
    assert B[0]["groups"][2] == ("R", 0.13, (0.13 / 3, 0.26), 0.12)
    assert (B[0]["P"], B[1]["P"]) == (0.19, 0.04)
    c = _fig_c()
    del c["pairs"][FIG_ST]
    assert [b["pair"] for b in FG.bars_c(c)] == [FIG_PT]
    c = _fig_c()
    del c["pairs"][FIG_PT]
    assert [b["pair"] for b in FG.bars_c(c)] == [FIG_ST]
    assert FG.bars_c(None) == []


def _fig_rows(opt, rnd, sizes=(50, 100)):
    rows = {}
    for N, o, r in zip(sizes, opt, rnd):
        rows["optimal|%d|0.05" % N] = {"rmse_q": o}
        rows["random|%d|0.05" % N] = {"rmse_q": r}
        rows["optimal|%d|0.01" % N] = {"rmse_q": 999.0}
    return {"sizes": list(sizes), "rows": rows, "n_reps": 500}


def test_figure_lines_d_beside_stage17():
    """The root mean square error of the 5 % quantile of EX against N, the optimal way and random choice, for Stage
    17's E2 and Part D's E1 and E1c. Random choices equal within 1e-9 at every N are drawn once. Defects: the 1 %
    quantile's error drawn; Stage 17's lines left out; random choices that differ drawn as one; a missing model
    breaking the panel."""
    B17 = {FIG_PT: _fig_rows([110.0, 90.0], [100.0, 80.0]), FIG_ST: _fig_rows([240.0, 200.0], [190.0, 150.0])}
    D = {"item3": {"E1": {FIG_PT: _fig_rows([120.0, 95.0], [100.0, 80.0]),
                          FIG_ST: _fig_rows([250.0, 210.0], [190.0, 150.0])},
                   "E1c": {FIG_PT: _fig_rows([105.0, 85.0], [100.0, 80.0 * (1 + 1e-12)]), FIG_ST: None}}}
    L = FG.lines_d(D, B17)
    pt = L[FIG_PT]
    assert [s[0] for s in pt["optimal"]] == ["E2", "E1", "E1c"]
    assert pt["optimal"][0] == ("E2", [50, 100], [110.0, 90.0])
    assert pt["optimal"][2] == ("E1c", [50, 100], [105.0, 85.0])
    assert pt["random"] == [("all", [50, 100], [100.0, 80.0])]
    st = L[FIG_ST]
    assert [s[0] for s in st["optimal"]] == ["E2", "E1"]
    assert st["random"] == [("all", [50, 100], [190.0, 150.0])]
    D["item3"]["E1"][FIG_PT] = _fig_rows([120.0, 95.0], [101.0, 80.0])
    assert [r[0] for r in FG.lines_d(D, B17)[FIG_PT]["random"]] == ["E2", "E1", "E1c"]
    assert FG.lines_d(None, None) == {FIG_PT: None, FIG_ST: None}


def test_figure_draws_from_files_and_says_what_is_missing():
    """The figure is drawn from the results files of a folder alone, to the folder asked for, with a panel whose
    file does not exist saying so. Defects: a figure written beside the files read, not where asked; a missing file
    stopping the figure or not said; a panel whose file is missing drawn empty instead of saying so."""
    with tempfile.TemporaryDirectory() as res, tempfile.TemporaryDirectory() as out, \
            tempfile.TemporaryDirectory() as out2:
        made = FG.draw(res, out)
        assert sorted(os.listdir(out)) == ["stage18_figure.pdf", "stage18_figure.png"]
        assert made["missing"] == ["stage18_partB.json", "stage18_partC.json", "stage18_partD.json",
                                   "stage17_partB1.json"]
        assert made["panels_not_drawn"] == ["a", "b", "c", "d", "e"]
        json.dump(_fig_b(), open(os.path.join(res, "stage18_partB.json"), "w"))
        json.dump(_fig_c(), open(os.path.join(res, "stage18_partC.json"), "w"))
        made = FG.draw(res, out2)
        assert made["missing"] == ["stage18_partD.json", "stage17_partB1.json"]
        assert made["panels_not_drawn"] == ["d", "e"]
        assert sorted(os.listdir(out2)) == ["stage18_figure.pdf", "stage18_figure.png"]
        assert sorted(os.listdir(res)) == ["stage18_partB.json", "stage18_partC.json"]
        assert os.path.getsize(os.path.join(out2, "stage18_figure.png")) > 10000


# ------------------------------------------------------------------------------------------- the numbers' trace
import stage18_numbers as NUM             # noqa: E402


def _num_res(res):
    """A results folder with three of the files the trace reads: Part B with its draws, a scorecard, and Part D
    with a list as long as a sample."""
    json.dump({"tests": ["T1"], "draws": [{"i": 0, "EX_J": 77777.7}],
               "item1": {"median_J": 5651.25, "sigma": 0.2613, "n": 16},
               "item2": {"energies_J": [1000.0 + k for k in range(77)], "draws": 98}},
              open(os.path.join(res, "stage18_partB.json"), "w"))
    json.dump({"P1": {"statistics": {"median_J": 5108.74, "fraction": 0.0236}, "holds": True},
               "counts": {"scored": 26, "hold": 18}}, open(os.path.join(res, "stage18_scorecard.json"), "w"))
    json.dump({"item1": {"pool": [float(k) + 0.123 for k in range(500)], "rho": 0.8123}},
              open(os.path.join(res, "stage18_partD.json"), "w"))


def test_numbers_gather_leaves_out_the_draws_and_long_lists():
    """The trace gathers each named results file's numbers, leaving out Part B's per-draw records and any list longer
    than a few tens (a value per draw or per energy), so that a number in a text cannot be matched by chance by one
    of thousands. Defects: Part B's draws kept; a long list kept; a short list dropped; a file read from the wrong
    folder; a file's numbers put under another file's name."""
    with tempfile.TemporaryDirectory() as res:
        _num_res(res)
        n = NUM.gather(res)
        v = NUM.flat(n["values"])
        assert 5651.25 in v and 0.2613 in v and 98.0 in v and 5108.74 in v and 26.0 in v and 0.8123 in v
        assert 77777.7 not in v                                   # a draw's EX: Part B's draws are left out
        assert 1000.0 not in v and 1050.0 not in v                # 77 energies: a long list
        assert 0.123 + 7 not in v                                 # Part D's 500 values: a long list
        assert n["values"]["Part B"]["item1"]["median_J"] == 5651.25
        assert n["values"]["scorecard"]["P1"]["statistics"]["median_J"] == 5108.74
        assert n["sources"]["Part B"] == "results/stage18_partB.json"
        json.dump({"short": [1.5, 2.5, 3.5]}, open(os.path.join(res, "stage18_partC.json"), "w"))
        assert NUM.gather(res)["values"]["Part C"]["short"] == [1.5, 2.5, 3.5]


def test_numbers_say_which_files_are_missing():
    """A file the trace names that does not exist is listed as missing and gathers nothing; the others are read.
    Defects: a missing file not listed; one missing file stopping the gather; a present file listed as missing."""
    with tempfile.TemporaryDirectory() as res:
        _num_res(res)
        n = NUM.gather(res)
        assert "results/stage18_partA.json" in n["missing"]
        assert "results/stage18_partB.json" not in n["missing"]
        assert "Part A" not in n["values"] and "Part B" in n["values"]
        assert sorted(n["missing"]) == sorted("results/" + f for _, f, _ in NUM.SOURCES
                                              if f not in ("stage18_partB.json", "stage18_scorecard.json",
                                                           "stage18_partD.json"))


def test_numbers_print_as_the_text_rounds_them():
    """A gathered value matches a number of a text when it prints as that number at the text's precision: commas
    are thousands, a per cent is a hundredth, an exponent keeps its mantissa's digits. Defects: commas read as
    decimal points; a value matched at a precision finer than the text's; a per cent matched without the factor of
    a hundred; any per cent matched to the bare value."""
    assert NUM.prints_as(5651.26, "5,651.3") and NUM.prints_as(5651.25, "5,651")
    assert not NUM.prints_as(5651.25, "5,652") and not NUM.prints_as(5651.25, "5.651")
    assert NUM.prints_as(0.2613, "0.26") and NUM.prints_as(0.2613, "0.261") and not NUM.prints_as(0.2613, "0.262")
    assert NUM.prints_as(-0.74995, "-0.7500") and not NUM.prints_as(0.74995, "-0.7500")
    assert NUM.prints_as(1.2345e-6, "1.23e-6") and not NUM.prints_as(1.2345e-6, "1.24e-6")
    assert NUM.prints_as(0.0236, "2.4", percent=True) and not NUM.prints_as(0.0236, "2.4")
    assert not NUM.prints_as(2.4, "2.4", percent=True)     # a per cent is a hundredth: the bare value is not it


def _num_root(root, readme, note):
    os.makedirs(os.path.join(root, "note"))
    open(os.path.join(root, "README.md"), "w").write(readme)
    open(os.path.join(root, "note", "neighbour_onset_note.md"), "w").write(note)


def test_numbers_check_reads_the_stage18_sections_past_the_skipped_forms():
    """The check reads the README's and the note's Stage 18 sections alone, removes the forms that carry no result
    (code spans, decisions, stages, dates, commits, links), and lists each remaining number that is neither a gathered
    value as printed nor a constant of the method. Defects: an earlier stage's section read; the section read past the
    next heading; a code span or a link read as a result; an untraced number missed; a per cent read without its
    sign; a constant of the method not allowed."""
    with tempfile.TemporaryDirectory() as res, tempfile.TemporaryDirectory() as root:
        _num_res(res)
        readme = ("# Title 3.14159\n\n## Stage 17 (v1.14)\n\n99.99 J\n\n## Stage 18 (v1.15): the heat\n\n"
                  "The median is 5,651 J (D224, `stage18_fit.py 1234.5`), 2.4 % of draws, 26 scored on 13 December "
                  "2026 at 1d20958 [link 42](https://x.org/7.77).\nAlso 4,321.0 J and 0.0236 %.\n\n## Stage 19\n\n55.55\n")
        note = "## Stage 18 (v1.15)\n\n1. P1's sigma 0.261 over 21.39 s.\n\n## After\n\n8.88\n"
        _num_root(root, readme, note)
        bad = NUM.check(NUM.gather(res), root)
        assert sorted(bad) == sorted([("README.md", "4,321.0"), ("README.md", "0.0236")])
        open(os.path.join(root, "note", "neighbour_onset_note.md"), "w").write("Nothing of Stage 18 here: 6.66\n")
        assert sorted(NUM.check(NUM.gather(res), root)) == sorted([("README.md", "4,321.0"),
                                                                    ("README.md", "0.0236"),
                                                                    ("note/neighbour_onset_note.md",
                                                                     "no Stage 18 section")])


def test_numbers_check_says_when_a_text_or_its_section_is_missing():
    """A text that is not there, or has no Stage 18 section, is not a text whose numbers are all traced: the check
    lists it, so that it cannot pass on nothing. The check reads the brief's two texts, the README and the note, and
    not the method note. Defects: a missing text passed over; a missing section read as empty; the method note
    read."""
    with tempfile.TemporaryDirectory() as res, tempfile.TemporaryDirectory() as root:
        _num_res(res)
        n = NUM.gather(res)
        assert NUM.TEXTS == ["README.md", "note/neighbour_onset_note.md"]
        assert sorted(NUM.check(n, root)) == [("README.md", "no such text"),
                                              ("note/neighbour_onset_note.md", "no such text")]
        _num_root(root, "## Stage 17\n\n1.0\n", "## Stage 18\n\n5,651\n")
        assert NUM.check(n, root) == [("README.md", "no Stage 18 section")]
        open(os.path.join(root, "README.md"), "w").write("## Stage 18\n\n0.26\n")
        open(os.path.join(root, "note", "stage18_method.md"), "w").write("31.4159\n")
        assert NUM.check(n, root) == []

def test_numbers_main_writes_the_record_where_asked():
    """The command writes the gathered numbers to the file asked for and nowhere else and, with the check, says
    which numbers are untraced and fails if any is. Defects: the record written beside the files read; the check
    passing with an untraced number; the record not written when the check fails."""
    with tempfile.TemporaryDirectory() as res, tempfile.TemporaryDirectory() as root, \
            tempfile.TemporaryDirectory() as outd:
        _num_res(res)
        _num_root(root, "## Stage 18\n\n5,651 J and 7.5 J\n", "## Stage 18\n\n0.26\n")
        out = os.path.join(outd, "numbers.json")
        before = sorted(os.listdir(res))
        assert NUM.main(["--check"], res=res, root=root, out=out) == 1
        assert json.load(open(out))["values"]["Part B"]["item1"]["median_J"] == 5651.25
        assert sorted(os.listdir(res)) == before
        os.remove(out)
        assert NUM.main([], res=res, root=root, out=out) == 0 and os.path.exists(out)
        _num_root(os.path.join(root, "ok"), "## Stage 18\n\n5,651 J\n", "## Stage 18\n\n0.26\n")
        assert NUM.main(["--check"], res=res, root=os.path.join(root, "ok"), out=out) == 0


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
