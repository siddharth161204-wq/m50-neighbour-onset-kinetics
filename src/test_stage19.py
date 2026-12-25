"""Stage 19 tests (DECISIONS D238): the new code against the archive where they must agree, and the geometry's own
identities. None of them makes a run in the seven-cell module. Run: python3 -m pytest -q src/test_stage19.py"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402
import stage13_section as S13              # noqa: E402
import stage15_section as S15              # noqa: E402
import stage15_model as M15                # noqa: E402
import stage19_geometry as G               # noqa: E402
import stage19_section as S19              # noqa: E402
import stage19_inputs as IN                # noqa: E402

LP = V.LP


def test_view_factor_at_contact_is_the_archives():
    th = np.linspace(0.0, math.pi, 2001)
    assert np.array_equal(G.f_local(th, 2 * G.R), V.f_local_touch(th))
    assert G.f_pair(2 * G.R) == V.F_TOUCH


def test_air_path_at_zero_gap_is_the_archives_contact():
    for h in (200.0, 2000.0, 3700.0):
        for a, b in ((0.0, 0.1), (0.1, 0.5), (0.5, 1.2)):
            assert G.air_integral(a, b, 0.0, LP.K_AIR / h) == S13._contact_integral(a, b, h)


def test_view_check_passes():
    r = G.check_view(n=2000)
    assert r["passed"], r


def test_ring_kernel_symmetric_and_converged():
    _, th = S13.grid()
    W8 = G.ring_kernel(th, n_face=8)
    W16 = G.ring_kernel(th, n_face=16)
    assert np.abs(W8 - W8.T).max() <= 1e-12 * W8.max()
    assert np.abs(W8.sum(1) - W16.sum(1)).max() <= 2e-3 * W16.sum(1).max()


def test_arrays_at_zero_gap_equal_the_archives():
    for h in (200.0, 2000.0, 3700.0):
        a = S15.ReactiveSection(h)
        g = S19.GapSection(gap=0.0, r_c=LP.K_AIR / h, conv_from_deg=45.0, ring=False)
        for k in ("g_contact", "h_conv", "w_rad", "g_rad", "q_share", "C_all", "m_roll"):
            assert np.array_equal(getattr(a, k), getattr(g, k)), k


def test_run_at_zero_gap_equals_the_archives_run():
    h = 2000.0
    t1 = lambda t: 298.15 + min(t, 5.0) * 60.0                    # a made-up trigger, the same for both
    src = [M15.Triangular(3000.0, 4.0, 0.0)]
    a = S15.ReactiveSection(h).run(t1, src, 6.0, dt_early=0.01, dt_late=0.1, t_switch=30.0)
    g = S19.GapSection(gap=0.0, r_c=LP.K_AIR / h, conv_from_deg=45.0, ring=False).run(
        t1, src, 6.0, dt_early=0.01, dt_late=0.1, t_switch=30.0)
    for k in ("peak_mean_C", "peak_max_C", "peak_far_C", "rxn_J", "delivered_J", "steps"):
        assert a[k] == g[k], k
    assert np.array_equal(a["surface_history"], g["surface_history"])


def test_ring_term_is_the_kernel():
    """With every can node at one temperature T, the ring's term on face j is eps^2 sigma sum_k W[j,k] (T^4-Ta^4)."""
    g = S19.GapSection(ring=True)
    T, Ta = 330.0, 298.15
    r = g.g_ring @ np.full(g.nt, T ** 4 - Ta ** 4)
    assert np.allclose(r, g.eps ** 2 * LP.SIGMA * g.W_ring.sum(1) * (T ** 4 - Ta ** 4), rtol=1e-12)


def test_fr4_spread_sums_to_its_conductance():
    g = S19.GapSection(g_fr4=IN.G_FR4_W_PER_K)
    assert abs(g.g_fr4.sum() * S19.LENGTH_FACTOR - IN.G_FR4_W_PER_K) <= 1e-15
    assert abs(IN.G_FR4_W_PER_K - 0.06311433) < 1e-6


def test_inputs():
    assert IN.H_CONV_BRACKET == (4.803, 10.0)
    assert IN.EPS_BRACKET == (0.80, 0.95)
    assert len(IN.configs()) == 24
    assert len(IN.draws()) == 100
    t = IN.tests()
    assert [t[k]["trigger_max_C"] for k in range(1, 7)] == [315.1, 582.2, 595.1, 1248.1, 1051.5, 1118.2]
    m = [v["max_C"] for k in (1, 2, 3) for v in t[k]["neighbours"].values()]
    assert (min(m), max(m), len(m)) == (49.7, 60.9, 18)
    s = [v["time_s"] for k in (4, 5, 6) for v in t[k]["neighbours"].values()]
    assert (min(s), max(s), len(s)) == (2, 5, 18)


def test_trigger_alone_energy():
    """With no neighbour and no losses the trigger's lumped history ends at Ta + E / C_cell."""
    f, data, Tmax, tmax = S19.trigger_history(10000.0, 21.3865, 298.15, n_nb=0, h_conv=0.0, eps=1e-9, t_end=60.0)
    assert abs(Tmax - (25.0 + 10000.0 / LP.C_CELL)) < 0.05


def test_analysis_precision_and_draws():
    """D249: P(D <= U) keeps its digits below 1e-16; the upper bound is bisected to 1e-12 of itself; the flux medians
    of Part B item 3 are over the joint draws alone, every one of them (D250)."""
    import inspect
    import math
    import numpy as np
    import stage19_analysis as AN
    mu, s = math.log(5911.4), 0.2387
    assert AN.p_at_most(500.0, mu, s) > 0.0                        # 1 - P(D >= 500 J) would be 0.0
    assert abs(AN.p_at_most(500.0, mu, s) - AN.norm.cdf((math.log(500.0) - mu) / s)) == 0.0
    assert AN.p_at_most(0.0, mu, s) == 0.0 and AN.p_at_most(float("inf"), mu, s) == 1.0
    t = np.linspace(0, 1, 50)
    p, r = 30.0 + 5.0 * t, 30.0 + 40.0 * t
    U, st = AN.upper_bound(p, r, 50.0)
    exact = 1000.0 * (50.0 - 35.0) / 35.0
    assert st == "bound" and abs(U - exact) <= 1e-11 * exact
    src = inspect.getsource(AN.part_b)
    assert 'joint = [i for i in flux if i != "nominal"]' in src
    # D250: every joint draw enters the flux medians, a draw above the ceiling as infinite
    assert "xs = [flux[i][cell][a] for i in joint]" in src and 'math.inf if lo_t["status"] == "above"' in src
    assert np.median([1.0, math.inf, math.inf]) == math.inf and np.median([1.0, 2.0, math.inf]) == 2.0
