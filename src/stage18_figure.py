"""Stage 18's figure (Brief 37, deliverable 2), drawn from the results files alone:
  (a) above: P(D >= E) at the central values (Part B item 2) with its band, the 2.5 and 97.5 percentiles over the
      replicates, the inputs' band alone and the nonparametric curve; below: each test's statement of the delivered
      heat at each joint draw of Part B's file, an upper bound from 0 to the threshold for a test that did not
      propagate, a bracket for one that did (its middle marked by a tick, since a need's bracket is narrow), a lower
      bound to the panel's edge where no bracket of its need was found, nothing where the test says nothing; a
      statement that runs past the edge is cut there and marked by an arrowhead; the right margin gives the number of
      draws at which the test says something, of those in the file;
  (b) the leave-one-out probability of propagation of each test (Part B item 3) against its outcome, beside one
      probability for every test, with the two scores;
  (c) the shares of the variance of the margin ln D - ln EX (Part C item 2) at the central values for the two pairs:
      D, then K, R and C first-order with their 95 % intervals, the totals of K, R and C as open diamonds;
  (d), (e) the root mean square error of the estimated 5 % quantile of EX against N (Part D item 3), the optimal
      proposal and random choice, for E1 and E1c beside Stage 17's E2 (results/stage17_partB1.json); random choices
      equal within 1e-9 at every N are drawn once.
Colours: Okabe and Ito's, as in the archive's figures, checked for the common colour-vision deficiencies; each mark
also carries a label, a marker or a line style. A panel whose file does not exist yet says so.

Run: python3 src/stage18_figure.py        (writes results/stage18_figure.png and .pdf)
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
PT, ST = "M50_PT_Exp4", "M50_ST_Exp3"
FILES = ["stage18_partB.json", "stage18_partC.json", "stage18_partD.json", "stage17_partB1.json"]
INK, MUTED, GRIDC = "#222222", "#6b6b6b", "#e4e4e4"
OUTCOME = {True: ("#D55E00", "propagated"), False: ("#0072B2", "did not propagate")}
GROUP = {"D": "#0072B2", "K": "#009E73", "R": "#E69F00", "C": "#CC79A7"}
SOURCE = {"E2": ("#0072B2", "E2 (Stage 17)"), "E1": ("#E69F00", "E1"), "E1c": ("#CC79A7", "E1c")}
SAME = 1e-9                                     # random choices within this relative gap at every N are drawn once


def _load(res, name):
    p = os.path.join(res, name)
    return json.load(open(p)) if os.path.exists(p) else None


# ----------------------------------------------------------------------------------------------- what each panel shows
def rows_a(B, edge_J):
    """Each test, in Part B's order: its statements over the joint draws as (lo, hi, kind, cut), hi cut at edge_J,
    a statement of kind "none" left out; how many draws it says something at, out of how many; and whether it
    propagated (Part B item 3)."""
    out_of = dict(zip(B["item3"]["tests"], B["item3"]["outcomes"])) if B.get("item3") else {}
    rows = {t: {"test": t, "segments": [], "n_saying": 0, "n_draws": len(B["draws"]), "propagated": out_of.get(t)}
            for t in B["tests"]}
    for d in B["draws"]:
        s = d["statements"]
        for t, lo, hi, kind in zip(s["tests"], s["lo"], s["hi"], s["kind"]):
            if kind == "none":                     # the test says nothing of D at this draw
                continue
            cut = not (hi <= edge_J)
            lo_d = min(lo, edge_J)
            rows[t]["segments"].append((lo_d, min(hi, edge_J), kind, cut))
            rows[t]["n_saying"] += 1
    return [rows[t] for t in B["tests"]]


def curve_a(B):
    """Part B item 2 in kJ: the curve, its band (lower, upper), the inputs' band and the nonparametric curve."""
    c = (B or {}).get("item2")
    if not c:
        return None
    return {"E_kJ": [e / 1e3 for e in c["energies_J"]], "curve": list(c["curve"]),
            "band": (list(c["band"][0]), list(c["band"][1])),
            "inputs_band": (list(c["inputs_band"][0]), list(c["inputs_band"][1])),
            "np_curve": list(c["np_curve"]), "replicates": c["replicates"], "draws": c["draws"]}


