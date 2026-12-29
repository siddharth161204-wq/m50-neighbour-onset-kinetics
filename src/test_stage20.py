"""Stage 20's tests: the histories' rule on made-up records, the steps of a flux, the footprints and the balance. None
reads a history of Fig. 4 and none makes a run in a new configuration."""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_balance as B                # noqa: E402
import stage20_histories as H              # noqa: E402
import stage20_inverse as I                # noqa: E402

T = np.arange(-9, 177)


def spike(tp=6, top=900.0, tau=40.0):
    v = np.where(T <= 0, 15.0, np.where(T <= tp, 15 + (top - 15) * T / tp, 15 + (top - 15) * np.exp(-(T - tp) / tau)))
    return v


def both(v, hide=()):
    A = {int(t): (None if t in hide else float(x)) for t, x in zip(T, v)}
    return A, dict(A)


def test_one_event_is_one():
    t, v, c = H.classify(*both(spike()))
    r = H.analyse(t, v, [], 900.0)
    assert r["verdict"] == "one event" and r["peak"]["t_s"] == 6 and r["peak"]["confirmed"] and r["t_f_s"] == 176


def test_a_second_event_is_found():
    v = spike(tau=15.0)
    v = np.maximum(v, 15 + 500 * np.exp(-((T - 60) / 8.0) ** 2))
    r = H.analyse(*H.classify(*both(v))[:2], [], 900.0)
    assert r["verdict"] == "two events" and abs(r["second"]["t_s"] - 60) <= 1


def test_a_small_wiggle_is_not_an_event():
    v = spike() + np.where((T > 30) & (T < 36), 20.0, 0.0)
    assert H.analyse(*H.classify(*both(v))[:2], [], 900.0)["verdict"] == "one event"


def test_hidden_curve_is_not_determinable_never_absent():
    r = H.analyse(*H.classify(*both(spike(), hide=set(range(25, 60))))[:2], [], 900.0)
    assert r["verdict"] == "not determinable" and r["t_f_s"] == 24


def test_a_rise_seen_only_where_curves_cross_does_not_count():
    v = spike(tau=15.0)
    w = v.copy()
    w[(T >= 40) & (T <= 44)] += 200.0
    other = np.full(len(T), np.nan)
    other[(T >= 40) & (T <= 44)] = w[(T >= 40) & (T <= 44)]
    assert H.analyse(T, w, [(T, other)], 900.0)["verdict"] == "one event"
    assert H.analyse(T, w, [], 900.0)["verdict"] == "two events"


def test_disagreeing_readings_are_hidden():
    A, B_ = both(spike(tau=1e6))
    B_[50] = A[50] - 100.0
    assert H.classify(A, B_)[2][list(T).index(50)] == "hidden"


def test_unconfirmed_peak():
    assert not H.analyse(*H.classify(*both(spike()))[:2], [], 700.0)["peak"]["confirmed"]


def test_confirmed_needs_both_digitisations():
    t, v, _ = H.classify(*both(spike()))
    assert H.analyse(t, v, [], 900.0, [900.0, 880.0])["peak"]["confirmed"]
    assert not H.analyse(t, v, [], 900.0, [900.0, 800.0])["peak"]["confirmed"]


def test_steps_deliver_their_sum():
    s = I.Steps([1e5, 0.0, 3e5], 0.5, 2.0e-3)
    assert abs(s.cumulative(1.5) - (1e5 + 3e5) * 0.5 * 2e-3) < 1e-9 and abs(s.cumulative(0.25) - 50.0) < 1e-9
    assert s.cumulative(9.0) == s.cumulative(1.5) and s.max_power(0, 1) == 600.0


def test_boxes_hold_the_reading():
    t = np.arange(0, 7.0)
    y = np.array([15, 40, 200, 500, 700, 650, 600.0])
    lo, hi = I.boxes(t, y)
    assert np.all(lo <= y - 2.65) and np.all(hi >= y + 2.65) and hi[2] > 290


def test_balance_checks():
    assert B.selftest()["pass"]


