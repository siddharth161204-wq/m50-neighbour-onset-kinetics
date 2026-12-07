"""Stage 17's figure (Brief 35, deliverable 2), drawn from the results files alone:
  (a) M50_PT_Exp4: the probability of runaway against delivered heat for the lumped twin (E2) and the cross-section
      (EX) over the pool of A and B, and for the three-dimensional neighbour (E3) over Part C's random 150, each with
      its band (2.5 and 97.5 percentiles over 2,000 resamples of its draws);
  (b) the first-order shares of K, R and C in E2, EX and EX/E2 in both tests, with their 95 % intervals, the total
      shares as open diamonds;
  (c), (d) Part B item 1: the root mean square error of the estimated 5 % quantile of EX against N for the four ways
      of choosing, in each test.
Colours: the three models keep the Okabe and Ito colours of the archive's figures, safe under the common colour-vision
deficiencies; the four ways take four other hues, checked the same way, with markers and direct labels beside the
colour. A panel whose results do not exist yet says so.

Writes results/stage17_figure.png and .pdf.
"""
import json
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
RES = os.path.join(os.path.dirname(HERE), "results")
PT, ST = "M50_PT_Exp4", "M50_ST_Exp3"
INK, MUTED, GRIDC = "#222222", "#6b6b6b", "#e4e4e4"
MODEL = {"E2": ("#0072B2", "lumped twin, E2"), "EX": ("#D55E00", "cross-section, EX"),
         "E3": ("#009E73", "three-dimensional, E3 (random 150)"), "ratio": (MUTED, "EX/E2")}
WAY = {"random": ("#6a4ce2", "o", "at random"), "uniform": ("#E69F00", "s", "uniform proposal"),
       "optimal": ("#56B4E9", "^", "optimal proposal"), "tail": ("#CC79A7", "D", "optimal, lower tail fitted")}


def _load(name):
    p = os.path.join(RES, name)
    return json.load(open(p)) if os.path.exists(p) else None


def _missing(ax, text):
    ax.text(0.5, 0.5, text, ha="center", va="center", transform=ax.transAxes, color=MUTED, fontsize=7)


def panel_a(ax, A, C):
    pa = (A or {}).get(PT, {}).get("pool") if A else None
    if not pa:
        _missing(ax, "Part A's pool in M50_PT_Exp4 not complete yet")
        return
    g = np.asarray(pa["grid_J"]) / 1e3
    curves = [("E2", pa["F"]["E2"]), ("EX", pa["F"]["EX"])]
    if C and C.get("random_distribution"):
        curves.append(("E3", C["random_distribution"]))
    xmax = 0.0
    for key, F in curves:
        col, lab = MODEL[key]
        f = np.asarray(F["F"], dtype=float)
        ax.fill_between(g, F["band_lo"], F["band_hi"], step="post", color=col, alpha=0.18, lw=0)
        ax.step(g, f, where="post", color=col, lw=1.4, label=lab)
        reach = g[np.searchsorted(f, 0.999, side="left")] if f[-1] >= 0.999 else g[-1]
        xmax = max(xmax, reach)
    ax.set_xlim(0, min(g[-1], 1.05 * xmax))
    ax.set_ylim(0, 1.0)
    ax.set_xlabel("heat delivered to the facing half in 21.39 s (kJ)")
    ax.set_ylabel("probability of runaway within 900 s")
    ax.legend(loc="upper left", fontsize=6.5, frameon=False)
    ax.set_title("(a) M50_PT_Exp4: three models, bands from resampling", fontsize=8, loc="left", color=INK)