def _score(x):
    return "minus infinity" if x == -math.inf else ("%.3f" % x)


def points_b(B):
    """Part B item 3: (test, leave-one-out probability, propagated, comparator's probability) and the scores."""
    c = (B or {}).get("item3")
    if not c:
        return None
    pts = list(zip(c["tests"], c["p"], c["outcomes"], c["comparator_p"]))
    text = ("leave-one-out: log score %s, Brier %s\none probability for every test: log score %s, Brier %s"
            % (_score(c["loo"]["log"]), _score(c["loo"]["brier"]), _score(c["comparator"]["log"]),
               _score(c["comparator"]["brier"])))
    return {"points": pts, "text": text}


def bars_c(C):
    """Part C item 2 for each pair present: (group, first-order share, its interval, total share or None) for D, K,
    R and C at the central values, and the pair's probability of propagation."""
    out = []
    for t in (PT, ST):
        p = ((C or {}).get("pairs") or {}).get(t)
        if not p:
            continue
        s = p["statistics"]
        g = [("D", s["margin.D"]["value"], tuple(s["margin.D"]["interval"]), None)]
        for k in ("K", "R", "C"):
            f = s["margin.first_order." + k]
            g.append((k, f["value"], tuple(f["interval"]), s["margin.total." + k]["value"]))
        out.append({"pair": t, "groups": g, "P": s["P"]["value"]})
    return out


def _line(b, way):
    return [b["rows"]["%s|%d|0.05" % (way, N)]["rmse_q"] for N in b["sizes"]]


def lines_d(D, B17):
    """Part D item 3 beside Stage 17's Part B item 1, each test: the optimal way's error of the 5 % quantile of EX
    against N for each source present, and random choice, once as "all" where every source's is the same."""
    out = {}
    for t in (PT, ST):
        src = [("E2", (B17 or {}).get(t))] + [(m, (((D or {}).get("item3") or {}).get(m) or {}).get(t))
                                              for m in ("E1", "E1c")]
        src = [(m, b) for m, b in src if b]
        if not src:
            out[t] = None
            continue
        opt = [(m, list(b["sizes"]), _line(b, "optimal")) for m, b in src]
        rnd = [(m, list(b["sizes"]), _line(b, "random")) for m, b in src]
        same = all(r[1] == rnd[0][1] and all(abs(a - b) <= SAME * abs(b) for a, b in zip(r[2], rnd[0][2]))
                   for r in rnd)
        out[t] = {"optimal": opt, "random": [("all", rnd[0][1], rnd[0][2])] if same else rnd}
    return out


# ----------------------------------------------------------------------------------------------------- drawing
def _missing(ax, text):
    ax.text(0.5, 0.5, text, ha="center", va="center", transform=ax.transAxes, color=MUTED, fontsize=7)


