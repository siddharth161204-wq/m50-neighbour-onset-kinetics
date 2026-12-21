"""Tests of Stage 19's independent read (src/stage19_recheck.py, D240) on made-up inputs. None reads a run record or
makes a run. Run: python3 -m pytest -q src/test_stage19_recheck.py"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage19_recheck as RC               # noqa: E402


def test_upper_bound_bisection_meets_the_closed_form():
    rng = np.random.default_rng(0)
    t = np.linspace(0.0, 1200.0, 2401)
    p = 20.0 + 30.0 * (1 - np.exp(-t / 300.0)) + rng.normal(0, 0.01, t.size)
    r = p + 40.0 * np.exp(-((t - 200.0) / 150.0) ** 2)
    Ms = [55.0, 60.9, 50.0, 40.0]
    U, Uc, above = RC.upper_bounds(p, r, Ms)
    assert list(above) == [False, False, False, True]
    assert U[3] == 0.0
    for j in range(3):
        assert abs(U[j] - Uc[j]) <= 1e-12 * Uc[j]
        h = p + U[j] * (r - p) / RC.E_REF_J
        assert h.max() <= Ms[j] + 1e-9
        h2 = p + U[j] * (1 + 1e-9) * (r - p) / RC.E_REF_J
        assert h2.max() > Ms[j]


def test_upper_bound_is_infinite_where_the_delivery_never_raises_the_node():
    p = np.array([10.0, 20.0, 30.0])
    U, Uc, above = RC.upper_bounds(p, p - 1.0, [40.0])
    assert math.isinf(U[0]) and math.isinf(Uc[0]) and not above[0]


def test_agreement_rule():
    assert RC.agree(1.0, 1.0 + 0.9e-9, RC.REL_TOL)
    assert not RC.agree(1.0, 1.0 + 1.1e-9, RC.REL_TOL)
    assert RC.agree(1000.0, 1000.0005, RC.BIS_TOL)
    assert RC.agree(0.0, 0.0, RC.REL_TOL)
    assert RC.agree(float("inf"), float("inf"), RC.REL_TOL)
    assert not RC.agree(float("inf"), 1e300, RC.REL_TOL)


def test_lognormal_probabilities():
    mu, s = math.log(5000.0), 0.25
    assert RC.p_ge(0.0, mu, s) == 1.0
    assert RC.p_ge(float("inf"), mu, s) == 0.0
    assert abs(float(RC.p_ge(5000.0, mu, s)) - 0.5) < 1e-15
    assert abs(float(RC.p_le(5000.0 * math.exp(s), mu, s)) - 0.8413447460685429) < 1e-12
    assert RC.p_le(0.0, mu, s) == 0.0 and RC.p_le(float("inf"), mu, s) == 1.0


def test_median_with_infinities():
    assert RC.median([1.0, 3.0]) == 2.0
    assert math.isinf(RC.median([1.0, float("inf")]))
    assert RC.median([0.0, 0.0, float("inf")]) == 0.0
    assert RC.median([]) is None


def test_replay_of_a_search():
    o = {"status": "bracket", "lo_J": 4000.0, "hi_J": 4030.0, "E_J": 4015.0,
         "runs": [[8000.0, True], [5333.3, True], [3555.5, False], [4444.4, True], [4000.0, False], [4030.0, True]]}
    assert RC.replay(o) == ("bracket", 4000.0, 4030.0, 4015.0)
    assert RC.replay({"status": "zero", "passive_runs_away": True, "runs": [[0.0, True]]})[0] == "zero"
    assert RC.replay({"status": "above", "runs": [[8000.0, False], [12000.0, False]]})[:3] == ("above", 12000.0, None)


def test_the_search_in_an_analysis_file():
    reg = RC.Registry()
    reg.add("x", 51.25, "partA", {"test": 1, "angle": "facing"}, [("band",), ("lo", "#0")], (), {"none"})
    reg.add("y", 3.0, "partA", {"test": 2, "angle": "away"}, [("band",), ("hi", "#1")], (), {"none"})
    reg.add("z", 7.0, "partA", {"test": 3}, [("nothing_like_this",)], ())
    files = {"partA": {"tests": {"1": {"facing": {"band_C": [51.25, 60.0], "band_fr4_none_C": [10.0, 20.0]}},
                                 "2": {"away": {"band_C": [1.0, 3.5]}}}},
             "partB": None, "partC": None, "scorecard": None}
    ag, dis, amb, nf = RC.compare(reg, files, {})
    assert [a["name"] for a in ag] == ["x"]
    assert [d["name"] for d in dis] == ["y"] and dis[0]["analysis"] == 3.5
    assert nf == ["z"] and amb == []


def test_verdict_words():
    assert RC.norm_verdict(True) == "held" and RC.norm_verdict(False) == "failed"
    assert RC.norm_verdict("not scored") == "not scored"
    assert RC.analysis_verdict({"P1": {"holds": True}}, "P1") == "held"
    assert RC.analysis_verdict({"predictions": {"p6": {"verdict": "failed"}}}, "P6") == "failed"