def panel_b(ax, A):
    tests = [t for t in (PT, ST) if A and A.get(t, {}).get("shares")]
    if not tests:
        _missing(ax, "Part A's five samples not complete yet")
        return
    keys = ("E2", "EX", "ratio")
    w = 0.26
    ticks, labels = [], []
    x0 = 0.0
    top = 1.15
    for t in tests:
        for key in keys:
            sh = A[t]["shares"][key]
            top = max([top] + [v + 0.05 for v in sh["total"]] +
                      [iv[1] + 0.05 for iv in (sh.get("first_order_interval") or [])])
    for t in tests:
        sh = A[t]["shares"]
        for gi, grp in enumerate(("K", "R", "C")):
            xc = x0 + gi
            ticks.append(xc)
            labels.append(grp)
            for ki, key in enumerate(keys):
                col, lab = MODEL[key]
                x = xc + (ki - 1) * w
                f = sh[key]["first_order"][gi]
                iv = sh[key].get("first_order_interval")
                yerr = None if not iv else [[f - iv[gi][0]], [iv[gi][1] - f]]
                ax.bar(x, f, width=w * 0.92, color=col, edgecolor="white", lw=0.6,
                       label=lab if (t == tests[0] and gi == 0) else None)
                if yerr:
                    ax.errorbar(x, f, yerr=yerr, color=INK, lw=0.7, capsize=1.5, fmt="none")
                ax.plot(x, sh[key]["total"][gi], "D", ms=3.2, mfc="white", mec=INK, mew=0.7,
                        label="total share" if (t == tests[0] and gi == 0 and ki == 0) else None)
        ax.annotate(t, xy=(x0 + 1, 0), xycoords=("data", "axes fraction"), xytext=(0, -20), textcoords="offset points",
                    ha="center", va="top", fontsize=7, color=INK)
        x0 += 3.6
    ax.axhline(0, color=MUTED, lw=0.6)
    ax.set_xticks(ticks)
    ax.set_xticklabels(labels)
    ax.set_ylim(-0.15, top)
    ax.set_ylabel("share of the variance")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=4, fontsize=6.2, frameon=False,
              handlelength=1.2, columnspacing=1.0)
    ax.set_title("(b) first-order shares with 95 % intervals", fontsize=8, loc="left", color=INK)


def panel_c(ax, B1, test, tag):
    b = (B1 or {}).get(test) if B1 else None
    if not b:
        _missing(ax, "Part B item 1 in %s not run yet" % test)
        return
    sizes = b["sizes"]
    ends = []
    for way, (col, mk, lab) in WAY.items():
        y = [b["rows"]["%s|%d|0.05" % (way, N)]["rmse_q"] for N in sizes]
        ax.plot(sizes, y, "-", color=col, marker=mk, ms=4, lw=1.3, label=lab)
        ends.append([y[-1], lab, col, mk])
    ax.set_ylim(bottom=0)
    ax.set_xlim(sizes[0] - 10, sizes[-1] + 80)
    top = ax.get_ylim()[1]
    gap = 0.065 * top                              # direct labels kept apart by at least this
    ends.sort(key=lambda e: e[0])
    pos = [e[0] for e in ends]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + gap)
    over = pos[-1] - 0.97 * top
    if over > 0:
        pos = [max(v - over, 0.03 * top + k * gap) for k, v in enumerate(pos)]
    for (yv, lab, col, mk), yl in zip(ends, pos):
        ax.plot([sizes[-1] + 3, sizes[-1] + 9], [yv, yl], color=col, lw=0.6)
        ax.text(sizes[-1] + 11, yl, lab, fontsize=6, color=INK, va="center")
    ax.set_xticks(sizes)
    ax.set_xlabel("N, cross-section thresholds used")
    ax.set_ylabel("root mean square error of the 5 % quantile of EX (J)")
    ax.set_title("(%s) %s: %d repetitions per point" % (tag, test, b["n_reps"]), fontsize=8, loc="left", color=INK)


def main():
    plt.rcParams.update({"font.size": 7.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
    A, B1, C = _load("stage17_partA.json"), _load("stage17_partB1.json"), _load("stage17_partC.json")
    fig, axs = plt.subplots(2, 2, figsize=(7.2, 5.8), constrained_layout=True)
    panel_a(axs[0, 0], A, C)
    panel_b(axs[0, 1], A)
    panel_c(axs[1, 0], B1, PT, "c")
    panel_c(axs[1, 1], B1, ST, "d")
    for ax in axs.flat:
        ax.grid(True, color=GRIDC, lw=0.5)
        ax.set_axisbelow(True)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(RES, "stage17_figure.%s" % ext), dpi=200)
    print("wrote results/stage17_figure.png and .pdf")


if __name__ == "__main__":
    main()