def panel_a(ax_c, ax_r, B):
    c = curve_a(B)
    if not c or not B.get("draws"):
        _missing(ax_c, "Part B not made yet")
        ax_r.set_axis_off()
        return False
    E = c["E_kJ"]
    ax_c.fill_between(E, c["band"][0], c["band"][1], color=INK, alpha=0.15, lw=0, label="band over %d replicates"
                      % c["replicates"])
    ax_c.plot(E, c["inputs_band"][0], "--", color=MUTED, lw=0.8, label="the inputs' band alone")
    ax_c.plot(E, c["inputs_band"][1], "--", color=MUTED, lw=0.8)
    ax_c.plot(E, c["np_curve"], ":", color=INK, lw=1.0, label="nonparametric, median over the draws")
    ax_c.plot(E, c["curve"], "-", color=INK, lw=1.6, label="log-normal at the central values")
    ax_c.set_ylim(0, 1.02)
    ax_c.set_xlim(0, E[-1])
    ax_c.set_ylabel("P(D >= E)")
    ax_c.legend(loc="upper right", fontsize=5.8, frameon=False)
    ax_c.set_title("(a) the heat that reached the neighbour, D: the fitted distribution, and each test at each joint "
                   "draw", fontsize=8, loc="left", color=INK)
    ax_c.tick_params(labelbottom=False)
    rows = rows_a(B, E[-1] * 1e3)
    n = len(rows)
    for k, r in enumerate(rows):
        y = n - 1 - k
        col = OUTCOME.get(r["propagated"], (MUTED, ""))[0]
        for lo, hi, kind, cut in r["segments"]:
            ax_r.plot([lo / 1e3, hi / 1e3], [y, y], "-", color=col, lw=2.2, alpha=0.12, solid_capstyle="butt")
            if kind == "interval":                 # a need's bracket is narrow: its place is marked as well
                ax_r.plot((lo + hi) / 2e3, y, "|", color=col, ms=6, mew=0.8, alpha=0.35)
            if cut:
                ax_r.plot(hi / 1e3, y, ">", color=col, ms=3, alpha=0.25)
        ax_r.text(E[-1] * 1.01, y, "%d of %d" % (r["n_saying"], r["n_draws"]), fontsize=5.5, color=MUTED,
                  va="center")
    for v, (col, lab) in OUTCOME.items():
        ax_r.plot([], [], "-", color=col, lw=2.2, label=lab)
    ax_r.set_yticks(range(n))
    ax_r.set_yticklabels([r["test"].replace("M50_", "") for r in reversed(rows)], fontsize=6)
    ax_r.set_ylim(-0.7, n - 0.3)
    ax_r.set_xlim(0, E[-1])
    ax_r.set_xlabel("heat delivered to the facing half in 21.39 s, E (kJ)")
    ax_r.legend(loc="lower right", fontsize=5.8, frameon=True, framealpha=0.9, edgecolor="none")
    return True


def panel_b(ax, B):
    P = points_b(B)
    if not P:
        _missing(ax, "Part B item 3 not made yet")
        return False
    for k, (t, p, prop, cp) in enumerate(P["points"]):
        col = OUTCOME[bool(prop)][0]
        ax.plot([k - 0.32, k + 0.32], [cp, cp], "-", color=MUTED, lw=1.0,
                label="one probability for every test" if k == 0 else None)
        ax.plot(k, p, "o", ms=5, color=col, mfc=col if prop else "white", mew=1.2)
    for v, (col, lab) in OUTCOME.items():
        ax.plot([], [], "o", ms=5, color=col, mfc=col if v else "white", mew=1.2, label=lab)
    ax.set_xticks(range(len(P["points"])))
    ax.set_xticklabels([t.replace("M50_", "") for t, _, _, _ in P["points"]], rotation=90, fontsize=5.8)
    ax.set_ylim(0, 1)
    ax.set_ylabel("probability of propagation, leave-one-out")
    ax.legend(loc="upper left", fontsize=5.8, frameon=False)
    ax.set_xlabel(P["text"], fontsize=5.8, color=INK)
    ax.set_title("(b) each test's probability with the test left out", fontsize=8, loc="left", color=INK)
    return True


def panel_c(ax, C):
    bars = bars_c(C)
    if not bars:
        _missing(ax, "Part C not made yet")
        return False
    ticks, labels = [], []
    x0 = 0.0
    for b in bars:
        for gi, (g, f, iv, tot) in enumerate(b["groups"]):
            x = x0 + gi
            ticks.append(x)
            labels.append(g)
            ax.bar(x, f, width=0.72, color=GROUP[g], edgecolor="white", lw=0.6)
            ax.errorbar(x, f, yerr=[[f - iv[0]], [iv[1] - f]], color=INK, lw=0.7, capsize=1.5, fmt="none")
            if tot is not None:
                ax.plot(x, tot, "D", ms=3.2, mfc="white", mec=INK, mew=0.7,
                        label="total share" if (b is bars[0] and g == "K") else None)
        ax.annotate("%s, P = %.3f" % (b["pair"].replace("M50_", ""), b["P"]), xy=(x0 + 1.5, 0),
                    xycoords=("data", "axes fraction"), xytext=(0, -16), textcoords="offset points", ha="center",
                    va="top", fontsize=6.5, color=INK)
        x0 += 5.0
    ax.set_xticks(ticks)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1)
    ax.set_ylabel("share of the variance of ln D - ln EX")
    ax.legend(loc="upper right", fontsize=5.8, frameon=False)
    ax.set_title("(c) the margin's variance, shares with 95 % intervals", fontsize=8, loc="left", color=INK)
    return True


