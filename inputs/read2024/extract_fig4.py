#!/usr/bin/env python3
"""Stage 19, Part A0 item 3 (DECISIONS.md D234 (3)): the cell surface temperatures of Fig. 4 of Read, Jones and Marco,
J. Power Sources Advances 30 (2024) 100162 (CC BY 4.0), read twice by separate code from the figure's own pixels.

Fig. 4 is a raster image in the published PDF (page 6, a JPEG of 1,422 x 1,664 pixels at 300 ppi); no vector path is
published, so Stage 10's procedure (D102 (2), (5)) is followed in its pixel form: two readings by separate code with
separate calibrations, and the larger of their difference and the figure's own resolution as the uncertainty.

  Reading A. Axes from the major tick marks (every 200 C on each y axis, every 15 s on the x axis), fitted by least
    squares; a pixel belongs to a cell's curve when its RGB colour lies within 70 of that cell's legend colour
    (Euclidean, 0..255); in each pixel column the curve's row is the mean row of the longest vertical run of such
    pixels.
  Reading B. Axes from every tick mark, major and minor (every 50 C and every 5 s), fitted by least squares; a pixel
    belongs to a cell's curve when its hue lies within 18 degrees of the legend's hue and its saturation and value
    lie within set bounds (the dark grey of cell 1 by value and saturation alone); in each column the curve's row is
    the median row of all such pixels.
Each reading gives, for every whole second from -9 s to 176 s, the temperature interpolated linearly between the two
pixel columns that bracket the second, where both columns hold the colour; otherwise nothing at that second (the
last seconds of each panel, under the mirrored ticks of its right axis, are not read).

The figure's resolution, Stage 10's second term: half the curves' stroke width, measured in reading A as the median
length of the vertical run of a curve's colour over the columns where the curve is flat (its row moving by less than
half a pixel to either neighbouring column), and never less than one pixel, the raster's own step; in kelvin on the y
axes and in seconds on the x axes. The curves are drawn one pixel wide with anti-aliased edges, so the resolution is
one pixel: about 2.66 K and 0.315 s.

The panel labels, the titles and the key inset of panel (A) are masked. Where curves overlap, the colour drawn last
hides the others, and a cell is read only where its colour is visible.

Usage: python3 -I inputs/read2024/extract_fig4.py PATH/read2024.pdf
Writes inputs/read2024/fig4_histories.csv and inputs/read2024/fig4_extraction.json."""
import csv
import colorsys
import hashlib
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PDF_SHA256 = "874e31a092a607467bc78673807257e150d6cabba16c0ec638218f1fd1fc20fb"
IMG_SHA256 = "61b0646629851b15e18e58863f46ac9eedab95d36c0902ebbde99c0dfc08b086"

# the legend's colours, sampled from the legend's line segments (median RGB of each segment, rows 77 to 79)
LEGEND = {1: (84, 84, 84), 2: (246, 68, 67), 3: (26, 108, 223), 4: (49, 173, 108), 5: (182, 117, 222),
          6: (206, 157, 4), 7: (4, 207, 206)}
PANELS = {1: ("L", 0), 2: ("L", 1), 3: ("L", 2), 4: ("R", 0), 5: ("R", 1), 6: ("R", 2)}   # test: column, row
T_GRID = np.arange(-9, 177)


