"""Stage 19's figure (Brief 40, deliverable: one figure), drawn from the results files alone:
  (a) tests 1 to 3, no rupture: the passive maximum of the neighbour's three thermocouple nodes against the eighteen
      measured maxima. For each test, the band of P1 over the angles with every bracket (D237 (7)), the band with the
      FR4 case "none" alone, and the nominal draw's maxima at the central configuration at the three angles; the six
      measured maxima beside them (Read et al. 2024, Table 3, `inputs/read2024/read2024_tests.csv`);
  (b) tests 4 to 6, sidewall rupture: the facing node's history at the nominal draw and the central configuration,
      with no delivered heat (the passive run of Part B item 1) and with Stage 18's median delivered heat on the
      facing half, as the 21.39 s pulse and as the 5 s pulse (runs made for this figure alone, `runs` below), beside
      the 132 C line of the paper's criterion and the six measured times of each test (Table 4) marked on it;
  (c) the heat delivered to one neighbour by case, on one axis: Stage 18's two-cell distribution (its median and
      95 % range at the central values), the upper bound on what reached an unruptured neighbour (tests 1 to 3: the
      largest bound and the median, drawn as bounds from the left), the least heat at which a ruptured trigger's
      neighbour runs away at the gap (tests 4 to 6: the median of the thresholds over the joint draws, fitted and
      capped trigger, 21.39 s pulse, drawn as bounds to the right), the range of heat the flux from the time delivers
      by the measured time, and the median ejected energy of Stage 8's calorimetry.
Colours: Okabe and Ito's, as in the archive's figures; each mark also carries a label, a marker or a line style. A
panel whose file does not exist yet says so.

Run: python3 src/stage19_figure.py runs      (the six runs of panel (b): results/stage19_figure_runs.json)
     python3 src/stage19_figure.py           (writes results/stage19_figure.png and .pdf)
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
RES = os.path.join(os.path.dirname(HERE), "results")
INK, MUTED, GRIDC = "#222222", "#6b6b6b", "#e4e4e4"
ANGLE = {"facing": ("#D55E00", "o", "facing"), "right": ("#009E73", "s", "90 degrees"),
         "away": ("#0072B2", "^", "away")}
PULSE = {"none": (MUTED, "-", "no delivered heat"), "tri21": ("#D55E00", "-", "21.39 s pulse"),
         "tri5": ("#CC79A7", "--", "5 s pulse")}
FIG_RUNS = os.path.join(RES, "stage19_figure_runs.json")
T_FIG = 60.0                                    # s, the length of panel (b)'s runs


def _load(name):
    p = os.path.join(RES, name)
    return json.load(open(p)) if os.path.exists(p) else None


def _missing(ax, text):
    ax.text(0.5, 0.5, text, transform=ax.transAxes, ha="center", va="center", color=MUTED, fontsize=7)
    ax.set_xticks([])
    ax.set_yticks([])


def make_runs():
    """The six runs of panel (b): tests 4 to 6 at the nominal draw and the central configuration, fitted trigger,
    with Stage 18's median delivered heat (Part B item 1's central values) as each pulse. They are made for the
    figure alone; no prediction is scored on them."""
    import time
    import stage15_model as M15
    import stage19_analysis as AN
    import stage19_inputs as IN
    import stage19_run as RUN
    _f, central, _r = AN.stage18()
    E = math.exp(central[0])
    out = {"E_J": E, "source": "results/stage18_partB.json item1 mu_star", "t_end_s": T_FIG,
           "history_dt_s": RUN.REC_DT, "runs": {}}
    for test in (4, 5, 6):
        for pulse, tau in (("tri21", IN.TAU_TRIGGER), ("tri5", IN.TAU_SHORT)):
            t0 = time.time()
            sec, r, info = RUN.run_one(test, IN.NOMINAL, IN.CENTRAL, "fit", [M15.Triangular(E, tau, 0.0)], T_FIG)
            _grid, hist = RUN.node_histories(sec, r)
            ns = RUN.node_summary(sec, r)
            out["runs"]["%d|%s" % (test, pulse)] = {"history": hist, "nodes": ns, "t_c8_s": r.get("t_c8_s"),
                                                    "wall_s": time.time() - t0}
            print(test, pulse, {a: ns[a]["t_132_s"] for a in ns}, flush=True)
    json.dump(out, open(FIG_RUNS, "w"), indent=1, default=float)


def measured():
    import stage19_inputs as IN
    return IN.tests()


def panel_a(ax, A, tests):
    if A is None:
        _missing(ax, "Part A not made yet")
        return False
    for k, test in enumerate((1, 2, 3)):
        t = A["tests"].get(str(test), {})
        ang = t.get("angles", {})
        if ang:
            lo = min(v["band_C"][0] for v in ang.values())
            hi = max(v["band_C"][1] for v in ang.values())
            lo_n = min(v["band_none_C"][0] for v in ang.values())
            hi_n = max(v["band_none_C"][1] for v in ang.values())
            ax.add_patch(__import__("matplotlib").patches.Rectangle((k - 0.32, lo), 0.30, hi - lo, color="#dcdcdc",
                                                                   lw=0, label="band, every bracket" if k == 0 else None))
            ax.add_patch(__import__("matplotlib").patches.Rectangle((k - 0.32, lo_n), 0.30, hi_n - lo_n, color="#9a9a9a",
                                                                   lw=0, label="band, FR4 none" if k == 0 else None))
            for j, (a, (col, mk, lab)) in enumerate(ANGLE.items()):
                if a in ang:
                    ax.plot(k - 0.17 + (j - 1) * 0.07, ang[a]["nominal_central_C"], mk, color=col, ms=4,
                            mec="white", mew=0.5, label=("nominal, central, " + lab) if k == 0 else None)
        meas = [v["max_C"] for v in tests[test]["neighbours"].values()]
        xs = [k + 0.12 + 0.05 * (i - 2.5) for i in range(len(meas))]
        ax.plot(xs, sorted(meas), "D", ms=3.6, mfc="white", mec=INK, mew=0.8,
                label="measured (Table 3)" if k == 0 else None)
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(["test 1", "test 2", "test 3"])
    ax.set_xlim(-0.6, 2.6)
    ax.set_ylabel("neighbour's maximum (C)")
    ax.legend(loc="upper left", fontsize=5.6, frameon=False)
    ax.set_title("(a) no rupture: passive maxima against the measured", fontsize=8, loc="left", color=INK)
    return True


def _b1_history(test):
    """The passive run of Part B item 1 at the nominal draw and the central configuration, fitted trigger."""
    import stage19_analysis as AN
    ok, _f = AN.index(AN.records("B1"))
    r = ok.get(("passive", test, "nominal", AN.CENTRAL, "fit", ""))
    return None if r is None else (r["out"]["history_dt_s"], r["out"]["history"]["facing"])


def panel_b(axs, F, tests):
    drawn = False
    for ax, test in zip(axs, (4, 5, 6)):
        b1 = _b1_history(test)
        if b1 is None and F is None:
            _missing(ax, "test %d not made yet" % test)
            continue
        if b1 is not None:
            dt, h = b1
            n = int(T_FIG / dt) + 1
            ax.plot([i * dt for i in range(min(n, len(h)))], h[:n], PULSE["none"][1], color=PULSE["none"][0],
                    lw=1.1, label=PULSE["none"][2])
        if F is not None:
            for pulse in ("tri21", "tri5"):
                r = F["runs"].get("%d|%s" % (test, pulse))
                if r:
                    h = r["history"]["facing"]
                    ax.plot([i * F["history_dt_s"] for i in range(len(h))], h, PULSE[pulse][1],
                            color=PULSE[pulse][0], lw=1.1, label="%s, %s J" % (PULSE[pulse][2], format(round(F["E_J"]), ",")))
        ax.axhline(132.0, color=INK, lw=0.6, ls=":")
        times = sorted(v["time_s"] for v in tests[test]["neighbours"].values())
        for i, tm in enumerate(times):
            ax.plot(tm, 132.0 + 6.0 * (i - 2.5), "|", color=INK, ms=6, mew=1.0,
                    label="measured times (Table 4)" if i == 0 else None)
        ax.set_xlim(0, T_FIG)
        ax.set_xlabel("time from penetration (s)")
        ax.set_title("(b) test %d, facing node" % test, fontsize=8, loc="left", color=INK)
        drawn = True
    axs[0].set_ylabel("node temperature (C)")
    axs[0].legend(loc="upper left", fontsize=5.4, frameon=False)
    return drawn


def rows_c(A, B, C):
    """The rows of panel (c): (label, kind, low, middle, high), energies in J; kind is 'range', 'upper' (a bound
    from the left), 'lower' (a bound to the right) or 'line'."""
    rows = []
    if C is None:
        return rows
    case = C.get("by_case", {})
    s18 = C.get("stage18_central")
    if s18:
        mid = s18["median_J"]
        rows.append(("two-cell, Stage 18 (median, 95 %)", "range", mid * math.exp(-1.96 * s18["sigma"]), mid,
                     mid * math.exp(1.96 * s18["sigma"])))
    u = case.get("unruptured_upper_bound")
    if u:
        rows.append(("no rupture, tests 1-3: largest bound", "upper", None, u["largest_J"], None))
        rows.append(("no rupture, tests 1-3: median bound", "upper", None, u["median_J"], None))
    for trig, lab in (("fit", "fitted"), ("cap", "capped")):
        r = case.get("ruptured_lower_bound_" + trig)
        if r:
            for test, v in zip((4, 5, 6), r["by_test_J"]):
                if v is not None and not math.isinf(v):
                    rows.append(("rupture, test %d, %s trigger: threshold" % (test, lab), "lower", None, v, None))
    fl = case.get("ruptured_flux_from_time")
    if fl:
        lo, hi = fl["E_by_tm_J"]
        rows.append(("rupture, tests 4-6: flux from the time, by t_m", "range", lo, math.sqrt(lo * hi), hi))
    return rows


def panel_c(ax, A, B, C):
    rows = rows_c(A, B, C)
    if not rows:
        _missing(ax, "Part C not made yet")
        return False
    import stage19_inputs as IN
    xmin, xmax = 1e1, 3e5
    for y, (lab, kind, lo, mid, hi) in enumerate(reversed(rows)):
        if kind == "range":
            ax.plot([lo, hi], [y, y], "-", color="#0072B2", lw=2.4, solid_capstyle="butt")
            ax.plot(mid, y, "o", color="#0072B2", ms=4, mec="white", mew=0.5)
        elif kind == "upper" and mid <= 0.0:
            ax.plot(xmin, y, "|", color="#009E73", ms=8, mew=1.6, clip_on=False)
            lab += ": 0 J (the passive maximum is above the measured)"
        elif kind == "upper":
            ax.annotate("", xy=(xmin * 1.05, y), xytext=(mid, y),
                        arrowprops=dict(arrowstyle="->", color="#009E73", lw=1.4))
            ax.plot(mid, y, "|", color="#009E73", ms=8, mew=1.6)
        elif kind == "lower":
            ax.annotate("", xy=(xmax / 1.05, y), xytext=(mid, y),
                        arrowprops=dict(arrowstyle="->", color="#D55E00", lw=1.4))
            ax.plot(mid, y, "|", color="#D55E00", ms=8, mew=1.6)
        ax.text(xmin * 1.15, y + 0.28, lab, fontsize=5.4, color=INK, va="bottom")
    ax.axvline(IN.E_EJECTED_MEDIAN_J, color=INK, lw=0.7, ls=":")
    ax.text(IN.E_EJECTED_MEDIAN_J * 1.05, len(rows) - 0.4, "ejected, median", fontsize=5.4, color=INK, va="top")
    ax.set_xscale("log")
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(-0.6, len(rows) - 0.1)
    ax.set_yticks([])
    ax.set_xlabel("heat delivered to one neighbour (J)")
    ax.set_title("(c) delivered heat by case; arrows are bounds", fontsize=8, loc="left", color=INK)
    return True


def draw(out=RES):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    A, B, C, F = _load("stage19_partA.json"), _load("stage19_partB.json"), _load("stage19_partC.json"), \
        _load("stage19_figure_runs.json")
    tests = measured()
    plt.rcParams.update({"font.size": 7.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(7.2, 8.4), constrained_layout=True)
    gs = fig.add_gridspec(3, 3, height_ratios=[2.0, 1.7, 2.3])
    ax_a = fig.add_subplot(gs[0, :])
    axs_b = [fig.add_subplot(gs[1, k]) for k in range(3)]
    ax_c = fig.add_subplot(gs[2, :])
    drawn = {"a": panel_a(ax_a, A, tests), "b": panel_b(axs_b, F, tests), "c": panel_c(ax_c, A, B, C)}
    for ax in [ax_a, ax_c] + axs_b:
        ax.grid(True, color=GRIDC, lw=0.5)
        ax.set_axisbelow(True)
    os.makedirs(out, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(out, "stage19_figure.%s" % ext), dpi=200)
    plt.close(fig)
    return {"missing": [n for n, x in zip(("partA", "partB", "partC", "figure_runs"), (A, B, C, F)) if x is None],
            "panels_not_drawn": [k for k, v in drawn.items() if not v]}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "runs":
        make_runs()
        return 0
    made = draw()
    print("wrote results/stage19_figure.png and .pdf; not found: %s; panels not drawn: %s"
          % (", ".join(made["missing"]) or "none", ", ".join(made["panels_not_drawn"]) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