def test_ring_geometry():
    assert abs(B.A_VOID - 460.0e-6) < 1e-6 and abs(B.A1 + B.A2 - 6 * B.A_HALF) < 1e-15
    assert abs(B.A_HALF - 2.3233805549255993e-3) < 1e-12 and abs(B.C_ROLL - 1022.3) < 0.1


def test_footprint_areas():
    import stage20_section as S
    assert abs(S.footprint_area(math.pi / 6) * 3 - S.footprint_area(math.pi / 2)) < 1e-15


def test_the_followed_reading_ends_at_the_peak(monkeypatch):
    """The boxes of a made-up neighbour: whole seconds from 1 s to the peak, a disagreement widening its box."""
    import stage20_histories as H
    import stage20_run as RUN
    y = {-1: 15.0, 0: 15.0, 1: 100.0, 2: 200.0, 3: 400.0, 4: 300.0, 5: 250.0}
    b = {**y, 2: 204.0}
    monkeypatch.setattr(H, "load", lambda: {(4, 2): (y, b)})
    t, lo, hi, tp = RUN.reading(4, 2)
    assert tp == 3 and t.tolist() == [1.0, 2.0, 3.0]
    assert lo[1] < 200.0 and hi[1] > 204.0
    assert hi[2] >= 400.0 + 2.66 and lo[2] <= 400.0 - 0.315 * 100.0


def test_the_three_dimensional_search_brackets():
    import stage20_run3d as R3
    n = []

    def run_at(E):
        n.append(E)
        return E >= 1234.0, None, None
    for E0 in (800.0, 1234.0, 3000.0):
        r = R3.search(run_at, E0)
        assert r["status"] == "bracket" and r["lo_J"] < 1234.0 <= r["hi_J"]
        assert r["hi_J"] - r["lo_J"] <= 0.05 * 0.5 * (r["hi_J"] + r["lo_J"])
    assert R3.search(lambda E: (False, None, None), 1.0)["status"] == "no bracket"


def test_the_need_is_read_between_the_ladder_s_runs():
    """On a clock that goes as the flux to the power -2, the need is exact, and outside the ladder there is none."""
    import stage20_partB as PB
    q = [3e4 * 1.25 ** k for k in range(20)]
    rows = [[x] + [(1e5 / x) ** 2 * 6.0] * 5 + [0.0] for x in q]
    assert abs(PB.need(rows, "C8", 6.0) / 1e5 - 1.0) < 1e-9
    assert PB.need(rows, "C8", 1e-9) is None


def test_a_section_s_run_does_not_depend_on_the_runs_before_it():
    import stage20_section as S20
    import stage19_inputs as IN
    s = S20.section_at(IN.NOMINAL, "half", h_conv=10.0, eps=0.8, g_fr4=0.0, ring=False, ring_kernel=None)
    dt = 0.01 / 2 ** 9
    a = s.factor(dt)[1](np.ones(s.n))
    t = S20.section_at(IN.NOMINAL, "half", h_conv=10.0, eps=0.8, g_fr4=0.0, ring=False, ring_kernel=None)
    t.factor(np.nextafter(dt, 0.0))
    assert np.array_equal(a, t.factor(dt)[1](np.ones(t.n)))


def test_a_state_is_kept_though_the_file_is_held_a_while(tmp_path, monkeypatch):
    """The state on disk is written, read back and dropped, though the first moves are refused (Windows)."""
    import stage20_run as RUN
    monkeypatch.setattr(RUN, "KEPT", str(tmp_path))
    monkeypatch.setattr(RUN.time, "sleep", lambda s: None)
    n, real = [0], os.replace

    def held(a, b):
        n[0] += 1
        if n[0] < 4:
            raise PermissionError("held")
        return real(a, b)
    monkeypatch.setattr(RUN.os, "replace", held)
    k = RUN.Keeper("x")
    k.stop = False
    k.save((1, 2.5))
    assert n[0] == 4 and RUN.Keeper("x").load() == (1, 2.5)
    k.drop()
    assert RUN.Keeper("x").load() is None