def image(pdf):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdfimages", "-f", "6", "-l", "6", "-j", pdf, os.path.join(d, "f")], check=True)
        name = sorted(n for n in os.listdir(d) if n.endswith(".jpg"))[0]
        raw = open(os.path.join(d, name), "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != IMG_SHA256:
        raise SystemExit("unexpected image: %s" % sha)
    import io
    return np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")).astype(int), sha


def _runs(mask):
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def frame(gray):
    """The axis lines: pixel columns and rows that are dark over most of the figure."""
    dark = gray < 100
    cols = [c for c in _runs(dark.sum(0) > 400)]
    rows = [r for r in _runs(dark.sum(1) > 400)]
    xs = [0.5 * (a + b) for a, b in cols]
    ys = [0.5 * (a + b) for a, b in rows]
    return xs, ys


def centres(idx):
    """Centres of the runs of consecutive integers in a sorted list, in the list's own coordinates."""
    out, run = [], []
    for i in idx:
        if run and i != run[-1] + 1:
            out.append(0.5 * (run[0] + run[-1]))
            run = []
        run.append(i)
    if run:
        out.append(0.5 * (run[0] + run[-1]))
    return out


def ticks_y(gray, x0, x1, y_lo, y_hi):
    """Major ticks: rows between y_lo and y_hi (exclusive of the panel's top line) dark over x0..x1."""
    dark = gray < 110
    return centres([y for y in range(int(y_lo), int(y_hi) + 2) if dark[y, x0:x1].sum() >= (x1 - x0) - 1])


def fit(px, val):
    A = np.vstack([px, np.ones_like(px)]).T
    coef, *_ = np.linalg.lstsq(A, val, rcond=None)
    res = val - A @ coef
    return coef, float(np.abs(res).max())


# ------------------------------------------------------------------------------------------------ calibrations
def calibrate_A(gray, xs, ys):
    """Major ticks only: y every 200 C from 0 at the panel's bottom line; x every 15 s from 0."""
    cal = {}
    for row in range(3):
        top, bot = ys[row], ys[row + 1]
        pos = ticks_y(gray, int(xs[0]) - 8, int(xs[0]) - 1, top + 5, bot)
        pos = sorted(pos, reverse=True)                 # from the bottom line upward: 0, 200, ...
        val = 200.0 * np.arange(len(pos))
        cy, ry = fit(np.array(pos), val)
        cal[row] = {"y": cy.tolist(), "y_resid_C": ry, "y_ticks": pos}
    dark = gray < 110
    yb = int(ys[3])
    xt = [x for x in range(int(xs[0]) + 3, int(xs[2]) + 2) if dark[yb + 3:yb + 11, x].sum() >= 5]
    cx_all = centres(xt)
    for col, (lo, hi) in (("L", (xs[0], xs[1])), ("R", (xs[1], xs[2]))):
        c = [x for x in cx_all if lo + 3 < x < hi + 2]
        val = 15.0 * np.arange(len(c))
        cx, rx = fit(np.array(c), val)
        cal[col] = {"x": cx.tolist(), "x_resid_s": rx, "x_ticks": c}
    return cal


def calibrate_B(gray, xs, ys):
    """Every tick, major and minor: y every 50 C, x every 5 s; the zero of each from the panel's bottom line and the
    first tick right of the axis's left end."""
    cal = {}
    dark = gray < 130
    for row in range(3):
        top, bot = ys[row], ys[row + 1]
        xa = int(round(xs[0]))
        pos = sorted(centres([y for y in range(int(top) + 5, int(bot) + 2) if dark[y, xa - 3:xa].sum() >= 3]),
                     reverse=True)
        val = 50.0 * np.arange(len(pos))
        cy, ry = fit(np.array(pos), val)
        cal[row] = {"y": cy.tolist(), "y_resid_C": ry, "n_ticks": len(pos)}
    yb = int(ys[3])
    lo_x, hi_x = int(xs[0]) + 3, int(xs[2]) + 2
    cx_all = centres([x for x in range(lo_x, hi_x) if dark[yb + 1:yb + 5, x].sum() >= 3])
    for col, (lo, hi) in (("L", (xs[0], xs[1])), ("R", (xs[1], xs[2]))):
        c = [x for x in cx_all if lo + 3 < x < hi + 2]
        # the first tick is 0 s only if the axis starts before 0: the major ticks say it does (Reading A); here the
        # tick spacing is 5 s and the zero is the tick whose position is nearest a major tick's, counted from the end
        val = 5.0 * (np.arange(len(c)) - (len(c) - 1)) + 180.0
        cx, rx = fit(np.array(c), val)
        cal[col] = {"x": cx.tolist(), "x_resid_s": rx, "n_ticks": len(c)}
    return cal


# ------------------------------------------------------------------------------------------------ masks
def mask_for(test, shape, xs, ys):
    """True where nothing is read: outside the panel's plot area, the panel's label and title, panel (A)'s inset."""
    h, w = shape
    m = np.ones((h, w), bool)
    col, row = PANELS[test]
    x0, x1 = (xs[0], xs[1]) if col == "L" else (xs[1], xs[2])
    y0, y1 = ys[row], ys[row + 1]
    m[int(y0) + 13:int(y1) - 2, int(x0) + 3:int(x1) - 12] = False   # the mirrored ticks inside the top and right axes
    m[int(y0):int(y0) + 75, int(x0):int(x0) + 90] = True          # "(A)" etc.
    m[int(y0):int(y0) + 45, int(x0) + 240:int(x0) + 360] = True   # "Test n"
    m[int(y0):int(y0) + 75, int(x1) - 90:int(x1)] = True          # "(D)" etc.
    if test == 1:
        m[int(y0):int(y0) + 270, int(x0):int(x1)] = True           # above about 700 C: the key inset and its arrows
                                                                   # (Table 2: the trigger's maximum is 315.1 C)
    return m


# ------------------------------------------------------------------------------------------------ readings
def read_A(rgb, test, cal, xs, ys):
    col, row = PANELS[test]
    m = mask_for(test, rgb.shape[:2], xs, ys)
    out = {}
    for cell, ref in LEGEND.items():
        d = np.sqrt(((rgb - np.array(ref)) ** 2).sum(2))
        hit = (d < 70) & ~m
        if cell == 1:
            hit &= (rgb.max(2) - rgb.min(2) < 40) & (rgb.mean(2) < 140)
        cols = {}
        for x in np.where(hit.any(0))[0]:
            rr = _runs(hit[:, x])
            a, b = max(rr, key=lambda r: r[1] - r[0])
            cols[int(x)] = 0.5 * (a + b)
        out[cell] = cols
    return out


def stroke_px(rgb, xs, ys):
    """The median vertical run length (pixels) of the curves' colours where a curve is flat (reading A's colours)."""
    lens = []
    for test in PANELS:
        m = mask_for(test, rgb.shape[:2], xs, ys)
        for cell, ref in LEGEND.items():
            d = np.sqrt(((rgb - np.array(ref)) ** 2).sum(2))
            hit = (d < 70) & ~m
            if cell == 1:
                hit &= (rgb.max(2) - rgb.min(2) < 40) & (rgb.mean(2) < 140)
            cols = {}
            for x in np.where(hit.any(0))[0]:
                rr = _runs(hit[:, x])
                a, b = max(rr, key=lambda r: r[1] - r[0])
                cols[int(x)] = (0.5 * (a + b), b - a + 1)
            for x, (c, n) in cols.items():
                if x - 1 in cols and x + 1 in cols and abs(cols[x - 1][0] - c) < 0.5 and abs(cols[x + 1][0] - c) < 0.5:
                    lens.append(n)
    return float(np.median(lens)), len(lens)


def read_B(rgb, test, cal, xs, ys):
    col, row = PANELS[test]
    m = mask_for(test, rgb.shape[:2], xs, ys)
    f = rgb / 255.0
    mx, mn = f.max(2), f.min(2)
    v = mx
    s = np.where(mx > 0, (mx - mn) / np.where(mx > 0, mx, 1), 0)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    hue = np.zeros_like(mx)
    dm = np.where(mx - mn > 0, mx - mn, 1)
    hue = np.where(mx == r, ((g - b) / dm) % 6, hue)
    hue = np.where(mx == g, (b - r) / dm + 2, hue)
    hue = np.where(mx == b, (r - g) / dm + 4, hue)
    hue = hue * 60.0
    out = {}
    for cell, ref in LEGEND.items():
        if cell == 1:
            hit = (s < 0.15) & (v < 0.50) & ~m
        else:
            hr, sr, vr = colorsys.rgb_to_hsv(*(np.array(ref) / 255.0))
            hr *= 360.0
            dh = np.abs((hue - hr + 180.0) % 360.0 - 180.0)
            hit = (dh < 18.0) & (s > 0.35) & (v > 0.35) & ~m
        cols = {}
        for x in np.where(hit.any(0))[0]:
            cols[int(x)] = float(np.median(np.where(hit[:, x])[0]))
        out[cell] = cols
    return out


def to_series(cols, cal, test):
    col, row = PANELS[test]
    ax, bx = cal[col]["x"]
    ay, by = cal[row]["y"]
    xs_ = np.array(sorted(cols))
    if len(xs_) == 0:
        return {}
    t = ax * xs_ + bx
    T = ay * np.array([cols[x] for x in xs_]) + by
    out = {}
    for s in T_GRID:
        k = np.searchsorted(t, s)
        if 0 < k < len(t) and xs_[k] - xs_[k - 1] == 1:
            w = (s - t[k - 1]) / (t[k] - t[k - 1])
            out[int(s)] = float(T[k - 1] + w * (T[k] - T[k - 1]))
        elif k < len(t) and abs(t[k] - s) < 1e-9:
            out[int(s)] = float(T[k])
    return out


def main():
    pdf = sys.argv[1]
    sha_pdf = hashlib.sha256(open(pdf, "rb").read()).hexdigest()
    if sha_pdf != PDF_SHA256:
        raise SystemExit("unexpected PDF: %s" % sha_pdf)
    rgb, sha_img = image(pdf)
    gray = rgb.mean(2)
    xs, ys = frame(gray)
    calA = calibrate_A(gray, xs, ys)
    calB = calibrate_B(gray, xs, ys)
    rows, summary = [], {}
    for test in range(1, 7):
        rA = read_A(rgb, test, calA, xs, ys)
        rB = read_B(rgb, test, calB, xs, ys)
        for cell in LEGEND:
            sA = to_series(rA[cell], calA, test)
            sB = to_series(rB[cell], calB, test)
            for s in T_GRID:
                a, b = sA.get(int(s)), sB.get(int(s))
                rows.append({"test": test, "cell": cell, "t_s": int(s), "reading_A_C": a, "reading_B_C": b})
    diffs = [abs(r["reading_A_C"] - r["reading_B_C"]) for r in rows
             if r["reading_A_C"] is not None and r["reading_B_C"] is not None]
    px_K = {k: abs(v["y"][0]) for k, v in calA.items() if isinstance(k, int)}
    px_s = {k: abs(v["x"][0]) for k, v in calA.items() if not isinstance(k, int)}
    sw, n_sw = stroke_px(rgb, xs, ys)
    out = {"pdf_sha256": sha_pdf, "image_sha256": sha_img, "frame_x_px": xs, "frame_y_px": ys,
           "stroke_px": sw, "stroke_columns": n_sw,
           "resolution_K": {k: max(0.5 * sw, 1.0) * v for k, v in px_K.items()},
           "resolution_s": {k: max(0.5 * sw, 1.0) * v for k, v in px_s.items()},
           "calibration_A": {str(k): v for k, v in calA.items()}, "calibration_B": {str(k): v for k, v in calB.items()},
           "pixel_K": px_K, "pixel_s": px_s, "n_both": len(diffs),
           "abs_diff_AB_C": {"max": max(diffs), "p95": float(np.percentile(diffs, 95)),
                             "median": float(np.median(diffs))}}
    with open(os.path.join(HERE, "fig4_histories.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, ["test", "cell", "t_s", "reading_A_C", "reading_B_C"])
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else (round(v, 3) if isinstance(v, float) else v)) for k, v in r.items()})
    json.dump(out, open(os.path.join(HERE, "fig4_extraction.json"), "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("pixel_K", "pixel_s", "stroke_px", "resolution_K", "resolution_s", "n_both", "abs_diff_AB_C")}, indent=1))


if __name__ == "__main__":
    main()