def panel_d(ax, L, test, tag):
    if not L:
        _missing(ax, "Part D item 3 in %s not made yet" % test)
        return False
    ends = []
    for m, sizes, y in L["optimal"]:
        col, lab = SOURCE[m]
        ax.plot(sizes, y, "-o", color=col, ms=4, lw=1.4)
        ends.append([y[-1], "optimal, " + lab, col, sizes[-1]])
    for m, sizes, y in L["random"]:
        col, lab = (MUTED, "at random") if m == "all" else (SOURCE[m][0], "at random, " + SOURCE[m][1])
        ax.plot(sizes, y, "--", color=col, lw=1.0, marker="o", ms=3, mfc="white")
        ends.append([y[-1], lab, col, sizes[-1]])
    ax.set_ylim(bottom=0)
    xs = sorted({N for _, s, _ in L["optimal"] for N in s})
    ax.set_xlim(xs[0] - 10, xs[-1] + 95)
    top = ax.get_ylim()[1]
    gap = 0.065 * top
    ends.sort(key=lambda e: e[0])
    pos = [e[0] for e in ends]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + gap)
    for (yv, lab, col, xe), yl in zip(ends, pos):
        ax.plot([xe + 3, xe + 9], [yv, yl], color=col, lw=0.6)
        ax.text(xe + 11, yl, lab, fontsize=5.6, color=INK, va="center")
    ax.set_xticks(xs)
    ax.set_xlabel("N, cross-section thresholds used")
    ax.set_ylabel("root mean square error of\nthe 5 % quantile of EX (J)")
    ax.set_title("(%s) %s" % (tag, test), fontsize=8, loc="left", color=INK)
    return True


def draw(res=RES, out=RES):
    """Draws the figure from the files of res into out; returns the files it did not find and the panels that say
    their file is not made yet."""
    B, C, D, B17 = (_load(res, f) for f in FILES)
    plt.rcParams.update({"font.size": 7.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(7.2, 9.6), constrained_layout=True)
    gs = fig.add_gridspec(4, 2, height_ratios=[1.0, 2.4, 2.1, 2.0])
    ax_c, ax_r = fig.add_subplot(gs[0, :]), fig.add_subplot(gs[1, :])
    ax_b, ax_s = fig.add_subplot(gs[2, 0]), fig.add_subplot(gs[2, 1])
    ax_d, ax_e = fig.add_subplot(gs[3, 0]), fig.add_subplot(gs[3, 1])
    L = lines_d(D, B17)
    drawn = {"a": panel_a(ax_c, ax_r, B), "b": panel_b(ax_b, B), "c": panel_c(ax_s, C),
             "d": panel_d(ax_d, L[PT], PT, "d"), "e": panel_d(ax_e, L[ST], ST, "e")}
    for ax in (ax_c, ax_r, ax_b, ax_s, ax_d, ax_e):
        ax.grid(True, color=GRIDC, lw=0.5)
        ax.set_axisbelow(True)
    os.makedirs(out, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(out, "stage18_figure.%s" % ext), dpi=200)
    plt.close(fig)
    return {"missing": [f for f, x in zip(FILES, (B, C, D, B17)) if x is None],
            "panels_not_drawn": [k for k, v in drawn.items() if not v]}


def main():
    made = draw()
    print("wrote results/stage18_figure.png and .pdf; not found: %s; panels not drawn: %s"
          % (", ".join(made["missing"]) or "none", ", ".join(made["panels_not_drawn"]) or "none"))


if __name__ == "__main__":
    sys.exit(main())
