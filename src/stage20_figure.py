"""Stage 20's figure (Brief 46, deliverable 2), drawn from the results files and Fig. 4's committed readings alone:
  (a) the eighteen neighbours' readings from the penetration to their peaks, drawn from each second both digitisations
      agree on or one alone reads (D254); an unconfirmed peak as an open mark; above them the nominal model's clocks
      C4, C1 and C8 under the flux from the time, one mark a neighbour, at both ends of its interval;
  (b) six neighbours' energy: what each criterion needs by the peak at its median (range over the confirmed
      neighbours), the least the readings imply, and Stage 19's threshold within 900 s, beside the ejected energy of
      the ten nail tests (least to largest) and E_avail;
  (c) the share of the breach's heat that the six facing halves capture against the release's duration: the central
      inputs, and the middle 95 % and whole range over the inputs with the breach's share over its range;
  (d) the thresholds by footprint at the three pulses, C8, C1 and C4, nominal draw, test 4.
Colours: Okabe and Ito's, as in the archive's figures; every series also differs in its marker or line.
Run: python3 src/stage20_figure.py      (writes results/stage20_figure.png and .pdf)
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt            # noqa: E402
import numpy as np                         # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage20_histories as H              # noqa: E402

RES = os.path.join(HERE, "..", "results")
INK, MUTED, GRID = "#222222", "#6b6b6b", "#e4e4e4"
CK = {"C4": ("#0072B2", "o", "C4, hottest point at 138.5 C"), "C1": ("#E69F00", "s", "C1, hottest point at 255.7 C"),
      "C8": ("#D55E00", "^", "C8, whole cell at 255.7 C")}
load = lambda n: json.load(open(os.path.join(RES, n)))


def style(ax, title):
    ax.set_title(title, loc="left", fontsize=8, color=INK)
    ax.tick_params(labelsize=7, colors=INK)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(True, color=GRID, lw=0.5)
    ax.set_axisbelow(True)


def panel_a(ax, top, B, hist):
    R = H.load()
    for k, v in B["clocks"].items():
        t, y, _ = H.classify(*R[(v["test"], v["cell"])])
        tp = v["t_peak_s"]
        w = np.isfinite(y) & (t >= 0) & (t <= tp)
        ax.plot(t[w], y[w], color=MUTED, lw=0.8, alpha=0.8)
        ax.plot([tp], [hist[k]["peak"]["T_C"]], marker="o", ms=4, mfc=INK if v["peak_confirmed"] else "white", mec=INK, mew=0.8, ls="")
    ax.axhline(132.0, color=INK, lw=0.7, ls=":")
    ax.text(62, 140, "132 C", fontsize=6.5, color=INK, ha="right")
    ax.set_ylabel("neighbour's reading (C)", fontsize=7.5)
    ax.set_xlabel("time from the penetration (s)", fontsize=7.5)
    for i, (ck, (col, m, _lab)) in enumerate(CK.items()):
        for j, (end, face) in enumerate((("early", col), ("late", "white"))):
            x = [v["node"]["facing"][end]["nominal"][ck]["median"] for v in B["clocks"].values()]
            x = [a for a in x if a is not None]
            top.plot(x, np.full(len(x), -i + 0.14 - 0.28 * j), marker=m, ms=4, color=col, mfc=face, ls="", mew=0.8)
    top.set_ylim(-2.6, 0.6)
    for x in (ax, top):
        x.set_xscale("symlog", linthresh=1.0, linscale=0.4)
        x.set_xlim(0, 64)
        x.set_xticks([0, 1, 2, 4, 6, 9, 15, 30, 60]); x.set_xticklabels(["0", "1", "2", "4", "6", "9", "15", "30", "60"])
    style(ax, "")
    style(top, "(a) Readings to their peaks, and the model's clocks under the flux from the time")
    top.tick_params(labelbottom=False)
    top.set_yticks([0, -1, -2])
    top.set_yticklabels(["C4, point\n138.5 C", "C1, point\n255.7 C", "C8, mean\n255.7 C"], fontsize=6)
    top.text(0.08, -2.25, "filled: q(t_m - 1); open: q(t_m)", fontsize=6, color=INK, va="center")


def panel_b(ax, B, D):
    ok = [k for k, v in B["needs"].items() if v["confirmed"]]
    rows = []
    for ck, (col, m, _l) in CK.items():
        v = [B["needs"][k]["clock"][ck]["nominal_at_peak"]["J"]["median"] for k in ok]
        rows.append(("%s by the peak" % ck, [6e-3 * x for x in v if x is not None], col, m))
    f = [x["E_least_J"] for k, x in B["followed"].items() if k.endswith("|facing|half|nominal") and x["E_least_J"]]
    rows.append(("least the readings imply", [6e-3 * x for x in f], "#009E73", "D"))
    rows.append(("C8 within 900 s, 5 s pulse", [6e-3 * D["nominal"]["%d|fit|half|p5|C8" % t]["E_J"] for t in (4, 5, 6)], "#CC79A7", "v"))
    for i, (lab, v, col, m) in enumerate(rows):
        if v:
            ax.plot([min(v), max(v)], [-i, -i], color=col, lw=2)
            ax.plot([np.median(v)], [-i], marker=m, color=col, ms=6, ls="")
    ax.axvspan(64.15977, 89.33778, color="#bbbbbb", alpha=0.5, lw=0)
    ax.axvline(225.83778, color=INK, lw=0.9, ls="--")
    ax.text(75.7, 0.75, "ejected,\nnail tests", fontsize=6.5, ha="center", va="bottom", color=INK)
    ax.text(222, 0.75, "E_avail", fontsize=6.5, ha="right", va="bottom", color=INK)
    ax.set_yticks([-i for i in range(len(rows))]); ax.set_yticklabels([r[0] for r in rows], fontsize=7)
    ax.set_ylim(-len(rows) + 0.4, 1.6); ax.set_xscale("log")
    ax.set_xticks([1, 3, 10, 30, 100, 300]); ax.set_xticklabels(["1", "3", "10", "30", "100", "300"]); ax.minorticks_off()
    ax.set_xlabel("energy to six neighbours (kJ)", fontsize=7.5)
    style(ax, "(b) What each criterion asks of the trigger")


def panel_c(ax, C):
    taus = sorted(float(k[4:]) for k in C["fixed"] if k.startswith("tau_"))
    g = lambda p: [C["fixed"]["tau_%g" % t]["share_six"][p] for t in taus]
    ax.fill_between(taus, g("0"), g("100"), color="#56B4E9", alpha=0.18, lw=0, label="whole range of the inputs")
    ax.fill_between(taus, g("2.5"), g("97.5"), color="#56B4E9", alpha=0.40, lw=0, label="middle 95 %")
    for b, ls in (("0.05", ":"), ("0.5", "-"), ("1", "--")):
        ax.plot(taus, [C["central"]["%g|%s" % (t, b)]["share_six"] for t in taus], color="#0072B2", ls=ls, lw=1.3,
                label="central inputs, breach's share %s" % b)
    ax.set_xscale("log"); ax.set_xticks([1, 3, 10, 30, 100]); ax.set_xticklabels(["1", "3", "10", "30", "100"]); ax.minorticks_off()
    ax.set_ylim(0, 1); ax.set_xlabel("duration of the release (s)", fontsize=7.5)
    ax.set_ylabel("share captured by six facing halves", fontsize=7.5)
    ax.legend(fontsize=6, frameon=False, loc="upper left")
    style(ax, "(c) What a rupture's heat leaves on the ring")


def panel_d(ax, D):
    x = {"p1": 1.131, "p5": 5.0, "p21": 21.3865}
    fps = (("half", "-", 1.0), ("sixth", "--", None), ("half_low", ":", None), ("sixth_low", "-.", None))
    for ck, (col, m, _l) in CK.items():
        for fp, ls, _ in fps:
            y = []
            for p in x:
                trig = "cap" if ck == "C4" else "fit"        # D260
                h = D["nominal"]["4|%s|half|%s|%s" % (trig, p, ck)]["E_J"]
                if fp in ("half", "sixth"):
                    v = D["nominal"]["4|%s|%s|%s|%s" % (trig, fp, p, ck)]["E_J"]
                else:
                    r = D["three_d"]["%s|%s" % (p, ck)]["over_half"][fp]
                    v = h * r if h and r else None
                y.append(np.nan if v is None else v * 1e-3)
            ax.plot(list(x.values()), y, color=col, ls=ls, marker=m, ms=3.5, lw=1.1)
    from matplotlib.lines import Line2D
    lab = {"half": "facing half", "sixth": "a sixth round", "half_low": "facing half, lower half of height",
           "sixth_low": "a sixth, lower half of height"}
    a = ax.legend([Line2D([], [], color=INK, ls=ls, lw=1.1) for _f, ls, _ in fps], [lab[f] for f, _l, _ in fps], fontsize=6,
                  frameon=False, loc="lower right")
    ax.add_artist(a)
    ax.legend([Line2D([], [], color=c, marker=m, ls="", ms=4) for c, m, _l in CK.values()], list(CK), fontsize=6, frameon=False,
              loc="center", bbox_to_anchor=(0.5, 0.75), ncol=3)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks([1.131, 5, 21.3865]); ax.set_xticklabels(["1.131", "5", "21.39"]); ax.minorticks_off()
    ax.set_yticks([0.3, 1, 3, 10]); ax.set_yticklabels(["0.3", "1", "3", "10"])
    ax.set_xlabel("duration of the pulse (s)", fontsize=7.5); ax.set_ylabel("least heat to one neighbour (kJ)", fontsize=7.5)
    style(ax, "(d) Thresholds by heated area, test 4")


def main():
    B, C, D, hist = (load("stage20_%s.json" % n) for n in ("partB", "partC", "partD", "histories"))
    fig = plt.figure(figsize=(9.2, 7.4))
    g = fig.add_gridspec(2, 2, hspace=0.32, wspace=0.42, left=0.075, right=0.985, top=0.965, bottom=0.065)
    s = g[0, 0].subgridspec(2, 1, height_ratios=(1, 2.6), hspace=0.06)
    panel_a(fig.add_subplot(s[1]), fig.add_subplot(s[0]), B, hist)
    panel_b(fig.add_subplot(g[0, 1]), B, D)
    panel_c(fig.add_subplot(g[1, 0]), C)
    panel_d(fig.add_subplot(g[1, 1]), D)
    for e in ("png", "pdf"):
        fig.savefig(os.path.join(RES, "stage20_figure." + e), dpi=220, metadata={"CreationDate": None} if e == "pdf" else None)


if __name__ == "__main__":
    main()
